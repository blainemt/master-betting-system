# Progress notes (supervisor, Grok Bot executor) — Nov 28 2026 PT
- 1:09 PM PT: launched Codex main job (PROMPT.md here) for CFB/CBB v2 pregame model + OOS vs real Kalshi pregame candles.
- ~1:25 PM PT: CFB predictor failed "missing CFB games panel" because data/raw/cfb was offloaded to Drive on Nov 22. Restored data_raw_cfb.tar.zst (2 parts) from Drive cold archive; sha256 1034e359… matched MANIFEST; extracted (1.9 GB, 16,453 files).
- 1:26 PM PT: launched Codex fix job (research/college_predictor_fix_2026-11-28). Done ~1:40 PM PT: data.py date-driven; panel through Nov 28; predict_daily wrote cfb_2026-11-28.json (435 players) + cfb_games_2026-11-28.json (14 games); CBB scorer for Nov 29: 2,010 rows, 0 errors, 0 eligible; 39 tests pass; drive_offload protects cfb/nba_box/nfl_v2/nhl_box/games_v2. Committed a3297553c.
- Interim main-job finding: CBB 2025-26 winner replay, 4,126 games: blend LL 0.5454 vs Kalshi mid 0.5444; ROI at 1c edge −7.4% [−13.7%, −0.7%]. CFB Kalshi listings exist only for 2026 (no prior season to fit blend).
- Do not revert dbe84858f (alt_ladder_v1.json leg_prob, other worker).
