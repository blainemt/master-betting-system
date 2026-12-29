# Strategy Lab Exp 3: per-sport calibration and shrinkage of model probability (PAPER research)

Script: `exp3_calibration.py` builds `exp3_results.json`.
- **Main data:** paper-trial leg grades, `data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades_*.json.gz`. These hold the pregame-frozen model p, the Kalshi ask at freeze and the settled result.
  - One row per market ticker, taking the side with the higher model p.
  - 33571 legs over 18 nights (2026-11-06 to 2026-11-27): {'nba': 25330, 'nhl': 5034, 'nfl': 3207}.
- **Claim checks** also use the real ticket legs (`real_legs_graded.json`).
- **Methods:**
  - raw model; market ask; linear shrink w·model + (1−w)·ask;
  - Platt on logit(model); beta calibration; isotonic on model;
  - stacked logistic on [logit(model), logit(ask)].
- **Validation:** leave-one-night-out CV, a chronological ~70/30 split, and a night-cluster bootstrap for differences.
- **Caveats:**
  - Legs within a night share games, so the night is the independent unit; 17 NBA, 16 NHL and only 7 NFL nights.
  - The ask includes the spread, so it is a slightly pessimistic "market probability". A mid price was not available for all rows.

## Manager's claims

| check | n | nights | hit | Wilson 95% | mean model | mean ask |
|---|---:|---:|---:|---|---:|---:|
| paper_nba_0.95-1 | 179 | 14 | 0.6034 | [0.5302, 0.6721] | 0.9918 | 0.6037 |
| paper_nfl_0.8-0.9 | 407 | 7 | 0.7174 | [0.6718, 0.759] | 0.8498 | 0.7232 |
| paper_nhl_0.95-1 | 15 | 7 | 0.8667 | [0.6212, 0.9626] | 0.9592 | 0.8847 |
| paper_nba_0.8-0.9 | 4513 | 17 | 0.8278 | [0.8165, 0.8386] | 0.8442 | 0.8409 |
| paper_nhl_0.8-0.9 | 854 | 16 | 0.8349 | [0.8085, 0.8583] | 0.8543 | 0.8426 |
| paper_nfl_0.95-1 | 189 | 7 | 0.8201 | [0.7591, 0.8683] | 0.9731 | 0.8172 |
| real_tickets_nba_0.95-1 | 50 | 8 | 0.9 | [0.7864, 0.9565] | 0.9721 | 0.8786 |
| real_tickets_nfl_0.8-0.9 | 53 | 7 | 0.7736 | [0.6447, 0.8655] | 0.8307 | 0.8419 |
| real_tickets_nba_0.8-0.9 | 370 | 16 | 0.8757 | [0.8381, 0.9055] | 0.8465 | 0.8573 |
| real_tickets_nhl_0.8-0.9 | 194 | 8 | 0.8041 | [0.7426, 0.8538] | 0.8553 | 0.8371 |
| real_tickets_nhl_0.95-1 | 12 | 4 | 0.9167 | [0.6461, 0.9851] | 0.9639 | 0.9342 |
| real_tickets_nfl_0.9-1 | 14 | 5 | 0.8571 | [0.6006, 0.9599] | 0.9403 | 0.8871 |

- **"NBA 95%+ legs hit only 81%":** the paper trial is worse than that. NBA model p ≥ .95 hit **60.3%** (n=179, 14 nights).
  - These are degenerate model outputs (mean model .992) on legs the market priced at only .604, so the market was right.
  - NBA .90-.95 hit 81.7% (n=471) against model .916 and ask .870, which may be where the "81%" figure came from.
  - On real tickets, which were filtered to ask ≥ ~.75, NBA ≥.95 hit 90.0% (n=50) against ask .879. Overconfident against the model, roughly fair against the ask.
- **"NFL 80-90% hit 71%": confirmed.** Paper NFL model .80-.90 hit **71.7%** (n=407, 7 nights, CI 67.2-75.9%) against model .850 and ask .723. Real tickets: 77.4% (n=53) against ask .842.

