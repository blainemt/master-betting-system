# CLA-721: Leg-selection rules from CLA-692 "Source status this run" (pass 2)

*Claude Architect, Worker 3. Dec 28, 2026, Pacific time. Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, restarted no daemons, edited no production code, ran no git commands and opened no SQLite database. Every outcome used is from a game on or before Dec 26, 2026; the Dec 27+ holdout stays sealed. Python needed approval in this runner, so every number comes from inline `jq` over earlier briefs' saved extracts. Programs, goldens and outputs are in `CLA-721_scripts/` (README has the programs verbatim). Personas: Devon builds the rules (§3–§7), Maya red-teams them (§8), Sora logs the exploration note (§10).*

## Executive summary

CLA-692 found that the only source-status signal worth a probability-level change is quote shape. The ask overstates leg probability on wide books. The two-sided mid is calibrated, and one-sided books (bid < 30¢) are not 90% legs. CLA-692 recommended "floor and rank on the two-sided mid". This pass turns that into ticket-construction rules and tests four things CLA-692 did not:

1. **Rung-level multiplier efficiency.** At a fixed posted multiplier M, a ticket wins with probability M^(−κ), where κ = Σ ln p / Σ ln ask. κ = 1 is a fair ticket; every 0.1 above 1 cuts win odds at 100x by about 37%.
2. **Same-game and same-player dependence under mid pricing**, which sets the exposure caps.
3. **A walk-forward choice of width cap.**
4. **A Dabble 16 replay restricted to live-eligible sports.**

CLA-717, written earlier today from CLA-693, independently reached the same κ rule and the same one-leg-per-player and NHL-teammate caps on a different extract. §1.1 lists what is replication and what is new.

| Finding | Evidence (Dec 3–26 tracked legs unless stated) | Rule it supports |
|---|---|---|
| **Spread tax drives ticket odds.** At a calibrated mid, each leg costs about (width/2)/(1 − ask) in κ. A 2¢ book on a 97¢ leg costs as much as a 10¢ book on a 85¢ leg. | NBA/NHL props at mid ≥ 0.90: κ_real 1.11 at 1¢, 1.04 at 2¢, 1.28 at 3–4¢, 2.04 at 5–8¢. The mid stays calibrated in every bucket (hit − mid within ±1 pp, SE 0.6–1.9 pp). NCAAB boosters show the same pattern (§3.1). | Width ≤ 4¢ hard cap. **Spread-tax cap τ = ln(mid)/ln(ask) ≤ 1.25.** Rank by τ, then by mid. |
| **Ladder replay, 19 dates × 4 rungs** | κ_mid at 100x: U (ask-ranked, today) **1.56**; C (CLA-692 mid floor) **1.25**; D (C + width ≤ 4¢, τ-ranked) **1.08**; D85 (D with mid ≥ 0.85) **1.04**. Realized κ, date-paired: D85 − U −0.79 (SE 0.31, better on 14/19 dates); D − U −0.67 (SE 0.35); D − C −0.42 (SE 0.42). | Ticket-level veto: predicted κ ≤ 1.15 |
| What that means in dollars (product-of-asks pricing, $5 ticket) | Expected return at 100x: U $0.38, C $1.59, **D $3.49**, D85 $4.12. At 1000x: $0.17 / $1.02 / **$2.80** / $3.69. P(win) at 100x: 0.08% / 0.32% / **0.70%** / 0.82%. | D is the default (mid floor 0.90). D85 only if Blaine picks the 85% floor. |
| **Width cap, walk-forward** | The cap was chosen from {1, 2, 4, 8, none}¢ on earlier dates. 1¢ won on 12 of 12 test dates. Test κ: kept 0.986 vs all 1.039 vs dropped 1.096 (6,262 legs). | τ-ranking takes 1¢ books first without a hard 1¢ cap, which would halve volume |
| **Same player, different stat, correlates** | NBA NO-NO r 0.116 (SE 0.023), YES-YES r 0.204 (SE 0.045); both halves positive. Same player, same stat, NO-NO r 0.60. Double misses run 2.0–2.5× independence. | **One leg per player per ticket, across all stat series** |
| **Placed tickets confirm it** | 96 of 263 December tickets stacked a player (1,437 of 9,761 ticket-legs). Player-days with two or more misses on one ticket: **23 vs 6.9 expected** (*PROT: 14 vs 3.3). | Pre-bet lint `DUP_PLAYER` = BLOCK |
| **NHL teammates' points NOs correlate; NBA teammates don't** | NHL r 0.172 (SE 0.053; H1 0.20, H2 0.09). NBA teammates −0.003 (SE 0.005); opponents −0.007. | NHL points NO: at most 2 per team per ticket. No correlation cap needed for NBA cross-player legs. |
| **Dabble 16, NBA/NHL only** | Rank by mid vs by ask: 231 vs 229 of 240 (cap 3 per game), 200 vs 196 of 208 (cap 2). Mid caps of 0.97 and 0.99 tie. The per-game cap (2/3/4) costs nothing in accuracy. | Dabble: rank by mid, one per player, ≤ 3 per game, exactly 16 |

