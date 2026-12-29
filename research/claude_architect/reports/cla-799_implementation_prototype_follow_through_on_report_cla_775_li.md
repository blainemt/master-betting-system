# CLA-799 — Implementation prototype: follow-through on CLA-775 (live and sharp-market integration of the CLA-731 leg rules), pass 3

Claude Architect, worker 7. Written December 28, 2026, 11:25 AM to about 12:00 PM PT. Research, spec and prototype only.

- I placed no bets, sent or accepted no RFQs, and touched no Dabble slip.
- I edited no production code, restarted nothing, and ran no git command.
- I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. I printed no secrets.
- **The Dec 27 holdout stays sealed.** Every graded leg has a `26DEC2[1-6]` ticker token. The injury snapshots I read stop at Dec 26, 6:15 PM PT.
- **Tooling.** `python3` needed approval in this runner, so I wrote the prototype and its 17 unit tests but **could not run them here**. Every number below comes from inline `jq` that uses the same arithmetic. The jq close-line inversion reproduces CLA-775's values exactly (542 legs, max difference 0). The jq shadow pass reproduces CLA-775's live-gate counts exactly. The unit-test expected values came from the same jq, so running `python3 -m unittest` once is the parity check.

Files are in `research/claude_architect/reports/CLA-799_scripts/`. `README.md` there lists the programs and check values.

---

## Executive summary

CLA-775 proposed integration rules L1–L6, but tested them on only 240 placed NBA `*PROT` YES legs. It left three loose ends:
- the in-sample book-count cut (L2);
- a steam "rescue" candidate (13 of 15 rescued legs hit);
- "teammate returning" as the one news direction worth flagging, which it could not test because its injury extract missed players dropping off the list.

Pass 3 does three things:
- re-tests L1, L2 and L5 on a **disjoint set of 3,291 tracked legs** (standard-YES twins and NO ceilings never placed, same Dec 21–26 slates);
- adds **list-removal ("return") detection** to the injury feed;
- ships a **working prototype** with a shadow schema that the parlay builder, Dabble builder and pre-bet audit can read.

1. **V1 replicates on legs it was never fit to.** Tracked 90–96c tight legs (761 legs, 41 games):
   - vetoed: 65 of 86 hit (75.6%);
   - kept: 632 of 675 hit (93.6%);
   - difference −18.0 pp, game-clustered z −3.68.

   By side:
   - Vetoed standard YES legs hit 16.2 pp below their ask (z −2.17). Vetoed NO ceilings hit 19.4 pp below (z −2.67).
   - Kept legs hit at their ask: +0.5 pp for YES and +1.4 pp for NO.

   Pooled with the placed legs (923 legs with 2+ books, 40 games):
   - vetoed legs hit **19.3 pp below their ask (z −4.03)**;
   - kept legs hit +0.3 pp above (z +0.21).
2. **L2 replicates.** On single-book opens, V1 is null again:
   - tracked: vetoed 5 of 5, kept 40 of 42;
   - pooled: vetoed 13 of 13, kept 46 of 48.

   With 2 or more books, tracked legs show −19.4 pp (z −3.65). One book is a quote, not a market. L2 stays.
3. **L1 (freeze at the open) replicates.** On tracked legs:
   - a close-line veto alone gives −10.0 pp (z −1.51), against −19.3 pp (z −3.63) for the open veto;
   - inside open-vetoed legs, the close veto points the **wrong way** (+9.2 pp);
   - kept legs whose line moved against them by 2 pp or more still hit 29 of 31.

   Re-checking at the close adds nothing.
