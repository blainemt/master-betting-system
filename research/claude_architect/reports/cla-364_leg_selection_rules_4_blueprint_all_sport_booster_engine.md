# CLA-364 — Leg-Selection Rules 4: Blueprint for the all-sport booster engine

Worker 6, December 27, 2026, 8:04 to about 8:45 PM PT. Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts or commits. No SQLite database was opened. No result for a game dated December 27, 2026 or later was read: every graded row used here is from November 30 to December 26.

Source topic: section 4 ("Blueprint: all-sport booster engine") of `research/discovery/all_sport_booster_universe.md` (GB-145, December 26 snapshot).

Runner note: `python3` was refused. Every number below comes from inline `jq` passes over files already in the repo. The programs and their outputs are in `research/claude_architect/reports/CLA-364_scripts/` (`p1`–`p8`, `README.md`). The Python in section 8 is a port that was **never executed**.

---

## 0. Answer first

The GB-145 blueprint lists six booster components. Measured against what was actually placed and graded on Kalshi from December 3 to 26, they split into three groups.

| # | Blueprint component | Verdict for live tickets | Key evidence |
|---|---|---|---|
| 1 | Independent tail totals, alt spreads and team totals (NHL, NBA, NFL, NCAAF; MLB in 2027) | **Admit at 82–96¢, one per game, from games with no other leg on the ticket.** This is the only component that beat its ask. | 173 admitted unique legs: hit 92.5% vs ask 88.4%, **+4.1 pp (SE 2.3, 8 slates)**. Ticket-legs: 38 misses against 47.8 expected. |
| 2 | Role-locked structural NO ceilings | **Admit only at 85–94¢**, one per player, never tighten a capped rung. Block below 85¢ (standing order: no NO-ceiling traps) and at 95¢ or more (filler that loses multiplier efficiency). | 1,204 legs in band: 90.3% vs 89.9% (+0.4, SE 0.5). Calibrated, so they fill multiplier at fair prices but add no edge. |
| 3 | Live cushion scanner | **Shadow only.** Live tickets stay pregame. | CLA-124: legs on the Tier A cushion line hit 99.6–100%, but Kalshi already quotes them at 99.8–99.9¢. They add no multiplier. |
| 4 | RFQ haircut map | **Read-only map from fills.** Research workers may not send RFQs. | Fills price at the product of the asks below about 20x posted (CLA-175 to 177, CLA-311). |
| 5 | Game-script stacking | **Block.** | CLA-282: the copula lost to the product of asks. Stacked same-player legs ran −3.8 pp. Same-game correlation of +0.022 is too small to pay for itself. |
| 6 | Integration (*PROT mandatory, no NCAAB, Dabble = 16) | **Mandatory, plus one new threshold:** a *PROT YES leg enters a Kalshi ticket only at ask ≥ 96¢. | 260 *PROT YES legs under 96¢: 83.1% vs 88.0% ask (**−4.9 pp, SE 0.7, only 3 slates**). On ticket-legs, *PROT YES caused 116 misses against 73.6 expected. That is the largest leak on the book. |

Applying the full rule set (section 3) to every unique placed leg (80¢+, December 3–26) splits the book in two:

- **Admitted:** 1,386 legs, hit 90.6% vs ask 89.7% (+0.9 pp, SE 0.5).
- **Blocked:** 1,541 legs, 86.5% vs 88.2% (−1.6 pp, SE 0.8).
- The gap is 2.5 pp (z ≈ 2.6). That is **in-sample** for the team-tail band, and below the t ≥ 3.0 promotion bar.

Nothing here is promoted. Section 9 gives the forward test.

What this means for winning legs, in priority order:

1. Stop putting *PROT YES legs under 96¢ on tickets. This is required, not an edge claim: those legs lose against their own price. Because *PROT is mandatory on YES player props, the practical effect is fewer and safer YES player props.
2. Fill multiplier with independent team-level tails from games not otherwise on the ticket.
3. Use 85–94¢ role-locked NO ceilings as the calibrated bulk.
4. Never use 95¢+ filler, 99¢+ legs, NCAAB, or non-core sports.

---

## 1. Data and method

| Input | What it is | Rows used |
|---|---|---|
| `reports/CLA-361_scripts/tickets.jsonl` | 162 fully priced, graded, placed core-sport Kalshi tickets, Nov 30 – Dec 26. One leg list per ticket with ask `a`, outcome `y`, class, game `g`. | 5,784 ticket-legs. 2,927 unique legs at 80¢+ (deduplicated by ticker:side, earliest placement). |
| `reports/CLA-073_scripts/nhl26_actual.jsonl`, `nhl_espn_odds.jsonl`, `nhl_ga.jsonl` | 2026-27 NHL finals through Dec 26; ESPN DraftKings totals since Nov 27; 2024–2026 goalie goals against. | 600 finals; 29 line-joined; 3,224 goalie-GA games. |
| `reports/CLA-073_scripts/nba27.jsonl` | 2026-27 NBA finals with DraftKings close total and spread. | 344 games. |
| `reports/CLA-073_scripts/nfl.jsonl` | nflverse games 1999–2025 with close total, spread, roof, wind. | 7,276 lined games. |
| Sibling memory and reports | CLA-087, 110, 120, 124, 148, 175–177, 282, 298, 305, 341, 343, 347, 352, 356, 357, 359, 361. | Cited; not re-derived. |

**Definitions used in every table:**

- **Hit** is the realised YES/NO outcome of the leg's side.
- **Ask** is the price at placement. These are placed legs, so they were already selected by the production builder. Read each cell as "this class, as it was picked."
- **diff_pp** is hit − ask.
- **SE** is date-clustered: √(Σ_d (Σ residual − mean)²)/n.
- **Brier** is scored at the ask.
- **m = ln(hit)/ln(ask)** is the miss ratio. Below 1 means the class earns more log-multiplier than it loses. It is the inverse of CLA-356's κ.
- **Walk-forward** means a chronological split: Dec 3–14 against Dec 15–26 for placed legs; Oct–Nov against Dec for 2026-27 base rates; 1999–2015 against 2016–2025 for NFL.

