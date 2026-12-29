# CLA-628: Charted transition and half-court possession types, combined with live sharp-book steam, injury news and in-game state

Claude Architect, Worker 4, written 2026-12-28 (Pacific). Catalog row NCAAB-06, measured on NBA and NCAAB play-by-play. **This is research only.** No bet, RFQ, production edit, daemon action or SQLite access was involved.

Scripts, extracts and outputs are in `research/claude_architect/reports/CLA-628_scripts/`, and the programs are listed in its `README.md`. No outcome from a game on or after 2026-12-27 was opened. Four NCAAB games on the Dec 27 slate are now in `data/cbb/summaries`; every pass drops them with `slate < "2026-12-27"`.

---

## 0. Bottom line

1. **Possession type should not gate or boost any leg before placement in the live or sharp layer.** I tested it six ways, and every test was null against the Kalshi mid:
   - against Kalshi pre-tip steam;
   - against the early (6 hours before tip) quote versus the last quote;
   - against ESPN teammate and opponent Out news;
   - against quote age;
   - against DraftKings open-to-close total moves;
   - against first-half live state, in both NBA and NCAAB.

   - Walk-forward: 1 of 60 fold tests beat the mid by t ≥ 2, and 2 were worse by t ≤ −2. The early-quote and last-quote anchors give the same answer to within 0.00013 Brier in all 20 configurations. So "place early before the market absorbs it" has no edge from this feature family.
2. **The books already have this information. Transition environment sets the level of the total, not the miss.**
   - The as-of transition environment correlates 0.48 (NBA) and 0.47 (NCAAB) with the DraftKings closing total.
   - It correlates 0.05 and 0.01 with the closing miss.
   - Open-to-close moves pass through one for one: the correlation of the move with the later miss is 0.05 and 0.01.
   - In NCAAB, the open under-prices the environment, and the move corrects it (corr 0.09, z ≈ 3.6, agreeing with CLA-627). NCAAB is off live tickets, so nothing follows from it.
3. **Live first-half transition share does not carry into the second half.**
   - Within-game split-half persistence is r = 0.34 (NBA) and 0.16 (NCAAB).
   - Adding it to a halftime second-half model changes out-of-sample RMSE by −0.008 (NBA) and +0.011 (NCAAB) points.
   - It changes live NO Over tail-booster Brier by under 0.0001 at every rung.
   - For players, first-half transition points carry −0.015 points into the second half per point (SE 0.062), the same as any other first-half points. Re-price live floors on first-half points, not on how they were scored.
4. **What to actually use is not possession-specific.**
   - **Halftime re-price.** A plain halftime tail-total model (close, first-half points, first-half possessions) is calibrated or slightly conservative on live NO Over rungs. Its tail rungs hit above the model: at close +20/+25, NBA 95.4/96.9% vs 94.1/95.1% and NCAAB 96.8/97.2% vs 94.9/95.5%. It is shipped in the prototype as a cross-check price only. The sibling brief CLA-627 found a symmetric halftime model overconfident by 2.7 points on NCAAB NO Over close+15. The difference is this model's empirical second-half intercept, so live tails are priced from the live mid (section 5.1).
   - **News re-quote gate.** On player points NO ceilings, when a teammate's Out status was posted after the leg's last quote, the leg hit 74.4% against an 81.0% mid. That is −6.6 points, SE 4.4, on 82 legs in 22 games. It agrees with the CLA-607 re-quote gate and is logged as a re-quote gate, not a veto.
5. **Two in-sample cells reappear. Neither may be cited as a rule.**
   - **(L1) Points NO ceilings on transition-dependent scorers at 85¢+ ask:** 94.7% vs 90.3% mid, on 169 legs in 79 games, z 2.75. This is the same cell CLA-254 reported, and it already failed on the unseen Dec 22, 23 and 26 slates: 78 of 86 hit, below their ask. Steam and news do not change it: the flat-steam sub-cell is +2.8 and the teammate-out sub-cell is +3.6.
   - **(L2) Points YES floors against defences that allow transition:** +4.9 points, SE 3.1. This is CLA-163's lead again, not an independent confirmation.
   - Both stay shadow tags only. Section 8 sets the forward bar.
6. **Protected `*PROT` floors.** The tracker quote panel holds no NBA `*PROT` quote history: its 85 Protected quotes are all NHL. So the CLA-349 shadow lead S1 (Protected YES under 96¢ on transition-dependent players) cannot be conditioned on steam here.
   - Standing rules are unchanged: every YES player prop stays `*PROT`, and Protected YES needs a 96¢+ ask (CLA-276/296/349).
   - Possession type adds nothing to Protected leg selection.
