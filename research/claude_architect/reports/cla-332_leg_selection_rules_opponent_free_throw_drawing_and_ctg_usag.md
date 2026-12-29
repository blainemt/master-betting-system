# CLA-332 — Leg-selection rules from opponent free-throw drawing and CTG usage (catalog item NBA-10)

Written 2026-12-27 (PT) by Claude Architect worker 7. **Research only.** Nothing here is live. No bets, RFQs, production edits, daemon restarts or commits were made.

**Evidence tags.** [M] measured in this run. [C] carried from CLA-147 / CLA-237 or another brief (read, not re-run). [P] proposed design choice, not an empirical optimum. [H] hypothesis, untested.

**What ran and what did not.** Every [M] number comes from inline `jq` programs over files already on disk; programs and outputs are in `CLA-332_scripts/`. Python is refused in this runner, so no Python was run and **no Python port was written**; the jq stage files and the pseudocode in §6.2 are the prototype. The usage figure is the CLA-147 box-score twin of Cleaning the Glass (CTG) `Usage` (r = 0.965 against the vendor column [C]); the vendor file itself is a single Dec 26 snapshot and is never a backtest input. Results for games on or after 2026-12-27 were not opened; the newest outcome used is from December 26.

---

## 1. What to do

**Free-throw matchup and usage do not pick 90%+ points legs. The number that does is the cushion: expected points divided by the rung. A points YES leg is anchor-grade only at cushion 3 or more. No Protected points leg in today's pool reaches it, and 1 of the 132 graded on five earlier dates did.**

The topic's two claims were tested on points floors, the market they are about:

- *"Interact foul rate with opponent free-throw rate."* The mechanism is real and small [C]: a stingy opponent costs a rotation regular about 0.15 points of free throws. In box scores a stingy opponent lowers mid-cushion floor hit rates by about 3 points in both date halves [M], but on real Kalshi legs the effect is null and changes sign [C], and in a joint model it does not survive (z = 1.3 to 1.4; it flips sign between halves) [M].
- *"Use CTG usage to stabilise scoring floors."* True, but only where the rung sits close to the player's mean. At cushion 1.5–2 a high-usage player's floor hits 91.5% against 75.3% for a low-usage player [M]. At anchor depth (cushion 2.5+) usage adds nothing out of sample [M], and on real Kalshi legs the ask already charges for it [M].

### 1.1 Rules that the data supports

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R1 | **Cushion gate.** A points YES floor is an `ANCHOR` only at cushion 3+ | expected points ÷ rung ≥ 3.0 (5+ on a 15-point scorer, 10+ on a 30-point scorer) | 98.2% ± 0.4 on 948 chosen floors, 35 dates, 97.8% and 98.6% in the two date halves. At 2.5–3: 96.0%. At 2–2.5: 90.4%. Under 2: 86.5% or less | [M] shadow |
| R2 | **Switch player, never a tighter rung** | when the anchor rung is capped, missing or fails price | One rung tighter (+5 points) costs 7.5 points of hit rate from an anchor (98.2% → 90.7%), 12.0 from cushion 2.5 and 17.2 from cushion 2 | [M] confirms the standing order |
| R3 | **A Protected points leg under 96c is not a floor** | not an anchor; counted against a per-ticket budget (R7) | 104 of 132 (78.8%) against a mean ask of 0.871 on five dates: −8.3 ± 2.6 points. Four of five dates were below the ask | [M] shadow; five dates only |
| R4 | **The class is a gate, not a probability.** Book every leg at its mid | `p_book = mid` | 1,102 plain-series YES legs: Brier 0.1612 (ask), 0.1610 (mid), 0.1610 (production calibrated p), 0.1715 (class rate), 0.1676 (usage-aware box score) | [M] |
| R5 | **Points floors of different players multiply** | no correlation haircut | Co-miss correlation: teammates −0.009 ± 0.015, opponents −0.012 ± 0.013, different games on one date 0.000 ± 0.003 | [M] |
| R6 | **Do not pair a points floor with a leg that needs that player's team routed** | no opposing alt-spread YES of 15+ or own team-total tail Under on the same ticket | Floor miss rate 7.2% ± 2.3 when the team loses by 20+, 2.6% ± 0.5 in closer games, 0.8% ± 0.8 when it wins by 20+ | [M] |
| R7 | **Points budget per ticket** | at most 5 points anchors; non-anchor Protected points legs: 0 on the 100x rung, 1 on 250x, 2 on 500x and 1000x | 0.982⁵ = 91.3%. One non-anchor leg at the measured 78.8% costs 21% of ticket survival for a 1.15x multiplier | [P] arithmetic on [M] rates |
| R8 | **One exposure per player per ticket; wave cap** | one player's points leg on at most 25% of a wave's dollars | Today one points leg (Brunson 15+) rides on $48.05 of $80.88 (59.4%) | [P]; exposure [M] |
| R9 | **Tie-break order inside a class** (never a reason to accept a lower class) | higher usage tier → starter with 28+ window minutes → `pf36` under 4 → free-throw dependence 0.8+ → opponent not `stingy` | Walk-forward Brier on thin floors (cushion 1.5+): usage −17.7 ± 4.7, role and minutes −22.7 ± 6.6, free-throw dependence −6.0 ± 1.9 (units 1e-4). Nothing at cushion 2.5+ | [M] box only |
| R10 | **Dabble points legs need distance from the mean and high usage** | More: line ≤ 0.67 × mean. Less: line ≥ 1.5 × mean. Prefer usage 0.24+ | More at cushion 1.5–2: 91.5% (usage 0.24+) against 75.3% (under 0.18). Less at 1.5–2×: 95.1% against 85.5%. At the line itself (within 25% of the mean): 58–61% | [M] box only |

### 1.2 Findings that change current practice

1. **The pool holds no anchor-grade points leg.** On this morning's 11:57 AM pre-game pool, 0 of 56 Protected points YES legs reach cushion 2.5; 5 sit at 2–2.5 and 51 are under 2 [M]. The pool carries one rung per player, and for the 38 players who have an anchor rung (5+ or 10+) the pool's rung is one to three steps tighter. Across the five graded dates, 2 of 132 Protected points legs had cushion 2.5+: one at 3+ (quoted 0.73, far under its class rate; it hit) and one at 2.5–3 (quoted 0.84; it missed) [M]. Whether Kalshi lists the deeper rung was not checked (no market read from this runner).
2. **Protected points legs are the weakest floor family on the ticket.** 78.8% against an 87.1% ask [M], while Protected rebounds and assists sit within 2 points of the ask [C]. Neither the cushion class nor a usage-aware box model explains the shortfall: the class rate averages 78.3% on these legs (level right, ranking worse than the ask), and the usage-aware score averages 84.3% (6.2 ± 2.9 points too high) [M].
3. **Today's 24 YES-side tickets carry 1 to 8 points legs each, none an anchor** [M]. Sixteen exceed the proposed budget of two. On the three tickets with seven points legs, the chance that all points legs hit is 36–59% at the asks and 18–31% at the measured shortfall.
4. **One points leg rides on 59% of the wave.** Jalen Brunson 15+ (cushion 1.76, ask 0.93) is on 16 of 28 tickets, $48.05 of $80.88. James Harden 10+ is on 13 tickets (44.0%) and Julius Randle 10+ on 11 (42.6%) [M]. Results for today were not opened.
5. **Zero-free-throw nights are where anchor candidates fail.** 18 of 38 misses of cushion-2.5 floors came on nights with no free-throw attempt, which are 16.4% of games: 8.2% miss rate against 1.8% [M]. This is the one place the topic's mechanism shows up. It is a post-mortem label; the pre-game proxies (free-throw dependence, opponent allowance) do not predict it well enough to gate on.
6. **Four tickets hold NO-side points legs** (tag `D27_NBA_NO90`, 3 to 8 each). The runbook's standing order bans player NO ceilings. The receipts do not say whether Blaine asked for these; I am flagging it, not judging it [M].

