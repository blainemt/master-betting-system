# CLA-652 — Live and sharp-market integration: "What we ALREADY do (so these are NOT gaps)"

**Worker:** Claude Architect, worker 2 · **Written:** Dec 28, 2026, 06:25–07:00 AM PT · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only · **Status:** research, spec and shadow prototype only. No bets, no RFQs, no SQLite, no production edits, no daemon changes, no commits.

**Reference input:** `research/discovery/external_models_gap_audit_2026-12-23.md` §"What we ALREADY do" (lines 5–19). That table lists nine capability rows (devig, sharp/fresh consensus, steam/stale detection, tail distributions, copulas/game script, possession sims, Kalman skill, DvP/minutes/teammate-out, NHL goalie/xG, maker/taker/fees, Kalshi FLB, 5-gate risk engine) as covered.

**Holdout:** every graded row is on a game dated Dec 26, 2026 or earlier. The only Dec 28 file read is the 04:31 PT prewarm pool, quotes only. No Dec 27+ results were opened.

**Programs, extracts and outputs:** `research/claude_architect/reports/CLA-652_scripts/` (README holds every jq body as run). `python3` needed approval in this runner, so all numbers come from inline `jq`; `cla652_covered_stack_gate.py` is an **unexecuted** port.

---

## 0. Bottom line

1. **Most "already covered" rows really are covered in research, and their live/sharp versions are null as edges.** Steam passes through to the Kalshi mid, injury news is priced, devigged book consensus loses to the tight mid, and copula, game-script and Kalman overlays add nothing over the mid (sections 2 and 3 list the evidence). None of them should boost a leg.
2. **They are not all covered in the live placement path.** Four "covered" items exist only as research results or as advisory audit output. The live placer (`fast_parlay_placer.py`) does not apply them:
   - **Probability floor checked on the ask, not the mid.** `--min-price` filters `side_ask` (`fast_parlay_placer.py:377–379`). The file never computes a mid. New test (A3/A4): NBA+NHL legs that clear a floor on the ask but not on the mid hit **0.851 against a 0.90 floor** (n 905, 178 games, z −2.77) and **0.869 against 0.95** (n 613, z −3.61). This held in both halves of December. Legs that clear the floor on the mid hit 0.932 and 0.961.
   - **Width cap is 8¢ in the placer, against 4–5¢ everywhere in the research.** `--max-spread` defaults to 0.08 (`:1065`), while `preplacement_gate.OOS_MAX_SPREAD = 0.04` (`:107`). The audit's BLOCK verdict only refuses a ticket when `--enforce-audit-pass` is passed (`:1000–1004`; the default is False, `:1080`); otherwise only the standing-rules pillar can refuse. In the Dec 28 04:31 pool, **70 of 171 legs are 5–8¢ wide** and pass the placer's spread rule.
   - **Freshness weighting has no input.** `sharp_age_min` is still the cache file's age (`prewarm_pool.py:597`, file mtime; values in the Dec 28 pool are only `null` or `0.0`), and **171/171 pool legs carry no book `last_update`**. The FBQ-260 quote-freshness weighting therefore cannot run live.
   - **No game-phase check in the placer.** `prewarm_pool.py:1168–1173` marks live legs `prob_stale_pregame` and ranks them by the live Kalshi price. `standing_rule_problems` (`:342–382`) has no phase check, and placed in-game legs hit about 85% whatever the ask (CLA-644).