4. **The L5 steam rescue is dead.** On tracked legs, vetoed legs whose line rose 2 pp or more by the close hit **26 of 34 (76.5%) against a 91.9c ask**. Pooled: 36 of 46 (78.3%) against 92.0c, −13.7 pp. This meets CLA-775's own kill rule (30 or more rescued legs with hit − ask below −3 pp), though on out-of-sample legs rather than forward ones. The field stays logged, with `steam_rescue_status = "KILLED_OOS_CLA799"`, and it never admits a leg.
5. **Teammate returns: no admission signal.** I found 83 list removals that persisted for 2 snapshots: 28 players who had been Out and 55 who had been DTD.
   - V1 is the same with and without an own-team return: −18.9 pp and −20.2 pp.
   - Kept legs with an Out teammate returning after the open hit 132 of 148 (89.2% against a 92.3c ask), versus 442 of 475 without: −3.9 pp, z −0.88. That is in the direction CLA-775 suspected, but it is noise.
   - The player's own return within 72 h: KEPT legs hit 8 of 10. That is too thin to test.

   Both are **shadow fields only**. As a process rule, **L4 now also triggers a re-lint on list removals**, not only on status changes.
6. **A side finding for Dabble and for R1's `*PROT` requirement.** Tracked **standard** (non-`*PROT`) legs priced at 96c or more hit 229 of 243 (94.2%) against a 97.1c ask:
   - NO ceilings: −2.9 pp, z −1.70;
   - YES: −2.5 pp.

   Placed `*PROT` YES legs at 96c or more hit 71 of 71. The 96c floor works because the leg is `*PROT`, not because the price is 96c. Dabble legs are standard props, so a 96c-equivalent Dabble leg should be priced near 94%, not 97%.
7. **Prototype.** `cla799_live_sharp.py` (stdlib only) contains:
   - NB inversion (VT-684-1);
   - L1–L3 on raw book captures;
   - an injury feed with status changes, returns and a partial-pull filter;
   - L4 re-lint, L6 timing and staleness checks;
   - the live gate (unchanged) and shadow tiers;
   - `prebet_audit()`, `dabble_slip_check()` and `dabble_flag`;
   - `--replay`, which emits `cla799.live_sharp_leg.v2` rows.

   The executed jq twin over 3,841 legs is `shadow_cla799_legs.jsonl`.
8. **Verdict.** Live rules are unchanged:
   - R1: the 96c `*PROT` floor, pregame-verified;
   - R2: the KEPT carve-out, shadow only;
   - V1: a shadow veto.

   The new evidence makes V1 and L2 the strongest pre-registered candidates in this chain. Pooled V1 reaches z −4.18, which clears Holm at the 199 cumulative looks (|z| ≥ 3.66). But:
   - half of that sample is the placed set where V1 was found;
   - the tracked legs share the same 40 games;
   - none of it is forward.

   **Promotion still needs forward Dec 27+ legs, which Blaine must unseal, plus his explicit yes.** Standing rules hold:
   - Protected Picks are on for every Kalshi parlay, and `*PROT` is on every YES player prop.
   - No NCAAB on live tickets.
   - Dabble slips have exactly 16 legs.
   - If a safer rung is capped, switch players; never move to a tighter rung.
   - Stakes are in dollars.

---

## 1. What is new in pass 3

| Item | CLA-775 (pass 2) | CLA-799 (pass 3) |
|---|---|---|
| Test set | 240 placed `*PROT` YES legs in the band | Plus **761 tracked band legs** (disjoint tickers; standard YES and NO ceilings), 3,291 tracked legs in all |
| L2 (≥ 2 books) | Found in-sample (15 single-book legs) | Replicated on tracked legs (47 single-book legs) and pooled (61) |
| L1 (freeze) | Placed only | Replicated on tracked legs; by class |
| L5 rescue | Candidate, 13 of 15, z +1.59 | **Killed**: 26 of 34 tracked, 36 of 46 pooled, against a ~92c ask |
| Injury feed | Status changes only; returns not captured | **List removals** with a 2-snapshot persistence check and a partial-pull filter (83 events) |
| Own-player return | Untestable (3 legs) | 72 h window on placed legs (still thin) |
| Code | Pseudocode | **Working module, 17 unit tests, `--replay`, schema v2**, and pre-bet and Dabble consumers |

## 2. Data and as-of discipline