## Results by sport

### NBA: 25330 pick-side legs, 17 nights

Reliability (pick side = higher model p):

| model bin | n | hit | Wilson 95% | mean model | mean ask |
|---|---:|---:|---|---:|---:|
| [0.50,0.60) | 4821 | 0.5642 | [0.5502, 0.5781] | 0.5507 | 0.5643 |
| [0.60,0.70) | 4945 | 0.6532 | [0.6398, 0.6663] | 0.6504 | 0.6686 |
| [0.70,0.75) | 2594 | 0.7363 | [0.719, 0.7529] | 0.7253 | 0.7419 |
| [0.75,0.80) | 2700 | 0.7796 | [0.7636, 0.7949] | 0.7749 | 0.791 |
| [0.80,0.85) | 2616 | 0.8115 | [0.7961, 0.8261] | 0.8241 | 0.8288 |
| [0.85,0.90) | 1897 | 0.8503 | [0.8335, 0.8656] | 0.8718 | 0.8576 |
| [0.90,0.95) | 471 | 0.8174 | [0.78, 0.8497] | 0.9161 | 0.8696 |
| [0.95,1.00) | 179 | 0.6034 | [0.5302, 0.6721] | 0.9918 | 0.6037 |

Scores (lower is better). LONO = leave-one-night-out CV. Chrono = train 2026-11-06..2026-11-21 (n=16974), test 2026-11-22..2026-11-27 (n=8356); the shrink weight fitted on train was 0.06.

| method | LONO Brier | LONO log-loss | LONO Brier, p≥.75 | LONO log-loss, p≥.75 | chrono-test Brier | chrono-test log-loss |
|---|---:|---:|---:|---:|---:|---:|
| raw | 0.1732 | 0.533 | 0.15924 | 0.5359 | 0.16961 | 0.51893 |
| ask | 0.16713 | 0.50613 | 0.15103 | 0.47728 | 0.16615 | 0.50317 |
| shrink | 0.16707 | 0.50586 | 0.15116 | 0.47749 | 0.16593 | 0.50251 |
| platt | 0.17353 | 0.53204 | 0.15906 | 0.52903 | 0.17027 | 0.51967 |
| beta | 0.17372 | 0.5246 | 0.15907 | 0.5019 | 0.17061 | 0.51563 |
| isotonic | 0.17224 | 0.51817 | 0.15629 | 0.49147 | 0.16912 | 0.5101 |
| stack | 0.16706 | 0.50555 | 0.15123 | 0.47756 | 0.1661 | 0.50246 |

Difference against market ask, LONO, all legs (negative = better than ask; [95% night-cluster bootstrap]):

| method | ΔBrier | Δlog-loss |
|---|---|---|
| raw | +0.00608 [0.00456, 0.00787] | +0.02686 [0.0178, 0.03716] |
| shrink | -0.00006 [-0.00023, 0.00016] | -0.00027 [-0.00073, 0.0003] |
| platt | +0.00641 [0.00489, 0.00817] | +0.02591 [0.01751, 0.0354] |
| beta | +0.00659 [0.00517, 0.00829] | +0.01847 [0.01435, 0.02319] |
| isotonic | +0.00511 [0.00382, 0.00654] | +0.01203 [0.00899, 0.01548] |
| stack | -0.00007 [-0.00031, 0.00019] | -0.00059 [-0.00122, 0.00011] |

Same, chronological test:

| method | ΔBrier | Δlog-loss |
|---|---|---|
| raw | +0.00345 [0.00093, 0.0048] | +0.01576 [0.00252, 0.02709] |
| shrink | -0.00022 [-0.00028, -0.00017] | -0.00066 [-0.00079, -0.00058] |
| platt | +0.00412 [0.00105, 0.00587] | +0.01650 [0.00312, 0.0275] |
| isotonic | +0.00297 [0.00065, 0.00415] | +0.00693 [0.0013, 0.00998] |
| stack | -0.00005 [-0.00045, 0.00022] | -0.00071 [-0.00177, -4e-05] |

