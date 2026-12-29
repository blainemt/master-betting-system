# CLA-544 — Cross-Sport Transfer: "By sport"

**Worker 2, Claude Architect. Written Dec 28, 2026, 01:30–02:05 PT. Research only.** I placed no bets, created no RFQs, edited no production code, opened no SQLite database and read no result for a game dated Dec 27, 2026 or later. Every number below comes from inline `jq` programs (Python needed approval in this runner). The programs are in `CLA-544_scripts/README.md`. `CLA-544_scripts/by_sport_transfer_shadow.py` is an **unexecuted** port.

---

## 0. Bottom line

1. **What the topic is.** "By sport" is the heading of the first table in GB-145 §2 (`research/discovery/all_sport_booster_universe.md:21`), which counts tight 80–98¢ booster sides by sport for Dec 26. The heading carries no hypothesis (this is the heading-as-topic pattern noted in CLA-183). I tested the idea it implies: **sport is a useful partition for booster legs.** Concretely, (a) a sport-level or sport×class calibration shift improves the leg probability, and (b) a class lesson learned in one sport carries over to another.
2. **Sport-level calibration does not transfer, and is not needed.** On 6,031 placed Kalshi legs priced 80–99¢, a class×side×band shift learned on the other sports and applied to the held-out sport changed Brier by −0.00114 to +0.00422, with |z| ≤ 1.70 in every sport. A walk-forward version (prior dates only, 4,409 legs, 351 games) gave own-sport, pooled, cross-sport and sport-only shifts with |z| ≤ 1.36 everywhere. On 17,085 offered tracker legs, the mid is calibrated within ±0.2 pp in NBA and NCAAB and +2.1 pp (z 1.78) in NHL. On 173,000 research-tail predictions across all six sports, sport×band errors are within ±2.3 pp with **opposite signs between sports**, so the transferred shift is about 0 and changes Brier by under 0.000002.
3. **One class lesson transfers inside the core-4 and fails in NCAAB.** Full-game total NO at 85¢+ hit 41/43 in NBA, 28/29 in NHL and 4/4 in NFL: 74/77 against a 0.897 mean ask, +6.4 pp, game-clustered z 2.57, exact binomial p 0.037. The same class in NCAAB hit 75/84 against 0.899 (−0.6 pp, z −0.14), and the offered NCAAB total NO universe at 85¢+ sits on its mid (+0.8 pp, z 0.66, 1,708 legs). This is the same placed-leg data CLA-452 and CLA-493 already looked at, so it is **not new evidence**. It stays shadow lead S544-1 until a forward test.
4. **One new offered-universe cell is a shadow lead, below the brief's 85% focus.** NHL player-points NO at 80–85¢ hit 87.7% against an 81.4% mid (+6.3 pp, z 2.73, 325 legs, 93 games). It is positive in both halves (+5.2 pp to Dec 12, +10.8 pp after) and on 10 of 14 dates, and still +5.3 pp without Dec 3. It is one of 22 cells, so it is S544-2, shadow only.
5. **Sport matters for supply and for rule-level exclusions, not for the probability.** On Dec 26 there were 242 NBA, 49 NHL, 41 NFL (one game) and 31 NCAAF (two bowls) tight game-line sides at 90¢+. Independent legs are paid about 99–101% of their standalone odds, so value comes from **games**, not sides. MLB has no Kalshi legs in our corpus (0 in December). Its research tables are calibrated at 90%+ (+0.1 pp on 88,000 rows), so MLB transfer is a 2027 test plan.
6. **Promotions: 0.** No new live rule. The standing rules are unchanged: the mid is the leg probability in every sport, `*PROT` YES needs 96¢+, NCAAB stays off live tickets, and one leg per game for boosters.

---

## 1. What "By sport" refers to, and the hypothesis tested