| Source | Use | As-of rule |
|---|---|---|
| `CLA-684_scripts/w1_wf.jsonl` | `pwf` from the open two-way main line, walk-forward NB `r` and side shift per date | Params row D was fit on `d < D` (CLA-684) |
| `CLA-659_scripts/e1_legs_asof.jsonl` | `onb` (books on the open main line), `osnap`, `qt` | CLA-659 dropped 47 rows that were not as-of |
| `CLA-775_scripts/close_twoway.jsonl` | Close two-way main line (median 8 books, about 4 min before tip) | `snap < tip`; the close is the late bound of any placement re-check |
| `CLA-775_scripts/x775d.jsonl` | Placed legs, placement and tip stamps, status-change windows | Placement sentinel nulled (CLA-775 trap 2) |
| `data/raw/nba_v2/injuries/2026-12-2[0-6]_T*.json` | 30 usable ESPN snapshots, Dec 20 15:56 to Dec 26 18:15 PT | A return is stamped at the first snapshot that no longer lists the player |

How the tracked set was built:
- `src` trk or d26, tight quote (width ≤ 5c), Dec 21–26;
- `ticker:side` never placed;
- `unique_by([t, sd])`.

The tracked set shares games and often players with the placed set, so it is a **disjoint-leg replication, not an independent sample**. Game clustering handles the shared-game correlation in the SE, but not the shared-slate selection.

## 3. T1: V1 and L2 on tracked legs (out of sample for the leg set)

Band: `0.90 ≤ ask < 0.96`. V1: `pwf_open ≤ ask − 0.03`.

| Subset | Vetoed hit/n | Kept hit/n | Diff (pp) | z |
|---|---|---|---:|---:|
| All tracked band (761, 41 games) | 65/86 | 632/675 | −18.0 | −3.68 |
| Open from 1 book | 5/5 | 40/42 | +4.8 | +1.33 |
| Open from ≥ 2 books | 60/81 | 592/633 | **−19.4** | **−3.65** |
| 2–3 books | 7/11 | 87/95 | −27.9 | −2.61 |
| 4–6 books | 26/35 | 226/244 | −18.3 | −2.70 |
| 7+ books | 27/35 | 279/294 | −17.8 | −2.19 |
| NO ceilings, ≥ 2 books | 26/36 | 348/370 | −21.8 | −3.01 |
| Standard YES, ≥ 2 books | 34/45 | 244/263 | −17.2 | −2.20 |

Reading:
- The dose by book count is flat above 2 books. The cut is "1 book versus more", not "more books is better". `MIN_OPEN_BOOKS = 2` stays.
- V1 transfers from `*PROT` YES to standard YES twins and to NO ceilings at about the same size. That fits CLA-775's reading that V1 is a property of the player × stat × rung market, not of the `*PROT` wrapper.
- Live tickets never carry player NO ceilings (standing order), so the NO rows are evidence only. The standard-YES rows are the relevant ones for **Dabble**, whose player legs are standard props.

Residual against the ask (hit − ask; game-clustered z), tracked band:

| Shadow tier | YES | NO |
|---|---|---|
| R2_KEPT | 244/263, ask 92.2, **+0.5 pp** (z +0.24) | 348/370, ask 92.6, +1.4 pp (z +1.10) |
| V1_BLOCK | 34/45, ask 91.7, **−16.2 pp** (z −2.17) | 26/36, ask 91.7, −19.4 pp (z −2.67) |
| R1 tier (ask ≥ 96c, standard market) | 36/38, ask 97.2, −2.5 pp | 193/205, ask 97.1, −2.9 pp (z −1.70) |

Kept legs are priced fairly; they carry no edge but no hidden loss. Vetoed legs are overpriced by about 16–19 pp. **For leg hit probability, V1 is the whole effect.** Leg p of record stays min(twin mid, ask) for kept legs. For a vetoed leg, the best single estimate is about ask − 0.19, which is a reason to drop it, not to re-price it.

## 4. T2: L1 freeze against a close re-check, on tracked legs

There are 701 tracked band legs with 2 or more books and a joined close main line. Cells (V = open veto, M = close-main veto):

| Open V1 | Close veto | Legs | Hit | Ask | `pwf` open | `pwf` close |
|---|---|---:|---:|---:|---:|---:|
| veto | veto | 34 | 79.4% | 91.6 | 85.2 | 85.6 |
| veto | pass | 47 | 70.2% | 91.8 | 86.8 | 90.2 |
| pass | veto | 10 | 90.0% | 91.8 | 90.4 | 88.3 |
| pass | pass | 610 | 93.4% | 92.5 | 92.9 | 92.9 |