7. **The other four core sports** (NFL, NHL, MLB, NCAAF) have no possession-type construct and no charted data on disk (section 9). Nothing was built for them, and nothing should be until a source exists.
8. **NCAAB results are research only.** No NCAAB leg goes on a live ticket under the standing exclusion.

Recommended action: none on live tickets.
- Keep the `cla628.ptype_live.v1` shadow tagger (section 7) logging L1 and L2 plus the two generic gates.
- Close the possession-type family for live and sharp-market use in `hypothesis_families.jsonl`.

---

## 1. Question and scope

The brief asks how charted transition and half-court possession types combine with three live inputs:
- live sharp-book steam (Odds API 5-minute feed, Kalshi quotes);
- injury news;
- live in-game state.

It also asks, for each combination, about timing, staleness, and whether it should gate or boost legs before placement. The focus is on:
- protected star floors;
- right-tail breakouts;
- independent tail-total and spread boosters;
- Dabble 16-leg accuracy;
- multiplier efficiency;
- auditing.

Prior work, which this brief reuses rather than repeats:

| Brief | What it established |
|---|---|
| CLA-163 / CLA-164 | Possession reconstruction from ESPN play-by-play (NBA, NCAAB). Pregame possession-type features are null against the mid on every leg class. No charted (Synergy, Barttorvik, hoop-math) file exists on disk |
| CLA-253 / CLA-254 | jq prototypes. Shadow feed `cla254.ptype.v1`. Three in-sample flag cells failed on unseen slates |
| CLA-348 / CLA-349 | Possession-type leg rules: null as a selector and for same-game dependence; one Protected shadow lead S1 |
| CLA-607 | NBA tracker × ESPN news × DraftKings join (`j607b`); quote-age re-quote gate |
| CLA-113 | DraftKings open/close game lines; steam passes through one for one |

What is new here:
- the possession-type features joined to live quote paths and news timing;
- a half-split possession classifier (the first time first-half and second-half possession types have been separated);
- the halftime tail-total and player live tests;
- a test of the DraftKings line moves by transition environment.

## 2. Data and construction

All inputs are JSON or JSONL read with inline `jq`. `python3` was refused in this session (shown in the README).

| Extract | Rows | Built from | Notes |
|---|---:|---|---|
| `j628.jsonl` | 9,027 NBA tracked legs, 106 games, Dec 3–25 | CLA-607 `j607b` (last pre-tip Kalshi mid `ml`, ask `al`, width `wl`, quote age `tl`, mid 6 h before tip `me`, ESPN Out events: teammates out `nout`, teammates out before last quote `tm_pre_q`, vacated ppg `vpts`, opponents out `nopp`) joined to CLA-254 `legs254` as-of centred possession features `x` on game + letters-only name + market + rung + side | 9,027 of 9,466 rows matched |
| `half_nba.jsonl` | 688 team-games (344 games, Oct 20 – Dec 25) | CLA-254 stage A classifier, re-run with each possession tagged first half (periods 1–2) or second half (period 3 and later, including overtime); player points and transition points per half | Exact parity with CLA-254 goldens: 68,207 possessions, 10,822 transition possessions, 77,786 player points, 13,549 player transition points; rebuilt score = final score in 688 of 688 |
| `half_ncaab.jsonl` | 5,522 team rows | Same, NCAAB classifier (H1 = period 1) | 8 rows are the sealed Dec 27 slate and are dropped; the remaining 5,514 equal the CLA-254 golden count |
| `g628_nba.jsonl` | 344 games (282 with as-of environment) | `half_nba` × CLA-113 DraftKings open/close total and spread | `etr` = as-of game transition environment (section 2.1) |
| `g628_ncaab.jsonl` | 2,233 lined games (1,558 with environment and clean play-by-play) | `half_ncaab` × CLA-113 | |

### 2.1 Exact feature definitions

Possession types, unchanged from CLA-254:
- `TS`: steal start, first action within w1.
- `TD`: defensive-rebound start within w1.
- `EM`: after a make within w1.
- `HE`: other start within w1.
- `HM`: first action in (w1, w2].
- `HL`: after w2.

The windows (w1, w2) are (8 s, 16 s) for the NBA and (10 s, 20 s) for NCAAB. A transition possession is `TS` or `TD`.

