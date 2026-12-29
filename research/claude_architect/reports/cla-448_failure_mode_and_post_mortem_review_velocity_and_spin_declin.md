# CLA-448: Failure-Mode and Post-Mortem Review: Velocity and Spin Decline (MLB-05)

**Worker:** Claude Architect, Worker 4. **Written:** 2026-12-27, 22:31–23:15 PT.
**Status:** research and shadow only. Nothing here is promoted. No bets, RFQs, production edits, daemon actions or commits were made.
**Scope:** MLB only. Velocity and spin decline is a pitcher-metric topic, and none of the other five core sports has a counterpart. No soccer, tennis or UFC was read.
**Catalog item:** `research/discovery/niche_micro_stats_catalog.md`, MLB-05. Earlier work on this topic: CLA-169 (validation), CLA-259 (prototype), CLA-307 (follow-through) and CLA-354 (leg rules). This report does not repeat their leg-level results. It adds the two pieces that were missing: a post-mortem of what we actually placed, and a **ticket-level** two-sided counterfactual.

---

## 0. Verdict in five lines

1. **Placed exposure is almost zero.** None of the 8,440 placed ticket-legs from December 1–25 is an MLB leg. There are no MLB Dabble legs on disk. The combo ledger holds exactly one MLB ticket: 2026-09-23, nine moneyline YES legs, 6 of 9 hit, lost. None of its 18 starters on the picked or opposing side was a velocity decliner. **The velocity rule would have rescued 0 of its 3 misses.** The older one-start flag would have removed a winner: Atlanta, with Chris Sale starting (10 strikeouts, 1 run).
2. **At the leg level the decliner gap is real but sits in the wrong place.** On 85–97c YES strikeout floors, decliners (`d3 <= -0.5 mph`) hit 86.6% against a 90.4c price (531 legs). Steady starters hit 89.4% against 90.3c (2,125 legs). This matches CLA-354.
3. **At the ticket level the veto does nothing.** In date-paired replays of placer-style tickets (one leg per pitcher, ranked by mid, the "switch player" rule), the veto changes winning tickets by -6 to +3 out of 121–182 dates in every configuration. A random placebo veto of the same size moves them as much (up to +10). The effect also flips sign between the halves of the season. Removed legs hit 88.6% and their replacements 91.7% in the deepest YES configuration (254 swaps, z 1.2): the veto lost in March–June (z -0.8) and won in July–September (z 2.0).
4. **Mechanism:** a ranked ticket fills from the top of the price ladder. That is the 92–97c zone, where the decliner gap is absent (CLA-354: 90–95c decliners +0.0 points against ask). Each vetoed leg is also replaced by the next-cheaper leg, which costs about the same as the gap is worth.
5. **Side finding, and the largest effect in this review:** deep tickets of MLB strikeout **NO ceilings** miss badly against the product of mids. With 8 legs: 95 won where 117.0 were expected (176 dates, z -3.53, ticket Brier 0.2603 against 0.2484 for a constant). YES-floor tickets are calibrated (z +0.16, +0.58, -0.42 at 3, 5 and 8 legs). This supports the standing "no player NO ceiling traps" rule for MLB. It has nothing to do with velocity: the gainer veto does not repair it.

**Fixes I recommend, in order:** (F1) do not add any velocity veto or demotion to ticket construction; (F2) keep MLB strikeout NO ceilings off multi-leg tickets (already the standing order), and in any shadow build cap them at 3 per ticket; (F3) give MLB legs a real pre-bet snapshot (starter IDs, `d3`, ask, mid), because the only placed MLB ticket has no stake, P&L, ask or model field; (F4) keep CLA-307's continuous leg tilt (gate P6) as a shadow ranking input only; (F5) price YES-floor strikeout tickets with the product of mids, which this replay shows is calibrated. The details are in section 9.

---

## 1. Data, definitions and leakage controls