3. **The mid is the leg probability in every width and quote-age bucket (A1, A2). The ask overstates hit rate, and the overstatement grows with width.** For tight legs (≤2¢) the ask is 0.5 pp (NBA) to 1.0 pp (NCAAB) above the hit rate; for 5–8¢ legs it is 2.4 pp above in NBA and 3.6 pp in NCAAB. A wide quote is a price problem, not an accuracy problem, provided the mid is used. The exception is one-sided books: legs with bid under 0.30 and ask at or above the floor hit **0.32–0.36** (A4). There the mid means nothing.
4. **On placed legs, *PROT YES under 96¢ is still the one gate with a strong accuracy signal** (B1: n 649, hit 0.821 vs ask 0.883, z −3.65). Every *PROT YES at 96¢+ that passed all seven gates hit (66 of 66; NBA 58, NFL 8). The other gates are weak or null as accuracy gates: in-game, NCAAB, placed more than 3 h before tip, unprotected YES, and player NO ceilings. The NO-ceiling ban is Blaine's standing order and is kept as policy; at the leg level those NO ceilings hit +1.3 pp above the ask (z 1.78).
5. **Shadow stage on the Dec 28 04:31 pool** (schema `cla652.covered_stack.v1`, 171 legs): BLOCK 140, ELIGIBLE 23, HOLD_REQUOTE 8 (all NHL, pending BP-85 goalie confirmation), across 14 non-blocked games. **No *PROT YES leg is placeable** (126 of 126 are under 96¢ or wider than 4¢), which agrees with CLA-643. A protected-anchor Kalshi ticket cannot be built from that pool snapshot; only team legs survive.

**What to promote (after Blaine sees it):** three placer-side checks, none fitted:
- `mid ≥ floor` as well as `ask ≥ floor`.
- `max_spread` 0.05 for every leg, and 0.04 for *PROT YES.
- `phase == pregame`.

Also a book `last_update` stamp per leg. No live/sharp signal should be promoted as a boost. Forward test and gates are in §8.

---

## 1. Data and method

| Panel | Rows | Use |
|---|---|---|
| `CLA-635_scripts/st635.jsonl` | 29,674 graded tracker legs, Dec 1–26 (NBA 13,299; NCAAB 14,313; NHL 2,062), with First/H/Last quotes, widths, last-quote minutes to tip and ESPN labels | Anchor calibration by width (A1) and quote age (A2); floor on ask vs mid (A3, A4) |
| `CLA-644_scripts/j644.jsonl` | 7,272 placed legs, Nov 8–Dec 26, with class, ask, result, tracker path and placement-to-tip minutes | Placed-leg gate stack (B1) |
| `data/prewarm_pool/latest_pool.json` | 171 legs, Dec 28 04:31 PT, quotes only | Shadow stage |

- **Leg hit:** `y = (market result == side)` (the CLA-635 trap note applies).
- **Mid:** (ask + bid)/2 at the last pre-game quote. Width = ask − bid.
- **Significance:** z values are game-clustered sums of residuals (`zc` in the README). Placed legs are clustered on the game key.
- **Walk-forward:** every gate threshold comes from an earlier brief: 5¢ width (CLA-125), 4¢ *PROT width (`OOS_MAX_SPREAD`), 96¢ *PROT ask (CLA-276/296), 0.30 bid (CLA-637), and in-game (CLA-644). Nothing is fitted here, so there is no in-sample fitting step. Stability is reported as a chronological split: to Dec 14 vs Dec 15–26.
- **Sports:** the tracker panel has no NFL, NCAAF or MLB legs (MLB is out of season, and football props are not in the tracker). Football appears only in the placed panel and the Dec 28 pool. NCAAB is reported as research only; the live betting exclusion stays.

---

## 2. Coverage audit: research verdict vs the live path

The table checks each "already do" row three ways: what the research found, whether the live code path implements it, and how it combines with steam, news and in-game state.