The auto-replenisher makes a "Cross-Sport Transfer: <heading>" brief from each heading of a discovery note. CLA-543 (running now) is "2. Booster-leg counts", CLA-544 is its first sub-table "By sport", and CLA-545 is the next one, "By series". The GB-145 table lists, by sport, the count of market sides at 80/85/90/95%+ with 5+ contracts displayed and a spread of 5¢ or less, plus `*PROT` YES counts.

So the implied idea is that sport is a meaningful axis for booster legs. That splits into two falsifiable claims:

| Claim | Falsifiable form | KPI |
|---|---|---|
| H1: sport-level calibration | A shift by sport (or sport×class×band) on top of the price lowers out-of-sample Brier | ΔBrier < 0 with game-clustered z ≤ −3 |
| H2: cross-sport transfer | A shift learned on the other sports lowers Brier in the held-out sport (leave-one-sport-out) | same |
| H3: class transfer | A class result (for example, tail-total NO 85¢+) holds in every sport where the class exists | sign agreement plus per-sport z, exact binomial |
| H4: supply | Independent 90¢+ booster supply per slate differs by sport enough to change ticket construction | count of games with a tight 90¢+ game-level side |

Prior work this brief builds on, without repeating it: CLA-263/295 (sport and sport×class shifts are null on placed legs; placed-leg table `wf_plc.jsonl`), CLA-452 (by-sport post-mortem; tail-total NO 85¢+ 103/107 lead), CLA-493 (follow-through; per-game z 1.39), CLA-451 (booster counts), CLA-183 (six-sport research tails `tails.jsonl`) and CLA-103 (offered tracker panel `panel_trk.jsonl`). CLA-542 (finished during this run) independently reports that a sport×class offset fails walk-forward on its combo-access panel, which agrees with §4.1.

---

## 2. Data

| Source | Rows used | Sports | Dates | Probability fields |
|---|---|---|---|---|
| `CLA-295_scripts/wf_plc.jsonl`, unique placed Kalshi legs | 6,031 at ask 0.80–0.99 (7,272 in all) | NBA 3,927, NHL 1,022, NFL 542, NCAAB 502, NCAAF 38 | Sep 23–Dec 26 (game date from ticker) | ask, outcome, game key |
| `CLA-103_scripts/panel_trk.jsonl`, offered tracker legs | 17,085 at ask 0.80–0.99 | NBA props 8,018, NCAAB lines 7,787, NHL points 1,280 | Dec 3–25 | ask, mid, production `cal_p`, outcome |
| `CLA-183_scripts/tails.jsonl`, research tail predictions | 172,488 at q 0.90–1 | MLB 88,240, NFL 54,665, NCAAB 21,251, NHL 3,291, NCAAF 3,275, NBA 1,766 | multi-season, date-clustered | model q, outcome |
| `gb145_rfq_experiments/series_table.json` | 187 series | supply counts, Dec 26 | Dec 26 5:00 PM PT snapshot | — |
| `CLA-452_scripts/res_dabble_sport.json` | 902 graded Dabble 16-leg slip legs | NBA 462, NHL 402, NFL 38 | Sep–Dec | logged `pf`, Dabble no-vig `q` |

Leakage controls: the walk-forward arm (T1b) uses only legs whose game date is strictly earlier than the leg being scored. LOSO arms (T1, T3b) never use the held-out sport. Placed legs are dated by the ticker's game date, not the ticket slate date (the CLA-295 trap). Dec 27+ games are absent from every input.

---

## 3. Methods

- **Bands.** Placed and offered legs: 80 = [0.80, 0.85), 85 = [0.85, 0.90), 90 = [0.90, 0.96), 96 = [0.96, 0.99). Research tails: 90 = [0.90, 0.95), 95 = [0.95, 0.98), 98 = [0.98, 1). The 96¢ cut matches the standing `*PROT` rule.
- **Cell.** `class|side|band`, with class as in CLA-452: `prot_floor_yes`, `std_prop_yes`, `prop_no_ceiling`, `game_line`.
- **Shift.** `s = Σ(y − a) / (n + 50)` (shrunk toward 0 with pseudo-count 50). Prediction `p = clip(a + s, 0.5, 0.995)`.
- **Arms.**
  - T1 LOSO: `s` from the same cell in every other sport.
  - T1b walk-forward, four arms on prior dates only: own sport + cell; pooled cell, all sports; cross-sport cell (pooled minus own); sport-only (no class).
  - T3b: analytical LOSO on research tails. With a uniform additive shift `s` and the own-sport residual `d`, ΔBrier = s² − 2·s·d.
