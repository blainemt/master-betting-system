# PREREG H_SPREAD (written 2026-11-14 ~02:05 PT, before any Nov 14 data)
Source: grok_work/ticket_forensics_2026-11-14 (exploratory pooled Nov 10/12/13: SPREAD rule legs hit−ask −0.073 [−0.174, +0.020], n=221/36 games, negative all 3 days).
Test set: pooled Nov 14, 15, 16 one-off/pregame Kalshi captures (scored.json + markets_raw.json taken 15:30–16:00 PT or the last pregame capture), settled via Kalshi API.
Filter: identical to replicate.py rule filter (p≥.75, ask≥.75, gap<.08, game gap≤.05, ask−bid≤.06, no PRA/ML, no hard rejects); NO-side SPREAD only.
Metric: mean(hit − ask); game-cluster bootstrap 4,000, seed 14. PASS iff CI upper < 0 and ≥30 games. No refits, no filter changes.
If PASS: ticket rule "max 1 alt-spread leg per game and spread ask ≤ 0.88" goes to Blaine as a proposed change. If FAIL: retire.
