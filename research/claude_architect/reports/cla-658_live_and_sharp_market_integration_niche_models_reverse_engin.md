# CLA-658 — Live and Sharp-Market Integration: Niche Models & Reverse-Engineered Sharp Accounts

Claude Architect, worker 7. Written 2026-12-28, 06:34–07:00 AM PT. Research, spec and shadow prototype only. No bets, no RFQs, no SQLite or `-wal`/`-shm` files, no production edits, no daemon changes, no commits. Every number comes from jq passes over JSONL extracts that earlier briefs saved under `research/claude_architect/reports/`. Python was refused in this runner ("requires approval"), so the prototype `CLA-658_scripts/cla658_sharp_live_gate.py` **has not been run**. The programs and check values are in `CLA-658_scripts/README.md`. All results use slates before Dec 27, 2026. The Dec 27+ holdout was not opened.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche Models & Reverse-Engineered Sharp Accounts" (lines 45–62). Earlier briefs ran the static walk-forward on this section: CLA-194 (parent heading), CLA-195/285 (top traders), CLA-196/286 (niche repos) and CLA-189 (the numbered gap list). This brief asks the remaining question: what happens to each recipe when it runs against **live** sharp-book prices, injury news and in-game state, and how should it gate or boost a leg just before placement?

---

## 1. Bottom line

1. **None of the reverse-engineered recipes earns a probability offset.** The current tight Kalshi mid stays the leg probability (`p_leg = mid`), which repeats the finding of CLA-184/274/645. Three recipes become timing gates (hold or re-quote) and one becomes a rank-only shadow lead.
2. **Swisstony rule ("buy when devigged book − Kalshi ≥ 3 pp"), concurrent version:**
   - **NCAAB** (DraftKings close no more than 60 minutes after the last Kalshi quote, mid 85c+, 4,115 legs): the walk-forward gap offset is null (Brier +0.00002, SE 0.00022, 2,401 out-of-sample legs). The ≥ +3 pp bucket loses instead of winning: 81.6% hit against an 89.6 mid (49 legs). Spread NO legs in that bucket hit 78.4% against 90.2. A large NCAAB gap means one source is wrong, not that there is an edge.
   - **NBA props** (calibrated one-sided book close 0–3 h after the Kalshi quote, mid 85c+): when the book sits **3+ pp above the Kalshi mid**, legs beat the mid in both chronological windows. Dec 15–20 (≤ 60 min lag): +5.0 pp (SE 2.6). Dec 21–26: +7.1 (SE 2.3). Every one of 7 dates and both classes are positive. A threshold offset fitted on Dec 15–20 (+0.62 log-odds) cuts Brier on Dec 21–26 flagged legs by 0.0049 (game SE 0.0019, **z −2.6, 151 legs, 33 games**).
   - That is below the t ≥ 3.0 bar. The book close also post-dates the Kalshi quote. **Shadow lead S658-1, rank-only.** It needs an as-of alt-prop snapshot from the 5-minute Odds API feed before any forward test can count.
3. **Unabated "recency-of-move" book weighting:**
   - When the Kalshi quote is fresh (≤ 1 h before tip), a 2+ pp DraftKings move is fully absorbed: +0.2 against / −0.2 for.
   - When the Kalshi quote is stale (> 1 h) and the book later moved 2+ pp against our side, legs lose 3.4 pp in the first half and 5.5 in the second half (226 legs together).
   - So this is the CLA-645 re-quote trigger seen from the book side: **gate G-MOVE, hold and re-quote**, not a weight.
4. **"88M" probe-then-maker cascade.** In NBA/NHL single-leg shadow maker fills at 90c+, fills that came after the mid fell 2c+ hit 88.3% against a 91.0c fill price: −2.7 pp (SE 2.0, 290 legs; −3.6 / −0.5 / −11.9 across the three periods). The last mid prices them (−0.1). Kalshi tickets are RFQ combos, so this does not map to live tickets at all. For single-contract paper tests only: **cancel a resting bid when the mid falls 2c**.
5. **Stale-CLOB news pick-off** (the 88M edge source applied to injury news). After a 20+ minute player is ruled Out, teammates' 80c+ legs have the same Brier at the pre-news mid and the last pre-tip mid: NO 0.1038 / 0.1038 on 510 legs; YES 0.1066 / 0.1069 on 243 legs. Buying YES at the stale pre-news ask (88.1c) hit 88.1%, so there is nothing to snipe. News is a **hold/re-quote gate (G-NEWS)**, as CLA-114 found.
6. **Other recipes in the section: confirmed closed from earlier briefs, no new money:**
   - Becker maker-NO tail tilt.
   - Conviction-weighted sizing.
   - 50–70c entry band and the under-30c exclusion.
   - MoneyPuck starter prior: a hold gate only, before goalie confirmation.
   - DARKO half-lives.
   - Dimers team-total anchor.
   - Unabated median inversion.
