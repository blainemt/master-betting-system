historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# daex247_01160_00-llmr-cla-832 — CLA-832 failure-mode and post-mortem review (pass 3 follow-through on CLA-797)

## 1. Verdict, scope and data

**NO NOMINATION — 40 predeclared per-sport variants: 14 `KILLED_TRAIN_NONPOSITIVE`, 9 `KILLED_TEST_NONPOSITIVE`, 8 `KILLED_HOLDOUT_NONPOSITIVE`, 9 `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT`, 0 nominated.** Every variant is quote-only and predeclared before split evaluation; no fitted probability model, no cross-sport parameter, and no live action exist. The verified public leg file has no `*PROT` marker, no ticket IDs, no order/fill clock, no injury/teammate-news fields, no `protected_picks`, no book polls, and no in-play flag; the named derived settled-ticket exports are absent from this bundle. Therefore actual CLA-797 Dec 25–26 tickets cannot be reread here. This pass extends CLA-797 with new out-of-sample tests of the implementable quote-only pieces across the five present core sports, plus two-sided block/pass counterfactuals and a synthetic exact-16 Dabble selector.

- **Source used:** full public local dataset `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; **full-file SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` verified** before features. Fallback not used; no network retrieval.
- **Derived-input audit:** all six named sources are absent locally (`research/claude_architect/reports/cla-797_implementation_prototype_follow_through_on_report_cla_767_li.md`, `research/claude_handoff/real_tickets_export.csv`, `research/claude_handoff/real_ticket_legs_export.csv`, `data/real_kalshi_combos.jsonl`, `research/loss_autopsy/legs_all.jsonl`, `data/real_bets`); none was used. The CLA-797 text embedded in the brief is the only prior-report input. No SQLite/protected database, WAL/SHM, recorder, port 8787, credentials, or live production model was touched.
- **Strict sport isolation:** after checksum verification, rows were partitioned by `sport`; each core-six sport was parsed, split, baselined, variant-tested, and Dabble-selected separately. No row, fitted parameter, calibration, ranking, or backtest pools sports. **50,022 source rows: NBA 13,615 / NCAAB 17,478 / NCAAF 10,816 / NFL 5,910 / NHL 2,203; MLB absent.** No other sports exist. All retained dates are `2026-08-27..2026-12-26` and `<=2026-12-26`; asks are `.85-.95` inclusive.
- **Split rule:** train `<=2026-09-30`; test `2026-10-01..2026-11-30`; historical holdout `2026-12-01..2026-12-26`. Entry=ask; fee per contract `0.07*P*(1-P)` with P=ask dollars, **NOT ×100**; profit=`outcome_hit-ask-fee`; stakes in plain dollars per contract.
- **Ticker validation:** per-sport regex `^KX(SPORT)(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-`; NBA `^KXNBA…`, NFL `^KXNFL…`, NHL `^KXNHL…`, NCAAB `^KXNCAAMB…`, NCAAF `^KXNCAAF…`. **Only mismatch:** **2,260 NFL `KXNFLRECYDS-*` rows discarded** (`RECYDS` is not an allowed token). All other retained rows: 0 mismatches, 0 other discards. No mismatched row enters any feature/statistic/model/test.

| Sport | Raw rows | Valid used | Mismatch / discards | Train / Test / Holdout rows | Games T/Te/H | Dates T/Te/H | Player rows T/Te/H | YES props T/Te/H | Game rows T/Te/H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 13,615 | 13,615 | 0 / 0 | 0 / 4,657 / 8,958 | 0/248/145 | 0/33/22 | 0 / 0 / 6,105 | 0 / 0 / 2,048 | 0/4,657/2,853 |
| NFL | 5,910 | 3,650 | 2,260 / 2,260 | 234 / 2,913 / 503 | 7/64/39 | 2/27/12 | 234 / 2,913 / 0 | 26 / 412 / 0 | 0/0/503 |
| NHL | 2,203 | 2,203 | 0 / 0 | 0 / 702 / 1,501 | 0/232/141 | 0/32/19 | 0 / 0 / 1,059 | 0 / 0 / 1 | 0/702/442 |
| NCAAB | 17,478 | 17,478 | 0 / 0 | 2,004 / 9,644 / 5,830 | 1,115/1,168/729 | 132/28/19 | 0 / 0 / 0 | 0 / 0 / 0 | 2,004/9,644/5,830 |
| NCAAF | 10,816 | 10,816 | 0 / 0 | 523 / 10,293 / 0 | 362/944/0 | 15/43/0 | 0 / 0 / 0 | 0 / 0 / 0 | 523/10,293/0 |
| MLB | 0 | 0 | 0 / 0 | 0 / 0 / 0 | 0/0/0 | 0/0/0 | 0 / 0 / 0 | 0 / 0 / 0 | 0/0/0 |

