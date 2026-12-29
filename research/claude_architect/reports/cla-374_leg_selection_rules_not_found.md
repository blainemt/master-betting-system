# CLA-374 — Leg-selection rules: "Not found" (discovery note of 2026-12-24)

Claude Architect, Worker 6. Written 2026-12-27, 8:35–9:05 PM PT. This is research, specification and prototype work only. No bet or RFQ was placed or sent. No SQLite database was opened. No production code was edited and nothing was committed.

The programs, extracts and definitions are in `CLA-374_scripts/README.md`. Every number below comes from inline `jq` (the runner refused `python3`). The Python in section 9 has not been executed.

## 1. Verdict

The topic is the "Not found" heading of `research/discovery/2026-12-24_discovery.md`. It names no new source. The scout saw only generic tools: MAPIE and crepes (conformal intervals), Kelly calculators and small hobby repos. This is the third brief on that heading:

- **CLA-186** validated conformal intervals, Venn-Abers and Kelly, and rejected all three.
- **CLA-276** built the one survivor, a "class certificate" flag, and found it null outside `*PROT` YES.

This brief turns what those tools would do into explicit leg-selection rules and tests each rule on the 34,674-leg graded ledger. That ledger holds placed legs from Oct 21 to Dec 26 and tracked legs from Dec 3 to Dec 26; no game from Dec 27 or later was opened.

**What the tools would do, and what to do instead:**

| What a generic tool would do | Translated rule | Result here | Use it? |
|---|---|---|---|
| Conformal / class-certificate price floor learned per class | Walk-forward floor per sport × leg class (rule R2) | Worse than a fixed rule. It rejected 928 legs that then hit +1.2 pp above their ask (SE 0.8) | **No.** Use the fixed bands in section 4 |
| Conformal interval on leg probability | Use the price as the probability | Tracked mids are calibrated in every band from 80c to 98c+ (gaps −0.5 to +0.7 pp, SE 0.3–0.7) | **Yes:** `p_leg = min(mid, independent p)` |
| Kelly fraction for tickets | Value per $1 = `M^-w̄` (section 5) | Kelly stake is 0 on every buildable ticket | **Only as an audit line.** Stakes stay Blaine's flat dollars |
| Correlation-aware tools | Caps by measured within-game correlation | Props in the same game ρ = 0.003–0.016; game lines in the same game ρ = 0.105–0.166; across games ρ ≈ 0 | **Yes:** caps in section 6 |

**Five rules carry the evidence:**

1. **`*PROT` YES under 96c is vetoed. Switch player.** Protected YES floors at 85–95c hit 3.4–8.4 pp below their ask on 502 placed legs. Walk-forward, the legs this veto removes hit −5.6 pp versus ask (499 legs, SE 3.1). `*PROT` YES at 96c and up went 90 of 90.
2. **The filler band is 85–94c ask.** At the ask, 85–94c legs waste only 2–13% of the multiplier they add. 95c legs waste about 50% and 98c+ legs about 90%. Those numbers come from tracked legs scored at the ask, and both chronological halves agree (section 5).
3. **Rank by multiplier waste, not by price.** For a ticket of target multiplier `M` with mean waste `w̄`, `P(win) = M^-(1+w̄)` and value per $1 = `M^-w̄`. At `w̄ = 0.08` a $5 ticket at 100x is worth $3.46; at `w̄ = 0.5` (95c filler) it is worth $0.50.
4. **Same-game caps apply to game lines, not to props.** Allow at most 2 game-line legs per game, and they must fit one game script. Allow at most 3 player props per game. Expected misses per game must stay at 0.20 or less.
5. **Capacity gate.** If the admitted legs cannot reach the rung, do not build it, and do not loosen a veto to get there. The 8:29 PM Dec 28 pool admits 28 of 46 legs. Those reach **4.64x** with no caps and **3.15x** with the caps. Not one of the 100x/250x/500x/1000x rungs can be built honestly from that pool.

Standing rules are untouched. Protected Picks stay on for every Kalshi parlay. `*PROT` stays mandatory on every YES player prop. Player NO ceilings are not used. Dabble slips stay at exactly 16 legs. No NCAAB legs go on live tickets. Stakes are plain dollars.

## 2. Data and method

