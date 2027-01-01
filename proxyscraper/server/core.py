"""Local rotating proxy server (--serve).

Accepts HTTP proxy requests (CONNECT for HTTPS and plain HTTP requests) and sends every
connection through one of the proxies that were found. Fast, reliable proxies are preferred;
if one fails, the next one is tried automatically, and one that fails several times in a row
drops out of the rotation.
"""

from __future__ import annotations

import asyncio
import contextlib
import socket
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Set, Tuple

from ..handshake import parse_endpoint, with_proxy_auth
from . import api
from .api import API_PREFIX
from .http import (
    SAFE_METHODS,
    TLS_HANDSHAKE,
    ResponseScreen,
    forward_request,
    origin_request,
    parse_request_head,
    plausible_answer,
    replay_safe_first_packet,
    request_body_length,
    valid_hostname,
)
from .pool import ANY, ProxyPool, Selection
from .socks import SOCKS5_VERSION, Socks5Refused, socks5_accept, socks5_reply
from .status import (
    DASHBOARD_HEADERS,
    DASHBOARD_HTML,
    DASHBOARD_PATHS,
    DASHBOARD_TYPE,
    METRICS_PATH,
    METRICS_TYPE,
    STATUS_PATH,
    STATUS_PREFIX,
    cross_site,
    host_allowed,
    metrics_text,
    password_ok,
    selection_from_headers,
    status_json,
)
from .upstream import TargetError, Unsupported, UpstreamError, open_upstream

MAX_ATTEMPTS = 3            # this many proxies per request before the client gets an error
FIRST_CHUNK_WAIT = 5.0      # how long to wait for the client's first packet in the tunnel
MAX_REPLAY_BODY = 1024 * 1024  # request bodies up to this size are buffered (switching proxies: safe methods only)
MAX_CLIENTS = 1024          # connections handled at once; more get a 503 (each one also holds an upstream socket)
HTTP_ESTABLISHED = b"HTTP/1.1 200 Connection established\r\n\r\n"
HEAD_LIMIT = 64 * 1024
# one side of a relay hung up. uvloop reports a write to a closed connection as RuntimeError ("the handler is
# closed"), the standard loop as ConnectionError – both mean the same here, only caught where we write.
HANG_UP = (ConnectionError, OSError, RuntimeError)


TCP_ESTABLISHED, TCP_CLOSE_WAIT = 1, 8  # TCP_INFO states; CLOSE_WAIT: the client's FIN came, our side is open


def client_state(writer) -> str:
    """What the client's connection looks like, asked of the kernel: the stream isn't read while an upload is
    stalled, and the socket still holds the client's data in front of a FIN or a reset. "gone" (reset or
    closed), "finished" (FIN received, data may still be queued) or "open". Only Linux tells (TCP_INFO);
    elsewhere the answer is always "open" and a stalled upload stays as it was."""
    if writer.transport.is_closing():
        return "gone"
    sock = writer.get_extra_info("socket")
    if sock is None or not (sys.platform.startswith("linux") and hasattr(socket, "TCP_INFO")):
        return "open"
    try:
        state = sock.getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 1)[0]
    except OSError:
        return "open"
    if state == TCP_ESTABLISHED:
        return "open"
    return "finished" if state == TCP_CLOSE_WAIT else "gone"


@dataclass
class RequestLog:
    client: str
    target: str
    via: str
    ok: bool
    ms: int
    attempts: int


@dataclass
class ServerStats:
    requests: int = 0
    ok: int = 0
    failed: int = 0
    active: int = 0
    bytes_up: int = 0
    bytes_down: int = 0
    recent: Deque[RequestLog] = field(default_factory=lambda: deque(maxlen=10))
    started: float = field(default_factory=time.perf_counter)


