# CLA-520: Cross-sport transfer of NHL-01 (shot attempts to SOG, blocked and missed shots)

**Author:** Claude Architect, Worker 2. **Written:** December 28, 2026, 12:27–1:20 AM PT.
**Status:** research only. No live bets, no production edits, no RFQs, no git. The December 27+ holdout stays sealed: every input ends by December 26 (NHL), December 25 (NBA legs) or December 24 (NCAAB box scores, guarded at `d < 2026-12-27T08:00Z`).
**Runner note:** this is the parallel runner, where `python3` needs approval. Every number below comes from inline `jq` over JSON/JSONL extracts. Programs and outputs are in `research/claude_architect/reports/CLA-520_scripts/` (README there).

---

## 0. Verdict

NHL-01 splits a count stat into **attempt volume × conversion**: attempts become SOG, unless they are blocked or missed. The idea that transfers to other sports is narrower than the catalog row suggests:

> **Volume persists. Conversion does not. A model or price built on the converted count under-rates players whose attempts were blocked or missed recently. Only the blocked component carries a measurable signal, and only for NHL forwards, against the production SOG model.**

| Sport | Analog | Holds against the price? | Live use |
|---|---|---|---|
| **NHL** (home) | Attempts → SOG; blocked share, missed share | **Against the production SOG pmf: blocked share, forwards only.** Walk-forward ΔBrier −0.00032 ± 0.00012 (1+), −0.00050 ± 0.00018 (2+). It also held on the unseen Dec 26 slate (−0.00046 / −0.00143, n 257). Combined on-net share and missed share give **no out-of-sample gain**. No venue prices NHL SOG at 85c+, so this is model-relative only. | Shadow. Dabble SOG legs and the production SOG model are the only places it applies |
| **NBA** | 3PA → 3PM; FGA → FGM (blocked FGA in CLA-507) | **No.** 3PA/36 split-half r 0.85 against 3P% r 0.12, so the volume-versus-luck premise holds. But "makes above attempt-implied" terciles flip sign between windows on 3,420 Kalshi threes legs against the mid (YES −6.2 ± 4.3 then +6.8 ± 6.2 pp). The mid already prices attempts. | None |
| **NCAAB** | Team FGA volume, eFG luck, blocked-against share, defensive block rate → game total | Blocked-against share: null (signs flip Nov/Dec). eFG heat: null. **Defensive block rate: weak under-tail lead.** Games between high-block defences produce fewer 15+ point unders (−4.6 ± 2.4 pp inside total-line terciles, z ≈ −1.9; Dec alone −3.3 ± 3.4). | None (NCAAB is excluded from live tickets anyway). Research lead only |
| **NFL** | Targets → receptions (catch rate); pass attempts → completions (batted, throwaway, off-target) | Already settled: catch rate is partly skill (split-half 0.49 vs targets 0.78, CLA-508). It is null on placed legs (CLA-129/219/408). | None. Volume-first receptions models (CLA-081) already embody the lesson |
| **NCAAF** | Same as NFL | Targets r 0.43, catch rate 0.31 (CLA-508). There is no priced 85%+ receiving leg. ESPN text has no batted-pass or throwaway labels | None |
| **MLB** | PA → balls in play → hits (K% is volume, BABIP is "blocked"); pitcher batters faced → K | Off-season; no batter-level feature table on disk (`batters.parquet` sits in the Drive archive). Theory predicts the strongest transfer: BABIP is famously noise, contact rate is skill | Spec for the 2027 season (§7.6) |

**There are zero promotions.** About 109 looks are counted in §9. The only cell above the Bonferroni bar (|t| ≈ 3.5) is the all-skater blocked-share tercile (t 4.62), and it is position-confounded (§8, M1). The forwards-only version is t 3.05, and it replicates CLA-507 on the same rows, so it is not independent evidence.

---

## 1. What earlier briefs already settled (not re-tested)

NHL-01 has now had eight briefs. This one is the cross-sport transfer, so it re-uses their extracts and tests only what is still open.

| Brief | Finding this report builds on |
|---|---|
| CLA-149 | The decomposition's count gain is attempt volume (−34 ± 10 ×10⁻⁴ log loss) plus opponent block rate. The player's own blocked/missed shares add nothing **to an attempts model**. |
| CLA-239 | `LOWCONV_CEILING` faded by fold and on Dec 26. `HICONV_FLOOR` had too few legs. |
| CLA-334 | No venue lists NHL SOG at 85c+. 61 of 68 missed 1+ floors had attempts but no SOG. SOG legs on different players are near independent. |
| CLA-428 | 0 of 118 NHL tickets rescuable by shot rules. Dabble SOG More misses are block/miss collapses (lead L2, in-sample). |
| CLA-499 | Missed-shot **direction** is unstable (r 0.12–0.19). High-miss share vs production gives a 1+ tilt (t 2.9). |
| CLA-507 | Blocked share vs production: forwards 1+ T3−T1 +6.1 pp, t ≈ 3.0. Slope walk-forward z −2.3. |
| CLA-512 | **Opponent** block rate fails walk-forward. The team-goals block lead is really shots allowed. |
| CLA-508 / 511 | Volume r 0.7–0.93 vs conversion 0.3–0.5 in NFL/NCAAF/NBA. NHL team shooting luck r 0.16. |
| CLA-129 / 219 / 408 | NFL catch rate (`cr8`) is a shadow field only. Placed-leg contrasts |t| < 1.7. |

