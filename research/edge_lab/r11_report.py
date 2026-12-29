"""Render the frozen R11 results; no additional testing or policy selection."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
RUN=ROOT/'research/loop_runs/edge_r11_2026-10-31'
def fmt(v):return 'NA' if v is None else f'{v:+.6f}'
def main():
 x=json.loads((HERE/'results_r11.json').read_text())
 audit=json.loads((RUN/'validation.json').read_text());assert audit['status']=='PASS'
 forward=json.loads((RUN/'forward_audit.json').read_text())
 overlap=json.loads((RUN/'overlap.json').read_text())
 lines=['# Edge R11 results — 2026-10-31','',f"Median-price ROI FDR survivors: {', '.join(x['survivors']) or 'none'}. Historical GO: {', '.join(x['go']) or 'none'}. No promotion; all R11 flags OFF.",
 '', 'Six zero-hurdle projection hypotheses preregistered in **33b0445** before feature construction/fitting/testing. One mechanism across NBA points/rebounds/assists/threes and NHL points/SOG. R2 explicitly excluded zero inflation; this tests played zero-stat frequency conditional on an otherwise identical NB projection, rather than retesting menu/clock/form/dispersion selectors.',
 '', 'Fit only season-start2023/2024; completed2025 chronological OOS. Earlier-day last25 played appearances (minimum10) supply NB mean and zero count. Earlier training-season league mean/dispersion priors; the candidate adds a shrinkage zero-hurdle contrast to an NB-augmented market-logit model. Both fixed ridge20 with training-only scaling. No holdout refit or threshold search. Training feature priors use the training cohort jointly; training rows are not OOF predictions. Historical seasons have been exposed before: this is not fresh blind confirmation.',
 '', 'Actual lower observed median sportsbook prices at the original modal half strike, >=2 books >=5min before start, median paired no-vig benchmark; no synthetic payouts or best-book optimization. One fixed policy: maximum candidate EV side, EV>=3% and book-probability gap>=3pp. Missing/invalid history abstains. Hurdle rescales the unchanged positive NB tail and changes the unconditional mean; no mean-preserving or causal participation claim.',
 '', 'Exactly24 endpoints, one BH q=.10 family;9999 whole-game PCG64 draws, ratio of sampled sums/counts, centered one-sided p and marginal95%CIs. Empty/<30-game/constant endpoints retain p=1. Fixed-fit inference omits training uncertainty.',
 '', '| ID | Market | Train n/g | OOS n/g | Bets/g | W–L | Median ROI [95% CI] | ROI p/q | Incremental LL / q |', '|---|---|---|---|---|---|---|---|---|']
 for h in x['hypotheses']:
  c=h['endpoints']['C'];b=h['endpoints']['B'];z=h.get('bet_summary',{})
  lines.append(f"| {h['id']} | {h['sport']} {h['target']} | {h['train_n']}/{h['train_games']} | {h['eligible_test_n']}/{h['eligible_test_games']} | {c['n']}/{c['games']} | {z.get('wins',0)}–{z.get('losses',0)} | {fmt(c['effect'])} [{fmt(c['ci'][0])}, {fmt(c['ci'][1])}] | {c['p']:.4f}/{c['q']:.4f} | {fmt(b['effect'])} / {b['q']:.4f} |")
 lines+=['','A=LL(median no-vig)−LL(candidate); B=LL(NB baseline)−LL(candidate); C=median-price ROI; D=Brier(NB baseline)−Brier(candidate). Positive favors candidate.','','| ID | Endpoint | N/g | Effect [95% CI] | p/q | State |','|---|---|---|---|---|---|']
 for h in x['hypotheses']:
  for k,e in h['endpoints'].items():lines.append(f"| {h['id']} | {k} | {e['n']}/{e['games']} | {fmt(e['effect'])} [{fmt(e['ci'][0])}, {fmt(e['ci'][1])}] | {e['p']:.4f}/{e['q']:.4f} | {e['reason']} |")
 lines+=['',f"All positive FDR endpoints: {json.dumps(x['fdr_discoveries'])}.",
 '', f"NHL points overlap with prior selected families: {json.dumps(overlap)}. All66 prior R7/R8/R10 bets recur, plus one additional already-exposed historical bet. This is not independent replication or67 new bets; zero-hurdle incremental LL/Brier fails.",
 '', 'GO requires >=200 bets/100 selected games and all four endpoints passing FDR with lower CIs>0, plus prospective frozen replication. Promotion additionally needs timestamp-safe paired CURRENT LIVE forecasts and nonworsening calibration/selector evidence. Archived current-live forecasts are unavailable here; the NB baseline is not the serving incumbent. No reconstruction with hindsight. Single archived pregame snapshots are closing proxies, not measured entry-to-close CLV. No live model/selector/flag changed.',
 '', f"Frozen R5/R7/R8 family forward audit: {forward['ledger_entries']} entries, {forward['grader']['settled']} settled bets, {forward['selected_games']} selected games, {forward['grader']['new_grades']} new grades, profit {forward['profit_units']} units, ROI undefined. Status {forward['grader']['status']}. Three completed Oct30 games are cached; no completed Oct31 boxes found at audit. Outcomes cannot backfill missing pregame receipts. The historical66 bets/47games/52–14/ROI+20.546% family remains exposed evidence; R10's repetition adds no new bets. No refit or interim significance test. Formal forward review waits for200 settled bets/100games. Operator needs to ensure explicit frozen pregame captures occur; this round adds no scheduler or capture hook.",
 '', 'State review: Oct31 paper-angle review promotes nothing; NHL early-SOG ROI−22.25%, NFL residual30 outcomes, NHL B2B15. Current pick scorecard ROI CI spans zero; real same-line closing comparison−0.63pp, and blend-versus-market forward LL CI spans zero. News lags are observations without a qualifying frozen-bet GO. Outside models lack a certified forward GO. Matchup FINAL_REPORT promotes nothing; gap register still has current-incumbent/as-of, source and selector-certification gaps. Existing Oct31 blend refit and previously promoted NHL missing-split-TOI fallback remain separate from this experiment.',
 '', f"Audit PASS: {audit['receipts']} quote/history receipts, {audit['oos_forecasts']} OOS forecasts, all24 endpoints/BH. Independent validator reconstructs complete last25 histories and training priors from raw boxes, zero-hurdle features, forecast coefficients, prices/policy/profits and inference. feature_source_manifest.json fingerprints all outcome and feature/league-prior boxes, including unquoted appearances; results_r11.json retains target-source hashes, coverage, exclusions, split dates and parameters. Raw box retrieval vintage is not certified, so prior-game availability is an assumption, not an ingestion-time certificate.",
 '', 'Reproduce: OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r11_run.py; then r11_validate.py and r11_report.py. Zero network/Odds API calls/spend, no credit-floor call needed. Shared SQLite read-only; no frozen pick lists/real bets/placement/live code or scheduled-job outputs changed. Full-suite outcome and local commits: run STATUS.md. No push.']
 (HERE/'RESULTS_R11.md').write_text('\n'.join(lines)+'\n')
 if x['survivors']:
  ss=['# R11 median-price statistical survivor — NOT_GO','','No promotion; all R11 flags OFF.']
  for h in x['hypotheses']:
   if h['roi_bh_discovery']:
    c=h['endpoints']['C'];b=h['endpoints']['B'];d=h['endpoints']['D']
    ss+=['',f"{h['id']} NHL points: **{c['n']} bets/{c['games']} games, 52 wins/15 losses, all Unders**. Median-price ROI **+18.75%**, 95%CI[+1.99%,+34.07%], p=.0067, round-wide BH q=.0804.",
     '', 'Fails the existing minimum200bets/100games and the incremental prediction gates:',
     '',f"- LL gain versus matched NB: {fmt(b['effect'])}, 95%CI {b['ci']}, q={b['q']:.4f}.",
     f"- Brier gain versus matched NB: {fmt(d['effect'])}, 95%CI {d['ci']}, q={d['q']:.4f}.",
     '', 'All66 R7/R8/R10 bets recur, plus one already-exposed historical loss. The NB baseline itself selects the known66 bets. This is inherited price evidence, not independent replication or proof that the zero-hurdle change helps.',
     '', 'Raw-book LL also survives FDR (gain+.00384249, CI[+.00136362,+.00627741], q=.0216); this does not override the failed NB comparison. Current-live archived pairs are unavailable, and no measured later-close CLV exists.',
     '', 'Frozen forward ledger:0entries/0settled/0games,0profit,ROI undefined. No refit/backfill; future pregame captures and200settled/100games are needed for the formal review. See RESULTS_R11.md and run overlap.json/forward_audit.json.']
  (HERE/'R11_SURVIVOR.md').write_text('\n'.join(ss)+'\n')
 print('Rendered R11:',x['survivors'],x['go'])
if __name__=='__main__':main()
