# IDEA-250: NFL served-p audit and a paper-only `min(served, scoutNB − 2pp)` check — Fri Dec 4, 2026

Paper only. No live cut, no live code change, no push. `snapshots.db` / `master.db` were not required for the numbers below (tickets, `k_legs.parquet`, and the already-built MR-29 holdout pickles). All times are America/Los_Angeles.

Files: `audit_and_score.py`, `results.json`, `feasibility_table.txt`, this REPORT.

## 0. Counterarguments first

1. **The 2026 window is too short.** Served-p outcomes exist for 8 NFL days / 18 games (Nov 15–29), and the Exp 191 A2 window is 7 days / 14 games (Nov 15–27). Every feasibility CI below is labelled **underpowered**. A 2pp-scale effect cannot be sized here.
2. **`min(served, scoutNB − .02)` is not a 2pp haircut on the 80%+ pool.** On that pool, scout-NB is already ~17pp below served, so the min almost always binds (≈95%) and cuts ~19pp. That is a model swap plus a 2pp nudge, not the live `NFL_FLOOR_HAIRCUT`.
3. **`min()` is biased down when the two estimates agree.** Across all joined legs, served and scout-NB have the same mean (~.47). Taking the minimum of two noisy peers lowers mean p by ~8pp and flips a near-zero gap into underconfidence. The interesting cell is the high-p slice, not the pooled book.
4. **Scout-NB is a book-anchored ladder, served p is a forecast PMF.** They can disagree because they are different models, not because one is a calibrated version of the other. Book no-vig itself ran 2–3pp overconfident on 2026 mains (MR-29).
5. **Historical tickets and the live Sunday path are not the same object as `k_legs`.** Ledger `model_p` is paper-trial served p after `serve_p_or_nan` (extremes at ≤.05 or ≥.95 dropped). Ticket receipts used several builders, some uncalibrated, some Platt, some with no p at all.

## 1. Path map — where the model p on real NFL ticket legs comes from

Universe: unique placed tickets in `data/real_kalshi_combos.jsonl` that have a legs file or inline legs with at least one `KXNFL*` contract. 42 tickets, 558 NFL ticket-leg occurrences (the same player-rung is counted once per ticket; unique ticker+side totals are in parentheses). Dates: Oct 29 and Nov 21–30, 2026. `research/real_kalshi` was not present. An earlier Nov 1 batch (`data/real_bets/kalshi_nfl_*_2026-11-01_*.json`, `model_source=NFL forecast conservative`) exists on disk but is not linked from the combo ledger (API backfill rows have empty legs), so it is not in the counts.

`scripts/daily_plan.py:list_a` is **not** the path that served almost any of these tickets. It prices only `PROP:player_receptions` (Kalshi `KXNFLREC`). Mean comes from `scripts/fit_nfl_floor_diagnostic.py:reception_mean`; shape is `engine/floor_cal.py:probability` (`nfl:receptions`, r=8, floors 1–5, Platt post-hoc when live; stack-eligible k=1,2,3 only). `engine/book_floor.py` has no NFL size, so Book-NB is None and Model % = floor_cal. The new 2pp cut (`NFL_FLOOR_HAIRCUT`, commit `c451d9eaf`) is applied there, after `book_floor.blended`, in `list_a` only. It is imported by `scripts/daily_plan.py` and `tests/test_daily_plan.py` and nowhere in Bet Placer.

Current Bet Placer (`research/live_snipe/dec03_hp/pool.py` + `build5.py`) is NBA+NHL only. `model_p` is `sum(pmf[k:])` then `models/serve_cap.py:serve_p_or_none`, then `engine/alt_ladder.py:cal_prob`. `build5.py` may *log* daily_plan `book_nb` / `model_incumbent` as diagnostics; it does not use them for selection and does not apply `NFL_FLOOR_HAIRCUT`. There is no Dec 6 NFL builder in `research/live_snipe/`.

Ledger / `k_legs` served p (used in section 3) is a third path: paper trial `_build_day_v15.py` calls `models/v2/runtime.py:probabilities` on the frozen `data/predictions/nfl_<date>_v4.json` or `nfl_<date>.json` PMF, marked `uncalibrated_raw_model=True`. `research/mass_search/build_data.py` then stores `serve_p_or_nan(raw)`. That is **not** daily_plan.

### Market → file:function → ticket-leg count