| Contrast | Tracked | Pooled with placed (923 legs) |
|---|---|---|
| Open V1 alone | −19.3, z −3.63 | −20.2, z −4.18 |
| Close veto alone | −10.0, z −1.51 | −12.7, z −2.63 |
| Either fires | −17.6, z −3.75 | −16.6, z −4.01 |
| Close veto within open-vetoed | **+9.2**, z +0.83 | +1.2, z +0.13 |
| Open veto within close-passed | −23.2, z −3.23 | — |

Reading:
- The legs the open vetoed but the close "cleared" hit only 70.2%, the worst cell. A design that refreshes V1 at placement would admit exactly those legs.
- "Either" matches the open's z but has a smaller effect, because it adds 10 legs that hit 90%.
- **L1 is confirmed: freeze V1 at the first eligible open.**

Brier, tracked band with 2+ books (701):

| Predictor | Brier |
|---|---:|
| ask | 0.0804 |
| twin mid | 0.0801 |
| `pwf` open | **0.0788** |
| `pwf` close | 0.0790 |
| average of open and close | 0.0788 |
| min(mid, `pwf`) | 0.0791 |

`pwf` is slightly better than the mid as a probability on this subset. CLA-775's reliability table still shows mis-calibration at the low end (points r = 8), so `pwf` remains a **ranking and veto input, not the leg p of record**. The 0.0013 Brier gap is not tested for significance and is one more look.

## 5. T3: the L5 steam rescue fails

| Set | Vetoed legs with steam ≥ +2 pp | Hit | Ask | Hit − ask | z |
|---|---:|---:|---:|---:|---:|
| Placed (CLA-775 legs, ≥ 2 books) | 12 | 10 | 92.2 | −8.8 | −0.76 |
| Tracked | 34 | 26 | 91.9 | −15.5 | −1.92 |
| Pooled | 46 | 36 | 92.0 | **−13.7** | −1.69 |
| Pooled, other vetoed legs (steam < 2 pp) | 107 | 75 | — | — | — |

Rescued against non-rescued vetoed legs, pooled: +8.2 pp, z +0.80. Steam lifts a vetoed leg only part of the way and leaves it far below its price.

**In dollars.** A ticket's expected payout factor is the product of hit/ask over its legs:
- One rescued leg multiplies it by 0.783 / 0.920 = **0.851**, so a $5.00 ticket returns about **$4.26** in expectation instead of $5.00.
- One unrescued vetoed leg multiplies it by 0.725 / 0.919 = **0.789**, about **$3.95**.
- One kept leg multiplies it by about **1.00**.

Kill decision: CLA-775 §6.4 item 3 says to kill the rescue if, after 30 or more rescued legs, hit − ask is below −3 pp. Pooled n is 46 and hit − ask is −13.7 pp, so the rescue is **killed** on out-of-sample legs. The fields `steam_rescue_shadow` and `steam_pp` are still logged, so a forward audit can confirm or overturn the kill.

Adverse steam on kept legs, pooled: 46 of 49 hit (ask 91.7, +2.2 pp). **No adverse-steam veto.**

## 6. T4: injury returns (new detection)

### 6.1 Detector

- Snapshot sanity: drop any snapshot listing fewer than median − 3 teams (partial pulls).
- **Return** = (team, player) listed with a non-null status in snapshot k and absent from both k+1 and k+2. It is stamped at snapshot k+1.
- 30 usable snapshots. 83 returns: 55 had been DTD and 28 had been Out. In 4 of them the whole team left the list.
- Lag: snapshot cadence is 30 min to several hours, so a return is seen up to one cadence late. CLA-775 measured first-seen lag at 0.7–2.2 h for status changes.

### 6.2 Results (band legs with 2+ books and a tip stamp; placed KEPT/VET plus tracked; 758 legs)

