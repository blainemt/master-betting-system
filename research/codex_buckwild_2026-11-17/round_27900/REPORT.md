# Round 27900 — historical NFL clock and possession

## Head-coach review

R27899's unpriced soccer test lost to its simple baseline; R27897 connected a clock pipeline but had no historical possession test. Repeated unpriced replays, recycled samples and status-only rounds do not establish a betting edge. The five possible drills and selected clock comparison are in [PREREG.md](PREREG.md). A substantive critique of every prior report remains incomplete.

## Walk-forward result

Adding continuous clock terms to a period-aware model **did not meet the preregistered improvement criterion**. The comparison uses 208 historical 2025 NFL regular-season games in weeks 5–18, with four pre-play states per game; each week's fits use earlier weeks only. The baseline already includes score margin, possession, period and a closing-spread proxy. The candidate adds time remaining and its interactions with margin and spread. Each game receives equal weight.

| Metric | Baseline | Clock | Clock − baseline | 95% game-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---:|---:|
| Brier | 0.155315 | 0.155027 | −0.000288 | [−0.000835, +0.000298] | 0.6711 |
| Log loss | 0.467855 | 0.468121 | +0.000267 | [−0.001436, +0.002100] | 0.7816 |

Lower is better. Both intervals span zero. The archive contained 272 regular-season games; 270 were accepted, one was excluded for a regulation clock reversal and one for a tied final. Of accepted games, 62 early-season games form initial training history; earlier evaluation weeks enter later training. Test games averaged a 51.44% home-win rate; mean candidate forecast was 52.73%. In the descriptive 70–90% candidate band, 166 states from 86 games averaged 79.77% predicted versus 82.53% observed; these are correlated states, not independent legs, and this is not a calibration test.

This is an exposed retrospective archive, not an untouched prospective holdout. The [nflfastR field documentation](https://nflfastr.com/reference/fast_scraper.html) describes the possession-team and defense scores as pre-play and `spread_line` as the closing spread, positive for a home favorite. The historical spread's pre-kickoff availability, source revisions and live receipt times were not independently authenticated. The source features are therefore useful for a retrospective comparison only. Game-bootstrap intervals do not separately account for teams, weeks, model estimation, source revisions or the wider adaptive search. The baseline's period indicators carry coarse clock information. There are no matched native Kalshi asks, displayed size, fees or fills; no conclusion about market edge, paper ROI or executable stale quotes is possible.

## Custody and remaining work

The fixed [protocol](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/NFL_R27900_LIVE_CLOCK_LOOK.jsonl) were committed as `1b6c57014` before outcome access; the scorer and four passing synthetic tests were committed as `002aa341e` before the single run. The [result file](results.json) records the source hash, exclusions, folds and the paired scores. The [scored ledger record](../../codex_manager/look_ledger/NFL_R27900_LIVE_CLOCK_SCORED.jsonl) counts this as the first identified look for this family and sample; unindexed prior exposure cannot be excluded. Do not rerun or tune this look. Tests: `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27900 -p test_study.py -v`.

The already-open as-of A1/A3/A4 coefficient study remains formally reported unfit and unscored under its unchanged 30-slate, input-coverage and 150-eligible-observation gates; this report does not waive, retire or inspect its outcomes. The original NHL v2/v3 work and inclusive player-line reliability curve were reported in R27760 and R27830. A separate future clock test needs independently authenticated, timestamped state, pregame information and executable Kalshi prices; this result is not a promotion.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only result. No 750x+ paper ticket, calibrated ticket joint probability, verified fill, fee-adjusted EV or paper hit was produced. At gross 750x and 1000x, fair break-even is 0.1333% and 0.1000% respectively before costs. No sealed forward outcomes, live database, real-bet file, placement code or protected process was accessed; no bet, order or RFQ was placed. Broad regrading was not performed in this single-item round. Disk space was below 25 GiB; this round produced no bulky derived files to compress and deleted nothing.