- **Score.** ΔBrier against the ask (placed) or the mid (offered). The z is game-clustered: mean of the per-leg Brier difference over sqrt(Σ_g E_g²)/n. Research tails are clustered by date, since no game key exists.
- **Class transfer (H3).** Game-line subclasses (total, team total, spread/win margin, ML) by sport and side at 85¢+. Exact binomial tails at the mean ask, plus game-clustered and date-clustered z.
- **Multiple-testing ledger.** This brief made 5 (T1) + 25 (T1b) + 25 (T2) + 17 (T3) + 17 (T3b) + 31 (T4) + 3 (T4b) + 2 (T2b) = **125 looks**. A Bonferroni 5% two-sided threshold at 125 looks is |z| ≥ 3.35. No look reaches it.

---

## 4. Results

### 4.1 H1/H2 on placed legs: sport shifts do not transfer (T1, T1b)

**T1 — leave-one-sport-out, placed legs at 80–99¢**

| Held-out sport | Legs | Games | Hit − ask (pp) | z (resid) | Mean transferred shift (pp) | Brier at ask | ΔBrier LOSO | z |
|---|---|---|---|---|---|---|---|---|
| NBA | 3,927 | 193 | −0.7 | −1.18 | −0.3 | 0.09984 | −0.00024 | −0.70 |
| NHL | 1,022 | 136 | +1.3 | +1.13 | −0.1 | 0.09270 | −0.00004 | −0.11 |
| NFL | 542 | 47 | −3.1 | −1.64 | −0.3 | 0.11963 | −0.00114 | −1.35 |
| NCAAB | 502 | 191 | −2.8 | −1.46 | +0.5 | 0.11303 | +0.00025 | +0.52 |
| NCAAF | 38 | 20 | +0.4 | +0.08 | −1.6 | 0.09169 | +0.00422 | +1.70 |

**T1b — walk-forward, games Dec 2–26 (4,409 legs, 351 games; Brier at ask 0.10433)**

| Arm | ΔBrier, all | z | NBA z | NHL z | NFL z | NCAAB z |
|---|---|---|---|---|---|---|
| Own sport + cell | +0.00011 | +0.56 | +0.40 | +1.36 | −1.00 | −0.15 |
| Pooled cell | −0.00015 | −0.68 | −0.98 | +1.31 | −0.96 | +0.70 |
| Cross-sport cell only | −0.00015 | −0.72 | −1.31 | +0.76 | −0.93 | +1.10 |
| Sport only | −0.00009 | −0.59 | −0.19 | +0.20 | −1.03 | −0.26 |

The own-sport cell is the "by sport" idea in its purest form, and it is the worst arm (positive ΔBrier, so it hurts). The cross-sport arm is slightly better than own-sport because it pools more legs, but no arm reaches |z| 1.4 in any sport. NFL looks best (−0.00103 to −0.00165), but it has 8 games in the walk-forward window. This matches CLA-295 (sport shift null, Brier 0.10145 at the ask vs 0.10148 with a sport shift).

### 4.2 H1 on the offered universe: the mid is the leg probability in every sport (T2)

Offered tracker legs at 80–99¢, hit − mid (pp), game-clustered z:

| Sport (families) | Side | 80–85 | 85–90 | 90–96 | 96–99 | All bands | Brier ask / mid / cal_p (all) |
|---|---|---|---|---|---|---|---|
| NBA (points, rebounds, assists, threes) | NO | −1.6 (−1.23), n 1,228 | 0.0 (−0.06), 1,560 | +0.5 (0.83), 1,903 | −0.6 (−0.78), 703 | −0.2 (−0.41), 8,018 | 0.10643 / 0.10631 / 0.10629 |
| | YES | −0.5 (−0.36), 816 | +1.1 (0.85), 862 | −0.6 (−0.53), 853 | +1.0 (0.54), 93 | | |
| NCAAB (spread, total, ML) | NO | +0.8 (0.55), 712 | 0.0 (0.02), 1,143 | −0.1 (−0.13), 1,888 | +0.6 (1.04), 1,247 | −0.1 (−0.11), 7,787 | 0.09188 / 0.09175 / 0.09692 |
| | YES | −1.4 (−0.75), 532 | −1.2 (−0.83), 683 | −0.4 (−0.37), 1,155 | +1.1 (1.27), 427 | | |
| NHL (player points) | NO | **+6.3 (2.73), 325** | +0.6 (0.34), 435 | +0.9 (0.62), 482 | −3.9 (−0.77), 33 | +2.1 (1.78), 1,280 | 0.09676 / 0.09699 / 0.09653 |

- In every sport the mid is within about 1 pp of the hit rate in the 85%+ bands that matter for Kalshi legs. Production `cal_p` loses to the mid by 0.005 Brier in NCAAB. That is the known NCAAB overconfidence (CLA-460: selection on a noisy model).
- **S544-2, NHL points NO 80–85¢.** Hit 0.877 against mid 0.814. To Dec 12: 262 legs, 77 games, +5.2 pp (z 2.00). After Dec 12: 63 legs, 16 games, +10.8 pp (z 2.23). Per-date residual sums are positive on 10 of 14 dates, and Dec 3 alone gives +5.2 of the +20.5 total (without it, +5.3 pp). The 85–96¢ NHL bands next to it are only +0.6/+0.9, and placed NHL NO ceilings at 85¢+ were +1.5 pp (z 1.21). This looks like the market under-pricing a low-probability tail for depth skaters at the 80–85¢ price point. It is one of 22 cells, below the 85% focus, and the NHL has no `*PROT` series, so it matters only as a future Kalshi NO booster or a Dabble "less" input. Shadow only.

### 4.3 H2 on research tails, all six sports: errors do not share a sign (T3, T3b)

| Sport | 90–95: n, hit − q (pp), z | 95–98 | 98+ | LOSO ΔBrier ×1e5 (90 / 95 / 98) |
|---|---|---|---|---|
| MLB | 65,087, +0.1, 0.60 | 23,153, +0.1, 0.29 | — | 0.00 / −0.00 / — |
| NFL | 23,447, +0.4, 2.48 | 21,831, +0.2, 1.63 | 9,387, −0.3, −1.69 | −0.01 / 0.00 / −0.01 |
| NCAAB | 6,528, −0.5, −1.36 | 7,401, −0.5, −1.81 | 7,322, −0.2, −1.59 | +0.02 / +0.02 / −0.00 |
| NHL | 1,702, −0.5, −0.67 | 1,546, **−1.3, −2.36** | 43, +1.8 (43/43) | +0.02 / +0.02 / +0.10 |
| NCAAF | 1,596, +0.9, 0.80 | 1,095, +1.2, 1.65 | 584, −0.0, −0.06 | −0.02 / −0.01 / +0.01 |
| NBA | 741, **+2.3, 2.72** | 726, +0.9, 1.39 | 299, −0.3, −0.42 | −0.06 / −0.01 / −0.01 |