- **Coverage / structural split shifts:** NBA test is 100% game markets while all 6,105 player rows (2,048 YES, 4,057 NO) are holdout-only. NFL train/test are 100% player props while holdout is 100% game markets. NHL player props are holdout-only (1 YES / 1,058 NO). NCAAB and NCAAF have zero player props, so no player-market cells exist; NCAAF has zero holdout rows. No sport has an all-split player-market test except NFL (no holdout player) and none supports a cross-sport calibration transfer.
- **Duplicate exposure:** NBA 393 multi-leg games, max 95 legs/game, 100% multi-leg rows, 393 both-sides, 0 duplicate tickers; NFL 108 multi, max 61, 99.95%, 108 both, 0 duplicate tickers; NHL 373 multi, max 19, 100%, 365 both, 0 duplicate; NCAAB 2,720 multi, max 17, 98.33%, 2,685 both, 7 duplicate tickers; NCAAF 1,081 multi, max 18, 97.92%, 988 both, 9 duplicate tickers. Same-game correlation is severe in every sport; game/date-clustered SEs below.
- **No sharp odds / devig / fitted models / live order data:** `sharp_odds_available=false`, `devig_performed=false`, `calibration_model_fitted=false`, `observed_ticket_or_fill_data_available=false`. All proxies are Kalshi quote-only; no bets, orders, RFQs, code changes, daemon restarts, commits beyond this lane deliverables, or pushes.

## 2. Prior CLA-797 claims versus what this pass can verify

The embedded CLA-797 report is sealed to Dec 25–26 ticket/legs and reports: placement clock recoverable on 92.7% of graded ticket-legs (`logged_at_pt` up to 19 minutes late); *PROT YES under 96c 83.0% vs ask 88.0 (z −2.69) and 45/45 at 96c+ (20/20 in play); in-play shortfall did not replicate (+1.2pp, n50); S767-1 unabsorbed news NO ceilings pooled 14 legs/5 misses; injury record missing on 60.2% and never timed; `protected_picks` off on 32/65 tickets; 65 tickets all rebuild, 29/59 losers missed only blocked legs; Dec 26 Dabble 16 selected 16, hit 15 vs expected 14.7. Those are **embedded claims, not re-verified here** because the six derived inputs are absent. The public 50,022-row leg file cannot reproduce them: it contains no `*PROT` suffix/flag, no combo tickets, no placement clock, no injury/teammate stamps, no `protected_picks`, no book polls, no ask above `.95`, and no in-play rows.

The implementable extension is therefore quote-only and explicitly proxy-labelled. It tests whether the same failure-mode directions appear out of sample across the five present sports and whether two-sided block/pass accounting supports a broad rule.

## 3. New wave1160 predeclared variants and verdict gate

Eight new variants per present sport (`w1160_<sport>_<key>`, 40 total), all predeclared before split results and using only quote/ticker/family/timing fields (never outcomes):
1. `g0_yes_prop_under96_proxy`: player prop, side YES, ask `< 0.96` (all YES props; broad proxy for CLA-797 G0 because `*PROT` is unavailable).
2. `g0_legal_proxy_exclude_yes_props`: everything except YES player props (conservative legal proxy because protected status cannot be verified).
3. `right_tail_yes_floor_ge93`: YES player prop, ask `>= 0.93` (96c+ is outside this source).
4. `no_ceiling_ask_ge93`: NO player prop, ask `>= 0.93`.
5. `extreme_tail_game_ask_ge93`: game Spread or Total, ask `>= 0.93` (independent game-booster proxy).
6. `g2_tight_quote_le8c`: `bid > 0` and `ask-bid <= 0.08` (CLA-797 G2 two-sided width).
7. `g3_early_quote_le150m`: `quote_minutes_before_start <= 150` (freshness/timing proxy).
8. `dabble16_top_ask`: per sport/date exactly 16 legs selected by ask descending, max 1 per player, max 3 per game; dates with fewer than 16 feasible legs are skipped and classified `fill_ok=false`.

