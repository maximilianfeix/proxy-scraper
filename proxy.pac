// proxy-scraper, 2026-12-05 17:27, 30 proxies, best first.
// The browser tries them in order. Local names and private IPv4 addresses go direct; no DIRECT fallback.
var PROXIES = "SOCKS5 107.174.30.94:1080; SOCKS5 107.174.30.92:1080; SOCKS5 199.66.183.251:4145; SOCKS5 69.87.200.101:20000; SOCKS5 216.105.128.144:4145; SOCKS5 104.222.245.104:20118; SOCKS5 184.182.240.211:4145; SOCKS5 176.9.107.170:1083; SOCKS5 107.174.30.93:1080; SOCKS5 216.105.130.131:4145; SOCKS5 104.222.242.132:20167; SOCKS5 216.105.143.146:4145; SOCKS5 199.66.182.232:4145; SOCKS5 184.182.240.12:4145; SOCKS5 199.66.183.226:4145; SOCKS5 199.66.182.243:4145; PROXY 103.133.26.11:8080; SOCKS5 216.68.128.121:4145; SOCKS5 208.102.51.6:58208; SOCKS5 66.42.224.229:41679; SOCKS5 72.49.49.11:31034; SOCKS5 69.61.200.104:36181; PROXY 103.133.26.50:8080; SOCKS5 219.79.192.18:5001; SOCKS5 137.74.12.203:1080; PROXY 103.133.26.73:3128; SOCKS5 216.51.177.106:1080; SOCKS5 184.185.2.12:4145; SOCKS5 113.249.111.67:1080; SOCKS5 123.58.219.171:10808";

function isLocal(host) {
  if (isPlainHostName(host) || host === "localhost" ||
      shExpMatch(host, "*.localhost") || shExpMatch(host, "*.local")) {
    return true;
  }
  var ip = /^(\d{1,3})\.(\d{1,3})\.\d{1,3}\.\d{1,3}$/.exec(host);
  if (!ip) {
    return false;
  }
  var a = parseInt(ip[1], 10), b = parseInt(ip[2], 10);
  return a === 127 || a === 10 || (a === 192 && b === 168) || (a === 169 && b === 254) ||
    (a === 172 && b >= 16 && b <= 31);
}

function FindProxyForURL(url, host) {
  return isLocal(host) ? "DIRECT" : PROXIES;
}
