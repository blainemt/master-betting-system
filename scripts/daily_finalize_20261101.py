"""Register completed daily evidence and append the operator log, without touching freezes."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/iteration'
def main():
 load=lambda name:json.loads((OUT/name).read_text())
 latest=load('latest.json')
 if not latest['at'].startswith('2026-11-01'):raise RuntimeError('Iteration has not completed today')
 audit=load('audit_2026-11-01.json');cal=load('cal_blend_v1.json');gate=load('cal_blend_gate_2026-11-01.json');clv=load('clv_report.json');rel=load('model_calibration.json')
 assert all(not audit[t]['changed_original_ids'] for t in ('pick_log','forecasts','list_snapshots'))
 assert not audit['historical_frozen_files_changed']
 reg=load('registry.json');reg.setdefault('calibrator_refits',[])
 reg['calibrator_refits']=[x for x in reg['calibrator_refits'] if x['version']!=gate['version']]+[gate]
 (OUT/'registry.json').write_text(json.dumps(reg,indent=2)+'\n')
 with (OUT/'CHANGELOG.md').open('a') as f:f.write(f"\n- 2026-11-01: {gate['version']}; live={cal['live']}, {cal['n_rows']} model-source contracts, every forward night improves raw Brier and LL. Real-market superiority gate={gate['vs_real_market']['passed']}; base model remains {reg['current']}. Original forecasts unchanged.\n")
 promotion=load('promotion_audit_2026-11-01.json')
 latest.update(promotion_audit=promotion,operator_date='2026-11-01',audit=audit,calibrator_gate=gate,clv_report=clv,tests='58 passed',code_commits=['6690e54','06a59c5'])
 (OUT/'run_2026-11-01.json').write_text(json.dumps(latest,indent=2)+'\n')
 g=audit['grading'];m=latest['calibration']['blended_prob'];wf=cal['walk_forward'][-1]
 lines=[
 '## 2026-11-01 ~08:15 PT daily run — Oct 31 finals + confirmed receipt catch-up',
 '- App :8787, recorder and refresh workers left running; no restart, order/bet actions, paid odds pull, backoff bypass or freeze rebuild. Concurrent R13 research files left untouched; commits stage own paths only.',
 '- First read-only sqlite snapshot check: 58,067 Oct31 PT pregame line rows across T-6h/T-2h/T-60m/T-15m/T-3m. DraftKings blocked source: 30 intentional errors. Intermittent Bovada (2), Dabble (1), RotoWire lineup/skater matching and news feed timeout errors retained; successful captures also present. Full source/slot receipts: snapshot_check_2026-11-01.json.',
 f"- Backup: /workspace/backups/master-betting/master.db.bak-20261101-preloop. All {audit['pick_log']['original_rows']:,} original pick-time rows, {audit['forecasts']['original_rows']:,} original forecast frozen fields and {audit['list_snapshots']['original_rows']:,} original list snapshots unchanged. Historical list exports through Oct31 unchanged; running worker updated today/tomorrow exports independently. Evidence: audit_2026-11-01.json.",
 f"- Grading observed since backup: {g['pick_log']['newly_graded_existing']:,} existing picks, {g['forecasts']['newly_graded_existing']} forecasts, {g['list_grades_added']} list grades; {g['pick_log']['new_rows']} appended picks, {g['ticket_log']['new_rows']} appended tickets. Finished-event unresolved: {audit['unresolved_finished']}; missing supported stats/participation remain unresolved. No unfinished events through Oct31 remained at initial check. Real captured closes refreshed; missing closes never synthesized.",
 '- Confirmed Oct31 Kalshi receipts imported: 125x/19 legs 18W-1L; 185x/21 20W-1L; 909x/40 33W-7L; 625x/35 29W-6L; 8:50 PT 4.8x/12 11W-1L. All five exact venue tickers finalized NO, payout $0. Three evening NFL fills (588.2x/39, 370.4x/31, 500x/37) are active/pending: some legs run through Monday Nov2, not all settle today. Prior Oct30 five exact-ticker NO/$0 settlements retained, with receipt reconciliation from Oct31 log; no invented extra ~10x fill. venue_settlements_2026-11-01.json retains official evidence.',
 '- Frozen v1 grading: explicit python3 -m daily_top50 --grade ran. Oct31 All100 NBA 8W/2L; NHL 61W/38L/1pending; no NFL All100. Props50 NBA/NFL/NHL v1 empty. Complete per-sport/date results: list_results_2026-11-01.json.',
 f"- Iteration: {latest['n']:,} independent leg-day outcomes, {latest['eval_n']:,} evaluation legs; blended hit {m.get('hit_rate',0):.2%} vs predicted {m.get('predicted',0):.2%}. {latest['status']}. LL current {latest['evaluation']['current']['log_loss']:.6f} vs candidate {latest['evaluation']['candidate']['log_loss']:.6f}. Strict game-clustered upper95<0 and >=2 slate dates gate retained; no unsupported promotion.",
 f"- Promotion audit: live scheduler auto-promoted {promotion['candidate']} versus v1; independent real-line game-clustered check {promotion['gate']}. Rollback={promotion['rollback']}. Original frozen forecasts preserved.",
 f"- Reliability: {rel['n_rows']:,} model-source probability rows, sources {rel['n_by_source']}; requested buckets, sports and market types incl alt lines. Market-derived probabilities excluded. No priced 80%+ N>=200 bucket has Wilson lower bound above break-even (direct comparable-cohort check). Overconfidence persists; earlier-night-only Platt diagnostics refit separately, no separate model-only deployment.",
 f"- Calibrator: {gate['version']}, N={cal['n_rows']:,}, live={cal['live']} because every forward night improves raw Brier and LL. Oct31 N={wf['n']}: LL raw {wf['ll_raw']:.6f} to calibrated {wf['ll_cal']:.6f}. Real-priced forward N={gate['vs_raw']['n']}/{gate['vs_raw']['games']} games/{len(gate['vs_raw']['dates'])} nights; LL vs raw {gate['vs_raw']['diff']:+.6f} CI {gate['vs_raw']['ci95']}; vs market {gate['vs_real_market']['diff']:+.6f} CI {gate['vs_real_market']['ci95']}. No real-market superiority claim; refit registered in registry/CHANGELOG.",
 f"- CLV: real same-line N={clv['all']['n']:,}/{clv['all']['games']} games, {clv['all']['mean_clv']:+.2%}, game95 {clv['all']['clv_ci95']}. Per-sport and lean cohorts in clv_report.json; no synthetic-line backtests used.",
 '- Labs/angles: read-only R13 review NOT_GO, zero FDR survivors, all flags OFF; historical reused panels are not new live confirmation. No eligible clue refit (N>=300 and >=8 dates); signal_clues_2026-11-01.json. Paper scorecards refreshed through normal iteration; no unqualified angle promoted.',
 '- Postmortem_2026-10-31.md/json: confident pregame 80%+ 46W/21L (12 market qualification, 8 noise, 1 minutes/TOI hypotheses); Best20 13W/7L; all frozen Less 21W/7L/2unresolved; all five real combo miss cohorts plus pending NFL. Raw archived Model, prior-only calibrated, saved calibrated, real book probability when available, actual and cause retained; book_nb kept separately as a derived reference. No Oct31 Dabble submission receipt in real_entries; placement/payout unverified. No one-slate distribution tweak.',
 '- Fixes: 6690e54 normalizes modern spaced NFL receipts, PASSYDS, JAC/JAX, raw model aliases and ask_now; no frozen row rewrite. Initial iterate exited 137 before report completion; 06a59c5 streams 2.7M quote observations to latest captures, preserving full news/rescheduled histories. Retry completed. Services not reloaded. Validation: 58 focused tests passed; dated scripts compile. Human follow-up remains supported evidence for unresolved grades and actual Dabble receipt if one was placed.',
 ]
 with (OUT/'daily_log.md').open('a') as f:f.write('\n'+'\n'.join(lines)+'\n')
 print(latest['status']);print(g);print('CLV',clv['all'])
if __name__=='__main__':main()
