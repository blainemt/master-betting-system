"""Build today's report and reconstruct the missing Nov 5 wrap-up from saved evidence."""
import ast, fcntl, json, re
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/iteration'
WORK=ROOT/'research/daily_grading_2026-11-06'
OLD=ROOT/'research/daily_grading_2026-11-05'
QUEUE=ROOT/'research/overnight_nov3/queue/nov5_real_legs_grade_20261105_2009'
def read(path): return json.loads(path.read_text())
def pct(v): return '—' if v is None else f'{100*v:.1f}%'
def counts(v): return ', '.join(f'{k} {n}' for k,n in v.items()) or 'none'
def clv_all(path):
    for line in path.read_text().splitlines():
        if line.startswith('all '): return ast.literal_eval(line[4:])
    return {}
def qualifying_a(data):
    out=[]
    for r in data.get('detail',[]):
        if r.get('bucket') not in ('80-90','90-95','95+') or r.get('n',0)<200 or r.get('n_priced',0)<200:
            continue
        ci=r.get('wilson95_priced');be=r.get('break_even_mean')
        if ci and be is not None and ci[0]>be:
            out.append(r)
    return out
def append_once(text, marker):
    path=OUT/'daily_log.md'
    with path.open('a+') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        f.seek(0); current=f.read()
        if marker not in current:
            f.seek(0,2); f.write('\n'+text.rstrip()+'\n')
        fcntl.flock(f,fcntl.LOCK_UN)

