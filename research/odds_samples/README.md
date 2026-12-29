# Endpoint evidence

Captured using curl from this server on 2026-10-21 UTC (2026-10-20 Pacific).
See manifest.json for all 85 requests, exact status, timestamps, redirects, byte counts and transport errors. No authenticated Odds API success is claimed.

- `*.sample.json`: valid reduced projections of actual response JSON; arrays/dictionaries may be shortened. Not complete responses.
- `*_joined.json`: related records selected from the same actual response(s), retaining enough event/market/selection context to interpret a quote. FanDuel runner arrays shortened to two.
- `*.sample.txt`: short actual response excerpts or HTML title/excerpt; an HTML page or greeting is not counted as odds.
- `*.headers.txt`: selected status/date/content/cache/rate headers; cookies omitted.
- `*.visible_excerpt.txt`: limited HTML-to-text evidence, not a robust production parser.

FanDuel's public frontend key is redacted in URLs. No private or public API key values are saved. No account sessions were used. Quotas were not load-tested.
