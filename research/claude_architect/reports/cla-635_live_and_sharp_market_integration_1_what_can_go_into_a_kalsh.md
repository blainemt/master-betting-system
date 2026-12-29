# CLA-635 — Live and sharp-market integration: "1. What can go into a Kalshi combo right now"

**Worker:** Claude Architect, Worker 2 · **Written:** 2026-12-28, 05:59–06:11 PT · **Status:** research and shadow spec only. No orders, no RFQs, no production edits, no SQLite, no daemons touched, no commit, no push.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB appears only as a research panel. It stays off live Kalshi tickets.
**Personas:** Devon (builder) wrote §2–§7. Maya (red team) wrote §9 and the verdict lines. Sora's notes are in §10.
**Holdout:** every graded number uses games before Dec 27, 2026. The only Dec 28 file read (`data/prewarm_pool/latest_pool.json`, 04:31 PT) holds quotes only, and no outcome was joined to it.
**Tooling:** `python3 -c` needed approval in this runner, so every pass is a one-line jq program. The programs are saved in `CLA-635_scripts/README.md`. The Python in §7.3 is a port that has **not been run**.
**Reference:** `research/discovery/all_sport_booster_universe.md` (GB-145). Siblings on the same row: CLA-171/215 (walk-forward), CLA-261/306 (prototype), CLA-356/405 (leg rules), CLA-450/486 (post-mortem), CLA-542/588 (cross-sport).

---

## 0. Bottom line

1. **Eligibility is a static access map. Live and sharp information changes *when* you price a leg, not *what* probability you give it.** On 29,674 graded tracker legs (NBA props, NCAAB game lines, NHL points; Dec 3–25), the Kalshi mid at T−60 min is calibrated in every steam bucket, both for moves with the earlier quote and against it. A walk-forward steam-momentum offset on top of the T−60 mid is **null in all three sports**:
   - NBA: Brier Δ +0.000004 (SE 0.000036), n 2,965.
   - NCAAB: Δ −0.000032 (SE 0.000038), n 803.
   - NHL: Δ −0.000031 (SE 0.000017), n 300.

   The stale first quote is what goes wrong. On up-moves of 2–5¢, NCAAB legs hit 0.941 against a first-quote mid of 0.880 (z +2.48) and a current mid of 0.907 (z +1.45). **3 versions tested, 0 promoted.** Rule: **price every leg off its current mid. Never carry a probability forward from an older snapshot, and never add a steam boost.**
2. **Re-quoting in the last hour matters for news risk, not for average accuracy.** Only 6.8% of tight 85¢+ NBA legs moved 2¢ or more between T−60 and the last pre-tip quote. Where they moved, the later mid did not beat the T−60 mid on Brier:
   - NBA: Δ +0.0007 (SE 0.0015), n 253.
   - NCAAB: Δ −0.0004 (SE 0.0015), n 146.

   Together with CLA-114 (Kalshi fully reprices teammates 10–20 min after an ESPN Out stamp, before our archive sees the item), the gate is a **freshness requirement**: quote age of 10 minutes or less at submit, plus a 20-minute hold after any same-game Out. It is **not** a probability shift.
3. **Injury-label changes are priced.** NBA legs with mid ≥ 0.80, by ESPN label transition from first to last quote: newly listed (44 legs), cleared (103) and listed-same (119) are all within |z| 1.6 of the last mid. Rule: injury news is a **hold-and-re-quote trigger** plus a **void-risk block on the listed player's own `*PROT` floor**. It is not an edge.
4. **Live in-game legs are the one place where the live ask misleads.** NBA legs placed after tip (156 legs over 5 dates, all manual-path `p_source = none`) hit **0.846 against an ask of 0.901** (−5.5 pp, date-clustered z −1.49). The *pre-game* tracker mid for the same legs was 0.854. The live ask had risen about 5¢ above it, and the outcomes did not follow. The NO-ceiling share is worst: 0.838 vs ask 0.909 (−7.2 pp). Rule: **a live leg needs its own live-state probability** (CLA-617 pregame-mid Poisson for NHL, the CLA-602/605 halftime tables for NBA) and a fresh game-state stamp. Otherwise it is blocked from the combo.
5. **The sharp-book staleness check in production measures the wrong clock.** `sharp_age_min` on every pool leg equals the **cache file's mtime age** (`prewarm_pool.py:598`). It is one value per file: 0.0 at Dec 28 04:31 and Dec 26 19:19, 9.8 at Dec 27 16:50. The prop cache may be up to **720 minutes** old (`prop_max_age_min=720.0`, line 577). The Odds API's `book_last_update` is not used. So a "fresh" sharp_p can carry book prices that last moved hours ago. Fix (spec): stamp `sharp_age_min = now − max(book_last_update)` per market and require ≤ 30 min for game lines.
6. **The eligibility rules that already exist are where the misses are.** On placed Dec 23–26 combo legs:
   - `*PROT` YES under 96¢ hit **0.840 vs ask 0.892** (−5.2 pp, game-clustered z −2.33, n 306). At 96¢+ they went **73 of 73**.
   - 362 ticket-legs were unprotected YES player props. As unique contracts they hit 0.826 vs 0.856.
   - The `pp` (Protected Picks) flag was false or missing on **36 of 79 tickets**: 10 of 22 Dec 25 tickets (the sampled tags are `D25W*` waves), 22 of 36 Dec 26 placer tickets, and 4 Dec 26 manual/untracked tickets. Confirm against Kalshi order records before acting (§9.5).
   - No ticket had NCAAB, non-core sports, or a NO leg on a YES-only event.
   - The ticket-level gate that matters most today is "**Protected Picks on, `*PROT` on every YES prop, `*PROT` ≥ 96¢**". Live/sharp gating comes second.
7. **The Dec 28 04:31 pool through the full shadow gate (§7):** 171 legs → **122 BLOCK, 14 ELIGIBLE, 35 ELIGIBLE_SECURE** (14 games).
   - Every block is a `*PROT` floor: 109 under 96¢, 70 with a wide book; legs can carry both.
   - Two NCAAF Army legs are flagged with the sharp p more than 4 pp below the Kalshi mid.
   - The secure set, taking one leg per game, multiplies to only **1.74x**. So, as CLA-588 found, any 50x+ rung still needs non-secure legs. The live/sharp layer cannot change that. It can only stop stale legs from getting in.