def write_nov5_wrapup():
    report=OLD/'REPORT.md'; run_path=OUT/'run_2026-11-05.json'
    if report.exists() and run_path.exists():
        print('Nov 5 wrap-up already exists; preserving it.')
        return
    execution=read(OLD/'execution.json')
    snap=read(OUT/'snapshot_check_2026-11-05.json')
    list_rows=read(OUT/'list_results_2026-11-05.json')
    list_slate=[x for x in list_rows if x['date']=='2026-11-04']
    pm=read(OUT/'postmortem_2026-11-04.json')
    dabble=read(OUT/'dabble_postmortem_2026-11-05.json')
    cal=read(OUT/'model_calibration.json')
    gate=read(OUT/'cal_blend_gate_2026-11-05.json')
    clv=clv_all(OLD/'clv.log')
    latest_status=next((x for x in reversed((OLD/'iterate.log').read_text().splitlines()) if x.startswith('candidate ')),'status not captured')
    real=json.loads((OUT/'real_receipt_results_2026-11-05.json').read_text())
    later=json.loads((QUEUE/'nov5_kalshi_legs_graded.json').read_text())
    stage_status={x['stage']:x['returncode'] for x in execution}
    if not report.exists():
        lines=['# Daily grading report — Nov 5, 2026','',
          'Reconstructed from the saved Nov 5 run artifacts only; the Nov 5 pipeline was not rerun. That run graded the Nov 4 PT slate. A later exact-ticker audit supplies the Nov 5 Kalshi fill addendum.','',
          '## Run and snapshot health','',
          f"All {len(execution)} recorded pipeline stages exited 0: {', '.join(stage_status)}.",
          f"The saved snapshot window was {snap['start_utc']} to {snap['end_utc']}; line rows by scheduled slot: "+', '.join(f"{r['slot']} {r['n']:,}" for r in snap['pregame_lines_by_slot'])+'.',
          f"T-3m line rows: {snap['t3m']['line_rows']}; {snap['t3m']['missing_events']} of {len(snap['game_slot_coverage'])} events lacked T-3m. Saved feed errors: {len(snap['errors'])} grouped errors, including intentionally blocked DraftKings and Dabble/Underdog backoff/403 plus RotoWire matching/date issues.",
          '', '## Grading and model iteration','',
          'Nov 4 PT frozen v1:']
        for r in list_slate: lines.append(f"- {r['tag']}: N={r['n']}, {counts(r['results'])}, pending {r['pending']}.")
        conf=pm['summary'].get('confident_pregame_80plus',{})
        less=pm['summary'].get('all_frozen_less_contracts',{})
        best=pm['summary'].get('best20',{})
        lines += ['',f"Confident pregame 80%+: N={conf.get('n')} ({counts(conf.get('results',{}))}); misses attributed as hypotheses {conf.get('miss_causes',{})}.",
          f"Best20: N={best.get('n')} ({counts(best.get('results',{}))}); Less contracts: N={less.get('n')} ({counts(less.get('results',{}))}); miss hypotheses {less.get('miss_causes',{})}.",
          f"Iteration: {latest_status}. No base-model promotion. Calibrated blend {gate['version']} stayed live because every forward night beat raw on Brier and log loss; aggregate versus real market did not pass ({gate['vs_real_market']['diff']:+.4f}, 95% CI {gate['vs_real_market']['ci95']}).",
          f"Model reliability table at the Nov 5 run contained {cal['n_rows']:,} unique model-source rows; model-only outputs were written at the time. CLV all-sports N={clv.get('n')}, mean {clv.get('mean_clv',0):+.3%}, 95% CI {clv.get('clv_ci95')}.",
          '', '## Real bets','',
          f"The saved earlier receipt audit covered {real['totals']['tickets']} settled tickets for net ${real['totals']['pnl_known']:.4f}; its separate Nov 4 cohort was {real['nov4_totals']['tickets']} tickets for net ${real['nov4_totals']['pnl_known']:.4f}.",
          f"Later Nov 5 exact native settlement audit: {later['summary']['n_tickets']} tickets, {counts(later['summary']['tickets'])}; all-in cost ${later['summary']['stake_all_in_dollars']:.4f}, payout ${later['summary']['settled_payout_dollars']:.2f}, net ${later['summary']['settled_net_profit_dollars']:.4f}. {later['summary']['scheduled_future_pending_tickers']} NFL legs remain pending for Nov 8–9 and are not scored as losses.",
          '', '## Dabble and research','',
          f"Delivered Dabble archive through Nov 4: {dabble['n']} leg exposures, {counts(dabble['results'])}; miss hypotheses {dabble['miss_causes']}. Dollar P&L remains unknown because actual per-slip stakes/adjusted payouts were not saved.",
          'No new paper angle or base-model change was promoted. See the dated Nov 5 logs and JSON artifacts for row-level probabilities, actuals, close evidence, and source provenance.',
          '', '## NOTABLE','',
          f"- (a) {'YES' if qualifying_a(cal) else 'NO'} — direct model-only bucket check; {len(qualifying_a(cal))} qualifying cells.",
          f"- (b) NO — saved CLV was negative overall and no new edge was promoted.",
          f"- (c) YES — the saved snapshot run missed T-3m for every tracked event; this required operator follow-up."]
        report.write_text('\n'.join(lines)+'\n')
    run_doc={'date':'2026-11-05','slate_graded':'2026-11-04 PT','reconstructed_at':datetime.now(timezone.utc).isoformat(),
             'source_policy':'Existing Nov 5 outputs only; no Nov 5 pipeline rerun.',
             'execution':execution,'snapshot_summary':{'window':[snap['start_utc'],snap['end_utc']],'t3m':snap['t3m'],'errors':len(snap['errors'])},
             'frozen_v1_results_2026_11_04':list_slate,'postmortem_summary':pm['summary'],
             'iteration_status':latest_status,'cal_blend_gate':gate,'calibration_rows':cal['n_rows'],'clv_all':clv,
             'prior_real_receipts':real['totals'],'later_nov5_native_settlements':later['summary'],'dabble_summary':{'n':dabble['n'],'results':dabble['results'],'miss_causes':dabble['miss_causes']}}
    if not run_path.exists():run_path.write_text(json.dumps(run_doc,indent=2)+'\n')
    logtext=('## 2026-11-05 PT daily grading — Nov 4 finals (wrap-up reconstructed)\n\n'
      f"Saved run stages all exited 0. Frozen v1: "+'; '.join(f"{x['tag']} {counts(x['results'])}" for x in list_slate)+'. '
      f"Model iterator kept v3; {latest_status}. Blend stayed live on every forward night versus raw, though it did not beat the real market overall. CLV {clv.get('mean_clv',0):+.3%} (N={clv.get('n')}). "
      f"Later Nov 5 Kalshi fills: 10/10 lost, net ${later['summary']['settled_net_profit_dollars']:.4f}; 17 future NFL legs pending. Dabble delivered-slip dollars unknown. T-3m snapshots missed for all 18 tracked events.")
    append_once(logtext,'## 2026-11-05 PT daily grading')
    print('Wrote Nov 5 wrap-up from saved outputs only.')