| Panel | Rows | Dates | Scored at | Use |
|---|---:|---:|---|---|
| Placed legs (`plc`) | 8,021 (5,874 at 80c+) | 46 (Oct 21 to Dec 26) | ask paid | Calibration of what we actually buy; walk-forward class floor |
| Tracked legs (`trk`) | 26,653 (19,839 at 80c+) | 21 (Dec 3 to Dec 26) | mid (ask kept in `a`) | Calibration; waste versus the ask; dependence |
| Dec 28 pool | 46 legs | build 8:29 PM PT Dec 27 | live quotes, no results | Worked examples only |

Sports are NBA, NFL, NHL, NCAAB, NCAAF and MLB only. The ledger has no soccer, tennis or UFC rows.

Method:

- **Walk-forward 1 (pass C):** an expanding window over 46 placed dates. Each test date uses only earlier dates.
- **Walk-forward 2 (passes A and G):** rules fixed on the early half (before Dec 16) and checked on the late half (Dec 16 to Dec 26).
- **Standard errors:** clustered by date (the square root of the sum of squared per-date residual sums, divided by n).
- **Brier score:** reported per cell.

## 3. What the sources look like

### 3.1 Calibration by band (pass A; gap = hit rate minus price)

| Panel, class | Band | n | Dates | Hit | Price | Gap (pp) | SE | Brier | Early / late gap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| placed `*PROT` YES | 80–84 | 149 | 7 | 0.738 | 0.823 | −8.4 | 4.3 | 0.200 | −22 (n 5) / −8.0 |
| placed `*PROT` YES | 85–89 | 206 | 7 | 0.835 | 0.869 | −3.4 | 2.5 | 0.138 | — / −3.6 |
| placed `*PROT` YES | 90–94 | 268 | 6 | 0.851 | 0.920 | **−6.9** | 4.0 | 0.132 | — / −7.0 |
| placed `*PROT` YES | 95 | 28 | 5 | 0.893 | 0.950 | −5.7 | 6.0 | 0.099 | — / −5.7 |
| placed `*PROT` YES | 96–97 | 42 | 4 | 1.000 | 0.964 | +3.6 | 1.9 | 0.001 | — / +3.6 |
| placed `*PROT` YES | 98+ | 48 | 4 | 1.000 | 0.984 | +1.6 | 1.0 | 0.000 | — / +1.6 |
| placed other | 80–84 | 1,099 | 40 | 0.805 | 0.822 | −1.6 | 1.4 | 0.156 | −1.8 / −1.3 |
| placed other | 85–89 | 1,910 | 40 | 0.880 | 0.872 | +0.8 | 0.6 | 0.106 | +1.0 / +0.4 |
| placed other | 90–94 | 2,239 | 39 | 0.921 | 0.920 | +0.1 | 0.6 | 0.073 | +0.2 / −0.0 |
| placed other | 95 | 210 | 24 | 0.976 | 0.950 | +2.7 | 1.1 | 0.024 | +3.0 / +1.9 |
| placed other | 96–97 | 272 | 24 | 0.945 | 0.965 | −2.0 | 1.2 | 0.053 | −1.9 / −2.1 |
| placed other | 98+ | 103 | 9 | 0.981 | 0.984 | −0.3 | 1.5 | 0.019 | −5.4 / +1.6 |
| tracked (mid) | 80–84 | 3,463 | 21 | 0.818 | 0.821 | −0.3 | 0.6 | 0.149 | −0.2 / −0.3 |
| tracked (mid) | 85–89 | 5,144 | 21 | 0.871 | 0.868 | +0.3 | 0.5 | 0.112 | +0.4 / +0.1 |
| tracked (mid) | 90–94 | 5,694 | 21 | 0.916 | 0.916 | −0.0 | 0.3 | 0.077 | −0.3 / +0.4 |
| tracked (mid) | 95 | 896 | 20 | 0.949 | 0.947 | +0.2 | 0.7 | 0.049 | +0.7 / −0.7 |
| tracked (mid) | 96–97 | 1,834 | 21 | 0.969 | 0.963 | +0.7 | 0.5 | 0.030 | +0.3 / +1.3 |
| tracked (mid) | 98+ | 808 | 21 | 0.973 | 0.978 | −0.5 | 0.7 | 0.026 | −0.0 / −1.1 |

How to read this:

1. **The mid is the leg probability.** That matches CLA-273 and CLA-274.
2. **Placed non-protected legs at 85–94c hit at their ask** (4,149 legs, gap +0.4 pp). Our selection recovers about the half-spread.
3. **Protected YES legs under 96c are the one large, persistent leak.** Its sign is the same on every date split available. All but 8 of those legs fall after Dec 16, so the early half is too thin to test it.
4. **Placed 96–97c non-protected legs run −2.0 pp** in both halves. For a leg that adds only 3.6% to the multiplier, that is a heavy cost (section 5).