8. **One new shadow lead (S635-1), not a rule:** NBA NO legs *placed* 180+ min before tip hit 0.838 vs ask 0.877 (−3.8 pp, z −1.95, n 260). Placed 0–180 min before tip they hit 0.913 vs 0.891 (+2.3 pp, z +1.73, n 739). This is a selected, date-confounded placed sample. It contradicts nothing in the unselected tracker panel, and it would need the forward test in §8.

---

## 1. Inputs, definitions and holdout

| Input | Content | Use |
|---|---|---|
| `reports/CLA-182_scripts/legs.jsonl` | Tracker legs with three snapshots: F (first quote), H (last quote ≥ 60 min before tip), L (last pre-game quote), each with ask/bid and the ESPN injury label | Steam, re-quote, injury tests (§3) |
| `reports/CLA-182_scripts/placed_status.jsonl` | 4,334 unique placed legs with placement epoch, minutes to tip (`hz_m`, negative = live), tracker quote age at placement, tracker mid | Placement horizon / live tests (§3.5, §4) |
| `reports/CLA-588_scripts/fill_legs_raw.jsonl`, `fill_legs_y.jsonl` | 3,277 combo_fill ticket-legs (79 tickets, Dec 23–26), and the graded subset with Dec 27+ legs removed | Compliance audit (§5) |
| `data/prewarm_pool/latest_pool.json` (Dec 28 04:31 PT) + two earlier snapshots | Current candidate pool with `side_ask/bid`, `model_p`, `sharp_p`, `sharp_age_min`, `injury_status`, `phase` | Shadow gate (§7), staleness audit (§3.4) |
| `research/live_snipe/prewarm_pool.py` (read only) | Pool builder | Locating the sharp-age clock |

Extract `CLA-635_scripts/st635.jsonl`: 29,674 graded legs with bids at all three snapshots (NBA 13,299 / 104 games; NCAAB 14,313 / 732; NHL 2,062 / 97). Median hours to tip: first quote 9.8 (NBA), 22.9 (NCAAB), 9.8 (NHL); H 2.0 / 2.3 / 2.8; last quote 52–60 min before tip.

Definitions (same as CLA-542/588):

- `mid = (ask + bid)/2`.
- `tight = width < 0.0501`.
- `p_anchor = mid` if tight, else `ask − 0.03`.
- `secure = tight ∧ p_anchor ≥ 0.90 ∧ (ask ≥ 0.96 if *PROT YES)`.
- Hit `y = (market result == side)`. Trap: `r` in `legs.jsonl` is the market result; the quotes are side quotes.
- z is game-clustered, `Σ(y − p) / sqrt(Σ_g (Σ_i∈g (y − p))²)`, except where marked date-clustered.

NFL, NCAAF and MLB have no unselected tracker panel with bids on disk. For those sports the steam evidence is CLA-113 (open→close book moves), CLA-594 (NFL line paths) and CLA-630 (MLB tail totals); see §3.4.

---

## 2. What can go into a Kalshi combo right now (static map, restated as gates)

From GB-145 (Dec 26 snapshot), CLA-542 and CLA-588, filtered to the six core sports and Blaine's rules:

| Gate | Rule | Source |
|---|---|---|
| E0 sport | NBA, NFL, NHL, NCAAF, MLB (MLB when in season). **NCAAB blocked on live tickets** even though `KXNCAAMB*` is in the collection. Soccer, tennis, UFC never. | Runbook; GB-145 §1 |
| E1 `*PROT` | Every YES player prop must be a `*PROT` series. `*PROT` exists only for NBA (10 stat series) and NFL (8). **NHL has no `*PROT` series**, so NHL player YES props cannot be used at all. NHL player legs are NO only. | GB-145 §1 |
| E2 side | NO is not allowed on YES-only events: `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`. | GB-145 §1 |
| E3 ticket | Protected Picks (`KXMVECROSSCATEGORY-1MISS-R` style) on every ticket. | Runbook |
| P1 floor price | `*PROT` YES needs ask ≥ 96¢ (CLA-276/296/559; re-confirmed §5). | §5 |
| Q1 book | `*PROT` YES with a wide book (> 5¢) is blocked (CLA-306/588). Other wide legs use `ask − 3¢`. | CLA-588 §2.1 |
| C1 composition | One leg per game for boosters. Same-game additions pay only 92–96% of face value (GB-145 §3). If the safer rung is at its exposure cap, switch player, never tighten the rung. | GB-145; CLA-306 |

This brief adds a **time dimension** to that map: L0 (live), T1 (freshness), S0/S1 (sharp age and disagreement), I0/I1 (injury), and M1 (independent-p sanity). Each is defined in §7.1.

---

## 3. Live and sharp signals: what the data says

### 3.1 Kalshi steam before T−60 is absorbed by the current mid

`p2_steam_buckets.json`. Rows: tight at F and at H, H mid ≥ 0.85, F at least 2 h before H. Bucket by `sv = mid_H − mid_F`.

| Sport | Steam bucket | n | Games | Hit | Mid F | Mid H | z vs H | z vs F | Later move L−H |
|---|---|---|---|---|---|---|---|---|---|
| NBA | down 2–5¢ | 177 | 65 | 0.910 | 0.915 | 0.889 | +1.01 | −0.25 | +0.002 |
| NBA | flat | 2,699 | 84 | 0.914 | 0.908 | 0.909 | +0.83 | +0.93 | +0.001 |
| NBA | up 2–5¢ | 328 | 72 | 0.899 | 0.869 | 0.895 | +0.24 | **+1.65** | 0.000 |
| NBA | up 5¢+ | 26 | 17 | 0.885 | 0.821 | 0.887 | −0.04 | +0.94 | +0.001 |
| NCAAB | down 2–5¢ | 43 | 38 | 0.837 | 0.907 | 0.881 | −0.71 | −1.09 | −0.001 |
| NCAAB | flat | 775 | 327 | 0.942 | 0.933 | 0.935 | +0.63 | +0.84 | 0.000 |
| NCAAB | up 2–5¢ | 102 | 76 | 0.941 | 0.880 | 0.907 | +1.45 | **+2.48** | 0.000 |
| NCAAB | up 5¢+ | 15 | 13 | 0.933 | 0.849 | 0.920 | +0.21 | +1.19 | −0.001 |
| NHL | down 2–5¢ | 25 | 22 | 0.840 | 0.905 | 0.881 | −0.57 | −0.88 | +0.003 |
| NHL | flat | 353 | 81 | 0.892 | 0.895 | 0.893 | −0.04 | −0.11 | +0.001 |
| NHL | up 2–5¢ | 13 | 9 | 0.846 | 0.867 | 0.891 | −0.43 | −0.20 | 0.000 |