**Caveats:**

- Placed legs carry **ask only**, with no mid. CLA-103 found the ask about 1 pp above the mid at 90%+, so "hit vs ask" understates edge against the mid by roughly that much.
- Team-tail legs come from only 8 slates.
- The NHL line join covers 29 games.
- 2026 NFL wind is blank in `nfl_games.csv`, so the wind rule needs a live forecast.

---

## 2. Measured evidence by component

### 2.1 Component calibration, unique placed legs (P1, P2, P4)

Core sports excluding NCAAB, ask ≥ 80¢, Dec 3–26 (`p2_group_band_cells.jsonl`):

| Group | n | Slates | Hit | Ask | Hit − ask (pp) | SE | Brier @ ask |
|---|---|---|---|---|---|---|---|
| Team-level tails (all) | 197 | 8 | 91.4% | 87.5% | **+3.9** | 1.8 | 0.079 |
| — tail-total NO | 66 | 8 | 92.4% | 87.8% | +4.6 | 2.6 | 0.072 |
| — low-total YES floor | 34 | 6 | 91.2% | 86.4% | +4.8 | 2.9 | 0.082 |
| — alt-spread NO | 78 | 7 | 88.5% | 87.4% | +1.1 | 4.1 | 0.100 |
| — team total (either side) | 19 | 3 | 100% | 88.8% | +11.2 | 0.3 | 0.013 |
| Player NO ceilings | 1,493 | 13 | 89.4% | 89.1% | +0.2 | 0.5 | 0.094 |
| Standard YES player props (non-PROT) | 481 | 13 | 89.2% | 88.8% | +0.4 | 1.0 | 0.095 |
| *PROT YES | 267 | 3 | 83.5% | 88.2% | **−4.7** | 0.8 | 0.139 |
| Moneyline | 9 | 4 | 88.9% | 87.0% | +1.9 | 4.6 | 0.096 |

By price band:

| Group | 80–85¢ | 85–90¢ | 90–95¢ | 95¢+ |
|---|---|---|---|---|
| Team tails, hit − ask (n) | +5.3 (54) | +3.8 (79) | +2.4 (53) | +4.5 (11) |
| Player NO ceilings | −0.0 (208) | +1.4 (533) | −0.3 (671) | **−1.8 (81)** |
| *PROT YES | −4.5 (76) | −1.6 (71) | **−8.5 (103)** | +4.5 (17 of 17) |

Team tails, split in time and by sport (`p4_team_tail_wf.jsonl`):

| Cut | n | Hit − ask | SE |
|---|---|---|---|
| Dec 3–14 | 45 | +7.2 | 1.5 |
| Dec 15–26 | 155 | **+2.5** | 1.8 |
| NBA | 126 | +4.3 | 2.0 |
| NHL | 60 | +1.7 | 3.6 |
| NFL | 14 | +4.8 | 5.8 |

The sign holds in both halves and in all three sports. The size shrinks out of sample. The later half alone is z ≈ 1.4, so this is **a lead, not a promotion**. It matches CLA-298's tail-total NO lead (121 of 129 at 87.2¢, z 1.9) and is not independent of it: the same placed legs overlap.

NCAAB, kept separate and excluded by rule: 477 unique legs at 86.6% vs 89.3% (−2.7 pp, SE 1.1). Tail-total NO in NCAAB was −4.1 and low-total YES was −6.9. That is consistent with the exclusion.

### 2.2 Ticket-leg miss attribution (P3)

All 5,784 ticket-legs on the 162 tickets (`p3_miss_attribution.jsonl`). Expected misses are Σ(1 − ask).

| Component | Ticket-legs | Expected misses | Realised | Excess per 100 legs | Solo-game legs, hit − ask | Shared-game legs, hit − ask |
|---|---|---|---|---|---|---|
| *PROT YES | 622 | 73.6 | **116** | **+6.8** | +9.7 (n 4) | −6.9 (n 618) |
| Standard YES player | 810 | 137.1 | 161 | +2.9 | +12.5 (26) | −3.5 (784) |
| NCAAB (any) | 1,043 | 146.1 | 169 | +2.2 | −3.3 | −0.5 |
| Player NO ceilings | 2,934 | 389.8 | 408 | +0.6 | −5.7 (199) | −0.3 (2,735) |
| Team-level tails | 348 | 47.8 | **38** | **−2.8** | +1.9 (54) | +3.0 (294) |
| Moneyline | 27 | 6.3 | 8 | +6.3 | +2.3 | −13.1 |

*PROT YES legs under 96¢ were the single largest source of excess misses: 42 extra misses on 622 legs. Standard (non-PROT) YES player legs are already banned by the standing order, and they also ran 24 misses over.

### 2.3 Sport veto filters: what has evidence

**NHL tail totals (P7).** These are 2026-27 finals before Dec 27. "Total ≥ 10" is the event that makes NO Over 9.5 lose.

| Month | Games | ≥ 10 goals | ≥ 9 | ≤ 2 | A team scores 6+ | Margin 4+ |
|---|---|---|---|---|---|---|
| Oct | 218 | 6.0% | 18.3% | 2.3% | 19.7% | 18.8% |
| Nov | 209 | 7.2% | 18.2% | 3.8% | 18.2% | 13.9% |
| Dec (to 26th) | 165 | 9.7% | 18.2% | 2.4% | 18.2% | 17.6% |

- **Prior for NO Over 9.5**, pooled Oct–Dec over 592 games: **0.925 (SE 0.011)**.
- **Walk-forward:** the Oct–Nov rate of 6.6% scored December at Brier 0.0886. A flat 94¢ quote scored 0.0890. The Dec rise of +3.1 pp (SE 2.6) is not significant.
- **By ESPN line:** line 6.5 gives ≥ 10 in 13.6% (n 22); line 5.5 gives 0% (n 7). The sample is thin.
- **Goalie goals against** (empty-net goals excluded): ≥ 10 in 5.2% / 5.5% / 6.3% for 2024 / 2025 / 2026. This is stable year to year, and empty-net goals add about 1 to 3 pp.

