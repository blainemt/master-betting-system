"""Render the frozen R12 results; no tests, source fetches or scheduled writes."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
RUN=ROOT/'research/loop_runs/edge_r12_2026-10-31'


def fmt(x):return 'NA' if x is None else f'{x:+.6f}'


def main():
    r=json.loads((HERE/'results_r12.json').read_text())
    validation=json.loads((RUN/'validation.json').read_text());assert validation['status']=='PASS'
    text=['# Edge R12 results — 2026-10-31 PT','','**No FDR survivors. NOT_GO for all six hypotheses. No promotion; all R12 flags OFF.**','',
    'Preregistered in `72b33e8` before feature construction, fitting or statistical tests. Six NFL compound-play projections, 24 inferential endpoints, ONE Benjamini–Hochberg family at q=.10. Zero network / Odds API calls / spend.',
    '', 'The candidate sums individual play marks using exact finite convolution. Its comparator uses the same projected opportunity count, empirical marks, mean and variance, with a Gaussian tail approximation. Each raw tail is separately fitted as a single distribution-logit contrast plus strike calibration around the book-logit offset (ridge20). This tests higher-order distribution shape; no zero-hurdle or dispersion parameter is fitted. It is one mechanism in six position/market populations.',
    '', 'Sources: archived nflverse PBP 2020–2025 and weekly totals, conservative original modal odds contracts from read-only odds_hist.db. Train only 2023/2024; test2025 regular weeks1–18. Predictors use last25 earlier-day appearances, min10 games/30 play marks, and precede the earliest retained quote day. Missing/ambiguous/reconciliation-failed histories abstain. Played records with no opportunities can contribute zero opportunity counts; absent/DNP athletes are not zeros. Negative gains and recorded kneels are retained. Training priors/features never use future games. No October2026 outcomes or refits.',
    '', 'Actual lower observed median sportsbook decimal on each side, >=2 books >=5min prestart, paired median multiplicative no-vig benchmark. Fixed maximum-EV side policy: EV>=3% and probability gap>=3pp, ties Over. Whole-game bootstrap,9999 PCG64 draws; sampled sums divided by sampled counts, marginal95%CIs, centered one-sided p. Empty/<30-game endpoints keep p=1 in the full24-test BH family.',
    '', '| ID | Market/cohort | Train n/g | OOS n/g | Bets/g | W–L | ROI [95% CI] | ROI p/q | Incremental LL / q |',
    '|---|---|---|---|---|---|---|---|---|']
    for h in r['hypotheses']:
        c=h['endpoints']['C'];b=h['endpoints']['B'];w=h['bet_summary']
        text.append(f"| {h['id']} | {h['market']} {'/'.join(h['positions'])} | {h['train_n']}/{h['train_games']} | {h['test_n']}/{h['test_games']} | {c['n']}/{c['games']} | {w['wins']}–{w['losses']} | {fmt(c['effect'])} [{fmt(c['ci'][0])}, {fmt(c['ci'][1])}] | {c['p']:.4f}/{c['q']:.4f} | {fmt(b['effect'])} / {b['q']:.4f} |")
    text+=['','All six have >=184 OOS games before selection; none yields200 selected bets/100games. WR receiving and receptions select zero bets; TE/RB receiving are underpowered at26/26 and2/2. RB rushing115/98 ROI+1.29% spans losses; QB rushing80/71 loses5.96%. No incremental LL/Brier endpoint survives FDR. No NHL target was tested: these are distinct exposed NFL observations, not a retest or independent replication of the known NHL points family.',
    '', 'A=LL(raw median no-vig)−LL(candidate); B=LL(moment-matched fitted base)−LL(candidate); C=selected median-price ROI; D=Brier(base)−Brier(candidate). Positive favors candidate.',
    '', '| ID | Endpoint | N/g | Effect [95% CI] | p/q | State |','|---|---|---|---|---|---|']
    for h in r['hypotheses']:
        for k,e in h['endpoints'].items():text.append(f"| {h['id']} | {k} | {e['n']}/{e['games']} | {fmt(e['effect'])} [{fmt(e['ci'][0])}, {fmt(e['ci'][1])}] | {e['p']:.4f}/{e['q']:.4f} | {e['reason']} |")
    text+=['','GO requires >=200 selected bets/100games and all four endpoints q<=.10 with lower95%CIs>0, followed by prospective validation. No GO. The fitted Normal comparator is not the current live model. No timestamp-safe current-live archived pairs are available for this cohort; no hindsight reconstruction. Independent later closing snapshots are absent, so this cannot measure entry-to-close CLV. No live promotion or production/selector changes.',
    '', '## Forward infrastructure (Part A)',
    '', 'Implemented `forward_capture.py`: offline, zero-spend, idempotent first capture, append-only JSONL and short research-only lock. It loads EXACT frozen R7-05 coefficients from `cc4536b` and checks the original `4c5d006` protocol. Same modal/median-book rules, >=2 books, >=4 other names per exact-book/time menu, quotes >=5min prestart. Every append rechecks the game is future; no historical backfill and no existing entry rewrite. It embeds source quotes, menus, official schedule/roster identity receipts and capture time. Quote age is visible; no extra R5 freshness restriction is imposed on R7.',
    '', '**Initial capture at2026-11-01 00:03:49UTC (Oct31 PT):12 forecasts frozen,2 selected Unders,0settled,12pending.** Both selected games remain future at capture. Repeat added0 and preserved the ledger bytes. R7 grading now uses the existing `r5_paper.grade()` implementation via `grade --family r7`; R5 default behavior and its frozen model/protocol/ledger remain intact. R5 and R7 differ and must not be pooled as independent selections. R7 forward review waits for200settled bets/100games; pending entries establish no performance evidence.',
    '', 'Run on every edge-loop fire: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/forward_capture.py`. It also grades existing entries. Full operating instructions: FORWARD_CAPTURE.md. No crontab additions or scheduled-output edits.',
    '', '## Review, validation and limits',
    '', 'Latest paper-angle review promotes nothing: same-line CLV−.63pp; NHL early-SOG ROI−22.25%, NFL residual30 outcomes and NHL B2B15. News-lag observations do not supply a qualified frozen-bet GO; outside models have no certified forward GO. Plans are paper, not executed evidence. Matchup FINAL_REPORT promotes nothing; GAP_REGISTER records missing current-incumbent/as-of/source/selector certification. Existing live blend/TOI changes remain separate.',
    '', f"Audit PASS: {validation['receipt_rows']} quote/history receipts, {validation['oos_predictions']} OOS forecasts, {validation['direct_convolutions']} independent direct (non-FFT) convolution checks, all24 bootstrap endpoints and independent BH reconstruction. All prior histories rebuilt from raw PBP and weekly reconciliation, including unquoted appearances. Full hashes, coefficients, splits, exclusions and scores: results_r12.json; detailed receipts and validation in the run directory.",
    '', 'Historical PBP/weekly cache publication vintage is uncertified; revised historical data may differ from as-issued data. Weekly position is a retrospective role label, not certified pregame injury/lineup information. Fixed opportunities and iid play marks ignore within-game dependence and current role changes. Bootstrap conditions on fitted parameters. Previously exposed seasons are chronological OOS, not blind confirmation. Source reconciliation excluded97 receiving/catch player-games and16 rushing player-games; missingness is not random.',
    '', 'Reproduce with OPENBLAS_NUM_THREADS=1: r12_run.py, r12_validate.py, r12_report.py. No shared-database writes, betting/Kalshi placement paths, real bets, frozen pick lists or scheduled-job outputs changed. Full-suite evidence and final local commits: run STATUS.md. Local commits only; no push.']
    (HERE/'RESULTS_R12.md').write_text('\n'.join(text)+'\n')
    negative=['\n## 2026-10-31 — Edge R12 NFL compound-play shape projections — NOT_GO\n',
        'Preregistered72b33e8; six position/market hypotheses, earlier2023/2024 fit,2025 regular OOS; individual-play convolution versus identical-mean/variance Normal, fixed ridge20 distribution contrasts, actual observed lower median prices,9999 WHOLE-game draws, ONE24-endpoint BH q=.10. No endpoint survives FDR; no promotion, all R12 flags OFF. Exposed historical NFL evidence, not blind confirmation. No zero-hurdle/dispersion retuning.\n',
        '| ID | Target/cohort | Bets/g | ROI [95%CI] | ROI p/q | Incremental LL / q | Verdict |',
        '|---|---|---|---|---|---|---|']
    for h in r['hypotheses']:
        c=h['endpoints']['C'];b=h['endpoints']['B']
        negative.append(f"| {h['id']} | {h['market']} {'/'.join(h['positions'])} | {c['n']}/{c['games']} | {fmt(c['effect'])} [{fmt(c['ci'][0])}, {fmt(c['ci'][1])}] | {c['p']:.4f}/{c['q']:.4f} | {fmt(b['effect'])}/{b['q']:.4f} | NOT_GO; {c['reason']}; OFF |")
    negative+=['','No200-bet/100-game selected cohort; proper-score increments fail FDR. No archived certified current-live comparator or measured later-close CLV. No NHL target; no recurring-family survivor claim. All histories strictly earlier than target and quote days; individual-play sources reconcile to weekly official totals. Cache revision/as-issued vintage is uncertified; fixed opportunity/iid-play assumptions remain. Audit reconstructs histories, forecasts, real payouts, direct convolutions,24bootstrap endpoints/BH. RESULTS_R12.md/results_r12.json and run validation/receipts document full findings.',
        '', 'Part A operational change: EXACT frozen R7-05 first-capture appender and existing-grader hook, separate from immutable R5 protocol. Initial Oct31PT run froze12forecasts/2selectedUnders/0settled/12pending; repeat adds0. Append-only r7_forward/ledger.jsonl, capture before start, >=2books>=5min prestart, official pregame schedule/roster identity; zero calls/spend. Existing entries and real/frozen/scheduled betting outputs unchanged. Prospective formal review waits200settled/100games; no interim significance or live promotion. Command: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/forward_capture.py`.']
    path=ROOT/'research/NEGATIVE_RESULTS.md'
    if '## 2026-10-31 — Edge R12 NFL compound-play' not in path.read_text():
        with path.open('a') as f:f.write('\n'.join(negative)+'\n')

if __name__=='__main__':main()
