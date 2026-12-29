# CLA-762 pass 2b: scripts and outputs

Report: `../cla-762_cross_sport_transfer_follow_through_on_report_cla_713_implem.md`. The pass-1 report is preserved verbatim in `pass1_report_snapshot.md`, and the pass-1 files (`README.md`, `pl762.jsonl`, `settle762.jsonl`, `p1`–`p9`, `cla762_xsport_gate.py`) are unchanged.

This is research only:
- No database was opened and no network call was made.
- No order or RFQ was sent, and no production file was edited.
- Every graded game kicked off before 2026-12-27 08:00Z (00:00 PT). The Dec 27+ holdout stays sealed.
- Every script here was **executed** with `python3`, unlike pass 1.

| File | What it is |
|---|---|
| `p2b_explore.py` | Inventory of the NCAAF ladder logs (16 files, 353 passes, 53 events) and of `data/raw/cfb/games.jsonl`. |
| `p2b_ncaaf_build.py` → `ncaaf762_paths.jsonl` | Builds 2,035 graded NCAAF Kalshi markets (26 bowls, Dec 12–26). Each has a pregame quote path `(t, mid, width, bid)`, the kickoff, and a YES outcome graded from ESPN final scores. The Kalshi token is joined to the ESPN game by date and team-code split. FCS playoff events are not in `games.jsonl`, so they go unmatched. |
| `p2b_analysis.py` → `p2b_results.json`, `p2b_ledger.jsonl`, `shadow_cla762_p2b_legs.jsonl` | **A:** NCAAF semantics check, settle test, family calibration and kappa, walk-forward. **B:** NFL `*PROT` per-game attribution and leave-one-game-out. **C:** a team-label fix for the pass-1 pair coupling. **D:** the pass-1 port executed on 4,469 unique placed legs. **E:** walk-forward Brier (sport × family offset, fit on h1, tested on h2). |
| `p2b_analysis_helpers.py` | `split_game()` and `team_of()`. These replace the pass-1 rule that used the first 3 letters of the entity. |
| `p2b_cluster.py` → `p2b_cluster.json` | Calibration-free within-game team clustering of misses. It uses a permutation null with M misses fixed per game and 5,000 shuffles. |
| `p2b_cluster2.py` → `p2b_cluster2.json` | The same test by pair category: SS (same team, same direction), SO (same team, opposite direction) and OT (opposite teams). It adds NFL `*PROT` leave-one-game-out and the graded Dabble legs. |
| `p2b_ledger_merge.py` → `p2b_ledger_all.jsonl` | The 113 pass-2b z-cells. Together with the 163 from pass 1 that is 276 cells, so the Bonferroni bar is \|z\| ≥ 3.744. |
| `cla762_p2b_rules.py` | Shadow rules: S762-5 `team_script_exposure()`, `ticket_p_coupled()` (display only) and S762-6 `dabble16_v2()`. S762-4 is withdrawn. |
| `test_cla762_p2b_rules.py` | 8 unit tests, all passing. Pass 1's `test_cla762_xsport_gate.py` also now passes 7 of 7. |
| `p2b_replay.py` → `p2b_replay.json` | Replays S762-5 and `ticket_p_coupled` on 238 placed tickets in 106 waves. |
| `p2b_snapshot_pass1.py` | Copies the pass-1 report to `pass1_report_snapshot.md`. |

Run everything from this folder:

```bash
python3 test_cla762_xsport_gate.py && python3 test_cla762_p2b_rules.py
python3 p2b_ncaaf_build.py && python3 p2b_analysis.py
python3 p2b_cluster.py && python3 p2b_cluster2.py
python3 p2b_ledger_merge.py && python3 p2b_replay.py
```