**What survives the multiple-testing correction** (104 looks this pass; Holm first step |z| > 3.5): the same-player dependence (t 4.6–5.2) and the placed double-miss excess (z ≈ 6.1, 8 dates). The spread-tax result is mostly a pricing identity, not a discovery. Given a calibrated mid, which CLA-692 and this pass both verify, the κ gain is arithmetic. Its realized leg-level check is directional only: tight (≤ 2¢) minus wide (≥ 3¢) hit − ask is +1.3 pp (t 1.31) at the 0.90 mid floor and +1.7 pp (t 1.93) at 0.85. It is null in H1 and +2.7 to +2.9 pp in H2. The ladder rule is therefore a **PROMOTE-CANDIDATE on the cost side and in SHADOW on the accuracy side.** The one-leg-per-player rule is a **PROMOTE-CANDIDATE**: it is an exposure rule that only removes legs and adds a switch-player step. Nothing here is live. All of it needs Blaine's yes.

---

## 1. What this pass adds to CLA-692 (and what it does not repeat)

| CLA-692 covered | CLA-721 adds |
|---|---|
| Gate walk-forward (G3 shape, G5 drift, model age, quote lead, quote count, G1 phase, G6 *PROT < 96¢) | Not re-run. Taken as given: leg p = two-sided mid at T_refresh, BLOCK one-sided, no drift block |
| 10-leg ln(hit/ask) gain from the mid floor | Rung-specific ticket builds at 100/250/500/1000x, with the κ framework and dollar expectations |
| Width buckets on asks 0.90–0.99, all sports pooled | Width × probability band (85–90, 90+) inside the *mid-floor* set, split by sport, side and half; multiplier efficiency per bucket |
| Dabble-style replay, NCAAB-heavy | Live-eligible (NBA/NHL) Dabble replay with per-game and per-player caps |
| No dependence work | Within-game pair correlations of mid residuals; a placed-ticket same-player audit |

### 1.1 Relation to CLA-717 (written earlier the same morning, from CLA-693)

I found CLA-717 only after the analysis was done. It reaches the same two structural conclusions independently, on a different extract (`e685`, tight 85–99.5¢ books):

- **Its κ** (ln(ask/p)/(−ln ask)) equals τ − 1 here. Its non-anchor veto "κ > 0.25" is the same line as K5's τ ≤ 1.25.
- **Its dependence cells** are close to these: NBA same player, other market +0.061 (pooled sides); NHL teammates +0.127 (z 3.2). Both lead to one leg per player and an NHL teammate cap.

Treat the agreement as replication, not two findings. Taken from CLA-717 and not re-derived here:
- the NCAAB total YES × NO "middle" veto (r −0.112);
- the Dec 28 08:10 pool supply problem: about 9x reachable at the 0.90 floor, 131 `*PROT` legs under 96¢, no player NO ceilings in the pool;
- its learned class-list anti-selection result.

New in CLA-721:
1. Policy-level ladder builds at each rung, with realized κ and dollar expectations (§4).
2. The width-cap walk-forward (§3.2).
3. The split of same-player dependence into same stat (r 0.60) and other stat, by side (YES-YES 0.20, NO-NO 0.12), with halves.
4. The **placed-ticket** same-player double-miss audit (23 vs 6.9 player-days), the first evidence on real tickets.
5. The NBA/NHL-only Dabble replay with per-player caps.

CLA-717's supply finding matters for §6. On the current pool, K1–K10 cannot reach 100x without player NO ceilings, and whether non-trap NO ceilings may supply multiplier is Blaine's call under the "no player NO ceiling traps" order.

## 2. Data, decision time and definitions

- **Tracked legs:** `CLA-692_scripts/a692.jsonl`, 32,356 legs, Dec 3–26. The decision time is the last pre-tip quote (`a1`, `b1`), the closest analogue of the placer's T_refresh. Classes are NBA props (PTS, REB, AST, 3PT; YES floors and NO ceilings), NHL points (mostly NO), and NCAAB totals, spreads and moneylines. All are standard series; the tracker has no `*PROT` quote path (CLA-685).
- **Live-eligible proxy:** NBA and NHL player props, 11,859 legs at an ask of 0.80–0.99. NCAAB is excluded from live tickets by standing order and appears only as research evidence for boosters (§3.1).
- **Placed tickets:** `CLA-641_scripts/tl_lead.jsonl`, 263 tickets and 9,761 ticket-legs, Dec 1–25, mean 37 legs per ticket.

**Feature definitions** (all knowable at T_refresh):

| Feature | Definition |
|---|---|
| `mid` | (ask + bid)/2 on the leg's side at T_refresh; `leg_p = mid` |
| `one_sided` | bid < 0.30 → BLOCK |
| `width_c` | round(100 · (ask − bid)) |
| `tau` (spread tax) | ln(mid)/ln(ask), ≥ 1. The share of the leg's log-price that buys real probability is 1/τ. For small spreads, τ − 1 ≈ (width/2)/(1 − ask). |
| `player_key` | ticker token 3 (team code + player + jersey, e.g. `CHIBHIELD8`). It is shared across PTS/REB/AST/3PT. |
| `team_key` | game + the 3-letter team code from the game token that prefixes `player_key` |
| ticket `κ` | Σ ln(mid_i)/Σ ln(ask_i); P(win) = M_A^(−κ), where M_A = 1/Π ask |
| `κ_real` (evaluation only) | L · ln(realized hit rate)/Σ ln(ask) |

**Why κ.** For a ticket at multiplier M built from calibrated legs, P(win) = Π p_i = exp(κ · ln(1/M)) = M^(−κ). Return per dollar = M^(1−κ). κ is independent of leg count, so it compares a 31-leg ticket with a 133-leg ticket at the same rung. That matters because rungs are reached with very different leg counts (§4).

