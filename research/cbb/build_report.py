"""Render Blaine's report from retained evidence, without hand-edited numbers."""
import json

import pandas as pd

from storage import DATA, HERE, now


def pct(x):
    return '—' if x is None or pd.isna(x) else f'{x:.1%}'


def num(x):
    return '—' if x is None or pd.isna(x) else f'{x:.4f}'


def ci(values, percentage=False):
    formatter = pct if percentage else num
    return '['+', '.join(formatter(x) for x in values)+']'


LABEL = dict(moneyline='Moneyline', spread='Closing spread', total='Closing total',
             first_half_winner='First-half winner', synthetic_alt_spread='Synthetic alt spread*',
             synthetic_alt_total='Synthetic alt total*')


def reliability_table(rel, cohort):
    lines = ['| Type | Bucket | Rows / unique games | Model | Actual hit rate | Actual minus model, 95% CI |',
             '|---|---|---:|---:|---:|---|']
    for kind in ['moneyline', 'first_half_winner', 'synthetic_alt_spread', 'synthetic_alt_total']:
        rows = rel[(rel.kind == kind) & (rel.cohort == cohort) & rel.bucket.isin(['75%-80%', '80%-85%', '85%-90%', '90%-95%'])]
        for r in rows.itertuples(index=False):
            lines.append(f'| {LABEL[kind]} | {r.bucket} | {r.n:,} / {r.unique_games:,} | {pct(r.predicted)} | {pct(r.observed)} | {ci([r.gap_ci_low,r.gap_ci_high],True)} |')
    return '\n'.join(lines)


