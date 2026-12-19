// proxy-scraper, 2026-12-19 21:28, 30 proxies, best first.
// The browser tries them in order. Local names and private IPv4 addresses go direct; no DIRECT fallback.
var PROXIES = "PROXY 54.39.158.138:3128; SOCKS5 101.36.104.239:10808; SOCKS5 216.105.143.146:4145; PROXY 106.14.104.209:8080; SOCKS5 199.66.182.232:4145; PROXY 199.21.78.38:3128; SOCKS5 199.66.183.251:4145; SOCKS5 216.105.128.144:4145; SOCKS5 176.9.107.170:1083; SOCKS5 208.102.51.6:58208; SOCKS5 47.103.30.64:1080; SOCKS5 130.94.24.44:1080; PROXY 199.21.78.35:3128; SOCKS5 65.21.252.66:10805; SOCKS5 5.255.97.22:1080; SOCKS5 69.61.200.104:36181; SOCKS5 178.253.99.232:1080; SOCKS5 77.89.198.166:1080; PROXY 34.162.66.109:443; SOCKS5 143.92.58.10:6000; SOCKS5 178.253.103.220:1080; PROXY 103.165.41.114:3128; SOCKS5 103.76.149.140:1080; SOCKS5 67.204.153.223:1080; SOCKS5 212.112.113.99:1080; PROXY 217.154.195.87:8888; SOCKS5 47.247.130.34:1080; SOCKS5 184.178.172.26:4145; SOCKS5 72.195.114.184:4145; SOCKS5 178.210.132.251:1080";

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
