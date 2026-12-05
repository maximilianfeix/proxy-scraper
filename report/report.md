# The week in free proxies: Nov 28 – Dec 05, 2026

About every hour, [proxy-scraper](https://github.com/maximilianfeix/proxy-scraper) collects public HTTP, SOCKS4 and
SOCKS5 proxies from 700+ lists, checks 150,000 of the candidates and keeps only the ones that pass a basic check, a
second request to another site and a content check. This is what 169 of those runs looked like. An entry
that is not on the list was not necessarily measured as failing.

13,256 different type://ip:port entries passed every check at least once (many are ports on the same host). Of the 12,758 that left the list again, 77 % were not on the next list, and 14 (0.1 %) had been on it for 24 runs in a row (about a day) or more. 69 proxies on the list right now have been on it for 24 runs in a row or more.

In the last run Google let 55 % of the 121 HTTPS-capable proxies that gave a clear answer through – 38 % of datacenter exits, 60 % of the other exits.

In the last run Reddit let 88 % of the 102 HTTPS-capable proxies that gave a clear answer through – 65 % of datacenter exits, 95 % of the other exits.

In the last run Amazon let 28 % of the 123 HTTPS-capable proxies that gave a clear answer through – 25 % of datacenter exits, 28 % of the other exits.

In the last run Instagram let 39 % of the 101 HTTPS-capable proxies that gave a clear answer through – 21 % of datacenter exits, 44 % of the other exits.

In the last run TikTok let 33 % of the 96 HTTPS-capable proxies that gave a clear answer through – 45 % of datacenter exits, 30 % of the other exits.

In the last run Discord let 97 % of the 100 HTTPS-capable proxies that gave a clear answer through – 100 % of datacenter exits, 96 % of the other exits.

Between 391 and 1,234 entries were on the list at any one time. Right now: 498, 39 % of them tunnel HTTPS to the test host, 17 % are datacenter exits (the provider name looks like a hosting company).

Downloading 100 KB through the HTTPS-capable ones, counting the downloads that finished: half manage 82 KiB/s or more, the fastest tenth over 154 KiB/s.

Most exit IPs are in United States (111), Indonesia (36), Russia (32), ZW (27), China (23).

![How long free proxies last](https://proxy-scraper.de/report/lifetimes-light.svg)

The list, filters and a page per proxy: https://proxy-scraper.de/
Raw data (JSON, CSV, TXT): https://proxy-scraper.de/proxies.json

*Generated automatically from the hourly checks. Public proxies are run by strangers – never send passwords or
personal data through them.*