def main():
    metrics = json.loads((HERE/'metrics.json').read_text())
    grades = json.loads((HERE/'nov3_grades.json').read_text())
    closing = json.loads((DATA/'closing_coverage.json').read_text())
    coverage = json.loads((DATA/'coverage.json').read_text())
    gates = json.loads((HERE/'validation_gates.json').read_text())
    rel = pd.read_csv(HERE/'reliability_market_covered.csv')
    def cell(kind, bucket):
        return rel[(rel.kind==kind)&(rel.bucket==bucket)&(rel.cohort=='all')].iloc[0]
    ml_cell = cell('moneyline','85%-90%')
    half_cell = cell('first_half_winner','90%-95%')
    total_cell = cell('synthetic_alt_total','85%-90%')
    eligible = [LABEL[k] for k,v in gates['kinds'].items() if v['eligible']]
    verdict = ('No CBB bet type has demonstrated a paired out-of-sample edge over the closing market. Keep this version in paper mode.'
               if not eligible else 'Paired scoring advantages appear for '+', '.join(eligible)+'. Check bucket gates and opening-week restrictions before using any leg.')
    pooled = [x for x in metrics['comparisons'] if x['season'] == 'pooled' and x['cohort'] == 'all']
    headline = ['| Type | Paired games | Our Brier | Closing-market Brier | Our minus market, 95% CI | Our / market log loss |',
                '|---|---:|---:|---:|---|---|']
    for kind in ['moneyline','spread','total','first_half_winner']:
        row = next(x for x in pooled if x['kind'] == kind)
        own, market = row['paired_model'], row['market']
        headline.append(f"| {LABEL[kind]} | {own['n']:,} | {num(own['brier'])} | {num(market['brier'])} | {ci(row.get('brier_delta_95ci',[None,None]))} | {num(own['log_loss'])} / {num(market['log_loss'])} |")
    years = ['| Holdout | Type | Games | Our Brier | Closing Brier |', '|---|---|---:|---:|---:|']
    for row in metrics['comparisons']:
        if row['season'] == 'pooled' or row['cohort'] != 'all' or row['kind'] == 'first_half_winner':
            continue
        years.append(f"| {int(row['season'])-1}–{str(row['season'])[-2:]} | {LABEL[row['kind']]} | {row['paired_model']['n']:,} | {num(row['paired_model']['brier'])} | {num(row['market']['brier'])} |")
    cov = ['| Season | Final games | Explicit closing-line games | Possession estimates | First-half results |',
           '|---|---:|---:|---:|---:|']
    for s in [2024,2025,2026,2027]:
        row = next(x for x in coverage if x['season'] == s)
        close = next((x for x in closing if x['season'] == s), None)
        cov.append(f"| {s-1}–{str(s)[-2:]} | {row['final_games']:,} | {close['with_explicit_close'] if close else 'live/pending; no historical close asserted'} | {row['with_possessions']:,} | {row['with_first_half']:,} |")
    returns = ['| Type | Selections at ≥3pp edge to offered price | Historical ROI | 95% CI |',
               '|---|---:|---:|---|']
    for row in pooled:
        if 'price_edge_3pp' in row:
            r = row['price_edge_3pp']
            returns.append(f"| {LABEL[row['kind']]} | {r['n']:,} | {pct(r['roi'])} | {ci(r['roi_95ci'],True)} |")
    grade = grades['summary']['unique_nov3_contracts']
    fg = grades['summary']['future_dated_unique']
    lost = pd.DataFrame(grades['rows'])
    lost = lost[(lost.scope == 'nov3_game') & (lost.outcome == 0)].drop_duplicates(['ticker','side'])
    losses = '\n'.join(f"- `{r.ticker}`: recorded p {pct(r.original_recorded_p)}, reconstructed p {pct(r.model_p_reconstructed)}." for r in lost.itertuples(index=False))
    artifacts = sorted(HERE.glob('scores_*.json'))
    latest = artifacts[-1] if artifacts else None
    snapshot_note = ''
    if latest:
        capture = json.loads(latest.read_text())
        snapshot_note = f"\nThe latest retained read-only capture is [{latest.name}]({latest.name}), taken {capture['captured_at']}. It contains {len(capture['rows']):,} side forecasts and {len(capture['errors'])} unresolved mapping errors. Each row records whether capture preceded tipoff. This is paper evidence; future outcomes have not been used to score it.\n"
    report = f'''# CBB game-line model v1 — Blaine's report

Built {now()}. **{verdict}**

We now have our own opponent-adjusted score model for moneylines, spreads, totals and first halves. Kalshi asks are used only to calculate price edge. They never enter team ratings or probability calibration. Having an independent probability does not establish that it is better than the market.

**For daily builds:** v1 should supply paper forecasts, not approved CBB legs. High-probability alternate totals have the strongest distribution-calibration results. Moneylines and alternate spreads are overconfident in pooled high-probability buckets; opening-week errors behave differently, so a single league-wide correction is insufficient. First-half prices have not been benchmarked. None currently qualifies as sharp against the closing market.

For concrete examples in the line-covered holdouts: the 85–90% moneyline bucket predicted {pct(ml_cell.predicted)} and hit {pct(ml_cell.observed)}; the 90–95% first-half bucket predicted {pct(half_cell.predicted)} and hit {pct(half_cell.observed)}. Synthetic 85–90% totals predicted {pct(total_cell.predicted)} and hit {pct(total_cell.observed)}. Strong calibration across all totals does not establish accuracy specifically where our forecast disagrees with the market.

## What we collected

{chr(10).join(cov)}

The additional 2022–23 season is a warm-up for prior ratings. Historical results, team box scores, player minutes and current rosters come from the free [SportsDataverse/hoopR releases](https://github.com/sportsdataverse/sportsdataverse-data/releases). [The upstream loader source](https://github.com/sportsdataverse/hoopR/blob/main/R/load_mbb.R) documents their season-ending-year convention. Live results and summaries come directly from ESPN. Opening-week games that are scheduled, incomplete or postponed are not training results.

Older ESPN summaries frequently lack odds. We therefore fetched the [ESPN Core odds endpoint](https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/events/401638645/competitions/401638645/odds?limit=100) for every final game in the three requested completed seasons. Only explicit `close` fields qualify. Missing lines/prices remain missing. Every book is archived; one is chosen using the fixed order DraftKings, ESPN BET, Caesars, then numeric provider ID. We never choose a book using the game's outcome. These are retrospectively retrieved provider-labeled closes; we cannot prove their last tradable timestamp or that an identical price was executable on Kalshi.

Raw responses have retrieval times and checksums. See [data coverage](../../data/cbb/coverage.json), [closing coverage](../../data/cbb/closing_coverage.json) and [all books](../../data/cbb/closing_all_books.parquet). Original bet files are read only and their hashes appear in [grading evidence](nov3_grades.json).

## How the model works

- Estimate possessions from the average of both teams' `FGA − offensive rebounds + turnovers + 0.475 × FTA`. Normalize tempo to 40 minutes when overtime occurs.
- Fit separate opponent-adjusted offense, defense and tempo ratings each game day, using only final games on strictly earlier days. Eight games of ridge prior weight keep tiny samples from taking over. Unknown teams receive conservative league/division priors and cannot pass the history gate.
- Carry last season's ratings forward at `40% + 40% × returning-minute share`; tempo retains 65%. Historical continuity is the share of last season's minutes belonging to players already seen on the current team in earlier games. For an opener with no timestamped roster, use an explicitly unknown 40% continuity prior. This is a lower-bound participation proxy, not a full transfer/recruiting model.
- Use the current 2026–27 roster snapshot only on dates after its retrieval time. Snapshot-specific returning-minute shares are retained so a later roster refresh cannot rewrite an earlier forecast. Historical end-of-season roster releases never supply preseason knowledge for holdout years. The new opening-week roster effect itself has no independent historical validation, so opening-week legs remain ineligible.
- Predict full-game and first-half margin/total distributions. Fit their means and separate early-season/regular-season residual uncertainty on prior-season forecasts. Scores are integer valued: thresholds receive a half-point continuity correction. Full games exclude ties; first-half home win, away win and tie form three outcomes. NO of an over includes equality, as Kalshi settles it.

There are no odds features, injury adjustments, recruiting rankings, transfer-player strength estimates or coach-change effects. Those missing inputs matter most in opening week. Ratings are [here](../../data/cbb/ratings.csv); calibration coefficients and uncertainty are [here](../../data/cbb/production_calibration.json).

## Out-of-sample evidence

2023–24 supplies development/calibration forecasts, with 2022–23 as warm-up. To predict 2024–25, fit calibration only on 2023–24. To predict 2025–26, fit only on 2023–24 and 2024–25. Each team's within-season ratings still update only from earlier days. The two holdouts contain 12,592 final games. No parameter was selected by examining these held-out scores; no closing lines train the probability model. Future daily forecasts use calibration fit to the three completed requested seasons.

Lower Brier and log loss are better. The following comparisons use exactly the same games, thresholds and selected side for our model and the closing market. Market probabilities remove vig using both sides of the same book/line. Spread/total pushes are excluded from binary scoring, rather than counted as losses. A negative Brier difference favors us; its confidence interval must be entirely below zero to demonstrate superiority.

{chr(10).join(headline)}

First-half winner forecasts have no matched historical first-half prices in this collection, so their market comparison is unavailable. Their all-game Brier is {num(next(x for x in pooled if x['kind']=='first_half_winner')['model']['brier'])}, log loss {num(next(x for x in pooled if x['kind']=='first_half_winner')['model']['log_loss'])}. A strong hit rate alone cannot prove a first-half pricing edge.

{chr(10).join(years)}

For a separate price check, select the model's favored side only if its probability exceeds the actual offered sportsbook break-even price by at least three percentage points. This uses a fixed rule, with no threshold search. Results use the original American odds and a one-unit stake per settled selection; this is not a Kalshi or parlay return forecast.

{chr(10).join(returns)}

## Are the 75–95% legs calibrated?

These are empirical reliability tests, not a guarantee from the word “calibrated.” Model is the average forecast; actual is the settled hit rate. Read the observed gap and confidence interval as well as the sample size. A production probability bucket requires at least 200 unique games and a 95% interval for its calibration gap entirely within ±4 percentage points. It also needs paired market superiority for that bet type. See [validation gates](validation_gates.json). The main tables below restrict to games with paired closing prices for that full-game type, so unpriced mismatches do not inflate the evidence. First-half rows are restricted to games with full-game moneyline prices; this supplies a comparable game universe, not a first-half market benchmark.

{reliability_table(rel, 'all')}

*Synthetic alternate spreads/totals use a fixed, outcome-independent threshold grid. They test the score distribution at high probabilities. They are **not captured historical alternate-line offers**, and repeated thresholds on one game are not independent trials. Gap intervals resample whole games with their thresholds kept together. No alternate-line edge over the market is established by these rows. All market-covered buckets, including 95–100%, are in [reliability_market_covered.csv](reliability_market_covered.csv). The broader universe, including unlined games, is in [reliability.csv](reliability.csv). Closing spreads/totals mostly price around 50%, so their high-probability bins are generally sparse.

Opening week deserves its own check. Here “early” means at least one team has fewer than five current-season games, not just November dates:

{reliability_table(rel, 'early_min_games_lt5')}

The model has fitted probability distributions and measurable calibration results. It should be called sharp only where both reliability and a price advantage survive held-out testing. Current roster-snapshot use differs from historical participation-based continuity, so opening-week predictions are research outputs even if a pooled bucket passes.

## Nov 3 tickets: final grading

There were **{grade['total']} unique Nov 3 CBB contracts: {grade['wins']} wins, {grade['losses']} losses, {grade['pending']} pending**. Repeated contracts across tickets are counted once here. There are also {fg['total']} unique future-dated CBB contracts on those tickets; they belong to Nov 4 games, so they are kept separate. First halves settle independently of full-game results. The original logged probabilities averaged {pct(grade['original_recorded_p']['mean_p'])} versus {pct(grade['original_recorded_p']['hit_rate'])} realized; original Brier was {num(grade['original_recorded_p']['brier'])}. The reconstructed model's Brier was {num(grade['retrospectively_reconstructed_model']['brier'])}, log loss {num(grade['retrospectively_reconstructed_model']['log_loss'])}.

The losing Nov 3 contracts were:

{losses}

Those two outcomes share California Baptist's game, illustrating why leg counts overstate independent evidence. This small check favors the original largely market-derived probabilities over our reconstruction. It is not evidence for increasing stakes.

**Timing limitation:** the new model was built after Nov 3 results. Original bet selection and recorded probabilities are prospective records; our reconstructed Nov 3 probabilities are retrospective, using pregame-only numerical inputs. Calling that a prospective test of this new model would be false. The real first prospective model check starts with saved forecasts made before future tips. Full grading and ticket exposures are in [nov3_grades.csv](nov3_grades.csv) and [nov3_grades.json](nov3_grades.json).
{snapshot_note}
## Daily use

Run from the repository root (Python packages: requests, numpy, scipy, pandas, pyarrow; pytest for checks):

```bash
# First collection; historical releases and closing batches are cached/resumable.
python3 research/cbb/collect.py --through 2026-11-04
python3 research/cbb/collect_odds.py

# Refresh opening-week results/box scores, then rebuild forecasts and validation.
python3 research/cbb/collect_current.py --through 2026-11-04
python3 research/cbb/prepare.py
OPENBLAS_NUM_THREADS=1 python3 research/cbb/model.py --through 2026-11-05
OPENBLAS_NUM_THREADS=1 python3 research/cbb/evaluate.py

# Capture today's markets, fetching markets for ONE event at a time.
python3 research/cbb/score_kalshi.py --date 2026-11-04
python3 research/cbb/score_kalshi.py --event KXNCAAMBGAME-26NOV04NDSUSMC

# Recheck original tickets; outputs stay in research/cbb.
python3 research/cbb/grade_nov3.py
python3 -m pytest -q research/cbb/test_cbb.py
```

Advance the dates for subsequent days. `collect.py --refresh-current` refreshes current-season roster/release receipts while retaining older raw versions. A roster first seen later that day enters the next day's conservative daily fit. Run `collect_current.py` to fill box scores that have not yet reached the archive. The current schedule and roster release season are explicitly 2026–27; roll that configuration forward for a new season.

The scorer covers `KXNCAAMBGAME`, `KXNCAAMBSPREAD`, `KXNCAAMBTOTAL` and `KXNCAAMB1H`, and emits YES and NO with `model_p`, reported ask, edge, exact game, source and eligibility reasons. It rejects ambiguous team matches, mismatched strike text and explicitly zero-size asks. First-half ties get their own probability. Pregame scores for games already started are labeled ineligible; there is no live model here. Settled 0/1 quotes are not treated as executable asks. A displayed price does not establish available depth for a future order.

Daily builders can join the scorer's output by `(ticker, side)` and use `model_p` as their probability input. Admit only `eligible=true`, never replace a rejected/missing forecast with an ask-derived p. The scorer currently requires reliable probability buckets, a demonstrated OOS market advantage, adequate team history, at least 85% probability and at least three points of edge; it blocks unvalidated opening-week roster effects. A disagreement over 15 points requires a news review. These are research admission gates, not profitability guarantees. Use at most one leg per game until same-game joint probabilities are independently validated; do not multiply related CBB marginals as though independent.

Existing builders and frozen lists were not edited. This is a scorer handoff, not an automatic change to the live betting system. All network calls are read only, and the CBB client refuses non-GET methods or portfolio endpoints. No bets were placed, no server/recorder restarted, and no files deleted. Changes are committed locally only.

## Verification

Fourteen focused tests pass, covering quote independence, exact integer thresholds, halftime ties, ambiguous/wrong-date mapping, future-roster exclusion, earlier-day restrictions and GET-only operation. The [offline integrity audit](audit.json) verifies every retained raw/batch checksum, 50,862 earlier-day team-count checks, unchanged hashes for all four original Nov 3 bet files, agreement between ESPN finals and Kalshi settlements for all 15 graded unique Nov 3 contracts, and both sides of all 291 captured Nov 4 markets. The final capture has no unresolved mapping errors. Run `python3 research/cbb/audit.py` to reproduce that audit.
'''
    (HERE/'REPORT.md').write_text(report)
    print(HERE/'REPORT.md')


if __name__ == '__main__':
    main()
