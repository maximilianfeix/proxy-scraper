// proxy-scraper, 2026-12-26 23:29, 30 proxies, best first.
// The browser tries them in order. Local names and private IPv4 addresses go direct; no DIRECT fallback.
var PROXIES = "SOCKS5 47.252.47.39:1080; SOCKS5 98.190.239.3:4145; SOCKS5 88.218.76.36:1080; SOCKS5 121.169.46.116:1090; PROXY 103.133.26.11:8080; SOCKS5 24.240.201.212:1080; PROXY 198.46.249.70:1080; SOCKS5 101.36.104.239:10808; SOCKS5 176.9.107.170:1083; PROXY 103.133.26.50:8080; SOCKS5 72.206.74.126:4145; PROXY 103.133.26.119:8080; SOCKS5 174.75.211.193:4145; PROXY 121.241.64.115:8080; SOCKS5 45.61.188.134:44499; SOCKS5 72.207.113.97:4145; PROXY 212.87.220.155:3128; SOCKS5 57.128.231.218:1009; SOCKS5 91.243.98.96:2080; SOCKS5 94.183.150.152:1080; SOCKS5 121.241.64.115:1080; SOCKS5 186.249.185.41:1080; SOCKS5 89.230.243.11:1080; PROXY 45.194.41.231:8080; PROXY 177.201.229.214:3128; SOCKS5 82.152.132.17:40000; SOCKS5 183.106.215.208:1080; PROXY 103.165.41.114:3128; PROXY 106.14.104.209:8080; PROXY 103.133.26.73:3128";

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
