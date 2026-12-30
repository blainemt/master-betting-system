# [Rerouted from Claude] CLA-824: Leg-Selection Rules: Follow-through on report: CLA-775 — Live and sharp-market integration: follow-through on CLA-731 (leg-selection rules from CLA-684 / CLA-659), pass 2 (pass 3)

Original Claude job id: CLA-824

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-775 — Live and sharp-market integration: follow-through on CLA-731 (leg-selection rules from CLA-684 / CLA-659), pass 2. Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-775_live_and_sharp_market_integration_follow_through_on_report_c.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-775_live_and_sharp_market_integration_follow_through_on_report_c.md =====
# CLA-775 — Live and sharp-market integration: follow-through on CLA-731 (leg-selection rules from CLA-684 / CLA-659), pass 2

Claude Architect, worker 8. Written December 28, 2026, 10:22 to about 10:50 AM PT. Research, spec and prototype only.

- I placed no bets, sent or accepted no RFQs, and touched no Dabble slip.
- I edited no production code, restarted nothing, and ran no git command.
- I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. I printed no secrets.
- **The Dec 27 holdout is sealed.** Every graded leg is from the Dec 21–26 slates, matched on the `26DEC2[1-6]` ticker token. The injury snapshots I read stop at the Dec 26 18:15 PT file.

Tooling: every number comes from inline `jq` over files under `research/claude_architect/reports/` and `data/raw/nba_v2/injuries/`. The programs and check values are in `CLA-775_scripts/README.md`. My extract reproduces CLA-731's headline split exactly: vetoed 59 of 80, kept 145 of 160, −16.9 pp, game-clustered z −3.03.

---

## Executive summary

CLA-731 left one question open. Its V1 veto (`pwf ≤ ask − 0.03`) is computed from the sportsbook **open** main line, which is about 12 h old at tip and about 8–10 h old at placement. Should a live system refresh V1 with the latest 5M Odds API line, or override it when injury news lands or the book steams?

**Answer: freeze V1 at the open. Do not let steam or news rescue a vetoed leg or add a new veto. Require at least 2 books on the open line before V1 is evaluated. Re-lint after news; do not override.**

1. **The close main line barely moves from the open, and re-checking V1 on it makes the gate worse.** I inverted the two-way close main line (median 8 books, 4.4 min before tip) with the same NB model and walk-forward shift as `pwf`, for 239 of 240 legs in the 90–96c band. Open-to-close steam at the leg's rung is −0.08 pp at the median (p10 −2.0, p90 +1.6).

   | Open V1 | Close-main veto | Legs | Hit | Ask | `pwf` open | `pwf` close |
   |---|---|---:|---:|---:|---:|---:|
   | veto | veto | 60 | 71.7% | 92.1 | 83.5 | 83.9 |
   | veto | pass | 20 | 80.0% | 92.0 | 86.8 | 90.0 |
   | pass | veto | 22 | **95.5%** | 91.9 | 90.0 | 88.1 |
   | pass | pass | 137 | 89.8% | 92.6 | 91.6 | 91.3 |

   - Open V1 alone: −16.8 pp, z −3.01.
   - Close-main veto alone: −10.5 pp, z −1.96.
   - Either veto firing: −11.3 pp, z −2.23.
   - Inside close-vetoed legs, the open veto still separates (−23.8 pp, z −3.44).
   - Inside open-vetoed legs, the close veto adds nothing (−8.3 pp, z −0.72).
   - **A late re-check adds no information and dilutes the open signal.** By Brier score the close is slightly better as a probability (0.1299 against 0.1303 for `pwf` and 0.1332 for the ask). As a binary gate it is worse.
