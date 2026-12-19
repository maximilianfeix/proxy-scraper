# The week in free proxies: Dec 12 – Dec 19, 2026

About every hour, [proxy-scraper](https://github.com/maximilianfeix/proxy-scraper) collects public HTTP, SOCKS4 and
SOCKS5 proxies from 700+ lists, checks 150,000 of the candidates and keeps only the ones that pass a basic check, a
second request to another site and a content check. This is what 168 of those runs looked like. An entry
that is not on the list was not necessarily measured as failing.

7,510 different type://ip:port entries passed every check at least once (many are ports on the same host). Of the 6,807 that left the list again, 85 % were not on the next list, and 19 (0.3 %) had been on it for 24 runs in a row (about a day) or more. 47 proxies on the list right now have been on it for 24 runs in a row or more.

In the last run Google let 93 % of the 116 HTTPS-capable proxies that gave a clear answer through – 67 % of datacenter exits, 100 % of the other exits.

In the last run Reddit let 88 % of the 113 HTTPS-capable proxies that gave a clear answer through – 58 % of datacenter exits, 96 % of the other exits.

In the last run Amazon let 4 % of the 134 HTTPS-capable proxies that gave a clear answer through – 3 % of datacenter exits, 4 % of the other exits.

In the last run Instagram let 59 % of the 116 HTTPS-capable proxies that gave a clear answer through – 35 % of datacenter exits, 65 % of the other exits.

In the last run TikTok let 24 % of the 110 HTTPS-capable proxies that gave a clear answer through – 52 % of datacenter exits, 16 % of the other exits.

In the last run Discord let 100 % of the 112 HTTPS-capable proxies that gave a clear answer through – 100 % of datacenter exits, 100 % of the other exits.

Between 284 and 1,238 entries were on the list at any one time. Right now: 688, 40 % of them tunnel HTTPS to the test host, 23 % are datacenter exits (the provider name looks like a hosting company).

Downloading 100 KB through the HTTPS-capable ones, counting the downloads that finished: half manage 73 KiB/s or more, the fastest tenth over 174 KiB/s.

Most exit IPs are in United States (155), Indonesia (56), Netherlands (35), India (33), ZW (27).

![How long free proxies last](https://proxy-scraper.de/report/lifetimes-light.svg)

The list, filters and a page per proxy: https://proxy-scraper.de/
Raw data (JSON, CSV, TXT): https://proxy-scraper.de/proxies.json

*Generated automatically from the hourly checks. Public proxies are run by strangers – never send passwords or
personal data through them.*
