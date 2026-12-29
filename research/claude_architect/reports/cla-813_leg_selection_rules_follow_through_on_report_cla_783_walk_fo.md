# CLA-813 — Leg-Selection Rules: follow-through on CLA-783 (walk-forward of the CLA-753 cross-sport transfer of the CLA-717 rules), pass 3

**Worker:** Claude Architect, worker 7. **Date:** December 28, 2026 (PT), from 12:05.
**Status:** research, specification and prototype only. No bets, orders or RFQs. No SQLite or `-wal`/`-shm` files. No production edits, daemon restarts, commits or pushes. No results for games on or after December 27, 2026 were opened.
**Builds on:** `cla-783_walk_forward_validation_follow_through_on_report_cla_753_cro.md` (CLA-783, rule set `lsr783_v1`). This pass does not repeat CLA-783's tables. It runs the four tests CLA-783 left open and turns the result into one rule set, `lsr813_v1`, for Kalshi protected ladders (100x / 250x / 500x / 1000x) and Dabble 16-leg slips.
**Personas:** Devon ran the tests. **[Maya]** notes are the red-team audit. **[Sora]** notes are the mirror and cross-domain angles.
**Method:** python3 is gated in this runner, so every number comes from inline `jq` over CLA-783's and CLA-753's saved extracts. The programs are in `CLA-813_scripts/README.md`, and each output JSON sits beside them.

---

## 0. Verdict (read this first)

**0 probability promotions. 1 rule narrowed, 1 shadow veto upgraded to "lead", 1 suspected pre-bet haircut ruled out.**