Three things hold in every sport:

- The current (H) mid is within |z| 1.5 of the hit rate in every bucket.
- The stale (F) mid is the one that misses, and it misses in the direction of the move.
- The move does not continue: the mean later move L − H is ≤ 0.3¢ in every bucket. There is no momentum to buy.

**Walk-forward momentum offset** (`p2b_wf_momentum.json`). `p = clip(mid_H + b·sv, 0.01, 0.995)`. `b` is fit on strictly earlier dates as `Σ sv·(y − mid_H) / (Σ sv² + 0.5)`. Legs are scored from Dec 6 on.

| Sport | Scored legs | Games | Final b | b range | Brier mid_H | Brier offset | Δ | SE | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 2,965 | 77 | −0.19 | −0.30 … −0.06 | 0.077327 | 0.077331 | +0.000004 | 0.000036 | null |
| NCAAB | 803 | 296 | +0.26 | −0.06 … +0.26 | 0.052153 | 0.052121 | −0.000032 | 0.000038 | null |
| NHL | 300 | 58 | −0.13 | −0.13 … +0.01 | 0.081809 | 0.081778 | −0.000031 | 0.000017 | null (z −1.8) |

**Verdict (Maya):** rejected, 3 versions. The fitted b changes sign across sports and drifts within a sport. That is noise around zero. Kalshi's own steam is fully in the current mid by T−60. The CLA-113 cross-check runs the same way for book moves: a DK move of 2 pp or more against a tail leg cuts its hit rate by about the size of the move when you price off the open, and the leg is calibrated again when you price off the close.

### 3.2 Final-hour re-quote: freshness without average edge

`p1_requote.json`, `p1b_requote_pooled.json`. Rows: tight at H and L, H mid ≥ 0.85, L at least 30 min after H.

| Sport | Final-hour move | n | Games | Hit | Mid H | Mid L | Brier L − Brier H | SE |
|---|---|---|---|---|---|---|---|---|
| NBA | \|L−H\| < 2¢ | 3,484 | 104 | 0.910 | 0.906 | 0.907 | −0.00005 | 0.00008 |
| NBA | \|L−H\| ≥ 2¢ | 253 | 75 | 0.901 | 0.888 | 0.888 | +0.00068 | 0.00146 |
| NCAAB | < 2¢ | 4,020 | 624 | 0.915 | 0.917 | 0.918 | −0.00008 | 0.00008 |
| NCAAB | ≥ 2¢ | 146 | 96 | 0.877 | 0.890 | 0.886 | −0.00040 | 0.00146 |
| NHL | < 2¢ | 460 | 93 | 0.907 | 0.896 | 0.896 | −0.00011 | 0.00018 |
| NHL | ≥ 2¢ | 14 | 12 | 0.929 | 0.880 | 0.884 | −0.00319 | 0.00283 |

By direction, NBA final-hour **down-moves of 2–5¢** (107 legs) hit 0.897. The T−60 mid was 0.891 and the later mid 0.865. So the late drop over-shot slightly (z +1.03 vs the later mid), and up-moves were calibrated at the later mid. None of this reaches |z| 2.

**Verdict (Maya):** average accuracy does not need a final-hour re-quote, because only about 7% of legs move 2¢ or more. But this panel only covers legs the tracker kept quoting, and the tracker stops quoting a player within 15 min of an Out (CLA-114). So the panel **cannot see the case that matters**: the leg whose price jumps on news. That case is covered by a freshness gate (§7.1 T1), not by an offset.

### 3.3 Injury labels

`p3_injury_transition.json`. NBA, last mid ≥ 0.80, ESPN label at first vs last quote.

| Transition | Side | n | Games | Hit | Mid F | Mid L | z vs L |
|---|---|---|---|---|---|---|---|
| never listed | NO | 5,446 | 104 | 0.887 | 0.884 | 0.889 | −0.26 |
| never listed | YES | 2,572 | 104 | 0.874 | 0.856 | 0.872 | +0.28 |
| listed, same status (DTD/Q) | NO | 75 | 19 | 0.893 | 0.874 | 0.880 | +0.34 |
| listed, same status | YES | 44 | 18 | 0.932 | 0.845 | 0.878 | +1.24 |
| newly listed (DTD/Q) | NO | 30 | 6 | 0.967 | 0.886 | 0.889 | +1.57 |
| newly listed | YES | 14 | 5 | 0.857 | 0.834 | 0.857 | +0.01 |
| cleared | NO | 66 | 16 | 0.864 | 0.876 | 0.885 | −0.59 |
| cleared | YES | 37 | 15 | 0.919 | 0.854 | 0.870 | +1.07 |

There is no transition cell beyond |z| 1.6 against the last mid. Listed legs are rare: 266 of 8,284. The legs that *did* go Out are not in this table, because the tracker stopped quoting them and they voided or settled outside the panel. For combos, that void path is the cost: a voided leg wastes its multiplier slot (CLA-182/398). Rules:

- **I1 (block):** the leg's own player has any ESPN status other than Not listed or Active at submit → block his `*PROT` YES floor. NO ceilings on him may stay, because an absence helps a NO ceiling (GB-145 §4.2). They still go through the re-quote hold.
- **I2 (hold):** any player of 20+ minutes in the same game changes status within 20 min before submit → wait until the Kalshi quote is at least 20 min past the ESPN stamp, re-quote, then re-gate (CLA-114: fully repriced by 10–20 min).
- **I0 (block):** a player prop with no injury read at all (`injury_status == null`) is blocked. In the Dec 28 pool these are the two `NO_MODEL_P` legs.

### 3.4 Sharp books (The Odds API): what is usable, and the age defect

What the pool builder does now (read from `prewarm_pool.py`, not edited):

- Game-line legs get `sharp_p` from Odds API h2h/totals/spreads. Spread NO legs off the posted number use `odds_api_spreads:ml_margin_model`, which is a model built off the moneyline, not a quoted alt line.
- `sharp_age_min` is set from `load_sharp_payloads()`, which computes `(time.time() − dest.stat().st_mtime)/60` for game caches (line 598) and the same for prop caches (line 606). The defaults are `max_age_min=20.0` and `prop_max_age_min=720.0` (line 577).
- The value is constant within a snapshot: 0.0 for all 45 sharp legs at Dec 28 04:31, 0.0 for 61 at Dec 26 19:19, 9.8 for 94 at Dec 27 16:50.