Three questions were still open, and this brief answers them:
1. Is the NHL signal one feature (on-net share) or several (blocked vs missed), and does a combined "conversion" tilt survive walk-forward and the Dec 26 slate? (§3)
2. Does the "attempts beat makes" lesson move the **price** in a sport with a liquid Kalshi market (NBA threes)? (§4)
3. Does the team-level analog (volume, conversion luck, blocks) move NCAAB total tails? (§5)

---

## 2. Data, definitions and method

### 2.1 Sources (all read-only, no SQLite)

| Sport | File | Rows used | Window |
|---|---|---|---|
| NHL | `CLA-499_scripts/nhl_skater_games.jsonl` (play-by-play shot events per skater-game: `sog` incl. goals, `blk`, misses split `hi/sh/wd/po/ot`) | 21,600 skater-games, 600 games | Sep 29–Dec 22 |
| NHL | `CLA-499_scripts/nhl_pred.jsonl` (as-of `f_acc`, `f_blk`, `f_hi`) joined to `CLA-507_scripts/nhl_prod_join.jsonl` (production v3 SOG pmf, **last file generated before puck drop**) | 8,113 joined → `CLA-520_scripts/nhl_j520.jsonl` | Oct 22–Dec 21 |
| NHL | `CLA-239_scripts/replay_compact.jsonl` Dec 26 rows (box SOG + production pmf, `gen < start`) with as-of blocked share rebuilt from `CLA-499_scripts/nhl_asof.jsonl` | 394 skaters, 257 qualifying forwards → `nhl_d26.jsonl` | Dec 26 (unseen by every fit) |
| NBA | `CLA-067_scripts/pg.jsonl` (box 3PA/3PM/FGA/FGM, 344 games) → as-of table `nba_asof3.jsonl` | 243 players for persistence | Oct 20–Dec 25 |
| NBA | `CLA-053_scripts/nba_panel_box.jsonl` `player_threes` legs (mid `mp`, ask, result) | 3,420 legs, 2,740 with ≥ 5 prior games → `nba_legs3.jsonl` | Dec 3–25 |
| NCAAB | `data/cbb/summaries/*.json` team box (FG, 3P, FT, blocks, OREB, TOV) → `ncaab_tg.jsonl`; joined to `CLA-044_scripts/analysis_2027.jsonl` (DraftKings close total) → `ncaab_asof.jsonl` | 2,757 games; 1,564 lined games with both teams ≥ 4 prior | Nov 14–Dec 24 |

### 2.2 Feature definitions (exact)

**NHL (per skater, season to date, strictly before the game):**
- `att` = SOG (incl. goals) + missed (high, short, wide, iron, other) + blocked-shot events where the skater is the shooter.
- `f_blk` = Σblk / Σatt (raw; checked equal to CLA-499 `f_blk` on 8 spot rows).
- `f_acc` = CLA-499's shrunk on-net share minus league. Its correlation with `f_blk` is r = 0.02, so it measures accuracy among **unblocked** attempts; it is not 1 − blocked share.
- `miss` = −`f_acc` − `f_blk`. This is a relative missed-share index, used for terciles only.
- Production claim `q[k]` = 1 − Σ_{j<k} pmf[j], for k = 1, 2.

**NBA (per player, before the game):**
- `p3s` = (season 3PM + 30·L)/(season 3PA + 30), with league L = 0.3553.
- `vol10` = last-10 3PA per game.
- `luck10` = (last-10 3PM − last-10 3PA × `p3s`)/games: makes above what the attempts imply.
- `hot` = last-10 3P% − `p3s`.

**NCAAB (per team, before the game; game feature = sum over both teams):**
- `fpg` = FGA per game.
- `efg` = (FGM + 0.5·3PM)/FGA.
- `l5` = last-5 eFG.
- `luck` = Σ(`l5` − `efg`).
- `bash` = blocks by opponents / own FGA. This is the NHL-01 "blocked share" analog.
- `bdr` = own blocks / opponent FGA. This is the NHL-02 analog.
- Outcome `tres` = final total − DraftKings close total. Tails are `tres` ≥ +15 and ≤ −15.

### 2.3 Method

- **Walk-forward.** Tercile cut-points always come from the training window only.
  - NHL folds: train < Nov 15 / test Nov 15–Dec 1; train < Dec 1 / test Dec 1–Dec 23; pooled test Nov 15–Dec 23. The Dec 26 slate is a forward check with coefficients frozen on everything before Dec 23.
  - NBA: cuts from Dec 3–14 legs (window A), tested on A and on Dec 15–25 (window B).
  - NCAAB: cuts from November games, tested on December.