### 3.2 Dependence (pass B; legs from 80c up to but not including 98c)

| Panel | Pairing | Games with 2+ legs | ρ (residual) | Games with 2+ misses, expected / observed |
|---|---|---:|---:|---|
| tracked | all, same game | 865 | 0.016 | 378.8 / 374 |
| tracked | NBA props, same game | 112 | **0.003** | 111.6 / 112 |
| tracked | NHL, same game | 107 | 0.047 | 51.0 / 40 |
| tracked | NCAAB game lines, same game | 646 | **0.105** | 216.2 / 222 |
| tracked | props only / lines only | 219 / 646 | 0.005 / 0.105 | 162.6 / 152 ; 216.2 / 222 |
| placed | props, same game | 377 | 0.016 | 138.8 / 134 |
| placed | game lines, same game | 316 | **0.166** | 21.8 / **35** |
| placed | NCAAB, same game | 149 | 0.277 | 5.9 / 15 |
| both | across games, same date and sport | — | 0.000 / −0.000 | — |

Player props in the same game behave as independent legs at these prices. Game-line legs in the same game do not: placed same-game line legs produced 35 games with two or more misses where independence predicts 22. Across games the correlation is zero, which agrees with CLA-087.

The placed panel has no leg id and repeats about 1,000 date, game, family, side and cents keys. Some of the placed correlation may therefore be the same leg counted on two tickets, so the caps below rest on the tracked panel and use the placed panel only as an upper check.

### 3.3 Walk-forward class floor: the conformal translation (pass C)

Rule **R1** is the fixed rule: admit every 85–97c leg, except `*PROT` YES under 96c.

Rule **R2** is the learned floor. For each test date and class (sport × leg class, with `*PROT` YES as one class), it takes the lowest floor among 85, 88, 90, 92, 94 and 96c at which earlier legs had at least 40 legs, at least 4 dates and a gap of −1 pp or better. If no floor qualifies, the class is closed.

The test set is 4,974 placed legs on 40 dates whose class had history.

| Subset | n | Dates | Hits | Expected at ask | Gap (pp) | SE | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| All test legs | 4,974 | 40 | 4,493 | 4,496.8 | −0.1 | 0.4 | 0.0865 |
| R1 admits | 4,475 | 40 | 4,071 | 4,047.0 | **+0.5** | 0.3 | **0.0813** |
| R1 rejects (`*PROT` YES under 96c) | 499 | 6 | 422 | 449.8 | **−5.6** | 3.1 | 0.1334 |
| R2 admits | 3,547 | 32 | 3,220 | 3,207.5 | +0.4 | 0.4 | 0.0832 |
| R2 rejects | 1,427 | 33 | 1,273 | 1,289.3 | −1.1 | 1.1 | 0.0947 |
| Admitted by R1 only | 928 | 33 | 851 | 839.5 | **+1.2** | 0.8 | 0.0738 |
| Admitted by R2 only | 0 | — | — | — | — | — | — |

R2 never admits a leg that R1 rejects. Among the legs that only R1 admits, the gap is non-negative in every leg class:

| Class | n | Gap (pp) |
|---|---:|---:|
| LINE no | 154 | +3.2 |
| LINE yes | 214 | +1.3 |
| NO prop | 405 | +0.1 |
| `*PROT` YES 96c+ | 41 | +3.6 |
| YES prop | 114 | +1.5 |

**A learned per-class floor costs legs and buys nothing.** The fixed rule is the deployable form of the "class certificate".

## 4. Leg rules for Kalshi protected combos

Terms used below:

- `p_leg` is the leg probability.
- `ask` is the side ask.
- A YES player prop is admissible only as its `*PROT` market.

### 4.1 Universe (hard)

| Rule | Definition | Source |
|---|---|---|
| U1 Sports | NBA, NFL, NHL, NCAAF, MLB. NCAAB is research-only and never on live tickets. No soccer, tennis or UFC | standing orders |
| U2 Phase | `phase == "pregame"` and the start is at least 30 minutes after the build time, with the injury check done | standing orders; CLA-114 (Kalshi lags ESPN by 10–20 minutes) |
| U3 Quote | Two-sided, and width (`ask − bid`) of 5c or less | CLA-125, CLA-363 |
| U4 Independent probability | The leg has a model or sharp `best_p`. A leg priced only by the market is not admitted as filler | CLA-184 |
| U5 Protected | Every YES player prop is a `*PROT` market. Protected Picks are on for the ticket | standing orders |

