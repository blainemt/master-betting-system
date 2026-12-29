# Daily grading — November 4, 2026

Grading cutoff: Nov 3 Pacific slate plus older completed games. Captured prices and official venue settlements only. This run placed no bets, sent no orders, pushed no commits, deleted nothing and restarted no service. Existing concurrent work is excluded from the task commit.

## Snapshot health and disk incident

**Read-only `PRAGMA quick_check`: master.db = `ok`; snapshots.db = `ok`.** No full DB copy was made; free space started near 16 GiB and is now 13.5 GiB. The retained Nov 3 preloop backup and git remain the safety net.

Nov 3 added 891 snapshot-run rows, 62,483 line rows, 58 event identities, 1,402 injury rows, 1,709 lineup rows and 66 goalie rows. Scheduled line rows:

| Slot | Rows |
|---|---:|
| T-15m | 5,703 |
| T-2h | 7,957 |
| T-60m | 7,367 |
| T-6h | 7,335 |

All 11 NHL games lack T−3m. EDM–NJ, CAR–NSH and ANA–VAN lack T−15m; ANA–VAN also lacks T−60m. Example cause: 15:55:39 PT news polling ran through 15:59:48, followed by the detector through 16:00:42, spanning the 15:57 deadline. The new guard defers background stages near fixed slots; it cannot bound an already running feed job. The recorder was already relaunched externally at 08:19 before this code change; this task did not restart it. Arrange an operator reload for the guard.

DraftKings: 10 intentional blocked-source errors, no bypass. FanDuel: one scheduled and one news matching failure, later slots succeeded. NBA had no Nov 3 games: empty official report and unpublished tomorrow lineups generated parser errors; Nov 4 morning PDF recovered 121 rows. Raw receipts remain intact.

The first-attempt disk-full failure is confirmed at 08:09:39 PT. Recorder/app/refresh logs contain no disk-full errors, and successful recorded jobs span 08:09–08:12. No game had a fixed pregame slot due in that window; no known slot loss is attributable to the disk incident. An unlogged failed append cannot be ruled out. The Nov 3 late-slot losses occurred earlier and are separate. Full evidence: [snapshot_check](../../data/iteration/snapshot_check_2026-11-04.json).

## App grading and frozen lists

The scheduler had already graded the supported Nov 3 finals before this resumed baseline. This run added **46 older app grades: 30 wins, 16 losses**, including explicit NFL passing TDs and extra NBA/NHL stats. No new forecast or ticket grades were required. Audit: 0 list grades added after baseline; all original 116,910 pick-time rows, 16,102 forecast records and 1,131 list snapshots retain their original fields.

Nov 3 app shows: **2,058 wins / 1,361 losses = 60.19%**, 8 pushes, 313 unresolved across 3,740 displays. Deduplicating exact contracts by venue gives **739/1,237 = 59.74%**, 4 pushes and 115 pending; these are displayed forecasts, not extra real wagers. Dabble shows: 556/882 = 63.04%. No Nov 3 app-suggested ticket_log entries or user-locked tickets exist.

`python3 -m daily_top50 --grade` completed. Official Nov 3 v1: NHL All100 **59–41 (0 pending)**; Daily Top50 **30–20 (0 pending)**; Best20 **14–6 (0 pending)**. Props50 NBA/NFL/NHL/MLB, Alt50 and Less v1 are empty. NBA/NFL All100 v1 is absent for this slate. No freeze was rebuilt or overwritten.

There remain 5,741 historical displayed picks on completed events ({'nfl': 941, 'nba': 3767, 'nhl': 1033}) without supported explicit evidence. Examples include wrong-sport markets, team names in player props, missing athletes, and missing stats. Nov 3 has 786 graded NHL frozen forecasts and 206 still locked for missing evidence. No missing stat was converted to zero or DNP. See [unresolved rows](../../data/iteration/unresolved_2026-11-04.json), [list history](../../data/iteration/list_results_2026-11-04.json), and [audit](../../data/iteration/audit_2026-11-04.json). Concurrent Nov 4 exports advanced; historical exports and every real-bet/slip source retained their hashes.

## Real bets and P&L

All four confirmed Nov 3 Kalshi fills are officially finalized **NO**. Fees below are already included in stake. Their receipts include Nov 4 games, so remaining individual legs stay pending even though the losing combo is settled.

| Fill | Legs | Won / lost / pending | Stake incl. fees | Return | P&L |
|---|---:|---|---:|---:|---:|
| NOV3_SMALL | 16 | 7 / 1 / 8 | $1.7989 | $0.0000 | $-1.7989 |
| NOV3_LARGE2 | 45 | 22 / 1 / 22 | $1.7927 | $0.0000 | $-1.7927 |
| NOV3_X300B | 26 | 5 / 1 / 20 | $1.4359 | $0.0000 | $-1.4359 |
| NOV3_X500B | 26 | 5 / 1 / 20 | $1.4979 | $0.0000 | $-1.4979 |

