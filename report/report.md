# The week in free proxies: Dec 05 – Dec 12, 2026

About every hour, [proxy-scraper](https://github.com/maximilianfeix/proxy-scraper) collects public HTTP, SOCKS4 and
SOCKS5 proxies from 700+ lists, checks 150,000 of the candidates and keeps only the ones that pass a basic check, a
second request to another site and a content check. This is what 168 of those runs looked like. An entry
that is not on the list was not necessarily measured as failing.

5,141 different type://ip:port entries passed every check at least once (many are ports on the same host). Of the 4,671 that left the list again, 86 % were not on the next list, and 2 (under 0.1 %) had been on it for 24 runs in a row (about a day) or more. 43 proxies on the list right now have been on it for 24 runs in a row or more.

In the last run Google let 50 % of the 80 HTTPS-capable proxies that gave a clear answer through – 21 % of datacenter exits, 56 % of the other exits.

In the last run Reddit let 76 % of the 75 HTTPS-capable proxies that gave a clear answer through – 25 % of datacenter exits, 86 % of the other exits.

In the last run Amazon let 42 % of the 83 HTTPS-capable proxies that gave a clear answer through – 14 % of datacenter exits, 48 % of the other exits.

In the last run Instagram let 53 % of the 85 HTTPS-capable proxies that gave a clear answer through – 13 % of datacenter exits, 61 % of the other exits.

In the last run TikTok let 34 % of the 74 HTTPS-capable proxies that gave a clear answer through – 70 % of datacenter exits, 28 % of the other exits.

In the last run Discord let 93 % of the 76 HTTPS-capable proxies that gave a clear answer through – 100 % of datacenter exits, 92 % of the other exits.

Between 295 and 723 entries were on the list at any one time. Right now: 449, 34 % of them tunnel HTTPS to the test host, 18 % are datacenter exits (the provider name looks like a hosting company).

Downloading 100 KB through the HTTPS-capable ones, counting the downloads that finished: half manage 75 KiB/s or more, the fastest tenth over 155 KiB/s.

Most exit IPs are in United States (109), Indonesia (29), ZW (27), Netherlands (17), Russia (15).

![How long free proxies last](https://proxy-scraper.de/report/lifetimes-light.svg)

The list, filters and a page per proxy: https://proxy-scraper.de/
Raw data (JSON, CSV, TXT): https://proxy-scraper.de/proxies.json

*Generated automatically from the hourly checks. Public proxies are run by strangers – never send passwords or
personal data through them.*