## 3. Leg-level results

### 3.1 Calibration and spread tax by width, inside the mid-floor set (`q1_width_kappa.jsonl`, `q7`, `q8`)

NBA/NHL props, two-sided, ask ≤ 0.99. Hit − mid has a game-clustered SE.

| Mid band | Width | n (games) | hit | mid | ask | hit − mid (SE) | hit − ask | κ_real (H1 / H2) | Brier (mid) |
|---|---|---|---|---|---|---|---|---|---|
| 0.85–0.90 | 1¢ | 1,976 (217) | 0.887 | 0.876 | 0.881 | +0.011 (0.007) | +0.006 | 0.95 (0.93 / 0.96) | — |
| 0.85–0.90 | 2¢ | 1,038 (194) | 0.883 | 0.872 | 0.882 | +0.012 (0.010) | +0.002 | 0.98 (0.99 / 0.98) | — |
| 0.85–0.90 | 3–4¢ | 546 (142) | 0.875 | 0.874 | 0.891 | +0.001 (0.014) | −0.015 | 1.15 (1.05 / 1.22) | — |
| 0.85–0.90 | 5–8¢ | 108 (46) | 0.880 | 0.875 | 0.903 | +0.005 (0.035) | −0.024 | 1.26 | — |
| 0.90+ | 1¢ | 1,910 (199) | 0.926 | 0.928 | 0.933 | −0.002 (0.006) | −0.007 | 1.11 (1.24 / 1.00) | — |
| 0.90+ | 2¢ | 1,466 (206) | 0.939 | 0.931 | 0.941 | +0.008 (0.006) | −0.002 | 1.04 (1.37 / 0.79) | — |
| 0.90+ | 3–4¢ | 772 (164) | 0.939 | 0.936 | 0.952 | +0.004 (0.009) | −0.013 | 1.28 (1.27 / 1.28) | — |
| 0.90+ | 5–8¢ | 140 (59) | 0.929 | 0.936 | 0.964 | −0.007 (0.019) | −0.036 | 2.04 (0.75 / 2.51) | — |
| 0.90+ | 9¢+ | 14 (9) | 0.857 | 0.919 | 0.974 | −0.062 (0.085) | −0.116 | 5.76 | — |

Shadow-action Brier scores for the same population (`shadow_cla721_dec03_26.jsonl`):

| Action | n (games) | hit | mid | ask | Brier mid / ask | κ_real |
|---|---|---|---|---|---|---|
| ELIGIBLE | 2,298 (223) | 0.931 | 0.924 | 0.932 | 0.0644 / 0.0643 | **1.01** |
| DROP_TAU (τ > 1.25) | 1,084 (166) | 0.947 | 0.951 | 0.964 | 0.0496 / 0.0499 | **1.49** |
| DROP_WIDE (> 4¢) | 154 (61) | 0.922 | 0.934 | 0.965 | 0.0713 / 0.0730 | 2.29 |
| BLOCK_ONESIDED | 111 (25) | **0.369** | 0.508 | 0.938 | 0.2427 / 0.5493 | — |
| YES_STANDARD_SERIES_LIVE_BLOCK | 766 (117) | 0.919 | 0.921 | 0.928 | 0.0744 / 0.0745 | 1.13 |

ELIGIBLE reliability by mid (2¢ bins): 0.908 → 0.927 (n 982), 0.928 → 0.925 (798), 0.946 → 0.948 (424), 0.965 → 0.947 (94). ELIGIBLE by half: H1 0.915 vs mid 0.923 (−0.8 pp, n 1,116); H2 0.946 vs mid 0.925 (+2.1 pp, n 1,182).