- **Residuals.** NHL: outcome − production claim. NBA: outcome − Kalshi mid; the mid is the leg probability per CLA-274. NCAAB: final total − close.
- **Standard errors.** NHL is player-clustered. NBA is slate-date-clustered. NCAAB is game-level binomial/normal (one row per game).
- **Brier for the NHL tilt.** p′ = clip(q + b·(x − x̄), 0.005, 0.995), with b fitted on train residuals by OLS. ΔBrier is reported on test with a player-clustered SE.

---

## 3. NHL: which part of "conversion" carries signal

### 3.1 Persistence (split-half, odd vs even games, skaters with ≥ 20 games before Dec 23)

| Metric | Forwards (385) | Defence (197) |
|---|---|---|
| Attempts per game | **0.88** | **0.88** |
| SOG per game | 0.79 | 0.80 |
| On-net share (SOG / all attempts) | 0.11 | 0.22 |
| Blocked share | 0.12 | 0.19 |
| Missed share | 0.08 | 0.05 |

Attempts are as stable a trait as anything in the data. Every conversion share is close to noise. This is the precondition for the transfer: a model fed SOG history inherits the conversion noise, and a model fed attempts does not.

### 3.2 Tercile residuals against production (pooled test Nov 15–Dec 22, forwards)

Cells show `[n, hit %, claim %]`. The last column is the T3 − T1 residual difference in pp, with the player-clustered t.

| Feature | Rung | T1 | T2 | T3 | T3 − T1 (t) |
|---|---|---|---|---|---|
| `f_blk` | 1+ | 871, 72.9, 75.5 | 1,064, 75.0, 76.7 | 773, 76.7, 73.2 | **+6.1 (3.05)** |
| `f_blk` | 2+ | 871, 44.7, 45.2 | 1,064, 46.9, 47.2 | 773, 48.9, 42.6 | **+6.8 (3.03)** |
| `f_acc` | 1+ | 993, 74.3, 73.0 | 810, 74.2, 75.7 | 905, 75.9, 77.5 | −3.0 (−1.56) |
| `f_acc` | 2+ | 993, 46.9, 42.1 | 810, 44.3, 45.5 | 905, 48.7, 48.4 | −4.5 (−2.23) |
| `f_hi` | 1+ | 877, 70.5, 73.9 | 920, 78.0, 75.9 | 911, 75.7, 76.1 | +3.0 (1.50) |
| `f_hi` | 2+ | 877, 41.8, 43.3 | 920, 49.2, 45.8 | 911, 49.0, 46.6 | +3.8 (1.81) |

By fold, the forward `f_blk` gap was +7.7 (t 2.6) in Nov 15–Dec 1, and the all-skater gap was +6.3 (t 2.7) in Dec 1–23. The `f_hi` all-skater gap was +6.8 (t 2.7) and then +2.0 (t 0.8): the direction signal faded in December, as CLA-499 warned. The `f_acc` all-skater gap was −4.6 (t −2.0) and then −2.1 (t −0.9), also fading.

**Reading.** Production (built on SOG history) under-claims skaters whose attempts get blocked. It over-claims accurate shooters on unblocked attempts, which is a weaker effect that fades. Both point the same way: production is anchored to converted SOG, not to attempts.

### 3.3 Walk-forward linear tilt: one feature or two? (ΔBrier ×10⁻⁵, player-clustered SE)

| Fold | Group | Rung | Baseline Brier | Joint `f_acc`+`f_blk` | `f_acc` only | **`f_blk` only** |
|---|---|---|---|---|---|---|
| Nov 15 | F | 1+ | 0.17191 | −22 ± 37 | +12 ± 35 | **−32 ± 12** |
| Nov 15 | F | 2+ | 0.21997 | −46 ± 76 | +9 ± 72 | **−50 ± 18** |
| Dec 1 | F | 1+ | 0.16923 | −52 ± 46 | −8 ± 33 | −42 ± 30 |
| Dec 1 | F | 2+ | 0.21801 | −41 ± 97 | +40 ± 84 | −77 ± 41 |
| Nov 15 | D | 1+ | 0.19666 | −79 ± 67 | −19 ± 45 | −58 ± 49 |
| Nov 15 | D | 2+ | 0.21015 | +6 ± 66 | −13 ± 46 | +23 ± 46 |
| Dec 1 | D | 1+ | 0.19496 | **+289 ± 143** | **+277 ± 121** | +12 ± 80 |
| Dec 1 | D | 2+ | 0.21230 | +127 ± 106 | +79 ± 89 | +48 ± 56 |

Train slopes for forwards were stable across folds:
- `f_blk`: 1+ 0.11 → 0.21; 2+ 0.15 → 0.23.
- `f_acc`: 1+ −0.55 → −0.41; 2+ −0.99 → −0.88. The `f_acc` slopes are large but do not carry out of sample.

