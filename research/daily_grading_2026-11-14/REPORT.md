# Daily grading 2026-11-14 (Nov 13 PT slate)

## 2026-11-14 PT daily grading — Nov 13 finals
- Codex: usage limit hit at launch (resets Nov 16 12:27 PM PT), so this ran locally, using the Nov 13 pipeline with dates moved forward one day (scripts/*_20261114.py). All 15 stages exited 0.
- Snapshots: 11 games; T-6h 17,899 / T-2h 19,308 / T-60m 20,111 / T-15m 20,474 / T-3m 15,052 line rows; T-3m missed 4 of 11 games (up from 13 of 16 on Nov 12). 25 feed errors: DraftKings still blocked (NBA and NHL), RotoWire NBA lineups unmatched. No new failures.
- Grading: no new grades from extended grading (10,751 finished-event rows still unresolved), 7,864 earlier pending pick_log rows now resolved. Nov 13 app picks: 7,701 binary, hit 52.3% (Dabble 55.1%, Kalshi 48.9%, Underdog 80.3% on 71). Real Kalshi tickets were already settled 0/5 overnight (006170e2). Dabble delivered16 went 9/16 L, 1 unresolved (Bane and Harden steals, Bridges, D. Mitchell, K. George, B. Lopez threes). No frozen v1 lists to grade (0 legs). Original 33,038 frozen forecasts are byte-identical. The 165 new rows are today's scheduler locks.
- Post-mortem: confident 80%+ went 52W/9L/1 ungraded (7 minutes/TOI, 2 noise). All 9 misses were NBA rebound unders (Bey ×2, J. Smith, Hartenstein, Turner, Rollins, Conwell, Zubac, Adebayo). Watching the rebound-under cluster. This is one night only, so no fix.
- v3 kept (diff -0.00018, upper +0.00030). cal_blend_v1-refit-2026-11-14 is not live: it beats raw pooled (LL -0.0165, CI excludes 0) but not every forward night, and vs market the CI crosses 0. CLV -0.85pp (n 28,882; NHL -1.18pp, NFL -0.36pp). No new edge. Labs paper angles are still collecting.
- NOTABLE: (a) technically yes (NBA 80-90 pick_log, Underdog rebounds 80-90 N=210) / substantively NO (same Underdog flat-price artifact as prior days); (b) NO; (c) NO (only the known DK/RotoWire issues and the Codex limit).

Artifacts: data/iteration/*_2026-11-14.*, postmortem_2026-11-13.md, model_calibration.{md,json}, research/daily_grading_2026-11-14/*.log