| # | "Already do" row (gap audit) | Research verdict (sources) | In the live path? (code, as read 06:30 PT Dec 28) | Live/sharp combination | CLA-652 verdict |
|---|---|---|---|---|---|
| 1 | Shin/Power/additive devig | Power devig calibrates on books (CLA-188); the tight Kalshi mid beats every devig arm (CLA-281); book props lose to the mid (CLA-284) | `prewarm_pool._devig_two_way` (`:622`) devigs game lines into `sharp_p`. Spread NO `sharp_p` is a margin-model number (CLA-643) | Book steam passes through to the mid one for one (CLA-113, 594, 638); a DK move offset on tail totals is worse walk-forward (CLA-643) | **Covered; keep as a cross-check only.** p_leg = tight mid |
| 2 | Sharp/fresh-book consensus weighting (FBQ-260/279) | Freshness-weighted consensus has no edge over the mid | **Not live.** `sharp_age_min` is cache mtime (`:597`); 171/171 pool legs lack a book `last_update` | The weighting needs a per-book stamp that the pool lacks; Unabated-style recency-of-move (gap 6) cannot run either | **Gap in the live path (data plumbing), not in the research.** Add `book_last_update` per leg |
| 3 | Steam / stale-quote detection (FBQ-155/234/306/344) | Kalshi steam absorbed by the current mid; walk-forward momentum null in NBA, NCAAB and NHL (CLA-635); unabsorbed adverse steam ≥4¢ is a block, −8% EV (CLA-640); a last quote more than 2 h before tip costs NBA drive/paint props 2–3.5 pts (CLA-607) | Partly. No steam or quote-age check in the placer; the placer re-fetches Kalshi quotes at placement (`fetch_ok`), which is the main stale-quote protection | A2 (new): at width ≤5¢, last-quote age is null on hit vs mid in every sport (NBA >6 h −1.4 pp, z −0.81). Quote-age losses come from one-sided books (CLA-637; A4 bid <0.30 hits 0.32–0.36) | **Covered as a re-quote/hold gate, null as a boost.** The re-fetch at placement is the right control |
| 4 | NB2/ZIP/ZINB tails, market-implied dispersion | Tail-total mid calibrated; over tail already priced (CLA-198); live Poisson re-price calibrated (CLA-617); halftime normal NO Over 2.7 pts overconfident (CLA-627) | Booster vetting via `extreme_tail_problem` (`fast_parlay_placer.py:372`) and `tail_total_boosters.py` | Live in-game tail re-pricing is calibrated only for Poisson NHL; NBA/NCAAB halftime normal arms are overconfident | **Covered pregame.** Keep in-game tails off pregame tickets |
| 5 | Copulas / game-script conditioning | Same-game overlay null (CLA-104); game-script simulator rejected, stacked same-player legs −3.8 pp (CLA-282); NHL same-team NO points rho +0.12 (CLA-642) | Game/entity caps in the ticket builder (cluster by game, CLA-295) | No in-game staleness contagion (CLA-642) | **Covered** by caps, not by a copula price |
| 6 | Possession/stint Monte Carlo sims | FBQ-367/421; game-script sim rejected (CLA-282) | Not in the live path | — | **Covered (rejected).** Not a gap |
| 7 | Kalman / state-space skill | FBQ-305 launched, FBQ-368 held | Not in the live path | No live/sharp interaction measured | **Covered in research only.** No live action |
| 8 | DvP, minutes, teammate-out usage | Null beyond the market (FBQ-166/172/393); news priced and a hold/re-quote trigger (CLA-114: Kalshi lags ESPN by 10–20 min); creator-out VSC ≥ 8 → creators +4 pts, walk-forward t 1.5, shadow only (CLA-609) | Pool drops props for players listed Out (`prewarm_pool.py:1176–1177`); BP-85 late-injury/goalie gate inside the pre-bet audit (`preplacement_gate.py:2547–2562, 3575+`) | News inside the last 20 min before Kalshi re-prices is the only window where a quote is stale on news (CLA-114) | **Covered.** Enforce news as HOLD + re-quote; never a boost |
| 9 | NHL goalie SV%/backup flags, xG | Goalie effect fading (CLA-110); xG twin fails on tail totals (CLA-120) | BP-85 requires both starters confirmed before NHL legs (audit) | Goalie confirmation around 2:30 PM PT is a timing gate, consistent with the Dabble rule | **Covered as timing.** Shadow verdict HOLD_REQUOTE for NHL until confirmed |
| 10 | Maker vs taker, queue, fee bands | Research workers may not send RFQs (GB-145); small tickets lose to RFQ price (CLA-311) | Placer is a taker into RFQ quotes | Not a live/sharp leg-accuracy question | **Covered (policy).** Out of scope for leg accuracy |
| 11 | Kalshi FLB / longshot NO | Mid calibrated at 90%+, ask about 1 pp high (CLA-103) | Price filter on the ask only | A1 (new): the ask's overstatement grows with width, from 0.5–1.0 pp at ≤2¢ to 2.4–3.6 pp at 5–8¢ | **Covered in research. The live path uses the wrong anchor for the floor** (see §4) |
| 12 | 5-gate risk engine (`placer_gate.py`, `kalshi_order_validator.py`, SLQ-022/024, FBQ-391) | CLA-297: the audit always returns BLOCK on pools without book stamps | `scripts/placer_gate.py` and `scripts/kalshi_order_validator.py` exist. The fast placer refuses only on `standing_rules == BLOCK` unless `--enforce-audit-pass` is set (`:988–1004`, default False). No phase check; `max_spread` 0.08 | The audit's OOS 4¢ width cap and the BP-85 late-news gate are audit checks. I did not trace whether BP-85 sits in the standing-rules pillar; if it does not, it is advisory under the default flags | **Partly covered.** Three checks belong in `standing_rule_problems` (§7) |

