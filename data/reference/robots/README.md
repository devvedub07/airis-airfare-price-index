# Vendored robots.txt snapshots

Live `robots.txt` is fetched first. If that fetch times out or returns 401/403,
the collector consults the snapshot for that host and **still honours Disallow**.

These files are not a permission to ignore a live Disallow, and they are not a
CAPTCHA bypass. They only answer: “when we already have the public crawl policy
on disk, do not treat an unread fetch as a fake Disallow.”