| Market | What it is | Function that set p on the receipts | Ticket-leg occurrences (unique ticker+side) |
|---|---|---|---:|
| `KXNFLRECYDS` | receiving yards | Almost all from the NFL forecast PMF in `data/predictions/nfl_*.json`, via different post-processors (see paths below). **Not daily_plan.** | 264 (170) |
| `KXNFLRSHYDS` | rushing yards | Same forecast-PMF family as rec yards. **Not daily_plan.** | 111 (68) |
| `KXNFLTD` | anytime TD | 65 uncalibrated `paper_model_p` from forecast quantiles (`nov28_scan/nfl1000x/cands.py`); 12 Blaine receipts with no p. **Not daily_plan** (and floor_cal has no TD market). | 77 (74) |
| `KXNFLPASSYDS` | passing yards | Forecast PMF family, same builders as yardage. **Not daily_plan** (`nfl:pass_yds` floors are empty). | 47 (28) |
| `KXNFLSPREAD` | spread / alt spread | Oct 29: `research/live_snipe/b29/score.py` (NormalDist around the book main). Later: 22 legs with no p (manual). **Not daily_plan.** | 24 (23) |
| `KXNFLREC` | reception floors | **The only daily_plan market on real tickets.** `list_a` → `floor_cal.probability` + `reception_mean`, dumped as `/tmp/b29_A.json` and read by `research/live_snipe/b29/score.py` (and c1/c3). 7 unique rungs on the Oct 29 CAR@GB game, including one 4+ (priced but not stack-eligible). | 14 (9) |
| `KXNFLGAME` | moneyline | Oct 29: book-implied ML in `b29/score.py`. Nov 29 live: `games_*.json` `p_home_win` in `nov29_live500x/build.py`. Others: no p. | 10 (9) |
| `KXNFLTOTAL` | total / alt total | `b29/score.py` NormalDist around the book total. | 6 (3) |
| `KXNFLPASSTDS` / `KXNFLRRYDS` | pass TDs / rush+rec yards | Manual receipts, no model p. | 3 + 2 |

Path totals across all 558 NFL ticket-leg rows:

| path_id | Occurrences | Code |
|---|---:|---|
| `forecast_quantiles_uncalibrated` | 171 | `nov28_scan/nfl1000x/cands.py` (`paper_model_p` from 99 quantiles); `nov29_live500x/build.py` (same). Four more Nov 26 legs are the same idea with `p_method=quantile-uncalibrated`. |
| `pmf_cal_blend` | 125 | `nov22_nfl/score.py` and `nov22_big`: exact PMF + `engine/cal_blend.py:cal_prob` (Platt, no price input), stamped `production nfl-p0-cv-selected exact pmf + cal_blend_v1 Platt`. |
| `no_model_p` | 100 | Blaine-manual or stripped receipts (Nov 27 rec-yds / TD / spreads, Nov 28 52-leg files, Nov 29/30 manual). |
| `pmf_tail_or_raw_slimmed` | 93 | Nov 28 big / alt-games / evening tickets. Builder scored in `nov28_big/score.py` (`tail_runtime.adjust` or raw); receipts kept only `model_p`. |
| `pmf_raw_uncalibrated` | 22 | Nov 25 / Nov 27 altparlay. `p_method=raw-uncalibrated`, `p == raw_p` (PMF, no Platt). |
| `pmf_tail_runtime` | 20 | `nov28_safe47` via `nov28_altparlay/score.py`: official dist + `engine/tail_runtime.py:adjust`. |
| `daily_plan_receptions` | 14 | Oct 29 only. See `KXNFLREC` above. Today's 2pp haircut would apply if this path were rerun; it did not exist on Oct 29. |
| `b29_gameline` | 9 | Oct 29 totals / spreads / ML in `b29/score.py`. Not floor_cal. |

## 2. Does `NFL_FLOOR_HAIRCUT` reach Sunday's yardage legs?

**No.** Verified.

- The switch lives only in `scripts/daily_plan.py:list_a` / `nfl_floor_haircut()`. Default 0.02; `NFL_FLOOR_HAIRCUT=0` disables it.
- `list_a` maps NFL Kalshi quotes through `{'PROP:player_receptions': 'receptions'}` only. `floor_cal_v1.json` has `nfl:reception_yds`, `nfl:rush_yds`, and `nfl:pass_yds` with `live=False` and empty floors, so even a one-line market add would not price them today.
- 14 of 558 historical NFL ticket-leg rows (2.5%) went through daily_plan, and all 14 were `KXNFLREC`. Zero yardage, zero pass yards, zero TDs.
- Sunday Dec 6 yardage, if built the way every NFL yardage ticket since Nov 21 was built, will get `models/v2/runtime.py:probabilities` (or a raw quantile/PMF sum in a `live_snipe` script) from `data/predictions/nfl_2026-12-06*.json`. That path does not read `NFL_FLOOR_HAIRCUT`.
- Current Bet Placer `dec03_hp` will not price them either: it does not subscribe to any `KXNFL*` series.

Sunday 1–3 catch floors would get the 2pp cut **only** if someone actually runs `daily_plan.list_a` for Dec 6 and uses that `model` field on the ticket. If they are scored from the forecast PMF, like the Nov 22–29 receipts, they will not.

## 3. Feasibility: `p_new = min(served, scoutNB − .02)` on 2026 `k_legs`

Served p = `k_legs.model_p` (paper-trial forecast PMF after `serve_p_or_nan`). Scout-NB = MR-29 frozen 2023–25 fit (`fits.json` `final`): line-keyed `NB_BUCK` for receiving and rushing yards, pooled `NB_POOL` (r=18.02) for receptions, anchored at the Pinnacle/Bovada no-vig main (`holdout_anchors.pkl`, `asrc=box` only). Threshold is the Kalshi floor. Yes-side p is the NB survival; no-side is one minus that.