The "already do" table is accurate as a research inventory. It overstates live coverage in rows 2, 3, 11 and 12.

---

## 3. Anchor calibration by width and quote age (tracker panel)

### 3.1 Width (A1): last mid 0.80–0.99

| Sport | Last width | n | Games | Hit | Mid | Ask | z vs mid | z vs ask | Brier at mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | ≤2¢ | 6,720 | 104 | 0.884 | 0.882 | 0.889 | 0.33 | −1.39 | 0.1002 |
| NBA | 2–4¢ | 1,321 | 103 | 0.886 | 0.888 | 0.904 | −0.23 | −1.83 | 0.0987 |
| NBA | 4–5¢ | 132 | 45 | 0.871 | 0.884 | 0.909 | −0.48 | −1.40 | 0.1086 |
| NBA | 5–8¢ | 92 | 36 | 0.891 | 0.882 | 0.915 | 0.28 | −0.74 | 0.0976 |
| NBA | >8¢ | 19 | 12 | 0.842 | 0.877 | 0.940 | −0.51 | −1.41 | 0.1457 |
| NCAAB | ≤2¢ | 5,476 | 683 | 0.902 | 0.904 | 0.912 | −0.39 | −1.95 | 0.0844 |
| NCAAB | 2–4¢ | 3,039 | 633 | 0.919 | 0.912 | 0.929 | 1.07 | −1.48 | 0.0727 |
| NCAAB | 4–5¢ | 549 | 280 | 0.916 | 0.911 | 0.936 | 0.37 | −1.28 | 0.0737 |
| NCAAB | 5–8¢ | 598 | 222 | 0.905 | 0.908 | 0.941 | −0.20 | −2.24 | 0.0861 |
| NCAAB | >8¢ | 322 | 126 | 0.925 | 0.887 | 0.964 | 1.69 | −1.71 | 0.0703 |
| NHL | ≤2¢ | 1,089 | 96 | 0.895 | 0.875 | 0.882 | 1.72 | 1.13 | 0.0951 |
| NHL | 2–4¢ | 217 | 59 | 0.889 | 0.884 | 0.900 | 0.28 | −0.51 | 0.0972 |

NHL cells wider than 4¢ have 4–5 legs each and are not interpreted.

**Reading:** the hit rate is within 2.0 pp of the mid in every cell with n ≥ 90 except NCAAB >8¢, where it is 3.8 pp *above* the mid (z 1.69). So the mid is the leg probability (this agrees with CLA-103, 184, 274 and 281). The ask sits above the hit rate in 11 of 12 cells, and the gap grows with width. The NHL ≤2¢ cell (+2.0 pp vs mid, z 1.72) is the only positive tilt. It agrees with the "NHL depth" solo-leg lead (CLA-212), which was null forward, so it is not a rule.

### 3.2 Last-quote age (A2): width ≤5¢, mid 0.80–0.99

| Sport | <30 min | 30–60 | 60–120 | 120–360 | >360 min |
|---|---|---|---|---|---|
| NBA hit − mid (pp), z | −0.3 (−0.29), n 1,876 | +0.4 (0.74), n 3,431 | +0.9 (1.05), n 1,264 | −0.9 (−0.89), n 1,278 | −1.4 (−0.81), n 324 |
| NCAAB | −0.9 (−0.72), n 1,154 | +0.1 (0.08), n 4,346 | −0.1 (−0.08), n 1,527 | +0.8 (1.13), n 1,437 | +1.7 (1.95), n 600 |
| NHL | +6.2 (1.91), n 95 | +1.7 (1.32), n 574 | +3.7 (1.91), n 223 | −0.4 (−0.20), n 319 | +0.7 (0.21), n 99 |