### 4.2 Probability

`p_leg = min(mid, best_p)`, where `mid = (ask + bid)/2`. For `*PROT` YES at 96c or higher, `p_leg = min(mid, best_p)` as well; do not add the realised 100% record (90 legs, 4 dates).

### 4.3 Inclusion thresholds and vetoes

| Code | Leg | Rule | Evidence |
|---|---|---|---|
| T1 | Core filler (game lines, team totals, `*PROT` YES) | `p_leg` from 0.85 up to but not including 0.98, and ask from 0.85 to 0.94 | Tracked waste versus ask 0.02–0.13 at 85–94c in both halves; placed gap +0.8 / +0.1 pp |
| T2 | 95–97c non-protected legs | Allowed. Each counts against the ticket waste budget at w = 0.5 (95c) or w = 0.2 (96–97c) | Section 5 |
| V1 | `*PROT` YES with ask under 96c | **Veto.** Switch to another player whose protected floor asks 96c or more. Never take a tighter rung on the same player | Walk-forward −5.6 pp, SE 3.1; CLA-276, CLA-359 |
| V2 | Non-protected leg at 98c+ | **Veto** | Waste 0.95 / 0.85 in the two halves |
| V3 | `*PROT` YES at 98–99c | At most 1 per ticket, and only as a named player anchor. Otherwise use a 96–97c rung of another player | Each adds 1–2% to the multiplier; waste cannot be bounded on 48 of 48 legs (a one-sided 95% bound on the hit rate of 0.94 allows w up to about 2.8) |
| V4 | Player NO ceilings | **Veto** (standing order) | standing orders |
| V5 | Second leg on the same player | **Veto** | CLA-282 (stacked same-player legs −3.8 pp), CLA-346 |
| V6 | Width over 5c | **Veto** | CLA-363 |
| V7 | Live or unclear start | **Veto** | U2 |
| V8 | `best_p` missing | **Veto** as filler | U4 |
| B1 | Tail-total and tail-spread NO boosters (for example, NHL NO Over 9.5) | Same thresholds as T1. Goalie, xG and referee vetting are still required (BP-88). Each booster counts as a game-line leg for the caps in section 6 | standing orders; CLA-364 |

## 5. Multiplier efficiency: what a Kelly calculator should have been

For a leg with ask `a` and true hit probability `q`, the **multiplier waste** is

`w = ln(a/q) / ln(1/a)`.

A leg with `w = 0` costs exactly the multiplier it adds. A leg with `w = 1` costs twice the probability it should for the multiplier it brings. A ticket's multiplier is `M = Π 1/a`, and its mean waste is `w̄ = Σ ln(a/q) / ln M`. Then:

`P(win) = M^-(1+w̄)`, and value per $1 at the product of asks = `M^-w̄`.

The Kelly stake for a ticket is `f* = (value − 1)/(M − 1)`. It is positive only when `w̄ < 0`. No buildable ticket in the December records gets there (CLA-276: 0 of 253 tickets at the anchor). So Kelly carries no sizing information. The ticket audit logs `value` and `f*`; stakes stay at Blaine's requested dollars.

**Waste by band, tracked legs scored at the ask (pass G).** This is the cost of buying a random tracked leg:

| Ask band | Early half: n, gap (pp), SE, w | Late half: n, gap (pp), SE, w | Brier at ask / at mid (late) |
|---|---|---|---|
| 80–84 | 2,102, −1.2, 1.1, 0.08 | 1,720, −0.5, 1.0, 0.03 | 0.1499 / 0.1499 |
| 85–89 | 2,797, −0.7, 0.8, 0.06 | 2,109, −1.3, 0.7, 0.11 | 0.1213 / 0.1211 |
| 90–94 | 3,249, −1.0, 0.6, 0.13 | 2,454, −0.2, 0.5, 0.02 | 0.0747 / 0.0748 |
| 95 | 515, −2.4, 1.0, **0.49** | 389, −2.5, 1.5, **0.51** | 0.0696 / 0.0691 |
| 96–97 | 981, −0.7, 0.5, 0.19 | 699, −0.5, 0.6, 0.16 | 0.0384 / 0.0382 |
| 98+ | 1,005, −1.4, 0.9, **0.95** | 682, −1.3, 0.7, **0.85** | 0.0286 / 0.0285 |