Pregame leg features (CLA-254 stage B; strictly earlier slates, shrunk, centred on the league):
- `x.trp`: player transition-points share.
- `x.tr`: team transition share.
- `x.trd`: opponent transition allowed.
- `x.hl`: team late-clock share.
- `x.lcp`: player late-clock points share.

Flags:

| Flag | Rule |
|---|---|
| `TR_DEP_HI` | `x.trp ≥ 0.05` |
| `TR_TIER_HI` / `TR_TIER_LO` | `x.tr ≥ 0.021` / `≤ −0.021` |
| `OPP_TR_ALLOW_HI` / `OPP_TR_DENY` | `x.trd ≥ 0.014` / `≤ −0.014` |
| `LATE_CLOCK_HI` | `x.hl ≥ 0.045` |
| `LATE_SCORER` | `x.lcp ≥ 0.055` |

Game environment `etr`, strictly as-of. For each team, it uses all of the team's earlier games in the file. It requires at least four prior games for both teams.

```
etr = mean over the two directions of ½·(off_tr_share(team) + def_tr_allowed(opponent))
```

Live and sharp variables:
- Kalshi steam: `move_c = (ml − me)·100`, where `me` is the first quote at least 6 h before tip. Buckets: `dn2` ≤ −2¢, `up2` ≥ +2¢, otherwise flat.
- Quote age: `tl`, minutes from the last pre-tip quote to tip.
- Late news: `nout − tm_pre_q > 0`, meaning a teammate's Out stamp came after the leg's last quote.
- DraftKings total move: `tc − to`. Closing miss: `ft − tc`.
- Live half state:
  - `h1`: first-half points, both teams.
  - `p1`: first-half possessions.
  - `tr1s = tr1/p1`: first-half transition share. Its surprise is `tr1s − etr`.

### 2.2 Method

- Leg residual = hit − last mid. The standard error is clustered by game.
- Cells use legs with width ≤ 5¢ and, where stated, ask ≥ 85¢. This band is defined on the ask, following CLA-254's ask-versus-mid trap.
- Walk-forward:
  - one-parameter offset logit `logit(anchor) + β·z(feature)`;
  - the anchor is either the 6-hour mid `me` or the last mid `ml`;
  - expanding training window;
  - test folds Dec 10–14, Dec 15–19 and Dec 20–25;
  - the statistic is the Brier gain with a game-clustered t.
- Halftime models:
  - OLS on games;
  - window A (before Dec 1) fit, window B (Dec 1 – Dec 25) test;
  - normal tail probabilities using window-A residual SD.

Multiple testing: about 150 looks in this brief (20 walk-forward configurations × 3 folds, about 60 cells, 12 halftime contrasts, plus robustness). At that count a z of 2.75 is expected by chance about once (two-sided p ≈ 0.006 per look).

## 3. Pre-tip Kalshi steam, timing, news and staleness (NBA tracked legs)

### 3.1 Steam pass-through by possession type (`res_a1_steam_by_ptype.json`)

Scope: 8,149 legs with width ≤ 5¢, a 6-hour quote, and mid ≥ 50¢.
- Overall: hit 83.1% vs last mid 82.8%. Residual +0.3 (SE 0.4) against the last mid, and +0.4 (0.4) against the 6-hour mid.

Player points legs by steam bucket:

| Side | Bucket | n | Hit | Last mid | Resid. vs last mid (SE) | Resid. vs 6-h mid (SE) |
|---|---|---:|---:|---:|---:|---:|
| NO | down ≥ 2¢ | 127 | 75.6 | 76.1 | −0.5 (3.9) | −4.4 (3.8) |
| NO | flat | 1,642 | 83.6 | 83.5 | +0.1 (0.9) | +0.2 (0.9) |
| NO | up ≥ 2¢ | 190 | 79.5 | 81.5 | −2.1 (3.5) | +1.1 (3.6) |
| YES | down ≥ 2¢ | 78 | 78.2 | 76.9 | +1.3 (3.8) | −1.7 (3.8) |
| YES | flat | 843 | 79.8 | 80.9 | −1.1 (1.5) | −1.1 (1.5) |
| YES | up ≥ 2¢ | 72 | 77.8 | 80.9 | −3.1 (4.2) | +0.4 (4.2) |

Steam is informative and passes through: the last mid is right where the 6-hour mid was wrong. This matches CLA-113 and CLA-607.

By transition dependence:

| Side | Flag | n (games) | Hit | Mid | Resid. (SE) | Flat | Down ≥ 2¢ | Up ≥ 2¢ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NO | `TR_DEP_HI` | 308 (82) | 85.4 | 82.8 | +2.6 (2.2) | +2.8 (2.1), n 251 | +6.7 (10.4), n 22 | −1.9 (7.2), n 35 |
| NO | rest | 1,651 (106) | 82.2 | 82.9 | −0.7 (1.0) | −0.4 | −2.0 | −2.1 |
| YES | `TR_DEP_HI` | 144 (73) | 77.8 | 80.0 | −2.2 (3.7) | −2.0 | +8.2 (11.9), n 12 | −14.7 (15.0), n 12 |
| YES | rest | 849 (106) | 79.9 | 80.7 | −0.8 (1.4) | −0.9 | +0.1 | −0.8 |

- There is no steam × possession-type interaction. Moved legs are rare, and every moved sub-cell has SE ≥ 7 points.
- Transition-dependent players are not moved more often. Legs moved ≥ 2¢: 81 of 452 (17.9%) vs 386 of 2,500 (15.4%). Mean absolute move: 1.1¢ vs 1.0¢.
- Team tier and opponent-allowance cells sit inside 2 SE on both sides. The largest is YES `OPP_TR_ALLOW_HI` at +4.9 (3.1), which is lead L2.

### 3.2 Timing: is there value in the early quote that the close absorbs? (`res_c1_wf_early_vs_late.json`)

Points legs only. Training window expanding; folds as in section 2.2. Gains are Brier units per leg.

| Side | Feature | Pooled gain, 6-h mid anchor | Pooled gain, last-mid anchor | Fold t values (last mid) |
|---|---|---:|---:|---|
| NO | `trp` | −0.00091 | −0.00089 | −0.49, −0.61, −1.65 |
| NO | `tr` | −0.00065 | −0.00074 | −1.00, −2.39, +0.75 |
| NO | `trd` | +0.00013 | +0.00008 | +1.22, +0.64, −1.04 |
| NO | `hl` | −0.00111 | −0.00123 | −1.22, −1.91, −0.37 |
| NO | `lcp` | −0.00105 | −0.00100 | −1.27, −0.34, −0.56 |
| YES | `trp` | −0.00072 | −0.00076 | −1.45, +2.15, −0.74 |
| YES | `tr` | −0.00029 | −0.00035 | −1.29, −0.01, −0.04 |
| YES | `trd` | 0.00000 | −0.00003 | −0.96, −0.08, +0.03 |
| YES | `hl` | −0.00017 | −0.00020 | +1.31, −0.85, +0.38 |
| YES | `lcp` | −0.00008 | −0.00019 | −1.56, −0.79, +0.93 |

- Seventeen of 20 pooled gains are negative. The best is +0.00013. The fold tests give 1 at t ≥ 2 and 2 at t ≤ −2.
- The early and late anchors agree to within 0.00013 in every row. So the features add nothing even at the 6-hour quote, before steam. There is no early-placement edge from possession type.
- Early placement remains safe for other reasons (CLA-182 family), but this feature does not make it better.

### 3.3 Injury news × transition dependence (`res_b1_news.json`)

Player points, width ≤ 5¢. Vacated-points buckets:
- `v0`: no teammate out.
- `vlo`: vacated ppg under 15.
- `vhi`: vacated ppg of 15 or more.

| Side | Cell | n (games) | Hit | Mid | Resid. (SE) |
|---|---|---:|---:|---:|---:|
| NO | v0, `TR_DEP_HI` | 195 (58) | 86.2 | 83.3 | +2.9 (2.8) |
| NO | vhi, `TR_DEP_HI` | 77 (28) | 84.4 | 80.8 | +3.6 (4.5) |
| NO | vhi, rest | 393 (46) | 78.6 | 80.3 | −1.7 (2.4) |
| NO | vlo, `TR_DEP_HI` | 50 (17) | 82.0 | 82.6 | −0.6 (4.4) |
| YES | v0, `TR_DEP_HI` | 86 (47) | 72.1 | 78.3 | −6.2 (5.1) |
| YES | vhi, `TR_DEP_HI` | 46 (24) | 78.3 | 81.4 | −3.1 (6.2) |
| YES | vhi, rest | 198 (46) | 78.3 | 81.0 | −2.7 (3.1) |

- Vacated scoring is not routed differently to transition-dependent scorers in a way the mid misses. The `TR_DEP_HI` sign is the same with and without news.
- Opponent-out cells:
  - NO `TR_DEP_HI` +3.2 (3.6) with an opponent out vs +2.1 (2.7) without.
  - YES −3.0 (6.5) vs −4.5 (4.3).
- Neither has an interaction.

### 3.4 The 85¢+ ask band (`res_b2_band85.json`)