**Verdict gate:** game/date-clustered SE with finite-sample correction, larger reported; naive SE recorded; 95% normal CI. `KILLED_TRAIN_NONPOSITIVE` if train n>=5 with cluster SE and mean profit <=0; `KILLED_TEST_NONPOSITIVE` if test adequate and mean<=0; `KILLED_HOLDOUT_NONPOSITIVE` if holdout adequate and mean<=0; otherwise insufficient unless train/test/holdout all adequate, positive, and both test/holdout CI lower >0; nomination additionally requires being that sport's training-selected leader (train-max mean among train-adequate; ties lower index). No sport produced a nominated variant.

## 4. Baselines and variant results by sport

**Baselines (all retained rows; n, hit / ask / mean profit / Brier-ask, reported cluster SE):**

| Sport | Train | Test | Holdout |
|---|---|---|---|
| NBA | n0 | n4,657 .8873 / .9066 / -.0252 / .0997, SE .00836 (game) | n8,958 .8942 / .9019 / -.0139 / .0939, SE .00623 (date) |
| NFL | n234 .8974 / .9091 / -.0173 / .0920, SE .02794 (game) | n2,913 .9077 / .9061 / -.0043 / .0828, SE .00815 (date) | n503 .9066 / .9039 / -.0033 / .0836, SE .02077 (game) |
| NHL | n0 | n702 .9017 / .8934 / +.0017 / .0879, SE .01159 (game) | n1,501 .8881 / .8975 / -.0158 / .0994, SE .01034 (game) |
| NCAAB | n2,004 .8797 / .8984 / -.0249 / .1041, SE .01066 (date) | n9,644 .8837 / .9064 / -.0286 / .1023, SE .00657 (date) | n5,830 .8925 / .9059 / -.0193 / .0954, SE .00565 (game) |
| NCAAF | n523 .8987 / .9035 / -.0109 / .0900, SE .02389 (date) | n10,293 .8728 / .9005 / -.0339 / .1108, SE .00546 (game) | n0 |

All populated baselines lose after fee except the small positive NHL test mean (`+.0017`, n702, CI `[-.0210,+.0244]`) which reverses to `-.0158` on holdout. Calibration residual hit−ask is positive only in NFL (train −1.16pp, test +0.16pp, holdout +0.27pp) and NHL test (+0.83pp); NBA/NCAAB/NCAAF are negative in every populated split. Brier-ask is `.083-.111`.

Per-sport variant table (`hit/ask/profit/Brier`; full counts, game/date SEs, naive SEs, CIs, calibration and total profit in `variant_ledger.csv`):

**NBA**

| Variant key (`w1160_nba_...`) | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| `g0_yes_prop_under96_proxy` | n0 | n0 | n2,048 .8940/.8958/-.0082/.0942 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `g0_legal_proxy_exclude_yes_props` | n0 | n4,657 .8873/.9066/-.0252/.0997 | n6,910 .8942/.9038/-.0156/.0938 | `KILLED_TEST_NONPOSITIVE` |
| `right_tail_yes_floor_ge93` | n0 | n0 | n383 .9138/.9391/-.0293/.0790 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `no_ceiling_ask_ge93` | n0 | n0 | n1,086 .9300/.9396/-.0135/.0653 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `extreme_tail_game_ask_ge93` | n0 | n1,669 .9137/.9401/-.0303/.0794 | n1,130 .9248/.9412/-.0202/.0698 | `KILLED_TEST_NONPOSITIVE` |
| `g2_tight_quote_le8c` | n0 | n4,657 .8873/.9066/-.0252/.0997 | n8,886 .8940/.9020/-.0141/.0940 | `KILLED_TEST_NONPOSITIVE` |
| `g3_early_quote_le150m` | n0 | n3,932 .8911/.9066/-.0213/.0964 | n8,744 .8936/.9014/-.0139/.0944 | `KILLED_TEST_NONPOSITIVE` |
| `dabble16_top_ask` | n0 | n368 .9266/.9495/-.0262/.0685 | n192 .9531/.9494/+.0004/.0448 | `KILLED_TEST_NONPOSITIVE` |