### 1.3 What the data does not support

- An opponent free-throw veto or haircut. Stingy-opponent cells run about 3 points low in box scores at cushion 2–3 in both halves [M]; real legs show −0.9 ± 1.9 and a walk-forward haircut worsened Brier [C]; the joint-model coefficient at cushion 2+ is z = 1.3 overall, +2.4 in the first half and −0.7 in the second [M].
- A foul-rate veto. Foul-prone players (`pf36` ≥ 4) hit 87.2% against 94.7% among starters at cushion 2–3 [M], but 5+ foul games are no more common among misses (1 of 38) than overall (8.3%) [M], real Protected legs with the flag hit above their ask [C], and the walk-forward gain at cushion 2+ is +3.5 ± 2.6 (worse). It stays a tie-break.
- A usage gate at anchor depth. One cell looks perfect: cushion 2.5–3 with usage 0.24+ went 172 of 172, in both halves. It was picked after viewing seven split families across four bands, the neighbouring cell (usage 0.22–0.24) hit 46 of 52, and the walk-forward usage arm at cushion 2.5+ moved Brier by −0.2 ± 1.3. It is logged as a candidate (§7), not a rule.
- Usage as a reason to pay more. Plain-series YES legs at 85c+ on high-usage players hit 84.8% against an 89.6% ask (−4.8 ± 2.3; +2.2 in the first half of dates, −7.7 in the second); low-usage legs hit 94.4% (+7.8 ± 2.5, 54 legs) [M]. The sign is not stable and it points against the claim.
- The class rate or the box score as a booked probability (R4). A flag for "ask above class rate" separates nothing: −8.2 against −8.7 on Protected legs, −1.6 against −1.3 on plain legs at 85c+ [M].
- A tail-total filter from the free-throw environment. Total minus close on the index: t = 0.44 [C]. Points floors are also independent of where the total lands: miss rate 1.3% ± 0.8 in games 15+ over the close, 3.2% in the middle, 3.7% ± 1.2 in games 15+ under [M].

---

## 2. Scope, data and method

**Scope.** NBA points: Kalshi `KXNBAPTSPROT` YES floors, points right-tail rungs, and Dabble points More/Less. Other counting stats have their own cushion briefs (rebounds CLA-323, assists CLA-325, threes CLA-326). No sport outside the core six is involved; NCAAB is not used on live tickets and was not studied here.

**Feature definitions (all known before tip).** Sums run over games with slate date strictly before the leg's date.

| Field | Definition |
|---|---|
| `mean_pts_l20`, `mean_min_l20` | Mean points and minutes over the last 20 games played (8+ required) |
| `xpts` (expected points) | Historical panel: `mean_pts_l20`. Live stage: min(`mean_pts_l20` × min(1, projected minutes ÷ `mean_min_l20`), production points mean) [P]: the lower of the window and the production forecast, so the gate can only get stricter |
| `cushion` | `xpts ÷ rung`. Kalshi "10+" is rung 10; a Dabble line of 14.5 is rung 15 |
| `inverse cushion` | `rung ÷ xpts`, for NO and Less legs |
| `anchor_rung` | `5 × floor(xpts ÷ 15)`: the tightest multiple-of-5 rung with cushion 3+; 0 means the player has none |
| Class (YES) | `ANCHOR` cushion ≥ 3; `STRONG` 2.5 to 3; `SUPPORT` 2 to 2.5; `THIN` under 2; `NONE` no feature row |
| `usage_twin` | Σ(FGA + 0.44·FTA + TOV) ÷ Σ(minutes × team (FGA + 0.44·FTA + TOV) ÷ (team minutes ÷ 5)) over the window [C]. Tiers: `HI` ≥ 0.24, `MID` 0.18–0.24, `LO` under 0.18 |
| `ft_dep` | (window FTM ÷ window points) ÷ 0.17 [C]. Above 1 = more of the scoring comes from free throws than the league norm |
| `pf36` | Window fouls × 36 ÷ window minutes [C] |
| `ft_allow_idx` (iD) | Opponent (FTA allowed ÷ FGA allowed) ÷ league rate [C]. `stingy` under 0.95, `soft` 1.10+ |
| `floor_q` | Tie-break score, not a probability to book: sigmoid(0.370 + 2.554·ln(cushion) + 4.916·(usage − 0.20) − 0.108·(`pf36` − 3) + 0.0292·(window minutes − 28) − 0.405·bench) [M], fitted on 3,781 cells with cushion 1.5+ |

**Terms.** *Rung*: one threshold on a player's ladder. *Floor*: a YES leg on a low rung. *Ceiling*: a NO leg on a high rung. *Chosen floor*: the tightest rung in 5, 10, …, 30 whose cushion is at or above a cut. *Cell*: one player-game at one rung.

**Panels.**

| Panel | Rows | Source |
|---|---:|---|
| Box-score rung cells | 6,549 cells, 3,097 player-games, 220 games, 35 dates (Nov 4–Dec 25); window minutes 15+, opponent with 8+ games | `CLA-147_scripts/feat147.jsonl` → `pts_cells.jsonl` |
| Ceiling cells | 22,606 (rungs 10–45 at or above the mean) | same |
| Real Kalshi points YES legs, plain series | 1,102 with quote width under 5c, 17 dates (Dec 3–25) | `CLA-147_scripts/legs147x.jsonl` |
| Protected points YES legs | 91 graded (Dec 21, 22, 23, 25) + 41 graded with asks (Dec 26) = 132 | `legs147x.jsonl`, `CLA-237_scripts/fwd_dec26_legs.jsonl` |
| Pre-game pool, Dec 27 11:57 AM PT | 56 Protected points YES legs | `data/prewarm_pool/pool_20261227T1157.json` + `CLA-237_scripts/shadow_nba10_20261227.jsonl` |
| Receipts, Dec 27 | 28 tickets, $80.88 staked, 36 distinct points legs | `data/real_bets/2026-12-27_*.json` |

**Method.** Every feature uses games before the slate date. Cell rates are reported for the whole panel and for the two chronological halves (split at Dec 4). The joint tests are an expanding walk-forward: the 35 dates are cut into five blocks of seven, and each of the last four blocks is scored by a logistic model fitted on all earlier dates (3,234 test cells). Standard errors are clustered by slate date; pair statistics are clustered by game. Brier score is the mean squared error of the stated probability; lower is better.

**Three cautions on the panel.** (1) It contains only games the player appeared in, so a scratch is outside it; on Kalshi a scratch voids or settles under the Protected rule. (2) The historical cushion uses the 20-game mean with no minutes projection. (3) The cut of 3 was chosen in this run after viewing eight bands. Walk-forward protects the cell rates, not that choice.

---

## 3. Evidence

### 3.1 The cushion table [M]

Hit rate of "points ≥ rung" by cushion, all cells (hit % ± date-clustered SE):

| Cushion | Cells | All dates | Nov 4–Dec 3 | Dec 4–25 |
|---|---:|---:|---:|---:|
| 4+ | 470 | 99.1 ± 0.4 | 98.7 | 99.6 |
| 3–4 | 503 | 97.2 ± 0.7 | 96.5 | 97.8 |
| 2.5–3 | 530 | 96.0 ± 0.8 | 96.5 | 95.6 |
| 2–2.5 | 841 | 90.4 ± 0.9 | 90.2 | 90.5 |
| 1.75–2 | 556 | 86.5 ± 1.2 | 85.0 | 87.9 |
| 1.5–1.75 | 881 | 80.5 ± 1.6 | 80.9 | 80.2 |
| 1.25–1.5 | 1,098 | 73.4 ± 1.2 | 74.2 | 72.6 |
| 1–1.25 | 1,670 | 58.1 ± 1.0 | 59.7 | 56.7 |