So a sharp quote that passes the age check can be a price the book last moved hours earlier. This matters most for spread NO and team-total legs, the booster classes where sharp_p is the main independent read. The CLA-114 memory note records that the Odds API payload carries `book_last_update` and `market_last_update`, so the fix needs no new data.

What the sharp feed is good for, from earlier briefs:

- **Veto, not boost.** Book steam passes through to Kalshi one for one (CLA-113, CLA-607, CLA-619). A residual against the close is null in MLB tail totals (CLA-630, n 3,993: bust-rate residual −0.7 to +0.6 pp, SE 0.7–1.1) and NFL (CLA-594). The usable case is **latency**: the book has moved and Kalshi has not yet. That shows up as `sharp_p < mid − 0.04` with a fresh book stamp.
- Two legs were flagged this way on Dec 28 04:31. Both are NCAAF Army @ VT: team total YES (mid 0.945, sharp 0.905) and spread NO (mid 0.835, sharp 0.791). Under the leg rule `p_leg = min(anchor, model_p, sharp_p)` (CLA-184), they drop out of the secure tier.
- **Props:** the Odds API archive has props only at close (CLA-114), so prop steam cannot be measured from it. CLA-602/608/609 found prop steam and DK priced versus the Kalshi mid. For `*PROT` floors the sharp prop line is a sanity check only.

### 3.5 Live in-game state

`placed_status.jsonl`, NBA legs placed after tip (`hz_m < 0`), 156 legs over Dec 16–23. All have `p_source = none`, which is the manual path. CLA-577 notes that this path skips the injury check.

| Class | n | Hit | Live ask | Pre-game tracker mid | Gap vs ask | z (date) |
|---|---|---|---|---|---|---|
| NO (ceilings, spreads) | 80 | 0.838 | 0.909 | 0.842 | −7.2 pp | −1.43 |
| `*PROT` YES < 96¢ | 39 | 0.872 | 0.892 | 0.876 | −2.0 pp | −0.28 |
| Other YES | 37 | 0.838 | 0.894 | 0.856 | −5.6 pp | −0.99 |
| All live | 156 | 0.846 | 0.901 | 0.854 | −5.5 pp | −1.49 |

The live ask sat about 5¢ above the pre-game mid, and the outcomes tracked the pre-game mid. Two readings fit:

- The live ask over-reacts to early game state.
- The placements happened on stale tape (CLA-124 stale-score trap), so the ask moved for reasons the placer did not see.

Either way, a live leg cannot borrow the pregame gate. What the other briefs found:

- CLA-617 (NHL): a Poisson live re-price from the pregame mid is calibrated.
- CLA-602 (NBA rebounds): a halftime need-1 floor hits 80%.
- CLA-605 (NBA threes): open YES floors at the half hit 64% against 0.853.
- CLA-627: a halftime normal-model NO Over is 2.7 pts overconfident.
- CLA-619: live power plays move the deep-tail rungs by less than 1¢.

**Rule L0:** a leg whose game has started is blocked from the pregame combo lane. A live lane may admit it only with:

1. `p_live` from a state model calibrated for that sport and stat. The NHL Poisson qualifies. NBA halftime floors qualify only at need-1. NBA threes YES does not qualify.
2. A game-state stamp ≤ 60 s old from two agreeing sources (ESPN and the Kalshi tape).
3. `p_leg = min(p_live, live mid)`.
4. `ask − p_leg ≤ 0`.

Cash-out stays off.

---

## 4. Placement horizon × class (placed NBA legs)

`p4c_nba_horizon_class.json`. Date-clustered z against the ask.

| Horizon | Class | n | Hit | Ask | Tracker mid | Gap vs ask | z |
|---|---|---|---|---|---|---|---|
| 0–180 min | NO | 739 | 0.913 | 0.891 | 0.881 | +2.3 | +1.73 |
| 180+ min | NO | 260 | 0.838 | 0.877 | 0.869 | **−3.8** | −1.95 |
| 0–180 | `*PROT` < 96¢ | 113 | 0.779 | 0.856 | 0.835 | −7.7 | −1.23 |
| 180+ | `*PROT` < 96¢ | 204 | 0.858 | 0.881 | 0.897 | −2.3 | −0.95 |
| 0–180 / 180+ | `*PROT` ≥ 96¢ | 13 / 6 | 1.000 / 1.000 | 0.978 / 0.960 | | +2.2 / +4.0 | |
| 0–180 | other YES | 316 | 0.870 | 0.889 | 0.879 | −1.8 | −1.33 |
| 180+ | other YES | 112 | 0.875 | 0.869 | 0.862 | +0.6 | +0.42 |

The early-placed NO legs under-hit and the late-placed NO legs over-hit, a difference of about 6 pp. This is **S635-1**, a shadow lead only:

- It is a placed sample, so it is selected by whatever rules were live each day.
- Horizon is confounded with slate date and wave.
- The unselected tracker panel (§3.1–3.2) shows no difference between early and late mids.

The forward test is in §8.

---

## 5. Compliance audit of what actually went into combos (Dec 23–26)

`fill_legs_raw.jsonl` (3,277 ticket-legs, 79 tickets) and the graded unique contracts in `fill_legs_y.jsonl`.

| Check | Count | Note |
|---|---|---|
| Tickets with `pp` false or missing | **36 / 79** | Dec 25: 10 of 22 (sampled tags `D25W4_50`, `D25W4_35`, `D25W3L_500`); Dec 26: 22 false + 4 null (manual/untracked) of 40; Dec 23: 0 of 17 |
| YES player props not `*PROT` | **362 ticket-legs** | KXNBAREB 127, 3PT 80, PTS 53, AST 39, PRA 15; NFL REC/RECYDS/PASSYDS/RSHYDS/TD 48 |
| NO on YES-only events | 0 | |
| NCAAB legs | 0 | |
| Non-core sports | 0 | |
| Max legs from one game on one ticket | median 9, max 31 | Same-game stacking is the norm on big rungs. GB-145 measured 92–96% credit per same-game addition |

Graded unique contracts by class (game-clustered z vs ask):