| Source | Rows | Window | Use |
|---|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` | 8,440 placed ticket-legs | 2026-12-01 to 12-25 | MLB exposure check: 0 MLB legs (NBA 5,016, NHL 1,829, CBB 1,173, NFL 422) |
| `data/real_kalshi_combos.jsonl` | 2,284 rows | all | One MLB ticket (`KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46`) |
| `data/real_bets/` | 568 files | Dec 2026 labels | No MLB ticket file |
| `CLA-259_scripts/legs259.jsonl` | 28,034 real Kalshi strikeout quotes | 2026-03-25 to 09-27 | Graded leg universe for the counterfactual |
| `CLA-259_scripts/ev.jsonl`, `starts_slim.jsonl` | 19,174 starts | 2023–2026 | Starter velocity features for the placed-ticket check |
| `CLA-448_scripts/cand_legs.jsonl` (built here) | 10,767 candidate legs (YES 3,562, NO 7,205) | 182 dates | Ticket replay |

**Feature (unchanged from CLA-259/354, frozen):** `d3` = mean pooled four-seam and sinker release speed over the pitcher's last three starts, minus the mean of the eight starts before those (mph). It is built only from starts before the game date. Classes: `MISS` (null), `DN` (`<= -0.5`), `FLAT` (`-0.5 < d3 < 0.5`), `UP` (`>= 0.5`). The -0.5 threshold was set from 2023–2025 outcome floors (CLA-307, z -2.8). That data predates every 2026 quote, so the 2026 replay is forward for the threshold. **Spin:** no per-start spin exists on disk; only one pitch-level day has spin (CLA-169). "Spin decline" therefore cannot be tested, and every result here is about velocity.

**Candidate leg:** a YES floor if `0.85 <= ask <= 0.97` (price = ask, probability = mid); a NO ceiling if `0.85 <= 1 - bid <= 0.97` (price = 1 - bid, probability = 1 - mid). The 97c cap mirrors the existing 98c veto.

**Ticket construction (placer-like, switch-player compliant):** for each date, apply the policy filter. Keep one leg per pitcher: the highest-probability leg he has left. Never step down to a tighter rung of a vetoed pitcher; drop him and move to the next pitcher. Rank by mid, highest first, and take N legs. Same-game starters are allowed, since CLA-354 measured their floors as independent (correlation 0.02). A date enters a comparison only if every policy can fill N legs, so all comparisons are paired by date.

**Leakage:** quotes are the stored Kalshi quote rows CLA-256 built for 2026, joined to as-of features. No result from 2026-12-27 onward was read; the newest MLB row is 2026-09-27. The quote extract has no ticker field, so `*PROT` status cannot be checked. The YES floors here stand in for protected floors; they are not verified `*PROT` markets.

---

## 2. Post-mortem of placed MLB tickets

### 2.1 Exposure

| Ledger | MLB legs | Note |
|---|---|---|
| Placed Kalshi ticket-legs, Dec 1–25 (`legs_all.jsonl`) | 0 | MLB was out of season |
| Combo ledger (`real_kalshi_combos.jsonl`) | 9, on 1 ticket | 2026-09-23, backfilled from Kalshi public history on 2026-12-08 |
| Dabble graded legs | 0 | No MLB Dabble slip on disk |
| MLB player props on any placed ticket | 0 | Every MLB strikeout result below comes from quotes we did **not** bet |

There is no placed MLB player-prop failure to attribute to velocity. The post-mortem below covers the one placed ticket. The counterfactual in section 4 covers the quotes we could have bet.

### 2.2 The 2026-09-23 nine-leg moneyline ticket

The ledger row has `n_legs_with_model_fields: 0`, `stake: null`, `pnl: null`, `placement_sources: []` and `legs_from: kalshi_public_historical`. So no pre-bet snapshot, ask or model probability exists for it: an auditing gap (see F3). I joined the picked teams to the starters by MLB team id.

| Leg (pick) | Result | Picked-side starter, `d3` (class) | Opposing starter, `d3` (class) | Would the velocity rule touch it? |
|---|---|---|---|---|
| MIL at PHI (MIL) | hit | Logan Henderson +0.34 (FLAT) | Aaron Nola -0.30 (FLAT) | no |
| TB at NYY (NYY) | hit | Gerrit Cole -0.08 (FLAT) | Mason Englert null (MISS) | no |
| CLE at BOS (BOS) | hit | Sonny Gray -0.18 (FLAT) | Foster Griffin +0.22 (FLAT) | no |
| CIN at ATL (ATL) | hit | Chris Sale -0.35 (FLAT; one-start change -1.58, CLA-259 flag `VELO_DOWN`) | Andrew Abbott +0.05 (FLAT) | `d3` rule no; **old one-start flag yes, which would have passed a winner** (Sale: 10 K, 17 outs, 1 run) |
| MIA at CHC (CHC) | **miss** | Kevin Gausman -0.24 (FLAT) | Ryan Gusto -0.13 (FLAT) | no |
| AZ at COL (AZ) | hit | Merrill Kelly +0.64 (UP) | Mason Adams null (MISS) | no |
| LAA at ATH (LAA) | **miss** | Walbert Ureña +0.20 (FLAT; 5 runs in 12 outs) | Jeffrey Springs +0.04 (FLAT) | no |
| HOU at SEA (SEA) | hit | George Kirby +0.41 (FLAT) | Ethan Pecko null (MISS) | no |
| SD at LAD (LAD) | **miss** | Yoshinobu Yamamoto +0.40 (FLAT; 4 runs in 18 outs) | Robbie Ray +0.26 (FLAT) | no |

**Two-sided counterfactual:** with the frozen `d3` rule, 0 misses are removed and 0 winners passed. With CLA-259's one-start flag, 0 misses are removed and 1 winner passed. The ticket missed 3 legs, so no single-leg fix could have saved it. The three DN starters that day (Prielipp -0.87, Liberatore -0.61, Lugo -0.91) were all in games not on the ticket. Two of the three misses were on starters gaining velocity. This fits CLA-354's finding that starter velocity class does not move moneyline results against the close (slope z -1.5, wrong sign, 2023–2025).

**Failure mode of this ticket:** nine moneyline legs on one slate is a leg-count problem, not a velocity problem. No asks were recorded, so I cannot tell how many legs were favourites or what probability the ticket carried. It also does not follow the standing construction, which anchors with high-conviction legs and adds only vetted boosters.

---

## 3. Leg-level baseline on the candidate pool (context)

| Side, class | Legs | Hit | Mean price | Mean mid | Hit minus price |
|---|---|---|---|---|---|
| YES, DN | 531 | 86.63% | 90.43c | 89.36c | **-3.80** |
| YES, MISS | 355 | 88.17% | 90.04c | 88.88c | -1.87 |
| YES, FLAT | 2,125 | 89.36% | 90.25c | 89.18c | -0.89 |
| YES, UP | 551 | 91.29% | 90.40c | 89.23c | +0.89 |
| NO, DN | 1,063 | 92.10% | 91.84c | 90.92c | +0.26 |
| NO, MISS | 929 | 89.56% | 91.79c | 90.76c | -2.23 |
| NO, FLAT | 4,102 | 90.25% | 91.72c | 90.86c | -1.47 |
| NO, UP | 1,111 | 88.48% | 91.71c | 90.78c | **-3.23** |

These match CLA-354's real-quote table (YES DN 86.6%, -3.8 against ask, on the same 531 legs). The class pattern is monotone in the expected direction on both sides. CLA-354 showed that it is concentrated at 85–90c (DN -7.2 points, 226 legs) and absent at 90–95c (DN +0.0, 238 legs). That band split decides everything that follows.

---

## 4. Ticket-level two-sided counterfactual (main result)

### 4.1 YES strikeout floors, 85–97c, ranked by mid

"Removed" means legs on the base ticket that the policy took out. "Added" means the replacement legs (the next pitcher down the ranking). "Base-only" and "policy-only" count dates where only one of the two tickets won.

| N legs | Dates | Base won | Veto won (`veloyes`) | Placebo won | Removed: hit / n | Added: hit / n | Base-only / policy-only |
|---|---|---|---|---|---|---|---|
| 3 | 162 | 133 (82.1%) | 134 | 134 | 101 / 111 (91.0%) | 102 / 111 (91.9%) | 6 / 7 |
| 5 | 154 | 109 (70.8%) | 109 | 110 | 164 / 180 (91.1%) | 165 / 180 (91.7%) | 11 / 11 |
| 8 | 138 | 71 (51.4%) | 72 | 69 | 225 / 254 (88.6%) | 233 / 254 (91.7%) | 9 / 10 |
| 10 | 121 | 55 (45.5%) | 52 | 56 | 251 / 278 (90.3%) | 255 / 278 (91.7%) | 8 / 5 |

**By half season (`veloyes`, YES pool):**

| N | Half | Dates | Base won | Veto won | Removed hit | Added hit | Base-only / policy-only |
|---|---|---|---|---|---|---|---|
| 3 | Mar–Jun | 79 | 69 | 67 | 54/58 (93.1%) | 52/58 (89.7%) | 5 / 3 |
| 3 | Jul–Sep | 83 | 64 | 67 | 47/53 (88.7%) | 50/53 (94.3%) | 1 / 4 |
| 5 | Mar–Jun | 72 | 54 | 51 | 74/78 (94.9%) | 70/78 (89.7%) | 5 / 2 |
| 5 | Jul–Sep | 82 | 55 | 58 | 90/102 (88.2%) | 95/102 (93.1%) | 6 / 9 |
| 8 | Mar–Jun | 61 | 33 | 30 | 98/104 (94.2%) | 95/104 (91.3%) | 6 / 3 |
| 8 | Jul–Sep | 77 | 38 | 42 | 127/150 (84.7%) | 138/150 (92.0%) | 3 / 7 |

The veto costs tickets in the first half and helps in the second, at every ticket length. For the 8-leg swap the leg-level differences are -2.9 points (z -0.8) and +7.3 points (z 2.0). Pooled, the gain is +3.2 points (z 1.2) on 254 swaps, which is worth about one extra winning ticket per 138 dates. Neither half is significant, and the sign flips, so I read this as noise around a small effect.

### 4.2 YES floors restricted to 85–92c (where the leg gap lives)

| Config | Dates | Base won | `veloyes` (drops DN and MISS) | `veloyesm` (drops DN only) | Placebo | Removed hit (`veloyes`) | Added hit (`veloyes`) | Base-only / policy-only (`veloyes`) |
|---|---|---|---|---|---|---|---|---|
| YES 85–92c, N=3 | 155 | 116 | 117 | 119 | 120 | 94/107 (87.9%) | 96/107 (89.7%) | 7 / 8 |
| YES 85–92c, N=5 | 148 | 91 | **85** | 88 | 91 | 153/171 (89.5%) | 148/171 (86.5%) | 13 / 7 |
| Mix 85–92c, N=5 | 178 | 103 | 104 | 107 | 107 | 71/81 (87.7%) | 70/81 (86.4%) | 5 / 6 |

Even inside the band where decliners hit 7 points under ask, the veto does not reliably add winning tickets. With 5 legs it lost 6 tickets (exact two-sided McNemar on 13 against 7, p about 0.26). The replacement leg is cheaper and lower-probability: the base ticket's mean product of mids is 0.594 against 0.580 after the veto. That drop of 1.4 points of ticket probability uses up most of what removing a decliner is worth.

### 4.3 NO ceilings and the gainer veto (`velono`)

| N | Dates | Base won | `velono` won | Placebo won | Removed hit | Added hit | Base-only / policy-only |
|---|---|---|---|---|---|---|---|
| 3 | 182 | 157 | 156 | 158 | 87/93 (93.5%) | 87/93 (93.5%) | 6 / 5 |
| 5 | 179 | 133 | **128** | 136 | 130/138 (94.2%) | 122/138 (88.4%) | 11 / 6 |
| 8 | 172 | 92 | 92 | 102 | 183/197 (92.9%) | 183/197 (92.9%) | 10 / 10 |

CLA-259's velocity-gainer NO-ceiling tag (gainer NO ceilings 3.2 points under price at leg level) **does not survive ticket construction**. The gainer NO legs that reach a ranked ticket are the safest ones, and they hit 92.9–94.2%. Their replacements come from the same weak NO class. With 8 legs the placebo "beats" the base by 10 tickets (19 against 9 discordant, p about 0.09). That gives the noise floor for any veto of this size: about ±10 tickets in 170 dates.

### 4.4 Summary of the counterfactual

| Question | Answer |
|---|---|
| Missed legs the velocity rule would remove from ranked tickets | 6–12% of removed legs were misses; their replacements missed at 6–14% |
| Winners it would pass | 88–94% of removed legs were winners |
| Net change in winning tickets, 14 configurations (YES 3/5/8/10, NO 3/5/8, mix 3/5/8, three 85–92c bands, 16-leg proxy) | -6 to +3; placebo -2 to +10 |
| Seasons where it helps | Jul–Sep only; Mar–Jun the sign reverses |
| Verdict | **No ticket-level fix.** Leg-level gap real at 85–90c, not reachable by ranked tickets |

---

## 5. Why a real leg gap does not become ticket gain

1. **Rank position.** A ticket ranked by mid takes the top N pitchers of the day. With 3–8 legs, those are mostly 92–97c legs (mean leg price 93.3–94.5c, section 7). CLA-354 found the decliner gap absent at 90–95c (+0.0 points, 238 legs) and noisy at 95c+ (-6.1 points, 67 legs, SE 3.8). The 85–90c cell, where the gap is large, is rarely reached.
2. **Replacement cost.** "Switch player" swaps the vetoed leg for the next pitcher down, who is cheaper. On adjacent ranks the step is about 0.5–1.5c. The veto pays only if `true_p(vetoed) < true_p(replacement)`. With a 3.8-point class gap, a 1c step and a hit-rate SE of 2–3 points per cell, the expected gain per swap is about +2 points. That is about 0.02 tickets per swap, below what 180 dates can detect (about ±10 tickets of noise).
3. **Small swap counts.** The rule touches 0.7 to 2.3 legs per ticket. At N = 8 and 254 swaps, a true +3-point leg gain is about 8 legs, or about 4 tickets. The placebo moves tickets by up to 10.
4. **No dose-response** (CLA-354: down 1.0 mph or more is less bad than down 0.5–1.0) and a **sign flip by half** (section 4.1). Both point to a small, unstable class effect rather than a mechanism a ticket can use.

---

## 6. Other ticket components named in the brief

| Component | Velocity relevance | Evidence | Verdict |
|---|---|---|---|
| Protected star floors (`*PROT` YES) | Star decliners (strikeout rate 27%+) are the worst real-quote cell: 82.5% at a 90.7c ask, 114 legs (CLA-354). That cell is 85–92c, not top-ranked. | CLA-354 res_p6; section 4.2 | Shadow tag only. No `*PROT` ticker on these quotes, so not testable as protected markets |
| Right-tail breakouts (YES 2–25c) | Gainers +1.7 to +2.7 points against cost, decliners -3.3 (CLA-354, about 1,200 legs per class, z about 1–2.4) | CLA-354 res_p4 `tail_yes` | Ranking tilt candidate (CLA-259 gate P1); not a ticket rule |
| Independent tail-total / spread boosters | Starter velocity class does not move totals, tail totals, or moneyline against close (2023–2025) | CLA-354 res_p3; placed 2026-09-23 ticket | **No booster filter from velocity** |
| Dabble 16-leg accuracy | Proxy: 16-leg strikeout-only slips, mix pool 85–97c, mid as probability (Dabble prices not available for MLB) | `res_tickets_bands.jsonl` | Base: all 16 hit 46/132, mean 15.05 legs hit, 15+ on 101 slips. `veloyes`: 49, 15.04, 99. `velono`: 46, 15.07, 102. Null |
| Combo multiplier efficiency | See section 7 | | Null for velocity; NO ceilings inefficient |
| Pre-bet / post-mortem auditing | The only placed MLB ticket has no snapshot | Section 2.2 | **F3** |

Dabble note: these proxy slips are all-MLB and NO-heavy. Real Dabble slips are mixed-sport and must be exactly 16 legs. The proxy keeps 16 legs, but it can only show that the velocity rule moves a 16-leg slip by under 0.02 legs per slip.

---

## 7. Combo multiplier efficiency and ticket calibration (base tickets)

The return per $1 is computed at the product of leg asks. That is the fair-share proxy, not Kalshi's combo RFQ price, which carries its own markup (CLA-311, CLA-394). In dollars, -0.038 per $1 is -$0.19 on a $5 ticket.

| Pool | N | Dates | Won | Expected (sum of product of mids) | z | Ticket Brier (mid) | Brier (constant) | Leg hit minus mid | Mean leg price | Return per $1 |
|---|---|---|---|---|---|---|---|---|---|---|
| YES | 3 | 172 | 140 | 139.2 | +0.16 | 0.1481 | 0.1514 | +0.06 pt | 94.5c | -0.038 |
| YES | 5 | 166 | 117 | 113.5 | +0.58 | 0.2063 | 0.2080 | +0.61 pt | 93.9c | -0.036 |
| YES | 8 | 155 | 78 | 80.6 | -0.42 | 0.2514 | 0.2500 | -0.40 pt | 93.3c | -0.120 |
| NO | 3 | 182 | 157 | 159.4 | -0.54 | 0.1167 | 0.1185 | -0.43 pt | 96.5c | -0.042 |
| NO | 5 | 180 | 133 | 142.1 | -1.66 | 0.1947 | 0.1929 | -0.93 pt | 96.3c | -0.107 |
| NO | 8 | 176 | 95 | 117.0 | **-3.53** | 0.2603 | 0.2484 | **-1.83 pt** | 96.0c | **-0.251** |

(Section 4 tables differ slightly in date counts because they require every policy to fill N legs.)

- **YES strikeout floor tickets are calibrated against the product of mids** at 3, 5 and 8 legs. A "mid is the leg probability, legs are independent across pitchers" pricing rule holds for MLB strikeout floors, which supports F5.
- **NO ceiling tickets lose calibration as legs are added.** The per-leg shortfall of 1.8 points compounds to 22 missing winning tickets in 176 dates at 8 legs, and the return falls to -$1.26 per $5 ticket. This is the strongest finding in this review. It is not caused by velocity: dropping gainers does not change the result (92 against 92 in section 4.3).
- With the velocity veto, YES 8-leg tickets returned -0.053 per $1 against -0.109 for the base on 138 paired dates. The SE of a mean return on about 138 tickets at a 1.7x multiplier is about 0.07, so this is not a result.

---

## 8. Maya (red-team) checks

| Attack | Finding |
|---|---|
| Threshold fitted on the test year? | No. The -0.5 mph threshold and the class definitions came from 2023–2025 outcome floors (CLA-307), so 2026 quotes are forward for it. The policy family (`veloyes`, `veloyesm`, `velono`, `velo`) was set before the replay. The 85–92c band test was added after seeing section 4.1, and I count it in the ledger as such. |
| Placebo calibration | The placebo removes about 25% of legs by `(pitcher_id + day) mod 4`. It moved winning tickets by -2 to +10, which is larger than any velocity effect. Without it, the H2 "+4 tickets" would look like a result. |
| Survivorship in date pairing | Dates are dropped unless every policy fills N, so the deep configurations lose 10–30% of dates. Base-only calibration (section 7, which needs no pairing) gives the same picture. |
| Proxy price trap | Probabilities are mids, costs are asks, and the combo is priced at the product of asks. Real Kalshi combo fills are RFQ-priced (CLA-394 tick grid), so the return-per-$1 figures are proxies. Hit rates and calibration do not depend on this. |
| Correlation inside tickets | Same-game starters are allowed. CLA-354 measured their floor correlation at 0.02, and YES tickets are calibrated against independence, so no hidden correlation inflates the YES result. The NO shortfall could be partly a common-shock effect (slate-wide offence days). I did not test that. |
| Spin | No per-start spin exists, so the "spin decline" part of the brief cannot be tested. The report claims nothing about spin. |
| Sample | One season of quotes (182 dates) and one placed MLB ticket. Every ticket-level cell is under-powered for effects below about 6 tickets per 170 dates. |

---

## 9. Fixes (concrete, implementable)

**F1. Do not add velocity to ticket construction (kill at ticket level).**
Rule: `mlb_velo_ticket_veto = OFF`, with no demotion and no switch triggered by `d3`. Evidence: 14 paired configurations from -6 to +3 tickets, a placebo of the same size moving up to +10, and the sign flipping by half. Leg-level research (CLA-307 gate P6, CLA-354 G1–G5) stays open in shadow.

**F2. MLB strikeout NO ceilings: at most 3 per ticket in any shadow build; zero on live tickets (standing order).**
```
def mlb_k_no_ceiling_cap(ticket_legs):
    no_k = [l for l in ticket_legs if l.series == "KXMLBKS" and l.side == "no"]
    return len(no_k) <= 3          # shadow; live tickets keep the standing 0 (no NO ceiling traps)