The order is monotone and the halves agree within one standard error in every band. A cushion-only logistic fitted on earlier dates is well calibrated on later ones (test cells with cushion 2+):

| Predicted band | Cells | Mean prediction | Hit |
|---|---:|---:|---:|
| 98%+ | 402 | 98.7 | 99.3 |
| 96–98% | 372 | 97.0 | 97.6 |
| 93–96% | 488 | 94.5 | 96.5 |
| 90–93% | 412 | 91.6 | 93.7 |
| under 90% | 327 | 88.6 | 86.9 |

A z-score cushion (mean minus rung, in units of the player's own 20-game standard deviation) was tried as an alternative yardstick. It adds nothing to the ratio at cushion 2+ (walk-forward Brier −1.0 ± 1.7, units 1e-4) and its coefficient next to the ratio is z = −0.3.

### 3.2 Which rung, and what a tighter rung costs [M]

One floor per player-game: the tightest rung at or above the cut.

| Cut | Chosen floors | Hit | Halves | One rung tighter | Cost |
|---|---:|---:|---|---:|---:|
| 3.0 | 948 | 98.2 ± 0.4 | 97.8 / 98.6 | 90.7 ± 0.9 | 7.5 |
| 2.5 | 1,333 | 97.1 ± 0.4 | 97.0 / 97.3 | 85.1 ± 0.9 | 12.0 |
| 2.0 | 1,849 | 93.8 ± 0.5 | 93.7 / 93.8 | 76.6 ± 0.9 | 17.2 |

At cut 3, 923 of the 948 chosen floors are the 5+ rung and 25 are 10+. An anchor-grade points floor is therefore almost always **5+ on a player averaging 15 or more**; 10+ needs a 30-point scorer.

### 3.3 Do usage, free throws, fouls or the opponent add to cushion? [M]

**Single splits inside each cushion band (hit %, cells in brackets):**

| Split | Cushion 3+ | 2.5–3 | 2–2.5 | 1.5–2 |
|---|---|---|---|---|
| Usage under 0.18 / 0.18–0.24 / 0.24+ | 88.9 (9) / 97.6 (337) / 98.6 (627) | 93.0 (100) / 94.6 (258) / 100 (172) | 88.6 (201) / 88.3 (283) / 93.0 (357) | 75.3 (473) / 82.3 (519) / 91.5 (445) |
| `ft_dep` under 0.8 / 0.8–1.2 / 1.2+ | 98.8 / 98.1 / 97.9 | 92.9 / 97.9 / 97.5 | 87.8 / 91.5 / 91.4 | 78.4 / 83.3 / 87.2 |
| Opponent stingy / neutral / soft | 97.6 / 98.9 / 97.9 | 93.2 / 98.4 / 97.0 | 89.0 / 91.2 / 91.5 | 81.5 / 83.1 / 84.4 |
| `pf36` under 4 / 4+ | 98.1 / 100 (21) | 97.1 / 82.5 (40) | 91.2 / 85.3 (116) | 84.6 / 74.5 (255) |
| Starter / bench | 98.1 / 100 (22) | 96.2 / 95.1 (82) | 92.5 / 84.2 (215) | 86.9 / 73.1 (424) |

Every split points the expected way and every one widens as the cushion thins. They overlap heavily (high-usage players start, play 30+ minutes, foul less and draw more free throws), so they were tested jointly.

**Joint logistic, date-clustered z:**

| Term | Cushion 1.5+ (3,781 cells): coefficient, z | Cushion 2+ (2,344 cells): coefficient, z |
|---|---|---|
| ln(cushion) | 2.20, 3.4 | 3.22, 3.1 |
| Usage, per 0.10 | 0.64, 3.6 | 0.17, 0.4 |
| Window minutes, per 10 | 0.49, 2.2 | 0.25, 0.6 |
| Bench | −0.42, −2.4 | −0.29, −1.2 |
| `pf36`, per foul | −0.12, −1.9 | −0.04, −0.4 |
| `ft_dep`, per unit | 0.14, 0.9 | 0.15, 0.6 |
| ln(iD), per 0.10 | 0.05, 1.4 | 0.09, 1.3 (halves: +2.4, −0.7) |
| z-score cushion | −0.06, −0.3 | 0.05, 0.2 |

**Expanding walk-forward, Brier change against the cushion-only model (units 1e-4; negative is better):**

| Added to ln(cushion) | Cushion 1.5+ (3,234 test cells) | Cushion 2+ (2,001) | Cushion 2.5+ (1,271) |
|---|---:|---:|---:|
| Usage | **−17.7 ± 4.7** | +0.3 ± 2.8 | −0.2 ± 1.3 |
| Minutes and bench | **−22.7 ± 6.6** | 0.0 ± 2.7 | −1.7 ± 1.1 |
| `ft_dep` | **−6.0 ± 1.9** | −0.9 ± 1.3 | 0.0 ± 0.7 |
| `pf36` | −6.9 ± 4.2 | +3.5 ± 2.6 | −1.5 ± 0.8 |
| ln(iD) (opponent free-throw allowance) | −0.7 ± 0.5 | 0.0 ± 0.2 | −0.2 ± 0.2 |
| Usage, `pf36`, minutes, bench | **−27.1 ± 7.3** | +1.5 ± 3.6 | −2.4 ± 1.3 |
| Band lookup in place of the logistic | +2.9 ± 1.5 | +3.9 ± 1.1 | −0.7 ± 1.1 |

Baseline Brier: 0.0811, 0.0451, 0.0225.

Reading: usage, role and free-throw dependence are real floor stabilisers **for rungs within about half of the mean**, and they are worthless once the rung is at 40% of the mean or lower. The opponent's free-throw allowance adds nothing anywhere. That is why usage appears in the rules as a tie-break and in the Dabble rule (where lines sit near the mean) and not in the anchor gate.

### 3.4 Real Kalshi legs, plain series [M]

1,102 points YES legs with quote width under 5c, by cushion:

| Cushion | Legs | Hit | Mean ask | Hit − ask |
|---|---:|---:|---:|---:|
| 2.5+ | 11 | 9 of 11 | 0.82 | −0.1 ± 12.7 |
| 2–2.5 | 112 | 81.3 | 0.861 | −4.9 ± 3.2 |
| 1.75–2 | 147 | 84.4 | 0.848 | −0.5 ± 2.6 |
| 1.5–1.75 | 290 | 84.5 | 0.836 | +0.8 ± 2.7 |
| 1.25–1.5 | 327 | 74.6 | 0.786 | −4.0 ± 1.8 |
| under 1.25 | 215 | 72.1 | 0.760 | −3.9 ± 2.6 |

Three things follow.

1. **Anchor-grade legs barely exist on the tracked plain series either**: 11 of 1,102, none priced 90c+.
2. **When the price is well under the class rate, the price is right.** Legs at cushion 2–2.5 hit 90.4% in the box panel but 81.3% here, at a mean ask of 0.861. A cheap quote on a deep-looking rung means the market knows the 20-game mean is stale (role or minutes change). The stage flags this as `PRICE_BELOW_CLASS` and sends the leg to review.
3. **Nothing beats the quote as a probability.** Brier on the 1,102 legs: ask 0.1612, mid 0.1610, production calibrated p 0.1610, class rate 0.1715. The usage-aware `floor_q` scores 0.1676 on the 1,078 legs it covers (ask 0.1611). At 85c+ (381 legs): ask 0.1120, `floor_q` 0.1169.

Usage at 85c+ (hit − ask): `LO` +7.8 ± 2.5 (54 legs), `MID` −0.7 ± 2.8 (131), `HI` −4.8 ± 2.3 (197). The `HI` gap is +2.2 ± 4.2 before Dec 12 and −7.7 ± 2.0 after. Usage does not make a 90c points floor safer than its price says; if anything the quote over-credits it.

### 3.5 Protected points legs [M]

132 graded Protected points YES legs on five dates. Protected books run wider, so asks are not width-filtered.

| Group | Legs | Hit | Mean ask | Hit − ask |
|---|---:|---:|---:|---:|
| All | 132 | 78.8% (104) | 0.871 | −8.3 ± 2.6 |
| Dec 21 / 22 / 23 / 25 / 26 | 61 / 4 / 18 / 8 / 41 | 46 / 4 / 13 / 6 / 35 | 0.857 / 0.889 / 0.889 / 0.865 / 0.881 | −10.3 / +11.1 / −16.7 / −11.5 / −2.8 |
| Dec 21–25, ask 96c+ / 90–96c / under 90c | 1 / 30 / 60 | 1 / 24 / 44 | — / 0.923 / 0.835 | — / −12.3 ± 2.9 / −10.2 ± 1.8 |
| Dec 21–25, cushion 2.5+ / under 2.5 | 2 / 89 | 1 / 68 | | −28.5 / −10.3 ± 1.3 |

Brier on the 132: ask 0.1700, class rate 0.1833, ask less a flat 8.3 points 0.1632 (fitted on the same legs, so not a forecast). On the 128 with cushion 1+: ask 0.1746, `floor_q` 0.1761. The class rate has the right level here (78.3% against 78.8%) and the wrong order; `floor_q` is 6.2 ± 2.9 points too high.

What this does and does not show:

- The shortfall is specific to **points**. Protected rebounds (−1.1 ± 1.9) and assists (−1.7 ± 3.1) sit at the ask [C].
- It is not explained by cushion (every class is short), by usage (on the 91 legs of Dec 21–25: −9.7 ± 2.7 below 0.24, −12.2 ± 2.4 above) [M], or by the opponent's free-throw band [C].
- It rests on five dates, 61 of the 132 legs are from Dec 21, and with five clusters the standard error is itself loosely estimated. Dec 26, the one date outside the earlier briefs, was the mildest (−2.8).
- Three legs in the sample were priced 96c or higher (3 of 3 hit). There is no evidence either way about a price gate at 96c for points; the sibling result is for rebounds [C].

### 3.6 December 26, the forward day [M]

41 Protected points YES legs with asks, none seen by any earlier fit in this brief's lookup (the cushion table ends Dec 25):

| Cushion | Legs | Hit | Mean ask |
|---|---:|---:|---:|
| 2–2.5 | 6 | 6 | 0.900 |
| 1.5–2 | 18 | 15 | 0.894 |
| under 1.5 | 17 | 14 | 0.862 |

Two further Protected points legs that day are left out (one had no ask, one did not match a player row); both hit, so the day was 37 of 43 with them. No leg reached 2.5. All six misses had cushion under 1.75 and five were short by one to three points (Alexander-Walker 15+ scored 12; Jenkins 10+ 9; Sanders 5+ 4; Wagler 10+ 7; Wells 5+ 4; Suggs 10+ 8). The order agrees with the table; the sample is too small to test it.

### 3.7 Independence [M]

Chosen floors, co-miss correlation with game-clustered SE:

| Pair type | Cut 2.0 (1,849 floors, miss 6.2%) | Cut 2.5 (1,333 floors, miss 2.9%) |
|---|---|---|
| Teammates, same game | −0.009 ± 0.015 (3,223 pairs; 12 double misses, 12.5 expected) | −0.031 ± 0.010 (1,588 pairs; 0 double misses, 1.3 expected) |
| Opponents, same game | −0.012 ± 0.013 (3,876 pairs; 11, 15.0 expected) | −0.012 ± 0.017 (2,012 pairs; 1, 1.6 expected) |
| Two high-usage teammates (both 0.22+) | −0.032 ± 0.021 (736 pairs; 1, 2.8 expected) | −0.020 ± 0.013 (540 pairs; 0, 0.4 expected) |
| Different games, same date | 0.000 ± 0.003 (58,236 pairs) | 0.000 ± 0.005 (30,172 pairs) |

Points floors of different players multiply. Among teammates the sign is slightly negative, as usage transfer would predict (when one scorer is quiet the others take the shots), but the size is nothing a ticket should lean on. Same-player legs are a different matter: stacked same-player legs run 3.8 points under the product [C], so the one-exposure-per-player cap stands.

### 3.8 Game script and boosters [M]

Chosen floors at cut 2.5 (1,333), miss rate by game state:

| State | Floors | Miss % |
|---|---:|---:|
| Pre-game: spread within 5 | 605 | 3.0 ± 0.7 |
| Pre-game: spread 5–10 | 506 | 2.4 ± 0.6 |
| Pre-game: team favoured by 10+ | 125 | 2.4 ± 1.2 |
| Pre-game: team a 10+ underdog | 97 | 5.2 ± 2.1 |
| Final: team won by 20+ | 119 | 0.8 ± 0.8 |
| Final: margin under 20 | 1,103 | 2.6 ± 0.5 |
| Final: team lost by 20+ | 111 | 7.2 ± 2.3 |
| Total 15+ over the close | 309 | 1.3 ± 0.8 |
| Total within 15 | 808 | 3.2 ± 0.6 |
| Total 15+ under the close | 216 | 3.7 ± 1.2 |

At cut 2.0 the same pattern holds (lost by 20+: 11.9 ± 2.4; otherwise 6.0 ± 0.6; won by 20+: 3.0 ± 1.4).

- **Floors fail in blowout losses, not blowout wins.** A floor is positively tied to its own team not being routed. That supports the standing preference for winning-side legs and gives rule R6.
- **A heavy pre-game underdog tag is not a veto**: 5.2% against 2.7% is 1.1 standard errors.
- **Tail-total boosters are independent of points floors for practical purposes.** With a NO Over booster that fails about 5% of the time, the difference between the measured joint and the product is under 0.1 point of ticket probability.

### 3.9 Why anchor candidates miss [M]

38 misses among the 1,333 floors at cut 2.5 (115 among 1,849 at cut 2.0):

| Cause marker | Cut 2.5 | Cut 2.0 | Base rate among all floors |
|---|---:|---:|---|
| Short by exactly one point | 19 of 38 | 47 of 115 | |
| Short by one or two | 26 | 69 | |
| Minutes under 75% of the window mean | 13 | 47 | 6.1% of floors (81 of 1,333) |
| Zero free-throw attempts | 18 | 63 | 16.4% (219 of 1,333) |
| 5+ fouls | 1 | 7 | 8.3% (110 of 1,333) |

Two readings matter for tickets. First, Protected Picks cover an early exit, and at most a third of these misses (13 of 38) involved a minutes shortfall of any kind; the usual miss is a healthy player one or two points short. Second, a night without a free throw carries an 8.2% miss rate against 1.8% otherwise. Free throws are a floor's insurance, which is the true part of this topic. The pre-game handles on it are weak: free-throw dependence helps only on thin floors (§3.3) and the opponent's allowance not at all.

### 3.10 Right tail [M]

Share of cells with points **below** the rung, by rung ÷ mean (22,606 ceiling cells):

| Rung ÷ mean | Cells | Under % | Halves |
|---|---:|---:|---|
| 3+ | 9,272 | 99.7 ± 0.1 | 99.6 / 99.8 |
| 2.5–3 | 2,592 | 98.0 ± 0.3 | 97.5 / 98.5 |
| 2–2.5 | 3,109 | 96.4 ± 0.3 | 96.3 / 96.5 |
| 1.75–2 | 1,843 | 93.9 ± 0.7 | 92.9 / 94.8 |
| 1.5–1.75 | 1,941 | 86.2 ± 0.6 | 85.7 / 86.6 |
| 1.25–1.5 | 1,922 | 76.1 ± 0.9 | 77.3 / 75.0 |
| 1–1.25 | 1,927 | 61.0 ± 1.1 | 60.1 / 61.8 |

Breakouts come from low-usage players. At 2–2.5× the mean, a high-usage player stays under 99.3% of the time and a low-usage player 92.5%; at 1.5–2× it is 95.1% against 85.5%. The on-topic breakout flag (soft opponent and free-throw-dependent scorer) is null: 92.6% ± 2.3 under on 310 cells against 92.9% on the rest.

Player NO ceilings stay banned on Kalshi tickets by standing order; this table is for Dabble Less legs and for reading a miss afterwards. On Dec 26 the plain-series points NO legs went 27 of 31 at a mean ask of 0.84.

### 3.11 Multiple-testing count [M]

About 230 cells and coefficients were viewed in this run: 18 cushion and z bands and cuts, 28 single-split cells, 25 rule cells, about 45 real-leg cells, 12 class-rate comparisons, 10 pair statistics, 22 game-state cells, 36 joint coefficients, 27 walk-forward arm cells, 12 forward-day cells and 15 ceiling cells. One gate came out (cushion 3, chosen after viewing the bands), one tie-break order, and one candidate cell recorded as selected after viewing (cushion 2.5–3 with usage 0.24+). These go in the ledger as three tested versions on top of the eight CLA-147 / CLA-237 already hold for this catalog row.

---

## 4. The rules

All of §4 is a shadow specification. Nothing changes a live ticket, Dabble slip or model until Blaine has seen it and said yes.

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

Protected Picks stay on for every ticket and every YES player prop is a `*PROT` market.

**Inclusion.**

| Class | Cushion | Box hit rate | Role on a ticket |
|---|---|---|---|
| `ANCHOR` | 3+ | 98.2% chosen floor (97.2% at 3–4, 99.1% at 4+) | Floor. Up to 5 per ticket |
| `STRONG` | 2.5–3 | 96.0% | Not an anchor. Counts against the non-anchor budget. A high-usage, low-foul `STRONG` leg is logged as a candidate (§7) |
| `SUPPORT` | 2–2.5 | 90.4% | Non-anchor budget only |
| `THIN` | under 2 | 86.5% or less | Non-anchor budget only; never on the 100x rung |

**Price.** Book the mid (R4). Pay at most the class rate for an anchor: 0.97 at cushion 3–4, 0.99 at 4+ [P]. An anchor quoted 4 or more points under its class rate goes to review, not to the ticket: check minutes and injury news first (§3.4).

**Vetoes (hard).** NO side (standing order); YES off the Protected series; not pre-game; no feature row, ambiguous player token or fewer than 8 games; no bid or a bid under 30c [C]; any injury tag other than available or probable.

**Flags (review or print).** Stale feature state; quote wider than 5c; projected minutes 5+ below the window; production mean under 85% of the window mean; Protected ask under 96c; price below class; stingy opponent (print only); `pf36` ≥ 4 (print only).

**Tie-breaks.** Between two legs of the same class and price, R9 order, or equivalently the higher `floor_q`. Never use a tie-break to promote a leg to a higher class.

**Exposure caps.**

| Cap | Value | Basis |
|---|---|---|
| Points anchors per ticket | 5 | 0.982⁵ = 91.3% [P] |
| Non-anchor Protected points legs per ticket | 100x: 0. 250x: 1. 500x and 1000x: 2 | Each costs about 21% of survival at the measured rate [P] |
| Exposures per player per ticket | 1 across all markets | Same-player stacks −3.8 points [C] |
| Points legs per game per ticket | 3 | Concentration only (postponement, one bad whistle); not a correlation fix [P] |
| One player's points leg across a wave | 25% of the wave's dollars | Standing order to vary players [P] |

**Independence requirements.** Different players' floors multiply (R5); no haircut. Do not hold a points floor together with an opposing alt-spread YES of 15+ or the same team's team-total tail Under (R6). A points floor with its own team's moneyline or spread YES is the favourable direction. Tail-total NO Over boosters may sit beside points floors freely (§3.8).

**Replacement when a rule binds.** If the anchor rung is not listed, is capped, or fails the price rule, **switch to a different player's anchor** (points, or a rebound anchor under CLA-323). Never take the next tighter points rung: it costs 7.5 to 17 points of hit rate (§3.2). If no anchor exists in any market, leave the slot empty and let the ticket fall short of the target multiple; say so in the report to Blaine.

**Combo multiplier efficiency.** Efficiency of a leg = ln(1/ask) ÷ ln(1/true hit rate): the multiplier it buys per unit of survival it costs. At 1.0 the leg is fairly priced.

| Leg | Ask | Hit rate used | Efficiency |
|---|---:|---:|---:|
| Anchor, cushion 4+ | 0.98 | 0.991 | 2.2 |
| Anchor, cushion 3–4 | 0.97 | 0.972 | 1.07 |
| Anchor, cushion 3–4 | 0.99 | 0.972 | 0.35 |
| Protected points leg under 96c | 0.85 | 0.767 (ask − 8.3 points) | 0.61 |
| same | 0.90 | 0.817 | 0.52 |
| same | 0.95 | 0.867 | 0.36 |

On today's 24 YES-side tickets the points legs together run at 0.40 to 0.60 [M, using the measured shortfall]. Under that shortfall a non-anchor points leg buys about half the multiplier its risk warrants, and the dearer it is the worse the trade. If the shortfall is sampling noise (it rests on five dates), these legs are fair, not good. Either way the multiplier on a 250x–1000x ticket should come from vetted boosters, not from thin points floors.

### 4.2 Dabble 16-leg slips

Slips stay at exactly 16 legs. Blaine places them.

| Leg | Eligible when | Box rate |
|---|---|---|
| Points More | line ≤ 0.67 × expected points (cushion 1.5+) **and** usage 0.24+ | 91.5% ± 1.1 (445 cells); 93.0% at cushion 2–2.5 |
| Points More | cushion 2.5+ at any usage | 96.0% or better |
| Points Less | line ≥ 1.5 × expected points **and** usage 0.24+ | 95.1% ± 0.9 (1,213 cells); 99.3% at 2–2.5× |
| Points Less | line ≥ 2 × expected points at usage 0.18+ | 98.3% or better |
| Any points leg within 25% of the mean | not eligible | 58–61%, both sides |

Low-usage players are the wrong side of both legs: their floors hit 75.3% at cushion 1.5–2 and their ceilings hold 85.5% at 1.5–2×. Dabble's points lines normally sit near the mean, so in practice this rule removes most points legs from a slip; fill the 16 with legs from families whose cushion classes clear 95% (rebounds per CLA-323). No more than one leg per player and no more than three points legs per slip [P]. These rates are box-score rates; the graded Dabble points sample is 35 legs and says nothing either way [C].

### 4.3 Pre-bet audit and post-mortem

**Pre-bet (print only).** For each ticket: points legs by class; legs under 96c; product of points asks and the same product at the measured shortfall; duplicate players; same-player stacks; games where a points leg sits with a spread, moneyline or total leg; NO-side points legs; missing asks. For the wave: each points leg's ticket count and share of dollars. The audit never blocks and never changes a stake.

**Post-mortem (after settlement).** For each missed points leg: class at placement; shortfall in points; minutes against the window; free-throw attempts (zero or not); fouls; final margin for the player's team; whether the Protected rule applied. The CLA-237 four-way split (minutes, free-throw attempts, free-throw makes, shooting) [C] supplies the numbers; this brief adds the class, the zero-free-throw label and the blowout-loss label.

---

## 5. Worked examples

### 5.1 This morning's pool, before any tip (no results opened) [M]

Stage S1 on the 11:57 AM pool: 56 Protected points YES legs, one rung per player.

| Class | Legs | Mean ask | Mean class rate |
|---|---:|---:|---:|
| `ANCHOR` | 0 | | |
| `STRONG` | 0 | | |
| `SUPPORT` | 5 | 0.884 | 0.904 |
| `THIN` | 51 | 0.881 | 0.788 |

Decision: 56 of 56 `VETO` as anchors (51 `THIN_CUSHION`, 5 `CUSHION_UNDER_2P5`, 1 also `INJURY_TAG`). Flags: 55 Protected asks under 96c, 50 asks above the class rate, 49 stale feature rows, 16 stingy opponents, 6 foul-prone, 6 wide quotes, 5 priced below class, 3 with a production mean well under the window. Mean `floor_q` 0.856 against a mean mid of 0.863 and a mean ask of 0.881: the usage-aware box score and the market's mid agree, and the ask sits about 2 points above both.

The legs the tickets use most:

| Leg | Ask / bid | Expected points | Cushion | Class | Usage | `floor_q` | Anchor rung | Opponent |
|---|---|---:|---:|---|---:|---:|---|---|
| Jalen Brunson 15+ | 0.93 / 0.90 | 26.5 | 1.76 | `THIN` | 0.332 | 0.942 | 5+ | soft |
| James Harden 10+ | 0.94 / 0.92 | 17.6 | 1.76 | `THIN` | 0.225 | 0.900 | 5+ | stingy |
| Julius Randle 10+ | 0.95 / 0.90 | 20.9 | 2.09 | `SUPPORT` | 0.287 | 0.944 | 5+ | neutral |
| Keyonte George 10+ | 0.95 / 0.91 | 19.6 | 1.96 | `THIN` | 0.268 | 0.933 | 5+ | soft |
| Cedric Coward 10+ | 0.93 / 0.90 | 18.1 | 1.81 | `THIN` | 0.256 | 0.903 | 5+ | neutral |
| Donovan Clingan 5+ | 0.91 / 0.87 | 10.9 | 2.19 | `SUPPORT` | 0.159 | 0.884 | none | neutral |
| Sam Merrill 5+ | 0.86 / 0.83 | 9.5 | 1.89 | `THIN` | 0.133 | 0.807 | none | stingy |

Brunson is the clearest case of what usage does and does not do. His class rate at cushion 1.76 is 86.5%, but with usage 0.33 and 35 minutes the box score says 94%, which is the market's price. Usage explains why the quote is 0.93 and not 0.87. It does not make the leg an anchor: his anchor rung is 5+, and 15+ is two rungs tighter.

38 of the 56 players have an anchor rung of 5+ or 10+. The pool's rung is tighter for every one of them (10+ for 23, 15+ for 14, 20+ for 1). **Action for a human, not for this brief:** check whether Kalshi lists Protected 5+ rungs for 15-point scorers and whether the pool builder drops them. If it does not list them, points have no anchors and the points budget in R7 is the whole rule.

### 5.2 Today's receipts, linted before any result [M]

Stage S2 on the 28 receipts ($80.88):

| Ticket group | Tickets | Points legs each | Classes | Product of points asks | Same at measured shortfall | Lint |
|---|---:|---|---|---|---|---|
| `D27_PROT_A` 50x–500x | 4 | 1 | 1 non-anchor | 0.86 | 0.78 | non-anchor |
| `D27_PROT_A_1000X` | 1 | 7 | 2 support, 5 thin | 0.364 | 0.180 | over budget |
| `D27_PROT_B` 50x–250x | 3 | 3–4 | 1 support, 2–3 thin | 0.69–0.75 | 0.47–0.56 | over budget |
| `D27_PROT_B` 500x, 1000x | 2 | 8, 7 | 1–2 support, 6 thin | 0.371, 0.422 | 0.168, 0.212 | over budget |
| `D27_PROT_C90` 50x–250x | 3 | 1–2 | support / thin | 0.88–0.93 | 0.73–0.85 | non-anchor |
| `D27_PROT_C90` 500x, 1000x | 2 | 8, 7 | 2 support, 5–6 thin | 0.596, 0.588 | 0.284, 0.305 | over budget |
| `D27_PM_PROT` 50x–1000x | 5 | 2–5 | 0–1 support, 2–4 thin | 0.73–0.86 | 0.46–0.71 | 4 over budget |
| `D27_NBA_YES90` 100x–1000x | 4 | 5 | 1 support, 4 thin | 0.734 | 0.462 | over budget |
| `D27_NBA_NO90` 100x–1000x | 4 | 3–8, all NO side | ceilings | | | NO side |

Lint counts: non-anchor points legs on 24 tickets; over the budget of two on 16; a points leg sharing a game with a spread, moneyline or total leg on 23; a same-player stack on 10; NO-side points legs on 4. No duplicate players, missing asks or unparsed tickers.

Wave exposure (36 distinct points legs):

| Leg | Tickets | Dollars | Share of $80.88 |
|---|---:|---:|---:|
| Brunson 15+ | 16 | $48.05 | 59.4% |
| Harden 10+ | 13 | $35.58 | 44.0% |
| Randle 10+ | 11 | $34.47 | 42.6% |
| George 10+ | 8 | $24.16 | 29.9% |
| Coward 10+ | 8 | $23.25 | 28.7% |

Five legs exceed the 25% wave cap. If Brunson finishes under 15, $48.05 of stake is dead on that leg alone; the class rate puts that at 13.5%, the ask at 7%, and `floor_q` at 6%.

### 5.3 Rung switch [M]

Brunson's ladder under the rules: anchor rung 5+ (cushion 5.3), `STRONG` rung 10+ (2.65), pool rung 15+ (1.76). If 5+ is capped or unlisted, the rule does not step to 10+ or 15+. It moves to another player's anchor. On the box panel the step from an anchor to the next rung costs 7.5 points of hit rate, and two steps cost more.

### 5.4 Post-mortem of Dec 26 [M]

Six Protected points legs missed (§3.6). All six were `THIN` (cushions 1.25 to 1.71). Under R7 a 500x ticket could have held at most two of that slate's 41 Protected points legs (35 `THIN`, 6 `SUPPORT`, no anchor). The six `SUPPORT` legs went 6 of 6; the `THIN` legs went 29 of 35.

### 5.5 Dabble (illustrative lines, not quotes)

A 26-point scorer with usage 0.33: More 16.5 is rung 17, cushion 1.53, eligible (91.5% class). More 22.5 is cushion 1.13, not eligible (58%). A 9-point bench scorer with usage 0.15: More 4.5 is cushion 1.8 but low usage (75.3% class), not eligible; Less 18.5 is 2.1× the mean at low usage (92.5%), not eligible. The rule has no Less line for a low-usage player: the 98.0% rate at 2.5–3× is an all-usage figure and the low-usage rate there was not measured.

### 5.6 A four-ticket ladder in dollars [P]

Wave of $10.00: $2.50 on each of 100x, 250x, 500x, 1000x. Under the caps, a given player's points leg may sit on one ticket ($2.50, 25%). The 100x ticket takes points anchors only; with none in the pool it takes no points leg. The 250x may take one non-anchor points leg, the 500x and 1000x two each, all on different players: five points legs across the wave, five players, no leg on more than $2.50. Today's wave put one leg on $48.05 of $80.88; scaled to this ladder that is $5.94 of $10.00 on one player's 15+.

---

## 6. Prototype

### 6.1 Stages

| Stage | Input | Output | Ran |
|---|---|---|---|
| S1 `s1_leg_rules.jq` | CLA-237 shadow feed (`cla237.nba10.v1`) + one pool file | One row per points leg, schema `cla332.nba10.legrules.v1` | Yes, on the real 11:57 AM pool |
| S2 `s2_ticket_lint.jq` | Same feed + receipt files | Ticket rows, wave exposure, lint counts, schema `cla332.nba10.ticketlint.v1` | Yes, on the 28 receipts |
| Python port | — | — | **Not written.** Time ran out; §6.2 is the specification and the fixed `.jq` files plus `tests/expected_*_fixed.*` are the reference to port against |

S1 dispatches on keys: rows with `schema_version` are feed rows, the object with `legs` is the pool. S2 treats every object with `tag` as a ticket.

### 6.2 Pseudocode

```
BAND_RATE = [(4.0, .991), (3.0, .972), (2.5, .960), (2.0, .904),
             (1.75, .865), (1.5, .805), (1.25, .734), (1.0, .581)]

def leg_rule(leg, feed):                       # one pool leg
    tok = parse(leg.ticker)                    # SERIES-GAME-TEAM+PLAYER+JERSEY-RUNG
    if tok is None: return veto("TICKER_UNPARSED")
    row = feed.get(tok.team + tok.player)      # ambiguous token -> veto
    f = row.player if row and row.status == "OK" else None
    yes, prot = leg.side.lower() == "yes", "PROT" in tok.series
    if f:
        ratio = min(1, row.prod.projected_minutes / f.mean_min_l20)   # 1 if no projection
        xpts  = min(f.mean_pts_l20 * ratio, row.prod.pts_mean or inf)
        cushion = xpts / tok.rung if xpts > 0 else None
    klass = NONE if cushion is None else (
            CEILING if not yes else
            ANCHOR if cushion >= 3 else STRONG if cushion >= 2.5 else
            SUPPORT if cushion >= 2 else THIN)
    q   = band_rate(cushion) if yes else None
    mid = (leg.ask + leg.bid) / 2 if both quotes else None
    vetoes = [NO_PLAYER_CEILING if not yes, YES_NOT_PROT if yes and not prot,
              NOT_PREGAME, AMBIGUOUS_PLAYER_TOKEN | NO_SHADOW_ROW | STATUS_x | NO_CUSHION,
              THIN_CUSHION, CUSHION_UNDER_2P5,
              STRONG_UNQUALIFIED if klass == STRONG and (usage < .24 or pf36 >= 4),
              EMPTY_BOOK if bid is None or bid < .30, INJURY_TAG]
    flags  = [STALE_STATE, WIDE_QUOTE if ask - bid > .05,
              MINUTES_BELOW_WINDOW if projected - window <= -5,
              PROD_MEAN_BELOW_WINDOW if prod_mean < .85 * window_mean,
              PROT_UNDER_96, PRICE_BELOW_CLASS if q - mid >= .04,
              ASK_ABOVE_CLASS_RATE, FT_STINGY_OPP, FOUL_PRONE,
              STRONG_HI_USAGE_CANDIDATE]       # fixed variant only
    decision = VETO if vetoes else REVIEW if flags & REVIEW_SET else INCLUDE
    return row(klass, q, vetoes, flags, decision, p_book=mid,
               eff=ln(1/ask)/ln(1/q), anchor_rung=5*floor(xpts/15),
               promoted=False, action="NONE", stake_change_usd=0)

def ticket_lint(ticket, feed):                 # one receipt
    pts = [leg_rule-style class for leg in ticket.legs if series starts KXNBAPTS]
    yes = [l for l in pts if l.yes and l.ask is not None]
    emp = [max(l.ask - .083, .01) if l.klass != ANCHOR and l.prot and l.ask < .96
           else l.ask for l in yes]
    return counts by class, prod(asks), prod(emp), expected misses,
           eff = sum(ln(1/ask)) / sum(ln(1/emp)),
           dup players (game + token), same-player stacks, script-linked games,
           lint codes [PTS_NO_SIDE, PTS_YES_NOT_PROT, PTS_NON_ANCHOR,
                       PTS_OVER_BUDGET (> 2 non-anchor YES), PTS_DUP_PLAYER,
                       PTS_STACKED_PLAYER, PTS_SCRIPT_LINKED, PTS_ASK_MISSING,
                       PTS_TICKER_UNPARSED]
```

REVIEW_SET = stale state, wide quote, minutes below window, production mean below window, price below class (and the `STRONG` candidate flag in the fixed variant).

### 6.3 Shadow-output schema: `cla332.nba10.legrules.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `mode` | string | `cla332.nba10.legrules.v1`, `shadow` |
| `ticker`, `series`, `side`, `protected` | string, string, string, bool | Leg identity |
| `game_key`, `team`, `player`, `player_token`, `player_id` | string | Join keys (token = team + ticker player key) |
| `rung` | int | Points threshold |
| `ask`, `bid`, `mid` | number or null | Side quotes at pool time |
| `prod_model_p` | number or null | Production model probability, carried for comparison |
| `tip_utc`, `injury_status`, `pool_generated_pt` | string | Timing guard fields |
| `features` | object or null | `mean_pts_l20`, `mean_min_l20`, `prod_projected_minutes`, `prod_pts_mean`, `minutes_ratio`, `xpts`, `cushion`, `usage_twin`, `ft_dep`, `pf36`, `start_share_l5`, `opp_ft_allow_idx`, `ft_pts_shift`, `asof_last_game_date`, `team_games_missing` |
| `anchor_rung`, `strong_rung` | int or null | Tightest rung with cushion 3+ / 2.5+ |
| `klass` | string | `ANCHOR`, `STRONG`, `SUPPORT`, `THIN`, `CEILING`, `NONE` |
| `class_rate` | number or null | Box-panel band rate; gate only |
| `usage_tier`, `opp_band` | string or null | `HI` / `MID` / `LO`; `stingy` / `neutral` / `soft` |
| `vetoes`, `flags` | string arrays | §4.1 |
| `decision` | string | `VETO`, `REVIEW`, `INCLUDE` |
| `p_book` | number or null | The mid. The only probability a consumer may use |
| `class_rate_is_gate_only` | bool | Always true |
| `eff` | number or null | ln(1/ask) ÷ ln(1/class_rate) |
| `promoted`, `action`, `stake_change_usd` | false, `NONE`, 0 | Shadow guarantees |

`cla332.nba10.ticketlint.v1` (one object per run): `n_tickets`, `total_stake_usd`, `tickets[]` (`tag`, `stake`, `target`, `n_legs`, `pts_legs`, `anchor`, `strong`, `support`, `thin`, `none`, `no_side`, `not_prot`, `ask_missing`, `under96`, `pts_ask_product`, `pts_emp_product`, `exp_miss_ask`, `exp_miss_emp`, `pts_eff`, `dup_player`, `stacked_players`, `script_linked_games`, `lint[]`), `exposure[]` (`ticker`, `tickets`, `usd`, `share`), `lint_counts[]`.

### 6.4 Review of the stage programs

A packaging fork saved every program as a one-line `.jq` file, built fixtures and wrote repaired variants of both stages. I then checked its work from the main thread.

**Reproducibility [M].** Each saved program was re-run from its file body and the output compared byte for byte with the file the report's numbers came from. All 14 are identical: `p_cells`, `a1`, `a2`, `a4`, `b1`, `b2`, `c1`, `d1`, `e1`, `e2`, `e3`, `h1`, S1 and S2. `b3.jq` and `f1.jq` were saved by the main thread from the commands as run and were not re-run.

**Fixtures.** `tests/fixture_shadow.jsonl`, `tests/fixture_pool.json` (real pool legs plus constructed cases tagged `fixture_case`) and `tests/fixture_tickets.json` (three receipt-layout tickets: `FIX_BREAKS_ALL`, `FIX_CLEAN_ANCHORS`, `FIX_EDGE`). S1 on the fixtures gives 35 rows: 5 `INCLUDE`, 4 `REVIEW`, 26 `VETO`.

**What the fixed variants change (as-run against fixed, on the fixtures) [M].**

| # | Stage | As run | Fixed | Effect on real data |
|---|---|---|---|---|
| D1 | S1 | A `STRONG` leg with usage 0.24+ and `pf36` under 4 has no veto and can be `INCLUDE` | Gets the flag `STRONG_HI_USAGE_CANDIDATE`, which forces `REVIEW` (design change, §1.3) | None: no `STRONG` leg in the pool |
| D2 | S1 | A leg with a null `side` is treated as NO side (`CEILING`, `NO_PLAYER_CEILING`) | Veto `SIDE_UNKNOWN`, class `NONE` | None: every pool leg has a side |
| D3 | S2 | The budget count subtracts NO-side legs that were never in it, so a ticket mixing YES non-anchor and NO-side points legs can escape `PTS_OVER_BUDGET` | Counts YES non-anchor legs directly (`non_anchor_yes`) | None: no real ticket mixes the two sides (16 tickets over budget either way) |
| D4 | S2 | Classes legs by cushion only; a points anchor that S1 would veto (injury tag, empty book, not pre-game, off the Protected series) counts as a clean anchor | New field `vetoed_anchor_candidates` and lint `PTS_VETOED_ANCHOR` | None: 0 on all 28 receipts |
| D5 | S2 | A spread, moneyline or total leg without a `game_key` field is not matched to the points leg's game | Game taken from the ticker when the field is missing | None: 23 script-linked tickets either way |

**Found by reading only, never exercised (each would abort or mislabel the as-run stage; none occurs in today's inputs).** D6: a feed row with status `OK` and a null window mean aborts the run. D7: a feed row with a null team or player key aborts the run. D8: S1 input with no pool object aborts. D9: status `OK` with a null player block is labelled `STATUS_OK` where `NO_FEATURES` is meant. D10: S2 divides by zero on a leg with an ask of 0. D11: a non-string ticker, series or side aborts the run. Whether the fixed variants cover D6–D11 was not tested; treat them as open until a fixture exists for each.

**Fixed stages on the real inputs [M].** The fixed S1 output on the 11:57 AM pool is byte-identical to the as-run output. The fixed S2 output on the 28 receipts has the same value in every field the as-run output has (ticket rows, exposure table, lint counts, total stake) plus four added fields (`ambiguous`, `non_anchor_yes`, `side_unknown`, `vetoed_anchor_candidates`). Every number in §5.1 and §5.2 stands under either variant.

**Known and left open.** (1) S1 takes the injury tag from the pool leg; an empty-string status is treated as a tag. (2) The token join drops the jersey number, so two players on one team with the same initial and surname are vetoed as ambiguous, not resolved. (3) `floor_q` is not computed inside S1; it is a report-side tie-break (§2) and belongs in the stage before any forward test of R9. (4) No Python port was written.

---

## 7. Promotion criteria

Fixed now, before any Dec 27 result is opened. The Dec 27 shadow file (`shadow_legrules_dec27_1157.jsonl`) and lint file are the sealed forecast for the first forward day. The standing rule applies to all of it: paper-test on single contracts first, count every version in the multiple-testing ledger, keep one untouched holdout, forward t-stat ≥ 3.0.

| Item | What would promote it | What would kill it |
|---|---|---|
| R1 cushion gate (points anchors) | First, existence: Protected points rungs at cushion 3+ with a bid of 30c or more on 10 or more slates. Then 150+ graded anchor legs on 10+ new dates with hit rate ≥ 96.5% and hit − mid not below −1.5 points | Fewer than 20 such legs listed in 10 slates (nothing to gate), or hit rate under 95% on 150 |
| R3 / R7 Protected points budget | 150+ new graded Protected points legs under 96c on 8+ new dates with hit − ask ≤ −4 points and date-clustered t ≤ −3.0 | Shortfall inside ±2 points on that sample: drop the budget to a concentration cap only |
| R6 script rule | 100+ graded tickets holding a points floor with an opposing 15+ alt-spread YES: joint hit rate below the product of asks by 3+ points, t ≥ 3.0 | Fewer than 100 such tickets in 30 days (rule is moot) or no gap |
| R9 tie-break / R10 Dabble usage rule | 300+ graded legs at cushion 1.5–2 (Kalshi `THIN`/`SUPPORT` or Dabble More): `HI` minus `LO` usage hit rate ≥ +8 points, t ≥ 3.0, with hit − mid not worse for `HI` on the Kalshi legs | Difference under +3 points |
| Candidate: `STRONG` with usage 0.24+ and `pf36` under 4 | 100+ new box cells: hit ≥ 97.5% and at least 3 points above the other `STRONG` cells, t ≥ 3.0 | Any forward block of 50 under 94% |
| Opponent free-throw band, foul flag, `ft_dep` | Unchanged from CLA-147 §11 [C]; nothing in this brief moves them | |

Promotion of any row needs Blaine's explicit yes. Until then every output is print-only with `stake_change_usd` 0.

---

## 8. Limits and what was not verified

- **One partial season.** 220 games, 35 dates. Cell rates near 98% rest on 17 misses among 948 floors.
- **Box rates are not market edges.** On every real-leg sample the quote beats the class as a probability. The class is useful as a gate because the legs it rejects are the ones that miss most, not because it prices better.
- **The Protected points shortfall rests on five dates**, one of which supplies 61 of 132 legs. The z of −3.2 uses five clusters. It is the reason for a budget, not proof of a mispricing.
- **Whether Kalshi lists anchor-grade Protected points rungs was not checked.** The pool keeps one rung per player; no market read was made from this runner.
- **The live `xpts` uses the lower of the window mean and the production mean**, while the class rates were measured on the window mean alone. The gate is therefore stricter live than in the backtest; the size of that difference was not measured.
- **Stale state.** 49 of today's 56 legs carry a stale feature row: `data/raw/nba_v2/summary/` stops before Dec 26, so one to three recent games are missing for most teams [C]. Backfilling comes before any forward test.
- **The box panel excludes games a player missed** and has no injury-report information. Minutes shortfalls inside a game are in; scratches are not.
- **`floor_q` was fitted on the whole panel**, and its test on real legs (§3.4, §3.5) overlaps those dates. It lost to the ask anyway.
- **CTG itself was not a backtest input.** The vendor file is one Dec 26 snapshot with no recorded garbage-time setting [C]; full-season sums inflate these coefficients 1.8–2× [C]. The twin stands in for it.
- **Dabble rule is box-only.** No graded Dabble sample of useful size exists for points [C].
- **No Python port exists.** The jq stages are the only executable form. Six abort paths in the as-run stages were found by reading and never exercised (§6.4).
- **The class-rate Brier uses a placeholder.** Legs with cushion under 1 (1 Protected leg, 24 plain legs) were given a class rate of 0.45, which was not measured. It moves the class-rate Brier slightly in an unknown direction and does not touch the ask or mid figures.
- **Other sports.** The free-throw topic has an NCAAB cousin (catalog NCAAB-01); NCAAB legs are excluded from live tickets and nothing here applies to it.

---

## 9. Files

All under `research/claude_architect/reports/CLA-332_scripts/`.

| File | Content |
|---|---|
| `pts_cells.jsonl` | 6,549 rung cells with cushion, z, usage, `ft_dep`, iD, `pf36`, role, outcome |
| `a1_cushion_bands.json`, `a2_splits.json`, `a4_rule_cells.json` | §3.1–3.3 tables |
| `e1_joint_model.json`, `e2_walkforward_arms.json`, `e3_floor_q_coef.json` | §3.3 joint model, walk-forward arms, `floor_q` coefficients |
| `b1_real_legs.json`, `b2_class_rate_vs_ask.json`, `b3_floor_q_vs_ask.json` | §3.4–3.5 |
| `h1_fwd_dec26.json` | §3.6 |
| `c1_independence.json`, `d1_game_script.json` | §3.7–3.9 |
| `f1_ceilings.json` | §3.10 |
| `shadow_legrules_dec27_1157.jsonl` | S1 on the real pool: 56 rows (sealed forecast) |
| `d27_ticket_lint.json` | S2 on the 28 receipts |
| `s1_leg_rules.jq`, `s2_ticket_lint.jq`, fixed variants, `tests/`, `README_stages.md` | Stage programs, fixtures, expected outputs, defect notes (§6.4) |
| `p_cells.jq`, `a1.jq` … `h1.jq`, `b3.jq`, `f1.jq` | One-line bodies of every analysis program (paste between single quotes; `jq -f` is refused here) |