| Class | Ask band | n | Games | Hit | Ask | Gap | z |
|---|---|---|---|---|---|---|---|
| `*PROT` YES | < 96¢ | 306 | 26 | **0.840** | 0.892 | −5.2 | **−2.33** |
| `*PROT` YES | ≥ 96¢ | 73 | 22 | **1.000** | 0.977 | +2.3 | +4.05 |
| Unprotected YES prop | < 96¢ | 132 | 24 | 0.826 | 0.856 | −3.0 | −0.66 |
| Player NO | < 96¢ | 423 | 37 | 0.910 | 0.888 | +2.3 | +1.46 |
| Player NO | ≥ 96¢ | 113 | 18 | 0.965 | 0.978 | −1.3 | −0.84 |
| Team NO (spread/total) | < 96¢ | 79 | 10 | 0.873 | 0.859 | +1.4 | +0.37 |
| Team YES | < 96¢ | 48 | 11 | 0.875 | 0.862 | +1.3 | +0.17 |

**Verdict (Maya):** the `*PROT` 96¢ bar is now confirmed on a third independent window (CLA-276 Dec 26 forward day, CLA-296, and this one). The `pp`-false count needs a placer-side assertion, because the runbook says Protected Picks is always on. The semantics of the `pp` field come from the fill writer, and CLA-465 counted 26 such tickets on Dec 26 alone, which matches the 22 + 4 here. This is reported for Blaine. It is not a code change.

---

## 6. Impact on each priority

| Priority | What the live/sharp layer does | Evidence |
|---|---|---|
| **Protected star floors** | Price at the current mid, ask ≥ 96¢, tight book, own-player status clean (I1), quote ≤ 10 min old. Never add steam. A `*PROT` floor on a listed player is the main void risk. | §3.1, §3.3, §5 |
| **Right-tail breakouts** (shadow only; no YES non-`*PROT` props allowed) | Teammate-Out news creates real inheritance only for creators (CLA-609: VSC_out ≥ 8 → creators +4 pts) and rebounds on big-outs (CLA-602). Both are priced or under-applied at WF t ≤ 1.5. The live layer contributes the hold-and-re-quote after news; no boost. | CLA-602/609 |
| **Independent extreme tail-total / spread boosters** | `p_leg = min(anchor, sharp_p)`. Block when sharp_p < mid − 4 pp *and* the book stamp is ≤ 30 min old. Use sharp only as a veto. NHL NO Over 9.5 stays goalie/xG/ref-filtered. CLA-619's steam-up 9+ remains a shadow tail lead. | §3.4; CLA-113/619/630 |
| **Dabble 16-leg accuracy** | The same freshness and injury gates apply leg by leg. For NHL, finalize after the ~2:30 PM PT goalie/injury window; the I2 hold then re-checks each leg. A 16-leg slip is 16 independent chances to hit a stale-news leg, so the I2 hold matters 16 times. | §3.3; runbook |
| **Combo multiplier efficiency** | Freshness does not add multiplier. What it does is keep the RFQ based on the same quotes as the gate. Re-quote after each addition (GB-145 §3). A 99–100¢ leg can drive away the best maker. | GB-145 §3 |
| **Pre-bet / post-mortem auditing** | Snapshot every gate input with its own clock (quote time, book_last_update, ESPN stamp, state stamp) into the immutable pre-bet record, so a post-mortem can tell "stale" from "unlucky". | §7.4 |

---

## 7. Implementable spec

### 7.1 Feature definitions and thresholds

All times are UTC epoch seconds. `t_submit` is the moment the placer would send the order.

| Feature | Definition | Threshold / use |
|---|---|---|
| `mid` | `(side_ask + side_bid)/2`, null if no bid | price |
| `w` | `side_ask − side_bid` | `tight = w < 0.0501` |
| `p_anchor` | `mid` if tight else `side_ask − 0.03` | leg probability base |
| `p_leg` | `min(p_anchor, model_p ?? 1, sharp_p_fresh ?? 1, p_live ?? 1)` | the only probability used for rung products |
| `q_age_s` | `t_submit − kalshi_quote_ts` | **T1 block if > 600 s** (re-quote) |
| `hz_min` | `(start_utc − t_submit)/60` | `< 0` → L0; `> 360` → T1 flag (must re-quote within 10 min of submit) |
| `sv` | `mid_now − mid_first_seen` | logged only; no offset (§3.1) |
| `book_age_min` | `(t_submit − max(book_last_update over contributing books))/60` | game lines: `sharp_p_fresh = sharp_p` only if ≤ 30, else null; props ≤ 120 |
| `sharp_gap` | `mid − sharp_p_fresh` | **S1 block if > 0.04** for team-level legs |
| `inj_own` | ESPN status of the leg's player at `t_submit` | **I1 block** `*PROT` YES unless Not listed / Active; **I0 block** if null on a player prop |
| `news_age_min` | minutes since the latest status change of any 20+ minute player in the same game | **I2 hold** while < 20, then re-quote |
| `state_age_s` | live only: `t_submit − max(ESPN play ts, Kalshi tape ts)` | live lane needs ≤ 60 and agreement on score |
| `p_live` | live lane only: sport/stat state model (NHL Poisson from pregame mid; NBA halftime need-1 table) | null → L0 block |
| `model_gap` | `mid − model_p` | M1 flag if > 0.04. `p_leg` already takes the min |

Static gates E0–E3, P1, Q1 and C1 are as in §2.

### 7.2 Gate stage (jq, as run on `latest_pool.json`)

This is the exact body that produced `shadow_cla635_pool_20261228_0431.jsonl`. The as-of time is the pool's `generated_pt`, so T1 here means "would need a re-quote before submit".