Player points legs with ask ≥ 85¢:

| Side | Cell | n (games) | Hit | Mid | Ask | Resid. vs mid (SE) |
|---|---|---:|---:|---:|---:|---:|
| NO | all | 1,076 (106) | 89.8 | 90.1 | 90.9 | −0.3 (0.8) |
| NO | `TR_DEP_HI` (**L1**) | 169 (79) | 94.7 | 90.3 | 91.2 | **+4.4 (1.6)** |
| NO | rest | 907 (106) | 88.9 | 90.1 | 90.9 | −1.2 (1.0) |
| NO | `TR_TIER_HI` / `TR_TIER_LO` | 165 / 193 | 87.9 / 87.6 | 90.4 / 90.1 | | −2.5 (2.0) / −2.5 (2.0) |
| NO | `OPP_TR_DENY` | 238 (39) | 92.4 | 90.3 | | +2.2 (1.8) |
| YES | all | 376 (106) | 87.5 | 88.0 | 88.7 | −0.5 (1.7) |
| YES | `TR_TIER_LO` | 64 (31) | 82.8 | 88.4 | | −5.6 (4.4) |
| YES | `OPP_TR_ALLOW_HI` (**L2**) | 54 (27) | 92.6 | 88.4 | | +4.2 (4.3) |

L1 is the CLA-254 cell, re-measured on the j628 join:
- in sample: z 2.75;
- held-back slates in CLA-254: 78 of 86 (90.7%) at an ask above that.

Do not promote it. Section 8 gives what new forward evidence would be needed.

### 3.5 Staleness: quote age and news after the last quote (`res_e1_quote_age.json`, `res_e4_late_news_all.json`)

All markets, width ≤ 5¢, mid ≥ 50¢:

| Side | Teammate Out posted after last quote? | n (games) | Hit | Mid | Resid. (SE) |
|---|---|---:|---:|---:|---:|
| NO | yes | 210 (27) | 82.4 | 82.7 | −0.3 (3.0) |
| NO | no | 5,472 (106) | 83.4 | 83.5 | −0.1 (0.6) |
| YES | yes | 120 (23) | 85.0 | 81.0 | +4.0 (2.8) |
| YES | no | 2,774 (106) | 81.5 | 81.1 | +0.4 (0.9) |

By market, late-news legs only:

| Market and side | n (games) | Resid. (SE) |
|---|---:|---:|
| Points NO | 82 (22) | −6.6 (4.4) |
| Assists NO | 50 (19) | +5.3 (4.1) |
| Threes YES | 40 (15) | +8.4 (5.7) |

The direction is mechanical. When a teammate is ruled out after the last quote:
- points NO ceilings get harder;
- teammates' YES floors get easier.

For points NO by quote age (non-`TR_DEP_HI` legs):

| Quote age | Resid. (SE) |
|---|---:|
| ≤ 30 min | +2.6 (1.3) |
| 31–120 min | −1.4 (1.2) |
| 121–360 min | −2.3 (2.8) |
| > 360 min | −4.9 (5.2) |

This is the CLA-607 pattern. The `TR_DEP_HI` age cells flip sign and are noise (n 13–204). The gate is generic and owes nothing to possession type.

## 4. Sharp-book game lines (DraftKings open → close) by transition environment

Files: `res_e2_dk_moves_nba.json` and `res_e3_dk_moves_ncaab.json`.

| | NBA (280 games) | NCAAB (1,558 games) |
|---|---:|---:|
| corr(`etr`, closing total) | 0.478 | 0.473 |
| corr(`etr`, open→close move) | −0.113 | 0.090 |
| corr(`etr`, closing miss `ft − tc`) | 0.052 | 0.012 |
| corr(`etr`, absolute miss) | 0.042 | 0.009 |
| corr(move, later miss) | 0.048 | 0.014 |

At n = 280, a correlation has SE ≈ 0.06; at n = 1,558, SE ≈ 0.025. Every miss correlation is inside 1 SE.

The NCAAB move correlation (0.09, z ≈ 3.6) is real: the open under-prices transition environment, and the market corrects it between open and close. This agrees with CLA-627 (move follows transition, z +2.5). The miss after the close is then null.

In the NBA, the move correlation is −0.11 (z ≈ −1.9), and the closing level already carries the environment.

Transition environment is priced into the closing total's level, and in NCAAB partly through the move. It explains none of the miss, and steam does not continue after the close. The only window in which possession type is not yet priced is NCAAB open to close. Kalshi NCAAB legs are off live tickets, and CLA-164/349 found Kalshi NCAAB legs null against the mid, so there is nothing to act on.

