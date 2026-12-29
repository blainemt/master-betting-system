# Exp 243 spec: Scout #217 NFL receptions floors by yards-per-catch ratio, on 2026 Kalshi ladders (exploratory back-OOS; hash-locked before any outcome is joined)
Written 10:07 AM PT Dec 9 2026 (routine-2026-12-09-0957). Paper only, read-only on data.

Hypothesis (scout-2026-12-08-217, book data 2023-25): receptions floor legs of low yards-per-catch players (same game's yds line / rec line in the bottom third) hit about 1.8 pp under price; deep targets about 0. The scout's own holdout is "the 2026 season only". This test uses an independent market (Kalshi) on the 2026 season (Oct 21-Dec 1 near-tip ladder snapshots).

Data: exp229_data/neartip_snapshots.json (last snapshot <= 3h before start per ticker), series KXNFLREC and KXNFLRECYDS; outcomes from exp229_data/event_results.jsonl, exp230 extra, and pools/results_public_cache.jsonl (public GET results). Ticker = SERIES-EVENT-PLAYER-RUNG, YES = player reaches RUNG or more.

Definitions:
- YES mid per rung = (yes_bid+yes_ask)/2, needs 0<bid<ask<1.
- Implied median per player-game per series: linear interpolation of mid vs rung at mid = 0.5 between the adjacent rungs that straddle 0.5 (rungs sorted, mids made monotone by running min). Player-game is dropped if either ladder does not straddle 0.5.
- ypr = median yds / median receptions.
- Terciles: first split player-games into receptions-median terciles (pooled), then ypr terciles within each, then pool LOW/MID/HIGH (same-catch-line comparison as the scout).
- Floor leg (PRIMARY): KXNFLREC YES with mid in [0.80, 0.95], one per player-game = the highest rung in band.
- SENSITIVITY: all KXNFLREC YES rungs in band (every in-band rung).
- Outcome y = 1 if result == yes. e at ask after fees = y - ask - fee(ask) (exp225 e_leg).

Cells (counted in m): PRIMARY hit-minus-mid for LOW, MID, HIGH, and gap LOW-HIGH (4); PRIMARY e at ask for LOW, MID, HIGH (3); SENSITIVITY hit-minus-mid LOW, HIGH, gap (3). Total 10. CIs: game-clustered bootstrap 95% and 90% (2,000 draws, seed 243); date-clustered 95% for the gap.

Locked verdict (from the scout's own test, adapted):
- KILL if PRIMARY LOW-HIGH gap point estimate >= -0.3 pp.
- KEEP-CANDIDATE only if gap <= -1.0 pp, 90% game CI upper < 0, and n >= 600 floors per tercile (scout's bar). With about 700 player-games available, n per tercile will be below 600, so KEEP is not reachable here; a gap <= -1.0 pp with CI upper < 0 is reported as SUPPORTED-UNDERPOWERED, anything else INCONCLUSIVE.
- No forward ledger unless SUPPORTED-UNDERPOWERED and a V-308a spec curve passes.

Not tested: the scout's RB-flag alternative (no position field in the snapshot data).