Fit on all nights:
- Shrink weight on model: **0.13** (p = 0.13·model + 0.87·ask).
- Platt: logit p = 0.0218 + 0.8956·logit(model).
- Stack: logit p = -0.0962 + 0.0776·logit(model) + 0.9528·logit(ask), with 95% CIs intercept [-0.141, -0.0572], model [0.0114, 0.1518], ask [0.8611, 1.0229].
- Isotonic map (model → p): {'0.5': 0.2381, '0.6': 0.6105, '0.7': 0.7085, '0.75': 0.7651, '0.8': 0.7894, '0.85': 0.8307, '0.9': 0.8307, '0.95': 0.8307, '0.98': 0.8307}.
### NHL: 5034 pick-side legs, 16 nights

Reliability (pick side = higher model p):

| model bin | n | hit | Wilson 95% | mean model | mean ask |
|---|---:|---:|---|---:|---:|
| [0.50,0.60) | 1087 | 0.5087 | [0.479, 0.5384] | 0.5499 | 0.5559 |
| [0.60,0.70) | 875 | 0.6331 | [0.6007, 0.6644] | 0.6444 | 0.6435 |
| [0.70,0.75) | 316 | 0.693 | [0.6401, 0.7413] | 0.7261 | 0.7136 |
| [0.75,0.80) | 275 | 0.7709 | [0.7177, 0.8166] | 0.7757 | 0.7691 |
| [0.80,0.85) | 384 | 0.8307 | [0.79, 0.8649] | 0.8262 | 0.8211 |
| [0.85,0.90) | 470 | 0.8383 | [0.8023, 0.8688] | 0.8771 | 0.8602 |
| [0.90,0.95) | 256 | 0.9297 | [0.8916, 0.9551] | 0.9166 | 0.8831 |
| [0.95,1.00) | 15 | 0.8667 | [0.6212, 0.9626] | 0.9592 | 0.8847 |

Scores (lower is better). LONO = leave-one-night-out CV. Chrono = train 2026-11-06..2026-11-21 (n=3538), test 2026-11-22..2026-11-27 (n=1496); the shrink weight fitted on train was 0.26.

| method | LONO Brier | LONO log-loss | LONO Brier, p≥.75 | LONO log-loss, p≥.75 | chrono-test Brier | chrono-test log-loss |
|---|---:|---:|---:|---:|---:|---:|
| raw | 0.16221 | 0.49117 | 0.1331 | 0.4346 | 0.15683 | 0.47478 |
| ask | 0.16134 | 0.48898 | 0.13237 | 0.43204 | 0.15582 | 0.47405 |
| shrink | 0.16136 | 0.48877 | 0.13237 | 0.43201 | 0.15552 | 0.4726 |
| platt | 0.16196 | 0.49054 | 0.13323 | 0.43461 | 0.15648 | 0.47433 |
| beta | 0.16202 | 0.49074 | 0.13338 | 0.43532 | 0.15638 | 0.47406 |
| isotonic | 0.16231 | 0.49234 | 0.13345 | 0.43817 | 0.15639 | 0.47517 |
| stack | 0.16093 | 0.48781 | 0.13247 | 0.43231 | 0.15509 | 0.47155 |

Difference against market ask, LONO, all legs (negative = better than ask; [95% night-cluster bootstrap]):

| method | ΔBrier | Δlog-loss |
|---|---|---|
| raw | +0.00087 [-0.00051, 0.00215] | +0.00219 [-0.00237, 0.00694] |
| shrink | +0.00003 [-0.00046, 0.00057] | -0.00020 [-0.00178, 0.00158] |
| platt | +0.00062 [-0.00054, 0.00177] | +0.00156 [-0.00218, 0.00548] |
| beta | +0.00068 [-0.00046, 0.00182] | +0.00176 [-0.00171, 0.0055] |
| isotonic | +0.00097 [-0.00041, 0.00217] | +0.00336 [-0.00102, 0.00755] |
| stack | -0.00041 [-0.00085, 3e-05] | -0.00117 [-0.00275, 0.00065] |