The band ordering fixed on the early half holds on the late half. The 95c and 98c+ cells cost the same 1.3–2.5 pp in absolute terms as the other bands, but they add far less multiplier, so their waste is several times higher.

The placed 95c cell is the exception: it went +2.7 pp (210 legs). That is selection on top of price, and it does not carry over to 96–97c (−2.0 pp). Treat 95c as costly filler unless the leg has its own model edge.

**Ladder arithmetic.** At an average ask of 90c, you need `ln M / ln(1/0.90)` legs. Expected misses are `(1+w̄) ln M`. The $5 values below use the product of asks; RFQ markups on large tickets come on top (discovery finding 1; CLA-311).

| Rung | Legs at 90c / 92c | w̄ = 0.05 | w̄ = 0.08 | w̄ = 0.18 | w̄ = 0.50 | w̄ = 0.91 |
|---|---|---|---|---|---|---|
| 100x | 44 / 56 | 1 in 127, $3.97 | 1 in 144, $3.46 | 1 in 229, $2.18 | 1 in 1,000, $0.50 | 1 in 6,600, $0.08 |
| 250x | 53 / 67 | 1 in 330, $3.79 | 1 in 389, $3.21 | 1 in 676, $1.85 | 1 in 3,950, $0.32 | 1 in 38,000, $0.03 |
| 500x | 59 / 75 | 1 in 680, $3.66 | 1 in 820, $3.04 | 1 in 1,530, $1.63 | 1 in 11,200, $0.22 | 1 in 140,000, $0.02 |
| 1000x | 66 / 83 | 1 in 1,410, $3.54 | 1 in 1,740, $2.88 | 1 in 3,470, $1.44 | 1 in 31,600, $0.16 | 1 in 530,000, $0.01 |

Each cell shows P(win) and then the value of a $5 stake. For 100x, P(win) at waste 0.05 / 0.08 / 0.18 / 0.5 / 0.91 is 0.79% / 0.69% / 0.44% / 0.10% / 0.015%; the other rungs follow from `M^-(1+w̄)`.

**Rules from this:**

- **E1.** Order admitted legs by `w` ascending and fill in that order.
- **E2.** Ticket waste budget: `w̄` of 0.10 or less for 100x and up, and 0.15 or less below 100x. If the rung cannot be reached within budget, it fails the capacity gate.
- **E3.** Never add a leg only to "lock" a ticket. A 98–99c leg adds 1–2% to the multiplier and, at the measured waste, takes 2–3% off P(win).

## 6. Independence and exposure caps

| Code | Rule | Basis |
|---|---|---|
| I1 | Player props: at most 3 per game per ticket, different players | ρ = 0.003–0.016 (tracked and placed); CLA-348 |
| I2 | Game-line legs (moneyline, spread, team total, game total, tail boosters): at most 2 per game, and both must fit one game script. For example, "home not winning by 3+" with "away scores 2+" is fine. A blowout-dependent leg with a close-game-dependent leg is not | ρ = 0.105 tracked, 0.166 placed; 35 games with 2+ misses observed against 21.8 expected; CLA-358 (icc 0.14–0.22) |
| I3 | Per-game expected misses `Σ(1 − p_leg)` of 0.20 or less | Keeps one game from carrying more than about 4% of a 100x ticket's expected misses (4.6 or more) |
| I4 | No cross-game cap needed for accuracy; cap it only for exposure | ρ ≈ 0.000 |
| I5 | Wave exposure: one leg on at most half of the tickets in a wave; one game on at most 3 tickets per wave unless all its legs are 96c+ | Each correlated miss is paid once per ticket; CLA-293 (wave duplicate exposure), CLA-305 |
| I6 | Switch-player rule: if a player's safer rung is capped by I1, I5 or V1, take a different player's leg, never a tighter rung on the same player | standing orders; CLA-306, CLA-305 (+34 pp clean in replay) |

## 7. Worked examples (Dec 28 pool, 8:29 PM PT build; prices only)

### 7.1 Admission

The pool holds 46 legs. The rules keep 28 and veto 18:

| Veto | Legs | Examples |
|---|---:|---|
| live | 2 | JAC/DAL team total and spread (already in play) |
| width over 5c | 7 | VAN/TB/DET/SJ team-total NO (6c–7c wide), Embiid 2D `*PROT` 99/93, Grimes STL `*PROT` 97/90, Nabers REC `*PROT` 82/75 |
| `p_leg` under 0.85 | 10 | NHL spread NO at 83–85c (VGK3, DET3, SJ3), NHL team-total YES at 83–84.5c mids |
| `*PROT` YES under 96c | 1 | Nabers 40+ rec yds `*PROT` (ask 82c, model 0.73). **Switch player** |
| no independent p | 3 | Embiid, Bona, Grimes `*PROT` (no model p) |

The counts add to more than 18 because some legs carry two vetoes.

### 7.2 Waste ordering of the 28 kept legs

The best six are:

| Leg | Ask | `p_leg` | w |
|---|---:|---:|---:|
| NHL EDM3 spread NO | 0.86 | 0.855 | 0.04 |
| VAN3 NO | 0.89 | 0.885 | 0.05 |
| TB3 NO | 0.90 | 0.895 | 0.05 |
| NFL NYG/DET total NO 71 | 0.93 | 0.925 | 0.07 |
| NSH3 NO | 0.89 | 0.88 | 0.10 |
| CAR 2+ YES | 0.88 | 0.86 | 0.18 |

The worst five are:

| Leg | Ask | `p_leg` | w | Note |
|---|---:|---:|---:|---|
| TOR 133 NO | 0.97 | 0.925 | 1.56 | sharp p below the mid |
| NOP 92+ | 0.97 | 0.919 | 1.77 | |
| Boozer REB 2+ `*PROT` | 0.99 | 0.97 | 2.03 | |
| CLE 89+ | 0.98 | 0.923 | 2.97 | |
| Niederhauser REB 2+ `*PROT` | 0.99 | 0.904 (model) | **9.04** | |

Niederhauser is the textbook switch-player case. His protected floor is quoted at 99c while our model gives 0.904. Drop him and take another player whose protected floor asks 96–97c and whose model p is at the mid or above. Do not take his 1+ rung.

### 7.3 Ticket builds (pass F)

Legs are added in waste order.

| Build | Legs | Games | Multiplier | P(win) | Expected misses | Value per $1 | $5 ticket worth |
|---|---:|---:|---:|---:|---:|---:|---:|
| All 28 kept, no caps | 28 | 13 | 4.64x | 10.8% | 2.12 | 0.50 | $2.50 |
| Caps I1–I3 | 22 | 13 | 3.15x | 19.4% | 1.57 | 0.61 | $3.05 |
| Caps plus w of 0.60 or less | 13 | 11 | 2.65x | 31.4% | 1.10 | 0.83 | $4.16 |
| Caps plus w of 0.30 or less | 7 | 7 | 2.08x | 44.7% | 0.76 | 0.93 | $4.65 |

**None of the 100x, 250x, 500x or 1000x rungs passes the capacity gate on this pool.** With caps, the strict pool tops out near 3x (CLA-358 found 23x on a full-day pool; CLA-356 found about 33x). To build a 100x ticket honestly needs about 45–55 admitted legs at 88–92c with `w̄` of 0.10 or less. That usually means:

- a full day of NBA and NHL game lines plus tail boosters;
- `*PROT` YES floors at 96–97c across many players;
- the next day's NFL and NCAAF legs.

Loosening V1 or V2 would add multiplier at waste between 0.5 and 9, which is worse than not betting the rung. If Blaine asks for a 1000x ticket from a pool like this one, the correct output is "not buildable: maximum 3.15x under the rules", plus the list of extra legs that would be needed.

### 7.4 Arithmetic for one 100x ticket from a deep pool (illustrative)

Take 50 legs averaging 91c ask with `w̄ = 0.08`:

- multiplier = 1/0.91^50 = 111x;
- P(win) = 111^-1.08 = 0.62%, or 1 in 162;
- expected misses = 1.08 × ln 111 = 5.1;
- a $5 stake is worth $3.43 at the product of asks.

Adding 10 fillers at 98c (w = 0.9) multiplies the ticket by only 1.22, to 136x, but lifts `w̄` from 0.08 to 0.11. The value of $5 falls from $3.43 to about $2.86 (e^-0.559 × 5), and P(win) falls from 1 in 162 to 1 in 238.

### 7.5 Dabble 16 (illustration with the same legs)

A Dabble slip pays a fixed amount for 16 of 16, so the Dabble ranking is by `p_leg` alone, not by waste. Caps are 2 legs per game and 1 per player.