```
jq -c '(.generated_pt|.[0:19]+"Z"|fromdateiso8601 + 28800) as $now | .generated_pt as $gen | .legs[] | .sport as $sp | (.side_ask) as $a | (.side_bid) as $b | (if ($a != null and $b != null and $b > 0) then ($a+$b)/2 else null end) as $mid | (if ($a != null and $b != null) then ($a-$b) else null end) as $w | (((.start_utc|.[0:19]+"Z"|fromdateiso8601) - $now)/60) as $hz | ((.series|test("PROT")) and .side == "yes") as $prot | (.leg_type == "prot_yes_floor" or (.kind|test("prop"))) as $isprop | (["NBA","NFL","NHL","NCAAF","MLB"]|index($sp) != null) as $core | ($w != null and 0.0501 > $w) as $tight | (if $tight then $mid elif $a != null then $a - 0.03 else null end) as $pa | ([if ($core|not) then "E0_NONCORE_OR_NCAAB" else empty end, if (.series|test("NCAAMB|NCAAWB")) then "E0_NCAAB" else empty end, if ($isprop and .side == "yes" and ($prot|not)) then "E1_YES_PROP_NOT_PROT" else empty end, if (.side == "no" and (.series|test("^KXNBAGAME|^KXNBA1H$|^KXNBA1Q$|^KXNBARACE"))) then "E2_NO_ON_YES_ONLY" else empty end, if (.phase != "pregame" or 0 > $hz) then "L0_LIVE_NEEDS_LIVE_LANE" else empty end, if ($b == null or $b == 0) then "Q0_NO_BID" else empty end, if ($tight|not) and $prot then "Q1_WIDE_PROT_YES" else empty end, if $prot and $a != null and 0.96 > $a then "P1_PROT_ASK_UNDER_96" else empty end, if (.injury_status != null and ((.injury_status == "Not listed" or .injury_status == "Active")|not)) then "I1_PLAYER_LISTED" else empty end, if ($isprop and .injury_status == null) then "I0_NO_INJURY_READ" else empty end, if (.model_p == null and .sharp_p == null) then "M0_NO_INDEPENDENT_P" else empty end] ) as $block | ([if ($tight|not) and ($prot|not) then "W_WIDE_BOOK_ANCHOR_ASK_MINUS_3C" else empty end, if (.sharp_p != null and $mid != null and ($mid - .sharp_p) > 0.04) then "S1_SHARP_BELOW_MID_4PP" else empty end, if (.sharp_p != null and .sharp_age_min == 0) then "S0_SHARP_AGE_IS_FETCH_AGE" else empty end, if (.model_p != null and $mid != null and ($mid - .model_p) > 0.04) then "M1_MODEL_BELOW_MID_4PP" else empty end, if ($hz > 360) then "T1_EARLY_REQUOTE_BEFORE_SUBMIT" else empty end]) as $flag | {asof:$gen, ticker, side, sport, series, leg_type, game_key, player, ask:$a, bid:$b, mid:$mid, w:$w, tight:$tight, p_anchor:$pa, p_leg:(if $pa == null then null else ([$pa, (.model_p // 1), (.sharp_p // 1)]|min) end), model_p, sharp_p, sharp_tier, inj:.injury_status, hz_min:($hz|round), block:$block, flag:$flag, verdict:(if ($block|length) > 0 then "BLOCK" elif ($tight and $pa >= 0.90) then "ELIGIBLE_SECURE" else "ELIGIBLE" end)}' data/prewarm_pool/latest_pool.json
```

Shadow v0 differences from the full spec:

- S1 is a flag here, not a block, because the book stamp is not in the pool.
- The secure tier uses `p_anchor`, not `p_leg`.
- I2, `state_age_s` and `p_live` need fields the pool does not carry yet.

Result on the Dec 28 04:31 PT pool (171 legs, all pregame, 389–909 min before start):

| Verdict | prot_yes_floor | spread_no | team_total_no | team_total_yes | Total |
|---|---|---|---|---|---|
| BLOCK | 122 | 0 | 0 | 0 | 122 |
| ELIGIBLE | 0 | 7 | 0 | 7 | 14 |
| ELIGIBLE_SECURE | 4 | 13 | 11 | 7 | 35 |

- Blocks (legs can carry several): P1 `*PROT` < 96¢ 109, Q1 wide `*PROT` 70, I0 2, M0 2.
- Flags: T1 171 (every leg is more than 6 h out), S0 45 (sharp age is fetch age), M1 46 (model more than 4 pp below the mid), S1 2.
- Secure legs span 14 games. One best leg per game multiplies to a payout of 1.74x, with a product of `p_leg` of 0.478.

### 7.3 Python port (not run in this runner)

```python
"""CLA-635 live/sharp combo-eligibility gate. Shadow only; never places orders."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re

CORE = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}           # NCAAB excluded on live tickets
YES_ONLY = re.compile(r"^(KXNBAGAME|KXNBA1H|KXNBA1Q|KXNBARACE)$")
NCAAB = re.compile(r"NCAAMB|NCAAWB")
CLEAN = {"Not listed", "Active"}

TIGHT_W = 0.0501; WIDE_HAIRCUT = 0.03; SECURE_P = 0.90; PROT_MIN_ASK = 0.96
Q_AGE_MAX_S = 600; BOOK_AGE_MAX_MIN = 30; PROP_BOOK_AGE_MAX_MIN = 120
SHARP_GAP_BLOCK = 0.04; NEWS_HOLD_MIN = 20; STATE_AGE_MAX_S = 60; MODEL_GAP_FLAG = 0.04

def _ts(s: str | None) -> float | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()

@dataclass
class GateResult:
    verdict: str
    p_leg: float | None
    block: list[str] = field(default_factory=list)
    hold: list[str] = field(default_factory=list)
    flag: list[str] = field(default_factory=list)

def gate_leg(leg: dict, t_submit: float, *, quote_ts: float | None = None,
             book_last_update: float | None = None, news_change_ts: float | None = None,
             state_ts: float | None = None, p_live: float | None = None) -> GateResult:
    b, h, f = [], [], []
    a, bid = leg.get("side_ask"), leg.get("side_bid")
    mid = (a + bid) / 2 if a is not None and bid else None
    w = (a - bid) if a is not None and bid is not None else None
    tight = w is not None and w < TIGHT_W
    p_anchor = mid if tight else (a - WIDE_HAIRCUT if a is not None else None)
    series, side, sport = leg.get("series", ""), leg.get("side"), leg.get("sport")
    prot_yes = "PROT" in series and side == "yes"
    is_prop = leg.get("leg_type") == "prot_yes_floor" or "prop" in (leg.get("kind") or "")
    start = _ts(leg.get("start_utc"))
    hz_min = (start - t_submit) / 60 if start else None

    # static eligibility
    if sport not in CORE or NCAAB.search(series): b.append("E0_SPORT")
    if is_prop and side == "yes" and not prot_yes: b.append("E1_YES_PROP_NOT_PROT")
    if side == "no" and YES_ONLY.match(series): b.append("E2_NO_ON_YES_ONLY")
    if not bid: b.append("Q0_NO_BID")
    if prot_yes and not tight: b.append("Q1_WIDE_PROT_YES")
    if prot_yes and a is not None and a < PROT_MIN_ASK: b.append("P1_PROT_ASK_UNDER_96")
    # live
    live = leg.get("phase") != "pregame" or (hz_min is not None and hz_min < 0)
    if live:
        if p_live is None or state_ts is None or t_submit - state_ts > STATE_AGE_MAX_S:
            b.append("L0_LIVE_NEEDS_LIVE_STATE")
    # freshness
    if quote_ts is None or t_submit - quote_ts > Q_AGE_MAX_S: h.append("T1_REQUOTE")
    # injury
    inj = leg.get("injury_status")
    if is_prop and inj is None: b.append("I0_NO_INJURY_READ")
    if prot_yes and inj is not None and inj not in CLEAN: b.append("I1_PLAYER_LISTED")
    if news_change_ts is not None and (t_submit - news_change_ts) / 60 < NEWS_HOLD_MIN:
        h.append("I2_NEWS_HOLD")
    # sharp (fresh only)
    sharp = leg.get("sharp_p")
    sharp_fresh = None
    if sharp is not None:
        if book_last_update is None:
            f.append("S0_NO_BOOK_STAMP")
        else:
            cap = PROP_BOOK_AGE_MAX_MIN if is_prop else BOOK_AGE_MAX_MIN
            if (t_submit - book_last_update) / 60 <= cap:
                sharp_fresh = sharp
            else:
                f.append("S0_BOOK_STALE")
    if sharp_fresh is not None and mid is not None and not is_prop and mid - sharp_fresh > SHARP_GAP_BLOCK:
        b.append("S1_SHARP_BELOW_MID")
    model_p = leg.get("model_p")
    if model_p is None and sharp is None: b.append("M0_NO_INDEPENDENT_P")
    if model_p is not None and mid is not None and mid - model_p > MODEL_GAP_FLAG: f.append("M1_MODEL_BELOW_MID")
    if not tight and not prot_yes: f.append("W_WIDE_ANCHOR")

    p_leg = None
    if p_anchor is not None:
        p_leg = min(x for x in (p_anchor, model_p, sharp_fresh, p_live if live else None) if x is not None)
    if b:
        verdict = "BLOCK"
    elif h:
        verdict = "HOLD"
    elif tight and p_leg is not None and p_leg >= SECURE_P:
        verdict = "ELIGIBLE_SECURE"
    else:
        verdict = "ELIGIBLE"
    return GateResult(verdict, p_leg, b, h, f)
```