**NFL**

| Variant key (`w1160_nfl_...`) | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| `g0_yes_prop_under96_proxy` | n26 .8846/.8823/-.0049/.1043 | n412 .8956/.8848/+.0038/.0926 | n0 | `KILLED_TRAIN_NONPOSITIVE` |
| `g0_legal_proxy_exclude_yes_props` | n208 .8990/.9124/-.0189/.0904 | n2,501 .9096/.9096/-.0056/.0812 | n503 .9066/.9039/-.0033/.0836 | `KILLED_TRAIN_NONPOSITIVE` |
| `right_tail_yes_floor_ge93` | n1 1.0000/.9300/+.0654/.0049 | n24 .9167/.9404/-.0277/.0761 | n0 | `KILLED_TEST_NONPOSITIVE` |
| `no_ceiling_ask_ge93` | n92 .9348/.9416/-.0107/.0609 | n974 .9415/.9409/-.0033/.0551 | n0 | `KILLED_TRAIN_NONPOSITIVE` |
| `extreme_tail_game_ask_ge93` | n0 | n0 | n153 .9477/.9408/+.0030/.0497 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `g2_tight_quote_le8c` | n234 .8974/.9091/-.0173/.0920 | n2,909 .9075/.9061/-.0044/.0829 | n503 .9066/.9039/-.0033/.0836 | `KILLED_TRAIN_NONPOSITIVE` |
| `g3_early_quote_le150m` | n233 .8970/.9091/-.0178/.0923 | n2,910 .9076/.9060/-.0044/.0829 | n465 .8989/.9037/-.0108/.0896 | `KILLED_TRAIN_NONPOSITIVE` |
| `dabble16_top_ask` | n16 1.0000/.9469/+.0496/.0030 | n48 .9167/.9490/-.0357/.0777 | n32 .9375/.9500/-.0158/.0587 | `KILLED_TEST_NONPOSITIVE` |

**NHL**

| Variant key (`w1160_nhl_...`) | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| `g0_yes_prop_under96_proxy` | n0 | n0 | n1 1.0000/.8600/+.1316/.0196 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `g0_legal_proxy_exclude_yes_props` | n0 | n702 .9017/.8934/+.0017/.0879 | n1,500 .8880/.8976/-.0159/.0995 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `right_tail_yes_floor_ge93` | n0 | n0 | n0 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `no_ceiling_ask_ge93` | n0 | n0 | n269 .9108/.9388/-.0320/.0818 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `extreme_tail_game_ask_ge93` | n0 | n134 .9403/.9359/+.0002/.0564 | n81 .8765/.9367/-.0643/.1122 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `g2_tight_quote_le8c` | n0 | n702 .9017/.8934/+.0017/.0879 | n1,499 .8886/.8975/-.0153/.0991 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `g3_early_quote_le150m` | n0 | n589 .9015/.8929/+.0020/.0880 | n1,501 .8881/.8975/-.0158/.0994 | `KILLED_HOLDOUT_NONPOSITIVE` |
| `dabble16_top_ask` | n0 | n272 .8971/.9167/-.0249/.0920 | n176 .8920/.9374/-.0494/.0982 | `KILLED_TEST_NONPOSITIVE` |

**NCAAB**

