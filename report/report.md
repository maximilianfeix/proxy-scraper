# The week in free proxies: Dec 26 – Jan 02, 2027

About every hour, [proxy-scraper](https://github.com/maximilianfeix/proxy-scraper) collects public HTTP, SOCKS4 and
SOCKS5 proxies from 700+ lists, checks 150,000 of the candidates and keeps only the ones that pass a basic check, a
second request to another site and a content check. This is what 168 of those runs looked like. An entry
that is not on the list was not necessarily measured as failing.

5,864 different type://ip:port entries passed every check at least once (many are ports on the same host). Of the 5,299 that left the list again, 83 % were not on the next list, and 9 (0.2 %) had been on it for 24 runs in a row (about a day) or more. 25 proxies on the list right now have been on it for 24 runs in a row or more.

In the last run Google let 64 % of the 137 HTTPS-capable proxies that gave a clear answer through – 39 % of datacenter exits, 69 % of the other exits.

In the last run Reddit let 87 % of the 125 HTTPS-capable proxies that gave a clear answer through – 52 % of datacenter exits, 94 % of the other exits.

In the last run Amazon let 16 % of the 154 HTTPS-capable proxies that gave a clear answer through – 33 % of datacenter exits, 12 % of the other exits.

In the last run Instagram let 19 % of the 133 HTTPS-capable proxies that gave a clear answer through – 10 % of datacenter exits, 21 % of the other exits.

In the last run TikTok let 100 % of the 119 HTTPS-capable proxies that gave a clear answer through – 100 % of datacenter exits, 100 % of the other exits.

In the last run Discord let 100 % of the 123 HTTPS-capable proxies that gave a clear answer through – 100 % of datacenter exits, 100 % of the other exits.

Between 374 and 935 entries were on the list at any one time. Right now: 548, 47 % of them tunnel HTTPS to the test host, 13 % are datacenter exits (the provider name looks like a hosting company).

Downloading 100 KB through the HTTPS-capable ones, counting the downloads that finished: half manage 70 KiB/s or more, the fastest tenth over 166 KiB/s.

Most exit IPs are in United States (77), Indonesia (58), India (37), ZW (27), China (26).

![How long free proxies last](https://proxy-scraper.de/report/lifetimes-light.svg)

The list, filters and a page per proxy: https://proxy-scraper.de/
Raw data (JSON, CSV, TXT): https://proxy-scraper.de/proxies.json

*Generated automatically from the hourly checks. Public proxies are run by strangers – never send passwords or
personal data through them.*
