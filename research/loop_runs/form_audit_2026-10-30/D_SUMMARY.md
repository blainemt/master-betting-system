# Wave D — NFL then CFB table-stakes audit, 2026-10-30 PT

**NO PROMOTION.** Eight independently specified NFL increments were implemented as offline diagnostics. Current-incumbent OOS gains remain unavailable: the saved pregame history contains only 120 distinct graded Model contracts across two NFL games / two PT dates (Oct22/29), and zero CFB rows. No feature has the required earlier-game training cohort against certified current-served forecasts. No live model, selection rule, kill switch, changelog or existing list was changed.

The larger table below is **retained chosen-family raw OOF research reference → candidate**, not current live incumbent → candidate. It cannot authorize promotion even where both intervals improve. Original family selection used pre-2025 CV, so primary reporting is restricted to the 2025 NFL season (dates >=2025-07-01); Jan2025 belongs to 2024 CV and is excluded. All-date auxiliary results are retained for transparency. The offset fits use only strictly earlier PT dates with a three-day embargo. Family/architecture reused holdouts, current daily signal/vacated adjustments, export quantization and downstream calibration lack complete historical replay. These are material provenance limitations, not statistical passes.

Fixed protocol and outcome-independent provenance amendment: `D_PREREG.md`. Fixed parameters: season-reset L3/L5 shrunk contrasts n/(n+5), defense 50 exposure pseudo count, logistic-offset ridge L2=20 without intercept, max correction ±0.5 logits, probability bounds .001/.999, min100 earlier contracts/20 earlier games, weekly refits with 3-day embargo. No parameter/recipe choice uses a test outcome. 5,000 paired event(game)-clustered percentile bootstrap draws, seed10302026, 95% marginal CIs, positive gain = reduced loss. The same formulas and standards apply to both directions. More/Less are two views of the same nonpush contract, never independent sample expansion. Intervals condition on fitted forecasts; no multiple-testing guarantee or execution-profit claim.

## Per-feature primary diagnostic results

All metrics are on the affected cohort (absolute change >1e-12). Each row's n/games/dates counts unique contracts, not doubled sides. Brier/LL gains are identical for complementary More/Less at these half-point strikes. ECE shown for More; both directions' exact before/after reliability deciles and ECE are in D_PRIMARY_RESULTS.json and D_RELIABILITY.csv. Top20 is per PT date and per side within the affected diagnostic cohort, with event-clustered paired CI on the realized hit-rate change; it is not a complete live admission/board replay.

