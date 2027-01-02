// proxy-scraper, 2027-01-02 19:28, 30 proxies, best first.
// The browser tries them in order. Local names and private IPv4 addresses go direct; no DIRECT fallback.
var PROXIES = "SOCKS5 184.182.240.211:4145; SOCKS5 184.182.240.12:4145; SOCKS5 45.149.204.188:10802; SOCKS5 208.102.51.6:58208; SOCKS5 72.49.49.11:31034; SOCKS5 216.68.128.121:4145; SOCKS5 184.185.2.12:4145; SOCKS5 123.58.219.171:10808; PROXY 212.237.217.194:3129; PROXY 103.133.26.100:8181; SOCKS5 72.205.0.67:4145; SOCKS5 212.237.217.194:3129; PROXY 103.133.26.73:3128; SOCKS5 69.61.200.104:36181; SOCKS5 185.239.9.32:1080; SOCKS5 178.210.132.251:1080; SOCKS5 188.17.153.86:11080; SOCKS5 185.117.116.156:1090; SOCKS5 212.112.113.99:1080; PROXY 185.207.128.237:3129; SOCKS5 5.255.117.250:1080; PROXY 122.187.52.182:8080; PROXY 94.20.247.34:8080; SOCKS5 47.247.130.182:1080; SOCKS5 82.79.29.207:1080; SOCKS5 122.187.52.182:1080; PROXY 210.8.69.106:808; PROXY 102.244.78.61:8086; PROXY 102.244.78.61:8084; PROXY 103.66.47.87:8080";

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