| Split | Vetoed | Kept | Diff | z |
|---|---|---|---:|---:|
| No own-team return after the open | 46/64 | 279/303 | −20.2 | −2.96 |
| ≥ 1 own-team return after the open | 52/71 | 295/320 | −18.9 | −3.13 |
| No Out teammate returning | 76/102 | 442/475 | −18.5 | −3.09 |
| ≥ 1 Out teammate returning | 22/33 | 132/148 | −22.5 | −2.58 |

| Kept legs only | With | Without | Diff | z |
|---|---|---|---:|---:|
| Any own-team return | 295/320 | 279/303 | +0.1 | +0.04 |
| Out teammate returning | 132/148 (ask 92.3) | 442/475 | −3.9 | −0.88 |
| Opponent return | 261/282 | 313/341 | +0.8 | +0.29 |

The Out-teammate-returning split, by set:
- placed: 29 of 33 against 106 of 117 (−2.7 pp);
- tracked: 103 of 115 against 336 of 358 (−4.3 pp, z −1.00).

Own-player return within 72 h before tip (placed legs only, since tracked rows have no names):

| Tier | Returned | Not |
|---|---|---|
| KEPT | 8/10 (ask 92.1) | 134/147 (92.5) |
| VET | 2/4 | 57/76 |
| P96 | 8/8 | 38/38 |
| LT90 | 13/21 (84.8) | 171/215 (83.9) |

Reading:
- V1 does not depend on returns.
- An Out teammate returning is the only plausible floor-weakening direction: −3 to −4 pp on kept legs in both sets, both null.
- The player's own return looks bad on KEPT (8 of 10) and fine on P96 (8 of 8). n = 10 is not evidence.
- Decision: **log `teammate_out_return_after_open` and `self_return_72h`; neither gates.**
- **L4 is widened**: a list removal on either team between lint and fill now forces a re-lint, just like a status change. The reason is process, not statistics. A returning starter changes minutes for every same-team floor, and the re-lint re-reads the ask and the twin, which costs nothing.

## 7. Prototype: `CLA-799_scripts/cla799_live_sharp.py`

Pure stdlib. It reads only the JSON/JSONL files named by the caller, never reads the environment, and never sends an order or RFQ.

| Component | Function | Rule |
|---|---|---|
| NB inversion | `nbsf`, `solve_mu`, `pwf` | VT-684-1; identical arithmetic to the CLA-684 jq (44-step bisection on [0.001, 3n+30]) |
| Walk-forward params | `ParamsTable.for_date` | Latest row with D ≤ slate date (the Dec 27 row is the forward fit) |
| Main line | `main_line` | p closest to 0.5, then most books |
| Sharp context | `sharp_context(leg, captures, now, params)` | L1 first capture; L2 ≥ 2 books; L3 `polled_at < now`, two-way, same slate; L5 logged |
| Injury feed | `InjuryFeed(snapshots)` | Status changes NEW_OUT, NEW_DTD, DTD_TO_OUT, OUT_TO_DTD; RETURN with persistence; partial-pull filter |
| Injury context | `injury_context` | Return and change windows (open, tip], player excluded |
| Re-lint | `needs_relint(ticket, feed, lint_ts, now)` | L4 widened: any event on either team of any ticket game |
| Live gate | `gate_live` | Order: core sport → no NCAAB live → YES prop must be `*PROT` → no player NO ceiling → own status → R1 96c → pregame verified (placement < tip − 5 min) |
| Shadow tier | `gate_shadow` | R1 / R2_KEPT / V1_BLOCK / NOT_EVALUATED_L2 / LT90_BLOCK |
| Staleness | `placement_staleness_ok` | Ask ≤ 60 s; twin ≤ 15 min; injury poll ≤ 15 min inside 2 h of tip; pregame |
| Pre-bet audit | `prebet_audit(rows, protected_picks, relint_games, stale)` | BLOCK if Protected Picks is off, if any leg is not R1_PASS, or if the same player and family appear twice; else REBUILD on re-lint; else RETRY_QUOTE on stale; else PASS |
| Dabble | `dabble_flag`, `dabble_slip_check` | SWAP_SELF_STATUS / SWAP_V1 / SWAP_L2_UNEVALUATED; slip must have exactly 16 legs, core 6 sports only, no duplicate player and family |
| Replay | `replay_row`, `--replay x799_legs.jsonl --out …` | Emits schema v2 rows from the extract |