```
Evidence: 8-leg NO tickets z -3.53, 5-leg z -1.66, 3-leg z -0.54 (section 7). Leg class: 85c+ NO ceilings 1.7 points under ask (CLA-307, 7,721 legs, z -3.8). The series name `KXMLBKS` is my assumption; confirm it against a live pool file before any implementation.

**F3. MLB pre-bet snapshot fields (audit fix).**
The 2026-09-23 ticket was rebuilt from Kalshi public history with no stake, P&L, ask, mid or model field. For any future MLB leg, the pre-bet snapshot must hold:

| Field | Type | Definition |
|---|---|---|
| `mlb_game_pk` | int | MLB Stats API game id |
| `sp_home_id`, `sp_away_id` | int | Probable starters at snapshot time |
| `sp_picked_id` | int or null | Starter of the side the leg depends on (moneyline/run line: picked team; strikeout/outs prop: the pitcher) |
| `sp_picked_d3`, `sp_opp_d3` | float or null | `d3` as defined in section 1, as of the snapshot date |
| `sp_picked_cls` | enum | `MISS`, `DN`, `FLAT`, `UP` |
| `sp_changed_after_snapshot` | bool | Filled at settlement: the actual starter differs from the snapshot |
| `leg_ask`, `leg_bid`, `leg_mid` | float | Quote at snapshot |

This lets the next MLB post-mortem attribute misses without a by-hand join through team ids.

**F4. Keep the CLA-307 continuous tilt as a shadow ranking input only.**
`logit(p_adj) = logit(mid) + 0.16 * d3`, applied only to legs priced 10–90c (gate P1) or 85c+ (gate P6). Section 5 shows that a ranked-ticket veto cannot capture a gap this size, so the tilt can matter only through ranking. Its ticket-level effect is to be scored by the shadow schema in section 10.

**F5. Price MLB YES strikeout-floor tickets with the product of mids.**
`p_ticket = prod(mid_i)` over one leg per pitcher. Evidence: calibrated at 3, 5 and 8 legs (z +0.16, +0.58, -0.42), with ticket Brier below the constant at 3 and 5 legs. No velocity haircut is needed on top.

---

## 10. Shadow-output schema `cla448.mlb05.ticket_cf.v1`

One row per (date, pool, N, policy). Produced by `CLA-448_scripts/cla448_ticket_counterfactual.py` (unexecuted prototype) or the jq passes in the scripts README.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla448.mlb05.ticket_cf.v1` |
| `date` | str | Slate date (ET game date) |
| `half` | str | `H1` before July 1, else `H2` |
| `pool` | str | `yes`, `no`, `mix` |
| `n_legs` | int | Ticket length |
| `policy` | str | `base`, `veloyes`, `veloyesm`, `velono`, `velo`, `placebo` |
| `legs[]` | list | `{p, g, side, rung, price, p_mid, d3, cls, hit}` |
| `p_ticket_mid` | float | Product of leg mids |
| `cost_product_ask` | float | Product of leg prices |
| `won` | bool | All legs hit (filled at settlement) |
| `base_won` | bool | The paired base ticket won |
| `removed_hits`, `added_hits` | list of bool | Outcomes of legs swapped against the base ticket |
| `ret_per_dollar` | float | `(won ? 1/cost : 0) - 1` |