| Variant key (`w1160_ncaab_...`) | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| `g0_yes_prop_under96_proxy` | n0 | n0 | n0 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `g0_legal_proxy_exclude_yes_props` | n2,004 .8797/.8984/-.0249/.1041 | n9,644 .8837/.9064/-.0286/.1023 | n5,830 .8925/.9059/-.0193/.0954 | `KILLED_TRAIN_NONPOSITIVE` |
| `right_tail_yes_floor_ge93` | n0 | n0 | n0 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `no_ceiling_ask_ge93` | n0 | n0 | n0 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `extreme_tail_game_ask_ge93` | n37 .7297/.9419/-.2160/.2434 | n3,294 .9153/.9405/-.0291/.0781 | n1,983 .9259/.9395/-.0176/.0689 | `KILLED_TRAIN_NONPOSITIVE` |
| `g2_tight_quote_le8c` | n1,779 .8926/.8999/-.0135/.0936 | n8,898 .8856/.9054/-.0257/.1007 | n5,655 .8937/.9058/-.0180/.0943 | `KILLED_TRAIN_NONPOSITIVE` |
| `g3_early_quote_le150m` | n1,996 .8798/.8984/-.0250/.1041 | n9,344 .8827/.9058/-.0290/.1031 | n5,313 .8914/.9058/-.0203/.0961 | `KILLED_TRAIN_NONPOSITIVE` |
| `dabble16_top_ask` | n784 .8929/.9180/-.0304/.0951 | n432 .9190/.9494/-.0338/.0753 | n304 .9046/.9486/-.0474/.0881 | `KILLED_TRAIN_NONPOSITIVE` |

**NCAAF**

| Variant key (`w1160_ncaaf_...`) | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| `g0_yes_prop_under96_proxy` | n0 | n0 | n0 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `g0_legal_proxy_exclude_yes_props` | n523 .8987/.9035/-.0109/.0900 | n10,293 .8728/.9005/-.0339/.1108 | n0 | `KILLED_TRAIN_NONPOSITIVE` |
| `right_tail_yes_floor_ge93` | n0 | n0 | n0 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `no_ceiling_ask_ge93` | n0 | n0 | n0 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| `extreme_tail_game_ask_ge93` | n81 .9506/.9370/+.0095/.0472 | n2,726 .9160/.9398/-.0277/.0774 | n0 | `KILLED_TEST_NONPOSITIVE` |
| `g2_tight_quote_le8c` | n466 .9077/.9029/-.0013/.0823 | n8,234 .8829/.8983/-.0217/.1026 | n0 | `KILLED_TRAIN_NONPOSITIVE` |
| `g3_early_quote_le150m` | n501 .9082/.9030/-.0009/.0819 | n10,175 .8729/.9001/-.0334/.1107 | n0 | `KILLED_TRAIN_NONPOSITIVE` |
| `dabble16_top_ask` | n96 .8750/.9368/-.0659/.1114 | n208 .9135/.9472/-.0372/.0799 | n0 | `KILLED_TRAIN_NONPOSITIVE` |

**Training-selected leaders (train only; none nominated):** NBA none (train0); NFL `w1160_nfl_dabble16_top_ask` (train n16, +$0.0496, test `-$0.0357`, holdout `-$0.0158`); NHL none (train0); NCAAB `w1160_ncaab_g2_tight_quote_le8c` (train n1,779, `-$0.0135`, test `-$0.0257`, holdout `-$0.0180`); NCAAF `w1160_ncaaf_extreme_tail_game_ask_ge93` (train n81, +$0.0095, test `-$0.0277`, holdout0). The NCAAF leader is an example of a train-positive small cell that reverses on test; NFL's leader is one 16-leg synthetic slate and reverses. No training-selected leader has positive test and holdout.

## 5. Two-sided counterfactuals: missed legs vs passed winners

Counterfactual for the broad G0 proxy: blocking all YES player props under 96c (the only available proxy; actual *PROT is unavailable). “Blocked misses avoided” are losing legs removed; “passed winners lost” are winning legs removed by the same block.