Port notes (Maya):

- The port adds a HOLD verdict and requires a fresh book stamp before S1 can block. The jq v0 has neither.
- On the Dec 28 pool the port should give the same BLOCK count (122). It should give HOLD for all 49 non-blocked legs, because no `quote_ts` is supplied, which forces T1.
- The port uses `p_leg` for the secure tier, so the two NCAAF Army legs would drop from secure to eligible.

These are expected differences, not bugs. A fixture test should assert all three.

### 7.4 Shadow-output schema (one JSONL row per leg per gate run)

```
{
  "run_id": "cla635_<YYYYMMDDTHHMMSS>", "asof_utc": "...", "t_submit_utc": "...",
  "ticker": "...", "side": "yes|no", "sport": "NBA|NFL|NHL|NCAAF|MLB",
  "series": "...", "leg_type": "...", "game_key": "...", "player": "...|null",
  "ask": 0.97, "bid": 0.95, "mid": 0.96, "w": 0.02, "tight": true,
  "kalshi_quote_ts": "...", "q_age_s": 42,
  "start_utc": "...", "start_source": "odds_api_commence|kalshi", "hz_min": 182,
  "mid_first_seen": 0.94, "sv": 0.02,
  "model_p": 0.97, "model_generated": "...",
  "sharp_p": 0.955, "sharp_source": "...", "sharp_books": 12,
  "book_last_update": "...", "book_age_min": 7.5, "cache_age_min": 0.0,
  "inj_own": "Not listed", "inj_ts": "...", "news_change_ts": null, "news_age_min": null,
  "live": false, "state_ts": null, "state_age_s": null, "p_live": null,
  "p_anchor": 0.96, "p_leg": 0.955,
  "block": [], "hold": [], "flag": ["M1_MODEL_BELOW_MID"],
  "verdict": "ELIGIBLE_SECURE",
  "gate_version": "cla635-v0"
}
```

Post-mortem join key: `ticker:side` + `run_id`. A graded row adds `y`, `settled_ts`, and `void`. The post-mortem classes a miss as **stale** (some input clock past its threshold at submit), **news** (an own- or same-game status change between submit and tip), **live-state** (L0 inputs disagreed), or **variance** (all clocks fresh).

### 7.5 Placement-time pseudocode

```
for each candidate ticket (rung) from the existing builder:
    legs = [gate_leg(l, now, quote_ts=l.quote_ts, book_last_update=l.book_ts,
                     news_change_ts=game_news_ts(l.game), state_ts=..., p_live=...) for l in ticket]
    if any(v.verdict == BLOCK): replace that leg (same rule as today: switch player, never tighten rung)
    if any(v.verdict == HOLD):  re-quote held legs; if I2, wait until news_age_min >= 20; re-gate
    assert ticket.protected_picks is True                       # E3
    assert every YES player prop is *PROT and ask >= 0.96        # E1, P1
    product = Π p_leg ; log rung, product, best RFQ quote, maker id
    write immutable pre-bet snapshot (all §7.4 rows) BEFORE any order call
```

This is research only. Nothing here changes the placer. Wiring it into the placer needs Blaine's yes (§8).

---

## 8. Promotion criteria and multiple-testing ledger

**Tested in this brief (add to the ledger):**

| # | Version | Result |
|---|---|---|
| 1–3 | Steam-momentum offset `mid_H + b·sv`, NBA / NCAAB / NHL, walk-forward | null (Δ Brier ≤ 0.00004, all |z| < 2) |
| 4–6 | Final-hour re-quote (L mid vs H mid) on moved legs, three sports | null |
| 7 | NBA injury-transition offset (descriptive, 8 cells) | null (max |z| 1.57) |
| 8 | NBA placed horizon × class (descriptive, 10 cells) → S635-1 lead | lead only |
| 9 | Live placed legs vs ask (descriptive) | −5.5 pp, z −1.49 |

Running total for this row of the catalog: CLA-588 had 3 versions. This brief adds 9, so a promotion bar of |t| ≥ 3.0 stays above a Bonferroni bar for 12 looks (|z| ≈ 2.87).

**What can go to Blaine for a yes or no, and on what evidence:**