| Market / feature | n / games / dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | More top20 hit before → after [change CI] | Less top20 hit before → after [change CI] | Decision |
|---|---:|---|---|---|---|---|---|
| receptions / recent_stat | 1028 / 160 / 39 | -0.00010776 [-0.00070678, +0.00049009] | -0.00028712 [-0.00153813, +0.00096523] | 0.064859 → 0.061681 | 49.177% → 49.177% (ΔCI -0.926, +0.918pp) | 56.173% → 55.967% (ΔCI -1.273, +0.871pp) | No promotion |
| receptions / opportunity_trend | 1028 / 160 / 39 | +0.00005404 [-0.00059737, +0.00071801] | +0.00009619 [-0.00126135, +0.00145484] | 0.064859 → 0.061465 | 49.177% → 49.177% (ΔCI -1.068, +1.124pp) | 56.173% → 56.173% (ΔCI -1.123, +1.122pp) | No promotion |
| receptions / snap_trend | 1028 / 160 / 39 | -0.00062010 [-0.00199065, +0.00072351] | -0.00159165 [-0.00450555, +0.00126133] | 0.064859 → 0.070358 | 49.177% → 48.765% (ΔCI -2.047, +1.209pp) | 56.173% → 54.938% (ΔCI -2.652, +0.095pp) | No promotion |
| receptions / target_share_trend | 1028 / 160 / 39 | +0.00063443 [-0.00069957, +0.00197069] | +0.00125928 [-0.00152457, +0.00405108] | 0.064859 → 0.054132 | 49.177% → 49.177% (ΔCI -1.222, +1.235pp) | 56.173% → 56.584% (ΔCI -1.148, +1.995pp) | No promotion |
| receptions / opponent_position | 1204 / 195 / 48 | -0.00005431 [-0.00018604, +0.00007534] | -0.00012967 [-0.00040700, +0.00014324] | 0.069192 → 0.068324 | 48.205% → 48.205% (ΔCI -0.445, +0.512pp) | 55.726% → 55.726% (ΔCI -0.288, +0.287pp) | No promotion |
| receptions / rest | 1204 / 195 / 48 | +0.00069982 [-0.00052721, +0.00198522] | +0.00152926 [-0.00109815, +0.00425247] | 0.069192 → 0.063105 | 48.205% → 49.060% (ΔCI -0.125, +1.865pp) | 55.726% → 55.214% (ΔCI -1.432, +0.366pp) | No promotion |
| receptions / home | 1204 / 195 / 48 | -0.00017667 [-0.00041813, +0.00006619] | -0.00032922 [-0.00084990, +0.00019356] | 0.069192 → 0.069352 | 48.205% → 48.034% (ΔCI -0.820, +0.429pp) | 55.726% → 55.897% (ΔCI -0.179, +0.554pp) | No promotion |
| receptions / new_team | 0 / 0 / 0 | unavailable | unavailable | unavailable | unavailable | unavailable | No promotion |
| receiving_yards / recent_stat | 236 / 125 / 35 | +0.00233771 [-0.00591884, +0.01064542] | +0.00515666 [-0.01202476, +0.02237219] | 0.085830 → 0.080838 | 39.407% → 39.407% (ΔCI +0.000, +0.000pp) | 60.593% → 60.593% (ΔCI +0.000, +0.000pp) | No promotion |
| receiving_yards / opportunity_trend | 236 / 125 / 35 | +0.00464072 [-0.00042179, +0.00973524] | +0.01001182 [-0.00044888, +0.02047635] | 0.085830 → 0.066184 | 39.407% → 39.407% (ΔCI +0.000, +0.000pp) | 60.593% → 60.593% (ΔCI +0.000, +0.000pp) | No promotion |
| receiving_yards / snap_trend | 236 / 125 / 35 | +0.00243955 [-0.00132497, +0.00646042] | +0.00542652 [-0.00234244, +0.01375341] | 0.085830 → 0.097874 | 39.407% → 39.407% (ΔCI +0.000, +0.000pp) | 60.593% → 60.593% (ΔCI +0.000, +0.000pp) | No promotion |
| receiving_yards / target_share_trend | 236 / 125 / 35 | +0.00496621 [+0.00012822, +0.01009526] | +0.01071857 [+0.00061575, +0.02147701] | 0.085830 → 0.053191 | 39.407% → 39.407% (ΔCI +0.000, +0.000pp) | 60.593% → 60.593% (ΔCI +0.000, +0.000pp) | No promotion |
| receiving_yards / opponent_position | 277 / 149 / 43 | -0.00036731 [-0.00215283, +0.00137317] | -0.00081219 [-0.00453836, +0.00276810] | 0.087526 → 0.117171 | 40.433% → 40.433% (ΔCI +0.000, +0.000pp) | 59.567% → 59.567% (ΔCI +0.000, +0.000pp) | No promotion |
| receiving_yards / rest | 277 / 149 / 43 | -0.00144822 [-0.00365037, +0.00047703] | -0.00338510 [-0.00819783, +0.00083627] | 0.087526 → 0.093244 | 40.433% → 40.433% (ΔCI +0.000, +0.000pp) | 59.567% → 59.567% (ΔCI +0.000, +0.000pp) | No promotion |
| receiving_yards / home | 277 / 149 / 43 | +0.00042975 [-0.00111558, +0.00195811] | +0.00084526 [-0.00237779, +0.00404302] | 0.087526 → 0.086576 | 40.433% → 40.433% (ΔCI +0.000, +0.000pp) | 59.567% → 59.567% (ΔCI +0.000, +0.000pp) | No promotion |
| receiving_yards / new_team | 0 / 0 / 0 | unavailable | unavailable | unavailable | unavailable | unavailable | No promotion |
| rushing_yards / recent_stat | 95 / 72 / 27 | -0.00668474 [-0.01519006, +0.00264078] | -0.01584679 [-0.03398734, +0.00399257] | 0.137886 → 0.127410 | 52.632% → 52.632% (ΔCI +0.000, +0.000pp) | 47.368% → 47.368% (ΔCI +0.000, +0.000pp) | No promotion |
| rushing_yards / opportunity_trend | 95 / 72 / 27 | -0.00095783 [-0.01192959, +0.01026979] | -0.00329458 [-0.02684118, +0.02092971] | 0.137886 → 0.121228 | 52.632% → 52.632% (ΔCI +0.000, +0.000pp) | 47.368% → 47.368% (ΔCI +0.000, +0.000pp) | No promotion |
| rushing_yards / snap_trend | 95 / 72 / 27 | +0.00568364 [-0.00397587, +0.01506626] | +0.01028499 [-0.01213218, +0.03142359] | 0.137886 → 0.113684 | 52.632% → 52.632% (ΔCI +0.000, +0.000pp) | 47.368% → 47.368% (ΔCI +0.000, +0.000pp) | No promotion |
| rushing_yards / target_share_trend | 95 / 72 / 27 | +0.00468275 [-0.00578052, +0.01516325] | +0.00941750 [-0.01444262, +0.03277781] | 0.137886 → 0.126142 | 52.632% → 52.632% (ΔCI +0.000, +0.000pp) | 47.368% → 47.368% (ΔCI +0.000, +0.000pp) | No promotion |
| rushing_yards / opponent_position | 116 / 87 / 31 | +0.00152433 [-0.00314774, +0.00603889] | +0.00298659 [-0.00701376, +0.01253355] | 0.112513 → 0.101881 | 49.138% → 49.138% (ΔCI +0.000, +0.000pp) | 50.862% → 50.862% (ΔCI +0.000, +0.000pp) | No promotion |
| rushing_yards / rest | 116 / 87 / 31 | +0.00193593 [-0.00696620, +0.01147022] | +0.00320569 [-0.01560457, +0.02309267] | 0.112513 → 0.103956 | 49.138% → 49.138% (ΔCI +0.000, +0.000pp) | 50.862% → 50.862% (ΔCI +0.000, +0.000pp) | No promotion |
| rushing_yards / home | 116 / 87 / 31 | -0.00338543 [-0.00981219, +0.00343366] | -0.00945666 [-0.02343091, +0.00518780] | 0.112513 → 0.088201 | 49.138% → 49.138% (ΔCI +0.000, +0.000pp) | 50.862% → 50.862% (ΔCI +0.000, +0.000pp) | No promotion |
| rushing_yards / new_team | 0 / 0 / 0 | unavailable | unavailable | unavailable | unavailable | unavailable | No promotion |