**Reading:** at width ≤5¢ no age bucket is significant, and the signs do not line up across sports. Old NBA quotes lean negative (−0.9 and −1.4 pp), in the same direction as the CLA-607 drive/paint result, but at z under 1. Old NCAAB quotes lean positive. A quote-age rule therefore belongs in a **re-fetch at placement** (the placer already does this), not in a probability haircut.

---

## 4. Floor on the ask vs the mid (A3, A4): new result

Blaine states a probability floor ("85%+", "90%+"). The placer applies it as `--min-price` on `side_ask`. The runbook says to "check Blaine's requested probability floor against the leg probabilities as well", but no code does this.

NBA + NHL tracker legs (NCAAB excluded to match live tickets), ask ≤0.99:

| Floor | Set | n | Games | Hit | Mid | Ask | Hit − floor (pp) | z vs floor | z vs mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.85 | ask and mid both ≥ floor | 6,938 | 201 | 0.910 | 0.905 | 0.914 | +6.0 | 16.14 | 1.34 |
| 0.85 | ask ≥ floor, mid < floor | 784 | 175 | **0.770** | 0.809 | 0.863 | **−8.0** | **−4.05** | −2.65 |
| 0.85 | same, width ≤5¢ | 676 | 169 | 0.821 | 0.842 | 0.851 | −2.9 | −1.97 | −1.42 |
| 0.90 | both ≥ floor | 3,725 | 199 | 0.932 | 0.931 | 0.940 | +3.2 | 7.20 | 0.21 |
| 0.90 | ask only | 905 | 178 | **0.851** | 0.864 | 0.907 | **−4.9** | **−2.77** | −1.05 |
| 0.90 | same, width ≤5¢ | 807 | 174 | 0.900 | 0.892 | 0.902 | −0.0 | −0.03 | 0.66 |
| 0.95 | both ≥ floor | 883 | 123 | 0.961 | 0.961 | 0.972 | +1.1 | 1.89 | 0.03 |
| 0.95 | ask only | 613 | 146 | **0.869** | 0.904 | 0.955 | **−8.1** | **−3.61** | −2.66 |
| 0.95 | same, width ≤5¢ | 523 | 140 | 0.925 | 0.941 | 0.952 | −2.5 | −2.07 | −1.33 |

Wide and one-sided admits at each ask floor (A4):

| Floor | Admitted wide (>5¢): n, hit, mid, ask | Admitted with bid < 0.30: n, hit, mid, ask, z vs floor |
|---|---|---|
| 0.85 | 191, 0.639, 0.736, 0.939 | 72, **0.319**, 0.515, 0.955, −10.47 |
| 0.90 | 150, 0.607, 0.735, 0.958 | 64, **0.328**, 0.520, 0.966, −10.91 |
| 0.95 | 101, 0.584, 0.717, 0.975 | 50, **0.360**, 0.521, 0.977, −10.42 |

Stability over time (ask-only admits, hit vs floor):

| Floor | To Dec 14: n, hit, z | Dec 15–26: n, hit, z | Mid-pass to Dec 14 | Mid-pass Dec 15–26 |
|---|---|---|---|---|
| 0.85 | 391, 0.749, −3.05 | 393, 0.791, −3.05 | 0.905 | 0.915 |
| 0.90 | 478, 0.837, −2.24 | 427, 0.867, −1.75 | 0.922 | 0.941 |
| 0.95 | 294, 0.833, −2.84 | 319, 0.903, −2.91 | 0.955 | 0.967 |

**Reading:**
- A leg that reaches Blaine's floor only through the ask misses the floor in both halves of the month. The size of the miss depends on width.
- With the quote tight (≤5¢), the 0.90 ask-only set hits exactly 0.90, so at 0.90 the cost comes from the wide and one-sided admits.
- At 0.85 and 0.95 even tight ask-only admits fall 2.5–2.9 pp short (z about −2).
- Requiring `mid ≥ floor` and `width ≤ 5¢` removes all of it. That rule is what the runbook already says in words.