| Item | Type | Evidence needed before asking | Holdout |
|---|---|---|---|
| E3 assert Protected Picks on every ticket | **compliance**, not a model change | none: it is a standing order; report the 36-ticket gap | n/a |
| P1 `*PROT` ≥ 96¢, Q1 wide `*PROT` block | rule already evidenced (3 windows) | already met across CLA-276/296/588 + §5 | — |
| T1 quote ≤ 600 s at submit, I2 20-min news hold | process gate (no probability change) | 1 week of shadow rows showing the hold rate (target < 10% of legs) and zero BLOCKs on legs that the current placer accepts and that later void | Dec 29 – Jan 4 |
| S0 book stamp fix in `prewarm_pool.py` | data correctness | show `book_age_min` vs `cache_age_min` across one week of pools; Blaine's yes before any production edit | — |
| S1 sharp-gap veto (team legs) | model change | forward n ≥ 60 vetoed legs; vetoed legs' hit rate below their mid with forward t ≤ −3.0 and Brier better for `min(anchor, sharp)` than `anchor`, game-clustered | untouched: Jan 5+ |
| L0 live lane | new lane | per sport: ≥ 200 forward live legs priced by `p_live`, calibration slope 0.9–1.1, Brier ≤ live mid, t ≥ 3.0 on `p_leg` vs ask gap | untouched |
| S635-1 early NO re-quote | lead | unselected forward test: tracker NO legs, mid ≥ 0.85, hit vs mid at T−6h vs T−1h, ≥ 1,000 legs per arm, |t| ≥ 3.0 | Dec 29+ |

Every forward test uses single contracts or shadow rows only, and keeps the Dec 27+ results sealed for research until Blaine says otherwise.

---

## 9. Red team (Maya)

1. **Survivorship in the tracker panel.** Every §3.1–3.3 test uses legs the tracker kept quoting until about an hour before tip. Players who went Out and legs whose markets were pulled are missing. Those are exactly the legs a freshness gate is meant to catch. The null result says the gate is not an *edge*. It does not say the gate is *useless*. The case for T1/I2 rests on CLA-114's event study, not on these tables.
2. **The panel's sport mix is not the ticket mix.** NBA props, NCAAB game lines and NHL points do not cover NFL/NCAAF/MLB or the team-level booster classes that dominate the Dec 28 secure set (spread NO, team totals). The steam nulls for those classes come from book open/close data (CLA-113, CLA-594, CLA-630), not from Kalshi mids.
3. **The live-leg result is date-clustered over 5 dates**, and all of it comes from the manual path that skipped the injury check. That gives z −1.49. It is enough to keep the live lane closed and nowhere near enough to measure a live-ask bias.
4. **S635-1 is a placed sample.** The early-NO under-hit may be the Dec 21 slate (784 placed legs) or a wave rule that was live only early in the day. Slicing found it, so it gets no rule.
5. **`pp` flag semantics.** I read `pp` from the fill record. I did not check the combo collection ticker suffix against `-1MISS-R`: all 79 tickets show the `KXMVECROSSCATEGORY` prefix in the combo ticker, and the collection name is not in the fill row. So "36 tickets without Protected Picks" means "36 tickets whose fill row does not record Protected Picks on". Before anyone acts on it, confirm against the Kalshi order record.
6. **`sharp_age_min`.** I traced the value to the cache mtime in `prewarm_pool.py` as it stood at 06:10 PT Dec 28. Another worker could edit that file during the day, so re-check before quoting the line number.
7. **Hit rates on 73 of 73 `*PROT` ≥ 96¢.** This is consistent with the 96¢ bar. It also means every ticket's miss came from somewhere else. A perfect cell of 73 legs over 22 games has a one-sided 95% lower bound of about 0.96 (before any game clustering), which is below the 0.977 ask. So it does not show that 96¢+ floors beat their price, only that they are not worse.

---

## 10. Sora: exploration notes and contrarian hypotheses

Exploration (logged for `research/alpha_scanner/EXPLORATION_LOG.md`; this worker writes only its report):

- **Latency is the only live edge left on this row.** Every probability test against the current Kalshi mid is null. What remains is time: books and ESPN move first and Kalshi follows within 10–20 min. A gate that *waits* is the mirror of a sniper that *races*. Racing would need orders and RFQs, which research workers may not send.
- **Quote-clock heterogeneity.** We currently treat four clocks as one: Kalshi quote, book update, ESPN status, and model generation. The post-mortem class "stale" (§7.4) becomes measurable once each is stamped separately.
- **Over-shooting late down-moves.** NBA final-hour drops of 2–5¢ hit 0.897 against a later mid of 0.865, with n 107. If that repeats forward, re-quoting after a late drop would *lower* our probability below the truth. That is a reason to keep `p_leg = current mid` and **not** to add any "late move" penalty.

Contrarian hypotheses (for `research/dreamer/CONTRARIAN_BACKLOG.md`):

1. **Hazard-model freshness (survival analysis).** Model the time-to-next-material-move of each leg as a hazard that rises near lineup lock and after same-game news. Set the re-quote window from the hazard rather than a fixed 600 s. Test: does a hazard-scheduled re-quote catch more of the 2¢+ moves per re-quote than a fixed clock? Data: `CLA-182 q.jsonl` quote paths.
2. **Maker-presence as a live signal (RFQ microstructure).** GB-145 saw the best maker drop out when a near-certain leg was added. Hypothesis: maker withdrawal on a ticket is a leading indicator that one leg's quote is stale (the maker sees news first). Test passively from existing RFQ logs only; research workers may not create RFQs.
3. **Game-state graph for live NO ceilings.** In-game, a NO ceiling's risk is "room left × minutes left × usage share given lineup". Model it as a lineup network where one teammate's foul trouble raises another's usage. This extends CLA-605's "NO risk = room left" to a live-lane `p_live` candidate for NBA. Test on halftime extracts against the live mid.

Top 1 for Devon/Maya: **H1 (hazard-scheduled re-quote)**. It needs no new data and directly sizes the T1 threshold.

---

## 11. Open items

- The pool needs `kalshi_quote_ts`, `book_last_update` and a same-game news stamp per leg before the full §7.3 gate can run in shadow. These are pool-builder changes and need Blaine's yes.
- NFL, NCAAF and MLB have no unselected Kalshi tracker panel with bids. The forward tracker should log them before any sport-specific freshness threshold is set.
- The S1 veto has 2 flagged legs on one pool. It needs a week of pools plus graded outcomes after the holdout policy allows.