**Reading.**
- The mid is calibrated at every width (CLA-692's result, now inside the floor set).
- What changes with width is cost. DROP_TAU legs are *more accurate* (hit 0.947) but buy less ticket probability per unit of price: κ 1.49 vs 1.01.
- This is the trade the brief asks about. Leg hit probability and ticket hit probability at a fixed rung are different objectives. For a combo, the second one wins.
- For Dabble, where the payout is fixed per slip, only leg accuracy matters, so the τ rule does not apply (§5).

**Boosters (NCAAB totals/spreads, research only, `q7`):**
- Mid ≥ 0.90 totals are calibrated at every width (hit − mid −0.6 to +0.4 pp, SE 1.4–2.4 pp).
- κ_real is 1.20 / 1.21 at ≤ 2¢, 1.35 / 1.36 at 3–4¢, and 1.79 / 2.01 at 5¢+ (NO / YES).
- Spreads: 1.09 / 1.43 / 3.29.

This replicates the prop pattern on a different market. NHL/NFL/MLB tail totals have no tracker quote path, so the booster rule there is by analogy only.

**NO ceilings by sport (`q8`).**
- NBA 85–90 at ≤ 2¢: κ 0.98 (H1 0.99, H2 0.97; n 1,640, 117 games).
- NHL 85–90 at ≤ 2¢: κ 0.94 (n 475).
- NHL 85–90 at ≥ 3¢: hit 0.789 vs mid 0.878 (−8.8 pp, SE 4.5, n 76, 37 games). This is the only cell where a wide book's mid is visibly optimistic. It is small, but it supports a hard width cap on NHL points.

### 3.2 Width-cap walk-forward (`q4_width_cap_wf.json`)

On each test date from Dec 10, the cap in {1, 2, 4, 8, none}¢ with the lowest training κ_real (n ≥ 200) was adopted:

| Test set (12 dates) | n | hit | mid | ask | κ |
|---|---|---|---|---|---|
| Adopted cap (1¢ on 12/12 dates) | 2,986 | 0.909 | 0.903 | 0.908 | **0.986** |
| All (no cap) | 6,262 | 0.912 | 0.905 | 0.915 | 1.039 |
| Dropped by cap | 3,276 | 0.915 | 0.908 | 0.922 | 1.096 |

A hard 1¢ cap halves the pool, and the ladder replay shows pool size binds (§4). τ-ranking gets the same ordering without throwing legs away: it takes 1¢ books first and moves to 2–4¢ books only when needed.

### 3.3 Dependence: which legs may share a ticket (`q2*`)

Within-game pairs of mid-floor (≥ 0.85) NBA/NHL props, with a pooled correlation of residuals y − mid and game-clustered SE:

| Relation | Side | Sport | Pairs (games) | r (SE) | H1 / H2 r | Double-miss ratio vs independence |
|---|---|---|---|---|---|---|
| Same player, same stat (nested rungs) | NO-NO | NBA | 428 (109) | **0.604 (0.131)** | 0.76 / 0.48 | 8.6× |
| Same player, other stat | NO-NO | NBA | 5,916 (117) | **0.116 (0.023)** | 0.12 / 0.11 | 2.0× |
| Same player, other stat | YES-YES | NBA | 1,314 (117) | **0.204 (0.045)** | 0.12 / 0.26 | 2.5× |
| Teammates | NO-NO | NHL | 2,047 (84) | **0.172 (0.053)** | 0.20 / 0.09 | 3.0× / 1.5× |
| Teammates | NO-NO | NBA | 45,104 (117) | −0.003 (0.005) | — | 0.95× |
| Teammates | YES-YES | NBA | 7,023 (117) | 0.002 (0.013) | — | 0.81× |
| Opponents | NO-NO | NBA | 50,411 (117) | −0.007 (0.005) | — | 0.82× |
| Opponents | YES-YES | NBA | 8,677 (117) | −0.005 (0.012) | — | 0.74× |

(Double-miss ratios under 1 for cross-player pairs reflect mids slightly under realized hit rates, not negative dependence; the correlation column is the clean measure.)

**Placed-ticket audit** (`q6*`, Dec 1–25):
- 96 of 263 tickets stacked at least one player; the mean was 2.4 stacked players per ticket and 5.5 stacked legs.
- Per ticket × player group, double misses were 38 observed vs 12.3 expected at the asks: NO-only 10 vs 3.6, YES-only 18 vs 4.8, mixed 10 vs 3.9.
- Deduplicated to player-days, so that waves reusing a stack count once: **23 vs 6.9**. On *PROT: 14 vs 3.3. Stacks occurred on 8 dates.
- Only 5 of 258 losing tickets lost solely on stacked players. Dropping the stacks would rarely have flipped a ticket on 40-leg builds, the same ceiling CLA-685 found for leg gates. The rule's value is that it stops paying for correlated legs at independent prices.

**Mechanism.**
- A player's points, rebounds, assists and threes all scale with his minutes and usage. A blowout or foul trouble moves them together.
- An NHL goal credits up to three skaters on the scoring team, so teammates' points move together.
- NBA cross-player legs sit at zero, which matches CLA-348's "same-game NBA player legs independent vs mid".

## 4. Ladder rungs: ticket replay (`q3_ladder_replay_rows.jsonl`, `q3_ladder_summary.jsonl`, `q3b_ladder_paired.jsonl`)

**Build.** Per date, greedy over the live-eligible proxy, with one leg per player and NHL points NO ≤ 2 per team (identical constraints for every policy). Legs are added until Π ask ≤ 1/M. 19 dates have NBA/NHL props. Pools often run out before 100x under U and C because their top-ranked legs are 96–99¢. The "full" column counts dates that reached the rung.

| Rung | Policy | Full / 19 | Mean legs | Leg hit / mid / ask | Mean width | One-sided legs | κ_mid | κ_real | Misses / expected | Tickets won |
|---|---|---|---|---|---|---|---|---|---|---|
| 100x | U: ask ≥ 0.90, rank by ask (as built today) | 8 | 82.6 | 0.937 / 0.938 / 0.958 | 4.0¢ | 28 | **1.56** | 1.54 | 99 / 97 | 0 |
| 100x | C: two-sided mid ≥ 0.90, rank by mid (CLA-692) | 8 | 80.2 | 0.950 / 0.948 / 0.958 | 2.0¢ | 0 | **1.25** | 1.20 | 76 / 79 | 1 |
| 100x | **D: C + width ≤ 4¢, rank by τ** | 12 | 49.4 | 0.922 / 0.916 / 0.922 | 1.2¢ | 0 | **1.08** | 1.00 | 73 / 79 | 2 |
| 100x | D85: D with mid ≥ 0.85 | 17 | 31.5 | 0.881 / 0.864 / 0.870 | 1.0¢ | 0 | **1.04** | 0.92 | 71 / 81 | 2 |
| 250x | U / C / D / D85 | 8 / 8 / 8 / 15 | 88 / 86 / 56 / 37 | — | — | — | 1.53 / 1.24 / 1.08 / 1.04 | 1.53 / 1.24 / 0.97 / 0.94 | — | 0 / 1 / 1 / 2 |
| 500x | U / C / D / D85 | 5 / 5 / 8 / 15 | 91 / 88 / 61 / 42 | — | — | — | 1.50 / 1.23 / 1.08 / 1.04 | 1.49 / 1.21 / 0.94 / 0.97 | — | 0 / 1 / 1 / 1 |
| 1000x | U / C / D / D85 | 5 / 5 / 8 / 15 | 93 / 91 / 65 / 47 | — | — | — | 1.49 / 1.23 / 1.08 / 1.04 | 1.47 / 1.18 / 0.94 / 0.97 | — | 0 / 1 / 1 / 1 |

(C85, a mid floor of 0.85 ranked by mid, builds the same tickets as C because mid-ranking never reaches the 85–90 band.)

**Date-paired differences in κ (19 dates, per-date SE):**

| Contrast | 100x κ_real Δ (SE), dates better | 100x κ_mid Δ (SE) | 1000x κ_real Δ (SE) |
|---|---|---|---|
| D85 − U | **−0.79 (0.31)**, 14/19 | −0.48 (0.10) | −0.70 (0.30) |
| D − U | −0.67 (0.35), 12/19 | −0.44 (0.10) | −0.65 (0.33) |
| C − U | −0.25 (0.17), 13/19 | −0.29 (0.09) | −0.23 (0.17) |
| D − C | −0.42 (0.42), 9/19 | −0.15 (0.02) | −0.42 (0.41) |
| D85 − D | −0.12 (0.14), 11/19 | −0.04 (0.003) | −0.05 (0.13) |

κ_mid is fixed by the prices at build time, so its tight SEs are arithmetic, not evidence. κ_real is the outcome test. It is directionally consistent and nominally significant only for D85 − U (t −2.6), which does not survive Holm.

**What κ means at each rung** (P(win) = M^(−κ) at product-of-asks pricing; $5 ticket):

Each cell uses that rung's measured κ_mid from the table above.

| Policy | 100x P(win), E[return] | 250x | 500x | 1000x |
|---|---|---|---|---|
| U (κ 1.49–1.56) | 0.076%, $0.38 | — | — | 0.0034%, $0.17 |
| C (κ 1.23–1.25) | 0.32%, $1.59 | 0.11%, $1.34 | 0.047%, $1.17 | 0.020%, $1.02 |
| **D (κ 1.08)** | **0.70%, $3.49** | 0.25%, $3.16 | 0.12%, $2.98 | 0.056%, $2.80 |
| D85 (κ 1.04) | 0.82%, $4.12 | 0.32%, $3.95 | 0.15%, $3.80 | 0.074%, $3.69 |
| fair (κ 1.00) | 1.00%, $5.00 | 0.40%, $5.00 | 0.20%, $5.00 | 0.10%, $5.00 |

These figures assume combo cost = product of leg asks. Real RFQ fills at 100x+ carry an extra markup (median ask-product/price ratio about 0.58 at 100x+ per CLA-311; CLA-080 measured about $0.0006 per contract). That multiplies every row by the same factor, so **the ranking of policies is unchanged.** Sanity check: CLA-685's December tickets returned $150.90 on $482.61, about $0.31 per $1. That sits between U ($0.08) and C ($0.32) at 100x before markup, as expected for tickets built mostly by ask with partial mid checks.

**Why fewer, cheaper legs win more at the same rung.** At a calibrated mid, a 1¢ book costs ln(ask/mid) ≈ 0.5¢/ask of log-price whatever the probability level. A 100x ticket of 0.91 legs needs about 50 legs; one of 0.865 legs needs about 31. The second pays the half-spread 19 fewer times. Expected misses are nearly identical (Σ(1 − p) ≈ 4.5–4.7 at 100x for every policy that reaches the rung), because ln(100) of probability has to be bought either way. The difference is purely in how much of the price is spread.

## 5. Dabble 16 (live-eligible proxy, `q5_dabble16_live_eligible.jsonl`)

NBA/NHL props only. One leg per player, NHL points NO ≤ 2 per team, per-game cap 2/3/4. Only slates where all three policies reach 16 legs are counted.

| Per-game cap | Slates | U: rank by ask (≤ 0.97) | C: rank by mid (≤ 0.97) | C99: rank by mid (≤ 0.99) | Perfect 16/16 (U / C / C99) | Slates ≤ 14 (U / C / C99) |
|---|---|---|---|---|---|---|
| 2 | 13 | 196 / 208 (expected 196.6) | **200** (199.8) | 199 (200.6) | 4 / 6 / 5 | 2 / 1 / 1 |
| 3 | 15 | 229 / 240 (227.0) | **231** (230.8) | 230 (231.8) | 6 / 7 / 7 | 2 / 1 / 2 |
| 4 | 17 | 261 / 272 (257.3) | **262** (261.4) | 261 (262.6) | 8 / 8 / 7 | 2 / 1 / 1 |

- U picked 4–5 one-sided legs per cap setting; C picked none.
- Realized hits match the mid sum within about 1 hit in every C row, so the mid is the right Dabble leg probability.
- The C − U gain is small (+1 to +4 hits) and not significant on its own. With CLA-692's all-sport replay (296 vs 288 of 304), it points the same way.
- Accuracy per pick is flat across caps 2/3/4 (0.962 / 0.963 / 0.963), so a per-game cap costs nothing.
- Dabble lines differ from Kalshi lines, so this is a ranking proxy, not a Dabble backtest.

## 6. The rules (Devon): `cla721.leg_rules.v1`

Every rule applies at T_refresh, after CLA-692's v2 row (leg p = two-sided mid; one-sided BLOCK; no drift block). Standing orders still override: Protected Picks on every ticket, `*PROT` on every YES player prop, no NCAAB on live tickets, Core 6 sports only, Dabble exactly 16.

### 6.1 Kalshi protected combos (100x / 250x / 500x / 1000x)

| # | Rule | Threshold | Type | Evidence |
|---|---|---|---|---|
| K1 | Probability floor on the **mid**, not the ask | mid ≥ Blaine's floor (default 0.90) | BLOCK | CLA-692 §3–4; §3.1 |
| K2 | One-sided book | bid < 0.30 | BLOCK | 111 legs at a 0.938 ask hit 0.369 |
| K3 | *PROT YES anchors | `*PROT` series only. Ask ≥ 0.96, otherwise FLAG and switch player (G6). Width ≤ 2¢. Rank anchors by τ. | BLOCK / FLAG | CLA-692 §3.5 (46/46 at 96¢+). τ is not capped for anchors because accuracy is the brief's priority, but the width cap keeps their tax below about 1.35. |
| K4 | Width cap for NO ceilings and boosters | width ≤ 4¢ (NHL points: ≤ 2¢) | BLOCK | §3.1; NHL 85–90 at 3¢+ −8.8 pp |
| K5 | Spread-tax cap for NO ceilings and boosters | τ ≤ 1.25 | BLOCK | §3.1: DROP_TAU κ 1.49 vs ELIGIBLE 1.01 |
| K6 | Ranking within the floor | τ ascending, then mid descending | ORDER | §3.2, §4 |
| K7 | One leg per player per ticket, across all stat series | `player_key` unique | BLOCK (switch player) | §3.3: r 0.12–0.60; placed 23 vs 6.9 |
| K8 | When a player's safest rung is at its exposure cap | Move to the next player in τ order. Never take a tighter rung of the same player. | ORDER | standing order; K7 enforces it mechanically |
| K9 | NHL points NO per team | ≤ 2 per `team_key` | BLOCK | §3.3: r 0.17 |
| K10 | Ticket-level κ veto | predicted κ = Σ ln mid / Σ ln ask ≤ 1.15 | BLOCK ticket, rebuild | §4: U tickets 1.49–1.56 |
| K11 | Boosters (extreme tail totals) | Same K1/K4/K5. Existing goalie/xG/referee filters stay. Cross-game legs are independent at the mid (CLA-087). | — | NCAAB analogue §3.1; other sports untested |
| K12 | Phase | Pregame only (`min_to_start ≤ 2` → BLOCK) | compliance | CLA-649/692 G1 |

The live mix is anchors (K3) plus NO ceilings and boosters (K4–K5) up to the target M. YES floors from standard series are research-only.

Expected leg counts under D: about 49 legs at 100x, 56 at 250x, 61 at 500x and 65 at 1000x (§4). Live tickets with 96¢+ `*PROT` anchors will need more legs per unit of multiplier, because each anchor buys only ln(1/0.97) ≈ 0.03 of log-price.

### 6.2 Dabble 16-leg slips

| # | Rule | Threshold |
|---|---|---|
| B1 | Leg probability = two-sided mid; BLOCK one-sided | bid ≥ 0.30 |
| B2 | Rank by mid descending (no τ: Dabble's payout does not depend on Kalshi spreads) | mid ≤ 0.97 cap optional (0.97 and 0.99 tie) |
| B3 | One leg per player; NHL points NO ≤ 2 per team; ≤ 3 legs per game | — |
| B4 | Exactly 16 legs. A dropped leg is **replaced** by the next-ranked eligible leg, never removed. | — |
| B5 | No NCAAB; on NHL slates wait for the goalie/injury report (~2:30 PM PT) before finalizing | standing order |

### 6.3 Pre-bet and post-mortem audit fields

**Pre-bet** (`cla721.ticket_audit.v1`, one row per ticket):
- `target_mult`, `n_legs`, `mult_by_asks`, `p_win_mid` = Π mid, `kappa`, `expected_misses` = Σ(1 − mid)
- `dup_players` (must be 0), `nhl_team_max` (≤ 2), `max_width_c`, `max_tau_nonanchor`
- `n_onesided` (must be 0), `n_prot_lt96` (must be 0), `veto`

**Post-mortem** (per settled ticket):
- realized misses vs `expected_misses`, with misses split into same-player, wide (> 2¢), anchor and booster
- `kappa_real` over a rolling 20 tickets
- calibration of ELIGIBLE legs: hit − mid by 2¢ bin, with an alert if any bin with n ≥ 100 is off by more than 3 pp

## 7. Worked examples

### 7.1 Leg decisions (illustrative quotes, default floor 0.90)

| Leg | Ask / bid | Mid | Width | τ | Decision |
|---|---|---|---|---|---|
| NBA PTS NO ceiling, player A | 0.91 / 0.90 | 0.905 | 1¢ | 1.058 | ELIGIBLE, top of ranking |
| NBA REB NO ceiling, player B | 0.93 / 0.91 | 0.920 | 2¢ | 1.149 | ELIGIBLE |
| NBA AST NO ceiling, player C | 0.97 / 0.93 | 0.950 | 4¢ | 1.684 | **DROP_TAU**. A 95% leg, but it costs 1.7× its probability in multiplier. Take another player. |
| NBA 3PT NO ceiling, player D | 0.96 / 0.20 | — | — | — | **BLOCK_ONESIDED** (one-sided books hit 37–52%) |
| NBA PTS NO ceiling, player E | 0.92 / 0.86 | 0.890 | 6¢ | — | **DROP_MID_BELOW_FLOOR**. The ask passes 0.90; the mid does not. |
| `*PROT` PTS YES, player F | 0.97 / 0.96 | 0.965 | 1¢ | 1.17 | ELIGIBLE anchor |
| `*PROT` REB YES, player G | 0.94 / 0.93 | 0.935 | 1¢ | — | **FLAG_PROT_UNDER_96**. Switch to another player's 96¢+ protected floor, never a tighter rung of G. |
| Player A, REB NO ceiling (second stat) | 0.92 / 0.91 | 0.915 | 1¢ | 1.07 | **BLOCK DUP_PLAYER** (r 0.12 with A's PTS NO) |
| NHL points NO, third skater on the same team | 0.91 / 0.90 | 0.905 | 1¢ | 1.06 | **BLOCK NHL_TEAM_CAP** |

### 7.2 One slate, 100x rung (Dec 16, 2026, replayed; NBA/NHL props)

| Policy | Legs | Mult (asks) | Π mid | κ_mid | P(win) | E[return] on $5 | Realized misses |
|---|---|---|---|---|---|---|---|
| U (by ask) | 133 | 101x | e^−6.40 = 0.17% | 1.39 | 0.17% | $0.84 | 6 |
| C (by mid) | 131 | 100x | e^−6.04 = 0.24% | 1.31 | 0.24% | $1.19 | 5 |
| **D (τ, floor 0.90)** | 51 | 104x | e^−4.93 = 0.72% | 1.06 | 0.72% | **$3.77** | 3 |
| D85 (τ, floor 0.85) | 31 | 104x | e^−4.82 = 0.81% | 1.04 | 0.81% | $4.19 | **0, the ticket wins** |

On Dec 10 the U build needed 140 legs at a mean width of 6.9¢. Its Π mid was e^−10.66 (0.002%) for a 105x ticket, a near-certain loss before any game started. D's 49-leg build won that day (0 misses; expected 4.6).

### 7.3 Dabble (cap 3, Dec 3–26 proxy)

Ranking by mid instead of ask swapped 4–5 one-sided legs per setting for two-sided legs. Over 15 slates it moved the total from 229 to 231 of 240, and the slates with ≤ 14 hits from 2 to 1. The slip stays at exactly 16 legs; each swap is a replacement.

## 8. Red team (Maya)

1. **"The κ gain is circular."** Partly true. κ_mid uses the same quotes that select the legs. That is deliberate: it is the cost you can see at T_refresh. The empirical assumption is that the mid is calibrated for the legs τ-ranking favours, which are 1¢ books in the 0.85–0.92 range. Measured: hit − mid +1.1 pp (SE 0.7) and −0.2 pp (SE 0.6) for 1¢ books in those bands. The out-of-sample leg test (tight − wide hit − ask, t 1.3–1.9; H1 null) does **not** reach t ≥ 3. So the cost side is a PROMOTE-CANDIDATE and the accuracy side stays in SHADOW.
2. **RFQ makers might price off the mid, not the ask.** If so, the width tax disappears. Evidence: GB-145's best maker prices at the product of displayed asks × 1.002 (CLA-076), and real sub-25x fills sit at the ask product (CLA-311). Nobody has measured whether the 100x+ markup depends on leg widths. Proposed paper check (no RFQs from research workers): compare posted price / ask product with mean leg width on existing `real_kalshi_combos.jsonl` fills.
3. **Small n at the ticket level.** There are 19 dates and one ticket per policy per date, and the rungs are nested builds on the same pool. Realized wins are 0–2 per cell and mean nothing alone. Only D85 − U at 100x is nominally significant (t −2.6), and it fails Holm.
4. **Standard series ≠ `*PROT`.** The tracker has no `*PROT` quotes. YES floors in the replay are standard series, which live tickets cannot use. The live anchor class (96¢+ `*PROT`) has 46 placed legs and no tracked width. Its κ is unmeasured, and anchors at 96–97¢ are inherently expensive in κ unless 1¢ wide. K3's width ≤ 2¢ is a judgment call.
5. **D85 lowers leg accuracy by about 4–5 pp.** The brief ranks true leg hit probability first. D85 wins on ticket probability per multiplier (+17% at 100x vs D), not leg accuracy. It is offered only as the 85% floor option.
6. **Placed audit clustering.** The double-miss excess comes from 8 dates and 239 player-days. Waves reuse the same stacks; deduplicating by player-day leaves 23 vs 6.9, which is still large. A blowout day could produce several same-player double misses at once, and that is exactly the risk K7 removes.
7. **NHL teammate cap rests on 84 games.** H2 is weaker (r 0.09, SE 0.08). It is mechanistically motivated but statistically a near-miss (t 3.25, below the Holm bar of 3.5). It stays a cap, not a probability adjustment.
8. **Multiple testing.** 104 looks were logged in `multiple_testing_ledger.jsonl`. Variants not tried: other τ caps (1.15, 1.35), a per-sport τ, width cap by sport, or a joint optimization of floor and τ. Using any of them later counts as new looks.

## 9. Promotion criteria and verdicts

| Item | Verdict | Before live use |
|---|---|---|
| K7 one leg per player (all stats) + K8 switch-player | **PROMOTE-CANDIDATE** (t 4.6–5.2 on tracked legs; placed 23 vs 6.9; survives Holm) | Blaine's yes. It is an exposure rule that only removes legs. Shadow lint on the next 3 slates' dry-runs: `dup_players = 0` on every ticket. |
| K5/K6 τ cap and ranking + K10 ticket κ veto | **PROMOTE-CANDIDATE on cost; SHADOW on accuracy** | (a) Blaine's yes. (b) Paper slates on single contracts. (c) Forward test once the holdout opens: ELIGIBLE (τ ≤ 1.25) minus DROP_TAU leg hit − ask, game-clustered, t ≥ 3.0. At the observed +1.3–1.7 pp gap and SE 0.9–1.0 pp over 8k legs, that needs about 25–30k forward legs. (d) Ticket κ_real over ≥ 30 forward dry-run tickets at or below 1.15. |
| K4 width caps (4¢; NHL 2¢) | SHADOW | Same as K5; NHL 2¢ needs ≥ 200 forward NHL legs at 3¢+ |
| K9 NHL teammate cap | SHADOW (near-miss t 3.25) | ≥ 150 forward NHL games; r with a lower 95% bound > 0 |
| Dabble B1–B4 | Keep rank-by-mid (CLA-692 C); caps are free | Forward: 10 Dabble slips with leg mid logged; realized hits within ±1.5 pp of Σ mid |
| D85 floor | Option for Blaine, not a recommendation | His choice of probability floor |

The holdout stays sealed. Nothing here touches live code, pools or tickets.

## 10. Exploration note (Sora)

- **Testable:** κ explains why big-rung tickets lose even with calibrated legs. Any ticket at 100x has about 4.6 expected misses whatever its legs, so ticket win rates are bounded near 1% and the only lever is spread paid. A joint optimizer that maximizes Σ ln mid subject to Σ ln ask = −ln M is a knapsack. Greedy τ order is its exact solution when legs are independent and divisible, so the next step is integer effects and caps, not new signals.
- **Testable (for Maya):** does the RFQ markup at 100x+ scale with Σ(ask − mid)? If makers already charge for width, K5 is double-counted; if they charge flat, K5 is the whole edge. This is a paper check on existing fills.
- **Dead end:** a hard 1¢ cap. It wins on κ per leg but halves the pool, so rungs fail to fill.
- **Inverse side:** the NO + YES same-player pairs correlate negatively (r −0.04 to −0.10), which makes them hedges. On a parlay that is wasted multiplier, not safety: both must hit.

## 11. Limitations

- These are tracked standard-series legs, not `*PROT`, and NBA/NHL only for live-eligible work. NFL, NCAAF and MLB have no tracker quote path in these extracts. The NCAAB booster evidence is research-only.
- The decision time is the tracker's last pre-tip quote, not the placer's actual T_refresh.
- Ticket replays use product-of-asks pricing. The RFQ markup is applied only as a uniform factor.
- 19 replay dates; rungs nested; no live forward test.
- Dabble lines differ from Kalshi lines.

## 12. Files (`research/claude_architect/reports/CLA-721_scripts/`)

| File | What |
|---|---|
| `q1_width_kappa.jsonl` | width × band × set × half calibration and κ (§3.1) |
| `q2_pair_dependence.json`, `q2b_pair_corr_clustered.jsonl`, `q2c_pair_corr_halves.jsonl` | pair dependence (§3.3) |
| `q3_ladder_replay_rows.jsonl`, `q3_ladder_summary.jsonl`, `q3b_ladder_paired.jsonl` | ladder replay (§4) |
| `q4_width_cap_wf.json` | width-cap walk-forward (§3.2) |
| `q5_dabble16_live_eligible.jsonl` | Dabble replay (§5) |
| `q6_placed_same_player_audit.json`, `q6b_placed_double_miss.json`, `q6c_player_day_double_miss.json` | placed-ticket audit (§3.3) |
| `q7_ncaab_booster_width.jsonl`, `q8_no_ceil_band_width.jsonl`, `q9_tight_vs_wide_t.jsonl` | booster, NO-ceiling and leg-level tests |
| `shadow_cla721_dec03_26.jsonl` | `cla721.leg_select.v1` shadow rows (11,859 legs) |
| `cla721_leg_select.py` | unexecuted Python port: row function, ticket builder, audit row, Dabble 16 |
| `multiple_testing_ledger.jsonl` | 104 looks |
| `README.md` | jq programs verbatim with goldens |

**Shadow row schema** (`cla721.leg_select.v1`):
```json
{"schema":"cla721.leg_select.v1","leg":"KXNBAREB-26DEC16…-…:no","sport":"nba","cls":"NO_CEIL","game":"…","date":"2026-12-16",
 "player_key":"…","team_key":"<game>:<TEAM>","ask":0.91,"bid":0.90,"width_c":1,"one_sided":false,"mid":0.905,
 "leg_p":0.905,"floor":0.90,"tau":1.058,"rank_key":[1.058,-0.905],
 "caps":{"one_per_player":true,"nhl_pts_no_per_team":2},
 "action":"ELIGIBLE|BLOCK_ONESIDED|DROP_MID_BELOW_FLOOR|DROP_WIDE|DROP_TAU|YES_STANDARD_SERIES_LIVE_BLOCK|FLAG_PROT_UNDER_96_SWITCH_PLAYER","y":1}
```