Applied to the kept Kalshi legs as a proxy for a Dabble board, the top 16 by `p_leg` cover 11 games, give P(16 of 16) = **41.2%** and expected misses of 0.86.

The 16th leg (TB3 NO at 0.895) and the 15th (Niederhauser at 0.904) set the floor. On a real Dabble board:

- replace any leg under 0.92 with a higher-p leg from an unused game before accepting it;
- on NHL slates, wait for the goalie and injury report (around 2:30 PM PT);
- check the slip has exactly 16 legs before Blaine places it.

## 8. Pre-bet audit and post-mortem

**Pre-bet, one line per leg** (schema `cla374.leg_rules.leg.v1`):

```json
{"schema":"cla374.leg_rules.leg.v1","shadow_only":true,"build_ts":"2026-12-27T20:29:38-08:00",
 "ticker":"KXNHLSPREAD-26DEC28TBCAR-TB3","side":"no","sport":"nhl","leg_type":"spread_no",
 "game_key":"26DEC28TBCAR","player":null,"is_prot":false,"phase":"pregame","start_utc":"…",
 "ask":0.90,"bid":0.89,"width_c":1,"mid":0.895,"best_p":0.9306,"prob_source":"sharp",
 "p_leg":0.895,"waste":0.053,"band":"90-94","is_line":true,
 "vetoes":[],"admitted":true,"switch_player_for":null,"rule_version":"cla374.v1"}
```

**Pre-bet, one line per ticket** (schema `cla374.leg_rules.ticket.v1`): `label`, `rung_target`, `n_legs`, `mult_at_asks`, `pwin_at_p_leg`, `waste_mean`, `value_per_dollar`, `kelly_fstar` (log only), `exp_misses`, `max_game_exp_miss`, `line_legs_by_game`, `props_by_game`, `prot_yes_n`, `prot_yes_98plus_n`, `capacity_ok`, `budget_ok`, `stake_dollars`, `wave_leg_share_max`.

Block the ticket if any of the following holds:

- `capacity_ok` is false;
- `budget_ok` is false;
- any leg has a veto;
- any `*PROT` YES leg is under 96c;
- a YES player prop is not `*PROT`.

**Post-mortem, per settled ticket:**

- realised misses against `exp_misses`;
- for each missed leg, its `waste`, band and game;
- whether the misses cluster within a game (same-game co-miss count against independence);
- realised hit rate by band against the section 3.1 table, updated weekly with the date-clustered SE.

A `*PROT` YES 96c+ miss, or a 98c+ miss, is logged with its full quote path. Those cells hold fewer than 100 legs on 4 dates.

## 9. Prototype (Python, not executed; it mirrors the passes D and F jq)