**Kalshi total: $6.5254 staked, $0 returned, net −$6.5254.** SMALL busted on Ohio–Akron first-half over 13.5; LARGE2 on California Baptist ML; X300B and X500B share UNF–CBU over 147.5 as their bust. These mixed college/NBA game-line legs contain market-fallback p values, not an independent model forecast. Model %, calibrated % and book no-vig stay null where absent; generic p never enters model-only reliability. Legacy app import does not support every college/half/team-total contract, so the dated receipt ledger grades them directly without inventing app identities. Fifty existing imported historical combo records also have retained official settlements. No additional Nov 3 live execution receipt was found; Nov 2 live fills remain separate. See [exact receipt results](../../data/iteration/real_receipt_results_2026-11-04.json).

**Every delivered Dabble slip is treated as real per Blaine.** All 28 manifests were graded, including revisions/variants and the two candidate pools (whose ticket grouping remains unknown). Four Nov 3 deliveries:

| Delivery | Wins | Losses | Payout / P&L |
|---|---:|---:|---|
| 2026-11-03_dabble | 2 | 3 | Unknown actual stake/adjusted receipt |
| 2026-11-03_delivered16 | 9 | 7 | Unknown actual stake/adjusted receipt |
| 2026-11-03_delivered11b | 9 | 2 | Unknown actual stake/adjusted receipt |
| 2026-11-03_delivered8 | 3 | 5 | Unknown actual stake/adjusted receipt |

Nov 3 Dabble exposures: **23/40 = 57.5%**; deliveries overlap. Standard unadjusted tables yield zero for the 5-, 8- and 16-leg tickets, but these are scenarios. The 11-leg second slip has no saved mode and contains shield/power-play uncertainty. **Actual Dabble dollar P&L is unknown**, because stakes and adjusted payout receipts were not retained; placement is confirmed by Blaine and is not questioned. Across the full archive there are 238 wins, 189 losses, 3 voids and one unresolved leg: Dejounte Murray threes in the ambiguous Oct 29 20-row delivery. No original real_bets file or slip was edited. [Ledger and per-slip results](../../data/iteration/dabble_2026-11-04/dabble_slips_summary.json).

## Miss post-mortem

Nov 3 confident raw model ≥80%: 1/2. Anthony Cirelli Less 2.5 SOG missed with 5 shots in 18.65 TOI: raw 81.19%, prior-night calibrated 70.91%, captured books 72.94%. No stronger cached cause than outcome noise. Best20: 14/20; six misses. Frozen Less v1 is empty.

Every Dabble archive miss has Model %, prior-night calibrated %, captured book %, actual and an evidence-qualified cause. Descriptive hypotheses: 119 noise, 30 minutes/TOI, 36 market qualification and 4 stale-line exposures; shared legs are dependent. Nov 3 repeated goalie Less misses are the main market-qualification warning: Bobrovsky raw 76.94%, calibrated 55.78%, books 56.84%, actual 33 saves versus 28.5; Jarry raw 75.14%, calibrated 52.09%, books 52.72%, actual 31 versus 27.5. Missing inputs remain null. These are associations, not causal injury diagnoses.

Systematic fixes: lazy loading of the 1.87 GB quote payload column eliminated the iteration memory failure; Pacific DST is used for calibrator folds; recorder deadline guard added; extra-stat final grading and plural-receipt handling added; market-derived stack p excluded from model reliability. No distribution or selector change was promoted from one night of misses. [App post-mortem](../../data/iteration/postmortem_2026-11-03.md), [all Dabble misses](../../data/iteration/dabble_postmortem_2026-11-04.md).

## Model reliability and More/Less

Cumulative **23,565 model-source observations**: {'forecasts': 11263, 'lists': 890, 'pick_log': 11412}. Sources are reported separately because lists, forecasts and shows overlap. Market-derived/blended list probabilities and live legs are excluded. Tables include 50–60, 60–70, 70–80, 80–90, 90–95, 95+, per sport/stat including alternate lines, with predicted mean, hit rate, Wilson 95% and priced-subset break-even gaps. [Complete reliability tables](../../data/iteration/model_calibration.md).

NBA app-model 80–90% bucket: **N=299, predicted 84.76%, hit 73.91%, Wilson 68.65%–78.56%**. The priced subset is N=250, hit 72.40%, Wilson 66.55%–77.57%, versus mean BE 63.80%: +8.60pp realized gap. It passes the requested descriptive test while remaining 10.85pp overconfident. No independent parlay profitability follows.

Normal Dabble strikes, unique delivered contracts including variants; full-game only:

| Sport | More W/N (hit) | Less W/N (hit) |
|---|---|---|
| NBA | 6/7 (85.71%) | 83/136 (61.03%) |
| NHL | 9/12 (75.00%) | 42/76 (55.26%) |
| NFL | 10/16 (62.50%) | 17/24 (70.83%) |
| CFB | 0/0 (—) | 1/1 (100.00%) |