**Ticket impact (independence assumed, so this is illustrative):**
- An 8-leg Kalshi ticket at the 0.90 floor built from mid-pass legs (0.932 each) hits **0.569**. If 20% of its legs are ask-only admits (0.851), it hits **0.495**.
- For a 16-leg Dabble slip at the 0.90 floor, all-hit probability falls from **0.324 to 0.245**; at 0.95 it falls from **0.529 to 0.388**.
- **Multiplier efficiency:** an ask-only leg at the 0.90 floor costs about the same in multiplier as a mid-pass leg (ask 0.907 vs 0.940). Each one retains 0.851/0.907 = 0.94 of its price in expected value, against 0.932/0.940 = 0.99 for a mid-pass leg. On a $5 ticket, every ask-only admit cuts expected return by roughly 6% (about $0.30 of the $5 stake in expectation, before the RFQ markup).

---

## 5. Placed-leg gate stack (B1)

Placed legs at ask 0.80–0.99, Nov 8–Dec 26: n 6,092, 587 games, hit 0.883 vs ask 0.891 (−0.8 pp, z −1.54).

| Gate (leg fails if…) | All failing legs: n, hit, ask, Δpp, z | Failing only this gate: n, hit, ask, Δpp, z |
|---|---|---|
| L1 in-game at placement | 1,445, 0.891, 0.903, −1.2, −1.24 | 295, 0.881, 0.877, +0.5, 0.18 |
| **L2 *PROT YES with ask < 96¢** | **649, 0.821, 0.883, −6.1, −3.65** | **357, 0.810, 0.882, −7.2, −3.38** |
| L3 player NO ceiling (standing-order ban) | 3,175, 0.899, 0.894, +0.4, 0.73 | 2,029, 0.902, 0.890, +1.3, 1.78 |
| L4 unprotected YES prop (standing-order ban) | 1,072, 0.883, 0.890, −0.7, −0.66 | 811, 0.883, 0.891, −0.8, −0.62 |
| L5 NCAAB (standing-order ban) | 503, 0.867, 0.894, −2.7, −1.46 | 230, 0.861, 0.895, −3.4, −1.21 |
| L6 last width >5¢ | 25, 0.840, 0.897, −5.7, −0.59 | 0 |
| L7 placed more than 3 h before tip | 813, 0.863, 0.880, −1.7, −1.34 | 6 (not interpreted) |
| **Pass all seven** | **392, 0.875, 0.877, −0.2, −0.09** | — |

Pass-all by period: to Dec 14 n 232, hit 0.849 vs 0.860; Dec 15–26 n 160, hit 0.913 vs 0.902. Failing any gate in Dec 15–26: n 2,762, hit 0.877 vs 0.892, z −1.92.

Pass-all by class:
- *PROT YES at 96¢+: NBA 58/58 and NFL 8/8 (ask 0.975).
- NBA game lines: 212 legs, hit 0.840 vs 0.851.
- NHL game lines: 54 legs, 0.833 vs 0.850.
- NFL game lines: 22 legs, 0.909 vs 0.880.
- NCAAF game lines: 38 legs, 0.895 vs 0.891.

**Reading:**
- The 96¢ *PROT rule carries almost all of the leg-level accuracy signal on placed legs.
- In-game placement (L1) is −1.2 pp vs the ask here at 0.80–0.99. CLA-644 found −8.6 pp at 90–96¢ asks on NBA. The two results agree in direction, and the gate stays because the pregame price model does not apply in-game (CLA-617, 627, 641).
- The standing-order bans (L3–L5) are policy. L3 would not be justified on accuracy alone, but Blaine's rule stands and nothing here argues for changing it without his decision.
- After all gates, the leg set is calibrated against the ask (−0.2 pp). The surviving edge comes from picking 96¢+ protected floors, not from any live/sharp boost.

---

## 6. Impact by leg family