Admission pseudocode for the parlay builder (live behaviour unchanged):

```python
ctx  = sharp_context(leg, captures, now, params)          # frozen V1 + L2
inj  = injury_context(leg, feed, ctx.get("book_open_ts"))
row  = build_shadow_row(leg, ctx, inj)
admit_live = row["gate_live"] == "R1_PASS"                # only R1 admits
# shadow scoring of R2: row["gate_shadow"] == "R2_KEPT"; V1_BLOCK and NOT_EVALUATED_L2 never admit
# at fill time:
games = needs_relint(ticket_legs, feed, lint_ts, now)      # non-empty -> REBUILD
ok, stale = placement_staleness_ok(leg, now)               # failure -> RETRY_QUOTE, never fill at a stale price
verdict = prebet_audit(ticket_rows, protected_picks=True, relint_games=games, stale=stale)
```

Substitution when a leg drops (V1_BLOCK, NOT_EVALUATED_L2, re-lint failure): take a different player's R1 leg, preferably from another game, using CLA-731 §5.3 order 1. **Never move to a tighter rung of the same player.** If the safer rung is at its exposure cap, switch players.

### 7.1 Unit tests (`test_cla799_live_sharp.py`, 17 tests)

| Test | What it pins |
|---|---|
| `test_nbsf_values`, `test_solve` | NB tail and bisection at 4 and 2 jq-computed points (12 and 8 decimals) |
| `test_pwf_open_and_close_fixtures` | 8 real Dec 21 tracked legs (each family, both sides): `pwf` from the open and `pcm` from the close, to 7 decimals |
| `test_params_asof` | Dec 23 uses the Dec 21 row; Dec 28 uses the Dec 27 row; Dec 1 raises |
| `test_main_line_closest_then_books` | Exact tie broken by books; a closer rung wins |
| `test_l1_freeze_uses_first_capture` | Ignores one-sided and post-`now` captures; V1 from the first capture |
| `test_v1_veto_and_rescue_logged_not_admitting` | VET with steam +5.1 pp stays V1_BLOCK; status KILLED |
| `test_l2_single_book_not_evaluated` | 1 book gives NOT_EVALUATED_L2 and the Dabble flag SWAP_L2_UNEVALUATED |
| `test_partial_snapshot_dropped`, `test_change_and_return_detected`, `test_injury_context_and_relint` | Synthetic 28-team snapshots: DTD→Out, a persistent return, partial-pull drop, re-lint window |
| `test_gate_live` | 96c floor, 5-minute guard, non-`*PROT` YES, NCAAB, non-core sport, own status |
| `test_staleness`, `test_prebet_audit`, `test_dabble_slip`, `test_replay_row` | Consumer contracts |

## 8. Shadow output schema `cla799.live_sharp_leg.v2`

One row per candidate leg per evaluation. It extends `cla775.live_sharp_leg.v1`, and every v1 field keeps its meaning. Executed sample: `CLA-799_scripts/shadow_cla799_legs.jsonl`, 3,841 rows (550 placed and 3,291 tracked, with a `set` field).

