# Edge Scout notes (Dec 8 2026 PT, about 3:15 PM PT)

Companion to LEADERBOARD.md. Paper research only. Every claim below names the file it came from.

## 1. Standing-order rules that bind this role (BLAINE_STANDING_ORDERS.md)
- **Never touch** `master.db`, `snapshots.db`, `odds_hist.db`, `pm.db`, `*.box-store-snap-*`, the recorder, stall_watchdog, the :8787 app, Codex `forever2.sh` and its watchdog, the mass_search daemon, Firecrawl `run_loop.sh` (Never forget #20; section 12). Dec 8 `research/live_snipe/dec08_hp/` is an active placer (`ACTIVE_PLACER.txt`): read only.
- **No recursive grep/find/rg over `data/` or any `*.db*`** (Dec 1 1:58 PM PT section; disk hit 97% after a 15 GB copy). Read files by explicit path; use `--glob '!*.db*' --glob '!data/**'`.
- **Commit locally with `git commit --only <paths>`; never push** (rule 20, section 12). I only edit `research/edge_scout/`.
- **Bets come from our model, not Kalshi price; no fixed "fade the public" rules** (rules 9; section 2 line 56): public %, line movement and book prices are model inputs kept only if they improve OOS accuracy. So E8-E12 must be tested both directions and preregistered.
- **Science rules** (section 5): never assume a direction, test both ways, preregister, validate OOS, correct for multiple tests, promote only what replicates. 2026-27 season is the final held-out check; "tests must apply to this season".
- **OOS promotion gate**: `research/playbook/MODEL_INTEGRATION.md`; negative-results registry `research/NEGATIVE_RESULTS.md`.
- **Parlays only, $1 tickets until legs are proven OOS; every leg >= 80% on our own calibrated model; daily 5x4 floor-test grid** (rules 6-8, DAILY CHECKLIST). Winners go to Bet Placer / Dabble Picks only after OOS.
- **Never ask Blaine, never notify him** (rule 1; my brief): report to the main Grok Bot.
- Standing order #4 (place early) conflicts with price evidence that near tip is cheaper (leaderboard T13): report, do not change.
- Use Codex for heavy work via `research/codex_manager/CODEX_WORK_QUEUE.md` (rule 14); Codex was exhausted until Dec 9 11:37 PM PT per memory, then reset Dec 8 2:57 PM PT.

## 2. Where the key data and results live (read by path)
| What | Path |
|---|---|
| Real Kalshi tickets, fills, settlements, regrade rows (`graded_complete`, `missed_legs_final_regrade`) | `data/real_kalshi_combos.jsonl` (read-only; 779 rows at Dec 8 2:3x PM per Blindspots) |
| Dec 8 receipts / placer logs / blend-built legs | `data/real_bets/dec08_*_receipt.json`, `research/live_snipe/dec08_hp/placed_*.json`, `build5.py` (BLEND=1), `grow.sh` |
| Forward tracker (pre-tip model p, cal p, Kalshi ask/bid, graded) | `research/forward_tracker/log.jsonl`, `results.jsonl`, `report_2026-12-08.{md,csv,json}` (7,280 graded legs / 270 games) |
| Chalk capture / news watch quotes | `data/edge_watch/news_watch.db` (quote capture stalled since Dec 6 8:58 PM PT; do not open, it is a DB), Strategy Lab `chalk_capture` settled.jsonl |
| Calibration report, cal_blend params | `research/calibration/2026-12-08.md`, `data/iteration/cal_blend_v1.json` (live=false), `engine/cal_blend.py` |
| Market Scout (H1-H19 preregs, findings, large-parlay pricing) | `research/market_scout/` (`sweep14_H19_findings_2026-12-07.md`, `sweep13_H17_findings_2026-12-03.md`, `LARGE_PARLAY_PRICING.md`) |
| Strategy Lab (Exp 1-203, preregs, leg-selection grid) | `research/strategy_lab/EXPERIMENT_LOG.md`, `PREREG_REGISTRY.md`, `LEG_SELECTION_LEADERBOARD.md`, `exp*` files |
| Ideas Bot (269 ideas) | `research/ideas/IDEAS.md`, `ideas.jsonl`, `OUTBOX_*.md`, `README.md` (status lifecycle) |
| Scout / Web Scout | `research/scout/FINDINGS.md` (#1-#209), `research/web_scout/` |
| Model Researcher / continuous rounds | `research/model_researcher/`, `research/model_continuous/round_NNN/REPORT.md`, `research/model_continuous/IDEA_QUEUE.md` |
| Matchup Engineer | `research/matchup_features/REPORT.md`, `BACKLOG.md`, `results.json` |
| Dabble | `research/dabble_tracking/` (`picks_log.jsonl`, `slips/`, `evidence/`), calibration report Dabble sections |
| Playbook claims | `research/playbook/PLAYBOOK.md` (CONFIRMED/REFUTED/OPEN), `claims.json` |
| Blindspots | `research/blindspots/BLINDSPOTS.md` and dated notes |
| Daily grading | `research/daily_grading_YYYY-MM-DD/` (`grading/` holds only pending-classification notes) |
| Edge Scout own | `research/edge_scout/` (`edge_lib.py` screening library, `build_leaderboard.py`, `work/` caches: 113 MB of pickles, do not commit, rebuildable) |

## 3. E4 / E5 grading data (asked by Grok Bot)
- **E4 (blend)**: implementation `research/live_snipe/dec08_hp/build5.py` lines 87-104 under env `BLEND=1` ("Dec 8 2:35 PM PT (Blaine OK)"), driven by `grow.sh` (tickets CA-CL, built from ~2:57 PM PT, stop 3:48 PM PT). Per-leg fields `blend_p`, `blend_source`, `p_adj_preblend` go to `placed_C*.json` and the receipts. `engine/cal_blend.py` stays raw (`live=false`), so the app does not use the blend. build5.py edits and grow.sh were uncommitted at 3:00 PM PT. **No OOS games yet**: nothing blend-built has tipped or settled. First grade after the Dec 8 evening games settle (Dec 9).
- **E5 (gap > 10 pts)**: data = forward tracker (`log.jsonl` has `model_p`, `ask`, `gap8` flag; `results.jsonl` has settlements) and `data/real_kalshi_combos.jsonl` legs. OOS games exist: Dec 3-7 tips (live legs, 7,134 graded / 257 games by my recompute). For gap >= 10 pts: n=495 / 140 games, hit .622 vs ask .633, ROI -4.0% (negative). There is no frozen 10-pt rule yet, so these are exposed descriptive numbers until the rule is frozen; only legs logged after the freeze count.

## 4. Gaps: claimed edges with no OOS test
1. **Dabble 57.37% vs 52.9% break-even (n=67,485)** is reported as "a fair edge" (calibration report finding 4) but is not a frozen forward test, assumes the standard payout table, and the Dabble-line = book-line assumption is unverified. It is driven by the market line, not the model.
2. **Scout #208 / #202-#204** (medium-high / medium-low): in-sample or exploratory, not preregistered; no forward test queued.
3. **IDEA-253 bid-anchored cap**: pooled bar met (+2.00pp [-0.58,+4.95], n=2,828, 3 days) but per-sport signs are opposite (NBA +9.97, NHL -1.21) and it is TOO SHORT.
4. **Grid leads** (18 of 3,618): G5 NBA PRA flip +16.27 [+1.93,+31.29] has no frozen forward rule yet; 1Q total NO .65-.85 lead did not hold forward.
5. **E4 blend**: the live=false gate fails on 3 November nights yet the blend is used for ranking today by an env flag; there is no frozen OOS cohort definition yet (this leaderboard proposes one).
6. **E7 Bull/Bear**: log `research/edge_scout/bullbear_2026-12-08.jsonl` started Dec 8 (169 legs at the 3:02 PM PT grader summary, 0 graded); the grader (`bullbear_grade.py`) and BULLBEAR.md spec are written by a concurrent Edge Scout writer, not committed here; blend_p exists only for E4 blend-built legs.
7. **E8-E12 behavioral biases**: no Ideas Bot item, no test, no data prepared except `edge_lib.py` columns (recency, streak, sharp-vs-soft) which have not been screened.

## 5. Duplicated effort across helpers
- **Wide-spread / thin-book legs**: IDEA-13, 177, 253, 255, 256, 257, 262, 267, Market Scout H19b, Strategy Lab Exp 194/195/200, Scout #208 all revisit the same question (is the wide ask informative). One owner (Kalshi Market Scout) should hold it; Strategy Lab keeps the frozen ledgers.
- **Maker markup / combo pricing**: Market Scout (LARGE_PARLAY_PRICING, H17, H18), Strategy Lab (Exp 100, IDEA-42/151/208), Blindspots passes 58 and 80, Ideas 95/242 each re-estimate the haircut with different samples (LP 41% / 0.41, H17b 0.44, Blindspots 0.50-0.89 by leg count). H17a was withdrawn after Blindspots showed an artifact.
- **Three different "calibrated p"**: `engine/cal_blend.py` cal_blend_v1, `engine/alt_ladder.cal_prob` (forward tracker cal_p), and build5 `p_adj` family-shrink / `cal_use` policy. Exp 203 flags the "which p is our model" definition problem (5 of 24 BAa legs have cal_use below the .75 floor). This confuses any E4/E13 grade.
- **Forward trackers**: `research/forward_tracker`, `research/forward_checks/cbb_at_ask*`, chalk capture, paper_trial ledger, Strategy Lab exp ledgers overlap; the PREREG_REGISTRY already records several CLOSED-NO-DATA cohorts (paper-trial stopped Nov 29).
- **Line Movement Watcher and Correlation Analyst have no output folders**: `research/line_movement/` is an empty directory (created Dec 8) and nothing named for correlation exists under research/. Their work is spread across Market Scout (H4, H10, H15), Strategy Lab (Exp 173, 182, 183, 201) and Ideas. Route to them, but expect to supply the data/specs.
- **Quote capture single point of failure**: `news_watch.db` quote capture stalled (quote_changes=0 since Dec 6 8:58 PM PT); H10b, further prop sweeps and E3 depend on it (Data Guardian owns it; not touched).

## 6. Process notes
- Numbers in the leaderboard marked "my computation" come from `edge_lib.py` (reads `research/forward_tracker/log.jsonl`, `results.jsonl`, `data/real_kalshi_combos.jsonl`, `data/engine/quotes_{nba,nhl,nfl}.pkl`, `data/nba_factors/player_features.pkl`; no DB opened).
- Parent's E2 figures (.831 vs .834 ask, 485 legs) match the files (.8309 hit vs .8335 ask in Exp 203; .831 vs .833 in Blindspots pass 80).
- The "IDEA-###" ids requested by Grok Bot are the sequence numbers in `ideas.jsonl`; full ids carry the date.