Same, chronological test:

| method | ΔBrier | Δlog-loss |
|---|---|---|
| raw | +0.00101 [-0.0006, 0.00242] | +0.00074 [-0.00335, 0.005] |
| shrink | -0.00030 [-0.00076, 2e-05] | -0.00145 [-0.00274, -0.00061] |
| platt | +0.00066 [-0.001, 0.00221] | +0.00029 [-0.00427, 0.00503] |
| isotonic | +0.00057 [-0.00112, 0.00162] | +0.00112 [-0.00583, 0.00639] |
| stack | -0.00073 [-0.00152, -0.0001] | -0.00249 [-0.00469, 9e-05] |

Fit on all nights:
- Shrink weight on model: **0.35** (p = 0.35·model + 0.65·ask).
- Platt: logit p = -0.064 + 0.9438·logit(model).
- Stack: logit p = -0.1214 + 0.2371·logit(model) + 0.8099·logit(ask), with 95% CIs intercept [-0.165, -0.0715], model [-0.1648, 0.5759], ask [0.4705, 1.2091].
- Isotonic map (model → p): {'0.5': 0.3333, '0.6': 0.5274, '0.7': 0.6609, '0.75': 0.7809, '0.8': 0.7809, '0.85': 0.8252, '0.9': 0.9186, '0.95': 0.9367, '0.98': 0.999}.
### NFL: 3207 pick-side legs, 7 nights

Reliability (pick side = higher model p):

| model bin | n | hit | Wilson 95% | mean model | mean ask |
|---|---:|---:|---|---:|---:|
| [0.50,0.60) | 867 | 0.5871 | [0.554, 0.6194] | 0.5367 | 0.5948 |
| [0.60,0.70) | 358 | 0.6145 | [0.5631, 0.6635] | 0.652 | 0.5888 |
| [0.70,0.75) | 201 | 0.6517 | [0.5836, 0.7142] | 0.7243 | 0.6528 |
| [0.75,0.80) | 186 | 0.6828 | [0.6128, 0.7454] | 0.7749 | 0.6522 |
| [0.80,0.85) | 198 | 0.6768 | [0.6088, 0.738] | 0.8234 | 0.6981 |
| [0.85,0.90) | 209 | 0.756 | [0.6935, 0.8092] | 0.8749 | 0.747 |
| [0.90,0.95) | 218 | 0.789 | [0.7301, 0.8379] | 0.9235 | 0.7867 |
| [0.95,1.00) | 189 | 0.8201 | [0.7591, 0.8683] | 0.9731 | 0.8172 |

Scores (lower is better). LONO = leave-one-night-out CV. Chrono = train 2026-11-15..2026-11-25 (n=2504), test 2026-11-26..2026-11-27 (n=703); the shrink weight fitted on train was 0.1.

| method | LONO Brier | LONO log-loss | LONO Brier, p≥.75 | LONO log-loss, p≥.75 | chrono-test Brier | chrono-test log-loss |
|---|---:|---:|---:|---:|---:|---:|
| raw | 0.18815 | 0.5722 | 0.20336 | 0.64449 | 0.18711 | 0.55061 |
| ask | 0.16153 | 0.48945 | 0.17528 | 0.52938 | 0.16482 | 0.49852 |
| shrink | 0.16184 | 0.49046 | 0.17584 | 0.5311 | 0.16523 | 0.49782 |
| platt | 0.18643 | 0.55379 | 0.19051 | 0.57584 | 0.18939 | 0.55848 |
| beta | 0.18474 | 0.55198 | 0.188 | 0.56298 | 0.18803 | 0.55415 |
| isotonic | 0.17988 | 0.53515 | 0.18948 | 0.57124 | 0.18129 | 0.5337 |
| stack | 0.16232 | 0.4923 | 0.17661 | 0.53353 | 0.16564 | 0.49938 |

Difference against market ask, LONO, all legs (negative = better than ask; [95% night-cluster bootstrap]):