**Answer: two features, and only one is useful.** The blocked share alone gives the only reliable gain, and only for forwards. Adding on-net accuracy adds variance and, on defencemen in December, damages Brier by about 2 SE. A single "conversion ratio" feature (CLA-149 `cr`, CLA-239 `LOWCONV_*`) mixes a useful component with a harmful one. That explains why those flags faded.

### 3.4 Where it matters: production 1+ SOG floors with claim ≥ 85% (pooled test)

| Group | Feature | T1 `[n, hit, claim, gap]` | T2 | T3 |
|---|---|---|---|---|
| F (704 legs; 88.9% hit vs 89.5% claim) | `f_blk` | 219, 86.3, 89.0, **−2.7** | 291, 89.3, 90.1, −0.8 | 194, 91.2, 89.1, **+2.1** |
| F | `f_acc` | 222, 90.1, 89.3, +0.8 | 209, 87.1, 89.1, −2.0 | 273, 89.4, 90.0, −0.6 |
| F | `miss` | 197, 90.9, 89.5, +1.4 | 303, 88.1, 90.0, −1.9 | 204, 88.2, 88.9, −0.7 |
| D (129 legs) | all three | n 17–90 per cell; non-monotone | | |

For forwards, the T3 − T1 gap for `f_blk` is +4.8 pp (unclustered SE ≈ 3.1, t ≈ 1.5). The sign matches §3.2, but the 85%+ pool is too small to act on. A forward with a low blocked share (attempts mostly reach the net) is the riskier 1+ floor at a given production claim: his SOG history already shows his full volume, so there is no hidden cushion.

### 3.5 Unseen slate: December 26 (frozen coefficients, forwards, n 257)

Coefficients frozen on everything before Dec 23: forward mean `f_blk` 0.2177, slope 0.242 (1+) and 0.303 (2+). Cuts: 0.185 / 0.25.

| Tercile | n | 1+ hit / claim | 2+ hit / claim |
|---|---|---|---|
| T1 (low blocked) | 84 | 75.0 / 76.6 | 41.7 / 46.9 |
| T2 | 109 | 79.8 / 75.6 | 49.5 / 45.7 |
| T3 (high blocked) | 64 | 71.9 / 71.1 | 46.9 / 40.5 |

- Tilt ΔBrier: 1+ **−0.00046**; 2+ **−0.00143** (baseline 1+ Brier 0.1686).
- 85%+ floors (65 legs): T1 18 of 21 (claim 18.9); T2 26 of 29 (25.9); T3 14 of 15 (13.6).

Same sign on one slate. That does not count as evidence (n 257, about 1 SE), but it is the opposite of what happened to `LOWCONV_CEILING` on the same slate (CLA-239), which flipped.

---

## 4. NBA: attempts versus makes on Kalshi threes legs

### 4.1 Persistence (243 players with ≥ 15 3PA in each half; 10+ minute games)

| 3PA/36 | 3PM/36 | 3P% | FGA/36 | FG% |
|---|---|---|---|---|
| **0.85** | 0.70 | **0.12** | 0.89 | 0.30 |

The NHL premise holds exactly: attempts are skill and 3P% over a half-season is noise.

### 4.2 Against the mid (2,740 joined `player_threes` legs; cuts from window A)

Cells show `[n, hit %, mid %, residual pp ± SE]`.

| Feature | Side | Window | T1 | T3 | T3 − T1 |
|---|---|---|---|---|---|
| `luck10` | YES | A | 158, 79.1, 75.9, +3.2 ± 3.2 | 177, 78.0, 80.9, −3.0 ± 2.9 | −6.2 ± 4.3 |
| `luck10` | YES | B | 120, 77.5, 78.2, −0.7 ± 3.8 | 145, 86.9, 80.8, +6.1 ± 4.9 | **+6.8 ± 6.2 (sign flips)** |
| `luck10` | NO | A | 358, 82.4, 83.0, −0.6 | 344, 81.1, 79.8, +1.3 | +1.9 ± 2.8 |
| `luck10` | NO | B | 271, 83.8, 83.5, +0.3 | 299, 83.6, 81.6, +2.0 | +1.7 ± 3.1 |
| `hot` | YES | A / B | — | — | −4.3 ± 4.0 / +6.1 ± 6.0 |
| `hot` | NO | A / B | — | — | +1.9 ± 3.2 / +3.3 ± 3.0 |
| `vol10` | YES | A / B | — | — | −1.1 ± 4.7 / +7.4 ± 5.1 |
| `vol10` | NO | A / B | — | — | −2.7 ± 2.9 / +0.4 ± 4.1 |