The [full sport/stat/side table](../../data/iteration/normal_more_less_2026-11-04.md) includes threes, rebounds, assists, PRA, SOG, points, goalie saves, goals, football yards/receptions/TDs and Wilson intervals. For example NHL SOG More 6/9 (66.67%) vs Less 25/46 (54.35%); NBA threes More 3/4 (75%) vs Less 38/67 (56.72%). The JSON also retains exact-strike app forecast comparisons by venue. Small and selected samples do not prove one side is better.

## Refit, real-line tests and labs

`models/iterate.py` completed: 33,503 leg-day outcomes, 9,037 evaluation legs. Evaluation LL current 0.669758, candidate 0.669743. candidate failed significance gate (mean diff -0.00003, 95% upper +0.00031, 40 games, 3 slate date(s)), kept v3. **Base version unchanged: v3.** All-history displayed blend hit 54.62% vs predicted 53.94%; this legacy mixed-source metric is separate from model-only reliability.

Calibrator refit **cal_blend_v1-refit-2026-11-04**, N=11,351, live=True: 8/8 forward nights improve both raw Brier and log loss. Nov 3 holdout N=513: raw LL 0.667015 → calibrated 0.662187; raw Brier 0.236841 → 0.234790. Real-priced forward N=5,374, 128 games: LL delta versus raw -0.020457, CI [-0.02860448719136993, -0.012952038620067522]; versus captured market +0.002975, CI [-0.0031915458921223504, 0.00974782900488206]. Better calibration than raw is supported; market superiority is not. Refit logged in registry/CHANGELOG; raw forecasts remain frozen.

Captured same-line CLV: N=15,097/142 games, mean -0.672pp, game-bootstrap CI [-0.750, -0.599]pp. ≥10pp model-lean mean is near zero with CI spanning zero. A positive lean/movement slope does not establish positive average CLV. Missing frozen forecast close fields: 0 newly filled of 5,518; no interpolation or synthetic closes.

The real odds history was inspected read-only: 689,912 prop-line rows (NBA 480,392; NFL 144,692; NHL 64,828), plus current captured lines in snapshots/master. No synthetic-line result was used for a promotion. Six NHL snapshot clue groups now have ≥300 samples/eight Pacific dates and received expanding earlier-slate refits: zero diagnostic BH survivors and zero full confirmation passes. R14 remains NOT_GO, all flags OFF. NHL SOG early, NFL residual and Pinnacle-v-Dabble paper reviews remain stopped; other paper angles lack evidence. [Refit evidence](../../data/iteration/signal_refits_2026-11-04.json), [promotion/real-line audit](../../data/iteration/promotion_audit_2026-11-04.json).

## Disk retention recommendation

Largest growth sources: raw/gap_capture **18 GB**, raw/pm **12 GB**, sibling mb-* clones **~8 GB at the incident** (now roughly 11 GB by du), backups_pre_x2 **4.4 GB**. Repeated book-price JSON occupies another 1.87 GB inside master.db. No cleanup, database VACUUM, full backup or deletion was performed by this task.

Recommended operator-approved policy: retain immutable bets, frozen predictions and parsed audit/settlement evidence indefinitely; compress raw captures after 7 days and move raw blobs older than 30 days to external storage after hash verification; retain the latest two known-good DB backups plus weekly checkpoints externally; archive completed sibling clones after confirming commits; rotate logs weekly. Alert below 25 GB free and pause bulk backups/collectors below 20 GB. Require >25 GB free before another full master.db backup. Do not remove datasets needed to replay open studies.

## NOTABLE

**(a) YES.** Model bucket ≥80%, N≥200, priced Wilson lower above priced BE: NBA app-model 80–90%, total N=299 / priced N=250, priced Wilson lower 66.55% > BE 63.80%. It is still overconfident and is a descriptive marginal result.

**(b) NO.** No new executable edge/angle passes out-of-sample/current-incumbent real-line gates, and mean same-line CLV is significantly negative. Calibration improves raw scores but does not establish market superiority.

**(c) YES.** Blaine needs to arrange recorder reload/slot monitoring and storage retention; retain actual Dabble stakes and adjusted settlement receipts to reconcile dollar P&L; resolve the ambiguous Oct 29 Murray leg/grouping. Nov 3 Kalshi stacks also used market-fallback probabilities contrary to the model-first requirement; they must not be represented as validated model picks. Historical missing/invalid app markets need source review.

## Validation

73 focused tests passed; 24 memory/capture/postmortem regression tests passed; dated scripts compile; the Dabble ledger and summary reproduce offline exactly. Audit checks preserve original pick/forecast/list fields, all historical frozen files, real-bet receipts and slip manifests. Only this task’s paths are staged and committed locally.
