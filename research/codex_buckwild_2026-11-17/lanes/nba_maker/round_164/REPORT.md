# Head coach: a smooth tail fix still has to beat the price

Round 163 waited for college finals. Main R1208 then scored a tail cap, and NFL-props R163 scored an ask-anchored shrink; both lost to the ask on exposed dates. Both high-only corrections can jump at 90%. This round scores a monotonic alternative and checks what it does to 70–90%. It improves the raw tail forecast but still loses to the market and incumbent. **NOT_GO: do not promote.**

The [protocol](PREREG.md) was committed as `e2d9ac0c8` before this fit and score. Using the same Nov 21–27 paper-trial player-prop sources as R1208, train Nov 21–24 and test Nov 25–27. Both periods were already exposed; this is a chronological split, not a new independent OOS result. This deliberately tests a new method on a reused cohort and adds **zero independent forward legs**. It does not reconstruct the manager's separately graded Nov 29 sample of 103 high-band sides and 1,012 middle-band sides, which is one slate and may overlap protected studies. That source was not opened.

A single nondecreasing isotonic model was fit across all raw p ≥70% on **2,814 sides / 55 event-day keys / four dates**, with 2,203 wins. It maps the entire later >90% band to **84.33%**; monotonicity is within this common mapping at p ≥70%, not proof of a coherent joint distribution. The p=70% boundary may still jump because the rule leaves lower forecasts untouched. The incumbent uses today's engine parameters retrospectively, not verified historical production forecasts. The engine's `MODEL_CAP=0.95` is a fallback-to-ask threshold in applicable cells, not a universal p cap.

| Nov 25–27 fixed cohort | Sides / event-day keys | Wins | Mean raw / candidate / ask | Brier raw / candidate / ask / incumbent | Log loss raw / candidate / ask / incumbent |
|---|---:|---:|---|---|---|
| Raw >90% | 215 / 47 | 178 | 92.78% / 84.33% / 84.35% | .15792 / .14271 / .11959 / .11910 | .72179 / .46007 / .39573 / .39269 |
| 70–<80% | 1,175 / 49 | 877 | 75.10% / 74.45% / 76.17% | .18821 / .18908 / .17887 / .17925 | .56343 / .56556 / .53942 / .54021 |
| 80–90% inclusive | 1,097 / 49 | 915 | 84.51% / 80.56% / 83.39% | .13856 / .13914 / .13238 / .13264 | .45024 / .45174 / .43126 / .43182 |
| Combined 70–90% | 2,272 / 49 | 1,792 | 79.65% / 77.40% / 79.66% | .16424 / .16497 / .15642 / .15675 | .50878 / .51060 / .48719 / .48787 |

In the high band hit rate was **82.79%**, hit minus candidate **−1.54 percentage points** versus raw **−9.98 pp**; calibration alone does not establish an advantage. Candidate minus raw log loss is **−.26172** (game-key bootstrap 95% interval **[−.73639, +.02300]**); candidate minus ask is **+.06433 [+ .00108, +.15576]**, and candidate minus incumbent **+.06738 [+ .00427, +.15617]**. Positive means candidate is worse. The two preregistered tail log-loss comparisons have centered-bootstrap two-sided p/BH q of **.2192/.2192** versus raw and **.0424/.0848** versus ask. Those figures are descriptive only: earlier model searches, outcome exposure, nonindependent strikes and only three test dates prevent discovery or promotion claims. Resampling fixes the fitted model and omits training uncertainty. Event-day ticker keys are unverified physical-game proxies. Log loss clips p to [.001,.999], so raw log loss is not directly comparable to R1208's 1e−6 clipping.

The candidate shifts the 70–90% mean down to 77.40% against a 78.87% hit rate and slightly worsens its raw Brier and log loss. The neighboring band therefore offers no evidence of a useful trade-off. These numbers cover already-exposed selected candidate sides, not independent bets or a complete market census.

## Fee-aware paper selection

On the high band, the fixed preregistered policy selected **40 sides / 13 event-day keys / three dates**, winning **22**. At one hypothetical contract each, recorded asks plus rounded-up per-contract 7% fee give **−$5.85 on $27.85 cost, −21.01% ROI**. The exploratory game-key bootstrap 95% ROI interval is **[−38.06%, +3.02%]**. At ask +1 cent with recalculated fee: **−$6.18 on $28.18, −21.93%**, no rows excluded. The extra 40 cents in price is partly offset by a seven-cent fall in rounded fees. There are no verified fills or realized P&L here; quote timestamps, size, venue rules, and game identities were not independently authenticated. Multiple sides and rungs share outcomes.

Selected sports: NBA **7/21**, −$5.60 on $12.60; NFL **12/16**, −$0.74 on $12.74; NHL **3/3**, +$0.49 on $2.51. Each is tiny and exposed. The [machine-readable results](results.json) include each sport and market type, calibration, Brier/log loss, fixed full-band paper costs, and selection outcomes. For context the fixed high-band population, before candidate-based selection, hypothetically loses **$5.89 on $183.89**; changing probabilities does not change P&L on fixed sides.

## Next drill and readiness

R1209–1211 previously scored fatigue, recent-form and coaching proxies on just three later NFL games; all lost to the ask. They are exposed proxy tests, not a validated forward holdout or evidence about actual coaching causation. R803 remains formally **WAITING** for its original Dec 18 noon Pacific minimum and its finality, venue-rule and overlapping-seal conditions; it is not scored or retired. The Dec 2 college freeze awaits finals after its 8:00 AM Pacific first tip and its original identity and applicable seal gates. The next useful score is a newly settled, seal-disjoint cohort at real asks, with prequote forecast custody; no change to the model is warranted.

Parlay readiness this round: **0 new independent forward legs, 0 new paper 750x+ constructions, 0 authenticated maker payouts, 0 proven positive-EV tickets, 0 new hits**. A fair 750x/1000x gross payout requires joint win probabilities of **0.1333%/0.1000%** before costs; actual fill haircut and calibrated joint probability are unknown. No maker fill or adverse-selection test was performed in this redirected round.

Reproduce with `python3 -B .../round_164/score.py`; `verify.py` independently fits SciPy isotonic regression and reconciles training counts, tail and middle-band scores, selected rows, and fee/stress dollars. Input and parameter hashes are in the JSON. Shared scoreboard entry points to this report. No model, frozen list, prereg, protected process, sealed cohort or test set was changed. No bets, orders, RFQs, tickets or push.
