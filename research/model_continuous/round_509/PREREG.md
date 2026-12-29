# Round 509 preregistration — Scout #393 NBA KXNBATOTAL residual shape on Dec 2–17, 2026 PT settled chalk_capture pregame legs (exposed)

Written 2026-12-21, after metadata-only preflight (counts, cushion buckets, ask bands and ESPN line matches only) and before computing any outcome contrast for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (frozen audit stays at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks: the latest printed Model % reliability refresh already exists (`research/model_continuous/reliability_2026-11-29/`, Dec 15 / round 503; no new refresh for this Dec 21 date); the frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks; the November 29 holdout adds 0 qualifying held-out OOS; the round 450 CBB capture is not reopened and not scored.
- Rounds 502–508 are complete; round 509 had no partial work.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #393** (`scout-2026-12-16-393`, in `research/scout/FINDINGS.md` #393). It claims NBA total residuals are symmetric (no NFL-style skew) but 80%-band shoulders are ~2.6 pp thinner than a normal(sd) price, with rule: price KXNBATOTAL 80%-band legs off an empirical residual CDF and require empirical p >= ask + fee. Its stated test/kill: fit 2021-25, hold out 2026-27; kill if the shoulder gap is within +/-1 pp on 1,000+ games. It is not yet scored in `IDEA_QUEUE.md` or by any prior `model_continuous` round. Scout #395/#394 spread-side work was scored in round 505; #393's NBA TOTAL residual shape and over/under symmetry are not tested there. Other open 2026-12-16/17 scouts checked and not scoreable on this archive: #382 (ML vs +1.5 rung; 4 pregame NFL GAME chalk legs, no matched pairs), #383 (no NFL TEAMTOTAL rows), #392 (power de-vig on NBA ML; 6 pregame NBA GAME chalk legs), #375/#381 already covered by round 507.

New settled data note: `research/strategy_lab/chalk_capture/data/settled.jsonl` still ends at fetch Dec 18 (Dec 17 games); the Dec 18 and Dec 21 snapshots have 0 settled ticker-sides. So every leg here overlaps earlier exposed chalk outcomes: 753 of 783 overlap round 501 rows and 783 of 783 overlap round 505's NBA SPREAD/TOTAL cohort.

## Hypothesis and strongest counterargument

Scout #393 (2026-27 ESPN pickcenter totals, 290 games, exploratory): NBA total residual mean −0.04, skew 0.02, sd 17.63, OT 4.8% (+15.4 pts per OT game). At cushion 14.5 both over and under hit 0.769 vs normal 0.795; at 10.5 over 0.693 / under 0.714 vs normal 0.724; at 18.5 0.859 / 0.855 vs normal 0.853. Claim: symmetric residuals, shoulders thinner than normal, rule: price off empirical residual CDF and require empirical p >= ask + fee.

Registered contrasts on settled real-Kalshi NBA KXNBATOTAL chalk legs (ask 0.88–0.995; `side = yes` = Over X points, `side = no` = Under X points; `cushion` = closing total minus strike for Over, strike minus closing total for Under):
- **Look 1 (primary, Scout's kill criterion):** all matched pregame legs, mean of `y − ask − fee` (fee = `0.07 * ask * (1 − ask)`). Scout's rule blocks legs whose empirical p < ask + fee, predicting **negative** (legs hit below ask + fee); kill the block if **>= 0**.
- **Look 2 (secondary, symmetry claim):** Over legs minus Under legs, mean `y − mid`. Scout claims symmetric residuals, predicting **about zero** (no over/under skew).

The strongest counterargument is decisive for interpretation: this is an exposed diagnostic on already-opened outcomes, not held-out OOS. The legs settled Dec 2–17, 2026, before this preregistration; the same chalk_capture ticker-sides were already scored for Scout #255's ask-cent question in round 501 and for Scout #395 in round 505. The chalk band (ask 0.88–0.995) corresponds to cushions >= ~15 pts, so Scout's stated 10.5–14.5 shoulder region is barely covered: metadata-only preflight finds only **1 leg** in cushion 10.5–14.5 and **48** in 15–18.5, with 734 legs at cushion >= 19. The 2021-26 NBA closing totals + finals needed for Scout's own fit/holdout are not on disk; the reference empirical CDF here is fit on 2026-27 games on disk before Dec 2 only. The closing total is ESPN pickcenter, not the live Kalshi main line at quote time. Recorded asks and mids are not fills.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API):
- `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (17 snapshots, Dec 2–21, 2026 PT) and `settled.jsonl` (first appearance kept; conflicting duplicates fail).
- `data/raw/nba_v2/summary/*.json` (ESPN game summaries) for closing total (`pickcenter[0].overUnder`), game identity (date UTC, away/home abbreviations), and prior-sample final scores.
- Overlap check against `research/model_continuous/round_501/scout255_ask_cent_result.json` and `research/model_continuous/round_505/scout395_nba_sigma_result.json` rows.

Selection:
1. Snapshot rows: `sport = NBA`, `mtype = TOTAL`; settled ticker; side in `{yes, no}`; `0 < bid < ask < 1`; ask in `[0.88, 0.995]`; `spread <= 0.05`; `0 < hours_to_occ <= 16`; keep the row nearest to 5.0 hours before occurrence per `(ticker, side)` (tie: earliest `fetch_ts`, then sorted file/line); one row per `(ticker, side)`.
2. **Pregame filter (round 508's occ +3 h offset):** keep only selected rows with `hours_to_occ > 3.5`, i.e. at least ~0.5 h before real kickoff. Rows with `hours_to_occ <= 3.5` are treated as likely in-game quotes and excluded from the primary cohort.
3. Match `event` (`KXNBATOTAL-26DEC17...`) to an ESPN summary game by PT date (game UTC date converted to America/Los_Angeles; also allow PT date + 1 day) and away/home 3-letter codes with aliases `{NY:NYK, GS:GSW, NO:NOP, SA:SAS, UTAH:UTA, WSH:WAS, PHO:PHX, BRK:BKN, CHO:CHA}` on either side. Require non-null closing total. Drop unmatched legs.
4. `side = yes` = Over leg; `side = no` = Under leg. `y = 1` if settled result equals `side`, else 0. `mid = (ask + bid)/2`; `fee = 0.07 * ask * (1 − ask)`; `cushion = total − strike` (Over) or `strike − total` (Under).
5. Cluster by event key (`26DEC17ATLDEN`) so all rungs and both sides of one game share one cluster.

**Metadata-only preflight (no outcome direction opened):** 1,541 settled NBA TOTAL chalk legs (ask 0.88–0.995, nearest 5 h) -> 783 pregame (`hours_to_occ > 3.5`) legs in 75 games across 13 PT dates (Dec 2–8, 10–13, 16–17). All 783 events matched to ESPN closing totals. Over 402 / Under 381. Cushion buckets: 10.5–14.5: 1; 15–18.5: 48; 19–22.5: 254; 23–26.5: 274; >=27: 206. Ask range 0.88–0.99. Overlap with round 501 rows: 753/783; with round 505 rows: 783/783.

## Fixed contrasts and metrics

- Look 1: `mean(y − ask − fee)` over all cohort legs. 95% percentile bootstrap CI, 2,000 draws resampling whole game clusters (seed `509393`).
- Look 2: `mean(y − mid)` on Over legs minus `mean(y − mid)` on Under legs; independent game-cluster bootstrap (seed `509394`).
- Holm adjustment over these two looks only; raw p from split-normal approximation of the bootstrap CI (same method as rounds 505–508).

Descriptive only (not additional registered looks): hit rate, mean ask, mean mid, hit−mid, hit−ask, hit−ask−fee, Brier ask/mid, log loss (clipped to `[0.001, 0.999]`) by side, by cushion bucket, and by ask band `[0.88,0.93)`, `[0.93,0.95)`, `[0.95,0.995]`. Prior-reference shape check: fit the residual distribution (final total minus closing total) on ESPN 2026-27 games dated Oct 20–Dec 1, 2026 PT (before the scored cohort) and report each cohort leg's prior-normal p, prior-empirical p, and the set of legs that Scout's empirical rule (`empirical p < ask + fee`) would block, with its hit−ask−fee (descriptive, not a registered look).

## Look registration and decision rules

- New sample ID: `scout393_nba_kalshi_total_shape_dec2_17_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcome directions; if capacity is insufficient, do not score. Register both looks with `look_ledger.register_look` after computing them.
- Report as **exposed_n = eligible legs in the matched pregame cohort**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. If an interval excludes zero, report it as an exposed diagnostic only and state the overlap and single-date limits; do not adopt a rule.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not write outside this round folder, queue status lines, the look ledger, and backlog append.