**Null.** YES cells flip sign between windows. The NO cells have the right sign for regression (NO legs on hot shooters beat the mid slightly in both windows), but at +1.8 ± 2.1 pooled that is under 1 SE. This matches CLA-508's true-shooting luck result (null on all markets) and CLA-507's blocked-FGA result (null). Kalshi threes mids already price 3PA volume and discount streaks. In NBA the lesson transfers to **model building** (use 3PA × shrunk 3P%, never rolling 3PM) but not to **leg selection against the price**.

Context, not a finding: joined threes legs hit +1.8 pp above the mid overall. This pools rungs and sides and is not a selector.

---

## 5. NCAAB: team-level analog on total tails

### 5.1 Persistence (366 teams with ≥ 10 games; split-half)

| FGA/g | eFG | Blocked-against share | Defensive block rate | 3PA rate |
|---|---|---|---|---|
| 0.49 | 0.44 | **0.27** | **0.56** | 0.71 |

At team level, conversion (eFG) is about as persistent as volume (FGA per game is driven by opponent and pace). The NHL premise holds only weakly here. Defensive block rate is a real trait. The offence's blocked-against share is mostly noise.

### 5.2 Total residual and tails (November cuts; test = December, n 931)

| Feature (game sum) | Dec mean `tres` T3 − T1 | Dec over-15 T3 − T1 | Dec under-15 T3 − T1 | Nov (in-sample) under-15 T3 − T1 |
|---|---|---|---|---|
| `bash` (offence blocked share) | −1.1 ± 1.4 | −2.0 ± 3.2 | +3.2 ± 3.2 | −0.5 ± 3.5 |
| `bdr` (defensive block rate) | +0.3 ± 1.4 | −0.6 ± 3.2 | **−3.3 ± 3.4** | **−6.2 ± 3.4** |
| `vol` (FGA per game) | +1.2 ± 1.4 | −0.1 ± 3.2 | **−5.9 ± 3.2** | −1.3 ± 3.5 |
| `luck` (eFG heat, both teams ≥ 8 games; Dec 8+ test) | +1.0 vs 0.0 | 17.3 vs 18.3% | 16.0 vs 18.3% | — |

Double sort with the close total as control (all games, November cuts; under-15 T3 − T1 within each total-line tercile; total-line cuts 143.5 / 152.5):

| Feature | Low total | Mid total | High total | Inverse-variance pooled |
|---|---|---|---|---|
| `bdr` | −10.3 ± 4.4 | +1.0 ± 3.8 | −6.2 ± 4.3 | **−4.6 ± 2.4 (z −1.9)** |
| `vol` | −11.8 ± 5.4 (T3 n 28) | −1.9 ± 4.3 | −7.7 ± 5.2 | about −5.5 ± 2.8 |

**Reading.**
- The offence blocked-share analog is dead in NCAAB.
- A weak, mechanism-plausible lead: games between two high-block defences, and high-FGA games, produce fewer 15+ point unders than the close implies. Blocks end possessions in live-ball transitions, and high FGA means more possessions, which cushions under tails.
- The lead is about 2 SE and mixes in-sample November cuts. It is also NCAAB, which stays off live tickets.
- Tag: `NCAAB_BLOCK_UNDERTAIL_LEAD`, research only. Test it jointly with CLA-511's 3P-luck over-tail lead and CLA-344's whistle over-tail lead, because all three are "fewer big unders" stories and may be one effect.

---

## 6. Per-sport analog table (brief deliverable)

| Sport | Analog of attempts → on-target (blocked / missed) | Data on disk | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NHL** | Shot attempts → SOG; blocked by opponents; missed (wide/high/iron) | Play-by-play for 600 games (`research/nhl/cos050_cos051_2026-12-22/phys/pbp`), box for Dec 26, production pmfs (`data/predictions/nhl_*.json`) | **+2 to +3 pp on 1+/2+ SOG claims for high-blocked-share forwards, −2.7 pp for low.** About 0.5 pp of Brier per 1,000 legs. No effect on points/goals legs, whose ask already holds volume (CLA-428) | Forward F520-1 (§7.5): frozen forward tilt, ≥ 30 slates, Dabble SOG legs plus the production pool |
| **NBA** | 3PA → 3PM; FGA → FGM; blocked FGA | ESPN summaries 2026-27 (box + play-by-play), 13,215 Kalshi legs with mid | None against the mid (§4). As a modelling rule: threes and points models must be volume × shrunk rate | Closed for leg selection. Keep `luck10` as a shadow field for post-mortems only |
| **NCAAB** | Team FGA, eFG luck, blocked-against share; defensive block rate | `data/cbb/summaries` (box, play-by-play, DraftKings close) | Total tails only: possibly −3 to −5 pp on under-15 in high-block or high-FGA games | F520-2: frozen cuts, January games, joint with CLA-511/344 leads, controlling for close total |
| **NFL** | Targets → receptions; pass attempts → completions; batted passes / throwaways ≈ blocked/missed | `data/raw/nfl_week_*.csv` (targets, receptions, CPOE), Kalshi rec/recy legs (CLA-408 `rec_legs_feat2`) | Already measured null on placed legs (catch rate, CLA-408). Expected ≤ 1 pp | Closed. A throwaway/batted test needs charting data not on disk (FTN is outside the allowed directory) |
| **NCAAF** | Same as NFL | `data/raw/cfb/summary` ESPN text (incompletions; "for N yards loss" parse trap from CLA-507) | Unpriced at 85%+; bowl season only | None until a priced NCAAF receiving ladder exists |
| **MLB** | Batter: PA → contact → hits, where K% is volume-like skill and BABIP is "blocked by fielders" noise. Pitcher: batters faced → whiffs → K, where foul and called-ball shares act like missed shots | Off-season. `research/mlb_specialist/backtests/*.json` (K/outs and batter walk-forward outputs), one-day Statcast sample; batter feature parquet in the Drive archive | Largest theoretical transfer: hits/TB floors priced off recent hits should under-rate high-contact low-BABIP hitters. Pitcher K floors: CSW% (MLB-01) is the attempt-level stat | 2027 spec (§7.6); gated on restoring `batters.parquet` |

