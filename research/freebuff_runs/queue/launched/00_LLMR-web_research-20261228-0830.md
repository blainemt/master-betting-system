# [Paused-routine offload] Web research - 2026-12-28 0830 PT

Web research synthesis. The deterministic crawlers (alpha scanner, hidden-sharp crawler, Reddit alpha harvest, sharp-trader monitor) already collect web/Reddit/X material into the input files. Synthesize the newest material since the previous web-research report: new tools, sharp bettors with small followings, methods, and podcast/video insights. If you have web access, you may also search the public web for sports-betting research (sports only). Turn each useful find into a testable leg-hit-rate hypothesis with a source link, and discard hype. Write the report as markdown.

Reference inputs (read-only):
- research/alpha_scanner/ALPHA_DIGEST.md
- research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md
- research/alpha_scanner/hidden_sharp_candidates
- research/discovery/reddit_alpha
- research/discovery/sharp_traders

HARD RULES (non-negotiable): research / analysis / prep / coordination ONLY. Never place, create, accept or modify any live Kalshi order, RFQ or Dabble slip. Never edit live model or production code (game_model.py, picks.py, placers, recorders). Never send any external message. Never open, read, copy or query data/master.db, data/pm.db, data/snapshots.db, any -wal/-shm file, or the app on port 8787; do not open any SQLite database at all. Use only derived files on disk (markdown, JSON, CSV, parquet, logs). Never read credential files, print environment variables or secrets. Never restart or kill processes. Never git push or commit. Evaluation data must be dated on or before 2026-12-26 for any backtest; later dates are forward/holdout and may be described only from already-written grading reports. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs. Stakes in dollars. Nothing here goes live without Blaine's explicit yes. Include near-miss lines and the inverse side of each line (a line that barely hit means the opposite side would have easily hit). Flag anything that looks like a false positive rather than trusting it.

Deliverable: write your markdown report to research/ops/llm_routine_dispatcher/reports/00_LLMR-web_research-20261228-0830.md
