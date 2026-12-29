"""Render the frozen R6 artifacts; never fits or tests a variant."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent

def num(x): return 'unavailable' if x is None else f'{x:+.7f}'
def interval(e): return '['+', '.join(num(x) for x in e['ci'])+']'
def main():
    r=json.loads((HERE/'results_r6.json').read_text())
    lines=['# Edge R6 results — 2026-10-29','',
           '**NO_SURVIVORS. No live promotion.** Six new directional cross-market price models; zero BH discoveries across all 24 preregistered endpoints. Five models were evaluated; R6-05 failed its frozen nuisance-model optimizer and is unavailable, not a measured null. No settings were changed to rescue it.','',
           'Preregistration commit `6176df1` preceded every R6 panel, feature, fit and comparison. Fit only on season-start 2023/2024; test only on completed season-start 2025. This history was exposed in earlier research, so this is chronological OOS, not blind confirmation. No October 2026 outcomes were tested.','',
           'Quotes: original pre-outcome target/auxiliary modal contracts, at least two common sportsbook books at identical per-book snapshot timestamps; latest safe prices at least five minutes before start. Each side uses the lower observed median actual decimal price, retaining book and timestamp. Target half-integer strikes eliminate pushes; missing/DNP/ambiguous grades abstain. Auxiliary outcomes never determine eligibility.','',
           'Candidate: fixed ridge20 market-logit offset, intercept/target-strike calibration plus auxiliary-to-target strike ratio and auxiliary no-vig price. Base: identical-cohort intercept/strike calibration. No player effects. Exactly one fixed EV>=3%, absolute probability gap>=3pp side-selection policy. Full coefficients, scaling, training dates and source hashes are in results_r6.json; all evaluated OOS rows and price receipts are in r6_predictions.csv.','',
           'Inference: 9,999 whole-game PCG64 draws per populated endpoint, fixed preregistered seeds, ratio of resampled sums to resampled counts, centered one-sided p-values, marginal percentile 95% intervals. One BH q=.10 across all 24 endpoints, including failed/empty/underpowered p=1 placeholders. Fixed-fit intervals exclude parameter uncertainty.','',
           '| ID | Target ← auxiliary | Train n/games | OOS contracts/games | Selected bets/games | W–L | Verdict |',
           '|---|---|---:|---:|---:|---|---|']
    for h in r['hypotheses']:
        a=h['endpoints']['A']; c=h['endpoints']['C']; b=h.get('bet_summary',{})
        verdict='unavailable: frozen optimizer failed' if h.get('unavailable') else 'no GO / no BH discovery'
        n=h.get('test_n_available',a['n']); g=h.get('test_games_available',a['games'])
        lines.append(f"| {h['id']} | {h['target']} ← {h['auxiliary']} | {h['train_n']}/{h['train_games']} | {n}/{g} | {c['n']}/{c['games']} | {b.get('wins','—')}–{b.get('losses','—')} | {verdict} |")
    lines+=['','A = LL gain over raw median no-vig; B = LL gain over calibration; C = actual median-price ROI; D = Brier gain over calibration. Positive means better; ROI is per unit risk.','',
            '| ID | Endpoint | n/games | Effect | 95% game CI | p | BH q |', '|---|---|---:|---:|---|---:|---:|']
    for h in r['hypotheses']:
        for k,e in h['endpoints'].items():
            lines.append(f"| {h['id']} | {k} | {e['n']}/{e['games']} | {num(e['effect'])} | {interval(e)} | {e['p']:.4f} | {e['q']:.4f} |")
    lines+=['',
            'R6-01 NHL shots returned +1.10% on 67 bets/48 games, CI [−23.16%, +24.85%]; its incremental LL and Brier point gains were negative. R6-02 NBA assists returned −10.07% on 242 bets/177 games, CI [−22.30%, +2.40%]. R6-03 NBA rebounds made only three bets; its positive incremental forecast gains had intervals spanning zero. R6-04 and R6-06 generated no bets at the frozen gates. R6-06 improved raw-book LL nominally (p=.0407) but BH q=.9768 and no incremental calibration gain. None supports promotion.','',
            'R6-05 failed L-BFGS-B (`ABNORMAL`) while fitting the earlier-season nuisance base, before candidate testing. It had 11,799 train rows/850 games and an eligible test cohort retained in JSON. All four endpoints receive p=q=1; no retry with a looser tolerance, alternative optimizer or candidate settings. The initial runner halted here; a failure handler was added and the identical deterministic run resumed to record all six hypotheses. This changes error accounting only.','',
            'GO requires >=200 bets, >=100 games, positive lower CIs and BH passage for all A/B/C/D, including incremental LL/Brier over calibration. No hypothesis meets it. Archived timestamp-safe incumbent live forecasts on this historical cohort are unavailable, so live superiority cannot be established either. No R6_SURVIVOR.md is warranted. No probability, ranking, list, live code or real-bet file was changed.','',
            '| ID | Train dates | OOS dates | Exclusions |','|---|---|---|---|']
    for h in r['hypotheses']:
        lines.append(f"| {h['id']} | {h.get('train_dates','fit failed; 2023/2024 only')} | {h.get('test_dates','eligible 2025 only; not evaluated')} | {json.dumps(h['exclusions'],sort_keys=True)} |")
    lines+=['','| ID | Forecast | Brier | Log loss |','|---|---|---:|---:|']
    for h in r['hypotheses']:
        for name,s in h.get('scores',{}).items(): lines.append(f"| {h['id']} | {name} | {s['brier']:.7f} | {s['logloss']:.7f} |")
    lines+=['',
            'R5-03 prospective follow-up: registration/model frozen in `dae5989` before new observations, default OFF, research-only. Frozen coefficients reproduce every historical R5-03 forecast to 12 decimal places. Capture requires explicit `--paper`, fresh synchronized pregame prices and saved official schedule/roster identities. It records the exact highest-EV R5 side only when Under; Over selections are not converted. No new future observations have been ingested; no paper GO is claimed. Immutable entry receipts and separate idempotent grades are held only under research/edge_lab/r5_paper. First review is frozen at >=200 settled bets AND >=100 games, with no interim significance decisions. See its PREREG.md and OPERATIONS.md.','',
            'Existing paper status: outside_models remains NO-GO (no forward captures); news_lag has no qualifying paper selections or proof of model consumption. R5 documented gap-scan numeric GO but missing executable adjusted payouts/sharp-close receipts, so no full integrity-qualified GO. Early-SOG and other paper angles remain below their full gates. R6 did not recompute these exposed monitoring statistics as new hypotheses.','',
            'Validation: r6_validate.py independently reproduced all effects/CIs/p-values and BH, checked 18,739 OOS artifact rows and 37,478 offered prices against read-only source data, exact policy returns, temporal bounds and fingerprints. Six research paper regression checks passed. Full-suite result is recorded in the run STATUS.md and pytest.log. No paid/free network calls were made, so Odds API spend is zero and no credit-floor check was needed.','',
            'Limitations: historical source/selection coverage, uncertified raw-cache retrieval vintage (outcomes only), asynchronous quotes across books despite within-book cross-market synchrony, fixed-fit bootstrap, and no independent later close/CLV. No incumbent live win is claimed.','',
            'Reproduce offline: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r6_run.py`, then `python3 research/edge_lab/r6_validate.py` and `python3 research/edge_lab/r6_report.py`. No alternative settings are authorized.']
    (HERE/'RESULTS_R6.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__': main()