For fixed contracts, realized hit rates are unchanged by probability adjustment. D_PRIMARY_RESULTS.json records fixed-hit before/after separately for More/Less, all loss levels and deltas, CI bounds, exact date ranges and reliability. Unaffected/no-data cells have unavailable metrics; they are not zero-gain successes. D_PREDICTIONS.json preserves per-row forecasts and training maximum dates. D_RESULTS.json is the all-date auxiliary diagnostic and includes the invalid-for-family-selection 2024 test period; use D_PRIMARY_RESULTS.json for the table above.

## Missing / previously failed features — no promotion

- Teammate injury/WR1-out redistribution: already a live vacated adjustment; no timestamp-certified historical injury/publication and adjustment replay. Prior situational family had 0/207 survivors, including injury/context; no identical recipe rerun. Eligible new test n/games/dates=0/0/0, Brier/LL CIs, ECE, hit comparisons unavailable.
- Actual routes: unavailable in cached round2 feature panel; snap×dropback proxy is already used live and is not measured route participation. n/games/dates=0/0/0 for actual-route test; metrics unavailable.
- Game total/spread/implied total: existing live inputs, but historical nflverse closing values lack capture-time provenance. Previous round2 had 0/22 survivors. No hindsight line substitution. New timing-certified test n/games/dates=0/0/0, metrics unavailable.
- Weather/roof: no issued-before-capture wind, precipitation, temperature or roof-status receipts. Realized weather/modern archive observations cannot certify a pregame forecast. Old T-WIND +4.9% ROI on 242 bets, p=.22, 2025+ -9.4%, was a failed realized-weather proxy; not repeated. New valid weather cohort n/games/dates=0/0/0, metrics unavailable.
- Travel: previous factor study had no survivor across its 207 tests; clock rush proxy +11.4% on 156 contracts / 56 games, p=.050, did not survive family adjustment. No retuned itinerary/clock recipe. Rest is tested separately above; actual team itineraries unavailable.
- Current QB change: final actual starter in games CSV is hindsight, and prior-game QB experience is a different already studied feature. No pregame announcement receipts: n/games/dates=0/0/0, metrics unavailable.
- Passing-yard/TD props: weekly outcomes exist, but retained historical exact-contract cache has zero passing/TD markets. Saved current-history passing rows are descriptive only (two games total). No pseudo-lines or synthetic TD rows. Valid incremental test cohort n/games/dates=0/0/0, metrics unavailable.
- 2026 movers: no new 2026 exact-strike OOF contract panel; saved live forecasts have two games. Historical new-team diagnostic is reported explicitly above; no 2026-mover validation claimed. Its indicator has no effective variation in the retained eligible cohort because the incumbent requires three same-team prior appearances; zero affected rows is not evidence that trades do not matter.