Before 2027 outcomes exist, write rows with `won`, `hit` and `ret_per_dollar` null at build time, then fill them at settlement. Any row whose `date` is 2026-12-27 or later is holdout and must not be read for research until Blaine releases it. The next MLB slate is in March 2027.

---

## 11. Promotion criteria (2027 season, pre-registered)

Nothing in this report qualifies for promotion. For a ticket-level velocity rule to come back, every one of these must hold on 2027 shadow rows only:

| Gate | Requirement |
|---|---|
| T1, size | At least 120 paired dates and 300 removed legs in the YES pool at N = 5 |
| T2, leg swap | Added-leg hit minus removed-leg hit, clustered by date, t >= 3.0 |
| T3, ticket | Policy-only minus base-only discordant dates >= +8, with exact McNemar p <= 0.01 |
| T4, placebo | Policy beats the same-size placebo on T2 by t >= 2.0 |
| T5, stability | Same sign in both halves (H1, H2) |
| T6, calibration | Policy tickets: sum of `p_ticket_mid` within ±1.5 SD of wins |
| T7, sign-off | Blaine has seen the result and said yes; one untouched holdout month kept |

For F2 (NO ceiling cap) no promotion is needed: it restates the standing order. In shadow, NO-ceiling tickets at N >= 5 should keep their z <= -1.5 against the product of mids in 2027. If they do not, reopen.