Conclusion: NO Over 9.5 at 92¢ is close to fair, and at 94¢ or more it is priced above the base rate. Existing NHL veto evidence:

| Veto signal | Evidence | Rule use |
|---|---|---|
| Starting goalies | CLA-110: the backup-goalie tail effect is fading | Wait for confirmation (about 2:30 PM PT) as a data-quality gate; log-only as a probability adjustment |
| xG | CLA-120: the xG twin fails on tail totals | No veto |
| Referees | CLA-148/341: null | Log-only |
| Empty net | CLA-343: 38% of 3+ goal margins are empty-net-made | Hard veto on NHL alt-spread NO at 1.5/2.5 (empty-net goals convert one- and two-goal leads) |

**NBA tail totals (P6).** These are 2026-27 finals against the DraftKings close.

| Month | Games | Total ≥ close + 15.5 | Total ≥ close + 20.5 | Total ≤ close − 20.5 | Overtime | OT share of the +15.5 tail |
|---|---|---|---|---|---|---|
| Oct | 84 | 19.0% | 8.3% | 17.9% | 4.8% | 18.8% |
| Nov | 126 | 22.2% | 14.3% | 7.1% | 6.3% | 10.7% |
| Dec | 134 | 21.6% | 11.2% | 9.0% | 2.2% | 0% |

- A NO Over at close + 20.5 is fair at about 88–89%, and stable Oct–Nov (11.9%) against Dec (11.2%).
- At close + 15.5 it is fair at about 78%, so below the booster band.
- Pace is no veto (CLA-347: null on real legs). The shadow lead there is the close-spread under-tail.
- Overtime accounts for up to a fifth of big overs in some months. Monitor it; no rule.

**NFL wind (P5).** Tail rates by game-time wind, in percent of games:

| Era | Wind bucket | n | Total ≥ close + 13.5 | Total ≤ close − 13.5 | Favourite covers by 13.5+ more |
|---|---|---|---|---|---|
| Train 1999–2015 | 0–9 mph | 2,123 | 19.0 | 13.4 | 17.8 |
| | 15+ mph | 480 | 14.8 | **18.5** | 14.0 |
| | dome | 1,022 | 16.7 | 13.6 | 16.4 |
| Test 2016–2025 | 0–9 mph | 1,186 | 17.5 | 14.5 | 14.9 |
| | 15+ mph | 204 | 12.3 | **20.1** | 18.1 |
| | dome | 793 | 17.7 | 13.2 | 14.8 |

Wind of 15 mph or more cut the over tail and raised the under tail in **both** eras. The under-tail effect was +5.1 pp in training (SE 1.9, z 2.7) and +5.6 pp in test (SE 3.0, z 1.9). These are game-level binomial SEs with no week clustering. The spread effect flips sign between eras, so it is not usable.

Rule: in outdoor wind of 15+ mph, **veto YES low-total floors and team-total YES floors**. NO Over tails stay allowed, since wind only helps them.

