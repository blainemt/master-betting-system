# Why cal_p sits above the NHL-points hit rate, plus CURRENT 13 with/without the p>0.95 rows
Model Researcher, Dec 2 2026 ~3:35 PM PT. Paper-only, diagnostic. Nothing applied; no builder, cal_prob, DB or ticket touched.
Responds to research/blindspots/2026-12-02_hp-pool-nhl-points-yes-overpriced.md (309274da0) and pass 34.
Run order: t1_reproduce.py (writes /tmp/nhl_pts_yes.pkl) -> t1_decomp.py, t1_fitpop.py, t1_tickets.py, t1_walkforward.py, t2_current13.py. `*.out` are the outputs. Seeds 20261202 (Task 1) / 20261201 (Task 2, original seed).

## Task 1 — mechanism (confidence: high on the arithmetic, moderate on "why the ask is biased")

**Where the code is.** The HP pool (research/live_snipe/dec02_hp/pool.py:86) calls `engine.alt_ladder.cal_prob(mp, ask, 'nhl', 'PROP_player_points', P)`. This is NOT `engine/cal_blend.py` (that file is `live:false` and unused here). In alt_ladder.py:48-57 the NHL-props cell `nhl|prop` is the promoted "ask-anchored linear blend" (Nov 28, dbe84858f, `data/engine/alt_ladder_v1.json` -> `leg_prob["nhl|prop"] = {w: 0.35, model_cap: 0.95}`):

    cal_p = 0.35 * model_p + 0.65 * ask        (cal_p = ask if model_p >= 0.95 or <= 0.05)

I verified this identity on all 1,122 legs (max abs error 0.0). There is no intercept, no bins, no floor other than the 0.95 cap (0 of 1,122 NHL-points legs hit the cap), and no per-ask-bucket term. So by construction **cal_p − ask = 0.35 × (model − ask)**: it can never move more than 35% of the way from the ask toward the model.