- These tables are our own research models, not market prices, so this tests whether **model miscalibration** transfers across sports. It does not. NBA tails are under-confident at 90–95 and NHL tails are over-confident at 95–98, and the pooled shift from the other sports is 0.0–0.3 pp, because MLB and NFL dominate the pool and are calibrated. In 6 of 17 cells the transferred sign disagrees with the held-out sport's own sign.
- **MLB** is the only sport with no Kalshi or Dabble legs in our corpus. Its research tables (`mlb_A/D/F/R`) are calibrated at 90–98% on 88,000 rows (+0.1 pp). The MLB analog is therefore well specified on the model side and untestable on the market side until the 2027 season.

### 4.4 H3: class transfer — tail-total NO holds in the core-4 and fails in NCAAB (T4)

Placed game-line legs at 85¢+, by subclass:

| Subclass, side | NBA | NHL | NFL | NCAAF | NCAAB |
|---|---|---|---|---|---|
| Full-game total, NO | **41/43**, ask 0.893, +6.1, z 1.70, p_up 0.145 | **28/29**, 0.904, +6.1, z 1.62, p 0.221 | 4/4, 0.888 | 1/1 | 75/84, 0.899, −0.6, z −0.14 |
| Team total, NO | 26/27, 0.889, +7.4, z 1.51 | 2/2 | 1/1 | — | — |
| Team total, YES | 33/40, 0.900, −7.5, z −1.10 | 4/5 | 8/9 | 10/10 | — |
| Full-game total, YES | 36/40, 0.890, +1.0 | 6/6 | 1/1 | 8/8 | 112/133, 0.908, −6.6, z −1.48, p_lo 0.010 |
| Spread / margin, NO | 61/68, 0.889, +0.8 | 22/25, 0.902, −2.2 | 3/5 | 10/13, 0.897, −12.8 | 151/166, 0.907, +0.2 |

Pooled transfer sets:

| Set | Legs | Games | Dates | Hits | Mean ask | Hit − ask | z (game) | z (date) | Exact p (upper) | To Dec 15 / after |
|---|---|---|---|---|---|---|---|---|---|---|
| Core-4 full-game total NO (NBA, NHL, NFL, NCAAF) | 77 | 61 | 13 | 74 | 0.897 | +6.4 | 2.57 | 2.42 | 0.037 | 32/33 vs 29.9 exp; 42/44 vs 39.2 |
| Core-4 incl. team-total NO | 107 | 66 | 13 | 103 | 0.895 | +6.7 | 2.82 | 2.40 | 0.0099 | 46/48 vs 43.3; 57/59 vs 52.5 |
| NCAAB full-game total NO | 84 | 60 | 5 | 75 | 0.899 | −0.6 | −0.14 | −0.11 | 0.654 | 46/52 vs 46.7; 29/32 vs 28.8 |

Reading:
- **The class lesson transfers between NBA and NHL**: the same +6.1 pp in both, from independent games, scoring systems and makers. That is the strongest cross-sport agreement in this brief.
- **It does not transfer to NCAAB**, either on placed legs (−0.6 pp) or on the offered universe (+0.8 pp vs mid, z 0.66, 1,708 legs). Two explanations fit, and the data cannot separate them. (a) NCAAB extreme totals are priced off a noisier market. (b) Our NCAAB legs were chosen by the overconfident production model (CLA-460), which would erase any market edge.
- **Not new evidence.** The 107-leg set is the CLA-452 set (103/107), and CLA-493 judged it per game at z 1.39 under a different per-game aggregation. The data is unchanged; only the transfer framing is new. Promotion needs t ≥ 3.0 forward. The Dec 27+ holdout is sealed, so the forward test starts with the first unsealed slate after Blaine opens it.
- Spread/margin NO does not transfer cleanly: NBA +0.8, NHL −2.2, NCAAF −12.8 (13 legs), NCAAB +0.2. This agrees with CLA-452 ("alt-spread NO fails late"). Team-total YES is negative in NBA (−7.5 pp). That is the "underdog stays close" script CLA-451 found in same-game pairs.

### 4.5 H4: supply by sport (Dec 26 snapshot)

Tight sides (5+ contracts displayed, spread of 5¢ or less, ask 80–98¢), non-`*PROT`:

| Sport | Game-line sides 85 / 90 / 95%+ | Prop sides 85 / 90 / 95%+ | `*PROT` YES 80% / 90%+ | Games on slate | Independent-booster ceiling (1 per game) |
|---|---|---|---|---|---|
| NBA | 335 / 242 / 103 | 372 / 266 / 155 | 76 / 31 | full slate | about 1 per game |
| NHL | 88 / 49 / 22 | 266 / 218 / 140 | 0 (no PROT series) | full slate | about 1 per game, mostly total NO |
| NFL | 55 / 41 / 19 | 116 / 89 / 55 | 21 / 6 | 1 (WAS@MIN) | 1 |
| NCAAF | 49 / 31 / 17 | 0 | 0 | 2 bowls | 2 |
| NCAAB | 0 tight on D26 (58/39 all dates) | — | — | — | excluded by rule |
| MLB | not listed (offseason) | — | — | 0 | 0 until 2027 |

Implication: the payout from boosters is limited by the **number of independent games**, not by the side counts in the GB-145 table. Same-game additions return 92–96% of face value (GB-145 §3), and same-game booster pairs double-miss 2.2× (CLA-451). The rows that look biggest in the table (NBA props, NHL player NO) are mostly same-game ladder rungs.

### 4.6 Dabble 16-leg accuracy by sport (from CLA-452, re-read)

| Sport | Legs | Slips | Hit | Logged `pf` | Hit − pf (pp) |
|---|---|---|---|---|---|
| NBA | 462 | 61 | 0.636 | 0.646 | −0.9 |
| NHL | 402 | 47 | 0.701 | 0.695 | +0.6 from the two means; the source's own `d_pf_pp` field is −0.1 (computed on a different row basis in CLA-452, not re-derived here) |
| NFL | 38 | 3 | 0.711 | 0.729 | −1.8 |

The Dabble engine is calibrated by sport too. The by-sport differences are on the "more" side: NBA more +5.9, NHL more +6.7, NFL more +7.2 on 16–95 legs, which the engine under-prices, against "less" −1.8 to −2.4 in NBA/NHL. That is a side effect, not a sport effect, and is out of scope here (see CLA-466: the Dabble 16-leg failure is at the leg level, floor 0.92).

---

## 5. Per-sport transfer card

| Sport | Analog of the "by sport" idea | Data on disk | Measured effect on leg hit probability | Expected effect if used | Test plan |
|---|---|---|---|---|---|
| **NBA** | Sport×class shift on `*PROT` floors, NO ceilings, game lines | 3,927 placed, 8,018 offered, 1,766 tails | Sport shift null (LOSO z −0.70; WF z −0.19). Total NO 85¢+ 41/43; team-total NO 26/27; PROT YES <96¢ −4.5 pp (the existing rule) | 0 pp from a sport shift. Tail-total NO lead about +6 pp (shadow) | Forward S544-1 by game; keep 96¢ PROT floor; mid as leg p |
| **NHL** | Same, plus total NO boosters (no PROT series) | 1,022 placed, 1,280 offered points, 3,291 tails | Sport shift null (z −0.11). Total NO 85¢+ 28/29. Points NO 80–85¢ +6.3 pp vs mid (S544-2). Tails over-confident 95–98 (−1.3, z −2.36) | Booster accuracy roughly 1–6 pp above ask on total NO (shadow) | Forward S544-1 and S544-2; goalie/xG veto stays a filter, not a shift |
| **NFL** | Same; weather-filtered total/spread boosters | 542 placed (47 games), 54,665 tails | LOSO −0.00114 (z −1.35), 8 WF games. PROT YES 85¢+ −10.5 pp (50 legs, 6 games). Total NO 4/4 | Unmeasurable at 1–2 games per day off Sundays | Pool NFL into S544-1; per-game cap of 1 booster; no NFL-specific shift until 100+ games |
| **NCAAB** | Same class lesson as the core-4 | 502 placed, 7,787 offered, 21,251 tails | Total NO 85¢+ 75/84 (−0.6): **class transfer fails**. Total YES 85¢+ 112/133 (−6.6, p_lo 0.01). Mid calibrated; `cal_p` worse | None for live (excluded). Research: NCAAB is the negative control for S544-1 | Keep as out-of-sport placebo arm in the S544-1 shadow; never live |
| **NCAAF** | Bowl total/spread boosters | 38 placed (20 games), 3,275 tails | Team-total YES 10/10, total YES 8/8, spread NO 10/13 (−12.8). Tails calibrated (+0.9/+1.2) | Too few games to estimate; bowl season ends Jan | Pool with core-4 under S544-1; report separately; no sport shift |
| **MLB** | Total/run-line tail boosters and K/outs floors in 2027 | 0 Kalshi legs (CLA-478); 88,240 research tails | Research tails calibrated (+0.1 pp at 90–95 and 95–98) | Unknown on market prices; model side calibrated | On the 2027 opening slates, run the T2 cell table on the first 500 offered MLB legs at 85¢+ against the mid before any MLB leg goes live |