7. **Placement contract** (spec only; needs Blaine's sign-off before any live use):
   - `p_leg = tight mid` at submit time.
   - Hold and re-quote when any of these trips: G-MOVE, G-STEAM (Kalshi mid −2c since screen), G-NEWS, G-AGE (quote older than 90 min) or G-INPLAY (recomputed at submit).
   - A missing book or news input is `NOT_EVALUATED`, never `PASS`.
   - S658-1 orders legs within a probability tier but never lifts `p_leg`.

---

## 2. Scope, data and guardrails

| Item | Value |
|---|---|
| Sports | NBA, NHL, NCAAB in the tests (the only ones with joined book and quote paths on disk). NFL, NCAAF and MLB are covered by the spec and by cited earlier briefs. No soccer, tennis, UFC. The reference document's 88M wallet is a tennis/soccer trader; only its **mechanics** are tested here, on core-sport Kalshi legs. |
| Live-ticket exclusions honoured | NCAAB legs are researched but stay banned from live tickets (`fast_parlay_placer.py` / `prewarm_pool.py` default). Every NCAAB finding below is research or veto-only. |
| Protected Picks | Every spec rule assumes Protected Picks on every ticket and `*PROT` on every YES player prop. |
| Dabble | All slip rules assume exactly 16 legs. |
| Ceiling rung cap | When the safer rung is at its exposure cap, switch players; never tighten the rung (CLA-306). |
| Data | `CLA-194_scripts/ncaab_bk.jsonl` (13,094 NCAAB legs, Dec 3–23, DraftKings open `pbo` and close `pbc` converted to our side, last and first Kalshi quote, `hz` hours from last quote to tip); `CLA-285_scripts/legs_book_nba.jsonl` (21,366 NBA prop legs, Odds API open/close by book, power/proportional devig, `qt` quote epoch, `sc` close snapshot epoch); `CLA-185_scripts/featx.jsonl` (32,368 graded legs, first/last/checkpoint quotes, `amin` path minimum ask); `CLA-114_scripts/rx.jsonl` (14,421 ESPN-event × Kalshi-leg rows) joined to `CLA-090_scripts/legs_fl.jsonl` (25,712 graded legs) for outcomes. |
| Timing discipline | Every probability compared is the Kalshi mid at a stated quote time. Book closes later than the quote are labelled look-ahead wherever they appear. |
| Splits | Chronological: expanding-window daily folds (T1), Dec 3–13 vs Dec 14–23 halves (T2), Dec 15–20 fit and Dec 21–26 test (T5), three periods including the Dec 26 forward slice (T3). |
| Standard errors | Game-clustered unless stated. |

---

## 3. Recipe map: what each reverse-engineered idea becomes in a live/sharp pipeline

| Recipe (reference doc) | Static verdict (earlier briefs) | Live/sharp question tested here | Verdict here | Role at placement |
|---|---|---|---|---|
| Swisstony: devigged book − prediction-market price > 3 pp → buy, hold to settlement | CLA-195/285: null on props vs ask; CLA-194: "book agrees" gain was close-line look-ahead | Does a **concurrent** book gap carry information beyond the current Kalshi mid? | NCAAB null/negative (T1). NBA props ≥ +3 pp above mid: +5 to +7 pp in both windows, WF z −2.6, look-ahead caveat (T5) | **S658-1 rank-only shadow** (NBA props); NCAAB large positive gap = data-mismatch flag |
| Unabated: weight books that moved recently | CLA-189: after a 3+ pt no-news move the last mid is calibrated | Is a book move after our quote a loss signal, and is it absorbed when the quote is fresh? | Absorbed when fresh; −3.4 / −5.5 pp when the Kalshi quote is stale and the book moved against (T2) | **G-MOVE hold/re-quote gate** |
| 88M: taker probe, then a cascade of maker orders | CLA-194: filled 90c+ legs hit 1.8 pp less; last mid prices it | Are maker fills adversely selected by steam? | Fills after a 2c+ mid drop: −2.7 pp vs fill price, priced by last mid (T3) | Single-contract paper only: cancel resting bid on 2c drop. Not applicable to RFQ tickets |
| 88M edge source: sharp external odds vs a stale order book | CLA-114: teammates' mids move +2.0c 10–20 min after an Out stamp | Can we profit by buying teammate legs in the stale window? | No: pre-news mid already calibrated (T4) | **G-NEWS hold/re-quote gate** |
| 88M entry band 50–70c, exclude under 30c | CLA-194: 50–60c −1.1 pp, 60–70c −0.2 pp vs ask | — | Closed; out of our 85%+ priority range anyway | None |
| 88M / Swisstony conviction-weighted sizing, fractional Kelly | CLA-194: top 5% by stake won 0 of 15; CLA-186: Kelly null | — | Closed | Flat dollar stakes as Blaine requests |
| Becker: be the maker selling to YES-biased takers; maker-NO in the tails | CLA-189: NO ceilings vs YES floors +0.5 ± 0.8, flips by half; no longshot bias at 95–99c | — | Closed | None |
| MoneyPuck starting-goalie probability | CLA-110/189: P(No.1 starts) Brier 0.195–0.202 vs 0.248; predicts own 5+ GA (17.6% vs 12.2%), not game 10+ | When can the prior act before confirmation? | Spec only (§6) | **G-GOALIE hold** on goalie-sensitive NHL legs until confirmation (~2:30 PM PT) |
| DARKO per-stat half-lives | CLA-189: minutes 2–3 games, rates 40/flat; still loses to the mid | — | Closed | Model hygiene only |
| Dimers team-total anchor | CLA-189: anchoring changes nothing on points legs | — | Closed | None |
| Unabated median-to-mean inversion | CLA-189: readings tie, neither beats the rung mid | — | Closed | None |
| Niche repos (edge-nba isotonic, SharpLab CLV, shadow-fill replays) | CLA-196/286: already covered; cal_p gap flag null | — | Closed | Reference only |

---

## 4. Executed tests

### T1 — Concurrent Swisstony gap, NCAAB (`ncaab_bk.jsonl`)

Filter: book close present, Kalshi width ≤ 5c, mid ≥ 0.85. Gap = `pbc − mid` (our-side DraftKings close probability minus the last Kalshi mid). The ESPN/DraftKings close is struck around tip, so `hz ≤ 1 h` means the book is at most about an hour later than the Kalshi quote. That is the closest the archive gets to a concurrent comparison.

All 6,858 legs together: hit 92.3%, mid 92.4 (−0.1, SE 0.5).

| Kalshi quote age | Gap bucket | Legs | Games | Hit % | Mid | Hit − mid (pp) | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| ≤ 1 h | ≥ +3 pp | 49 | 35 | 81.6 | 89.6 | **−7.9** | 7.6 |
| ≤ 1 h | 0 to +3 | 1,715 | 531 | 93.2 | 91.6 | +1.6 | 0.7 |
| ≤ 1 h | −3 to 0 | 2,179 | 559 | 90.2 | 92.2 | −2.0 | 0.8 |
| ≤ 1 h | ≤ −3 pp | 172 | 124 | 90.1 | 89.3 | +0.8 | 2.2 |
| 1–3 h | ≥ +3 | 16 | 16 | 68.8 | 89.3 | −20.6 | 11.4 |
| 1–3 h | 0 to +3 | 732 | 356 | 93.9 | 92.9 | +1.0 | 0.9 |
| 1–3 h | −3 to 0 | 848 | 415 | 91.7 | 92.9 | −1.1 | 1.1 |
| 3 h+ | 0 to +3 | 438 | 276 | 97.3 | 94.3 | +3.0 | 0.9 |
| 3 h+ | −3 to 0 | 624 | 362 | 94.9 | 94.4 | +0.5 | 1.0 |

The ±3 pp interior shows a small signed slope. It is largest when the quote is stale (3 h+), which is what look-ahead would produce. The concurrency test is the walk-forward fit:

- Model: `logit p = logit(mid) + b · clip(gap, ±3 pp)`.
- One-parameter Newton fit on all earlier dates, scored on each test date from Dec 10 (11 folds).
- Fitted `b` ranged 0.06–0.12 per pp. Out-of-sample Brier minus mid: **+0.000016** (SE across folds 0.00022) on 2,401 legs. **Null.**

By class (≤ 1 h, mid ≥ 0.85):

| Class | ≥ +3 | 0 to +3 | −3 to 0 | ≤ −3 |
|---|---|---|---|---|
| Spread (5,377 legs in all ages; 1,814 here) | 37 legs, 78.4 vs 90.2 (all NO) | 740, 94.5 vs 93.0 | 964, 93.2 vs 93.6 | 73, 91.8 vs 90.0 |
| Total | 12, 91.7 vs 87.6 | 974, 92.3 vs 90.6 | 1,200, 87.8 vs 91.0 | 99, 88.9 vs 88.8 |
| Moneyline | — | 1, 100 vs 88.5 | 15, 93.3 vs 92.3 | — |

The ≥ +3 pp "buy" bucket is the wrong way round in both halves:

| Half | Legs | Hit − mid (pp) | SE |
|---|---:|---:|---:|
| Dec 3–13 | 42 | −14.0 | 9.6 |
| Dec 14–23 | 31 | −1.8 | 6.1 |

Alternate spread and total rungs here are priced from the close line through an empirical error distribution (CLA-194, `ncaab_bk_ref.json`). A large positive gap on an alt spread NO is therefore partly a distribution-shape disagreement, not a pure book price. Treat it as a **data-mismatch flag (shadow veto)**, never a buy signal. NCAAB is off live tickets anyway.

### T2 — Unabated move-recency × Kalshi staleness, NCAAB

Book move = `pbc − pbo` (DraftKings open to close, our side). "Against" means −2 pp or more, "for" means +2 pp or more. Mid ≥ 0.85, width ≤ 5c.

| Kalshi quote age | Book move | Legs | Hit % | Mid | Hit − mid | SE |
|---|---|---:|---:|---:|---:|---:|
| ≤ 1 h | against | 583 | 89.4 | 89.2 | +0.2 | 1.9 |
| ≤ 1 h | flat | 2,666 | 92.1 | 92.7 | −0.7 | 0.7 |
| ≤ 1 h | for | 866 | 90.4 | 90.6 | −0.2 | 1.3 |
| 1–3 h | against | 162 | 87.0 | 89.8 | −2.7 | 3.1 |
| 1–3 h | for | 288 | 92.0 | 90.9 | +1.1 | 1.7 |
| 3 h+ | against | 64 | 81.3 | 89.7 | **−8.4** | 5.3 |
| 3 h+ | for | 143 | 95.1 | 91.6 | +3.5 | 2.0 |

Stability check: stale (> 1 h) and book against, compared with all other stale legs.

| Half | Stale and against | Other stale |
|---|---|---|
| Dec 3–13 | 122 legs, −3.4 (SE 3.5) | 1,380 legs, +1.0 (0.7) |
| Dec 14–23 | 104 legs, −5.5 (SE 5.0) | 1,137 legs, +0.4 (0.9) |

For fresh quotes, book-against is +1.3 (2.1) in the first half and −2.0 (3.9) in the second, so it is absorbed. Reading: once the Kalshi mid is fresh, it has already absorbed the book move (as CLA-643 found on NCAAB totals and CLA-594 on early NFL moves). The loss sits entirely in legs whose Kalshi quote **predates** the move. In production, that is a leg screened in the morning and placed without a re-quote. **G-MOVE: if the book has moved 2+ pp against our side since the Kalshi screening quote, re-quote and re-screen on the new mid.** A recency-weighted book blend would add nothing that the fresh mid does not already carry.

### T3 — 88M maker cascade × steam (`featx.jsonl`)

Shadow maker:

- Rest one tick above the first bid (`q = first bid + 1c`).
- Count it filled if the path's minimum ask reaches `q`.
- Filter: first ask ≥ 90c, first width ≤ 5c, at least 2 quotes, last width ≤ 5c.

"Against" means the last mid is 2c or more below the first mid. Core sports in this file are NBA and NHL.

| Group | Filled | Mid move | Legs | Hit % | Fill price `q` | Last mid | Hit − q | Hit − last mid | SE (vs q) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA/NHL | yes | against | 290 | 88.3 | 91.0 | 88.4 | **−2.7** | −0.1 | 2.0 |
| NBA/NHL | yes | flat | 1,652 | 92.7 | 92.3 | 92.1 | +0.4 | +0.6 | 0.7 |
| NBA/NHL | yes | for | 60 | 88.3 | 90.9 | 93.2 | −2.6 | −4.8 | 4.9 |
| NBA/NHL | no | flat | 1,451 | 92.0 | 91.9 | 92.9 | +0.1 | −0.9 | 0.7 |
| NCAAB | yes | against | 57 | 86.0 | 90.5 | 88.4 | −4.5 | −2.4 | 5.1 |
| NCAAB | yes | flat | 215 | 96.3 | 95.0 | 94.6 | +1.3 | +1.6 | 1.4 |

By period, NBA/NHL fills after a drop:

| Period | Legs | Hit − q (pp) | SE |
|---|---:|---:|---:|
| Dec 3–13 | 156 | −3.6 | 2.7 |
| Dec 14–25 | 120 | −0.5 | 2.7 |
| Dec 26 forward | 14 | −11.9 | 12.2 |

Fills without a drop: −0.1 / +0.4 / +0.9. The sign is consistent but no period is significant on its own.

Reading: the maker cascade is adversely selected exactly when the price moves against you. Your resting bid is what the falling ask hits. The current mid prices the leg correctly, so the loss is buying at a stale price. This matters only for **single-contract paper tests**. Live Kalshi tickets are RFQ combos and cannot rest per-leg maker orders, so the 88M mechanics have no live-ticket role.

### T4 — Stale-book news pick-off (`rx.jsonl` × `legs_fl.jsonl`)

Filter:

- Event: an ESPN Out event for a player averaging 20+ minutes over the prior 10 games (`eb10 ≥ 20`) who was not already out (`emin == 0`, `egap == 0`).
- Kalshi leg: a teammate's prop with a quote before the stamp (`m0`, spread ≤ 10c) and at least one quote after (`npost > 0`).
- One row per leg.

| Side | Pre-news mid band | Legs | Games | Hit % | Pre-news mid `m0` | Pre-news ask | Last mid `mL` | Brier `m0` | Brier `mL` | Hit − m0 (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO | ≥ 0.80 | 510 | 100 | 87.6 | 88.6 | 89.6 | 87.9 | 0.1038 | 0.1038 | −1.0 (1.4) |
| YES | ≥ 0.80 | 243 | 96 | 88.1 | 87.1 | 88.1 | 87.6 | 0.1066 | 0.1069 | +1.0 (2.1) |
| NO | < 0.80 | 253 | 96 | 76.7 | 72.4 | 73.3 | 71.2 | 0.1744 | 0.1771 | +4.3 (2.6) |
| YES | < 0.80 | 186 | 89 | 77.4 | 74.0 | 74.9 | 75.5 | 0.1730 | 0.1708 | +3.4 (2.9) |

In the 80c+ range we trade, the pre-news price is already as accurate as the post-news price. A taker who beat Kalshi to the news would buy YES at 88.1c and hit 88.1%. The 88M "stale CLOB" edge does not exist for us on high-probability props. News is a timing gate: re-quote, because the price **level** moves about 2c (CLA-114), but there is no accuracy to harvest. The < 80c rows show +3–4 pp on both sides of the same events, which looks like general under-80c noise rather than a news effect (CLA-189 found no longshot bias at the top end). They are out of scope and not followed up.

### T5 — Near-concurrent Swisstony gap, NBA props (`legs_book_nba.jsonl`)

Filter:

- Tracked legs (not placed rows), width ≤ 5c, not name-ambiguous.
- One-sided close book (the 85c+ alt-Over case).
- Calibrated with CLA-285's frozen walk-forward shifts (fit Dec 15–20: YES −0.2698, NO −0.4890 log-odds on `raw implied / 1.07`).
- Lag = close snapshot time − Kalshi quote time, from 0 to 180 minutes.
- Gap = calibrated book − Kalshi mid.

A linear gap offset (fit Dec 15–20, b = 0.156 per pp, 914 legs) **worsens** Dec 21–26 Brier by +0.00007. The relationship is a threshold, not a slope:

| Window, lag ≤ 60 min, mid ≥ 0.85 | Gap bucket | Legs | Games | Hit % | Mid | Hit − mid | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 21–26 | ≥ +3 pp | 110 | 33 | 95.5 | 88.4 | **+7.1** | 2.3 |
| Dec 21–26 | 0 to +3 | 685 | 33 | 89.1 | 89.8 | −0.8 | 1.1 |
| Dec 21–26 | −3 to 0 | 241 | 32 | 90.9 | 93.3 | −2.4 | 2.6 |
| Dec 15–20 | ≥ +3 pp | 97 | 25 | 93.8 | 88.8 | +5.0 | 2.6 |

Robustness of the ≥ +3 pp bucket:

| Cut | Legs | Hit − mid (pp) | SE |
|---|---:|---:|---:|
| Dec 15–20, lag 1–3 h | 30 | +4.0 | 4.3 |
| Dec 21–26, lag 1–3 h | 41 | +6.4 | 3.5 |
| Dec 15–20, NO ceilings | 29 | +6.5 | 4.3 |
| Dec 15–20, YES legs | 68 | +4.4 | 2.7 |
| Dec 21–26, NO ceilings | 31 | +10.1 | 3.3 |
| Dec 21–26, YES legs | 79 | +5.9 | 2.5 |

All 7 dates with ≥ 5 flagged legs are positive (+4.1 to +12.4).

By mid band (both windows, lag ≤ 3 h):

| Mid band | Gap ≥ +3: legs, hit vs mid | Hit − mid | Rest: legs, hit vs mid | Hit − mid |
|---|---|---|---|---|
| 80–85c | 310, 83.2 vs 82.0 | +1.3 (2.0) | 681, 79.9 vs 82.6 | −2.7 (1.6) |
| **85–90c** | **178, 94.4 vs 87.0** | **+7.4 (1.9)** | 1,018, 87.9 vs 87.5 | +0.4 (1.2) |
| 90c+ | 100, 95.0 vs 91.7 | +3.3 (2.1) | 1,326, 94.0 vs 93.2 | +0.7 (0.8) |

Flagged legs by stat family: rebounds +6.7 (2.2), points +3.3 (2.4), threes +2.4 (2.3), assists +1.8 (2.7).

Walk-forward threshold offset:

- Fit a single log-odds shift `k` on Dec 15–20 flagged legs (mid ≥ 0.85, lag 0–180 min): `k = +0.618` (127 legs).
- Score on Dec 21–26: 151 flagged legs in 33 games. The mid averages 88.5 and the shifted probability 93.4, against a hit rate of 95.4%.
- Brier change on flagged legs: **−0.00485, game SE 0.00188, z −2.58**. Across all 1,396 Dec 21–26 legs at 85c+: −0.00052.

Why this is a lead and not a rule:

1. **Look-ahead.** The close snapshot is about 4 minutes before tip and 20–180 minutes after the Kalshi quote. Late news would favour the book. Against that, the effect is no larger at 1–3 h lag than at 20–60 min, while news-driven look-ahead should grow with lag. So part of the effect may come from the book's alt-ladder shape rather than late information. Only an as-of snapshot settles it, and the archive has none: props exist only at the close (CLA-114, CLA-285).
2. **Selection.** The 85–90c band is the best of three bands seen after the fact (z 3.9 in sample). The out-of-sample threshold test is z 2.6, below the t ≥ 3.0 promotion bar.
3. **Consistency with CLA-285.** Placed `*PROT YES` legs where the book close agreed went 95.3% against 81.5% for the rest. That was also flagged as look-ahead, and it is the same mechanism.

**S658-1** (shadow, NBA props only):

- **Trigger:** calibrated one-sided book ≥ Kalshi mid + 3 pp, with the book snapshot no older than 5 minutes at the Kalshi quote time.
- **Ranking:** may order legs inside a probability tier.
- **Probability:** it may not lift `p_leg`. Log a shadow probability `sigmoid(logit(mid) + 0.618)`.
- **Excluded:** it may not admit a `*PROT YES` leg under 96c (that floor is a separate verdict, CLA-276/296).

The mirror side (book 3+ pp below the mid, "the book sees a breakout risk") had 1 leg at lag ≤ 60 minutes. It cannot be tested, so no veto is built from it.

### T6 — What could not be tested here and why

| Question | Blocker | Where to get it |
|---|---|---|
| NHL/NFL/NCAAF/MLB prop book-vs-mid gaps | No as-of prop book join on disk (CLA-284 NHL twin is close-only; NFL rushing ladders lack book) | Log `book_last_update`, `market_last_update` and the devigged side probability per leg at every Kalshi screen (§5) |
| Concurrent tail-total booster gaps (NHL NO Over 9.5, NBA/NFL tails) | CLA-643: the pool has no book timestamp on any leg; the tracker logs no core team-market quotes | Same logging; until then keep CLA-643's verdict (tail mid absorbs the DK move) |
| Dabble 16-leg accuracy under the gates | Graded Dabble legs end Dec 11 (CLA-111/112), with no book join | Forward shadow: score each Dabble leg's G-flags at slip build time |
| RFQ multiplier effect of S658-1 legs | No fills carry the flag | Forward shadow on RFQ quotes (research workers may not send RFQs; GB-145) |

---

## 5. Timing and staleness specification (Odds API 5-minute feed + Kalshi + news + live state)

### 5.1 Feature definitions (computed at screen time `t_s` and again at submit time `t_x`)

| Feature | Definition | Source | Missing value |
|---|---|---|---|
| `k_mid`, `k_w` | (ask + bid)/2 and ask − bid of the leg's side, from a fresh `GET /markets/{ticker}` orderbook at `t` | Kalshi | Leg not placeable |
| `k_age_s` | `t − ts(last orderbook change)` | Kalshi | treat as ∞ |
| `k_move` | `k_mid(t_x) − k_mid(t_s)` | Kalshi | 0 if `t_x = t_s` |
| `bk_p` | Devigged our-side probability. **Two-way:** median across books of the power devig. **One-sided alt Over (85c+ props):** `sigmoid(logit(median raw implied Over / 1.07) + δ_side)`, flipped for NO, with δ refit weekly by walk-forward (current δ_yes −0.270, δ_no −0.489, fit Dec 15–20) | Odds API `/odds` and `/events/{id}/odds` | `NOT_EVALUATED` |
| `bk_age_s` | `t − max(book_last_update)` over the books used (the per-book field, not the cache file mtime: CLA-635 found `sharp_age_min` is the mtime) | Odds API | `NOT_EVALUATED` |
| `bk_sync_s` | `abs(bk_snapshot_ts − k_quote_ts)` | both | `NOT_EVALUATED` |
| `gap` | `bk_p − k_mid` | derived | `NOT_EVALUATED` |
| `bk_move` | `bk_p(t) − bk_p(at t_s)` (our side) | Odds API history held in the shadow store | 0 if the first snapshot |
| `news_flag` | An ESPN or official-report status change (Out, Doubtful, GTD-new) for the leg's player, or for a teammate or opponent with ≥ 20 min average over the prior 10 games, stamped after `t_s − 20 min` | ESPN injuries, NBA official report, NHL goalie confirmations | `NOT_EVALUATED` (CLA-650: the prewarm injury gate fails open on None; this spec fails closed) |
| `in_play` | `now ≥ scheduled_start − 60 s` or the Kalshi/ESPN game status is live, **recomputed at `t_x`** | Kalshi event + ESPN scoreboard | treat as in play |
| `p1_start` (NHL) | Walk-forward P(No.1 goalie starts) from schedule and usage (CLA-189 `goalie_wf.jsonl` recipe) until the confirmation flag is set | Schedule, prior starts | `NOT_EVALUATED` |

### 5.2 Gates (first match wins; all evaluated at submit)

| Gate | Condition | Action | Evidence |
|---|---|---|---|
| G-INPLAY | `in_play` | **Block** the leg from pregame tickets | CLA-641: placed in-play −4.1 pp vs ask, first 20 min −10; CLA-644: in-game NBA legs ~85% at any ask |
| G-AGE | `k_age_s > 5400` (90 min) or `k_w > 0.05` | Re-quote; block if still true | CLA-607/629/637 |
| G-STEAM | `k_move ≤ −0.02` | Re-screen on the new mid; drop if the new mid fails the requested floor | CLA-645: −5.4 pp vs screen ask, calibrated to the current mid; T3 |
| G-MOVE | `bk_move ≤ −0.02` and `bk_sync_s ≤ 300` | Re-quote Kalshi and re-screen on the new mid | T2 (−3.4 / −5.5 pp stale; absorbed fresh) |
| G-NEWS | `news_flag` true | Hold until a Kalshi quote stamped at least 20 min after the news, then re-screen | T4; CLA-114 (+2.0c teammate move at 10–20 min) |
| G-GOALIE (NHL) | Goalie not confirmed and `p1_start < 0.60`, and the leg is goalie-sensitive (opponent skater points 3+, team goals-against tails) | Hold until confirmation (~2:30 PM PT) | CLA-110/189; not applied to NO Over 9.5 (no game-total effect) |
| G-NCAAB-CAP | NCAAB leg (research or paper only) | Re-check `min(cal_p, ask)` at submit | CLA-645 |
| G-MISMATCH (shadow) | `gap ≥ +0.03` on NCAAB spread or total | Log only (NCAAB is off live tickets) | T1 |
| S658-1 (shadow rank) | NBA prop, `gap ≥ +0.03`, `bk_sync_s ≤ 300`, one-sided calibrated book | Rank first inside its tier; `p_leg` unchanged; log `p_shadow` | T5 |

**Fail-closed rule.** A gate whose input is missing reports `NOT_EVALUATED`. The ticket-level audit lists each one, and a `NOT_EVALUATED` never counts as a pass. CLA-650 found steam gates blind on about half of NBA/NHL legs and all NFL legs. Until the Odds API feed carries per-leg `book_last_update`, G-MOVE and S658-1 are mostly `NOT_EVALUATED`.

### 5.3 Timing schedule for a pregame slate (PT)

| Time | Step |
|---|---|
| Screen (`t_s`), typically T−6 h to T−3 h | Build the pool; snapshot `k_mid`, `bk_p`, `bk_age_s`, statuses into an immutable pre-bet file. Do **not** treat the screen price as the placement price (CLA-645) |
| Every 5 min (Odds API feed cadence) | Update `bk_p` and `bk_move` for pool legs. Raise G-MOVE flags. Spend Odds API credits only on legs still in the pool. |
| NHL ~2:30 PM | Goalie confirmations; clear or keep G-GOALIE; finalise the Dabble 16 for NHL slates |
| Submit (`t_x`), as early as injury checks allow (Blaine's preference) | Re-quote every leg; run all gates; recompute `in_play`; build tickets from the survivors with `p_leg = k_mid(t_x)` |
| After fill | Verify fills in `data/real_kalshi_combos.jsonl` and `data/real_bets/<date>_<label>.json`; write the post-fill audit row |
| Settlement | Post-mortem attribution (§6.6) |

---

## 6. Impact on each leg family

### 6.1 Protected star floors (`*PROT YES`)

- **Admission:** `*PROT YES` stays at 96c+ ask on the protected quote (CLA-276/296: under 96c failed Dec 26, −6 pp). No sharp recipe changes that floor.
- **Book agreement:** S658-1 and CLA-285's book-agree split (95.3% vs 81.5%, look-ahead) point the same way. Among admissible 96c+ legs, prefer those where the concurrent book agrees. Never use book agreement to admit a 90–96c leg.
- **Gates:** G-NEWS and G-STEAM matter most for star floors. A teammate Out moves the level (CLA-114), so a stale screen overstates or understates the floor.

### 6.2 Right-tail breakouts

- Right-tail YES rungs sit below our 85%+ priority and are not tickets' anchor legs. On the NO-ceiling side, the T5 flagged NO ceilings (book above mid on our NO side) were +6.5 and +10.1 pp in the two windows. That supports ranking safer NO ceilings with book agreement (S658-1) but does not open tighter rungs.
- When the safer ceiling rung is at its exposure cap, **switch players** (CLA-306); a book gap never justifies dropping to a tighter rung.
- The mirror case (book below mid, a "breakout risk" veto) had no sample. It stays untested.

### 6.3 Independent extreme tail-total and spread boosters

- Kalshi tail-total mids absorb DraftKings moves when fresh (CLA-643; T2 fresh rows). Boosters keep `p_leg = tight mid`.
- G-MOVE applies to boosters screened early. NCAAB is the only sport with data; its stale-and-against legs lost 3–6 pp.
- NHL NO Over 9.5: G-GOALIE does **not** apply, since a single backup has no game-total effect (CLA-110). Keep the existing goalie/xG/referee vetting.
- Independence: same-team NHL NO-points legs carry ρ +0.12 (CLA-642). Boosters from different games remain the independent set.

### 6.4 Dabble 16-leg accuracy

- Dabble lines are static and Dabble prices are not Kalshi prices. Choose each Dabble leg by its true hit probability: the Kalshi tight mid on the matching rung, or a two-way book consensus when no Kalshi rung exists, re-checked at slip build.
- Apply G-NEWS, G-GOALIE (NHL after ~2:30 PM) and G-INPLAY. A Dabble slip is always **exactly 16 legs**: when a gate drops a leg, replace it with the next-best leg that passes, never ship 15.
- S658-1 is a tie-breaker between candidate legs of equal mid. CLA-194 showed a model edge over Dabble's implied price lost (51.2% vs 71.5%), so never pick by edge.

### 6.5 Combo multiplier efficiency (RFQ)

- Fills with an in-play leg sat +0.30 log above the fitted markup; single-sport fills sat −0.24 (CLA-645). G-INPLAY therefore protects the multiplier as well as hit rate.
- Swisstony's "hold to settlement" matches the locked-off auto-cash-out. Keep it off. Never create `research/live_tracker/cashout_monitor/LIVE_ENABLED`.
- Conviction sizing is rejected: stakes are the plain dollar amounts Blaine requests per ticket (the placer defaults to $5, so always pass `--stake`).

### 6.6 Pre-bet and post-mortem audit

- **Pre-bet snapshot** (immutable): every §5.1 feature at `t_s` and `t_x`, every gate verdict including `NOT_EVALUATED`, and `p_leg`.
- **Post-mortem** attributes each missed leg to the first matching cause:
  1. `in_play` at fill.
  2. A news event after `t_x`.
  3. `bk_move ≤ −2 pp` after `t_x` (book saw something).
  4. `k_move ≤ −2c` between `t_s` and `t_x` that went unacted.
  5. S658-1 disagreement (gap ≤ −3 pp at `t_x`).
  6. None: variance.

  This replaces the CLV-based attribution that CLA-098 found biased.

---

## 7. Prototype

`CLA-658_scripts/cla658_sharp_live_gate.py` (about 250 lines, standard library only, **never executed**) implements:

- `book_side_prob()`: power devig for two-way markets; calibrated one-sided alt Over.
- `features()`: the §5.1 fields from a leg dict holding screen and submit snapshots.
- `gates()`: the §5.2 table, first match wins, with `NOT_EVALUATED` handling.
- `shadow_row()`: the §8 schema.
- `--selftest`: hand-computable checks.
- CLI: `--legs legs.jsonl --out shadow.jsonl`.

It reads only JSONL. It opens no database or network, and it places nothing.

Core logic (pseudocode):

```
for leg in pool:
    f = features(leg.screen, leg.submit, leg.book_hist, leg.news, leg.game)
    if f.in_play:                              verdict = BLOCK("G-INPLAY")
    elif f.k_age_s > 5400 or f.k_w > 0.05:     verdict = REQUOTE("G-AGE")
    elif f.k_move <= -0.02:                    verdict = RESCREEN("G-STEAM")
    elif f.bk_move is not None and f.bk_sync_s <= 300 and f.bk_move <= -0.02:
                                               verdict = REQUOTE("G-MOVE")
    elif f.news_flag is None:                  verdict = NOT_EVALUATED("G-NEWS")
    elif f.news_flag:                          verdict = HOLD("G-NEWS")
    elif leg.sport == "nhl" and goalie_sensitive(leg) and not f.goalie_confirmed and (f.p1_start is None or f.p1_start < 0.60):
                                               verdict = HOLD("G-GOALIE")
    else:                                      verdict = PASS
    p_leg = f.k_mid                            # never shifted
    s658 = (leg.sport == "nba" and leg.is_prop and f.bk_onesided
            and f.bk_sync_s is not None and f.bk_sync_s <= 300 and f.gap is not None and f.gap >= 0.03)
    p_shadow = sigmoid(logit(f.k_mid) + 0.618) if s658 else None
    emit shadow_row(leg, f, verdict, p_leg, s658, p_shadow)
rank survivors by (p_leg tier, s658 desc, p_leg desc)
```

---

## 8. Shadow output schema — `cla658.sharp_live_gate.v1` (one JSON object per leg per evaluation)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla658.sharp_live_gate.v1"` |
| `eval_ts` | str ISO-8601 UTC | Evaluation time |
| `stage` | str | `"screen"` or `"submit"` |
| `slate_date` | str | PT date |
| `sport` | str | `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb` (anything else rejected) |
| `ticker`, `side` | str | Kalshi market and side |
| `leg_class` | str | `prot_yes`, `std_yes`, `no_ceiling`, `tail_total`, `spread`, `ml`, `dabble` |
| `k_mid`, `k_ask`, `k_bid`, `k_w`, `k_age_s`, `k_move` | float | Kalshi state |
| `bk_p`, `bk_kind`, `bk_n_books`, `bk_age_s`, `bk_sync_s`, `bk_move`, `gap` | float/str/int | Book state (`bk_kind` = `two_way_power`, `one_sided_cal`, `none`) |
| `delta_yes`, `delta_no`, `delta_fit_window` | float/str | Calibration constants in force |
| `news_flag`, `news_kind`, `news_age_s` | bool/str/int | Newest qualifying status change |
| `in_play` | bool | Recomputed at this evaluation |
| `goalie_confirmed`, `p1_start` | bool/float | NHL only |
| `gate` | str | First gate that fired, or `PASS` |
| `verdict` | str | `PASS`, `BLOCK`, `REQUOTE`, `RESCREEN`, `HOLD`, `NOT_EVALUATED` |
| `not_evaluated` | list[str] | Every gate that lacked inputs |
| `p_leg` | float | Always equals `k_mid` |
| `s658_flag`, `p_shadow` | bool/float | S658-1 lead and its shadow probability |
| `placed`, `ticket_label` | bool/str | Filled from the placer record after the fact (never written by this tool) |
| `outcome` | int/null | 1/0 after settlement |

---

## 9. Promotion criteria and multiple-testing ledger

### 9.1 Ledger for this brief

About **101 cells** were inspected across 11 passes:

- T1 buckets: 21.
- T1 walk-forward: 1.
- T1 by class: 9.
- T2 halves: 12.
- T3: 12 + 6.
- T4: 4.
- T5 walk-forward linear: 1.
- T5 buckets: 4.
- T5 stability: 17.
- T5 band/lag/family: 13.
- T5 walk-forward threshold: 1.

Holm at m = 101 needs |z| ≥ 3.5 for the strongest cell. Only the in-sample NBA 85–90c flagged cell clears it (z 3.9). It was chosen after the fact, so it does not count. The walk-forward threshold test (z 2.6) does not clear even an unadjusted t ≥ 3.0. **No promotion.** Add these 101 cells to the program-level multiple-testing ledger.

### 9.2 What S658-1 needs before Blaine sees it as a candidate

1. **As-of data first:** log per-leg Odds API alt-prop snapshots with `book_last_update`, and keep only rows with `bk_sync_s ≤ 300`. No close-line rows count.
2. **Forward sample:** at least 300 flagged NBA prop legs over at least 12 slates after logging starts (about 3–4 weeks at the T5 flag rate of ~11% of 85c+ legs). Hold out every third slate, untouched.
3. **Statistic:** flagged hit − mid with a game-clustered t ≥ 3.0 on the non-holdout slates, a Brier gain against the mid whose 95% CI excludes zero, and the same sign on the holdout.
4. **Paper test:** single contracts at the shadow probability only, with no ticket use until Blaine says yes.
5. **Even then** S658-1 only re-ranks. A `p_leg` uplift would need its own calibration test (reliability slope within 0.9–1.1 on the forward set).

### 9.3 Gates G-MOVE, G-NEWS, G-STEAM, G-AGE, G-INPLAY, G-GOALIE

These are process gates (hold or re-quote), not accuracy claims. They need no t-stat, but they do need Blaine's sign-off before any placer change. Production code is untouched.

---

## 10. Maya (Red-Team Auditor) — attacks on this report

1. **"S658-1 is just look-ahead."** Possibly. The close is later than every quote in T5. The counter-evidence (equal effect at 20–60 min and 1–3 h lag) is weak: 71 legs at 1–3 h. Verdict: rank-only, as-of data required. *Stands.*
2. **"Calibration deltas leak."** δ was fit on Dec 15–20 (CLA-285) and the scored window is Dec 21–26, so the threshold test is clean. The Dec 15–20 bucket row uses in-window δ and is labelled in-sample. *Stands.*
3. **"Name collisions inflate the book join."** `amb` legs dropped (CLA-285 trap). I saw one LAC "BMILLER" row whose book price (0.12 on a 0.67 NO) looks like a second-player mismatch. It sits at a negative lag, outside T5's 0–180 minute filter. A residual mismatch would push the book **away** from the truth and bias S658-1 toward null, not toward a false positive. *Low risk.*
4. **"T2's stale-move loss is the same as CLA-645's steam rule."** Largely yes. The book-side view adds a second trigger for legs whose Kalshi mid has not yet moved. In NCAAB, 226 such legs lost 3–6 pp. *Kept as a separate gate input; no separate claim.*
5. **"T3 fill logic is optimistic."** `amin ≤ q` assumes queue priority. Real fills would be fewer and even more adverse. That strengthens the conclusion. *Stands.*
6. **"Fee bugs."** No fee enters any result. All comparisons are hit rate and Brier against the mid. *N/A.*
7. **"Sample-size illusion in T4 < 80c rows."** +3–4 pp on both sides of the same events, at 2.6–2.9 SE, out of scope. *Not followed up; flagged.*

---

## 11. Sora (Nightly Dreamer) — three contrarian hypotheses for the backlog

1. **Book ladder shape as a dispersion signal (options-smile analogue).** If S658-1 survives as-of, the mechanism may be that sportsbooks quote a fatter alt-Over right tail than Kalshi on 85–90c rungs. Fit a per-player implied dispersion from the book's alt ladder and from the Kalshi ladder, and test whether "Kalshi skew steeper than book" predicts floor hits. Testable once as-of ladders are logged.
2. **Hazard-model staleness.** Model the Kalshi quote's "time to next reprice" as a survival process driven by Odds API move arrivals. Legs with high hazard (book moving, Kalshi not) are precisely G-MOVE. The hazard rate could replace the fixed 2 pp / 5 min thresholds.
3. **Adverse-selection meter for RFQ quotes (game theory).** RFQ makers price tickets knowing takers screen stale legs. Test whether quotes on tickets containing a G-MOVE leg carry a higher markup. That would show makers are already pricing our staleness, and that the gate also buys a better multiplier.

---

## 12. Reproduction

All programs are inline jq, run from absolute paths, and saved verbatim with check values in `research/claude_architect/reports/CLA-658_scripts/README.md`. Inputs are read-only extracts from CLA-090, CLA-114, CLA-185, CLA-194 and CLA-285 script folders. No file outside `CLA-658_scripts/` and this report was written.

Related earlier briefs: CLA-110, 114, 185, 189, 194, 195, 196, 276, 285, 286, 296, 306, 594, 607, 629, 635, 637, 641, 642, 643, 644, 645, 650.