| Sport / split | All n (hits/misses) | Blocked n | Blocked hit / ask | Blocked winners lost | Blocked misses avoided | Blocked profit if kept | Passed n (hits/misses) | Passed total profit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA holdout | 8,958 (8,010/948) | 2,048 | .8940 / .8958 | 1,831 | 217 | -$16.82 | 6,910 (6,179/731) | -$107.54 |
| NBA test/train | no YES props | 0 | — | 0 | 0 | — | 4,657 (4,132/525) test | -$117.17 |
| NFL test | 2,913 (2,644/269) | 412 | .8956 / .8848 | 369 | 43 | +$1.55 | 2,501 (2,275/226) | -$14.03 |
| NFL train | 234 (210/24) | 26 | .8846 / .8823 | 23 | 3 | -$0.13 | 208 (187/21) | -$3.93 |
| NFL holdout | 503 (456/47) | 0 | — | 0 | 0 | — | 503 (456/47) | -$1.67 |
| NHL holdout | 1,501 (1,333/168) | 1 | 1.0000 / .8600 | 1 | 0 | +$0.13 | 1,500 (1,332/168) | -$23.89 |
| NHL test | 702 (633/69) | 0 | — | 0 | 0 | — | 702 (633/69) | +$1.21 |
| NCAAB train/test/holdout | 2,004 / 9,644 / 5,830 | 0 | — | 0 | 0 | — | same rows | -$49.96 / -$275.85 / -$112.53 |
| NCAAF train/test | 523 / 10,293 | 0 | — | 0 | 0 | — | same rows | -$5.71 / -$348.47 |

**Interpretation:** a blanket “block every YES prop under 96c” is not supported. In NBA holdout it removes only 217 misses while discarding 1,831 winners (net 1,614 more misses removed than winners lost; blocked set hit rate .8940 vs ask .8958, essentially the same as passed .8942 vs .9038); in NFL test it removes 43 misses and 369 winners while the blocked set is actually +$1.55 per contract if kept. The public file cannot isolate `*PROT`, so CLA-797's *PROT-specific deficit is not reproduced here and cannot justify a broad proxy. Passed legal-proxy rows still lose after fee in every populated test/holdout except NHL test (+$1.21), which reverses on holdout (-$23.89). The useful fix is exact protected-leg metadata (`is_prot`) and ticket-level block accounting, not a blanket all-YES block.

## 6. Dabble 16-leg accuracy, combo multiplier efficiency and priority findings

Synthetic Dabble selector (`dabble16_top_ask`): exactly 16 legs if feasible per date, top ask descending, max one leg per player, max three per game. Not actual Dabble slips; no parlays were placed or priced. All-16 ticket-level accuracy and calibration against product of asks:

| Sport | Split | Tickets (dates) | All-16 hits / rate | Mean product ask | Residual (pp) | Brier(product ask) | Mean leg hit rate | Selected leg mean profit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | Test | 23 (23) | 5 / .217 | .4365 | -21.92 | .2182 | .9266 | -$0.0262 |
| NBA | Holdout | 12 (12) | 5 / .417 | .4356 | -1.90 | .2435 | .9531 | +$0.0004 |
| NFL | Train | 1 (1) | 1 / 1.000 | .4170 | +58.30 | .3399 | 1.0000 | +$0.0496 |
| NFL | Test | 3 (3) | 0 / .000 | .4324 | -43.24 | .1871 | .9167 | -$0.0357 |
| NFL | Holdout | 2 (2) | 1 / .500 | .4401 | +5.99 | .2536 | .9375 | -$0.0158 |
| NHL | Test | 17 (17) | 2 / .118 | .2516 | -13.39 | .1209 | .8971 | -$0.0249 |
| NHL | Holdout | 11 (11) | 2 / .182 | .3610 | -17.92 | .1730 | .8920 | -$0.0494 |
| NCAAB | Train | 49 (49) | 17 / .347 | .2589 | +8.80 | .2371 | .8929 | -$0.0304 |
| NCAAB | Test | 27 (27) | 8 / .296 | .4362 | -13.99 | .2259 | .9190 | -$0.0338 |
| NCAAB | Holdout | 19 (19) | 2 / .105 | .4302 | -32.50 | .1980 | .9046 | -$0.0474 |
| NCAAF | Train | 6 (6) | 1 / .167 | .3557 | -18.90 | .1724 | .8750 | -$0.0659 |
| NCAAF | Test | 13 (13) | 3 / .231 | .4207 | -18.99 | .2139 | .9135 | -$0.0372 |

NBA skipped 20 dates, NFL 35, NHL 23, NCAAB 84, NCAAF 39 (not enough feasible legs under the caps). Every filled synthetic slip has 16 legs with 16 distinct leg slots; all-16 hit rates are far below 1.0 and in most test/holdout cells below the product of asks; NCAAB train over-performs (+8.8pp) then test/holdout collapse (−14.0pp, −32.5pp). This is a direct failure-mode warning against treating high-ask 16-leg slips as near-locks.