---

## 6. Implementable output

### 6.1 Feature definitions

| Feature | Definition | Window / threshold |
|---|---|---|
| `band` | 80: ask in [0.80, 0.85); 85: [0.85, 0.90); 90: [0.90, 0.96); 96: [0.96, 0.99) | price at build time |
| `cls` | `prot_floor_yes` if the series contains PROT and side=yes; `game_line` if the series matches GAME, SPREAD, TOTAL, WINMARGIN, 1H, 1Q or ML; else `prop_no_ceiling` (NO) or `std_prop_yes` (YES) | ticker prefix |
| `gl_sub` | `team_total` (TEAMTOTAL), `total` (TOTAL), `spread` (SPREAD, WINMARGIN), `ml` | ticker prefix, game lines only |
| `s_own`, `s_cross`, `s_pool`, `s_sport` | Σ(y − a)/(n + 50) over prior-date legs in the same cell: own sport, other sports, all sports, or sport only | strictly earlier game date |
| `F_TTNO85` (S544-1) | game line, `gl_sub` in {total, team_total}, side NO, ask ≥ 0.85, sport in {nba, nhl, nfl, ncaaf} | — |
| `F_TTNO85_PLACEBO` | same with sport = ncaab (research only) | — |
| `F_NHLPTSNO80` (S544-2) | NHL player points, side NO, ask in [0.80, 0.85) | — |
| `p_leg` | mid if bid ≥ 0.30, else ask (the CLA-470 empty-book anchor) | unchanged standing rule |

### 6.2 Pseudocode — shadow writer (no live effect)

```
for leg in build_pool(slate):                       # pregame only; start_utc checked
    p_leg   = mid if leg.bid >= 0.30 else leg.ask   # standing anchor; never replaced here
    cell    = f"{cls(leg)}|{leg.side}|{band(leg.ask)}"
    s_own   = shrink(prior[leg.sport][cell])        # logged only
    s_cross = shrink(prior_all[cell] - prior[leg.sport][cell])
    flags   = [F for F in (F_TTNO85, F_TTNO85_PLACEBO, F_NHLPTSNO80) if F(leg)]
    write_shadow(leg, p_leg, s_own, s_cross, flags, game_key, built_at)
# nightly, after settlement of unsealed slates only:
for flag in flags: update ledger (hits, sum ask, sum mid, per-game residual sums)
```

### 6.3 Prototype

`CLA-544_scripts/by_sport_transfer_shadow.py` (unexecuted, standard library only). It mirrors T1b, T2 and T4: it reads a JSONL of legs (`ticker, sd, sp, a, m, bid, y?, d, gk`), writes one shadow row per leg, and has a `--score` mode that reproduces the T1b arm table and the S544-1/S544-2 cell lines from graded rows. Before any use, run it on `CLA-295_scripts/wf_plc.jsonl` and check that `--score` reproduces `res_t1b_wf_placed.json` to 5 decimals.