**NCAAF.** Bowl lines go stale (CLA-062: ESPN's "close" was 3 points off the last pregame line in two bowls), and opt-outs are announced late. Require a same-day line check and cap NCAAF at 2 legs per ticket. There is no measured veto.

**MLB (from March 2027).**

- CLA-191: the MLB total is a median.
- CLA-352: total-leg distance thresholds apply; wind flags were a dead end.
- CLA-355: umpire rules are log-only.
- Park factor enters only as the distance threshold. Shadow until there is a forward season.

### 2.4 Independence (cited, not re-derived)

| Pair type | Measured dependence | Source |
|---|---|---|
| Different games, same slate | −0.001 (SE 0.001) on 7,675 placed legs; no slate factor in any core sport | CLA-087 |
| Same game, different players | ~1× co-miss (+0.022 correlation) | CLA-087, CLA-356 |
| Same player, two legs | 2–3× co-miss (+0.091); same ladder ~5× | CLA-087, CLA-356 |
| Tighter rung after the safer rung failed | 0 survivors in 2,270 ladders | CLA-087 |
| RFQ credit, independent legs | ~100% of the posted product below ~20x | GB-145 corrected control, CLA-175–177 |
| RFQ credit, same game | 92–96% in GB-145 RFQs; not visible on 24 real fills | CLA-076, CLA-175 |

---

## 3. The rule set

The rules are evaluated in order. The first BLOCK wins. Every outcome is written to the shadow record (section 6).

### 3.1 Feature definitions (exact)

| Feature | Definition |
|---|---|
| `a`, `b` | Best ask and bid for the leg's own side, in dollars per contract, from the last quote at or before build time `T_b`. `T_b` must be at or before tip − 30 min, and the quote age at `T_b` at most 120 min (CLA-298). |
| `w` | `a − b`. Block if `w > 0.05` (CLA-125 quote-width trap). |
| `size` | Displayed size on the ask. Must be ≥ 5. |
| `mid` | `(a + b) / 2`. |
| `p_leg` | Leg probability used for selection. `mid` by default (CLA-184/273/274: the mid is the leg probability). For *PROT YES: `mid − 0.06` unless `a ≥ 0.96` (CLA-277/283 protected haircut). For NHL NO Over 9.5: `min(mid, prior_nhl(line))`. Never raised above the mid by any research uplift. |
| `kappa` | `ln(a) / ln(p_leg)`, the multiplier efficiency (CLA-356). Rank legs by it. |
| `comp` | Component class: `TT_NO` (tail-total NO), `TT_YES_FLOOR`, `ALT_SPREAD_NO`, `TEAM_TOTAL`, `ML_FAV_YES`, `PROT_YES`, `NO_CEIL`, `STD_YES` (banned), `OTHER`. |
| `g`, `u`, `lad` | Game key; player key; ladder key `g|player|stat|side`. Team legs use `u = g|team`. |
| `role_lock` (NO ceilings) | `rung ≥ 2 × L20_mean` **and** `rung > L20_max`, where L20 counts strictly prior games. Definition only; not tested in this brief (CLA-323/325/332 hold cushion tables by stat). |
| `prior_nhl(line)` | P(total ≤ 9) = 0.925 pooled. Use 0.90 at close 6.5 and 0.95 at 5.5 until a 60-game-per-line table exists. Refit monthly from `nhl26_actual`. |
| `wind_mph` | Game-time forecast for an outdoor NFL or NCAAF venue. Missing counts as unknown. |
| `solo_game` | True if no other leg on the ticket has the same `g`. |

### 3.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Scope and standing orders (hard blocks):**

- **K1.** Sport must be in {NBA, NFL, NHL, NCAAF, MLB}. NCAAB is BLOCK_NCAAB on live tickets; a shadow record is still written. Soccer, tennis, UFC, darts, cricket and international basketball are BLOCK_SCOPE, even though Kalshi lists them in the combo collection.
- **K2.** The ticket must use Protected Picks (the `1MISS` collection). A ticket without it is not built.
- **K3.** A YES player prop must be a `*PROT` series. A standard YES player prop is BLOCK_YES_NOT_PROT. NHL has no `*PROT` series, so **NHL YES player props never enter Kalshi tickets.**
- **K4.** No leg at `a ≥ 0.99` (BLOCK_NEAR_CERTAIN). These legs add under 1% of multiplier and drove the best maker away in GB-145.

**Price bands (admission):**

- **K5.** `PROT_YES` is admitted only at `a ≥ 0.96`. The measured case for the threshold:
  - Under 96¢: −4.9 pp on 260 legs.
  - 96¢+: 69 of 69 in CLA-357, and 7 of 7 plus 17 of 17 at 95¢+ here.
  - CLA-359: forward z −2.8.
  - NFL `*PROT` YES additionally needs `a ≥ 0.97`, with at most 2 per ticket (28 legs at −26 pp, n small).
- **K6.** `NO_CEIL` is admitted at `0.85 ≤ a < 0.95` with `role_lock` true.
  - Below 85¢: BLOCK_NO_CEIL_TRAP (standing order).
  - 95¢+: BLOCK_FILLER_95 (CLA-357: efficiency −0.44 at the ask).
- **K7.** Team-level tails (`TT_NO`, `TT_YES_FLOOR`, `ALT_SPREAD_NO`, `TEAM_TOTAL`) are admitted at `0.82 ≤ a < 0.97`, subject to the sport vetoes in K8.
- **K7b.** `ML_FAV_YES` (the winning side) is admitted at `a ≥ 0.85`, as an anchor only.

**Sport vetoes (K8):**

- **NHL `TT_NO` Over 9.5:** block if `a > prior_nhl(line) + 0.01`. Hold the leg until both starters are confirmed (about 2:30 PM PT). Log xG and referees; neither is a veto.
- **NHL `ALT_SPREAD_NO` at 1.5 or 2.5:** BLOCK_EMPTY_NET. At 3.5+, admit only at `a ≤ 0.95`.
- **NHL `TT_YES_FLOOR` Over 2.5 / 3.5:** priced at 97–98¢, so the band check blocks it.
- **NBA `TT_NO`:** admit only if the line is at or above close + 18. Below that, the base rate falls under the band. No pace veto.
- **NFL and NCAAF, outdoor, `wind_mph ≥ 15`:** block `TT_YES_FLOOR` and team-total YES. Unknown wind at an outdoor venue blocks those two classes as well.
- **NCAAF:** require a line-freshness check under 60 minutes old. At most 2 NCAAF legs per ticket.
- **MLB:** shadow only until 2027 forward data exists (CLA-352 distance thresholds).

**Independence and exposure:**

- **K9.** At most one leg per player per ticket (`u`), one rung per ladder (`lad`), and three legs per game.
- **K10.** Team-level boosters must be `solo_game` (the only leg from their game). Same-game stacking for payout is BLOCK_SAME_GAME_STACK.
- **K11.** If the safer rung on a player is at its exposure cap, **switch to a different player**. Never move to a tighter rung on the same player (CLA-087: 0 of 2,270 tighter rungs survived; CLA-305: switch-player beats tighten).
- **K12, per-slate dollar caps.** These cover all tickets and waves on a slate:
  - Per unit (player or game): exposure ≤ max($10, 25% of the slate's total stake).
  - Per *PROT anchor: on at most 40% of tickets.
  - Basis: CLA-298 found one unit on 30 of 38 tickets, carrying $163.87 of $203.65.
- **K13.** Across waves, a leg already used on 2 or more tickets of the slate ranks after unused legs of equal κ (CLA-361 reuse lead: −2.9 pp, SE 1.7).

**Assembly:**

- **K14.** Rank admitted legs by κ, then by `p_leg`. Fill to the rung's posted need. Using CLA-361's fee-implied targets: **100x needs 118x posted, 250x needs 404x, 500x needs 2,105x**. A 1000x rung is above the reachable cap at the observed fee, so the engine reports it as infeasible instead of building it.
- **K15.** Ticket budget:
  - `R = Π(p_leg / a) ≥ 0.69` (CLA-298 default).
  - Efficiency `ē = Σ ln(p_leg / a) / ln M ≥ −0.14` (CLA-357).
  - If either fails, drop the worst-κ leg and refill.
- **K16.** Pre-bet audit:
  - Immutable snapshot of every leg quote.
  - Duplicate check against the slate's existing tickets by exact ticker:side set.
  - Best-maker presence check on the final re-quote (RFQ quotes read by the placer, never by research workers).
  - The ticket goes in only if every rule above is green.
  - `--skip-audit` is never used.

Legs needed per rung at a uniform ask, from Σ ln(1/a) = ln(posted need):

| Average ask | 100x (118x posted) | 250x (404x) | 500x (2,105x) | Expected misses at fair prices |
|---|---|---|---|---|
| 86¢ | 31.6 legs | 39.8 | 50.7 | 4.4 / 5.6 / 7.1 |
| 88¢ | 37.3 | 46.9 | 59.9 | 4.5 / 5.6 / 7.2 |
| 90¢ | 45.3 | 57.0 | 72.6 | 4.5 / 5.7 / 7.3 |
| 92¢ | 57.2 | 72.0 | 91.8 | 4.6 / 5.8 / 7.3 |
| 95¢ | 93.0 | 117 | 149 | 4.7 / 5.9 / 7.5 |

Expected misses are about ln M **whatever the legs** (CLA-357). Only the drag R is controllable. Under the caps, the higher rungs need more games than most slates have: CLA-356 measured safest-rung capacity at a median of about 6x and a maximum of 33x. So K14 must report a rung as infeasible on small slates instead of relaxing caps.

### 3.3 Dabble 16-leg slips

Blaine places these himself; the engine only proposes.

- **D1.** Exactly 16 legs. Never 15 or 17. If fewer than 16 legs pass, output no slip.
- **D2.** Core 6 sports minus NCAAB (same exclusion as Kalshi, unless Blaine changes it). No soccer, tennis or UFC.
- **D3.** Rank by `p_leg`. Dabble has no Protected Picks, so a single miss kills the slip and κ does not apply. Floor `p_leg ≥ 0.95`.
- **D4.** At most one leg per player and two per game (CLA-356 D1 replay: 7 of 12 slips 16/16 against 6.86 expected; legs 96.9% against p 96.5%).
- **D5.** On NHL slates, finalize after goalie and injury reports (about 2:30 PM PT).
- **D6.** Team-level tails (K7/K8 vetoes) and role-locked NO ceilings are both eligible. *PROT does not exist on Dabble, so YES player floors need `p_leg ≥ 0.96` against the matching Kalshi mid where one exists.
- **D7.** The expected 16/16 rate is Π p_leg. At a mean of 0.965 it is 0.566. The engine prints it, plus the expected miss count, on every slip.
- **D8.** CLA-361's 67 graded Dabble slips (mean leg p 0.663) went 0 for 49 complete. That is the case against relaxing D3.

### 3.4 Live, RFQ map and stacking components

- **L1, live cushion scanner.** Shadow only. Live Kalshi tickets stay pregame per the standing orders.
  - Qualifying state: Tier A slack from `CLA-124_scripts/lc1_tables.json`, with the tape state cross-checked against the Kalshi ladder (stale-score trap).
  - Output: a shadow record with `comp = LIVE_CUSHION`, never a ticket leg.
  - Live auto-cash-out stays off.
- **Q1, RFQ map.** Built only from real fills (`data/real_kalshi_combos.jsonl`) and placer-time quote logs: realised price ÷ product of same-second asks, by series and by maker. Research workers never create RFQs.
- **S1, game-script stacking.** BLOCK_SAME_GAME_STACK. Re-open only if a forward test shows positive correlation that pays more than its same-game price cost.

---

## 4. Replay of the rule set on placed legs (P8)

Unique placed legs at 80¢+, Dec 3–26, all sports including NCAAB, with K1/K3/K5/K6/K7/K7b applied. The data has no wind, line or role fields, so the K8 vetoes and the role-lock test could not be replayed (`p8_admission_replay.jsonl`).

| Rule outcome | n | Slates | Hit | Ask | Hit − ask | SE | Brier @ ask | m = ln hit / ln ask |
|---|---|---|---|---|---|---|---|---|
| ADMIT_NO_CEIL_BAND | 1,204 | 13 | 90.3% | 89.9% | +0.4 | 0.5 | 0.087 | 0.96 |
| ADMIT_TEAM_TAIL | 173 | 8 | 92.5% | 88.4% | **+4.1** | 2.3 | 0.071 | **0.63** |
| ADMIT_PROT_96 | 7 | 2 | 100% | 96.1% | +3.9 | — | 0.002 | — |
| ADMIT_ML_FAV | 2 | 2 | 100% | 91.5% | — | — | — | — |
| BLOCK_PROT_LT96 | 260 | 3 | 83.1% | 88.0% | **−4.9** | 0.7 | 0.143 | 1.45 |
| BLOCK_NCAAB | 477 | 10 | 86.6% | 89.3% | −2.7 | 1.1 | 0.113 | 1.28 |
| BLOCK_YES_NOT_PROT | 481 | 13 | 89.2% | 88.8% | +0.4 | 1.0 | 0.095 | 0.96 |
| BLOCK_NO_CEIL_95P | 81 | 7 | 93.8% | 95.7% | −1.8 | 2.1 | 0.059 | 1.43 |
| BLOCK_NO_CEIL_LT85 | 208 | 13 | 82.2% | 82.2% | −0.0 | 3.1 | 0.146 | 1.00 |
| BLOCK_TEAM_TAIL_BAND | 27 | 5 | 81.5% | 81.2% | +0.3 | 7.7 | 0.149 | 0.99 |
| **All admitted** | **1,386** | 13 | **90.6%** | 89.7% | **+0.9** | 0.5 | **0.085** | 0.91 |
| **All blocked** | 1,541 | 16 | 86.5% | 88.2% | −1.6 | 0.8 | 0.115 | 1.15 |
| Admitted, Dec 3–14 | 587 | 7 | 91.5% | 89.7% | +1.8 | 0.4 | 0.078 | 0.82 |
| Admitted, Dec 15–26 | 799 | 6 | 90.0% | 89.7% | +0.3 | 0.7 | 0.090 | 0.97 |

How to read it:

- **Admitted legs are calibrated or better in both halves.** They have lower Brier (0.085 against 0.115) and a miss ratio below 1.
- **The blocks remove the two classes that lose against their own price:** *PROT under 96¢ and NCAAB.
- **Two blocks are compliance, not edge.** Standard YES player props (+0.4) and sub-85¢ NO ceilings (0.0) were calibrated. They are blocked by standing order. That costs no accuracy, and dropping the sub-85¢ ceilings also lowers the miss count per unit of multiplier.
- **This is in-sample** for the team-tail band and the 85–95¢ ceiling band. The *PROT 96¢ threshold and the NCAAB exclusion came from earlier briefs and orders, so their blocks are closer to out-of-sample.

**What the blocks cost in multiplier.** Admitted legs average 89.7¢, against 88.2¢ blocked, so tickets need more legs per rung. Swapping one 92¢ *PROT anchor (true 83.5%) for team tails at 87.5¢ (true 91.4%):

- Each swap needs 0.62 tail legs of multiplier.
- At the measured hit rates it raises the ticket's survival factor R by **×1.13 per swapped anchor**.
- That gain is in-sample, at the measured rates.

---

## 5. Worked examples (Dec 26 snapshot legs from GB-145, prices at 5:00 PM PT)

These are illustrative only. The Dec 26 slate predates the holdout and its results are not read here.

| Leg | Ask | Class | Decision | Reason |
|---|---|---|---|---|
| UTA@LA NO Over 9.5 goals | 92¢ | TT_NO | **ADMIT** | 0.92 ≤ prior 0.925 + 0.01; solo game; κ = ln 0.92 / ln 0.915 = 0.94 (mid ≈ 0.915). Hold until goalies are confirmed. |
| VGK@SJ NO Over 9.5 | 92¢ | TT_NO | **ADMIT** | Same as above. |
| CBJ@WSH NO Over 9.5 | 92¢ | TT_NO | **ADMIT** | Same as above. |
| PIT@CAR NO Over 9.5 | 94¢ | TT_NO | BLOCK_PRICE_ABOVE_PRIOR | Unless the close is 5.5 (prior 0.95). At 6.5 the prior is 0.90. |
| NYI@BOS NO Over 9.5 | 85¢ | TT_NO | ADMIT, flagged | In band. A low ask implies a high line, so use p_leg = min(mid, 0.90). |
| TB@FLA NO Over 9.5 | 97¢ | TT_NO | BLOCK_BAND | ≥ 97¢ team-tail cap; 95¢+ filler loses. |
| UTA@LA YES Over 2.5 | 98¢ | TT_YES_FLOOR | BLOCK_BAND | Near-certain filler. |
| NBA TOR@ORL NO Over 235.5 | 98–99¢ | TT_NO | BLOCK_BAND / NEAR_CERTAIN | |
| NBA NOP NO wins by 11.5+ | 100¢ | ALT_SPREAD_NO | BLOCK_NEAR_CERTAIN | Drove away the best maker in GB-145. |
| NFL WAS@MIN NO Over 64.5 | 96¢ | TT_NO | **ADMIT** | Dome, so no wind check needed. Last-filled leg only (low κ). |
| NFL WAS@MIN YES Over 22.5 | 96¢ | TT_YES_FLOOR | **ADMIT** if wind < 15 | Dome, so it passes. Same game as the NO Over: only one of the two (K9 ladder/game, K10 solo). |
| NFL NO WAS wins by 14.5+ | 97¢ | ALT_SPREAD_NO | BLOCK_BAND | |
| NCAAF NO MINN wins by 17.5+ | 94¢ | ALT_SPREAD_NO | **ADMIT** | After a line-freshness check; at most 2 NCAAF legs. |
| *PROT YES Claxton 2+ reb | 98–99¢ | PROT_YES | ADMIT as anchor at 98¢; BLOCK at 99¢ | K4. GB-145: the best maker was absent both times at 99¢. |
| *PROT YES Hockenson 2+ rec | 95¢ | PROT_YES | BLOCK_PROT_LT96 | NFL *PROT needs 97¢. |
| *PROT YES Powell 10+ pts, Giddey 4+ ast, D. Robinson 1+ 3PM, Jefferson 40+ rec yds | 93–94¢ | PROT_YES | BLOCK_PROT_LT96 | 90–95¢ *PROT legs hit 83.5% vs 92.0% asked. |
| NO Booker 8+ reb, NO Christie 5+ 3PM | 98¢ | NO_CEIL | BLOCK_FILLER_95 | |
| EPL Coventry NO wins by 2.5+ | 98¢ | OTHER | BLOCK_SCOPE | Soccer is out of scope. |

**Worked 100x rung.** The posted need is 118x, so Σ ln(1/a) must reach 4.77.

1. **Anchors.** 2 *PROT YES at 96–98¢ from two NBA games (ln sum ≈ 0.06) and 1 moneyline favourite at 88¢ (0.13).
2. **Independent boosters.** UTA@LA, VGK@SJ and CBJ@WSH NHL NO Over 9.5 at 92¢ (3 × 0.083 = 0.25), WAS@MIN NO Over 64.5 at 96¢ (0.04), and MINN NO by 17.5+ at 94¢ (0.06). Running total: 0.54.
3. **Bulk.** Role-locked NO ceilings at 85–94¢, averaging 89¢ (0.117 each). It takes **36 more legs** (4.23 / 0.117), spread over at least 12 NBA/NHL games under the one-per-player and three-per-game caps.
4. **Result.** About 42 legs and about 4.6 expected misses at fair prices. If the slate has fewer than about 12 eligible games, the engine reports `RUNG_INFEASIBLE_UNDER_CAPS` instead of relaxing a cap.

**Exposure example.** The slate stake is $40 across 8 tickets of $5, so the unit cap is max($10, $10) = $10.

- A *PROT anchor may sit on at most 2 tickets ($10) and on at most 40% of tickets (3.2). The binding cap is 2.
- For ticket 3, the engine picks a different player's *PROT ≥ 96¢ leg. It does not take a tighter rung on the same player (K11).

**Dabble example.**

- Pool: NHL NO Over 9.5 at p ≥ 0.95 (lines at 5.5 only), NBA role-locked NO ceilings with mid ≥ 0.95, one *PROT-equivalent YES floor with Kalshi mid ≥ 0.96, and NFL tails.
- Take the top 16 by p, one per player, at most two per game.
- At a mean p of 0.965, the engine prints "expected 16/16 = 56.6%, expected misses 0.56".

---

## 6. Shadow-output schema (`cla364.booster_engine.leg.v1` and `.ticket.v1`)

One JSON line per candidate leg per build. The file is append-only: `research/claude_architect/reports/CLA-364_scripts/shadow/<slate>.jsonl` (proposed path).

```json
{"schema":"cla364.booster_engine.leg.v1","slate":"2026-12-28","t_build":"2026-12-28T15:30:00-08:00",
 "tk":"KXNHLTOTAL-26DEC28UTALA-9","sd":"no","sport":"nhl","series":"KXNHLTOTAL","comp":"TT_NO",
 "g":"26DEC28UTALA","u":"26DEC28UTALA|game","lad":"26DEC28UTALA|TOTAL|no",
 "a":0.92,"b":0.91,"w":0.01,"size":40,"quote_age_min":12,"mid":0.915,
 "p_rule":"min_mid_prior","prior":0.925,"p_leg":0.915,"kappa":0.94,
 "veto_inputs":{"goalies_confirmed":true,"close_total":6.0,"wind_mph":null,"role_lock":null},
 "rules_fired":["K7_ADMIT","K8_NHL_PRIOR_OK"],"decision":"ADMIT","block_code":null,
 "dabble_eligible":false,"y":null}
```

```json
{"schema":"cla364.booster_engine.ticket.v1","slate":"2026-12-28","label":"SHADOW_100X_W1","rung":100,
 "posted_need":118,"n_legs":42,"legs":["<tk>:<sd>", "..."],"prod_ask_mult":118.4,
 "R":0.74,"ebar":-0.07,"exp_miss":4.6,"games":13,"max_legs_per_game":3,"prot_legs":2,
 "solo_game_boosters":5,"unit_exposure_max_usd":10.0,"dup_of":null,"feasible":true,
 "audit":{"protected_on":true,"ncaab_legs":0,"std_yes_legs":0,"prot_lt96":0,"near_certain":0,"same_game_stack":0},
 "clean":null}
```

`y` and `clean` stay null for slates dated December 27 or later until Blaine opens the holdout.

---

## 7. Post-mortem audit (every graded slate, once results are allowed)

1. **Per-leg attribution.** For each component, report realised misses minus Σ(1 − ask), and the excess per 100 legs (the section 2.2 table). Alert when an admitted class runs above +3 per 100 over 2 slates.
2. **Rule-outcome calibration.** Report hit − ask and hit − mid with date-clustered SE per `decision` and `block_code` (the section 4 table). Blocked rows are graded too, as a counterfactual.
3. **Exposure.** For each unit (player or game), report dollars and the ticket share that missed. Flag any unit that sank tickets carrying at least half the slate stake (CLA-298 measure).
4. **Fill check.** Compare the realised price with the product of the snapshot asks. Log maker id and leg count (feeds Q1).
5. **Dabble.** Report legs hit against Σp, slips 16/16 against Π p, and the per-event co-miss.

---

## 8. Prototype (Python port, not executed: `python3` was refused in this runner)

The logic matches P8's `comp` and `rule` jq functions plus the K8–K15 items that P8 could not replay. Treat it as a spec until it has been run against `p8_admission_replay.jsonl` (golden counts in the README).

```python
import math
from collections import defaultdict

CORE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}          # NCAAB handled separately
TEAM_TAIL = {"TT_NO", "TT_YES_FLOOR", "ALT_SPREAD_NO", "TEAM_TOTAL"}
POSTED_NEED = {100: 118.0, 250: 404.0, 500: 2105.0}   # CLA-361; 1000x infeasible

def nhl_prior(close_total):
    if close_total is None: return 0.925
    return 0.95 if close_total <= 5.5 else (0.90 if close_total >= 6.5 else 0.925)

def p_leg(leg):
    mid = (leg["a"] + leg["b"]) / 2
    if leg["comp"] == "PROT_YES" and leg["a"] < 0.96:
        return mid - 0.06
    if leg["comp"] == "TT_NO" and leg["sport"] == "nhl":
        return min(mid, nhl_prior(leg.get("close_total")))
    return mid

def admit(leg):
    s, c, a = leg["sport"], leg["comp"], leg["a"]
    if s == "ncaab": return "BLOCK_NCAAB"
    if s not in CORE: return "BLOCK_SCOPE"
    if leg["a"] - leg["b"] > 0.05 or leg.get("size", 0) < 5: return "BLOCK_QUOTE"
    if leg.get("quote_age_min", 0) > 120: return "BLOCK_STALE"
    if a >= 0.99: return "BLOCK_NEAR_CERTAIN"
    if c == "STD_YES": return "BLOCK_YES_NOT_PROT"
    if c == "PROT_YES":
        floor = 0.97 if s == "nfl" else 0.96
        return "ADMIT" if a >= floor else "BLOCK_PROT_LT96"
    if c == "NO_CEIL":
        if a < 0.85: return "BLOCK_NO_CEIL_TRAP"
        if a >= 0.95: return "BLOCK_FILLER_95"
        return "ADMIT" if leg.get("role_lock") else "BLOCK_NOT_ROLE_LOCKED"
    if c in TEAM_TAIL:
        if not (0.82 <= a < 0.97): return "BLOCK_BAND"
        if s == "nhl" and c == "TT_NO":
            if a > nhl_prior(leg.get("close_total")) + 0.01: return "BLOCK_PRICE_ABOVE_PRIOR"
            if not leg.get("goalies_confirmed"): return "HOLD_GOALIES"
        if s == "nhl" and c == "ALT_SPREAD_NO":
            if leg["line"] <= 2.5: return "BLOCK_EMPTY_NET"
            if a > 0.95: return "BLOCK_BAND"
        if s == "nba" and c == "TT_NO" and leg["line"] < leg["close_total"] + 18:
            return "BLOCK_INSIDE_BASE_RATE"
        if s in ("nfl", "ncaaf") and c in ("TT_YES_FLOOR", "TEAM_TOTAL") and leg.get("side") == "yes":
            w = leg.get("wind_mph")
            if not leg.get("dome") and (w is None or w >= 15): return "BLOCK_WIND"
        if s == "ncaaf" and leg.get("line_age_min", 999) > 60: return "BLOCK_STALE_LINE"
        if s == "mlb": return "SHADOW_ONLY"
        return "ADMIT"
    if c == "ML_FAV_YES": return "ADMIT" if a >= 0.85 else "BLOCK_ML_LT85"
    return "BLOCK_OTHER"

def kappa(leg):
    p = p_leg(leg)
    return math.log(leg["a"]) / math.log(p) if 0 < p < 1 else 0.0

def build_rung(pool, rung, unit_usage, unit_cap_usd, stake_usd, used_count):
    need = POSTED_NEED.get(rung)
    if need is None: return {"feasible": False, "why": "RUNG_ABOVE_CAP"}
    cand = [l for l in pool if admit(l) == "ADMIT"]
    cand.sort(key=lambda l: (used_count.get(l["key"], 0) >= 2, -kappa(l), -p_leg(l)))
    legs, players, ladders, per_game, lnm = [], set(), set(), defaultdict(int), 0.0
    for l in cand:
        if lnm >= math.log(need): break
        if l["u"] in players or l["lad"] in ladders or per_game[l["g"]] >= 3: continue
        if l["comp"] in TEAM_TAIL and per_game[l["g"]] > 0: continue       # K10 solo game
        if any(x["comp"] in TEAM_TAIL and x["g"] == l["g"] for x in legs): continue
        if unit_usage.get(l["u"], 0.0) + stake_usd > unit_cap_usd: continue  # K11: switch, never tighten
        if l["sport"] == "ncaaf" and sum(x["sport"] == "ncaaf" for x in legs) >= 2: continue
        legs.append(l); players.add(l["u"]); ladders.add(l["lad"]); per_game[l["g"]] += 1
        lnm += -math.log(l["a"])
    if lnm < math.log(need): return {"feasible": False, "why": "RUNG_INFEASIBLE_UNDER_CAPS"}
    R = math.prod(p_leg(l) / l["a"] for l in legs)
    ebar = sum(math.log(p_leg(l) / l["a"]) for l in legs) / lnm
    ok = R >= 0.69 and ebar >= -0.14
    return {"feasible": ok, "legs": legs, "R": R, "ebar": ebar,
            "exp_miss": sum(1 - p_leg(l) for l in legs), "why": None if ok else "BUDGET"}

def dabble16(pool):
    cand = sorted((l for l in pool if l["sport"] in CORE and admit(l) in ("ADMIT", "BLOCK_PROT_LT96")
                   and p_leg(l) >= 0.95), key=lambda l: -p_leg(l))
    out, players, per_game = [], set(), defaultdict(int)
    for l in cand:
        if l["u"] in players or per_game[l["g"]] >= 2: continue
        out.append(l); players.add(l["u"]); per_game[l["g"]] += 1
        if len(out) == 16: break
    if len(out) != 16: return None               # never 15 or 17
    return {"legs": out, "p_all": math.prod(p_leg(l) for l in out),
            "exp_miss": sum(1 - p_leg(l) for l in out)}
```

Port notes:

- `dabble16` admits Kalshi `BLOCK_PROT_LT96` legs only as a source of Dabble YES floors. Their `p_leg` already carries the 6¢ haircut, so a 93¢ *PROT leg (p ≈ 0.87) never clears the 0.95 floor.
- The unit cap is `max(10, 0.25 × slate stake)`, computed by the caller.

---

## 9. Promotion criteria and forward test

Nothing changes live tickets until Blaine has seen this and says yes. These are the tests to run once the December 27+ holdout is opened.

| ID | Hypothesis | Test | Promote if |
|---|---|---|---|
| F1 | Admitted legs beat blocked legs | hit − ask, admitted minus blocked, date-clustered | Forward t ≥ 3.0 over ≥ 10 new slates; both halves same sign |
| F2 | Team-level tails beat the mid | hit − mid on `TT_NO` + `TT_YES_FLOOR` + `ALT_SPREAD_NO`, solo-game only, ex-NCAAB; first paper-tested on single contracts | t ≥ 3.0, n ≥ 300 unique legs |
| F3 | *PROT YES under 96¢ loses against its ask (keeps the block) | hit − ask on *PROT 85–95¢ (graded as a counterfactual) | Block stays unless forward t > −1 over 10 slates |
| F4 | NHL prior gate | Brier of `min(mid, prior)` against mid on NHL NO Over 9.5 | Brier gain with t ≥ 3.0 (expected to fail; then drop the gate to log-only) |
| F5 | NFL wind floor veto | Outdoor NFL YES floors at wind ≥ 15 against < 15, real Kalshi legs | Veto stays as a prior until there are ≥ 100 legs; then t ≥ 3.0 to keep it |
| F6 | Dabble D1–D4 | slips 16/16 against Π p | Calibrated within 1 SE over ≥ 20 slips |

Bookkeeping:

- Every one of F1–F6, plus the eight analysis passes here (P1–P8), counts in the multiple-testing ledger.
- Keep one untouched holdout of at least 5 slates that no test reads.
- Backtest 05 stays first in the queue.

---

## 10. Limits and open items

1. **Ask only.** Placed legs have no mid, so the team-tail edge against the mid is roughly 1 pp smaller than shown.
2. **Small samples.** Team tails cover 8 slates and *PROT covers 3. Team totals (19 of 19) and 95¢+ cells are too small to set thresholds; their band edges come from CLA-357's larger ceiling study.
3. **Selection.** These legs were chosen by the production builder (BP-88 picks tail totals), so the numbers describe "what the builder picks," not the whole market.
4. **Untested definitions.** The `role_lock` definition and the NHL line-specific priors (n 29) are definitions only. The NBA close + 18 threshold is read off a 344-game table.
5. **No wind data for 2026.** The wind rule rests on 1999–2025 data until a forecast feed is wired.
6. **Ticket-level power is nil.** 2 of 162 tickets won, so no ticket-level result here can confirm or refute the rules (CLA-361).
7. **Line numbers.** The rules cite reports, not production line numbers. Production files were not read or changed in this brief.