## CFB — same standard, missing model and validation panel

No native CFB prop model, CFB daily payload, graded CFB event in master or CFB historical prop market exists in these sources. CFB third-party game boards under outside_models and an assumed 16-point margin SD do not constitute a calibrated prop model. This is not a validated market-copy baseline either. No honest calibrated baseline can be validated from these inputs. Each requested CFB feature (form, participation, injury usage, defense, game script, weather, rest/travel, home, transfer, QB) has n/games/dates=0/0/0; OOS Brier/log-loss gains/CIs, before/after ECE/decile reliability and topN hit-rate comparisons are unavailable. None promoted.

To unblock: retain multi-season exact player/game identities and actual prop outcomes, exact lines and both sides' pregame forecasts/quote timestamps, dated roster/transfer/QB/injury evidence, and publication-time-safe game-line/weather forecasts. Outcome-only logs cannot create missing historical strikes or current-incumbent predictions. CFB weather and game-script priority remains explicit once those inputs exist.

## History and prior-art audit

D_PRIOR.txt contains the required search across NEGATIVE_RESULTS, CHANGELOG and all prior loop summaries. Previous projection-v4 NFL gains vs market were receptions LL -0.04429 [-0.06530,-0.02327], receiving yards -0.02572 [-0.04639,-0.00505], rushing yards -0.07680 [-0.12706,-0.02655], all failures; those recipes were not revived. This wave pivots to fixed model-error increments against retained selected-family raw probabilities. No claim the earlier measured dead ends were flawed. Legacy models/nfl.py already uses L3/L8; it is not the current list model. D_PATH_AUDIT.md traces current paths and every requested gap.