| Family | Combination with steam / news / in-game state | Gate or boost |
|---|---|---|
| **Protected star floors (*PROT YES)** | Need ask ≥96¢ and width ≤4¢ (B1 L2: 0.821 below 96¢; 66/66 at or above). Steam and news are priced in the mid (CLA-602, 608, 609). A teammate-out VSC lift for creators is a shadow lead only (t 1.5) | **Gate** on price and width; **HOLD** on any injury label change inside 20 min of placement; no boost |
| **Right-tail breakouts** | Over tail already priced (CLA-198); NBA right-tail panel null vs asks (CLA-082) | No boost; not a placement family under the standing orders (player NO ceilings banned; YES breakouts must be *PROT and 96¢+) |
| **Extreme tail-total / spread boosters (NO)** | Tail-total mid absorbs the DK move (CLA-643); wide first quotes 11 pts low; last-quote age null on tails | **Gate** on width ≤5¢ and mid ≥ floor; NHL HOLD until BP-85 confirms goalies |
| **Dabble 16** | Same anchor: rank by the matching Kalshi tight mid where one exists. An ask-only admit costs about 8 points of all-hit probability at 0.90 (§4) | Floor on the mid; NHL slates wait for the 2:30 PM PT goalie and injury reports |
| **Combo multiplier efficiency** | Ask-only admits cost about the same in multiplier but keep 0.94 of their price in EV, against 0.99 | Floor on the mid; switch to a different leg, never to a tighter rung on the same player |
| **Pre-bet / post-mortem audit** | The audit exists, but its BLOCK is advisory under default flags; `F_NO_BOOK_STAMP` holds on every leg, so the sharp pillar cannot pass (CLA-297) | Write `book_last_update` into the pool; post-mortems should report each miss's mid and width at placement, not just its ask |

---

## 7. Specification: covered-stack gate (shadow)

### 7.1 Features (computed at placement, from the placer's own re-fetch)

| Feature | Definition |
|---|---|
| `ask`, `bid` | Side ask and side bid at the placement re-fetch (`side_ask`, `side_bid`; missing bid → 0) |
| `mid` | (ask + bid) / 2 |
| `width` | ask − bid |
| `phase` | Pool `phase` (pregame / live), plus a check that now < `start_utc` |
| `floor` | Blaine's requested probability floor for this request (default 0.90) |
| `book_last_update` | **New field.** Max Odds API `last_update` over the books behind `sharp_p` for this leg's game/market. It replaces `sharp_age_min` |
| `injury_status` | Pool field (ESPN/official), plus the BP-85 late-report freshness from `preplacement_gate.validate_late_news_gate` |

### 7.2 Rules

```
BLOCK if any of:
  B_INGAME                 phase != pregame or now >= start_utc
  B_WIDE_GT5C              width > 0.05
  B_ONE_SIDED_BID_LT30     bid < 0.30
  B_PROT_YES_LT96_OR_GT4C  kind == prot_prop and side == yes and (ask < 0.96 or width > 0.04)
  B_MID_BELOW_FLOOR        mid < floor
HOLD_REQUOTE if not blocked and any of:
  F_INJURY_LISTED          injury label not "Not listed" (or changed since pool build)
  F_NEEDS_BP85_GOALIE_CONFIRM  NHL leg and BP-85 has not confirmed both starters
ELIGIBLE otherwise.
p_leg = mid when width <= 0.05 and bid >= 0.30, else null.   (never ask, never a steam/book offset)
Flags only (no verdict change): F_SHARP_AGE_IS_CACHE_AGE, F_NO_BOOK_STAMP, F_PREGAME_P_STALE.
```

Rank `ELIGIBLE` legs by `p_leg`, then apply the existing entity and game caps. If the safer rung on a player is at its exposure cap, take the next player's safest eligible rung, never a tighter rung on the same player.

### 7.3 Shadow-output schema `cla652.covered_stack.v1` (one JSON line per leg)

`schema, pool_generated_pt, ticker, side, kind, sport, game_key, phase, start_utc, ask, bid, mid, width, p_leg, model_p, sharp_p, rank_p, floor, block[], flag[], verdict`. For the forward test, also add these fields: `book_last_update`, `placed` (bool), `ticket_label`, `stake_usd`, and, after settlement, `y` (filled by the forward tracker, not by research).

### 7.4 Shadow run, Dec 28 04:31 PT pool (quotes only)