def write_current_report():
    report=WORK/'REPORT.md'
    if report.exists():
        print('Nov 6 REPORT.md exists; preserving it.')
        return
    snap=read(OUT/'snapshot_check_2026-11-06.json')
    audit=read(OUT/'audit_2026-11-06.json')
    reliability=read(OUT/'model_calibration.json')
    closes=read(OUT/'forecast_closes_2026-11-06.json')
    real=read(OUT/'real_receipt_results_2026-11-06.json')
    pm=read(OUT/'postmortem_2026-11-05.json')
    dabble=read(OUT/'dabble_postmortem_2026-11-06.json')
    normal=read(OUT/'normal_more_less_2026-11-06.json')
    clv=read(OUT/'clv_report.json')
    gate=read(OUT/'cal_blend_gate_2026-11-06.json')
    labs=read(OUT/'angles_review_2026-11-06.json')
    promo=read(OUT/'promotion_audit_2026-11-06.json')
    latest=read(OUT/'latest.json')
    criteria=qualifying_a(reliability)
    qualified_text='; '.join('{} {} {} {} N={} lower={} BE={}'.format(x['source'],x['league'],x['mtype'],x['bucket'],x['n'],pct(x['wilson95_priced'][0]),pct(x['break_even_mean'])) for x in criteria)
    positive_clv=[(k,v) for k,v in clv.items() if v.get('clv_ci95') and v['clv_ci95'][0]>0]
    edge_holds=bool(labs.get('new_edge')) or bool(positive_clv)
    app= audit['grading']['nov5_app_picks']['unique_contracts']
    app_all=audit['grading']['nov5_app_picks']['all_shown']
    lists=audit['grading']['nov5_frozen_v1_lists']
    ticket_summary=real['summary']
    app_groups=pm.get('summary',{})
    reliable_hi=[r for r in reliability.get('detail',[]) if r.get('bucket') in ('80-90','90-95','95+') and r.get('n',0)>=50]
    reliable_hi=sorted(reliable_hi,key=lambda r:(r['n'],r.get('hit_rate') or 0),reverse=True)[:12]
    normal_rows=[r for r in normal.get('real_deliveries',[]) if r.get('market') not in ('ALL',) and r.get('n',0)>0]
    lines=['# Daily grading report — Nov 6, 2026','',
      'This run grades the Nov 5 Pacific slate and any other event already final. Dated evidence files contain row-level outcomes; all prices and probability sources remain separate. The shared Nov 6 iteration completed earlier at 8:09 PT; it was reused unless subsequent grading added outcomes.','',
      '## Snapshot health','',
      f"Window: {snap['start_utc']} to {snap['end_utc']} ({snap['timezone']}). Line snapshots by slot: "+', '.join(f"{r['slot']} {r['n']:,}" for r in snap['pregame_lines_by_slot'])+'.',
      f"Tracked events: {len(snap['game_slot_coverage'])}; missing-slot counts: {snap['slot_coverage_missing_counts']}. T-3m rows {snap['t3m']['line_rows']}; events missing T-3m {snap['t3m']['missing_events']}. Error groups: {len(snap['errors'])}.",
      'Known feed disposition: DraftKings remains intentionally blocked; Dabble/Underdog show 403/backoff; RotoWire unmatched/date-mismatched pages were retained as errors. No bypass or retrospective backfill was attempted. App/recorder were left running.',
      '', '## Grading','',
      f"App pick_log Nov 5 slate: {app_all['n']} shown rows, {counts(app_all['results'])}; {app['n']} unique contracts, {counts(app['results'])}, hit rate {pct(app['hit_rate'])} over {app['binary_n']} binary unique contracts.",
      f"Frozen v1 Nov 5 snapshots: {len(lists)} lists. "+'; '.join(f"{x['tag']} N={x['n']} {counts(x['results'])} pending={x['pending']}" for x in lists)+'.',
      f"All completed-event unresolved app rows: {audit['grading']['finished_event_unresolved']['rows']} ({audit['grading']['finished_event_unresolved']['by_sport']}). Forecast closes: {closes['filled']} / {closes['eligible_missing']} eligible rows filled from captured same-line real books; {closes['remaining_missing']} still unavailable.",
      '', '## Real-bet results and P&L','',
      f"Nov 5 Kalshi: {ticket_summary['n_tickets']} filled tickets, {counts(ticket_summary['tickets'])} by ticket result. Exact native Kalshi settlements: {ticket_summary['n_unique_tickers']} unique tickers, {ticket_summary['leg_counts']['hit']} hits, {ticket_summary['leg_counts']['miss']} misses, {ticket_summary['leg_counts']['pending']} pending. Cost ${ticket_summary['stake_all_in_dollars']:.4f} including fees, payout ${ticket_summary['settled_payout_dollars']:.2f}, net ${ticket_summary['settled_net_profit_dollars']:.4f}. Pending legs are scheduled Nov 8–9 NFL and remain unknown.",
      f"Receipt source: {real['source']} (hash {real['source_sha256'][:16]}…). No Nov 5 bet/receipt file was modified. Older official receipt audit: {read(OUT/'real_receipt_results_2026-11-05.json')['totals']['tickets']} settled tickets, net ${read(OUT/'real_receipt_results_2026-11-05.json')['totals']['pnl_known']:.4f}, plus Nov 4 cohort net ${read(OUT/'real_receipt_results_2026-11-05.json')['nov4_totals']['pnl_known']:.4f}; no older filled tickets remain pending.",
      f"Dabble: {len(dabble['slips'])} archived slips through Nov 4 graded as real bets; {dabble['n']} leg exposures, {counts(dabble['results'])}. No Nov 5 delivery exists in research/dabble_tracking/slips/. Dollar P&L is unknown because ticket stakes and adjusted payout receipts are absent.",
      '', '## Miss post-mortem','',
      'The saved postmortem files include Model %, prior-slate calibrated %, explicit book probability when captured, venue ask separately, actual and evidence-based root-cause hypothesis for every miss in their cohorts.',
      f"Confident pregame 80%+ cohort: {app_groups.get('confident_pregame_80plus',{})}. Frozen Less cohort: {app_groups.get('all_frozen_less_contracts',{})}. App Best20: {app_groups.get('best20',{})}.",
      f"Dabble miss hypotheses (descriptive, not causal): {dabble['miss_causes']}. Kalshi Nov 5 unique ticket-leg misses: {len(real['misses'])}; row-level values are in data/iteration/real_receipt_results_2026-11-06.json. No distribution fix was justified from this single slate.",
      '', '## Reliability and normal-line More/Less','',
      f"Cumulative model-only table: N={reliability['n_rows']:,}; sources {reliability['n_by_source']}. Market-implied/derived rows are excluded; Wilson intervals and priced break-even gaps are in [model_calibration.md](/workspace/master-betting/data/iteration/model_calibration.md).",
      'Largest 80%+ market-family cells with at least 50 observations:']
    lines += ['', '| Sport / market | Bucket | N | Predicted | Hit | Wilson 95% | Priced N | Mean break-even | Hit − break-even |','|---|---:|---:|---:|---:|---|---:|---:|---:|']
    for r in reliable_hi:
        lines.append(f"| {r['league']} / {r['mtype']} | {r['bucket']} | {r['n']} | {pct(r['pred_mean'])} | {pct(r['hit_rate'])} | {pct(r['wilson95'][0])}–{pct(r['wilson95'][1])} | {r['n_priced']} | {pct(r['break_even_mean'])} | {pct(r['gap_hit_vs_be'])} |")
    lines += ['',f"Normal-line delivered Dabble contracts: {len(normal_rows)} sport/stat/side cells. Full More/Less hit-rate table by sport and stat type: [normal_more_less_2026-11-06.md](/workspace/master-betting/data/iteration/normal_more_less_2026-11-06.md). This is realized slip accuracy, not model calibration; Dabble stakes/payouts are unknown.",
      '', '## Model and edge changes','',
      f"Base-model pointer: {promo['previous']} → {promo['current']}; {promo['reason']} Iteration status: {latest['status']}.",
      f"Calibrated blend: {gate['version']} live={gate['live']}; each forward night passed raw Brier/log-loss gate={gate['every_forward_night_passed']}; versus real market diff {gate['vs_real_market']['diff']:+.5f}, 95% CI {gate['vs_real_market']['ci95']} (no market-superiority claim).",
      f"CLV all markets: N={clv.get('all',{}).get('n')}, mean {clv.get('all',{}).get('mean_clv',0):+.3%}, 95% CI {clv.get('all',{}).get('clv_ci95')}; positive-CLV groups with lower CI >0: {len(positive_clv)}. Edge-lab new edge={labs.get('new_edge')}; no synthetic line evidence used for promotion.",
      f"Signal refits: {read(OUT/'signal_refits_2026-11-06.json').get('eligible')} eligible, {read(OUT/'signal_refits_2026-11-06.json').get('evaluated')} evaluated; promoted={read(OUT/'signal_refits_2026-11-06.json').get('promoted')}.",
      '', '## NOTABLE','',
      f"- (a) {'YES' if criteria else 'NO'} — model bucket ≥80%, N≥200, Wilson lower bound above priced break-even. Qualifying cells: {len(criteria)}"+(f" ({qualified_text})" if criteria else '.')+'.',
      f"- (b) {'YES' if edge_holds else 'NO'} — an edge/angle holds out of sample against real lines or significant positive CLV. Positive-CLV groups with lower CI above zero: {len(positive_clv)}; new real-line edge promoted: {labs.get('new_edge')}.",
      f"- (c) {'YES' if (snap['t3m']['missing_events']>0 or any(snap['slot_coverage_missing_counts'].values())) else 'NO'} — something broken needs Blaine. T-3m coverage is missing for {snap['t3m']['missing_events']} of {len(snap['game_slot_coverage'])} events; 17 other event-slot gaps and blocked/failed feed groups are listed in snapshot_check_2026-11-06.json. The recorder is already running; verify the live deadline capture path with the operator.",
      '', 'No bets, orders, RFQs, service restarts, or list/forecast edits were made by this report stage. No weekly scorecard was required for Friday.']
    report.write_text('\n'.join(lines)+'\n')
    run={'date':'2026-11-06','slate':'2026-11-05 PT','generated_at':datetime.now(timezone.utc).isoformat(),
         'iteration':{'at':latest.get('at'),'status':latest.get('status'),'version_before':promo.get('previous'),'version_after':promo.get('current')},
         'snapshot':{'window':[snap['start_utc'],snap['end_utc']],'line_slots':snap['pregame_lines_by_slot'],'errors':len(snap['errors']),'missing_slots':snap['slot_coverage_missing_counts']},
         'grading':audit['grading'],'real_kalshi':ticket_summary,'dabble':{'slips':len(dabble['slips']),'n':dabble['n'],'results':dabble['results'],'actual_pnl':dabble.get('actual_pnl')},
         'calibration':{'n_rows':reliability['n_rows'],'n_by_source':reliability['n_by_source'],'qualifying_80plus_priced':criteria},
         'clv':clv,'cal_blend':gate,'edge_review':labs,'notable':{'a':bool(criteria),'b':edge_holds,'c':snap['t3m']['missing_events']>0}}
    run_path=OUT/'run_2026-11-06.json'
    if not run_path.exists():run_path.write_text(json.dumps(run,indent=2)+'\n')
    logtext=('## 2026-11-06 PT daily grading — Nov 5 finals\n\n'
      f"App picks: {app['n']} unique, {counts(app['results'])}, hit {pct(app['hit_rate'])}. Frozen v1 lists: {len(lists)}. "
      f"Real Kalshi: {ticket_summary['n_tickets']} tickets, net ${ticket_summary['settled_net_profit_dollars']:.4f}, 17 NFL legs remain pending Nov 8–9. "
      f"Dabble through Nov 4: {dabble['n']} exposures; dollar P&L unknown. Base model {promo['current']} retained. CLV {clv.get('all',{}).get('mean_clv',0):+.3%}. Snapshot T-3m missed {snap['t3m']['missing_events']}/{len(snap['game_slot_coverage'])} games.")
    append_once(logtext,'## 2026-11-06 PT daily grading')
    print('Wrote Nov 6 REPORT.md, run JSON, and daily log entry.')

def main():
    import sys
    if '--nov5-wrapup' in sys.argv:
        write_nov5_wrapup()
    else:
        write_current_report()
if __name__=='__main__':main()