---

## 7. Implementable output

### 7.1 Shadow feature: `NHL_BLOCKED_VOLUME_TILT` v2 (supersedes CLA-507's informal tag)

```
Inputs (as of puck drop − 60 min; NHL regular season; skater with ≥ 5 prior games):
  att_s   = Σ prior (SOG incl. goals + missed + own shots blocked)    # play-by-play
  blk_s   = Σ prior own shots blocked (blocked-shot events, shooter = skater)
  f_blk   = blk_s / att_s
  q1, q2  = production v3 P(SOG ≥ 1), P(SOG ≥ 2) from the last pmf file generated before start
Constants (frozen Dec 28, fitted on forwards Oct 22–Dec 22, n 5,374):
  M_F = 0.2177, B1 = 0.242, B2 = 0.303, HALF = 0.5   # half-strength for forward test
Rule (forwards only; defencemen pass through unchanged):
  q1' = clip(q1 + HALF·B1·(f_blk − M_F), 0.005, 0.995)
  q2' = clip(q2 + HALF·B2·(f_blk − M_F), 0.005, 0.995)
  tag = "BLK_HI"  if f_blk ≥ 0.25
        "BLK_LO"  if f_blk < 0.185
        else "BLK_MID"
Never: apply on-net accuracy (f_acc) or a combined conversion ratio; apply to defencemen;
       apply to points/goal/assist legs; use the tag as a veto on any Kalshi ticket.
```

### 7.2 Prototype (Python, unexecuted here; mirrors the jq in `CLA-520_scripts/README.md`)

```python
from dataclasses import dataclass

M_F, B1, B2, HALF = 0.2177, 0.242, 0.303, 0.5
CUT_LO, CUT_HI = 0.185, 0.25

@dataclass
class SkaterAsOf:
    grp: str          # "F" or "D"
    n_prior: int
    att: int          # prior attempts (SOG + missed + own blocked)
    blk: int          # prior own shots blocked

def clip(p, lo=0.005, hi=0.995):
    return max(lo, min(hi, p))

def blocked_volume_tilt(s: SkaterAsOf, q1: float, q2: float) -> dict:
    if s.grp != "F" or s.n_prior < 5 or s.att == 0:
        return {"q1_adj": q1, "q2_adj": q2, "f_blk": None, "tag": "NA"}
    f = s.blk / s.att
    tag = "BLK_HI" if f >= CUT_HI else ("BLK_LO" if f < CUT_LO else "BLK_MID")
    return {"q1_adj": clip(q1 + HALF * B1 * (f - M_F)),
            "q2_adj": clip(q2 + HALF * B2 * (f - M_F)),
            "f_blk": round(f, 4), "tag": tag}
```

Unit-test goldens (from §3.5): a forward with `f_blk` 0.30 and q1 0.80 → q1′ = 0.80 + 0.5·0.242·0.0823 = 0.80996. With `f_blk` 0.10 and q1 0.90 → q1′ = 0.90 − 0.5·0.242·0.1177 = 0.88576. Defencemen, or `n_prior` < 5, return the inputs unchanged.

### 7.3 Shadow-output schema `cla520.shotconv.v1` (one row per skater per slate; JSONL)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla520.shotconv.v1` |
| `generated_pt` | ISO time | must be < `start_utc` |
| `slate_date`, `event_id`, `athlete_id`, `player`, `team`, `grp` | | `grp` ∈ F/D |
| `n_prior`, `att_prior`, `blk_prior`, `miss_prior`, `sog_prior` | int | season to date |
| `f_blk`, `f_acc_log_only` | float | `f_acc` is logged and never applied |
| `q1_prod`, `q2_prod`, `prod_generated` | float, ISO | last pre-start pmf |
| `q1_adj`, `q2_adj`, `tag` | float, str | from §7.1 |
| `dabble_line`, `dabble_side`, `dabble_novig` | nullable | when a Dabble SOG leg exists |
| `promoted` | bool | always `false` |
| `result_sog`, `graded_at` | nullable | filled after settlement from box score |