**What it was fit on.** `data/paper_trial_*/days/*/leg_grades_*.json.gz`, NHL, graded win/loss, "pick-side" (per ticker the side with the larger model p; both sides' legs, 43% YES). Script calib_replication_2026-11-28/replicate.py. Reproduced here (t1_fitpop.py): n=5,034 legs, 16 nights (Nov 6-27), **100% player_points** (goals/assists/saves legs never made it into the graded fit set), best log-loss w = 0.35. The key `nhl|prop` is shared by all NHL props, but the data behind it is points only; the same 0.35 would be applied to goals/assists/saves with zero fit data (latent, not involved tonight). NBA has its own cell (w=0.13); NHL points does not share a bucket with another sport or stat. The fit window overlaps the diagnosed Nov 6-29 window (in-sample, not lookahead). Nov 28-30 are the only post-fit nights.

**Reproduced numbers** (k_legs, NHL points YES, ask 0.50-0.94, settled, Nov 6-29: n=1,122, 137 games; game-clustered 2,000-draw bootstrap):

| quantity | mean | 95% CI |
|---|---:|---|
| hit | 0.5455 | |
| ask | 0.5922 | |
| model_p | 0.5561 | |
| cal_p | 0.5795 | |
| hit − ask | −0.0467 | [−0.0815, −0.0138] |
| model − ask | −0.0361 | [−0.0405, −0.0316] |
| cal − ask | −0.0126 | [−0.0142, −0.0111] |
| hit − model | −0.0106 | [−0.0456, +0.0231] |
| hit − cal | −0.0341 | [−0.0675, +0.0003] |

**The 4.7 vs 2-3 pt gap, decomposed.** cal_p − hit = 3.41 pts = 0.65 × (ask − hit = 4.67) + 0.35 × (model − hit = 1.06) = 3.04 + 0.37.
1. **~89% (3.0 pts) is the ask's own bias imported through the 0.65 ask weight.** The raw model is only 1.1 pts above the hit rate (CI spans 0). It is the *ask* that is 4.7 pts too high. A blend anchored 65% on the ask inherits 65% of that bias.
2. **Only 1.26 pts of cal-below-ask on average, because the model sits just 3.6 pts below the ask and the weight is 0.35** (0.35 × 3.6). Tonight's 11 NHL legs: cal−ask −1.2 pts mean on Ab, −2.5 on Bb (that is the "2-3 pts" reading). The model is a worse fix than nothing for bias: model alone (+1.1) is closer to hit than cal_p (+3.4).
3. **w is not mis-set and w is not the lever.** On this very population, in-window (nights ≤ Nov 27, n=998) the best log-loss w is 0.37; over all 18 nights 0.52. Brier: ask 0.2396, model 0.2394, cal 0.2387, w=0.7 0.2387, i.e. cal_p is (marginally) the best-scoring of these. Regressing (hit − ask) on (model − ask) gives slope 0.08 [−0.54, +0.72] and intercept **−4.4 pts [−8.1, −0.3]**: in this slice the model's gap to the ask carries no detectable information, and the loss is an intercept (ask overpricing) that a no-intercept blend cannot remove.
4. **Fit population vs pool population differ.** The fit set (pick-side, both sides, all asks) has ask bias only −1.7 pts (hit .516 vs ask .533). The pool population (YES, ask 0.50-0.94) has −4.7. The pick-side YES legs and NO legs behave differently (YES: hit .259 vs ask .281, best w .46; NO: .709 vs .723, best w .26). Weight and bias are measured on a different mix than the pool draws from.

**Where the bias sits (all with game-cluster 95% CIs in t1_decomp.out; descriptive, same sample as above):**
- ask [0.50, 0.55): n=354, hit **0.407** vs ask 0.520 (−11.3 pts [−15.9, −6.0]); cal_p is 10.1 pts above hit here. Ask [0.55,0.60): −3.0; [0.60,0.70): −1.1; [0.70,0.94): +0.5 (all CIs include 0).
- main-line 1+ points: −5.9 pts; alt rungs (n=158): +2.7 (CI includes 0).
- Not stable in time: ISO week 46 −6.5, week 47 +0.1, week 48 −9.1; post-fit Nov 28-29 (n=124, 15 games) −11.0 [−22.3, −0.6]. So 3.5 weeks, one regime; I would not call it a constant.
- 5 of tonight's 11 NHL legs sit in the 0.50-0.55 band (Ab: .52 .51 .54 .54; Bb: .50), where the history is worst.
- Not found: no floor/cap effect (0 rows), no lookahead beyond fit/eval window overlap, no bin-edge effect (there are no bins). Not checkable here: how much of the ask bias is spread/overround (k_legs has no bid column, so I could not separate taker spread from mispricing).

**Tonight's HP tickets (no changes made).** Both are labelled "forced attempt" and have stored EV < 1. Ab (N36KKBWTX, 2:51 PM PT): 9 legs, **5 NHL points YES**. Bb (VSDUURBIS, 3:16 PM PT): 12 legs, **6 NHL points YES**. Stored cal EV reproduces as cal_joint × filled multiple (0.8173 / 0.6381). Changing only the NHL legs (NBA legs kept at stored cal_p; t1_tickets.out):

| | stored cal EV | NHL legs = cal_p − 3.41 pt | NHL legs = ask − 4.67 pt | NHL legs = raw model_p |
|---|---:|---:|---:|---:|
| Ab (5 NHL) | 0.817 | 0.582 | 0.576 | 0.661 |
| Bb (6 NHL) | 0.638 | 0.438 | 0.503 | 0.379 |

So the stated edge is overstated by roughly 0.14-0.24 EV per $1 (about 21-31% of stated EV) *if* the Nov 6-29 NHL bias persists. Blindspots' 0.547/0.469 also adjust the NBA legs with their own family offsets, hence the difference. Caveats: legs assumed independent; the NHL offset is a 3.5-week estimate with CI [−8.2, −1.4] pts; weekly values range from 0 to −9.

**Proposed fix (NOT applied; confidence low-moderate that it helps out of sample).**
1. For `nhl|player_points` YES legs use an intercept-bearing form: `cal_p = clip(0.35*model + 0.65*ask + b)` with b a trailing estimate of mean(hit − cal_p), shrunk by n (or equivalently `ask + offset`, as the HP pool tickets' family_offsets.json already estimates −0.0467). Walk-forward (t1_walkforward.py, expanding by night, ≥5 train nights, 892 legs / 13 nights, Nov 14-29): mean bias drops from +3.45 pts (current) to +0.64 (cal+offset) / +0.85 (ask+offset) / +0.2 (ask-bucket offset, logistic stack with intercept), and Brier improves by −0.0006 to −0.0010 vs current cal_p, **but every CI includes 0** (e.g. ask+offset −0.00103 [−0.00324, +0.00157]; log loss −0.00198 [−0.00669, +0.00351]). So: bias reduction is real in this sample, scoring gain is not distinguishable from 0. Do not call it an edge.
2. Cheaper and safer interim rule: do not pick YES legs where the model is below the ask AND ask < 0.55 (history −11 pts). Treat as a pool filter, not a calibration.
3. Restrict `leg_prob["nhl|prop"]` to `player_points` (fit data was points only) or set w=0 / ask-only for other NHL props until they have graded fit data.
4. Forward-test as Blindspots proposed (freeze offsets through Nov 29, grade Dec 2-9 all quoted NHL points YES legs). The Dec 2 slate is the first clean OOS night for any offset; Nov 28-30 is already post-w-fit.
Responsible parties: cal_prob/alt_ladder edits are Codex Manager's lane; pool construction is Bet Placer's.

## Task 2 — CURRENT 13, with vs without the 4 rows at p>0.95 (descriptive-only; confidence: high on arithmetic, no inference)

Source: research/model_continuous/round_372/cumulative_inventory.json (the pooled inventory that applies the 0.05<p<0.95 rule): 37 rows kept + 4 excluded. The 4 excluded are three Dec 1 baseline rows and one outcome-exposed identity-correction row, all won: model 0.986/0.988/0.990/0.983 vs ask 0.99/0.98/0.98/0.98. Metrics are the unchanged `metrics()` from round_246/score_freeze.py (paired model-minus-ask, one row per game, 2,000 whole-game draws, random.Random(20261201)); I verified it reproduces the stored n=31 score.json values and CI exactly. Bootstrap CI depends on row order; I used inventory order.

| rows | n | hits | mean p | mean ask | model−ask Brier [CI] | model−ask log loss [CI] |
|---|---:|---:|---:|---:|---|---|
| WITHOUT the 4 (published rule) | 37 | 20 | 0.611 | 0.655 | +0.0005 [−0.0301, +0.0304] | +0.0092 [−0.0604, +0.0757] |
| WITH all 41 | 41 | 24 | 0.648 | 0.687 | +0.0005 [−0.0279, +0.0283] | +0.0079 [−0.0576, +0.0691] |
| the 4 alone | 4 | 4 | | | −0.0001 | −0.0042 (n<10, no CI) |

Reading: the exclusion changes nothing (the four rows sum to −0.0006 of Brier difference across 41 games). Model and ask are indistinguishable on this pooled set (Brier +0.0005 either way; log loss slightly worse than ask, CI includes 0). The pooled 41 is NOT the same set as the "n=41, Brier −0.0035" Dec 1 regrade: that one has no Dec 2 Army–UMBC row (+0.160 Brier against the model) and includes the one game omitted as unresolved. The pooled set mixes outcome-exposed regrades (9 rows) and a different-grader baseline, so it is not a held-out or promotable result; ~400 priced games are still required. Blindspots' point stands: the 0.95 rule was built for prop pmf saturation and has no data justification for team win odds; I recommend the CURRENT 13 inventory report both columns.

Look ledger entry: research/model_continuous/look_ledger/2026-12-02_current13_pooled_cbb_with_without_gt095.json. Overlaps the CLOSED sample cbb_dec1_shadow (373 looks): post-closure, descriptive only, 2 variants x 2 metrics, all CIs include 0, no Holm survivors. I did not append to the shared LOOK_LEDGER.jsonl (suggested register_look rows are in the JSON).