**Impact on brief priorities (measured, not hypothetical):**
- **Protected star floors / `*PROT`:** cannot be identified in the public file. Broad YES-prop under-96 proxy is not a repeatable loser (NBA holdout hit .8940 vs ask .8958, NFL test .8956 vs .8848); exact *PROT flag is required before enforcing the CLA-797 96c block. High-price YES floors ≥93c: NBA holdout .9138 vs .9391 (−$0.0293), NFL test .9167 vs .9404 (−$0.0277); no positive test/holdout evidence. Keep CLA-797's *PROT 96c gate only with exact flag, not as a blanket proxy.
- **Right-tail breakouts / high-price YES floors:** high-price NO ceilings and YES floors both sit below ask in NBA/NHL; NFL NO ≥93c is roughly at ask on test (.9415 vs .9409) but train/total profit negative after fee. No standalone breakout/ceiling rule qualifies; require calibrated p, not quote EV.
- **Independent extreme-tail game boosters:** high-ask Spread/Total ≥93c is not stable (NBA test −$0.0303, holdout −$0.0202; NHL test +$0.0002 then holdout −$0.0643; NCAAB test −$0.0291, holdout −$0.0176; NFL only holdout +$0.0030 with no train/test). Do not promote as an independent booster; it is a mix of game/date and correlation risk.
- **Dabble 16-leg accuracy:** synthetic top-ask selector often misses product calibration and all-16 rates; exact-16 refusal is correct, but selection needs a calibrated probability and diversity constraint, and ≥20 forward slates before promotion.
- **Combo multiplier efficiency:** high-price legs do not improve net profit: all populated test/holdout selected-leg means are ≤0 except NBA holdout +$0.0004 (n192) and NHL test +$0.0017 baseline; Brier ask does not translate into positive net. Multiplier should not be optimized on quote EV; rank by calibrated hit probability and account for same-game correlation.
- **Pre-bet / post-mortem auditing:** G2 tight width (`≤8c`) changed little (almost all rows) and G3 early (`≤150m`) did not rescue NBA/NHL/NCAAB/NCAAF; e.g. NBA early test −$0.0213 vs baseline −$0.0252 (still negative), NCAAF test −$0.0334 vs −$0.0339. The audit should fail closed on missing fields; it should not claim a hit-rate gain from quote-only gates.

## 7. Shadow-output schema and prototype interface

Prototype Python is `analyze.py` (`python3 -B` executes without third-party libraries). Per-sport shadow rows to emit from a real pre-bet/post-mortem event:

| Row schema | Required fields (all JSON/CSV; no secrets) |
|---|---|
| `cla832.leg_audit.v1` | `schema, sport, date, game, player, kalshi_ticker, side, is_player, is_yes_prop, is_prot (true/false/null), ask, bid, mid, spread_c, quote_minutes, placed_utc, placed_source, start_utc, start_source, lead_min, phase, g0_flags[], g1, g2, p_leg, g3_injury_status, g3_fetched_utc, teammates_out_20min[], g3b, s767_1, g4_book_check, g_final, replace_rule, action="NONE", outcome_y, hit, fee, profit, split` |
| `cla832.ticket_audit.v1` | `schema, ticket_id, sport, date, n_legs, exactly_16, protected_picks, pp_flag, placed_utc, placed_source, n_block, n_pass, blocked_legs[], passed_winners[], blocked_misses_avoided[], passed_missed_legs[], predicted_product_p, all_hit_y, brier, action="NONE"` |
| `cla832.dabble16.v1` | `schema, sport, date, n_picked, fill_ok, rule, selected_legs[], product_ask, all16_hit, brier_product_ask, action="NONE"` |

Pseudocode for the new audit loop (strictly per sport; no pooling):