**Kill rule:** if T2 has t < 1.0 after 150 paired 2027 dates, retire the ticket-level velocity question and record it in `hypothesis_families.jsonl` as dead.

---

## 12. Multiple-testing ledger entry

| Family | Versions tested here | Primary |
|---|---|---|
| MLB-05 ticket veto | `veloyes`, `veloyesm`, `velono`, `velo` (4 policies) x pools {yes, no, mix} x N {3, 5, 8} x halves {all, H1, H2} = 108 cells, plus 5 band and Dabble configurations x 4 policies = 20 cells; 5 placebo series as controls | YES pool, N = 5, `veloyes` (pre-registered here; null: 109 against 109) |
| MLB-05 NO-ceiling ticket calibration | 6 cells (2 pools x 3 N) | NO, N = 8 (z -3.53; still significant after Bonferroni over 6, and it confirms an existing order rather than proposing one) |
| Placed-ticket check | 1 ticket, 2 rule forms (`d3`, one-start flag) | descriptive |

Total tested versions added by CLA-448: **134** (128 velocity-policy cells + 6 calibration cells). Across about 128 velocity cells, no velocity cell clears the Bonferroni bar (|z| about 3.8).

---

## 13. Open questions (not run)

1. Is the NO-ceiling ticket shortfall a slate-wide common shock? Test: correlation of daily NO-ceiling residuals across pitchers, and the variance ratio of the summed daily residual against binomial (CLA-354 ran this for floors only).
2. With the CLA-307 tilt as the ranking key instead of the raw mid, does the ranked ticket differ? (This is F4 in shadow, scored with the section 10 schema.)
3. Spin: needs per-start spin by pitch type. Only one Statcast day is on disk, so this needs a new data pull, which is outside research-only scope tonight.