D_COVERAGE.json inventories all data/*.db schemas (all opened URI mode=ro), 41,038 historical graded exact contracts, projection_v4, accuracy, legacy backtest, factor results, prediction payloads and iteration-ledger candidates. The full prior-season weekly/snap logs enter strictly lagged features. Oct29 final has 232 NFL board contracts / one game / 215 binary rows, overlapping source snapshots/pick_log; it is not extra independent history. D_SAVED_FORECASTS.json inventories all available graded pregame saved Model records from pick_log and immutable snapshots; D_SAVED_METRICS.json gives descriptive archived raw-model reliability and loss by market/side. Model versions vary and these are not certified current-incumbent OOS results. A minimum of 20 earlier games cannot be met on either current-history date.

## Validation and constraints

Research implementation has unit tests for training-only offset use, bounded corrections, constant-feature identity, within-game bootstrap cancellation and decile boundaries. Full-suite final result is appended below. No DB, frozen list, real bet record, Oct30 live_snipe workspace, routine/cron or running service was modified. No network, paid API, orders/RFQs/authenticated calls, process restart/kill, commit or push. NEGATIVE_RESULTS receives dated append-only entries; no PROMOTED changelog line is appropriate.

## Exact files changed

See D_FILES_CHANGED.txt (only Wave D created/modified files), also embedded below after validation. Existing concurrent changes remain outside this manifest.

Final verification, 2026-10-30 16:20 PT (well before 22:30 PT hard stop):

```text
python3 -m pytest -q tests/ -p no:cacheprovider
1623 passed, 1 skipped, 58 subtests passed in 95.26s (0:01:35)
```

21 feature/market primary cohorts scored, three new-team cohorts had no affected rows. 840 More/Less before/after reliability decile records. Every saved candidate train_max_date is earlier than its test PT date; primary diagnostic dates are in NFL season2025. Only receiving-yards target-share trend has both diagnostic loss CIs above zero: Brier +0.00496621 [0.00012822,0.01009526], LL +0.01071857 [0.00061575,0.02147701], n236/g125/d35, ECE .085830→.053191. More hit39.4068%→39.4068%, Less60.5932%→60.5932%; top20 selects all236 available contracts, so unchanged selection is mechanical, not evidence of a production board improvement. This remains NO PROMOTION because exact CURRENT incumbent comparison is unavailable and architecture holdouts were reused.

- `research/NEGATIVE_RESULTS.md`
- `research/loop_runs/form_audit_2026-10-30/D_COVERAGE.json`
- `research/loop_runs/form_audit_2026-10-30/D_FILES_CHANGED.txt`
- `research/loop_runs/form_audit_2026-10-30/D_INVENTORY.json`
- `research/loop_runs/form_audit_2026-10-30/D_PATH_AUDIT.md`
- `research/loop_runs/form_audit_2026-10-30/D_PREDICTIONS.json`
- `research/loop_runs/form_audit_2026-10-30/D_PREREG.md`
- `research/loop_runs/form_audit_2026-10-30/D_PRIMARY_RESULTS.json`
- `research/loop_runs/form_audit_2026-10-30/D_PRIOR.txt`
- `research/loop_runs/form_audit_2026-10-30/D_PYTEST_final.log`
- `research/loop_runs/form_audit_2026-10-30/D_PYTEST_initial.log`
- `research/loop_runs/form_audit_2026-10-30/D_RELIABILITY.csv`
- `research/loop_runs/form_audit_2026-10-30/D_RESULTS.json`
- `research/loop_runs/form_audit_2026-10-30/D_RUN.log`
- `research/loop_runs/form_audit_2026-10-30/D_SAVED_FORECASTS.json`
- `research/loop_runs/form_audit_2026-10-30/D_SAVED_METRICS.json`
- `research/loop_runs/form_audit_2026-10-30/D_SUMMARY.md`
- `research/loop_runs/form_audit_2026-10-30/D_VALIDATION.json`
- `research/loop_runs/form_audit_2026-10-30/d_audit.py`
- `research/loop_runs/form_audit_2026-10-30/d_finalize.py`
- `research/loop_runs/form_audit_2026-10-30/d_inventory.py`
- `research/loop_runs/form_audit_2026-10-30/d_report.py`
- `tests/test_form_audit_d.py`