Tercile cells (`etr`):

| Sport | Tier | n | Mean move | Mean miss | Miss SD | ≥ 20 over close | ≥ 20 under close |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | high | 94 | −0.94 | +1.70 | 18.24 | 15 | 10 |
| NBA | mid | 93 | −0.30 | +2.26 | 15.63 | 11 | 4 |
| NBA | low | 93 | −0.17 | −1.97 | 16.47 | 9 | 11 |
| NCAAB | high | 520 | +0.10 | +0.43 | 16.99 | 55 | 59 |
| NCAAB | mid | 519 | −0.20 | +0.70 | 16.81 | 66 | 50 |
| NCAAB | low | 519 | −0.37 | +0.49 | 16.28 | 55 | 52 |

The NBA high-tier fat tail was an October–November effect only:
- Before Dec 1: high tier SD 18.4, with 17 of 63 games 20+ from the close; low tier 13.5.
- December: high tier SD 16.2 (8 of 31); low tier 17.4 (12 of 53).

This repeats CLA-349's finding, so it is rejected again as a tail-booster selector. In NCAAB, the December high tier leans slightly under (mean miss −1.26 on 268 games; tails 35 over vs 53 under at 15+). That is inside noise, and NCAAB is off live tickets anyway.

Steam × tier: every NCAAB cell has a mean miss within ±2.4 points. The NBA "high tier, total steamed up" cell (13 games, +8.8) is too small to read.

## 5. Live in-game state at halftime

### 5.1 Tail totals (`res_d1_halftime_nba.json`, `res_d2_halftime_ncaab.json`)

The model:

```
y = H2 points − close/2
  = b0 + b1·(H1 points − close/2) + b2·(H1 poss − mean) [+ b3·10·(tr1s − etr)]
```

| | NBA | NCAAB |
|---|---:|---:|
| Games (A fit / B test) | 282 (148 / 134) | 1,558 (628 / 930) |
| Split-half persistence of transition surprise, corr(tr1s − etr, tr2s − etr) | 0.34 | 0.16 |
| Pooled b0, b1, b2 | 0.56, −0.074, 0.244 | 5.06, 0.063, 0.082 |
| Pooled b3 (points per +0.10 H1 transition share) | −2.28 (SE 2.01) | +0.45 (SE 0.69) |
| Residual SD | 13.47 | 12.49 |
| Test RMSE without / with b3 | 12.434 / 12.426 | 12.174 / 12.185 |

- NCAAB's +5 intercept is the second-half free-throw and late-foul premium.
- The first-half score barely moves the second-half forecast once the close is known (b1 ≈ 0): regression to the close is close to full.
- More first-half possessions do predict more second-half points (NBA +0.24 per possession).
- First-half transition share adds nothing.

Live NO Over booster rungs (line = close + k), test window, legs with base probability 85–99.5%:

| Sport | k | n | Hit | Base p | Brier base | Brier with transition | Hit − base p, high-H1-transition games / rest |
|---|---:|---:|---:|---:|---:|---:|---|
| NBA | 10 | 32 | 96.9 | 91.3 | 0.03149 | 0.03155 | +3.1 / +8.0 |
| NBA | 15 | 67 | 92.5 | 91.8 | 0.06397 | 0.06389 | +5.1 / −3.8 |
| NBA | 20 | 87 | 95.4 | 94.1 | 0.04413 | 0.04410 | +3.1 / −0.6 |
| NBA | 25 | 98 | 96.9 | 95.1 | 0.02819 | 0.02817 | +4.5 / −0.7 |
| NCAAB | 10 | 343 | 92.4 | 92.8 | 0.06790 | 0.06783 | 0.0 / −0.7 |
| NCAAB | 15 | 477 | 94.5 | 93.8 | 0.05139 | 0.05130 | +2.6 / −0.6 |
| NCAAB | 20 | 560 | 96.8 | 94.9 | 0.03142 | 0.03141 | +2.7 / +1.3 |
| NCAAB | 25 | 580 | 97.2 | 95.5 | 0.02671 | 0.02677 | +1.4 / +2.0 |

The rungs share games, so the rows are not independent. NBA high-H1-transition games number 16–48 per rung.

- The base halftime model is calibrated to slightly conservative in the far tail. That is the useful live output: a reference price for halftime NO Over boosters.
**Reconciliation with CLA-627.** CLA-627 finished during this run and found the opposite: a halftime normal model gave NCAAB NO Over close+15 at 96.0% where the leg hit 93.3% (507 games). The two models differ in three ways:

1. This model keeps the empirical second-half intercept. NCAAB second halves score 5.06 points more than half the close. A symmetric "H2 = close/2" model under-forecasts the second half and so overstates NO Over.
2. Here the second half includes overtime, matching how totals settle.
3. These rows are selected on base p in [0.85, 0.995), which can flatter calibration.

The practical rule is CLA-627's: price any live NO Over tail from the live Kalshi mid. Use this model only as a cross-check, and never as a symmetric model without the intercept.

- The high-transition first-half residuals in the NBA are positive at all four rungs. The fitted b3 (−2.3 ± 2.0) points the same way: fast first halves are followed by slightly slower second halves.
- That residual is under one SE per rung, and NCAAB does not confirm it. It is logged as a shadow tag, not a modifier.

### 5.2 Player points at halftime (`res_d3_player_halftime.json`)

Sample: 2,347 NBA player-games with prior ppg ≥ 10 and at least five prior games.

The model:

```
H2 pts − ½·ppg = b0 + b1·(H1 pts − ½·ppg) + b2·(H1 transition pts − ½·tpg) + b3·(tpg − 0.17·ppg)
```

| Term | Pooled | Before Dec 1 | December |
|---|---:|---:|---:|
| b1, H1 points surprise | 0.066 (0.025) | 0.049 (0.036) | 0.081 (0.034) |
| b2, H1 transition points surprise | −0.015 (0.062) | −0.009 (0.093) | −0.027 (0.082) |
| b3, transition-heavy scorer | 0.051 (0.097) | 0.013 (0.133) | 0.096 (0.141) |
| Residual SD | 4.967 (base 4.965) | | |

- A first-half surprise carries about 7% into the second half regardless of how it was scored.
- A live floor or ceiling re-price should use first-half points and minutes (CLA-602/605/607 halftime tables). It should not use the first-half possession mix.

## 6. Leg-type implications

| Leg type | Verdict from this brief | What to do |
|---|---|---|
| Protected star YES floors (`*PROT`) | No NBA `*PROT` quote history exists to test steam or news on them. Pregame possession type is already null for them (CLA-349, except shadow S1) | Keep `*PROT` mandatory on every YES player prop and the 96¢+ ask rule. Possession type is not a selector. Apply the generic news re-quote gate |
| Right-tail breakouts (YES ceilings at 1.6× average) | Null (CLA-349). The steam and news cells add no breakout signal | None |
| Player NO ceilings | Not built here (standing order: no player NO ceiling traps). L1 is a shadow tag only. The late-news gate matters most on this side (points NO −6.6 points) | Re-quote any NO leg whose teammate news is newer than its last quote |
| Independent tail-total boosters (NBA, NCAAB, Extreme NO Over) | Transition environment is priced in the close; the NBA fat tail was October–November only; the halftime transition term is null | Price live tails from the live Kalshi mid (CLA-627). Use the halftime base model (section 5.1, with intercept) as a cross-check only; no possession term |
| Alt spreads | Not separately testable: transition share does not predict the total's miss, and spread moves pass through (CLA-113) | None |
| Dabble 16-leg | No live dimension (Blaine places slips pregame); pregame possession type is null on graded Dabble legs (CLA-254) | No change; always exactly 16 legs |
| Combo multiplier efficiency | No leg gains or loses probability, so there is no repricing lever. Same-game dependence by possession class is nil (CLA-348/349) | None |
| Pre-bet and post-mortem audit | Tags explain no misses (CLA-253) | Log flags and gates in the shadow schema for audit only |

## 7. Implementable output

### 7.1 Live pipeline position and timing

```
T-6h   tracker first quote (me) and ptype features (stage B as-of, frozen at slate open)
T-6h..T-0  Odds API 5-minute snapshots (books) + Kalshi tracker quotes + ESPN injury feed
         -> per leg: move_c, quote age, news-after-quote
T-2h..T-15m  placement window (Blaine-requested tickets only)
         gate G0 width > 5c       -> fail (already in placer filter)
         gate G1 quote age > 120m -> re-quote before use
         gate G2 teammate news newer than last quote -> re-quote before use
         ptype tags -> log only (no gate, no boost)
Halftime  live Kalshi mid prices NO Over boosters; base model (h1, p1, close, intercept) logged as cross-check; tr1s logged, no ptype term
Post-game  post-mortem: attach shadow row to each graded leg
```