---

## Appendix A. Reproduction

All passes are listed in `CLA-448_scripts/README.md`. Outputs:

| File | Content |
|---|---|
| `CLA-448_scripts/cand_legs.jsonl` | 10,767 candidate legs (YES 3,562, NO 7,205), 182 dates |
| `CLA-448_scripts/res_tickets.jsonl` | 27 rows: pool x N x half, five policies each, with swap and discordance counts |
| `CLA-448_scripts/res_tickets_bands.jsonl` | 5 rows: 85–92c band, 16-leg Dabble-shaped proxy, 10-leg YES |
| `CLA-448_scripts/res_ticket_calibration.jsonl` | 6 rows: base-ticket calibration, Brier, return per $1 |
| `CLA-448_scripts/cla448_ticket_counterfactual.py` | Python port of the replay and the section 10 schema writer (never executed) |

Hand-computed statistics: two-proportion z for swaps, `(p_add - p_rm) / sqrt(p_rm(1-p_rm)/n + p_add(1-p_add)/n)`. For the 8-leg YES swap: (0.9173 - 0.8858) / 0.0264 = 1.19. Exact McNemar two-sided p from the binomial with p = 0.5 on the discordant count.

No SQLite database was opened. No game on or after 2026-12-27 was read. No secrets were printed.