| Field | Type | Definition | Reader |
|---|---|---|---|
| `schema` | str | `cla799.live_sharp_leg.v2` | all |
| `ticker`, `side`, `sport`, `d`, `g`, `fam`, `rung_n`, `player` | str/int | Identity | all |
| `ask_used` | num | Ask at evaluation (placed band legs: first ask in 90–96c) | all |
| `book_open_ts`, `book_open_nb` | epoch/int | First two-way main-line capture (our poll time) and its book count | audit |
| `book_last_ts`, `book_last_nb` | epoch/int | Latest pre-evaluation capture | audit |
| `pwf_open` | num | VT-684-1 on the open; **the only `pwf` that gates (shadow)** | builder, Dabble |
| `pwf_last`, `v1_last_shadow`, `steam_pp` | num/bool/num | Same inversion on the latest line; never gates (L1) | audit |
| `v1_state` | enum | `PASS`, `VET`, `NOT_EVALUATED`, `OUT_OF_BAND` | builder, Dabble |
| `v1_missing` | str/null | `book_open`, `open_books_lt2` | audit |
| `steam_rescue_shadow`, `steam_against_kept` | bool/null | L5 logging | audit |
| `steam_rescue_status` | str | `KILLED_OOS_CLA799` (new) | audit |
| `teammate_return_after_open`, `teammate_out_return_after_open`, `opp_return_after_open` | int/null | Returns in (open, tip], the player excluded (new) | audit, post-mortem |
| `own_change_to_out_after_open` | int/null | NEW_OUT and DTD_TO_OUT on the own team (CLA-775 `c_own_out`) | audit |
| `self_return_72h` | int/null | The player's own return within 72 h before tip (new) | Dabble, audit |
| `self_status` | str/null | Latest listed status before evaluation | builder, Dabble |
| `placement_ts`, `trusted_tip`, `pregame_verified` | epoch/bool | L6 | builder |
| `gate_live` | enum | `R1_PASS`, `BLOCK_R1_floor_96c`, `V3_TIMING_UNVERIFIED`, `BLOCK_YES_PROP_NOT_PROT`, `BLOCK_PLAYER_NO_CEILING`, `BLOCK_SELF_STATUS`, `BLOCK_NCAAB_LIVE`, `BLOCK_SPORT` | **builder (only R1_PASS admits)**, audit |
| `gate_shadow` | enum | `R1`, `R2_KEPT`, `V1_BLOCK`, `NOT_EVALUATED_L2`, `LT90_BLOCK` | shadow scorer |
| `dabble_flag` | enum | `OK`, `SWAP_V1`, `SWAP_L2_UNEVALUATED`, `SWAP_SELF_STATUS` (new) | Dabble 16-leg builder |
| `y` | int/null | Outcome; filled only for slates Blaine has unsealed | scorer |

Executed counts:
- **Placed `gate_live`**: BLOCK_R1_floor_96c 479 rows (391 hit), R1_PASS 24 (24), V3_TIMING_UNVERIFIED 47 (47). These are identical to CLA-775.
- **Shadow tiers, placed**: R2_KEPT 151 (136), V1_BLOCK 72 (51), NOT_EVALUATED_L2 15 (15), R1 71 (71).
- **Shadow tiers, tracked**: R2_KEPT 633 (592), V1_BLOCK 81 (60), NOT_EVALUATED_L2 47 (45), R1 243 (229).
- **Dabble flags**: OK 3,440, SWAP_L2_UNEVALUATED 248, SWAP_V1 153 (111 hit, 72.5%).

Post-mortem additions (per settled ticket, on top of the CLA-775 list):
- `n_teammate_out_return_after_lint`;
- `n_self_return_72h`;
- `n_rescue_logged` with hits;
- `relint_reason` ∈ {status_change, list_removal}.

## 9. Effects by lane

| Lane | Effect of this pass | Measured? |
|---|---|---|
| Protected star floors (`*PROT` YES) | R1 unchanged. V1 and L2 evidence strengthened (disjoint-leg replication). Rescue killed. Teammate-return field logged | Yes (NBA) |
| Right-tail breakouts | No change; steam is not a selector (CLA-775 §5.1) | No |
| Independent extreme tail-total / spread boosters | Unchanged (CLA-403, CLA-643). L4 widening applies to booster games too: a list removal re-lints the booster | No |
| Dabble 16-leg | `dabble_flag` swaps V1, single-book and own-status legs. Standard props priced 96c or more hit about 94%, so treat them as about 94% legs when filling 16. A swap replaces a leg and never shortens the slip. NHL slips still wait for the 2:30 PM PT goalie and injury reports | Partly (tracked standard YES used as a Dabble proxy) |
| Combo multiplier | A vetoed leg costs a 0.79 factor in expected payout; a rescued leg 0.85; a kept leg about 1.00 | Arithmetic on measured hits |
| Pre-bet and post-mortem audit | `prebet_audit()` contract plus the new fields | Unit-tested in code (not run here) |