```python
import math
from collections import defaultdict

CORE = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}   # NCAAB never on live tickets
LINE_TYPES = {"spread_no", "spread_yes", "team_total_no", "team_total_yes",
              "tail_total_no", "total_no", "total_yes", "moneyline"}


def leg_row(l):
    ask, bid = l["side_ask"], l["side_bid"]
    mid = (ask + bid) / 2
    bp = l.get("best_p")
    p = min(mid, bp) if bp is not None else mid
    prot = bool(l.get("protected"))
    is_yes_prop = l.get("player") and l["side"] == "yes"
    v = []
    if l.get("sport") not in CORE: v.append("sport")
    if l.get("phase") != "pregame": v.append("live")
    if round((ask - bid) * 100) > 5: v.append("width")
    if is_yes_prop and not prot: v.append("yes_prop_not_prot")
    if l.get("player") and l["side"] == "no": v.append("player_no_ceiling")
    if prot and l["side"] == "yes" and ask < 0.96: v.append("prot_sub96")   # switch player
    if bp is None: v.append("no_indep_p")
    if p < 0.85: v.append("below85")
    if p >= 0.98 and not prot: v.append("ge98")
    w = math.log(ask / p) / math.log(1 / ask) if p > 0 and ask < 1 else float("inf")
    return dict(ticker=l["ticker"], game=l["game_key"], player=l.get("player"),
                prot=prot, ask=ask, p=p, waste=w, is_line=l.get("leg_type") in LINE_TYPES,
                vetoes=v, admitted=not v)


def build(rows, target_mult, waste_budget=0.10, props_cap=3, lines_cap=2,
          game_miss_cap=0.20, prot98_cap=1):
    legs, m, pw, lnwaste = [], 1.0, 1.0, 0.0
    props, lines, gmiss, players, p98 = defaultdict(int), defaultdict(int), defaultdict(float), set(), 0
    for r in sorted((r for r in rows if r["admitted"]), key=lambda r: r["waste"]):
        if m >= target_mult: break
        g = r["game"]
        if r["player"] and r["player"] in players: continue        # V5 / I6: switch player
        if r["is_line"] and lines[g] >= lines_cap: continue           # I2
        if not r["is_line"] and props[g] >= props_cap: continue       # I1
        if gmiss[g] + (1 - r["p"]) > game_miss_cap: continue          # I3
        if r["prot"] and r["ask"] >= 0.98:
            if p98 >= prot98_cap: continue                            # V3
            p98 += 1
        legs.append(r); m /= r["ask"]; pw *= r["p"]; lnwaste += math.log(r["ask"] / r["p"])
        (lines if r["is_line"] else props)[g] += 1; gmiss[g] += 1 - r["p"]
        if r["player"]: players.add(r["player"])
    wbar = lnwaste / math.log(m) if m > 1 else 0.0
    budget = waste_budget if target_mult >= 100 else 0.15
    value = pw * m
    return dict(n_legs=len(legs), mult_at_asks=m, pwin_at_p_leg=pw, waste_mean=wbar,
                value_per_dollar=value, kelly_fstar=(value - 1) / (m - 1) if m > 1 else None,
                exp_misses=sum(1 - r["p"] for r in legs),
                capacity_ok=m >= target_mult, budget_ok=wbar <= budget,
                legs=[r["ticker"] for r in legs])


def dabble16(rows, per_game=2):
    out, gc, players = [], defaultdict(int), set()
    for r in sorted((r for r in rows if r["admitted"]), key=lambda r: -r["p"]):
        if len(out) == 16: break
        if gc[r["game"]] >= per_game or (r["player"] and r["player"] in players): continue
        out.append(r); gc[r["game"]] += 1
        if r["player"]: players.add(r["player"])
    assert len(out) == 16, "Dabble slip must be exactly 16 legs; pool too thin"
    return out
```

On the Dec 28 pool, `build(rows, 100)` should return `capacity_ok = False` with 22 legs at 3.15x, matching pass F. That is the first test to run where Python is allowed.

The port adds two checks the jq did not apply: the player-NO veto and the not-`*PROT` YES-prop veto. The pool held no such legs, so the counts are unchanged.

## 10. Promotion criteria

These rules are shadow-only until Blaine sees them and says yes.

| Rule | Already supported | Needed to promote |
|---|---|---|
| V1 `*PROT` YES under 96c veto, switch player | Walk-forward −5.6 pp, SE 3.1 (t ≈ 1.8); every slice negative | Forward t of 3.0 or more on legs the veto would remove: about 10 more slates of 60+ protected sub-96c legs at the current gap |
| V2 98c+ non-protected veto and E2 waste budget | Waste 0.95 / 0.85 in both halves (gap t ≈ 1.6–1.9 per half) | Forward t of 3.0 or more on `gap_vs_ask` for 98c+ tracked legs over 20 new dates; one untouched holdout date block (Dec 27–31, sealed) |
| I1–I3 caps | ρ props 0.003–0.016, lines 0.105–0.166 | Forward co-miss excess on same-game line pairs, t of 3.0 or more, 300+ games |
| Capacity gate | Arithmetic | No test needed; it is a reporting rule. Implement it as an audit line first |
| R2 learned class floor | Rejected | None; do not revive |
| Kelly stake | Rejected (`f* ≤ 0` on every ticket) | None; log only |

Multiple-testing ledger for this brief: 1 learned-floor rule (R2), 6 waste bands × 2 halves, 3 dependence splits, 4 builder variants. That is 18 looks with no promotions. The Dec 27+ holdout stays sealed.

## 11. Limits

- The placed panel lacks leg ids, so the placed dependence numbers may be inflated by repeated legs.
- The `*PROT` 96c+ cells hold 90 legs on 4 dates.
- Waste versus the ask is measured on tracked legs (all quoted legs) rather than on selected legs. Our placed legs beat the ask by about the half-spread at 85–94c, so the real waste in that band is nearer 0 than 0.08.
- The Dabble example uses Kalshi legs as a stand-in for a Dabble board.
- RFQ markups on top of the product of asks were not re-measured here.