### 6.4 Shadow-output schema (`cla544.by_sport_shadow.v1`)

```json
{
  "schema": "cla544.by_sport_shadow.v1",
  "built_at": "2027-01-03T17:05:00Z",
  "slate_date": "2027-01-03",
  "ticker": "KXNHLTOTAL-27JAN03PITCAR-9",
  "side": "no",
  "sport": "nhl",
  "game_key": "27JAN03PITCAR",
  "cls": "game_line",
  "gl_sub": "total",
  "band": "90",
  "ask": 0.92, "bid": 0.90, "mid": 0.91,
  "p_leg": 0.91,
  "p_leg_source": "mid",
  "s_own": 0.004, "s_cross": 0.001, "s_pool": 0.002, "s_sport": 0.000,
  "n_own": 412, "n_cross": 3101,
  "flags": ["F_TTNO85"],
  "live_effect": "none",
  "outcome": null
}
```

### 6.5 Promotion criteria

A flag or shift may go to Blaine for review only if **all** of these hold. Nothing goes live without his yes.

1. **Forward only.** Legs from the first unsealed slate after the Dec 27+ seal is lifted. Nothing in this report counts.
2. **Clustering.** Game-clustered t ≥ 3.0 on hit − mid (S544-2) or hit − ask (S544-1), plus an exact binomial p ≤ 0.01, plus date-clustered t ≥ 2.0.
3. **Size.** At least 200 legs over at least 120 games and 25 slates. At +6 pp and a per-leg SD of about 0.30, t = 3 needs about 200 legs before clustering.
4. **Transfer check.** The S544-1 effect must have the same sign in NBA and NHL separately, and the NCAAB placebo arm must not be significantly positive. If the placebo is as strong, the "edge" is a booster-pricing artefact and gets re-tested as such.
5. **No sport-level shift.** Arms `s_own`, `s_sport` and `s_cross` stay logged only unless one reaches walk-forward ΔBrier z ≤ −3 on 2,000+ forward legs. Today the best is −1.31.
6. **Ledger.** Record the 125 looks from this brief in the multiple-testing ledger under family `by_sport_transfer`, with S544-1 and S544-2 as the two survivors carried forward.

What S544-1 would change if promoted: booster *ranking* only. Among independent games, prefer a core-4 total NO at 85¢+ over spread NO at the same ask. It would not change the leg probability, the `*PROT` rule, NCAAB exclusion or the one-booster-per-game cap.

---

## 7. Limitations

- **One placed-leg corpus, re-read.** T1, T1b and T4 use the same placed legs as CLA-295/452/493. Their agreement is expected, not confirmatory.
- **Selection.** Placed legs are what our builder chose. The offered panel covers only NBA props, NCAAB lines and NHL points: no NHL/NBA game lines and no NFL. So S544-1 has no unselected-universe check in the core-4.
- **Research tails** are model predictions, clustered by date, with no market price. They test whether model errors transfer, not whether market prices are right.
- **NFL and NCAAF** have 8 and 4 walk-forward games, so their arms are uninformative.
- **The supply table** is one 3-minute snapshot (Dec 26, 5:00 PM PT) that includes games already in play (the CLA-073 trap).
- **Not executed:** the Python prototype.

---

## 8. Files

- Report: `research/claude_architect/reports/cla-544_cross_sport_transfer_by_sport.md`
- `research/claude_architect/reports/CLA-544_scripts/`: `README.md` (all programs), `res_t1_loso_placed.jsonl`, `t1b_wf_preds.jsonl`, `res_t1b_wf_placed.json`, `res_t2_offered_cells.jsonl`, `res_t3_tails_cells.jsonl`, `res_t3b_tails_loso.jsonl`, `res_t4_gameline_sub.jsonl`, `by_sport_transfer_shadow.py` (unexecuted)