## 10. Promotion criteria (forward, Dec 27+, scored only after Blaine unseals)

1. **V1 as a live block on the R2 carve-out** (that is, admit 90–96c `*PROT` YES legs only if `v1_state == PASS`):
   - at least 150 forward band legs with 2+ books;
   - vetoed hit − ask ≤ −8 pp and kept hit − ask ≥ −1 pp;
   - game-clustered t ≥ 3.0 on the difference;
   - game-bootstrap 95% CI excludes 0;
   - Holm across the cumulative ledger;
   - Blaine's explicit yes.

   R2 itself still needs CLA-731 §8.5.
2. **L2**: no statistical bar. Missing evidence never passes. Log at least 40 forward single-book legs to confirm the null.
3. **L1**: open V1 must beat the close re-check on the two-group Brier over at least 120 forward legs. If the close ever wins at game-bootstrap 95%, re-open the question.
4. **L5 rescue**: killed. Revive it only if forward rescued legs number at least 40 and hit ≥ ask.
5. **Teammate-return and self-return fields**: shadow only. Consider them only if at least 150 forward kept legs with an Out teammate returning show hit − ask ≤ −4 pp at t ≤ −3.
6. **Prototype parity before any shadow wiring**: `python3 -m unittest test_cla799_live_sharp` passes, and `--replay x799_legs.jsonl` reproduces `shadow_cla799_legs.jsonl` field for field.

## 11. Multiple-testing ledger (proposed; not appended to any shared ledger)

| Test group | Looks |
|---|---:|
| Tracked V1 / L2 splits (all, by books ×5, by class ×6) | 12 |
| Tracked L1 cells, alone, either, within ×4, Brier, steam bins ×2, rescue, by class ×6 | 17 |
| Return splits (V1 ×4, kept ×3, residual ×3, opponent, by set ×2) | 13 |
| Self-return by tier | 4 |
| Pooled contrasts | 13 |
| Tier residuals by side | 8 |
| **Total** | **67** |

The cumulative count is 132 + 67 = **199**, so the Holm first-step threshold is p ≤ 0.00025 (|z| ≥ 3.66).

| Contrast | z | Status |
|---|---:|---|
| Pooled open V1 | −4.18 | Clears |
| Pooled vetoed residual | −4.03 | Clears |
| Tracked V1, all books | −3.68 | Borderline |
| Tracked V1, ≥ 2 books | −3.65 | Just short |
| Everything else | — | Fails |

The pooled contrasts reuse the placed discovery sample, so they are not an independent confirmation. No holdout was used.

## 12. Traps found

1. **Join key.** `w1_wf.jsonl` carries no book count. Join `e1_legs_asof.jsonl` on `ticker:side:src`, because a ticker can be both tracked and placed. Exclude placed `ticker:side` pairs from the tracked set, or the "out-of-sample" set leaks.
2. **Partial injury pulls.** Some snapshots list very few teams. Without the median − 3 filter, every player on the missing teams shows up as a false "return".
3. **One-snapshot removals.** A player can vanish for one snapshot and reappear. Require absence in 2 consecutive snapshots.
4. **Standard 96c is not `*PROT` 96c.** Standard legs at 96c or more hit about 94%. Never carry R1's 96c logic over to a non-`*PROT` market or to Dabble pricing.
5. **jq `index()` with array input.** Bind the needle to a variable before indexing (README).

## 13. Limits

- NBA only. Dec 21–26, 40–41 games. The tracked and placed sets share games, so this is a disjoint-leg replication, not an independent-slate one.
- Tracked rows have no player name, so own-player status and return tests use placed legs only.
- There is no intermediate (placement-time) 5M line on disk. The close is the late bound, as in CLA-775.
- Injury snapshots arrive 30 min to several hours apart, so return times are late by up to one cadence.
- The Python prototype is untested in this runner. Parity is promised by construction and by jq-derived test values, not demonstrated.
- No change to `prewarm_pool.py`, `fast_parlay_placer.py` or `preplacement_gate.py`; I did not re-read them this pass.
- Dabble, boosters, NHL, NFL, NCAAF and MLB were not measured.