Join: 5,052 NFL family rows in `k_legs` (receptions / rec yds / rush yds), 18 games, Nov 15–29. 4,241 have a served p (811 saturated / dropped by the cap). 4,753 join to a box-score book anchor (299 have no book main). Usable for `p_new`: **3,986 legs, 18 games, 8 days**. All of this is **underpowered**.

Exp 191 A2 reproduced exactly on the unjoined served table, Nov 15–27, p≥.80: yardage n=429 gap **−13.47pp** [−17.94, −8.86]; receptions n=149 **−11.70pp** [−20.77, −3.88]; rec yds n=305 **−15.35pp**; rush yds n=124 **−8.85pp**; pass yds n=47 **−17.01pp** (pass yds has no scout-NB fit, so it stops here).

Game-clustered bootstrap, B=2000, seed 20261204. Gap = hit − mean p (negative = overconfident). Brier improvement = served Brier − `p_new` Brier (positive = `p_new` sharper).

### Main table (UNDERPOWERED)

| Slice | n (games / days) | Bind rate | mean served → scout → p_new | gap served, pp [95% CI] | gap p_new, pp [95% CI] | Brier served → p_new |
|---|---:|---:|---|---|---|---|
| Nov 15–27, p≥.80 (ticket-like) | 546 (14 / 7) | 94.9% | .876 → .706 → .684 | −13.77 [−18.85, −9.00] | **+5.43 [−0.41, +11.51]** | .2103 → .1863 (+.0239) |
|   rec yds | 284 (14 / 7) | 95.1% | .878 → .709 → .687 | −16.69 [−23.85, −9.75] | +2.45 [−5.81, +10.68] | .2307 → .1976 |
|   receptions | 138 (14 / 7) | 92.8% | .876 → .661 → .639 | −12.20 [−21.78, −4.15] | +11.42 [+1.89, +20.94] | .1980 → .1905 |
|   rush yds | 124 (14 / 7) | 96.8% | .871 → .747 → .726 | −8.85 [−19.39, +1.34] | +5.60 [−3.99, +14.76] | .1773 → .1559 |
| Nov 15–29, p≥.80 | 640 (18 / 8) | 94.7% | .873 → .715 → .693 | −12.60 [−16.92, −8.48] | +5.37 [+0.38, +10.35] | .2037 → .1820 |
| Nov 15–29, YES only, p≥.80 | 104 (16 / 7) | 85.6% | .856 → .767 → .741 | −15.44 [−27.02, −4.31] | −3.94 [−15.86, +7.49] | .2308 → .2061 |
| All joined sides, Nov 15–29 | 3,986 (18 / 8) | 54.2% | .470 → .470 → .388 | −0.39 [−0.67, −0.11] | +7.85 [+6.35, +9.41] | .2116 → .2026 |

The YES-only p≥.80 cell is the closest to a ticket floor. There `p_new` lands near calibrated (−3.94pp) but the CI is 23pp wide on 104 legs / 16 games. Receptions in the two-sided p≥.80 pool overshoot the farthest (+11pp, CI excludes 0) because scout-NB is lowest there (.661 vs served .876).

A flat served−2pp cut (what `NFL_FLOOR_HAIRCUT` would do, and only on daily_plan reception floors) is a different and much smaller move than this swap. It was not scored as a substitute; it would leave the −13pp 2026 served gap almost intact.

## 4. Plain-English takeaway

The p that actually shows up on NFL tickets is almost never the daily_plan reception-floor number. It is the research NFL forecast (`nfl-p0-cv-selected` PMF or quantiles), sometimes raw, sometimes Platt- or tail-adjusted, and often uncalibrated. Daily_plan — and with it the new 2pp `NFL_FLOOR_HAIRCUT` — only priced 14 reception-floor legs, all on Oct 29. It does not price yardage at all, and it will not touch Sunday's receiving- or rushing-yard legs unless the ticket builder is changed to use `list_a` (which still cannot price those markets).

On paper, `min(served, scoutNB − 2pp)` is computable: book mains exist for nearly every 2026 `k_legs` player in the three families. On the 80%+ pool it would replace the forecast p with a much lower book-ladder p, wiping the ugly −13pp 2026 overconfidence and slightly improving Brier, but the same short sample then looks 5pp *underconfident* (CI on 14 games still includes 0 on the pooled cell, not on receptions). That is a feasibility finding, not a promotion rule. Do not add another live cut before Sunday. If a conservative paper number is wanted for Dec 6 yardage legs, treat them as uncalibrated forecast p and do not count them as 80% legs; the live 2pp haircut will not be applied to them.

Confidence: **high** on the path map and on the haircut not reaching Sunday yardage. **Low** on any numerical size of `p_new` (underpowered; 14–18 games).