class RotatingServer:
    def __init__(self, pool: ProxyPool, host: str = "127.0.0.1", port: int = 8899, timeout: float = 10.0,
                 password: str = "", max_attempts: int = MAX_ATTEMPTS, public_targets_only: bool = False,
                 max_clients: int = MAX_CLIENTS):
        self.pool = pool
        self.max_clients = max_clients  # connections served at once; the next one gets a 503 and is closed
        # names this machine resolves for SOCKS4 upstreams must not lead to private addresses (DNS rebinding)
        self.public_targets_only = public_targets_only
        self.max_attempts = max_attempts  # proxies per request before the client gets a 502
        self.password = password  # empty = no authentication (fine on 127.0.0.1)
        self.host = host
        self.port = port
        self.timeout = timeout
        self.stats = ServerStats()
        self.revived = 0  # proxies that passed the recheck after being disabled
        self.refilled = 0  # new proxies added by --serve-refill
        self.last_refill: Optional[float] = None  # time.time() of the last finished refill
        self._server: Optional[asyncio.AbstractServer] = None
        self._handlers: Set[asyncio.Task] = set()  # open client connections, ended by close()
        self._sessions: Dict[str, Set[asyncio.Task]] = {}  # session name -> its connections (abort_session)

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, self.host, self.port, limit=HEAD_LIMIT)
        self.port = self._server.sockets[0].getsockname()[1]

    async def close(self) -> None:
        """Stop listening and end open connections – a tunnel whose target never hangs up would otherwise keep
        running, and from Python 3.12 on wait_closed() waits for every connection."""
        if self._server:
            self._server.close()
            for task in list(self._handlers):
                task.cancel()
            await asyncio.gather(*self._handlers, return_exceptions=True)
            await self._server.wait_closed()

    def abort_session(self, session: str) -> int:
        """End every connection of a session (username session-NAME). The client sees its connection closed – the
        one way to wake a thread that is blocked reading it on every platform. -> connections ended."""
        tasks = self._sessions.pop(session, set())
        for task in tasks:
            task.cancel()
        return len(tasks)

    def _forget(self, session: str, task: asyncio.Task) -> None:
        tasks = self._sessions.get(session)
        if tasks is not None:
            tasks.discard(task)
            if not tasks:
                del self._sessions[session]

    async def _handle(self, reader, writer) -> None:
        task = asyncio.current_task()
        if task is not None:
            self._handlers.add(task)
            task.add_done_callback(self._handlers.discard)
        peer = writer.get_extra_info("peername") or ("?", 0)
        client = f"{peer[0]}:{peer[1]}"
        if self.stats.active >= self.max_clients:
            # overloaded: refuse right away instead of letting connections (and file descriptors) pile up
            with contextlib.suppress(*HANG_UP):
                writer.write(b"HTTP/1.1 503 Service Unavailable\r\nX-Proxy-Scraper: too-many-clients\r\n"
                             b"Retry-After: 1\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            writer.close()
            return
        self.stats.active += 1
        try:
            try:
                # SOCKS5 and HTTP on the same port: SOCKS5 always starts with 0x05, HTTP with a letter
                first = await asyncio.wait_for(reader.readexactly(1), self.timeout)
                if first == SOCKS5_VERSION:
                    await self._serve_socks5(reader, writer, client)
                    return
                head = first + await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), self.timeout)
                if head.startswith(STATUS_PREFIX):
                    await self._serve_status(writer, head)
                    return
                if head.startswith(API_PREFIX):  # "GET /get" – a proxy request would carry an absolute URL
                    await self._serve_api(writer, head)
                    return
                method, host, port, path, headers = parse_request_head(head)
                if not password_ok(headers, self.password):
                    writer.write(b"HTTP/1.1 407 Proxy Authentication Required\r\n"
                                 b'Proxy-Authenticate: Basic realm="proxy-scraper"\r\n'
                                 b"Content-Length: 0\r\nConnection: close\r\n\r\n")
                    return
            except (ValueError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError,
                    UnicodeDecodeError):
                writer.write(b"HTTP/1.1 400 Bad Request\r\nX-Proxy-Scraper: bad-request\r\n"
                             b"Content-Length: 0\r\nConnection: close\r\n\r\n")
                return
            selection = selection_from_headers(headers)
            if selection.session and task is not None:
                self._sessions.setdefault(selection.session, set()).add(task)
                task.add_done_callback(lambda t, name=selection.session: self._forget(name, t))
            await self._serve_request(reader, writer, client, method, host, port, path, headers, selection)
        except (*HANG_UP, asyncio.IncompleteReadError):
            pass  # client hung up (also in the middle of a request body)
        finally:
            self.stats.active -= 1
            writer.close()

    async def _serve_request(self, reader, writer, client, method, host, port, path, headers,
                             selection: Selection = ANY) -> None:
        self.stats.requests += 1
        started = time.perf_counter()
        if method == "CONNECT":
            served = await self._serve_tunnel(reader, writer, client, host, port, started, selection)
        else:
            served = await self._serve_http(reader, writer, client, method, host, port, path, headers, started,
                                            selection)
        if not served:
            self.stats.failed += 1

    async def _serve_tunnel(self, reader, writer, client, host, port, started, selection: Selection = ANY,
                            established: bytes = HTTP_ESTABLISHED, refuse=None) -> bool:
        """CONNECT: open a tunnel first, then "200" to the client – if none works, it gets a 502.

        After that a proxy only counts as successful once it answers. The client's first packet (for HTTPS
        the start of the TLS handshake) is buffered and goes to the next proxy unnoticed if needed – but only
        if repeating it can't run anything twice (replay_safe_first_packet).
        """
        if not valid_hostname(host):  # the client's mistake: no proxy is tried, none is blamed
            self._log(client, host, port, None, False, started, 0)
            await (refuse or self._bad_gateway)(writer)
            return False
        tried: Set[str] = set()
        # CONNECT is almost always TLS (also on ports like 8443) – the first ClientHello should only go through
        # proxies that passed the HTTPS test; without any, pick() falls back to all of them
        opened = await self._open_next(tried, host, port, tls=True, tunnel=True, selection=selection)
        if opened is None:
            self._log(client, host, port, None, False, started, len(tried))
            await (refuse or self._bad_gateway)(writer)
            return False
        # `opened` holds the reservation until _relay or _give_up takes it over; the finally releases it on every
        # other way out – the client leaving, and cancellation (close(), abort_session()) at any await
        try:
            try:
                writer.write(established)
                await writer.drain()
                first_out = await self._first_client_chunk(reader)
            except (*HANG_UP, asyncio.IncompleteReadError):  # the client left – not the proxy's fault
                return False
            tls = first_out[:1] == TLS_HANDSHAKE

            while opened is not None:
                entry, up_reader, up_writer = opened
                first_in = await self._exchange(up_reader, up_writer, first_out)
                opened = None  # handed on right here, without an await in between
                if first_in is not None:
                    await self._relay(reader, writer, client, host, port, started, len(tried), entry,
                                      up_reader, up_writer, first_out, first_in)
                    return True
                self._give_up(entry, up_writer)
                if not replay_safe_first_packet(first_out):
                    break  # the first proxy may have passed it on – it goes out once, never twice
                opened = await self._open_next(tried, host, port, tls=tls, tunnel=True, selection=selection)
            self._log(client, host, port, None, False, started, len(tried))
            return False  # after "200 Connection established" all that's left is to close the connection
        finally:
            if opened is not None:
                self._release(opened[0], opened[2])

    async def _serve_http(self, reader, writer, client, method, host, port, path, headers, started,
                          selection: Selection = ANY) -> bool:
        """Plain HTTP request. HTTP upstreams get it as a classic proxy request (without CONNECT),
        SOCKS upstreams in the form for the target server. Small bodies are buffered for a switch.

        Switching after the request went out (the proxy then hung up or stayed silent) is only allowed for safe
        methods: the first proxy may have delivered it, and a POST must not run twice. If the connection to a
        proxy can't even be opened, nothing was sent and any method goes to the next one."""
        if not valid_hostname(host):
            self._log(client, host, port, None, False, started, 0)
            await self._bad_gateway(writer)
            return False
        try:
            body, buffered = await self._read_body(reader, headers)
        except asyncio.TimeoutError:  # the client stopped sending its (small) body half-way
            self._log(client, host, port, None, False, started, 0)
            await self._request_timeout(writer)
            return False
        tried: Set[str] = set()
        opened = None  # the current reservation until _relay or _give_up takes it over (see _serve_tunnel)
        try:
            while True:
                opened = await self._open_next(tried, host, port, tls=False, tunnel=False, selection=selection)
                if opened is None:
                    break
                entry, up_reader, up_writer = opened
                if entry.result.ptype == "http":
                    head = with_proxy_auth(forward_request(method, path, host, port, headers),
                                           parse_endpoint(entry.result.proxy))
                else:
                    head = origin_request(method, path, host, port, headers)
                first_out = head + body
                if not buffered:
                    # large or streamed body: no switch possible once it's under way – send the head, pass the rest
                    try:
                        up_writer.write(first_out)
                        await up_writer.drain()
                    except HANG_UP:  # hung up before anything went through: nothing sent yet, try the next one
                        opened = None
                        self._give_up(entry, up_writer)
                        continue
                    opened = None
                    return await self._relay(reader, writer, client, host, port, started, len(tried), entry,
                                             up_reader, up_writer, first_out, b"",
                                             upload=request_body_length(headers))
                first_in = await self._exchange(up_reader, up_writer, first_out)
                opened = None
                if first_in is not None:
                    await self._relay(reader, writer, client, host, port, started, len(tried), entry,
                                      up_reader, up_writer, first_out, first_in, upload=0)
                    return True
                self._give_up(entry, up_writer)
                if method not in SAFE_METHODS:
                    self._log(client, host, port, None, False, started, len(tried))
                    await self._not_retried(writer)
                    return False
        finally:
            if opened is not None:
                self._release(opened[0], opened[2])
        self._log(client, host, port, None, False, started, len(tried))
        await self._bad_gateway(writer)
        return False

    async def _open_next(self, tried: Set[str], host: str, port: int, tls: bool, tunnel: bool,
                         selection: Selection = ANY):
        """Open the next proxy from the pool (at most max_attempts per request). None = none left.

        A proxy that is reachable but can't reach the target is only blamed once another proxy reaches it:
        if every attempt fails that way, the target is the problem and nobody in the pool gets disabled."""
        refused = []  # proxies that answered but couldn't open the connection to the target
        while len(tried) < self.max_attempts:
            entry = self.pool.pick(tried, tls=tls, selection=selection, target=f"{host}:{port}")
            if entry is None:
                return None
            tried.add(entry.result.key)
            # count as busy while connecting already – otherwise concurrent requests would see the fastest
            # proxy as free (important for --rotate fastest); released in _give_up or at the end of _relay
            entry.active += 1
            try:
                up_reader, up_writer = await open_upstream(entry, host, port, self.timeout, tunnel=tunnel,
                                                           public_only=self.public_targets_only)
            except Unsupported:
                entry.active -= 1  # this type can't do this target – not a failure of the proxy
                continue
            except TargetError:
                entry.active -= 1
                refused.append(entry)
                continue
            except UpstreamError:
                entry.active -= 1
                self.pool.report(entry, False)
                continue
            except BaseException:  # cancelled while connecting: give the reservation back, then go on cancelling
                entry.active -= 1
                raise
            for other in refused:  # the target is reachable after all – those proxies were the problem
                self.pool.report(other, False)
            return entry, up_reader, up_writer
        return None

    async def _exchange(self, up_reader, up_writer, first_out: bytes) -> Optional[bytes]:
        """Send the first packet, wait for the first response. None = this proxy is no good right now."""
        try:
            if first_out:
                up_writer.write(first_out)
                await up_writer.drain()
            first_in = await asyncio.wait_for(up_reader.read(65536), self.timeout)
            if first_in and first_out[:1] != TLS_HANDSHAKE:
                first_in = await self._screen_first_answer(up_reader, first_in)
        except (*HANG_UP, asyncio.TimeoutError):
            return None
        if not first_in or not plausible_answer(first_out, first_in):
            return None
        return first_in

    async def _screen_first_answer(self, up_reader, first_in: bytes) -> bytes:
        """Read up to the final status line (past 100 Continue and the like). b"" = the proxy wants a login.

        The final status line has to come within one timeout in total – interim responses (count and size are
        capped by ResponseScreen) don't restart the clock."""
        screen = ResponseScreen()
        out, verdict = screen.feed(first_in)
        deadline = asyncio.get_running_loop().time() + self.timeout
        while verdict is None:
            left = deadline - asyncio.get_running_loop().time()
            if left <= 0:
                raise asyncio.TimeoutError
            more = await asyncio.wait_for(up_reader.read(65536), left)
            if not more:
                return b""  # hung up before a final response came – that's not a success
            data, verdict = screen.feed(more)
            out += data
        return b"" if verdict == "407" else out

    async def _relay(self, reader, writer, client, host, port, started, attempts, entry,
                     up_reader, up_writer, first_out: bytes, first_in: bytes, upload=None) -> bool:
        """Pass both directions through. Success only counts once the upstream has answered – for
        streamed bodies (first_in empty) that means once any data comes back at all.

        upload: for plain HTTP only the rest of this request's body may go up (a byte count or a ChunkedEnd).
        Whatever the client sends after it – a second keep-alive request with its Proxy-Authorization,
        for example – never reaches the free proxy. None = tunnel, everything goes through."""
        if first_in:
            self._account(client, host, port, entry, True, started, attempts)
        try:
            self.stats.bytes_up += len(first_out)
            self.stats.bytes_down += len(first_in)
            if first_in:
                writer.write(first_in)
                await writer.drain()
            moved = [0]  # bytes that came down so far – tells _client_side whether the upstream is still sending
            # without a first response up front (streamed body) watch for a 407 from the proxy here
            down = asyncio.ensure_future(
                self._pipe(up_reader, writer, up=False, reject_proxy_auth=not first_in, moved=moved))
            _, received = await asyncio.gather(self._client_side(reader, up_writer, upload, down, moved, writer), down)
        finally:
            self._release(entry, up_writer)
        if not first_in:
            self._account(client, host, port, entry, received > 0, started, attempts)
        return bool(first_in) or received > 0

    def _give_up(self, entry, up_writer) -> None:
        """This proxy didn't deliver: count it as a failure, close the connection, release the reservation."""
        self.pool.report(entry, False)
        self._release(entry, up_writer)

    @staticmethod
    def _release(entry, up_writer) -> None:
        """End the reservation _open_next made – the caller makes sure it happens exactly once."""
        entry.active -= 1
        up_writer.close()

    def _account(self, client, host, port, entry, ok: bool, started, attempts) -> None:
        self.pool.report(entry, ok)
        if ok:
            self.stats.ok += 1
        self._log(client, host, port, entry, ok, started, attempts)

    async def _read_body(self, reader, headers) -> Tuple[bytes, bool]:
        """Read the request body if it's small enough to buffer -> (body, buffered?). Whether it may go to a
        second proxy is the method's business (SAFE_METHODS), not the size's.

        The client has to keep sending: a pause longer than the timeout raises asyncio.TimeoutError."""
        values = {name.lower(): value for name, value in headers}
        if b"chunked" in values.get(b"transfer-encoding", b"").lower():
            return b"", False
        if b"100-continue" in values.get(b"expect", b"").lower():
            return b"", False  # the client only sends the body after "100 Continue" from the target
        length = values.get(b"content-length", b"0").strip()
        if not length.isdigit() or int(length) > MAX_REPLAY_BODY:
            return b"", False
        return await self._read_exactly(reader, int(length)), True

    async def _read_exactly(self, reader, size: int) -> bytes:
        parts, left = [], size
        while left:
            data = await asyncio.wait_for(reader.read(min(left, 65536)), self.timeout)
            if not data:
                raise asyncio.IncompleteReadError(b"".join(parts), size)
            parts.append(data)
            left -= len(data)
        return b"".join(parts)

    async def _first_client_chunk(self, reader) -> bytes:
        """The client's first packet in the tunnel (for HTTPS: TLS ClientHello). Empty if the server is
        supposed to talk first (e.g. SSH) – then we wait for the other side right away."""
        try:
            data = await asyncio.wait_for(reader.read(65536), FIRST_CHUNK_WAIT)
            if data[:1] == TLS_HANDSHAKE:
                data = await self._complete_tls_record(reader, data)
            return data
        except asyncio.TimeoutError:
            return b""

    async def _complete_tls_record(self, reader, data: bytes) -> bytes:
        """Collect the first TLS record completely – it can be spread over several TCP packets, and when
        switching proxies not just a fragment of the ClientHello should go out. If the rest is slow, what
        arrived so far goes out anyway – dropping it would break the handshake for good."""
        while True:
            # first the 5-byte header, then the length is known (at most one buffer full)
            needed = 5 if len(data) < 5 else min(5 + int.from_bytes(data[3:5], "big"), 65536)
            if len(data) >= needed:
                return data
            try:
                more = await asyncio.wait_for(reader.read(needed - len(data)), FIRST_CHUNK_WAIT)
            except asyncio.TimeoutError:
                return data
            if not more:
                return data
            data += more

    async def _bad_gateway(self, writer) -> None:
        # the marker tells clients like agent.PageFetcher that no proxy got through – the target never answered
        writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Type: text/plain; charset=utf-8\r\n"
                     b"X-Proxy-Scraper: no-proxy-answered\r\n"
                     b"Connection: close\r\n\r\nNo proxy from the pool answered.\n")
        await writer.drain()

    @staticmethod
    async def _request_timeout(writer) -> None:
        writer.write(b"HTTP/1.1 408 Request Timeout\r\nX-Proxy-Scraper: request-timeout\r\n"
                     b"Content-Length: 0\r\nConnection: close\r\n\r\n")
        await writer.drain()

    @staticmethod
    async def _not_retried(writer) -> None:
        # unlike no-proxy-answered the request may have reached the target – the client decides about a retry
        writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Type: text/plain; charset=utf-8\r\n"
                     b"X-Proxy-Scraper: no-retry-after-send\r\n"
                     b"Connection: close\r\n\r\nThe proxy failed after the request may have reached the target. "
                     b"It was not repeated through another proxy because its method is not safe to repeat.\n")
        await writer.drain()

    async def _send_body(self, reader, writer, body) -> int:
        """Pass exactly the rest of one request body upstream, then stop reading from the client.

        If the client pauses for longer than the timeout half-way, the upstream connection is closed: the
        target would otherwise wait for the rest forever, and with it this request's proxy reservation."""
        total = 0
        with contextlib.suppress(*HANG_UP, ValueError):
            while body:
                try:
                    data = await asyncio.wait_for(reader.read(min(body, 65536) if isinstance(body, int) else 65536),
                                                  self.timeout)
                except asyncio.TimeoutError:
                    writer.close()  # ends the other direction too: its reader sees the connection go
                    break
                if not data:
                    break
                if isinstance(body, int):
                    body -= len(data)
                else:
                    end = body.feed(data)
                    if end is not None:
                        data, body = data[:end], 0
                total += len(data)
                self.stats.bytes_up += len(data)
                writer.write(data)
                await writer.drain()
        return total

    async def _client_side(self, reader, up_writer, upload, down, moved, client=None) -> None:
        """Pass the client's data up. Once the client is done sending, the upstream may finish its answer, but a
        full timeout without a byte from it ends the relay.

        An end of file from the client doesn't say whether it left or only closed its sending side and still
        reads (a half-close), so the upstream isn't cut off right away. Without the limit a proxy that dies
        silently would hold the client slot forever."""
        if upload is None:
            await self._pipe(reader, up_writer, up=True, client=client, answered=moved)
        else:
            await self._send_body(reader, up_writer, upload)
            await self._until_client_done(reader, down)
        while not down.done():
            seen = moved[0]
            await asyncio.wait({down}, timeout=self.timeout)
            if moved[0] == seen:
                break
        if not down.done():
            up_writer.transport.abort()  # close() would wait for unsent data the proxy may never take

    @staticmethod
    async def _until_client_done(reader, down) -> None:
        """Wait until the client stops sending or the answer is through. What the client sends after its one
        request is dropped."""
        async def drop() -> None:
            with contextlib.suppress(*HANG_UP):
                while await reader.read(65536):
                    pass

        dropping = asyncio.ensure_future(drop())
        try:
            await asyncio.wait({dropping, down}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            dropping.cancel()

    async def _drain_up(self, writer, client, answered) -> None:
        """drain() towards the proxy. A proxy that has stopped reading can hold it for good, and nothing is read
        from the client meanwhile, so each stall of a full timeout checks whether the client is still there.
        A reset ends the upload at once. A FIN counts as the client's end of file, as in _client_side: a full
        timeout without a byte from the upstream (answered[0]) ends it. A client that is still connected
        keeps a paused tunnel open without a limit."""
        while True:
            seen = answered[0]
            before = writer.transport.get_write_buffer_size()
            try:
                await asyncio.wait_for(writer.drain(), self.timeout)
                return
            except asyncio.TimeoutError:
                state = client_state(client)
                stalled = writer.transport.get_write_buffer_size() >= before  # the proxy took nothing meanwhile
                if state == "gone" or (state == "finished" and answered[0] == seen and stalled):
                    raise ConnectionResetError("client left during an upload") from None

    async def _pipe(self, reader, writer, up: bool, reject_proxy_auth: bool = False,
                    moved: Optional[List[int]] = None, client=None, answered=None) -> int:
        """Pass data through until one side stops; returns the number of bytes.

        reject_proxy_auth: if the final response is a 407 (also after 100 Continue), the client gets
        a 502 instead and -1 is returned (the proxy counts as failed).
        moved: its first item counts the bytes while they pass, for _client_side.
        client: with up=True the client's writer, to notice a client that leaves while the upload is stalled;
        answered: the downstream byte counter (_client_side's moved) that goes with it."""
        total = 0
        screen = ResponseScreen() if reject_proxy_auth else None
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    if screen:  # hung up before a final response came – a 502 for the client
                        await self._bad_gateway(writer)
                        return -1
                    break
                if screen:
                    data, verdict = screen.feed(data)
                    if verdict == "407":
                        await self._bad_gateway(writer)
                        return -1
                    if verdict == "ok":
                        screen = None
                    if not data:
                        continue
                total += len(data)
                if moved is not None:
                    moved[0] += len(data)
                if up:
                    self.stats.bytes_up += len(data)
                else:
                    self.stats.bytes_down += len(data)
                writer.write(data)
                if client is None:
                    await writer.drain()
                else:
                    await self._drain_up(writer, client, answered)
        except (*HANG_UP, asyncio.TimeoutError):
            # one side hung up – that normally ends the relay just fine. But if no final response came yet
            # (the upstream aborts with an RST, for example, because our body sat unread in its buffer),
            # that's just as much a failure as a clean hang-up.
            if screen:
                with contextlib.suppress(*HANG_UP):
                    await self._bad_gateway(writer)
                return -1
        finally:
            try:
                writer.write_eof()
            except (OSError, RuntimeError, AttributeError):
                writer.close()
        return total

    def _log(self, client, host, port, entry, ok, started, attempts) -> None:
        via = f"{entry.result.ptype}://{entry.result.proxy}" if entry else "–"
        target = host if port in (80, 443) else f"{host}:{port}"
        self.stats.recent.append(RequestLog(client, target, via, ok, round((time.perf_counter() - started) * 1000),
                                            attempts))

    # ------------------------------------------------------------------ SOCKS5, status, refreshing

    async def _serve_socks5(self, reader, writer, client) -> None:
        """SOCKS5 on the same port. Authentication optional – the user name carries the same wishes as with
        HTTP ("country-de-session-abc"). After that everything works like CONNECT, including switching on errors."""
        try:
            host, port, username = await asyncio.wait_for(socks5_accept(reader, writer, self.password), self.timeout)
        except (Socks5Refused, asyncio.IncompleteReadError, asyncio.TimeoutError, ValueError, UnicodeError):
            return  # refused, hung up half-way, too slow or a broken address – close the connection
        self.stats.requests += 1
        started = time.perf_counter()

        async def refuse(w) -> None:
            w.write(socks5_reply(0x04))  # host unreachable – none of the proxies got through
            await w.drain()

        served = await self._serve_tunnel(reader, writer, client, host, port, started,
                                          Selection.from_username(username), socks5_reply(0x00), refuse)
        if not served:
            self.stats.failed += 1

    async def _serve_status(self, writer, head: bytes) -> None:
        if not await self._local_auth(writer, head):
            return
        headers = [tuple(part.strip() for part in line.split(b":", 1)) for line in head.split(b"\r\n")[1:]
                   if b":" in line]
        target = head.split(b" ", 2)[1].split(b"?", 1)[0]
        kind, extra = b"application/json", b""
        if target in DASHBOARD_PATHS:
            status, body, kind, extra = b"200 OK", DASHBOARD_HTML, DASHBOARD_TYPE, DASHBOARD_HEADERS
        elif target == STATUS_PATH:
            status, body = b"200 OK", status_json(self, show_recent=host_allowed(headers, self.password)).encode()
        elif target == METRICS_PATH:
            status, body, kind = b"200 OK", metrics_text(self).encode(), METRICS_TYPE
        else:  # only exactly these paths – typos shouldn't silently return the status
            status, body = (b"404 Not Found",
                            b'{"error": "unknown path, try /__proxy-scraper/ (dashboard), /status or /metrics"}')
        await self._answer(writer, status, kind, body, extra)

    async def _serve_api(self, writer, head: bytes) -> None:
        if not await self._local_auth(writer, head):
            return
        headers = [tuple(part.strip() for part in line.split(b":", 1)) for line in head.split(b"\r\n")[1:]
                   if b":" in line]
        target = head.split(b" ", 2)[1]
        if not host_allowed(headers, self.password):
            # DNS rebinding: a website pointing its own name at 127.0.0.1 could read the pool same-origin
            status, body = b"403 Forbidden", (b'{"error": "without --serve-password the API only answers requests '
                                              b'to an IP address or localhost"}')
        elif api.endpoint(target) in api.CHANGING and cross_site(headers):
            # <img src="http://127.0.0.1:8899/delete?proxy=..."> on some website – the browser would even send
            # a saved password along
            status, body = b"403 Forbidden", b'{"error": "the pool can\'t be changed from another website"}'
        else:
            status, kind, body = api.handle(self.pool, target, show_credentials=bool(self.password))
            await self._answer(writer, status, kind, body)
            return
        await self._answer(writer, status, api.JSON_TYPE, body)

    async def _local_auth(self, writer, head: bytes) -> bool:
        """Status and API are asked of the server itself, so the password comes as Authorization, not Proxy-."""
        headers = [tuple(part.strip() for part in line.split(b":", 1)) for line in head.split(b"\r\n")[1:]
                   if b":" in line]
        if password_ok(headers, self.password, b"authorization"):
            return True
        writer.write(b"HTTP/1.1 401 Unauthorized\r\nWWW-Authenticate: Basic realm=\"proxy-scraper\"\r\n"
                     b"Content-Length: 0\r\nConnection: close\r\n\r\n")
        await writer.drain()
        return False

    @staticmethod
    async def _answer(writer, status: bytes, kind: bytes, body: bytes, extra: bytes = b"") -> None:
        writer.write(b"HTTP/1.1 " + status + b"\r\nContent-Type: " + kind + b"\r\nCache-Control: no-store\r\n"
                     + extra + b"Content-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)
        await writer.drain()

    async def keep_fresh(self, recheck, interval: float = 300.0) -> None:
        """Recheck disabled proxies regularly and bring them back when they work again.

        `recheck(result)` is the normal check (True = works). Runs until the task is cancelled."""
        while True:
            await asyncio.sleep(interval)
            await self.refresh_once(recheck)

    async def refresh_once(self, recheck) -> int:
        dead = [e for e in self.pool.entries if e.disabled]
        if not dead:
            return 0
        results = await asyncio.gather(*(recheck(e.result) for e in dead), return_exceptions=True)
        revived = 0
        for entry, ok in zip(dead, results):
            if ok is True:
                self.pool.revive(entry)
                revived += 1
        self.revived += revived
        return revived
