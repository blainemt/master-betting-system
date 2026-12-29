You are working in /workspace/master-betting. Paper-only implementation of research/model_continuous/live_clock_2026-11-29/PREREG.md. Work in research/model_continuous/live_clock_2026-11-29/.

FIRST read and obey that PREREG.md exactly, plus BLAINE_STANDING_ORDERS.md (Do-not-touch, continuous research, thinking standard commit 5778f067e).

Hard rules:
- Paper only. No bets, orders, RFQs, spending. Do not change production ranking, R_prod, FITTED_MARKUP, engine/alt_ladder.py, Bet Placer, live daemons, or live DBs. Do not start model_continuous/supervisor.sh. Do not kill any running round.
- Do not open Nov 29 live ticket settlements (data/real_bets/kalshi_nov29_live40plus_45leg_YNQOL6IAY.json outcomes, or the 13-leg). You may read build.py and the receipt's model_p / cur_stat / ingame_check / live_ask fields only as the formula and the Fox example already written in the PREREG. Do not grade those legs.
- Do not rewrite the PREREG after seeing outcomes. Do not pick other ideas. Do not use Firecrawl.
- Fit only on games strictly before the score games. Prefer already-on-box PBP. If you cannot build p_clock vs p_ignore vs y on historical PBP without inventing numbers, stop and write that in REPORT.md with n=0. Do not invent live asks. n_ask=0 if none are timestamped.
- Commit locally only with git commit --only <your paths>. Never git add -A. Never git push. Do not commit codex.log.
- Keep RSS small, nice I/O, one focus.

Implement p_ignore as in research/live_snipe/nov29_live40plus/build.py (pregame PMF conditioned on current only). Implement p_clock as the PREREG specifies. Score. Write REPORT.md in plain English with the strongest counterargument first, every number verified from your output file, explicit confidence, and final line:
VERDICT_SUMMARY: <one sentence with n, n_games, n_ask, Brier/LL differences; confidence: high|moderate|low|unknown>

This is not CURRENT 4 held-out OOS. Do not call either p 90/90. Do not promote.