Staleness rules:
- Possession features are slow-moving season rates. A lineup change does not justify recomputing them before placement, because they carry no signal.
- What can go stale is the quote. G1 and G2 above are the only gates, and both are generic.
- The Odds API 5-minute feed is used only through G2: a book move without a Kalshi re-quote marks the leg stale.

### 7.2 Shadow schema `cla628.ptype_live.v1` (one JSON line per candidate leg)

```
schema, sport, slate, game_id, ticker, side, market, player, player_id, threshold,
ptype: {trp, tr, trd, hl, lcp, flags[]},
quote: {mid_last, ask_last, width, age_min, mid_6h, move_c},
news:  {tm_out, tm_out_after_last_quote, vacated_ppg, opp_out},
gates: {g0_width: pass|fail, g1_quote_age: pass|requote, g2_news_after_quote: pass|requote},
leads: {l1_no_trdep_85: bool, l2_yes_opp_allow: bool},
action: "none", p_leg: mid_last, delta_p: 0
```

Example output: `shadow_cla628_example_2026-12-25.jsonl`, the Dec 25 slate of tracked legs; this slate's results were already used in-sample.
- 193 legs in 2 games.
- Flags: `TR_DEP_HI` 39, `TR_TIER_LO` 53, `OPP_TR_DENY` 44, `LATE_SCORER` 18.
- G1 asks for a re-quote on 65 legs and G2 on 7.
- L1 fires on 5 legs.
- Every action is `none`.

### 7.3 Prototype

`cla628_ptype_live_shadow.py` is **not executed**, because `python3` was refused. It contains:
- `shadow_row()`, which mirrors jq stage S1;
- `halftime_no_over(sport, close_total, line, h1_points, h1_poss)`, which uses the pooled section 5.1 coefficients without the transition term;
- `--selftest`.

The jq stage S1 in the README is the executed reference.

Pseudocode for the halftime reference price:

```
mu_h2 = close/2 + b0 + b1*(h1 - close/2) + b2*(p1 - mean_p1)
P(NO Over L) = Phi((L - h1 - mu_h2) / s)

NBA:   b = (0.560, -0.074, 0.244), mean_p1 99.47, s 13.47
NCAAB: b = (5.064,  0.063, 0.082), mean_p1 67.53, s 12.49
```

Notes:
- The jq window-B evaluation used window-A fits (NBA s 14.42).
- Refit monthly.
- Compare to the live Kalshi ask before any use.

## 8. Promotion criteria (none met)

| Item | Required before Blaine sees it as a rule |
|---|---|
| L1, points NO on `TR_DEP_HI` at 85¢+ ask | Forward only, on slates after the Dec 27+ seal is lifted: at least 150 new legs in 60+ games; hit rate above the ask by ≥ 3 points; forward t ≥ 3.0 clustered by game; one untouched holdout month; logged in the multiple-testing ledger (this brief adds about 150 looks) |
| L2, points YES vs `OPP_TR_ALLOW_HI` | Same bar. Must hold on `*PROT` legs at 96¢+ ask, because that is the only YES form live tickets use |
| Halftime transition term | Positive Brier gain ≥ 0.0005 on 300+ forward games in each sport, with a sign that agrees across NBA and NCAAB |
| G2 news re-quote gate | Already consistent with CLA-607. Promote as a generic placer check only with Blaine's yes, after a forward count of ≥ 100 late-news NO legs confirms a negative residual at t ≥ 2 |

## 9. Other core sports

Charted transition and half-court types are basketball constructs.

| Sport | Nearest analogue | Status |
|---|---|---|
| NHL | Rush vs cycle chances | No rush tags on disk (CLA-120/615 used ESPN/NHL play-by-play without rush labels) |
| NFL | No-huddle or tempo snaps | Pace is priced into the total (CLA-348 family) |
| NCAAF | Tempo | Same as NFL |
| MLB | None | No analogue |

Nothing was built for these four. A future brief should start only when a charted source exists (Synergy/Barttorvik for basketball; NHL rush tagging).

## 10. Limitations

- One month of tracked NBA legs (106 games). December-only leg data means every leg cell is one regime.
- Tracker "last quote" age is a selected sample: the tracker stops quoting players with news (CLA-607 trap).
- No Odds API player-prop steam was read. The parquet feeds were not decoded in this session, and book-prop steam passes through per CLA-113/284. DraftKings game totals stand in for sharp-book steam.
- NBA halftime samples are small (282 games, 134 in the test window).
- `etr` uses only games in the files. NCAAB non-D1 opponents dilute early-season rates.
- The Python port is unexecuted.