### 7.4 Post-mortem attribution (all sports, after settlement)

For any missed count leg, add the shot-path tags:
- NHL SOG/points: `ZERO_ATT`, `ATT_BLOCKED` (≥ 1 attempt blocked and SOG below the line), `ATT_MISSED`, `CONV_ONLY`.
- NBA threes: `LOW_3PA` (3PA < 0.6 × vol10) versus `COLD_3P` (3PA ≥ vol10 and 3P% < p3s − 0.15).
- NFL receptions: `LOW_TGT` versus `CATCH_SHORT` (CLA-408 definitions).

The ratio of volume-miss to conversion-miss tags tells the next brief whether a volume or a conversion fix is worth anything. CLA-334 found 61 of 68 NHL floor misses were attempts without SOG: "conversion" misses that no pre-game feature predicted.

### 7.5 Forward tests registered (from Dec 28; none may read Dec 27+ results before its end date)

| ID | Hypothesis | Population | End | Pass rule |
|---|---|---|---|---|
| F520-1 | Half-strength `f_blk` tilt lowers Brier for production NHL SOG 1+ and 2+ claims on forwards | All forwards with a pre-start pmf, ≥ 30 slates (about 4,000 rows) | ≥ Jan 31, 2027 | Player-clustered ΔBrier t ≤ −3.0 on 1+ **and** negative on 2+; negative in each of three equal sub-periods; 85%+ pool T3 − T1 > 0 |
| F520-2 | High combined defensive block rate (and FGA volume) lowers the 15+ under-tail rate in NCAAB, controlling for the close | All lined D1 games, cuts frozen from games before Dec 27 | End of NCAAB regular season | Inverse-variance pooled z ≤ −3.0 inside total-line terciles; tested **jointly** with CLA-511/344 over-tail leads (one look) |
| F520-3 | NBA NO threes legs on `luck10` T3 beat the mid | Kalshi `player_threes` NO legs | 30 slates | t ≥ 3.0 date-clustered; else retire the NBA analog |

### 7.6 MLB 2027 specification (design only)

- Batter hits floors: `contact_vol` = PA × (1 − K%_shrunk); `babip_luck` = last-15 BABIP − shrunk career BABIP (shrinkage k = 800 balls in play). Prediction: YES "1+ hit" legs with `babip_luck` ≤ −0.06 beat the price.
- Pitcher K floors: CSW% (MLB-01) as the attempt-level stat. `k_luck` = last-3 K% − CSW%-implied K%.
- Both need `research/mlb_specialist/data/features/batters.parquet` restored from the Drive archive and Kalshi MLB ladders. Test against the mid, not the specialist model.

### 7.7 Promotion criteria (all must hold; Blaine's sign-off required regardless)

1. Forward t ≥ 3.0 against the **price** where a price exists (Dabble no-vig for NHL SOG; mid for Kalshi). Against the production model is not enough for any live use.
2. It survives the multiple-testing ledger (§9) with Holm across all CLA-520 looks plus the CLA-149/239/334/428/499/507/512 NHL-01 looks.
3. One untouched holdout month is scored once.
4. It is paper-tested on single legs first. It never enters a Kalshi parlay as a veto or booster. NHL SOG has no Kalshi venue, and Protected Picks rules are unchanged.
5. Dabble use keeps slips at exactly 16 legs. A tag only re-ranks SOG candidates and never forces a SOG leg in. Within one game, pairs stay inside the CLA-336 caps (2 SOG legs per game, 4 per slip).

---

## 8. Red team (Maya)

- **M1. Position confounding.** The strongest cell (all skaters, `f_blk` 1+, t 4.62) is mostly forwards against defencemen: defencemen have blocked shares near 0.36 and different production bias. Only forwards-only numbers are quoted as evidence, and the tilt is forwards-only.
- **M2. Not independent of CLA-507.** The rows and production join are the same 8,113 as CLA-507's. §3.2's forward result *is* the CLA-507 result. What is new here: the joint versus solo decomposition (§3.3), the defence damage from `f_acc`, the 85%+ cells and the Dec 26 forward check.
- **M3. Model-relative only.** No Kalshi NHL SOG market exists (CLA-334). The 85%+ pool is a production pool, not a priced pool. Beating production is a reason to fix production (research), not to place anything.
- **M4. Look-ahead.** Production files are filtered to `gen < start` (CLA-507 join; 4,601 post-drop files excluded per CLA-239). As-of features use strictly prior games. NCAAB rows are guarded at `d < 2026-12-27T08:00Z` (max in sample Dec 24).
- **M5. Dec 26 rebuild.** Season-to-date blocked share for Dec 26 is the last as-of row plus that row's own game. If a skater's last game before Dec 26 was outside the play-by-play extract (Dec 23 has no play-by-play), his share is one game stale. This biases toward zero, not toward the result.
- **M6. NCAAB in-sample cuts.** The total-line double sort uses November cuts on November plus December games, so it is not fully out of sample. The December-only `bdr` cell (−3.3 ± 3.4) is the honest number.
- **M7. Fading-signal pattern.** Every NHL conversion flag before this one (CLA-149 `cr`, CLA-239 `LOWCONV`, CLA-499 `f_hi`) weakened in December. The `f_blk` gap shrank from +7.7 to +6.3 pp across folds but kept its t. Treat F520-1 as likely to shrink further.
- **M8. NBA mid.** The mid is treated as the leg probability (CLA-274). 680 of 3,420 legs dropped for < 5 prior games, so rookies and returning players are under-represented.