```python
for sport in CORE6:
    rows = verify_sha_then_filter_sport(full_rows, sport)          # discard all other sports/tickers
    rows = validate_ticker_regex(rows, sport)                      # exact allowed tokens; date<=2026-12-26
    for v in PREDECLARED_QUOTE_ONLY_VARIANTS:                     # 8 fixed variants, no outcomes in filters
        metrics[v] = evaluate_by_split(rows, v, entry="ask", fee=0.07*ask*(1-ask))
    train_leader[sport] = argmax_train_mean(train_adequate(metrics)) if any else None
    verdicts[sport] = verdict(metrics, train_leader[sport], cluster_se=max(game, date))
    write_leg_audit_and_ticket_shadow_rows(metrics, action="NONE") # no orders, no live action
```

**Promotion criteria (pre-registered, forward only):** a block/selection rule can be promoted only after forward shadow logging with real `is_prot`, placement clock, teammate stamps, `protected_picks`, and observed outcomes; exact per-sport chronological separation; game/date-clustered t-stat **≥ 3** on the target metric; hit-rate minus ask and Brier improvement vs ask with confidence support; positive net after fee in test and holdout; two-sided counterfactual accounting (misses avoided vs passed winners lost) must favor the rule; Dabble needs ≥20 forward slates with exact-16 all-hit rate inside the Poisson-binomial band and no cap relaxation; no cross-sport parameters. **No historical or proxy result here meets nomination; Blaine's approval is required before any live step.**

## 8. Leakage, duplicate, calibration, correlation and multiple-testing red-team

- **Leakage:** only the verified public file was used; all filters use quote/ticker/family/timing fields and are fixed before split scoring; synthetic Dabble selection sorts by ask only (never outcome); train leader/nomination uses train only; no `*PROT` or derived ticket files were fabricated. No cross-sport pooling or transfer. **Limitation:** public file is single-leg only and `*PROT`/ticket/injury/clock fields absent, so CLA-797's Dec 25–26 claims remain unverified here; no actual ticket-level counterfactual is claimed.
- **Duplicate exposure:** 100% (NBA/NHL) to 99.95% (NFL) multi-leg rows, max 95 legs/game; same-game both-sides pervasive; NCAAB/NCAAF have duplicate tickers (7 and 9). Game-clustered SEs are larger than naive in many cells; date-clustered SE can be larger in selected cells; no independent-leg assumption. The synthetic Dabble selector caps 3 per game and 1 per player but cannot remove same-game outcome correlation; all-16 Brier is descriptive only.
- **Calibration:** raw ask is not a calibrated fair probability. Hit−ask residual ranges from −2.53pp (NBA high-price YES floor) to positive small cells; Brier-ask `.055-.244` depending on selection. No fitted calibration model, no sharp odds/devig, no cross-sport model. Unbalanced splits (NBA/NHL player props holdout-only; NFL player props train/test vs game holdout; NCAAF no holdout) make any split contrast confounded.
- **Correlation / SEs:** every variant reports game and date cluster SE with finite-sample correction; the larger is reported in `variant_ledger.csv`. Small selected cells (e.g., NFL train n1, NCAAF/Dabble few tickets) have undefined SEs and are marked insufficient.
- **Multiple testing:** 40 predeclared variants, no adaptive outcome-based selection; training selection only among train-adequate variants per sport. No formal winner survives; no BH/FDR promotion claim is made. All cross-sport totals are administrative counts only, not pooled estimates.
- **No live action:** `action="NONE"` for every row; no bets, orders, RFQs, production edits, daemon restarts, DBs, secrets, or network requests. Research conclusion: **historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.**

## 9. Files and reproduction

- `analyze.py` — checksum-verified full-file locator, per-sport isolation/ticker validation, 8 predeclared variants × 5 present sports, chronological splits, clustered metrics, two-sided counterfactual, synthetic exact-16 Dabble selector, derived-input audit, JSON summary.
- `test_analyze.py` — deterministic tests for SHA/isolation/ticker/fee/splits, cluster/verdict/duplicate helpers, coverage/baseline/counterfactual values, all 40 variant rows/verdicts, synthetic Dabble, report LF/deliverables.
- `report.md` — this report.
- `variant_ledger.csv` — 40 variants, 83 fields each, per-sport split metrics/verdicts.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daex247_01160_00-llmr-cla-832/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/daex247_01160_00-llmr-cla-832 -p 'test_*.py' -v
```