1. **NFL tail middle: narrowed.** CLA-783's predicate fires at rung residual ≥ 14 and total residual ≤ −14. Tested at exactly those thresholds, the middle is real over 2005–2026: ratio **0.596**, z −4.4, 19 of 22 seasons below 1. In the modern era (2017–2026), though, it is weak: ratio 0.832, z −1.2. It is **absent for favourites of 3.5 points or less**: ratio 1.03 in the modern era, against 0.65 for favourites over 3.5. CLA-783 §7 required ≤ 0.6× at absolute rungs, and the predicate as written does not meet that today. **New predicate:** fire only when the favourite is laying more than 3.5 points. The rule is still cheap and still worth Blaine's review, but its effect on a ticket is about 0.6 pp of both-hit per pair, roughly 1% of the ticket's win chance.
2. **The V2x STACK − HAZARD contrast with a paired-by-game SE** (CLA-783 flagged its z as "optimistic"): pooled z rises to **3.08**, not down. But the rise comes from in-play legs and game-line × game-line pairs. **On pregame legs only, z is 1.30. On player × game-line pairs, the V2x core, it is 1.59.** V2x stays shadow.
3. **New lead: NBA \*PROT YES + NO on its own team's spread, same game.** On placed tickets: ρ **−0.226** (SE 0.064), both-hit 0.659 against 0.742 under independence, a −8.3 pp gap. That is an 11% relative cut to the ticket's win chance per such pair. On the mirror pair (\*PROT YES + NO on the *opponent's* spread), ρ is +0.109. **[Maya]** All 132 pairs come from Dec 21–26 (18 games). This is a subset of data CLA-783 had already looked at. Pregame only, z is −2.3. It is a **shadow veto, ready for forward test**, not a live rule.
4. **NHL points-NO pre-bet haircut: ruled out.** The script coupling (points NO miss when the team wins) does **not** turn into a team-strength calibration error. As-of goal-difference terciles split win rates 0.37 / 0.52 / 0.62, yet points-NO residuals run −0.03 / −0.84 / −0.24 pp (train) and −0.33 / −2.23 / −0.63 pp (test), with no monotone pattern. The model already prices team strength. The coupling matters only for *pairing*, and on placed rungs that pairing is null (72 pairs, 8 games, gap +0.05 pp).

**What changes for the next ticket:** nothing live without Blaine's yes. If he approves the structural package (§4.2), a pair lint would (a) never pair NO on a >3.5-point NFL/NCAAF favourite's big alt spread with YES on a low total, and (b) when he approves after the forward test, never put a \*PROT YES next to NO on its own team's spread. Every standing rule still applies: \*PROT YES at 96¢+, NCAAB off live tickets, switch players instead of moving to a tighter rung, and Dabble at exactly 16 legs.

| Test (new in this pass) | Data | Result | Status |
|---|---|---|---|
| W9 V2x contrast, paired-by-game SE | 2,871 placed same-game pairs, 66 games | pooled z 3.08; **pregame 1.30**; player × game-line 1.59; NBA 2.53; NHL 2.62 | shadow |
| W10 NFL tail middle at the predicate's fixed thresholds (14 / −14) | 5,683 NFL games 2005–2026; 311 NCAAF | 0.596 (z −4.4), 19/22 seasons < 1; NCAAF 0.487 (z −1.6) | structural; narrow it |
| W12 same rule, modern era | 2,611 NFL games 2017–2026 | 0.832 (z −1.2); fav ≤ 3.5: **1.03**; fav > 3.5: **0.651** (z −1.7); 2022–26: 0.55 | add fav > 3.5 condition |
| W11 NHL points / SOG NO by as-of team strength | 7,653 points NO + 9,839 SOG NO legs, 2 windows | no monotone residual; SOG test-window drift −1.1 to −1.5 pp in all terciles | no haircut |
| W13 rule families on placed pairs | 5 families | NBA \*PROT YES + own spread NO ρ −0.226; NHL points NO + own YES null; NBA NO + total ρ −0.082 (SE 0.028) | see §3.4 |
| W14 robustness of the NBA \*PROT lead | 132 pairs / 18 games | pregame −0.213 (0.091); excluding 1H legs −0.161 (0.074); dropping the largest game −0.222 (0.081) | shadow lead |

---

## 1. What CLA-783 left open, and what this pass did

| Open item in CLA-783 | Where CLA-783 stated it | This pass |
|---|---|---|
| "The STACK − HAZARD z treats the two cells as independent … true z probably lower" | §9, §7.1 | W9: paired-by-game delta-method SE |
| "Spread rungs are absolute margins … ratio at that rung should be similar or closer to 1"; §7.2 asks for ≤ 0.6× | §3.5 Maya, §7.2 | W10/W12: ratio at the exact §5.3 thresholds, by era and favourite size |
| NHL points NO miss when the team wins (z 7.6) — is it usable before the bet? | §3.6 | W11: as-of team-strength terciles, train/test |
| Worked example 1 ("avoid a \*PROT YES next to NO on its own team's big spread") had only the all-YES cell behind it (ρ −0.108, SE 0.075) | §3.2, §6 | W13/W14: the \*PROT-only family with robustness splits |
| Translate into ladder and Dabble rules | brief | §4–§6 |

Not repeated here: the V2x sport × verdict cells, leg calibration by hazard membership, the ticket counterfactual and the NCAAB rung table (CLA-783 §3.1–3.4, §3.7).

---

## 2. Data, splits and holdout

| Panel | Rows used | Dates | Source |
|---|---:|---|---|
| Placed same-game pairs, NBA/NFL/NHL | 2,871 unique pairs (of 18,800 unique pairs including cross-game) | ticker token 26DEC01–26DEC26 | `CLA-783_scripts/pairs783.jsonl` (class-recentred q, residual c = q − y) |
| NFL game lines | 7,195 games; test 2005–2026 = 5,683; modern 2017–2026 = 2,611 | 1999 – Dec 25, 2026 | `CLA-753_scripts/gl_nfl.jsonl` (`lsp` favourite spread, `mres` favourite margin − spread, `tres` total − line) |
| NCAAF game lines | 311 | 2026 season to Dec 25 | `CLA-753_scripts/gl_ncaaf.jsonl` |
| NHL player NO legs (production v3 pmf, NO rung nearest P(YES) = 0.10) | 7,653 points + 9,839 SOG, both teams with ≥ 5 prior games | Oct 21 – Dec 21 (train < Nov 25 ≤ test) | `CLA-753_scripts/nhl_rows.jsonl` |

- **Holdout:** every placed pair was already filtered by ticker token ≤ 26DEC26 when CLA-783 built it. No row on or after Dec 27 was printed or used. The NFL lines end Dec 25 and the NHL rows end Dec 21.
- **As-of features:** the NHL team strength is the mean goal difference over that team's *earlier* games in the panel. The opponent's is computed the same way. `st` = own − opponent. The tercile cut points (−0.473 and +0.528) are fixed on the train window and applied unchanged to the test window.
- **Fixed thresholds:** the tail-middle thresholds (14 / −14) were set by CLA-783 §5.3 before this pass, so W10 at 14 / −14 is confirmatory. The grid around it, the era split and the favourite-size split are exploratory and are counted in §8.

---

## 3. Results

### 3.1 W9 — V2x contrast with a paired-by-game SE (`w9_paired_contrast.json`)

For each game g, u_S(g) = Σ over STACK pairs in g of (c_a c_b − ρ_S √(v_a v_b)), and u_H(g) is the same over HAZARD pairs. Then Var(ρ_S − ρ_H) = Σ_g (u_S/B_S − u_H/B_H)², where B is the Σ√(v_a v_b) of each cell. This keeps the within-game covariance that CLA-783's independent SE dropped.

| Subset | STACK n | HAZARD n | Games (both cells) | ρ_S | ρ_H | Contrast | SE indep. | z indep. | **SE paired** | **z paired** |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Pooled (CLA-783 headline) | 1,114 | 943 | 66 (45) | +0.075 | −0.063 | 0.138 | 0.052 | 2.63 | 0.045 | **3.08** |
| **Pregame legs only** | 505 | 367 | 39 (29) | +0.027 | −0.058 | 0.085 | 0.056 | 1.51 | 0.066 | **1.30** |
| **Player × game-line only (V2x core)** | 1,027 | 838 | 54 (41) | +0.027 | −0.052 | 0.079 | 0.046 | 1.72 | 0.050 | **1.59** |
| NBA | 728 | 690 | 35 (29) | +0.055 | −0.068 | 0.122 | 0.063 | 1.93 | 0.048 | 2.53 |
| NHL | 259 | 165 | 27 (12) | +0.148 | −0.123 | 0.271 | 0.097 | 2.80 | 0.103 | 2.62 |
| Dec 14–26 | 881 | 833 | 53 (40) | +0.096 | −0.077 | 0.173 | 0.058 | 2.97 | 0.049 | 3.57 |

**Reading.**
- CLA-783 guessed the paired SE would be larger. Pooled, it is **smaller**, because STACK and HAZARD residuals in the same game co-move positively (`cov_sign` pos). In games where both cells exist, the contrast is sharper than the independent approximation implies.
- The pooled z of 3.08 does not carry over to the live use case. **Live tickets are pregame**, and there the contrast is 0.085 at z 1.30. Most of the pooled separation comes from in-play legs and from game-line × game-line pairs, which CLA-717 V2 already blocks.
- **[Maya]** These subsets are cuts of one in-sample panel, and CLA-753's NBA signature was built from overlapping games. A paired z of 3.08 on the pooled panel is not a forward t. The promotion bar in §7 is restated on pregame player × game-line pairs only.

### 3.2 W10 — NFL tail middle at the predicate's fixed thresholds (`w10_tail_middle_fixed_thresholds.json`)

The joint "miss" event for the pair NO(favourite wins by K+) + YES(Over L) is: the favourite covers the rung **and** the game goes under the low total, i.e. `mres ≥ rr` and `tres ≤ tr`. Ratio = observed joint ÷ (P(a) P(b) n). The both-hit gap equals the joint-miss gap.

**NFL 2005–2026, n = 5,683:**

| rr \ tr | −7 | −10 | −14 |
|---|---|---|---|
| **7** | 0.886 (z −2.5) | 0.858 (−2.7) | 0.846 (−2.3) |
| **10** | 0.819 (−3.6) | 0.801 (−3.3) | 0.775 (−3.0) |
| **14** | 0.709 (−4.7) | 0.660 (−4.7) | **0.596 (−4.4); 71 vs 119.2; gap −0.85 pp** |
| **17.5** | 0.664 (−4.5) | 0.558 (−5.0) | 0.426 (−5.1) |

- The ratio falls steadily toward the far tails, as the mechanism predicts: a blowout by the favourite usually means the favourite scored a lot, which works against a very low total.
- At 14 / −14, **19 of 22** seasons are below 1. CLA-783's as-of quantile version had 21 of 22 at about 17.5 / −15.5.
- **NCAAF (311 games):** same shape, 0.487 at 14 / −14 (5 vs 10.3, z −1.6). It is too small to confirm on its own, but it is consistent.

### 3.3 W12 — the same rule in the modern era and by favourite size (`w12_tail_middle_modern.json`)

| Slice (14 / −14 unless noted) | n | Joint vs expected | Ratio | z | Both-hit gap |
|---|---:|---|---:|---:|---:|
| 2005–2016 | 3,072 | 31 vs 71.4 | 0.434 | −4.8 | −1.31 pp |
| **2017–2026** | 2,611 | 40 vs 48.1 | **0.832** | −1.2 | −0.31 pp |
| 2017–2026 at 17.5 / −14 | 2,611 | 18 vs 31.1 | 0.578 | −2.4 | −0.50 pp |
| 2022–2026 | 1,315 | 12 vs 21.8 | 0.550 | −2.1 | −0.75 pp |
| **2017–2026, favourite ≤ 3.5** | 1,233 | 24 vs 23.3 | **1.032** | +0.2 | +0.06 pp |
| **2017–2026, favourite > 3.5** | 1,378 | 16 vs 24.6 | **0.651** | −1.7 | −0.62 pp |
| 2005–2026, favourite ≤ 3.5 / 4–7 / ≥ 7.5 | 2,641 / 1,697 / 1,345 | 43/52.4, 18/35.0, 10/31.6 | 0.821 / 0.514 / 0.316 | −1.3 / −2.9 / −3.8 | −0.36 / −1.00 / −1.61 pp |

**Reading.**
- The middle depends on the favourite being a real favourite. In a near pick'em, "wins by 14+" says almost nothing about game script, so the two legs behave independently (ratio 1.03 in the modern era).
- For favourites over 3.5 points the modern ratio is 0.65. That is close to CLA-783's ≤ 0.6× monitor bar, but not inside it. 2022–2026 alone is 0.55.
- **[Maya]** The favourite-size split was chosen after seeing W10, so it is post hoc. It is a narrowing (it removes firings), so it cannot add risk to a ticket. But it needs its own forward check, and it counts in the ledger.
- **[Sora] Mirror.** In small-spread games the tail-middle pair is no worse than independent, so a \*PROT floor or booster there does not need to dodge the total. The modern weakening fits a higher-variance, pass-heavy league in which a 14-point margin no longer implies a clock-burning second half.

**Practical size.** On a 250x ticket, the pair's −0.62 pp both-hit gap against a both-hit of about 0.75 is a 0.8% relative cut to the ticket's win chance. That is about **$0.01 of expected value on a $5 ticket**. The rule is cheap to obey and cheap to ignore. Its value is that it removes a mechanically dumb pairing, not that it rescues tickets.

### 3.4 W11 — NHL player NO by as-of team strength (`w11_nhl_no_by_asof_strength.json`)

Residual = realized NO hit − model NO probability (pp), with a game-clustered SE.

| Market | Window | Tercile | Legs | Games | Team win rate | NO hit | Model | Residual pp (SE) | Brier |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| points | train | weak / mid / strong | 1,021 / 1,012 / 1,013 | 76 / 40 / 70 | 0.371 / 0.534 / 0.615 | 0.926 / 0.918 / 0.923 | 0.926 / 0.926 / 0.925 | −0.03 (1.09) / −0.84 (1.18) / −0.24 (1.17) | 0.0665 / 0.0736 / 0.0695 |
| points | test | weak / mid / strong | 1,508 / 1,463 / 1,636 | 115 / 55 / 111 | 0.370 / 0.522 / 0.627 | 0.922 / 0.907 / 0.920 | 0.926 / 0.929 / 0.926 | −0.33 (0.83) / −2.23 (1.20) / −0.63 (0.98) | 0.0696 / 0.0829 / 0.0727 |
| SOG | train | weak / mid / strong | 1,350 / 1,314 / 1,247 | | 0.369 / 0.527 / 0.615 | 0.907 / 0.913 / 0.906 | 0.910 / 0.910 / 0.908 | −0.31 / +0.32 / −0.16 | 0.084 / 0.078 / 0.085 |
| SOG | test | weak / mid / strong | 2,050 / 1,895 / 1,983 | | 0.365 / 0.519 / 0.621 | 0.899 / 0.893 / 0.895 | 0.910 / 0.909 / 0.908 | −1.07 (0.70) / −1.52 (0.79) / −1.35 (0.70) | 0.090 / 0.094 / 0.094 |

**Reading.**
- The strength proxy works: win rates rise from 0.37 to 0.62 across terciles. If the model ignored team strength, the realized coupling (−5.5 pp on a win, +3.6 pp on a loss, from CLA-783) would show up as about a 2.3 pp gap between strong and weak terciles. The observed strong − weak gap is −0.2 pp (train) and −0.3 pp (test). **No pre-bet team-strength haircut on NHL NO legs.**
- The script coupling is a *pairing* fact, not a *leg* fact. It is useful only as "do not pair with own-team YES game lines". W13 found that pairing null on placed rungs (§3.5).
- **Side finding:** in the test window, SOG NO legs ran 1.1–1.5 pp under the model in every tercile (pooled about −1.3 pp, roughly 2 SE). This is level drift in the production SOG pmf after Nov 25, not a strength effect. It goes to the rolling-calibration tracker as a monitor item. For the brief's scope: CLA-783's advice to "use SOG NO beside NHL boosters" should carry a 1 pp SOG haircut until the drift is explained.
- The mid tercile is the worst in both windows. It is not monotone and has the fewest games (40/55), so it is noise until shown otherwise.

### 3.5 W13 / W14 — rule families on placed same-game pairs (`w13_rule_families_placed.json`, `w14_nba_prot_own_spread_no.json`)

| Family | Unique pairs | Games | Ticket copies | Both-hit | Independent | Gap pp (SE) | ρ (SE) | Pairs with a miss |
|---|---:|---:|---:|---:|---:|---|---|---:|
| **NBA \*PROT YES + own-team spread NO** | 132 | 18 | 179 | 0.659 | 0.742 | **−8.3 (5.8)** | **−0.226 (0.064)** | 45 |
| NBA \*PROT YES + opponent spread NO (mirror) | 143 | 18 | 193 | 0.692 | 0.739 | −4.6 (5.2) | +0.109 (0.074) | 44 |
| NBA player NO + game total (either side) | 288 | 21 | 407 | 0.809 | 0.813 | −0.4 (3.2) | −0.082 (0.028) | 55 |
| NHL points/goals/assists NO + own ML/spread/team-total YES or game total YES | 72 | 8 | 126 | 0.819 | 0.819 | +0.05 (7.3) | −0.049 (0.063) | 13 |
| NHL points/goals/assists NO, all other same-game game-line pairings | 327 | 16 | 698 | 0.765 | 0.798 | −3.3 (5.5) | +0.017 (0.059) | 77 |

**Robustness of the NBA \*PROT lead (W14):**

| Split | n / games | ρ (SE) | Gap pp | \*PROT hit vs q | Spread NO hit vs q |
|---|---|---|---:|---|---|
| All | 132 / 18 | −0.226 (0.064) | −8.3 | 0.864 vs 0.866 | 0.788 vs 0.857 |
| Pregame legs only | 70 / 13 | −0.213 (0.091) | −5.1 | 0.857 vs 0.878 | 0.843 vs 0.856 |
| Excluding 1H legs | 114 / 18 | −0.161 (0.074) | −1.0 | 0.877 vs 0.872 | 0.868 vs 0.867 |
| Dropping the largest game | 107 / 17 | −0.222 (0.081) | −5.9 | 0.860 vs 0.875 | 0.832 vs 0.859 |
| Dec 1–20 | 0 | — | — | — | — |

**Reading.**
- ρ stays at about −0.2 in every split, and the mirror (opponent's spread) flips sign. That is the signature CLA-753 predicted: a star's floor misses on the "own team struggles" script, and the own-spread NO misses on the "own team rolls" script. Putting both on one ticket spreads the misses across both scripts.
- **[Maya]** Three cautions. (1) All 132 pairs fall in Dec 21–26, so there is no time split. (2) The family is a subset of the cell CLA-783 already saw (player YES + own spread NO, ρ −0.108). (3) The −8.3 pp gap shrinks to −1.0 pp once 1H legs are dropped, while ρ stays at −0.16. Part of the gap is the low 1H spread-NO hit rate (0.788 overall), which is a leg-level miss, not a pair effect. Treat ρ as the evidence and the gap as noisy.
- **NBA player NO + game total:** ρ −0.082 (SE 0.028), z −2.9. This re-confirms CLA-783's v1.1 change. The t = +1 component is wrong, and the pair is at best neutral. With no gap (−0.4 pp), it is not a veto.
- **NHL points NO + own YES:** null on rungs (8 games). With W11, the NHL coupling stays a research fact and not a Kalshi rule. NHL player NO ceilings are off live Kalshi tickets under the standing "no player NO ceiling traps" order anyway, so this matters for Dabble unders only.

---

## 4. Rule set `lsr813_v1`

The layers are: standing rules (already in force), the structural package for Blaine's review, and shadow lints (logged, never blocking).

### 4.1 Leg inclusion thresholds (unchanged standing rules, restated with sources)

| Leg class | Include when | Veto | Source |
|---|---|---|---|
| \*PROT YES player floor (mandatory on every YES prop) | tight mid ≥ 0.96 and width ≤ 4¢ | mid < 0.96 (runs −4 to −8 pp under ask; 96¢+ hit 83/83 in CLA-783) | CLA-276/296/783 |
| Unprotected player YES | never on Kalshi | — | standing order |
| Player NO ceiling | never on live Kalshi (standing order) | — | standing order |
| Game-line YES (winning side ML/spread) | mid ≥ 0.85, from the matchup rating's likely winner | width > 6¢; stale quote | CLA-781 (mid ≥ 0.90 = gate) |
| Extreme tail-total NO booster | mid ≥ 0.92; NHL cap 0.945 when the dog is +6 or more | goalie unconfirmed; total with an NHL dog line over 6 | CLA-794 |
| NCAAB any leg | never on live tickets | — | standing order |
| Leg probability used | **production mid, not ask, not model** (`min(model, mid)` if the model is lower) | — | CLA-781/796 |

### 4.2 Pair vetoes (structural package; live only after Blaine says yes)

| ID | Pair (same game) | Action | Evidence | Status |
|---|---|---|---|---|
| **TM813** | NFL/NCAAF: NO on the favourite's alt spread with rung residual ≥ 14 **and favourite > 3.5 pts**, plus YES on a total with total residual ≤ −14 | block the later-added leg | 2005–26 0.596 (z −4.4); modern fav > 3.5: 0.651; fav ≤ 3.5: 1.03 | **review-ready (narrowed)** |
| V2 | game line × game line that cannot both miss (e.g. two spread NOs on opposite teams) | block | CLA-717; rung ρ −0.168 (CLA-783) | in CLA-717 |
| **PS813** | NBA: \*PROT YES on player X + NO on X's own team's spread (any rung) | **shadow veto**; on approval, swap to the opponent's spread NO or a leg from another game | ρ −0.226 (z −3.5), pregame −0.213 (z −2.3), Dec 21–26 only | shadow, forward test |
| V2x | any player × game-line pair with signature s < 0 under table v1.1 | shadow lint | pregame paired z 1.30 | shadow |
| NHL-P | NHL points/goals/assists NO + own-team ML/spread/team-total YES | shadow lint (Dabble unders only) | leg coupling z 7.6; rung pairing null | shadow |

### 4.3 Exposure caps and independence

| Cap | Value | Note |
|---|---|---|
| Legs per game | ≤ 2 for 100x/250x; ≤ 3 for 500x/1000x, and never two legs of the same script direction from one team | CLA-751 same-team same-direction ≈ 1.8–2.3× |
| Same player | 1 leg per player per ticket; **if the safer rung is at its exposure cap, switch to a different player, never to a tighter rung** | CLA-306/305 (safest rung +14.6 pp) |
| Same player across a wave | ≤ 40% of the wave's tickets | CLA-293 dup exposure |
| NHL team | ≤ 1 points/goals/assists leg per team per ticket (V4') | CLA-753 |
| Cross-game | treated as independent; no cap beyond slate concentration | CLA-087 cross-game zero; W9 placebo |
| Tail boosters per ticket | ≤ 1 per game; ≤ 3 per 100x, ≤ 5 per 1000x | booster exposure ledger CLA-298 |

### 4.4 Ladder rules (100x / 250x / 500x / 1000x)

The number of legs needed to reach a multiplier M at a mean leg price a is ⌈ln M ÷ (−ln a)⌉:

| Multiplier | At mean ask 0.90 | 0.93 | 0.96 |
|---|---:|---:|---:|
| 100x | 44 | 64 | 113 |
| 250x | 53 | 77 | 136 |
| 500x | 59 | 86 | 153 |
| 1000x | 66 | 96 | 170 |

- At these leg counts, every same-game pair multiplies the ticket's win chance by bh ÷ ind. One PS813 pair multiplies it by **0.888** (0.932 pregame), one TM813 pair by about 0.992, and one NBA NO + total pair by 0.995. Higher rungs carry more legs, so they carry more pairs, and pair hygiene matters more as the ladder rises.
- **Rule L1:** under the structural package, TM813 and V2 pairs are zero at every rung.
- **Rule L2 (shadow until §7 passes):** PS813 pairs are 0 at 500x/1000x and ≤ 1 at 100x/250x. Log every candidate that would be touched.
- **Rule L3:** whenever a veto removes a leg, refill with a leg from a *different game* at the same or higher mid. Never refill with a tighter rung on the same player.
- **[Maya]** Earlier briefs found that Kalshi combo leg caps make 50x+ protected tickets at 96¢ legs infeasible (index CLA-465–774). If the placer cannot reach a rung within the cap, the right outcome is fewer rungs, not lower-mid legs.

### 4.5 Dabble 16-leg slips

- Always exactly 16 legs. On NHL slates, wait for goalie/injury reports (around 2:30 PM PT).
- At most 2 legs per game. Apply TM813 and V2. Log PS813-type pairs (star over + own-team spread under-equivalent) in shadow.
- NHL unders: do not pair a points/goals/assists under with the same team's moneyline or spread. Prefer SOG unders, and while the W11 drift is unexplained, require SOG unders to clear the slip's probability floor by 1 pp.
- No team-strength haircut on NHL unders (W11 null).

---

## 5. Prototype and shadow schema

### 5.1 Pair lint (prototype Python; not executed in this runner)

```python
# lsr813_pair_lint.py: research prototype. Reads a candidate ticket; returns flags. No network, no DB.
from dataclasses import dataclass

@dataclass
class Leg:
    ticker: str; sport: str; game: str; kind: str    # kind: pl, spr, ml, tot, tt
    side: str; team: str | None; prot: bool
    mid: float; line: float | None = None            # spread rung K or total line L

def tm813(a, b, lines):
    if a.sport not in ("nfl", "ncaaf") or a.game != b.game:
        return False
    spr = next((x for x in (a, b) if x.kind == "spr" and x.side == "no"), None)
    tot = next((x for x in (a, b) if x.kind == "tot" and x.side == "yes"), None)
    if spr is None or tot is None:
        return False
    fav, fav_pts = lines.favourite(a.game), abs(lines.spread(a.game))
    if spr.team != fav or fav_pts <= 3.5:            # new in lsr813: favourite > 3.5 only
        return False
    return (spr.line - fav_pts) >= 14 and (tot.line - lines.total(a.game)) <= -14

def ps813(a, b):
    if a.sport != "nba" or a.game != b.game:
        return False
    p = next((x for x in (a, b) if x.kind == "pl" and x.side == "yes" and x.prot), None)
    g = next((x for x in (a, b) if x.kind == "spr" and x.side == "no"), None)
    return p is not None and g is not None and p.team == g.team

def lint(ticket, lines, rung):
    flags = []
    for i, a in enumerate(ticket):
        for b in ticket[i + 1:]:
            if tm813(a, b, lines): flags.append(("TM813", "block", a.ticker, b.ticker))
            if ps813(a, b):
                flags.append(("PS813", "shadow_block" if rung >= 500 else "shadow_warn", a.ticker, b.ticker))
    return flags
```

### 5.2 Shadow output (`shadow_lsr813_pairs_<YYYYMMDDTHHMM>.jsonl`, one row per candidate pair)

| Field | Type | Meaning |
|---|---|---|
| `gate_version` | str | `lsr813_v1` |
| `rule` | str | `TM813`, `PS813`, `V2x`, `NHL-P` |
| `action` | str | `block`, `shadow_block`, `shadow_warn` |
| `ticket_id`, `rung` | str, int | candidate ticket and multiplier (100/250/500/1000; 16 for Dabble) |
| `leg_a`, `leg_b` | str | ticker:side |
| `mid_a`, `mid_b`, `width_a`, `width_b` | float | pre-bet tight mid and width |
| `fav_pts`, `rung_resid`, `tot_resid` | float/null | TM813 inputs |
| `lead_h_a`, `lead_h_b` | float | hours to start (must be > 0 for the forward statistic) |
| `score_v11` | int | V2x signature score |
| `copies` | int | candidate tickets carrying this exact pair |
| `replacement` | str/null | leg that would replace the blocked one (different game) |
| `y_a`, `y_b`, `graded_ts` | int/null, ISO | filled at settlement |

### 5.3 Forward evaluator

CLA-783 §5.5's jq evaluator applies unchanged, grouped by `rule` instead of the score sign. The paired contrast is the W9 program in `CLA-813_scripts/README.md`.

---

## 6. Worked examples (stakes in dollars)

1. **NBA 250x ticket, $5 stake ($1,250 payout).** The candidate has DEN Murray \*PROT YES 3+ threes at 97¢ and NO "DEN wins by 9+" at 88¢. PS813 fires (own team). Expected ticket effect: × 0.888 on win chance. If the ticket's win chance is 0.40%, the pair costs about 0.045 pp, or **$0.56 of expected payout**. Action under shadow: log it. On approval, swap to NO "LAC wins by 9+" (mirror ρ +0.109), or to a winning-side YES from another game at a mid of 0.90 or more.
2. **NFL 100x ticket.** The candidate has NO "KC wins by 21+" (KC −7) and YES "Over 30.5" (line 46.5). rung_resid 14, tot_resid −16, favourite 7 > 3.5, so TM813 blocks the later leg. The same pair in a game with KC −2.5 does **not** fire: the modern ratio there is 1.03.
3. **NHL Dabble 16.** Picking a BOS skater points under next to "BOS ML" breaks NHL-P (shadow). Replace it with that skater's SOG under, which must clear the slip floor by 1 pp (W11 drift), or with an under from another game. The slip stays at exactly 16 legs.
4. **Exposure-cap switch.** A 1000x wave already has Jokic \*PROT rebounds 8+ at its 40% wave cap. The next ticket must not use Jokic rebounds 10+ (tighter rung). It takes a different player's \*PROT floor at 96¢+.

---

## 7. Promotion criteria (bar unchanged: Blaine's yes and forward t ≥ 3.0)

1. **TM813:** the structural evidence is met (2005–26 z −4.4 at fixed thresholds). Before live use it needs Blaine's yes. The first 30 Kalshi NFL games with both an alt-spread and a total rung graded, on favourites over 3.5 points, act as a monitor: joint ≤ 0.8× independence. This is a monitor, not a blocker, because the rule only removes legs.
2. **PS813:** needs ≥ 30 *new* NBA games (holdout opens) with pregame \*PROT YES + own-spread NO candidate pairs, pregame ρ < 0 at game-clustered t ≥ 3.0, a mirror cell with ρ ≥ 0, and a both-hit gap ≤ −2 pp. Status: pregame z −2.3 on 13 games, in-sample. **Not met.**
3. **V2x:** paired-by-game contrast t ≥ 3.0 on *pregame player × game-line* pairs, forward. Status: 1.30. **Not met.**
4. **SOG drift:** if the rolling tracker shows the SOG NO under-run persisting (≥ 1 pp, ≥ 2 SE) for 2 more weeks, open a model-calibration brief. That is not a leg rule.
5. Any probability-changing use of pair coupling stays rejected (CLA-753 Brier gain 0.00002).

---

## 8. Multiple-testing ledger (this brief)

| Pass | Looks | Best \|z\| | Survives Holm (≈ 70 here; ≈ 410 cumulative with CLA-753/783; first bar ≈ 3.9)? |
|---|---:|---|---|
| W9 paired contrast (6 subsets) | 6 | 3.57 (Dec 14–26) | no |
| W10 NFL grid 4×3 + NCAAF 3×3 + 3 eras/bands + seasons count | 28 | 5.1 (17.5 / −14) | 14 / −14 pre-registered: **yes** (z 4.4 vs a single-look bar of 3.0) |
| W12 modern / favourite size / recent | 12 | 2.4 | no; the narrowing is post hoc |
| W11 NHL strength terciles (2 markets × 2 windows × 3) | 12 | 1.9 (SOG test drift) | no |
| W13 rule families | 5 | 3.5 (PS813) | no |
| W14 PS813 splits | 6 | 2.7 (dropping the largest game) | no |
| **Total** | **≈ 69** | | **1 pre-registered structural confirmation (TM813 at 14 / −14); 0 probability promotions** |

---

## 9. Limitations

- **The placed pairs are one in-sample panel** (Dec 1–26, mostly Dec 14–26). W9, W13 and W14 are re-cuts of the data CLA-783 analysed. Only fresh, post-holdout games can confirm PS813 or V2x.
- **TM813 uses closing-line residuals, not Kalshi rungs.** Placed tickets carried 5 NFL spread × total pairs, so a rung-level test is impossible here.
- **The NHL strength proxy is goal difference**, not a moneyline. A closing-line win probability was not in the extract. The proxy separates win rates 0.37–0.62, which is enough to detect a 2 pp effect, but a moneyline proxy would be sharper.
- **Asks, not mids, on placed legs** (recentred by class, as in CLA-783).
- **No Dabble grading after Dec 11** on disk, so the Dabble rules are inherited from Kalshi evidence. No MLB (offseason).
- **The prototype was not executed** (python3 is gated in this runner). Its predicates mirror the jq filters that did run.

## 10. Reproduction

Programs: `CLA-813_scripts/README.md`. Outputs: `w9_paired_contrast.json`, `w10_tail_middle_fixed_thresholds.json`, `w11_nhl_no_by_asof_strength.json`, `w12_tail_middle_modern.json`, `w13_rule_families_placed.json`, `w14_nba_prot_own_spread_no.json`. Inputs are CLA-783 and CLA-753 extracts only. No network, SQLite or credentials are needed.

## 11. Bottom line

- **NFL/NCAAF tail middle:** still the one structural rule worth Blaine's yes, but only for favourites laying more than 3.5 points. In near pick'ems the "middle" no longer exists (modern ratio 1.03). Its ticket effect is small, about 1% of win chance per pair.
- **NBA \*PROT YES + own-team spread NO** is the strongest pair hazard on real tickets (ρ −0.23, an 11% cut to ticket win chance per pair). It rests on 6 days and 18 games, so it goes to the forward shadow test, not to live.
- **V2x as a whole is not promotable.** On pregame pairs the paired contrast is z 1.3.
- **NHL:** no team-strength haircut on unders. Keep points unders away from same-team ML/spread YES. Watch the 1 pp SOG-under drift since Nov 25.
- **Unchanged:** \*PROT YES at 96¢+, NCAAB off live tickets, switch players instead of moving to a tighter rung, Dabble at exactly 16 legs, stakes in dollars.
