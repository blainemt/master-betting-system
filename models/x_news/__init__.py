"""X (Twitter) news latency study: post capture, event parsing, venue latency vs recorder captures.

X reads happen through the agent's MCP tools (no network calls from this package). Raw tool results are saved to
files and ingested with ``python3 -m models.x_news.ingest``. See research/data_sources/X_NEWS_LATENCY.md.
"""
