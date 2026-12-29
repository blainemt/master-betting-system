# Placer probability policy (response to Blindspots pass 40, commit fd1b90b6f)

Dec 2 2026, ~5 PM PT (America/Los_Angeles). Diagnostic/paper only. Script: `policy_study.py` (output `policy_study.out`, `results.json`); tables: `make_tables.py` -> `tables.md`. Seed 20261202, 2000 whole-game bootstrap draws (resample games, `game` = day:event id). No builder/pool/cal_prob/predict files edited; no daemons/DBs touched.

## 1. Reproduction of Blindspots' subset: EXACT
k_legs.parquet (mtime Dec 2 4:15 PM PT), league nba, day Nov 6-29, model_p>=0.6, ask<=0.94, model_p>=ask+fee+0.01 (fee = ceil(7% p(1-p)) in cents), model_p-ask<=0.15.
n=4,075 legs, 140 games, 19 days. Hit 0.6788, ask 0.6979, model_p 0.7646. y-model -0.0858 [-0.1072,-0.0668], y-ask -0.0191 [-0.0404,-0.0002] (2000 draws; Blindspots' 1000 draws gave +0.001 upper bound, mine is -0.0002: borderline, call it "CI touches 0"). Side mix NO 3,172 / YES 903. Matches pass 40.

**Saturated rows.** The served `model_p` is NaN on all 2,031 NBA saturated rows (clamp), so the `model_p>=0.6` gate already excludes them: excluding `model_p_saturated` changes nothing (identical 4,075 legs). The only place saturation matters is the OLD unclamped pool (gate on `model_p_raw`): 4,136 legs = the 4,075 + 61 saturated rows (50 NO / 11 YES, raw mean 0.974, hit 0.902 vs ask 0.883). Dropping them returns exactly the 4,075. Results on the raw-gated set are within 0.0004 Brier of the main set; nothing changes (tables in `policy_study.out`, sets C and D).

## 2. Probabilities scored (all on the same 4,075 legs)
- model_p: served (== raw here).
- cal_p: `engine.alt_ladder.cal_prob(model_p, ask, 'nba', 'PROP_*', P)`; NBA cell is w=0.13, cap 0.95: p = ask + 0.13*(model-ask). Applied to every leg.
- pool.py cal_p: what pool.py line 94 ACTUALLY serves: cal_prob for YES legs, **raw model_p for NO legs** (`cp=cal_prob(...) if side=='yes' else mp`). New finding (see section 5).
- ask; ask-0.015 (fixed 1.5-pt haircut; the measured haircut is +0.0148 on all NBA legs ask .5-.94 in Nov 6-20 and +0.0135 over Nov 6-29, but **+0.0285 on the gate subset in train and only +0.0065 on the Nov 21-27 check**: unstable).
- pooled blend: OLS on TRAIN gate legs only (Nov 6-20): p = ask - 0.0391 + 0.159*(model-ask). So the pooled fit says: weight ~0.16 on model, plus a 3.9-pt haircut. Fitted in-sample on train, out-of-sample on check/last2.
Brier/log loss: clipped to [1e-6, 1-1e-6]; paired differences vs ask are game-clustered.

**ALL Nov6-29** — n=4075 legs, 140 games, hit 0.6788; y-model -0.0858 [-0.1072,-0.0668], y-ask -0.0191 [-0.0404,-0.0002]

| probability | Brier | ΔBrier vs ask [95% CI] | log loss | ΔLL vs ask [95% CI] |
|---|---:|---|---:|---|
| model_p (served/raw) | 0.21512 | +0.00795 [+0.00500, +0.01121] | 0.62566 | +0.02282 [+0.01497, +0.03176] |
| cal_p (cal_prob NBA w=0.13) | 0.20758 | +0.00042 [+0.00004, +0.00084] | 0.60397 | +0.00112 [+0.00019, +0.00217] |
| pool.py cal_p (YES cal_prob, NO raw) | 0.21318 | +0.00601 [+0.00324, +0.00901] | 0.62009 | +0.01725 [+0.00967, +0.02534] |
| ask | 0.20717 | +0.00000 [+0.00000, +0.00000] | 0.60285 | +0.00000 [+0.00000, +0.00000] |
| ask-0.015 | 0.20682 | -0.00035 [-0.00099, +0.00022] | 0.60176 | -0.00109 [-0.00280, +0.00040] |
| pooled blend (train OLS) | 0.20691 | -0.00026 [-0.00145, +0.00077] | 0.60185 | -0.00100 [-0.00419, +0.00176] |

**TRAIN Nov6-20 (blend fit here: in-sample)** — n=2268 legs, 80 games, hit 0.6689; y-model -0.0954 [-0.1223,-0.0706], y-ask -0.0285 [-0.0550,-0.0039]

| probability | Brier | ΔBrier vs ask [95% CI] | log loss | ΔLL vs ask [95% CI] |
|---|---:|---|---:|---|
| model_p (served/raw) | 0.22003 | +0.00899 [+0.00493, +0.01332] | 0.63723 | +0.02551 [+0.01468, +0.03721] |
| cal_p (cal_prob NBA w=0.13) | 0.21159 | +0.00055 [+0.00002, +0.00110] | 0.61318 | +0.00145 [+0.00020, +0.00281] |
| pool.py cal_p (YES cal_prob, NO raw) | 0.21778 | +0.00674 [+0.00301, +0.01091] | 0.63099 | +0.01926 [+0.00916, +0.03040] |
| ask | 0.21104 | +0.00000 [+0.00000, +0.00000] | 0.61173 | +0.00000 [+0.00000, +0.00000] |
| ask-0.015 | 0.21041 | -0.00063 [-0.00142, +0.00011] | 0.60987 | -0.00186 [-0.00391, +0.00004] |
| pooled blend (train OLS) | 0.21020 | -0.00084 [-0.00224, +0.00052] | 0.60917 | -0.00256 [-0.00631, +0.00093] |

**CHECK Nov21-27** — n=1352 legs, 45 games, hit 0.6923; y-model -0.0724 [-0.1102,-0.0387], y-ask -0.0065 [-0.0447,+0.0268]

| probability | Brier | ΔBrier vs ask [95% CI] | log loss | ΔLL vs ask [95% CI] |
|---|---:|---|---:|---|
| model_p (served/raw) | 0.20771 | +0.00612 [+0.00130, +0.01141] | 0.60803 | +0.01801 [+0.00485, +0.03296] |
| cal_p (cal_prob NBA w=0.13) | 0.20178 | +0.00019 [-0.00044, +0.00089] | 0.59057 | +0.00055 [-0.00100, +0.00235] |
| pool.py cal_p (YES cal_prob, NO raw) | 0.20634 | +0.00475 [+0.00013, +0.00965] | 0.60364 | +0.01362 [+0.00061, +0.02743] |
| ask | 0.20159 | +0.00000 [+0.00000, +0.00000] | 0.59002 | +0.00000 [+0.00000, +0.00000] |
| ask-0.015 | 0.20161 | +0.00003 [-0.00112, +0.00103] | 0.58999 | -0.00003 [-0.00307, +0.00265] |
| pooled blend (train OLS) | 0.20205 | +0.00046 [-0.00166, +0.00235] | 0.59106 | +0.00104 [-0.00476, +0.00601] |

**LAST2 Nov28-29** — n=455 legs, 15 games, hit 0.6879; y-model -0.0775 [-0.1348,-0.0228], y-ask -0.0097 [-0.0671,+0.0444]

| probability | Brier | ΔBrier vs ask [95% CI] | log loss | ΔLL vs ask [95% CI] |
|---|---:|---|---:|---|
| model_p (served/raw) | 0.21265 | +0.00819 [-0.00019, +0.01775] | 0.62041 | +0.02372 [+0.00120, +0.04864] |
| cal_p (cal_prob NBA w=0.13) | 0.20490 | +0.00044 [-0.00064, +0.00168] | 0.59786 | +0.00117 [-0.00145, +0.00413] |
| pool.py cal_p (YES cal_prob, NO raw) | 0.21058 | +0.00612 [-0.00102, +0.01419] | 0.61467 | +0.01799 [-0.00130, +0.03990] |
| ask | 0.20446 | +0.00000 [+0.00000, +0.00000] | 0.59668 | +0.00000 [+0.00000, +0.00000] |
| ask-0.015 | 0.20439 | -0.00007 [-0.00179, +0.00156] | 0.59626 | -0.00042 [-0.00503, +0.00387] |
| pooled blend (train OLS) | 0.20495 | +0.00049 [-0.00265, +0.00340] | 0.59743 | +0.00075 [-0.00777, +0.00866] |

**OOS (check+last2) Nov21-29** — n=1807 legs, 60 games, hit 0.6912; y-model -0.0737 [-0.1046,-0.0429], y-ask -0.0073 [-0.0387,+0.0239]

| probability | Brier | ΔBrier vs ask [95% CI] | log loss | ΔLL vs ask [95% CI] |
|---|---:|---|---:|---|
| model_p (served/raw) | 0.20895 | +0.00664 [+0.00218, +0.01109] | 0.61114 | +0.01945 [+0.00699, +0.03191] |
| cal_p (cal_prob NBA w=0.13) | 0.20256 | +0.00026 [-0.00033, +0.00084] | 0.59240 | +0.00071 [-0.00075, +0.00218] |
| pool.py cal_p (YES cal_prob, NO raw) | 0.20740 | +0.00510 [+0.00116, +0.00923] | 0.60642 | +0.01472 [+0.00363, +0.02639] |
| ask | 0.20231 | +0.00000 [+0.00000, +0.00000] | 0.59170 | +0.00000 [+0.00000, +0.00000] |
| ask-0.015 | 0.20231 | +0.00001 [-0.00094, +0.00094] | 0.59157 | -0.00012 [-0.00258, +0.00231] |
| pooled blend (train OLS) | 0.20278 | +0.00047 [-0.00129, +0.00220] | 0.59266 | +0.00097 [-0.00370, +0.00556] |

## 3. Reading it (blunt)
1. **Raw model_p is clearly worse than ask** on this subset in every window: ΔBrier +0.0080 [+0.0050,+0.0112] all, +0.0066 [+0.0022,+0.0111] OOS. Never use it as cal_use. Confidence high.
2. **cal_prob (w=0.13) is slightly worse than ask**, not better: ΔBrier +0.0004 [+0.00004,+0.0008] all (CI excludes 0 but is tiny); OOS +0.0003 [-0.0003,+0.0008] (includes 0). It only moves p at most +2 pts above ask on this gate and the legs hit 2.8 pts below it (y-cal_p -0.028 [-0.049,-0.009]), so it still overstates leg p. It does NOT beat the ask. Confidence high.
3. **pool.py as served is almost as bad as raw model_p** (ΔBrier +0.0060 [+0.0032,+0.0090]) because NO legs (78% of the subset) skip cal_prob.
4. **ask-0.015 and the pooled blend are nominally better than ask on train/all** (Δ -0.0003) but **not on check or last2** (+0.0000 / +0.0005 OOS; every CI includes 0 in every window). Nothing here beats the ask out of sample. The most defensible reading: ask is about as good as it gets and slightly overstates hit (the haircut is about 1.4-1.5 pts across all NBA legs, noisy on this subset). Confidence moderate (check = 45 games, last2 = 15 games).
5. Sets are exposed (gate, windows reused by Blindspots and me); this is a descriptive look, not evidence of an edge. No edge claim.

## 4. POLICY (what the placer may use for EV)
1. **Never** use raw model_p (or pool.py's NO-leg cal_p, which is raw model_p) as `cal_use`/`hist_joint`. Raw model_p is allowed only as a labelled diagnostic field.
2. For EV decisions use **leg p = ask - 0.015 for NBA props** (conservative haircut, measured out of the model, 1.35-1.48 pts across all NBA legs), CBB legs at ask unless a CBB calibration beats ask out of sample. Cheaper equivalent: 0.973*ask (Blindspots' number); they agree within 0.02 on ticket EV.
3. `cal_prob` (w=0.13) may be used only as an UPPER BOUND check (its EV is the most optimistic acceptable number), and must be applied to NO legs too; it must not be what a gate clears on. If cal_prob EV < 1 the ticket is dead; if ask-0.015 EV < 1 (every one of these 7 is) it is a negative-EV ticket and must be labelled as such, not "cal EV >= 1".
4. Label fields: `raw_joint` (raw model), `ask_joint`, `bias_joint` (ask-0.015) ; stop writing raw joint into `hist_joint`/`cal_joint`.
5. Joint of N legs ignores same-game dependence; Strategy Lab Exp 132 puts the 15-40-leg ratio at about 1.05-1.2, which does not rescue any ticket (EV/$ below 1 either way).
6. Re-evaluate after Dec 9 on settled Dec 2+ rows; do not change on the current exposed sample.

## 5. The 7 tickets re-priced (EV per $1 staked = joint p x filled all-in multiple; verified: logged cal_EV_filled reproduces and ask_joint == prod(ask) exactly on all 7)
Leg audit: 114 NBA legs (52 YES, 62 NO) + 29 CBB. For all 62 NO legs stored cal_p == model_p and cal_use == model_p exactly; for all 52 YES legs cal_p == cal_prob recomputed (diff 0.00000) but cal_use == model_p. Mean NBA leg: ask 0.7525, model_p 0.8058, cal_prob 0.7594.

| Tag | legs (NBA) | filled mult | logged cal EV (raw) | stored leg cal_p | cal_prob all NBA, CBB at ask | ask product (posted) | ask-0.015 NBA, CBB at ask | pooled blend, CBB at ask | 0.973*ask NBA, CBB at ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ma | 40 (34) | 183.3 | 6.868 | 2.852 | 0.879 | 0.669 | 0.368 | 0.196 | 0.264 |
| Sa | 29 (21) | 584.1 | 2.251 | 1.316 | 0.551 | 0.476 | 0.316 | 0.195 | 0.268 |
| Ta | 18 (15) | 667.6 | 2.760 | 2.114 | 0.625 | 0.517 | 0.367 | 0.265 | 0.343 |
| Va | 24 (19) | 719.0 | 1.470 | 0.720 | 0.229 | 0.184 | 0.122 | 0.082 | 0.109 |
| Xa | 13 (11) | 72.0 | 2.348 | 1.713 | 0.946 | 0.864 | 0.684 | 0.523 | 0.639 |
| Ya | 10 (5) | 100.5 | 2.637 | 2.290 | 0.919 | 0.860 | 0.762 | 0.681 | 0.750 |
| Za | 9 (9) | 72.0 | 1.971 | 1.460 | 0.980 | 0.878 | 0.702 | 0.560 | 0.686 |
| **All-in $7.345** | | | **$21.32 payout (EV/$ 2.90)** | $13.10 (1.78) | $5.39 (0.73) | $4.68 (0.64) | **$3.50 (0.48)** | $2.64 (0.36) | $3.22 (0.44) |

Columns ask product / ask-0.015 / blend / 0.973: the "ask product" EV (0.64 of stake overall) is below 1 largely because filled multiples are 20-92% of posted (maker margin), not a model effect. Ask-0.015 column: expected payout about $3.50 vs $7.34 cost, expected loss about $3.85 (blend: about $4.7; 0.973: about $4.1). Every ticket is below 1 under every ask-based choice, including the most optimistic one with CBB at ask (cal_prob on all NBA legs: Za 0.98, Xa 0.95, Ya 0.92, Ma 0.88, rest lower; total 0.73). The only non-raw choice that puts tickets above 1 is cal_prob on NBA legs with the logged CBB p_cal (Ma 1.20, Xa 1.32, Ya 1.74; total 1.04), which is CBB-driven and unvalidated. Caveats: CBB legs taken at ask (the p_cal on them is unvalidated; at the logged CBB p_cal Ya is 1.7 under cal_prob, which is CBB-driven); dependence ignored; independent-leg products with 9-40 legs amplify any per-leg bias.

Confidence: high that raw model_p and the NO-leg cal_p bypass overstate EV (logged EV is 2.8x-21x the ask-0.015 EV, by ticket) ; high that all 7 are below 1 under ask-based pricing; moderate on the exact haircut size (1.35-1.48 pts universe, 0.65-2.85 on subsets).