2. **Steam toward the ask does not earn a rescue.** Vetoed legs whose main-line probability rose 2 pp or more from open to close hit **13 of 15 (86.7%)**, against 46 of 65 (70.8%) for flat or falling legs (+15.9 pp, z +1.59). Even taken at face value, a rescued leg costs ln(0.867/0.919) = **−0.058 per leg** in ticket log budget, against −0.022 for a KEPT leg. Keep it as a shadow field only.
3. **The one-sided alt-Over close tracks Kalshi, not the truth.** On 65 of 80 vetoed legs the alt-Over close at the exact rung (calibrated walk-forward from CLA-285's Dec 15–20 fit) had drifted back to the ask: 91.6 against 91.9. Those legs still hit only **75.4%**. **The live feed must use the two-way main line, never the one-sided alt Over at the rung.**
4. **Injury news does not explain V1, and a raw-entry news flag is an artifact.** Counting raw ESPN injury entries gives a striking interaction: V1 is −21.0 pp (z −3.57) in games with own-team "Out" entries after the open, and −5.0 pp without. But ESPN re-dates long-term "Out" notes every few days. With **real status changes** only (new listing, DTD→Out, Out→DTD; 138 changes), the interaction reverses:

   | Own-team change to Out after the book open | Vetoed | Kept | Diff | z |
   |---|---|---|---:|---:|
   | none | 38 of 54 (70.4%) | 104 of 116 (89.7%) | −19.3 | −2.85 |
   | ≥ 1 | 21 of 26 (80.8%) | 41 of 44 (93.2%) | −12.4 | −1.78 |

   V1 is a property of the market (player × stat × rung), not stale lineup information. A teammate ruled out after the open should **trigger a re-lint** (player status, minutes, the twin quote), **not suspend V1**.
5. **New quality check: V1 needs at least 2 books on the open.**
   - On single-book opens (15 legs), V1 is null: vetoed 8 of 8 and kept 7 of 7.
   - With 2 or more books (225 legs), vetoed 51 of 72 (70.8%) and kept 138 of 153 (90.2%): **−19.4 pp, z −3.21**.

   One book is a quote, not a market. Treat it as `NOT_EVALUATED`, which under R2 means the leg is not admitted.
6. **V1 is stable across placement lead time and open-line age.**
   - Lead under 3 h: −21.4 pp.
   - Lead 3–5 h: −13.5 pp.
   - Lead 5 h or more: −27.5 pp.
   - Open age at placement under 8 h and 8 h or more: −21.1 and −21.0 pp.

   No staleness decay appears inside 7–14 h, so V1 needs no age haircut. It does need an **as-of guard**: `book_open_ts < evaluation_ts`, and the open must come from the same slate.
7. **Injury timing at placement.**
   - 20 of 36 games had a status change in the 24 h before tip (45 changes).
   - A quarter of those changes (24.4%) landed in the last 90 minutes. The game's last change came a median 98 min before tip.
   - **79 of 411 placements (19%) came before the game's final status change.**
   - The ESPN snapshot cadence first saw a change a median 0.7 h (new Out) to 2.2 h (Out→DTD) after its news stamp. That is too slow for a placement gate.

   KEPT legs placed 3–5 h before tip hit 31 of 32, and those placed under 3 h hit 35 of 40, so later placement shows no accuracy gain. The rule is therefore **re-lint on news**, not "always place late".
8. **Verdict.**
   - The live rules from CLA-731 are unchanged: the R1 96c `*PROT` floor, V1 shadow-only, and the R2 carve-out not promoted.
   - This pass adds integration rules **L1–L6** (section 5) for the shadow gate and a shadow schema, `cla775.live_sharp_leg.v1`.
   - Nothing here is promotable. The strongest new contrast is a sub-split of V1 (z −3.44), it fails Holm across 132 cumulative looks, and Blaine has not reviewed it.
   - Standing rules hold:
     - Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
     - No NCAAB on live tickets.
     - Dabble slips have exactly 16 legs.
     - If a safer rung is capped, switch to another player; never move to a tighter rung.
     - Stakes in dollars.

---

## 1. What was verified and what was not

| Claim | Status |
|---|---|
| CLA-731 split reproduced (59/80 against 145/160, z −3.03) | **Verified** in this session |
| Close two-way main-line inversion | **Verified**: same NB family `r` and yes-shift as `pwf` (CLA-684 `w1_params.json`, per date); main line = rung with `pw2` closest to 0.5, most books (CLA-659 rule); 239 of 240 band legs joined, 1 ambiguous key |
| The close is later than placement | **Verified**: 159 of 184 legs with both stamps. The close (T−4.4 min) is the *endpoint* of what a placement re-check could see, not the placement-time line |
| Injury status changes | **Derived** from 34 ESPN snapshots (Dec 21 14:45 PT to Dec 26 18:15 PT); 377 dated entries, 138 status changes. Returns to active (a name dropping off the list) are **not** captured |
| Team mapping | **Hand map** of 30 Kalshi codes to ESPN team names; 550 of 550 legs mapped |
| Placement stamps | 39 of 71 P96, 122 of 158 KEPT, 60 of 80 VET legs; the rest (mostly Dec 26) have none. CLA-731's extract stores a missing stamp as 9999999999; this pass nulls it (trap, section 9) |
| Dabble, boosters, NHL/NFL/MLB/NCAAF | **Not measured.** The as-of book exists only for NBA props |

---

## 2. T1: does a fresh sharp line improve V1? (new)

### 2.1 Two-way main line at close against the open (239 legs, 90–96c, placed `*PROT` YES)

The table is in the executive summary. The cell that matters most is **open pass, close veto: 21 of 22 hit**. When the book steamed against a kept leg after the open, the leg did *better* than average. A live rule that adds a veto on adverse steam would have thrown away 21 winners to dodge 1 miss.

Steam bins (`pwf_close − pwf_open`, in probability, at the leg's rung):

| Group | Steam ≤ −2 pp | −2 to +2 pp | ≥ +2 pp |
|---|---|---|---|
| Vetoed | 2 of 4 (50%) | 44 of 61 (72.1%) | **13 of 15 (86.7%)** |
| Kept | **20 of 21 (95.2%)** | 120 of 134 (89.6%) | 4 of 4 |

Brier on the 239 legs:
- ask 0.1332
- `pwf` open 0.1303
- `pwf` close 0.1299
- average of the two 0.1300
- alt-Over close (calibrated) 0.1323

### 2.2 One-sided alt-Over close at the rung (239 legs)

| Open V1 | Alt close ≤ ask − 3c | Legs | Hit | Ask | Alt close |
|---|---|---:|---:|---:|---:|
| veto | yes | 15 | 66.7% | 92.8 | 79.5 |
| veto | no | 65 | 75.4% | 91.9 | **91.6** |
| pass | yes | 5 | 80.0% | 93.0 | 88.0 |
| pass | no | 154 | 90.9% | 92.5 | 92.6 |

An alt-close veto alone gives −16.3 pp at z −1.30 (only 20 fires). The alt ladder quotes cluster at the Kalshi ask (median gap −0.15c), which is consistent with alt-ladder makers anchoring on one another (the CLA-659 stale-rung-shape mechanism). That makes the alt Over useless as an independent check.

**Reading.** The information sits in the two-way main line at the open. It is not refreshed by later quotes, because the main line hardly moves. The late alt ladder looks like the Kalshi ask, so it cannot confirm or refute the leg. The live implication is to **freeze V1 at the first eligible open** and log later lines for shadow only.

---

## 3. T2: injury news and in-game state (new)

### 3.1 The raw-entry trap

| Split (90–96c band) | Vetoed | Kept | Diff | z |
|---|---|---|---:|---:|
| Own-team raw "Out" entries dated after the open: none | 15 of 18 | 53 of 60 | −5.0 | −0.54 |
| …≥ 1 | 44 of 62 | 91 of 99 | −21.0 | −3.57 |
| Any raw entry on either team, open to tip: none | 8 of 9 | 22 of 24 | −2.8 | −0.32 |
| …≥ 1 | 51 of 71 | 122 of 135 | −18.5 | −3.02 |

These look like a news-driven veto, but they are not. ESPN rewrites the `date` on long-term "Out" notes (re-evaluations, rehab updates), so "Out entry after open" mostly marks teams carrying long injury lists. The test below uses real status changes.

### 3.2 Status changes after the book open (138 changes: 17 new Out, 43 DTD→Out, 33 new DTD, 45 Out→DTD)

| Change on the leg's game, after the open, before tip (the player himself excluded) | Vetoed | Kept | Diff | z |
|---|---|---|---:|---:|
| Own team to Out: none | 38 of 54 | 104 of 116 | −19.3 | −2.85 |
| Own team to Out: ≥ 1 | 21 of 26 | 41 of 44 | −12.4 | −1.78 |
| Own team to DTD: none | 54 of 73 | 133 of 146 | −17.1 | −2.89 |
| Own team to DTD: ≥ 1 | 5 of 7 | 12 of 14 | −14.3 | −0.95 |
| Own team Out→DTD (teammate returning): ≥ 1 | 1 of 3 | 5 of 7 | — | n too small |
| Opponent change: none | 40 of 55 | 94 of 103 | −18.5 | −2.81 |
| Opponent change: ≥ 1 | 19 of 25 | 51 of 57 | −13.5 | −1.63 |
| Pregame legs, own team to Out after **placement**: ≥ 1 | 7 of 7 | 8 of 8 | 0 | — |

Reading:
- V1 holds with and without news. It is about 7 pp weaker in news games (not significant), which fits news adding noise to an open line that was set before it.
- Kept legs in games with a new teammate "Out" hit 93.2%, so usage-boost news did not hurt kept floors.
- A teammate *returning* (Out→DTD) is the case where a floor should weaken. It occurred on 10 legs only, and 4 missed. That is too thin to test, but it is the one direction worth a shadow flag (`own_team_return_after_open`).
- The player's own status: only 3 band legs had a status update in the 48 h before tip. This pass cannot test it; the existing own-status block stands.

### 3.3 Timing of news relative to tip and placement

| Item | Value |
|---|---:|
| Games with band legs and a tip stamp | 36 |
| Games with ≥ 1 status change in the 24 h before tip | 20 (45 changes) |
| Changes within 90 min of tip / within 4 h | 24.4% / 33.3% |
| Median last pre-tip change | 98 min before tip |
| Placements made before their game's last change | 79 of 411 (19.2%) |
| ESPN capture lag (news stamp to first snapshot), median | new Out 0.68 h; DTD→Out 1.10 h; new DTD 1.90 h; Out→DTD 2.21 h |
| Placement lead (pregame), median | KEPT 4.15 h; VET 4.64 h; P96 2.32 h |

KEPT hit by placement lead:
- under 3 h: 35 of 40 (87.5%)
- 3–5 h: 31 of 32 (96.9%)
- 5 h or more: 32 of 34 (94.1%)

There is no accuracy case for moving placement later. There is a strong process case for **re-linting on every status change between lint and fill**. CLA-114 found that Kalshi lags ESPN by 10–20 min, and our ESPN snapshots lag the news by about 1–2 h, so the injury poll must be faster than the current snapshot cadence.

### 3.4 In-game state

There is nothing new to measure. CLA-731 section 4.2 already split the 96c+ tier by timing:
- 24 of 71 legs are pregame-verified.
- 47 have no placement stamp; 18 of those were bought at 99c or higher.
- CLA-763 and CLA-764 found that live-tape inputs block every in-play leg and that the tracker is blind on `*PROT`.

Integration rule L6 keeps the existing behaviour: V1, R1 and R2 are evaluated **pregame only**. In-game state is a post-mortem input only (cushion at settlement, minutes, foul trouble). It is never an admission input for `*PROT` floors.

---

## 4. T3: staleness and book quality (new)

| Split (90–96c band) | Vetoed | Kept | Diff | z |
|---|---|---|---:|---:|
| Open age at tip 11–14 h | 51 of 70 | 117 of 129 | −17.8 | −2.87 |
| Open age at tip ≥ 14 h | 8 of 10 | 27 of 30 | −10.0 | −1.06 |
| Pregame, open age at placement < 8 h | 28 of 38 | 54 of 57 | −21.1 | −2.29 |
| Pregame, open age at placement ≥ 8 h | 9 of 13 | 46 of 51 | −21.0 | −1.69 |
| **Open line from 1 book** | 8 of 8 | 7 of 7 | 0 | — |
| **Open line from ≥ 2 books** | 51 of 72 | 138 of 153 | **−19.4** | **−3.21** |
| Placement lead < 3 h | 8 of 12 | 37 of 42 | −21.4 | −1.68 |
| Placement lead 3–5 h | 15 of 18 | 31 of 32 | −13.5 | −0.91 |
| Placement lead ≥ 5 h | 14 of 21 | 32 of 34 | −27.5 | −2.82 |

The open lines are concentrated: 163 of 240 legs have an open age at tip of 12.0–12.15 h, which is the single morning capture. Open age is therefore close to a constant, and "no decay" means "no decay across 8–14 h", not across days.

The book-count result is the one actionable staleness or quality finding. It was not pre-registered, so it counts as one more look.

### Per-date calibration (90–96c band, V1 at 0.03)

| Date | Vetoed (hit/n) | Ask | Brier ask | Brier `pwf` | Kept (hit/n) | Ask | Brier ask | Brier `pwf` |
|---|---|---:|---:|---:|---|---:|---:|---:|
| Dec 21 | 25/34 | 91.7 | 0.2318 | 0.2158 | 57/60 | 92.6 | 0.0481 | 0.0500 |
| Dec 22 | 4/5 | 93.4 | 0.1766 | 0.1794 | — | | | |
| Dec 23 | 14/20 | 91.9 | 0.2589 | 0.2411 | 43/49 | 92.3 | 0.1073 | 0.1057 |
| Dec 25 | 1/2 | 93.5 | 0.4443 | 0.4140 | 15/17 | 92.4 | 0.1062 | 0.1046 |
| Dec 26 | 15/19 | 92.5 | 0.1806 | 0.1984 | 30/34 | 92.7 | 0.1068 | 0.1038 |

Reliability of `pwf` in the band:

| `pwf` bin | Legs | Hit | Mean `pwf` | Mean ask |
|---|---:|---:|---:|---:|
| < 0.80 | 10 | 90.0% | 66.4 | 91.6 |
| 0.80–0.86 | 27 | 74.1% | 84.3 | 91.3 |
| 0.86–0.89 | 52 | 71.2% | 87.8 | 91.2 |
| 0.89–0.92 | 88 | 89.8% | 90.6 | 92.5 |
| ≥ 0.92 | 63 | 93.7% | 93.5 | 93.7 |

The lowest bin (mostly points floors under the r = 8 points dispersion) hit 9 of 10. This again shows that `pwf` is a **ranking flag, not a probability**: CLA-684's Brier result stands, and leg p of record stays min(twin mid, ask), never `pwf`.

---

## 5. Integration rules (shadow; live rules unchanged)

The live rules stay as CLA-731 section 5 left them:
- **R1**: 96c `*PROT` floor, pregame-verified.
- **R2**: KEPT carve-out, shadow only.
- **V1–V3** vetoes.
- **E1–E5** caps and the **M1** ticket log budget.

The following rules govern how the 5M Odds API feed, injury news and in-game state feed those rules.

| Rule | Input | Rule | Evidence |
|---|---|---|---|
| **L1 freeze** | Two-way main line, first capture of the slate | Compute V1 once, at the first eligible open, and freeze it (`v1_open`). Later lines are logged (`pwf_last`, `steam_pp`) and **never change admission** | §2.1: close veto alone z −1.96; "either" z −2.23 dilutes; kept legs with adverse steam 20 of 21 and 21 of 22 |
| **L2 book quality** | `book_open_nb` | V1 is `NOT_EVALUATED` unless the open has ≥ 2 books. Under R2, `NOT_EVALUATED` means not admitted | §4: 1 book null (15 legs), ≥ 2 books −19.4 pp, z −3.21 |
| **L3 as-of and source** | Timestamps, market type | `book_open_ts < eval_ts`; same slate date; source = two-way O/U main line (power devig, rung with p closest to 0.5, most books). **Never** the one-sided alt Over at the rung. Use our poll time, not Odds API `last_update` (which is a poll stamp; CLA-182 note) | §2.2: alt close sits at the ask on vetoed legs that hit 75% |
| **L4 news re-lint** | ESPN or Odds API injury poll | Any status change on either team between lint and fill forces a **full re-lint** of every leg in that game (player status, twin quote ≤ 60 s old, R1 ask). V1 is **not** recomputed or suspended. Own-player Out/DTD → block (existing) | §3.2: V1 holds in news games (−12.4) and without (−19.3); 19% of placements came before the last change |
| **L5 steam fields** | `steam_pp` | Shadow only: `steam_rescue_shadow` = V1 fired and steam ≥ +2 pp; `steam_against_kept` = kept and steam ≤ −2 pp. Neither changes admission | §2.1: rescue 13 of 15 (z +1.59), budget −0.058 per leg; adverse kept 20 of 21 |
| **L6 in-game** | Live tape, score, clock | No V1, R1 or R2 evaluation after trusted tip − 5 min. In-game state is post-mortem only | CLA-731 §4.2, CLA-763, CLA-764 |

**Staleness checks at the placement second** (inherited; restated here so the lint can cite them):
- Kalshi ask re-read age ≤ 60 s, from the order-book endpoint and not `latest_pool.json`. The pool file is rewritten mid-run (CLA-725).
- Twin quote age ≤ 15 min and width ≤ 5c for the leg p of record.
- Injury poll age ≤ 15 min in the final 2 h before tip. The ESPN snapshot cadence measured here (first-seen lag 0.7–2.2 h) fails this.
- Trusted tip = min(ESPN, Odds API) (CLA-700/704). The Kalshi fallback start time runs 3 h late (CLA-649).

### 5.1 Effects by leg class

| Lane | Effect of L1–L6 | Measured? |
|---|---|---|
| Protected star floors (`*PROT` YES) | L1/L2 sharpen V1 (225 legs with ≥ 2 books; −19.4 pp). R1 at 96c is unchanged. No steam rescue | Yes (NBA) |
| Right-tail breakouts | No admission change. Main-line steam ≥ +2 pp is a candidate *ranking* field for YES ceilings; untested here | No |
| Independent extreme tail-total / spread boosters | Same freeze logic: CLA-643 found that the tail-total mid absorbs DK moves, so steam is not a booster input. Booster rules (CLA-403, CLA-643) are unchanged | No (cited) |
| Dabble 16-leg | D2 swap (CLA-731 §7) uses `v1_open` with L2. A news re-lint (L4) replaces a leg, never shortens the slip. NHL slips still finalize after the 2:30 PM PT goalie and injury reports | No |
| Combo multiplier | Rescued legs would cost −0.058 per leg in M1 budget against −0.022 for KEPT. Not admitted | Arithmetic |
| Pre-bet / post-mortem audit | New fields (§6.2); a post-mortem must report whether a miss came after a game status change that landed post-lint | Fields specified |

---

## 6. Implementable spec

### 6.1 Pseudocode (extends CLA-731 `lint_leg`)

```python
STEAM_RESCUE_PP = 2.0      # shadow only
MIN_OPEN_BOOKS = 2         # L2

def sharp_context(leg, book_feed, inj_feed, now):
    """book_feed: 5M Odds API snapshots (our poll time `polled_at`), two-way O/U only."""
    rows = [r for r in book_feed.main_lines(leg.player_key, leg.fam, leg.slate_date)
            if r.polled_at < now and r.two_way]                   # L3: as-of and two-way only
    if not rows:
        return {"v1_state": "NOT_EVALUATED", "missing": ["book_open"]}
    first = min(rows, key=lambda r: r.polled_at)                 # L1: first capture of the slate
    main0 = min(first.rungs, key=lambda z: (abs(z.p_over_pow - 0.5), -z.n_books))
    if main0.n_books < MIN_OPEN_BOOKS:                           # L2
        return {"v1_state": "NOT_EVALUATED", "missing": ["open_books_lt2"], "book_open_nb": main0.n_books}
    pwf_open = vt684_pwf(leg.rung_n, main0.n, main0.p_over_pow, leg.fam, params_for(leg.slate_date))
    last = max(rows, key=lambda r: r.polled_at)
    main1 = min(last.rungs, key=lambda z: (abs(z.p_over_pow - 0.5), -z.n_books))
    pwf_last = vt684_pwf(leg.rung_n, main1.n, main1.p_over_pow, leg.fam, params_for(leg.slate_date))
    v1 = (0.90 <= leg.ask < 0.96) and pwf_open <= leg.ask - 0.03
    return {"v1_state": "VET" if v1 else "PASS", "pwf_open": pwf_open, "pwf_last": pwf_last,
            "steam_pp": 100 * (pwf_last - pwf_open), "book_open_nb": main0.n_books,
            "book_open_ts": first.polled_at, "book_last_ts": last.polled_at,
            "steam_rescue_shadow": v1 and 100 * (pwf_last - pwf_open) >= STEAM_RESCUE_PP,   # never admits
            "steam_against_kept": (not v1) and 100 * (pwf_last - pwf_open) <= -STEAM_RESCUE_PP,
            "own_team_return_after_open": inj_feed.any_change(leg.team, "Out", "Day-To-Day",
                                                              after=first.polled_at, before=now)}

def needs_relint(ticket, inj_feed, lint_ts, now):
    """L4: any status change on any game of the ticket since lint -> re-lint those games."""
    games = {l.game for l in ticket}
    return [g for g in games if inj_feed.changes(game=g, after=lint_ts, before=now)]

def placement_staleness_ok(leg, now):
    return (now - leg.ask_read_ts <= 60 and (leg.twin_ts is None or now - leg.twin_ts <= 900)
            and (leg.trusted_tip - now > 7200 or now - leg.inj_poll_ts <= 900)
            and now < leg.trusted_tip - 300)                     # L6: pregame only
```

The admission order is CLA-731 `lint_leg` (S1, S2, V3, R1, V1, V2, floor on p of record) with `sharp_context()` supplying V1. `NOT_EVALUATED` never passes. `needs_relint()` runs at fill time. A non-empty result returns the ticket to `REBUILD`. A failed `placement_staleness_ok()` returns `RETRY_QUOTE`, never a fill at the stale price.

### 6.2 Shadow output schema `cla775.live_sharp_leg.v1`

One row per candidate leg per evaluation. It extends `cla731.prot_leg_rule.v1`. An executed sample over the 550 placed legs is `CLA-775_scripts/shadow_cla775_legs.jsonl`.

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla775.live_sharp_leg.v1` |
| `ticker`, `d`, `g`, `fam`, `rung_n`, `player`, `tier` | str/int | Identity; `tier` ∈ P96, KEPT, VET, LT90 (CLA-731) |
| `ask_used` | num | Ask at evaluation |
| `book_open_ts`, `book_open_nb`, `book_open_age_at_place_h` | epoch/int/num | First two-way main-line capture, its book count, and its age at placement |
| `pwf_open`, `v1_open` | num/bool | VT-684-1 on the open; **the only V1 that gates** |
| `book_last_ts`, `book_last_nb`, `pwf_last`, `v1_last_shadow` | epoch/int/num/bool | Same inversion on the latest pre-placement main line |
| `steam_pp` | num | 100 × (`pwf_last` − `pwf_open`) |
| `steam_rescue_shadow`, `steam_against_kept` | bool | L5 fields; never admit or block |
| `alt_close_cal` | num | One-sided alt Over at the rung, calibrated; diagnostic only |
| `own_team_out_after_open`, `own_team_out_after_place`, `opp_change_after_open`, `own_team_return_after_open` | int/bool | Status-change counts (real changes, not re-dated entries; the player excluded) |
| `self_status` | str/null | The player's latest listed status before tip |
| `relint_triggered`, `relint_ts` | bool/epoch | L4 |
| `placement_ts`, `trusted_tip`, `pregame_verified` | epoch/bool | L6 |
| `gate_live`, `gate_shadow` | str | Live: `R1_PASS`, `BLOCK_R1_floor_96c`, `V3_TIMING_UNVERIFIED`. Shadow: `R1`, `R2_KEPT`, `V1_BLOCK`, `LT90_BLOCK`, `NOT_EVALUATED_L2` |
| `y` | int/null | Filled only after Blaine unseals the slate |

Executed sample check (550 rows):
- `BLOCK_R1_floor_96c`: 479 rows (391 hit).
- `R1_PASS`: 24 (24 hit).
- `V3_TIMING_UNVERIFIED`: 47 (47 hit; no placement stamp).
- `steam_rescue_shadow`: true on 15 rows (13 hit).

### 6.3 Post-mortem fields (per settled ticket)

Add these to the CLA-731 list:
- `n_v1_not_evaluated_l2`;
- `n_steam_rescue_shadow`, with their hits;
- `n_legs_with_status_change_after_lint`;
- `miss_after_news` (bool per missed leg);
- `max_ask_age_s`, `max_twin_age_s` and `inj_poll_age_s` at fill.

### 6.4 Promotion criteria (all forward, Dec 27+, scored only after Blaine unseals)

1. **L1 (freeze over refresh):** over at least 120 forward band legs with both lines, open V1 beats close-main V1 on the two-group Brier, and "either" does not beat "open" (game-bootstrap 95%).
2. **L2 (≥ 2 books):** at least 40 forward single-book legs logged. The rule stays as a missing-evidence block regardless, because missing evidence never passes.
3. **L5 rescue:** considered only if forward rescued legs number at least 40 with hit ≥ ask and game-clustered t ≥ 3 against non-rescued vetoed legs. **Kill** it if, after 30 forward rescued legs, hit − ask < −3 pp.
4. **L4 re-lint:** a process rule, not a statistical claim. It ships with R2 if R2 is promoted. Audit it as `miss_after_news` share ≤ base miss share.
5. All of CLA-731 §8.5 (R2) still apply. Holm across the cumulative ledger, and Blaine's explicit yes.

---

## 7. Worked examples (from the executed shadow rows; all Dec 21–26)

- **Freeze beats refresh.** A kept 90–96c floor whose main line drifted down 2 pp or more by close: 21 such legs, and 20 hit. Under L1 they stay KEPT (shadow) and keep their slot. A refresh-veto design would have sent 20 winners to substitution.
- **No rescue.** A vetoed points floor at 92c whose main line rose 2 pp or more by close (`steam_rescue_shadow` true): 15 such legs, 13 hit. On a $5.00 ticket that already holds 10 KEPT legs, adding one at 86.7% against a 91.9c ask lowers P(win)/break-even by about 6% (e^−0.058). Substitute a different-player KEPT or P96 leg (CLA-731 §5.3, order 1).
- **News re-lint.** A teammate moves DTD→Out 60 min before tip, after a 4 h-early lint. L4 re-lints that game: own status, twin quote ≤ 60 s, ask ≥ 0.96 for R1. V1 stays as frozen. If the re-read ask is under 96c, R1 blocks the leg and the slot is refilled from another game, never with a tighter rung of the same player.

---

## 8. Multiple-testing ledger (proposed; not appended to any shared ledger)

| Test | Looks |
|---|---:|
| Open-age and placement-age staleness splits | 5 |
| Raw-entry news splits (the artifact) | 6 |
| Status-change news splits | 8 |
| Alt-close cross, alone, within, steam, Brier | 8 |
| Close-main cross, alone, within, either, steam ×2, Brier | 11 |
| Steam rescue | 1 |
| Lead-time split | 3 |
| Book-count split | 1 |
| Per-date and reliability tables | 2 |
| **Total** | **45** |

Cumulative count: CLA-659 24 + CLA-684 31 + CLA-731 32 + CLA-775 45 = **132**.

The strongest new contrasts are both re-cuts of V1:
- open V1 inside close-vetoed legs: z −3.44, p about 0.0006;
- V1 on books ≥ 2: z −3.21.

Neither survives Holm at 132 looks (threshold about 0.00038). No holdout was used.

---

## 9. Traps found

1. **ESPN re-dated injury notes.** Long-term "Out" entries get a new `date` every few days. Counting entries after a timestamp manufactures "news" (here a false z −3.57 interaction). Use status *changes* (new listing, DTD↔Out). Returns to active need a disappearance check, which this extract lacks.
2. **Placement sentinel.** `CLA-731_scripts/x731_prot.jsonl` stores a missing placement stamp as `pqt = 9999999999` (a `min` default). Treat `pqt ≥ 9e9` as null, or open ages and news windows come out wrong (P96 "median open age 22.6 h").
3. **Alt Over is not a sharp check.** The one-sided alt-Over close sits on the Kalshi ask for vetoed legs. Use the two-way main line.
4. **Open-age near constant.** 163 of 240 band legs share the 12.0–12.15 h morning capture, so "no staleness decay" holds only over 8–14 h.
5. In my first status-change pass, the league-wide "any change after placement" count was not filtered to the leg's game. I dropped that field and report only the game-filtered rows.

---

## 10. Limits

- NBA `*PROT` YES only: 5 slates, 33 games, 240 band legs, with vetoed legs in 29 games.
- The close is 4.4 min before tip and later than 86% of placements. It bounds a placement-time re-check from the late side; there is no intermediate 5M snapshot on disk.
- Injury changes come from 34 snapshots with 0.7–2.2 h capture lag, starting Dec 21 14:45 PT, so earlier Dec 21 changes are undercounted.
- Dabble, boosters and non-NBA sports are not measured.
- L2's book-count cut was found in-sample.
- I did not re-read `prewarm_pool.py`, `fast_parlay_placer.py` or `preplacement_gate.py`.

---

## 11. Files (`research/claude_architect/reports/CLA-775_scripts/`)

| File | Rows | Content |
|---|---:|---|
| `inj_events.jsonl` | 377 | Unique dated ESPN injury entries (team, player, status, news epoch `ne`, first-seen epoch `te`) |
| `inj_changes.jsonl` | 138 | Real status changes with `prev` status |
| `e1_prot_open.jsonl` | 1,119 | Open main-line stamps and book counts for `*PROT` YES legs (from CLA-659 e1) |
| `close_prot.jsonl` | 1,346 | Alt-Over close at the rung for `*PROT` legs (from CLA-285) |
| `close_twoway.jsonl` | 6,612 | Two-way close rows, Dec 21–26 (from CLA-285 book rows) |
| `x775.jsonl`, `x775b.jsonl`, `x775c.jsonl`, `x775d.jsonl` | 550 each | Successive joins: open/close book, sentinel fix and tiers, status-change windows, close main-line inversion |
| `shadow_cla775_legs.jsonl` | 550 | Executed shadow rows, schema `cla775.live_sharp_leg.v1` |
| `README.md` | — | Programs and check values |

===== END PRIOR REPORT research/claude_architect/reports/cla-775_live_and_sharp_market_integration_follow_through_on_report_c.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