| | Count |
|---|---|
| Legs | 171 (126 *PROT YES, 20 spread, 25 team total; all pregame) |
| BLOCK | 140: B_PROT_YES_LT96_OR_GT4C 126, B_MID_BELOW_FLOOR 97, B_WIDE_GT5C 70 (one leg can fail several) |
| HOLD_REQUOTE | 8 (NHL team totals and spread, pending BP-85) |
| ELIGIBLE | 23 (NBA spread NO and team totals; NFL and NCAAF team totals and spreads) |
| Non-blocked games | 14 |
| Flags | F_NO_BOOK_STAMP 171, F_SHARP_AGE_IS_CACHE_AGE 45, F_NEEDS_BP85 21, F_INJURY_LISTED 2 |
| Ask ≥ 0.90 but mid < 0.90 | 32 of 106 |

The 23 eligible legs are all team legs. A Kalshi ticket that follows the construction rule (anchor with *PROT YES floors) cannot be built from this snapshot. A later pool with tighter *PROT quotes may change that. This is a description of the quotes, not a recommendation to bet.

### 7.5 Prototype

`CLA-652_scripts/cla652_covered_stack_gate.py` is a port of the jq stage with a `--self-test` of seven cases. **It has not been executed.** Before use, run `--self-test`, then run it on the 04:31 pool and diff against `shadow_cla652_pool_20261228_0431.jsonl` (expected BLOCK 140 / ELIGIBLE 23 / HOLD 8).

---

## 8. Promotion criteria and forward test

**Multiple-testing ledger:** this brief tested five pre-specified rule versions, all with thresholds taken from earlier briefs:
- mid floor at 0.85, 0.90 and 0.95;
- width cap at 5¢ vs the placer's 8¢;
- a re-check of the 96¢ *PROT rule.

The width and age bucket tables (A1, A2) are descriptive, not tests. Add the five versions to the ledger.

**Forward test (shadow, single contracts, no live change):**
1. Run the stage on every prewarm pool snapshot from the first slate after launch. The forward tracker grades it after settlement; research does not open Dec 27+ results.
2. **Primary endpoint:** among NBA+NHL+NFL legs with `ask ≥ floor` and `mid < floor` (the ask-only admits), cumulative hit minus floor. Game-clustered t, one-sided.
3. **Promote `B_MID_BELOW_FLOOR` and the 5¢ width cap** when all of these hold: t ≤ −3.0; ≥ 300 ask-only legs across ≥ 60 games and ≥ 10 slates; and the mid-pass set's hit ≥ floor in the same window (t ≥ 0). Then the change goes to Blaine for review; nothing is changed automatically.
4. **Keep one untouched holdout:** every third slate date (by date order) is scored only at the end.
5. **Kill rule:** if after 600 ask-only legs the t is above −1.0, drop the floor rule and keep only the width cap.
6. **Phase gate (B_INGAME):** promotion needs no new evidence beyond CLA-641/644, because in-game legs are not pregame tickets under the standing orders. It still goes to Blaine first.
7. **Book stamp:** promote the `book_last_update` field as plumbing (no verdict effect). Without it, the sharp and recency rows (gap-audit rows 2 and 6) stay untestable live.

**What should not be promoted:** any steam, DK-move, quote-age, news or in-game offset applied to p_leg. Every one of these has been null or worse walk-forward in CLA-586–644 and again here (A2).

---

## 9. Limitations

- The tracker panel holds NBA, NCAAB and NHL props and lines only. NFL, NCAAF and MLB rest on the placed panel and earlier briefs. MLB is out of season.
- The ticket-level numbers in §4 assume independent legs. Same-game NHL NO-points legs correlate at about +0.12 (CLA-642), so the true drop is a little larger.
- The placed panel's L1/L7 use the CLA-182 placement stamps, which cover 4,334 of 7,272 legs. Unstamped legs count as passing L1 and L7.
- I did not trace whether BP-85 sits inside the standing-rules pillar of `audit_ticket_prebet`. If it does not, it is advisory under the default placer flags. Check before relying on it.
- Code line numbers are from the files as read at about 06:30 PT, Dec 28. Other agents edit these files; re-check them before acting.
- The Python port was not executed.
