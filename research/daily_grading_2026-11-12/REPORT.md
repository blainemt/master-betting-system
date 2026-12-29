# Daily grading report — Nov 12, 2026 (Nov 11 PT slate)

Run by Grok Bot on the box, 8:13–8:55 AM PT. No Codex, no orders/RFQs/messages. Backup data/master.db.bak-20261112-preloop (quick_check ok). Frozen forecasts (28,057 rows), v1 lists (196 rows) and 187 real-bet/slip files verified unchanged (streaming hashes before/after). Only Nov 12/13 live list renders changed (app-regenerated, not touched by me).

## Services / feeds
- App :8787 HTTP 200; no restart. Disk 20 GB free after the 8.7 GB backup.
- Nov 11 PT slate: 16 games, all final. snapshots.db gained rows: line_snapshot +219,825, kalshi ladder +262,905, injury +4,879, lineup +2,395, event +64, goalie +34 (slate window).
- Pregame line rows by slot: T-6h 19,786 / T-2h 21,341 / T-60m 22,629 / T-15m 22,216 / T-3m 3,864. T-3m missed for 14 of 16 games (scheduler gap; not backfilled).
- Failing feeds (26 errors): DraftKings blocked by policy (NBA+NHL every slot); Dabble NHL T-3m no matched props; RotoWire NBA lineups (T-2h, T-15m) and NHL lines (T-3m) no matched published starters; one Kalshi ladder read timeout.
- Scheduler iterate ran 8:19 AM PT.

## Grading
- No newly resolvable app grades (app already graded the slate): extended grading 0 changes; 9,743 finished-event legs remain unresolved (unsupported markets/no box stat). Frozen top50 grade: 0 legs (no frozen v1 lists for Nov 11 — registry honest-selected expired Nov 6).
- App pick_log, Nov 11 slate, binary graded with model_prob (3,961 rows): hit 58.5% vs model mean 56.9% (market fair 55.7%). Dabble NBA 58.0% (n 2,922), Dabble NHL 59.8% (n 905), Underdog 84% (n 75; gap-scan artifact rows), Kalshi picks 32.7% vs model 37.9% (n 52). Buckets (rows): 60-70 64.7% vs 64.0%; 70-80 71.4% vs 72.9%; 80-90 86.7% vs 84.9% (n 45); 90+ 95.1% vs 94.9% (n 41). 931 rows still ungraded (924 Dabble).
- Kalshi: 8 real Nov 11 tickets all lost (recap commit c5e2e8d3, balance <redacted>); pending Kalshi settlement stage found 0 changes (62 unresolved exact-contract joins, no unique captured contract).
- Dabble: both in-app slips dead. 0850 model 16: 11/16 (4 losses +1 unresolved); 1100: 9/16 (6 losses +1 unresolved); riskier 1511/1522: 6/16; 1525: 7/16. No full winners. Normal more/less comparison: Dabble n=26,623 hit 58.0% (Wilson 57.5–58.6) vs 16-leg break-even 52.9%; Kalshi normal n=99 55.6% (45.7–65.0, not above BE).
- Forecast closes: 20 of 2,266 eligible filled (paired same-strike real-book close; rest not synthesized).

## Post-mortem (Nov 11)
- Confident pregame 80%+: 70 picks, 62W / 6L / 2 ungraded; misses: noise 4, minutes/TOI 2.
- Frozen v1 80%+, best20, Less board: n=0 (no frozen lists).
- Dabble slip misses (cumulative post-mortem, 641 rows): noise 184, minutes/TOI 55, market qualification 37, stale line 4. Nov 11 slip misses were nearly all 'noise' (Bane 7 threes, Sengun 13 reb, Doncic 5 threes, Carlson 5 pts, Hertl/Bourque/Kindel 1 pt) plus minutes (D. White 38 min, D. Harper 36 min). Same-game correlated leg exposure again (BOS-TOR/CLE-NYK) per recap. No systematic model fix was clear and testable; none applied.

## Model / calibration
- Model v3 kept (iterate gate failed: mean diff -0.00079, 95% upper +0.00019, 63 games, 5 dates). No promotion, no rollback.
- Cal blend refit cal_blend_v1-refit-2026-11-12 (19,628 rows): vs raw pooled LL -0.0169 (CI -0.0227..-0.0118) but Nov 11 holdout FAILED (n 1,561, Brier raw 0.23081 vs cal 0.23125; LL 0.65198 vs 0.65251). Gate = every forward night N>=30 must beat raw -> live=False (was True yesterday). vs real market +0.0010 (CI -0.0024..+0.0051): no market superiority.
- Reliability table (model-only) -> data/iteration/model_calibration.{md,json}. Forecast buckets calibrated NBA/NFL (80-90: 85.5%/83.5% vs 84.5/84.8 predicted); NBA 95+ forecasts 82.1% vs 98.1% predicted (n 262, overconfident); NHL 80-90 81.9% vs 84.5%. Pick_log Dabble-venue 80-90 rows are badly overconfident (57% hit vs 84% predicted, 769 rows / 206 unique contracts). No base-model refit: forecast buckets with enough sample are not miscalibrated enough to refit; selection-driven pick_log gaps are market qualification. No version change.
- CLV: all n=25,681 mean -0.85pp (CI -0.94..-0.76), 27% positive; NBA -0.74pp, NHL -1.18pp, NFL -0.33pp. Model lean>=0.10: -0.26pp (CI -0.60..+0.05). Lean slope +0.02 (positive but CLV still negative).
- Labs/edge: no go signals, no FDR survivors, new_edge=false; 14 signal refits evaluated, all low confidence, none promoted.

## NOTABLE
- (a) Technically yes / substantively no: pick_log NBA 80-90 (N=486, hit 78.2%, Wilson LB 74.3%, priced BE 60.8%) clears the test, but it is a mixture: Underdog gap-scan rows (177, 88.7%) and receipt-based Kalshi rows (187 rows / 94 unique, 91.4% vs 85.8% implied) carry it; Dabble rows (769) hit only 57.1% vs 83.8% predicted. Not a real edge. Forecast NBA 80-90 (N=557, LB 82.3%) is calibrated but only 149 rows priced, no demonstrated edge vs price.
- (b) No. No OOS edge vs real lines; CLV significantly negative.
- (c) Needs Blaine: registry honest-selected expired Nov 6 (no frozen v1 lists, so best20/Less-board grading has n=0); T-3m capture missed 14 of 16 games; DraftKings blocked; cal blend live flag flipped off.