---

## 9. Multiple-testing ledger (this brief)

| Block | Looks |
|---|---|
| NHL tercile residuals (3 features × 10 fold/group/rung rows) | 30 |
| NHL linear tilts (8 rows × 3 variants) | 24 |
| NHL 85%+ pool cells (2 groups × 3 features) | 6 |
| NHL Dec 26 forward (terciles 1+/2+, ΔBrier 1+/2+, pool) | 5 |
| NBA threes (3 features × 2 sides × 2 windows) | 12 |
| NCAAB totals (4 features × 2 months × 3 outcomes) | 24 |
| NCAAB controls (2 features × 3 total bins, luck 2 windows) | 8 |
| **Total** | **109** |

The Bonferroni bar is |z| ≈ 3.5 (α 0.05 two-sided). Only M1's confounded cell clears it. There are 0 promotions and 3 forward tests registered.

---

## 10. Impact on the brief's priorities

- **Protected star floors (Kalshi *PROT YES):** no change. No NHL SOG venue exists. NBA threes show no selector. Protected Picks and the 96c+ `*PROT YES` bar stand.
- **Right-tail breakouts:** the NHL 2+ SOG tilt (+6.8 pp T3 − T1) is the only right-tail-relevant effect. It applies only to Dabble More legs. CLA-428's in-sample L2 (More with high blocked share hit 47% vs 77%) points the **other way** against Dabble's price, so do not use it until F520-1 grades Dabble legs separately.
- **Independent extreme tail-total boosters:** nothing for NHL (CLA-512: shots allowed, not blocks). NCAAB has a weak lead but stays off live tickets.
- **Dabble 16-leg accuracy:** this is the only plausible live destination, as a re-ranker of SOG candidates. Slips stay at exactly 16 legs, with per-game caps unchanged.
- **Combo multiplier efficiency:** none. NHL SOG legs are near independent (CLA-334). No change to pairing.
- **Pre-bet and post-mortem auditing:** adopt the §7.4 shot-path tags. They are cheap, and they settle whether misses are volume or conversion.

---

## 11. Exploration notes (Sora; for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there, because this brief may write only its own report)

- Wherever a model is fed **converted counts** (SOG, makes, receptions), the non-converted share is a mispricing signal against that model. Wherever the **market** forms the price from attempts, it is not. Diagnose a sport by asking which of the two the price uses.
- A blocked attempt is the one non-conversion with a clean "volume is hidden" story: the shooter got the attempt, so his role is intact. Missed and accurate shots mix skill and location. Expect distance and angle (`xCoord`/`yCoord`) to absorb `f_acc`, as CLA-499 predicted for direction.
- NCAAB: three separate "fewer big unders" leads now exist (3P luck CLA-511, whistle CLA-344, block rate here). Test them as one family before spending more looks.
- MLB 2027: BABIP is the cleanest "blocked by the defence" noise term in any core sport. It is the best candidate for this idea to beat a price, once batter data and Kalshi ladders exist.

---

## 12. Files (`research/claude_architect/reports/CLA-520_scripts/`)

| File | Rows | Content |
|---|---|---|
| `nhl_j520.jsonl` | 8,113 | Production SOG claims joined to `f_acc`, `f_blk`, `f_hi`, `pa`, `pb` |
| `res_nhl_terciles.jsonl` | 30 | §3.2 cells |
| `res_nhl_tilt_wf.jsonl` | 8 | §3.3 walk-forward tilts |
| `res_nhl_85pool.jsonl` | 6 | §3.4 |
| `nhl_d26.jsonl`, `res_nhl_d26.json` | 394 / 1 | §3.5 Dec 26 forward check |
| `nba_asof3.jsonl` | 7,578 | As-of 3PA/3PM per player-game (2026-27) |
| `nba_legs3.jsonl`, `res_nba_threes.json` | 2,740 / 1 | §4.2 |
| `ncaab_tg.jsonl` | 2,757 | Team box per game (FG, 3P, FT, blocks, OREB, TOV), pre-holdout |
| `ncaab_asof.jsonl` | 1,564 | As-of team features + DraftKings close total |
| `res_ncaab_totals.jsonl`, `res_ncaab_control.jsonl` | 8 / 8 | §5.2 |
| `README.md` | — | Programs and goldens |