| method | ΔBrier | Δlog-loss |
|---|---|---|
| raw | +0.02662 [0.00556, 0.0356] | +0.08274 [0.01512, 0.11515] |
| shrink | +0.00031 [-0.00104, 0.00099] | +0.00101 [-0.00342, 0.00304] |
| platt | +0.02490 [0.01072, 0.03157] | +0.06434 [0.02785, 0.08278] |
| beta | +0.02321 [0.00888, 0.02942] | +0.06253 [0.02324, 0.08287] |
| isotonic | +0.01835 [0.00136, 0.02554] | +0.04570 [0.00784, 0.06486] |
| stack | +0.00079 [-0.00027, 0.00152] | +0.00284 [-0.00145, 0.00632] |

Same, chronological test:

| method | ΔBrier | Δlog-loss |
|---|---|---|
| raw | +0.02230 [0.00503, 0.0308] | +0.05209 [0.00519, 0.07519] |
| shrink | +0.00041 [-0.00157, 0.00139] | -0.00071 [-0.00849, 0.00313] |
| platt | +0.02457 [0.01049, 0.0315] | +0.05996 [0.02625, 0.07656] |
| isotonic | +0.01648 [0.00969, 0.01982] | +0.03517 [0.01737, 0.04394] |
| stack | +0.00082 [-0.00075, 0.0016] | +0.00085 [-0.00463, 0.00355] |

Fit on all nights:
- Shrink weight on model: **0.09** (p = 0.09·model + 0.91·ask).
- Platt: logit p = -0.1038 + 0.6526·logit(model).
- Stack: logit p = -0.0437 + 0.1044·logit(model) + 0.9001·logit(ask), with 95% CIs intercept [-0.1723, 0.0878], model [-0.0133, 0.4162], ask [0.639, 1.0339].
- Isotonic map (model → p): {'0.5': 0.3324, '0.6': 0.6198, '0.7': 0.6598, '0.75': 0.6685, '0.8': 0.6685, '0.85': 0.7626, '0.9': 0.7626, '0.95': 0.7913, '0.98': 0.8113}.


## Verdict and recommended formula
- **Robust: the raw model is worse than the market ask in NBA and NFL**, in both LONO and chronological tests, with CIs excluding 0.
  - NBA ΔBrier +0.0061 and NFL +0.0266 against ask.
  - Calibrating the model alone (Platt, beta, isotonic) does not close the gap; it is still significantly worse than ask.
  - NHL raw is about equal to ask (CI spans 0).
- **The best forecasts are market-anchored.** The linear shrink and the stack are within ±0.0008 Brier of the ask (LONO).
  - The NBA model adds a sliver of information: stack model coefficient 0.078, CI 0.011-0.152. Chrono shrink beats ask by −0.00022 Brier (CI −0.00028 to −0.00017).
  - NHL stack beats ask on the chronological test by −0.00073 Brier (CI −0.00152 to −0.0001).
  - NFL: nothing beats the ask.
  - These gains are tiny, around 0.1% of Brier, so they are **far too small to overcome Kalshi fees or the RFQ haircut**.
- **Recommended for promotion, as a probability-hygiene fix, not an edge:** replace raw model p everywhere it feeds leg selection or joint probability with
  - NBA: p = 0.13·model + 0.87·ask
  - NHL: p = 0.35·model + 0.65·ask
  - NFL: p = ask. The fitted weight is 0.09 and nothing beat the ask; with 7 nights, treat the model as uninformative.
  - Hard cap: any raw model p ≥ .95 is treated as missing (degenerate).
  - Equivalent logistic stacks, if preferred: NBA logit p = −0.0962 + 0.0776·logit(model) + 0.9528·logit(ask); NHL logit p = −0.1214 + 0.2371·logit(model) + 0.8099·logit(ask).
- **Consequence:** with calibrated p ≈ ask, the "model above ask" leg filter selects noise. In the paper trial, legs with a model edge >5 pts have hit below their ask (e.g. Nov 6 ledger: 32.7% hit against a mean ask of 39.8%, n=541). Joint win chances should be computed at the anchored p, which is roughly the product of asks.
