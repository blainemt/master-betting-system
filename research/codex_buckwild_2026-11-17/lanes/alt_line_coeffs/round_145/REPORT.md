# Round 145 — exploratory NBA PRA interactions

## Head-coach review

Round 144's recent-form and opponent associations beat only a simple, unpriced baseline. They did not show that combining signals helps. This round tested interactions against their corresponding main-effects models on a separate historical game sample; neither round establishes a betting edge.

## NEEDS_FORWARD_DATA — tiny fatigue-by-form gain

The **exploratory, retrospective, unpriced** 2003–04 NBA monthly walk-forward scored 37,136 manufactured 15+ and 30+ points + rebounds + assists events across 955 games. Complementary YES/NO events are counted once; orientation identifies the side favored by baseline probability, not an independently selected contract. Negative deltas favor adding the interaction. Intervals resample whole games; p-values use Holm across four planned interaction-by-score comparisons. Intervals are pointwise, not multiplicity-adjusted.

| Interaction | Log-loss difference [95% game-clustered CI]; Holm p | Brier difference [95% game-clustered CI]; Holm p |
|---|---:|---:|
| Back-to-back × recent PRA form | −0.00001101 [−0.00001693, −0.00000473]; 0.0020 | −0.00000289 [−0.00000483, −0.00000094]; 0.0090 |
| Opponent PRA allowed × baseline-favorite orientation | −0.00003417 [−0.00008936, +0.00002135]; 0.4798 | −0.00001021 [−0.00003302, +0.00001116]; 0.4798 |

The fatigue interaction met the preregistered criterion on both scores, but the absolute gain was tiny: main-effects versus interaction log loss was 0.36821245 versus 0.36820145, and Brier 0.11497716 versus 0.11497427. Its final-fold log-odds interaction coefficient was +0.0400, with conditional training-game bootstrap 95% CI [+0.0219, +0.0581]. The matchup interaction did not survive either score test; main versus interaction log loss was 0.36620034 versus 0.36616617 and Brier 0.11478983 versus 0.11477962. Its final-fold coefficient was +0.0134 [−0.0245, +0.0516]. Each coefficient interval used 200 successful training-game refits. Coefficients are associations, not causal effects or percentage-point changes.

The archive contained 23,894 valid recorded appearances in 1,189 mapped games before history and evaluation eligibility. Folds ran December through April, trained strictly on earlier months with a two-day lag for historical feature inputs. The baseline is a simple prior-appearance normal model, not the production model. Opponent PRA allowed mixes pace, points, rebounds, assists, availability and incomplete box scores. The schedule proxy may miss games; archive receipt and revision times are unauthenticated. Forecasts condition on appearance and do not model DNPs, actual listings or settlement. Score intervals condition on fitted forecasts and omit refitting, repeated-player, team and date dependence, and the wider adaptive research search. The historical dataset is exposed, not a blind prospective validation.

No authenticated contemporaneous Kalshi asks, fills or compatible settlement terms were supplied. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV cannot be estimated. No ticket was built, no model promoted and no live wiring changed. A stronger frozen baseline and independently timestamped, price-matched prospective data are needed to assess practical value.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `fcc6d7578` and the exploratory look registered before retrieving outcome data. The [scorer](study.py), [synthetic checks](test_study.py), and planned registration were committed as `28f3e92ba` before the single scoring run; all four checks passed. [Results](results.json), the selected archive and [look records](LOOK_RECORDS.jsonl) preserve folds, hashes and custody. The implementation strictly filters the 2004 season before an in-memory season-label remap required by R144's fixed-season assembler; this does not mix seasons. The shared ledger has unrelated working-tree changes, so this round appended its own records without committing other lanes' edits. These two interaction families and this sample each have one identified scored look; the three-look family cap applies across seasons and windows. Next seek prospective, price-matched validation when its existing gates permit, rather than treating this historical association as an executable edge.
