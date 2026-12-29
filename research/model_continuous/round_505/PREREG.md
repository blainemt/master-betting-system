# Round 505 preregistration — Scout #395 Kalshi NBA alt-rung sigma: KXNBASPREAD vs KXNBATOTAL, Dec 2–17, 2026 PT settled chalk_capture legs (exposed)

Written 2026-12-21, after metadata-only preflight (counts and matches only) and before opening outcome directions for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (frozen audit at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks: the December 18 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (round 503); the frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks; the November 29 holdout adds 0 qualifying held-out OOS; the round 450 CBB capture is not reopened and not scored.
- Rounds 501–504 are complete; round 505 had no partial work.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #395** (`scout-2026-12-17-395`, in `research/scout/FINDINGS.md` #395; script `research/web_scout/scout395_kalshi_nba_rungs_snapshot.py`). It tests the price side of #393/#394 and is not yet scored in `IDEA_QUEUE.md`.

New settled data note: `research/forward_tracker/results.jsonl` still ends at Dec 19 02:04 PT with only 116 Dec 18 tickers and 3 Dec 19 tickers settled, and after excluding ticker-sides already scored in rounds 494/496/498/500/502/503 only 2 Dec 18 NCAAB near-tip legs and 3 Dec 18 NBA legs remain. That is not a scoreable cohort. The chalk_capture snapshot archive gained a new `snap_2026-12-17.jsonl.gz` file after round 501's Dec 2–16 cohort; the Dec 2–17 archive has 3,256 settled near-tip NBA SPREAD/TOTAL chalk legs across 178 events matched to ESPN closing lines.

## Hypothesis and strongest counterargument

Scout #395 (exploratory single snapshot, Dec 17 23:32Z): Kalshi KXNBASPREAD implied sigma falls with |spread| at about one third the empirical slope; on tight near-tip games KXNBASPREAD 0.70–0.93 legs are rich at mid (−0.60 pp pooled / −2.00 pp bucketed) and lose after ask + fee, while KXNBATOTAL near-tip implied sigma matches empirical sd and 0.70–0.93 total legs are near fair (−0.34 pp at mid, +0.01c at maker bid). Stated rule: for >=80% NBA alt-rung legs, prefer KXNBATOTAL over KXNBASPREAD when |spread| < 9; only |spread| >= 9 KXNBASPREAD legs merit a paper track. This round asks whether, on settled real-Kalshi NBA spread and total alt-rung legs in the chalk band that overlaps Scout's 0.70–0.93 test band (ask 0.88–0.93), KXNBASPREAD legs beat the Kalshi mid by less than KXNBATOTAL legs (primary), and small-|spread| (<9) KXNBASPREAD legs beat the mid by less than large-|spread| (>=9) ones (secondary).

The strongest counterargument is that this is an exposed diagnostic on already-opened outcomes, not held-out OOS. The legs settled Dec 2–17, 2026, before this preregistration; the same 31,414 chalk_capture ticker-sides (Dec 2–16) were already scored for Scout #255's ask-cent question in round 501, so every pre-Dec-17 outcome used here has been seen before (new question, same outcomes). Only the Dec 17 snapshot file (93 NBA spread/total chalk legs in 3 games) is new. Scout #395 itself looked at only one Dec 17 snapshot (3 near-tip + overnight games, 142 spread legs) and its point estimates are noisy. The chalk capture only records ask 0.88–0.995 and spread <= 5c near 5h before occurrence, so Scout's 0.70–0.88 band is not covered; the test band is a narrower, higher-confidence slice where any sigma mispricing is smaller in probability points. The closing spread/total from ESPN pickcenter is the reference line, not the live Kalshi main line at quote time. Recorded asks and mids are not fills; no fee-adjusted return is claimed.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API):
- `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (16 snapshots, Dec 2–17) and `settled.jsonl`.
- `data/raw/nba_v2/summary/*.json` (ESPN game summaries) for closing spread/total (`pickcenter[0].spread`, `.overUnder`) and game identity (date UTC, away/home abbreviations).
- Exclusion/overlap check against `research/model_continuous/round_501/scout255_ask_cent_result.json` rows.

Selection:
1. Settlement: `settled.jsonl` rows with result in `{yes, no}`; first appearance kept, conflicting duplicates fail.
2. Snapshot rows: `sport = NBA`, `mtype` in `{SPREAD, TOTAL}`; settled ticker; side in `{yes, no}`; `0 < bid < ask < 1`; ask in `[0.88, 0.995]`; `spread <= 0.05`; `0 < hours_to_occ <= 16`; keep the row nearest to 5.0 hours before occurrence per `(ticker, side)` (tie: earliest `fetch_ts`, then sorted file/line).
3. Match `event` (`KXNBASPREAD-26DEC17ATLDEN`) to an ESPN summary game by PT date (game UTC date converted to America/Los_Angeles; also allow PT date + 1 day) and away/home 3-letter codes with aliases `{NY:NYK, GS:GSW, NO:NOP, SA:SAS, UTAH:UTA, WSH:WAS, PHO:PHX, BRK:BKN, CHO:CHA}` on either side. Require non-null closing spread and total. Drop unmatched legs.
4. One row per `(ticker, side)`; cluster by event (`KXNBASPREAD-...` / `KXNBATOTAL-...` collapsed to the shared game event key, i.e. the 6-letter team pair + date) so spread and total legs of the same game share one cluster.

**Metadata-only preflight (no outcome direction opened):** 3,256 eligible settled near-tip NBA SPREAD/TOTAL chalk legs in 178 events (76 games), Dec 2–17, 2026 PT; all 178 events matched to ESPN closing lines. In the registered ask band [0.88, 0.93]: counts and n are reported in `look_preflight.json` and `preflight_metadata.json` only after the frozen rule above; no hit or outcome quantity was computed before this file was written.

## Fixed contrasts and metrics

Outcome `y = 1` if the settled result equals the quoted side, else 0. `mid = (ask + bid)/2`. Look at legs with `ask` in `[0.88, 0.93]` (the intersection of Scout #395's 0.70–0.93 band with the chalk capture range).

- **Primary look (registered):** difference in mean `(y − mid)` between KXNBASPREAD legs and KXNBATOTAL legs in the ask band. Scout #395 predicts **negative** (spread legs rich, total legs closer to fair).
- **Secondary look (registered):** within KXNBASPREAD legs in the ask band, difference in mean `(y − mid)` between small-|closing spread| (<9) games and large-|closing spread| (>=9) games. Scout #394/#395 predict **negative** (small-spread spread legs richer).

Uncertainty: 2,000-draw percentile bootstrap resampling whole game clusters (seed `505395`); 95% interval and legs/games counts.

Descriptive only (not additional registered looks): hit rate, mean ask, mean mid, hit−mid, hit−ask, hit−ask−fee (fee = `0.07 * ask * (1 − ask)`), Brier ask/mid, log loss (clipped to `[0.001, 0.999]`), by mtype and ask band `[0.88,0.93)`, `[0.93,0.95)`, `[0.95,0.995]`; by |spread| bucket (<9, >=9); by date and sport-agnostic game count; overlap count with round 501 rows.

## Look registration and decision rules

- New sample ID: `scout395_nba_kalshi_sigma_dec2_17_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcome directions; if capacity is insufficient, do not score. Register both looks with `look_ledger.register_look` after computing them; Holm adjustment over these two looks only.
- Report as **exposed_n = eligible legs in the matched cohort**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. If the primary or secondary interval excludes zero in Scout's direction, report it as an exposed diagnostic only and state the overlap and single-date limits; do not adopt a routing rule.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not run the forward tracker grader or write outside this round folder, queue status lines, the look ledger, and backlog append.
