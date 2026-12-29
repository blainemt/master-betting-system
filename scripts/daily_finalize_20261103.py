"""Publish the completed catch-up evidence, weekly scorecard, and operator log."""
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/iteration'
PT=ZoneInfo('America/Los_Angeles')


def load(name):return json.loads((OUT/name).read_text())
def pc(v):return '—' if v is None else f'{v:.2%}'
def day(stamp):return datetime.fromisoformat(stamp.replace('Z','+00:00')).astimezone(PT).date().isoformat()


def main():
    settlement=load('venue_settlements_2026-11-03.json')
    exact=load('exact_live_tickers_2026-11-03.json')
    settlement['markets'].update(exact['markets'])
    settlement['markets'].update(load('pending_kalshi_2026-11-03.json')['markets'])
    settlement.setdefault('resolved_prefix_errors',{})
    for ticker in exact['markets']:
        prefix=ticker.rsplit('-',1)[0]
        if prefix in settlement['errors']:
            settlement['resolved_prefix_errors'][prefix]=dict(error=settlement['errors'].pop(prefix),exact_ticker=ticker,
                evidence='Confirmed retained fill plus unique matching 204 acceptance log within 60 seconds; exact market finalized')
    settlement['completed_at']=datetime.now(PT).isoformat()
    (OUT/'venue_settlements_2026-11-03.json').write_text(json.dumps(settlement,indent=1)+'\n')
    latest=load('latest.json');audit=load('audit_2026-11-03.json');cal=load('cal_blend_v1.json')
    gate=load('cal_blend_gate_2026-11-03.json');clv=load('clv_report.json');rel=load('model_calibration.json')
    promotion=load('promotion_audit_2026-11-03.json');lists=load('list_results_2026-11-03.json')
    test_summary=Path('/tmp/mb_tests_20261103.log').read_text().strip().splitlines()[-1]
    night_pass=sum(w['brier_cal']<w['brier_raw'] and w['ll_cal']<w['ll_raw'] for w in cal['walk_forward'])
    night_note=f"{night_pass}/{len(cal['walk_forward'])} forward nights improve raw Brier AND log loss"
    post={d:load(f'postmortem_{d}.json') for d in ('2026-11-01','2026-11-02')}
    assert latest['at'].startswith('2026-11-03')
    assert not audit['historical_frozen_files_changed']
    assert all(not audit[t]['changed_original_ids'] for t in ('pick_log','forecasts','list_snapshots'))
    registry=load('registry.json');registry.setdefault('calibrator_refits',[])
    registry['calibrator_refits']=[r for r in registry['calibrator_refits'] if r['version']!=gate['version']]+[gate]
    (OUT/'registry.json').write_text(json.dumps(registry,indent=2)+'\n')
    note=f"- 2026-11-03: {gate['version']}; live={cal['live']}, {cal['n_rows']} model-source pregame contracts; {night_note}. Real-market superiority={gate['vs_real_market']['passed']}; base model {registry['current']}. Original forecasts/lists unchanged."
    changelog=(OUT/'CHANGELOG.md').read_text()
    if note not in changelog:(OUT/'CHANGELOG.md').write_text(changelog+'\n'+note+'\n')
    notable=[r for r in rel['by_sport']+rel['detail'] if r['bucket'] in ('80-90','90-95','95+') and r['n_priced']>=200 and r['ci_lo_above_be']]
    latest.update(operator_date='2026-11-03',grading_cutoff='2026-11-02 PT',promotion_audit=promotion,
                  audit=audit,calibrator_gate=gate,clv_report=clv,notable_priced_buckets=notable,
                  code_commits=['bd1cbc1','0a74cda','3f2ebbe'],tests=Path('/tmp/mb_tests_20261103.log').read_text().strip())
    (OUT/'run_2026-11-03.json').write_text(json.dumps(latest,indent=2)+'\n')
    c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True,timeout=120);c.row_factory=sqlite3.Row
    # The week uses PT placement/show dates, including the 25-hour DST Sunday.
    tickets=[dict(t) for t in c.execute('SELECT * FROM ticket_log') if '2026-10-26'<=day(t['shown_at'])<='2026-11-01']
    paper=[t for t in tickets if not str(t['mode']).startswith('real:') and t['payout'] is not None]
    real=load('real_kalshi.json');weekly_real=[e for e in real if e.get('placed_at') and '2026-10-26'<=day(e['placed_at'])<='2026-11-01']
    bynight=defaultdict(list)
    for e in weekly_real:bynight[day(e['placed_at'])].append(e)
    weekly=['# Weekly scorecard — week of Mon Oct 26 – Sun Nov 1, 2026 (due Mon Nov 2; written Tue Nov 3 PT)','',
        'The Monday operator run was missed. This catch-up also grades Nov 2, shown separately below. No frozen v1 lists exist for Oct 26–27. Nov 1 capture stopped after 9:12 AM PT: T−6h/T−2h/T−60m exist, later slots are absent. Nov 2 captured T−6h/T−2h/T−60m/T−15m. DraftKings adapter blocking is intentional; no bypass or service restart. Missing prices/statistics remain missing.','',
        '**Official frozen v1 lists (W–L; pending shown separately)**','',
        '| Date | All100 NBA | All100 NFL | All100 NHL | Props50 NBA / NFL / NHL |','|---|---|---|---|---|']
    def result(date,tag):
        r=next((r for r in lists if r['date']==date and r['tag']==tag),None)
        if r is None:return '—'
        if not r['n']:return 'empty'
        g=r['results'];return f"{g.get('win',0)}–{g.get('loss',0)}"+(f"; {r['pending']} pending" if r['pending'] else '')
    for d in ('2026-10-26','2026-10-27','2026-10-28','2026-10-29','2026-10-30','2026-10-31','2026-11-01'):
        allr=[result(d,'list:top100_all:'+sport) for sport in ('nba','nfl','nhl')]
        props=[result(d,'list:top50_props:'+sport) for sport in ('nba','nfl','nhl')]
        weekly.append('| '+d+' | '+' | '.join(allr)+' | '+' / '.join(props)+' |')
    weekly+=['','**Real Kalshi receipts (official exact-ticker results; gross returns from recorded contract quantity)**','',
             '| PT date | Combos | Wins / losses / scalar / pending | Recorded stake/debit | Gross return |','|---|---:|---|---:|---:|']
    for d,es in sorted(bynight.items()):
        counts=Counter(e['status'] for e in es);returned=sum(e['payout'] or 0 for e in es)
        weekly.append(f"| {d} | {len(es)} | {counts.get('won',0)} / {counts.get('lost',0)} / {counts.get('settled_scalar',0)} / {counts.get('pending',0)} | ${sum(e['stake'] for e in es):.4f} | ${returned:.4f} |")
    weekly+=['','These are retained combo receipts, not a complete account cash-flow or sale ledger. Provisional/superseded imports are excluded. Fees are included where recorded; LIVE2B/LIVE3A post-interrupt receipts omit fee details, so no extra fees are inferred. The three Oct 31 NFL stacks continued through Nov 2; all officially NO/$0. Oct 29 A2 retains its scalar return. No Nov 1/2 Dabble submission receipt exists in real_entries; saved slips are unverified proposals. Historical Dabble payout inputs remain unverified.','',
        f"**Paper tickets:** {len(paper)} settled tickets shown during the week; ${sum(t['stake'] for t in paper):.2f} paper stake, ${sum(t['payout'] for t in paper):.2f} returned. {len([t for t in tickets if not str(t['mode']).startswith('real:') and t['payout'] is None])} remain unresolved. These hypothetical payouts use saved rules, not real wagers.",'',
        f"**Model calibration (cumulative):** {rel['n_rows']:,} model-source observations, excluding market-derived/blended probabilities and live legs. "+'; '.join(f"{r['league'].upper()} {r['bucket']} N={r['n']}, predicted {pc(r['pred_mean'])}, realized {pc(r['hit_rate'])}; priced N={r['n_priced']}, Wilson lower {pc(r['wilson95_priced'][0])} versus BE {pc(r['break_even_mean'])}" for r in notable)+'. The qualifying bucket remains overconfident and does not validate giant-combo joint probabilities.','',
        f"**CLV (cumulative actual same-line captured closes):** N={clv['all']['n']:,}/{clv['all']['games']} games; mean {100*clv['all']['mean_clv']:+.3f}pp, 95% game CI [{100*clv['all']['clv_ci95'][0]:+.3f}, {100*clv['all']['clv_ci95'][1]:+.3f}]pp. The ≥10pp model-lean cohort remains statistically inconclusive. No new positive-CLV finding.",'',
        f"**Versions:** {latest['status']}. Calibrator {gate['version']} is live={cal['live']}; {night_note}. Against real market probabilities the pooled CI includes zero; no superiority claim. Model-only Platt diagnostics remain undeployed.",'',
        '**Paper angles:** R14 NOT_GO, zero FDR survivors, all flags OFF. Revised new-player prior and system research do not pass the current-incumbent/executable-price gates. Snapshot clues have at most seven PT dates (<8), so none qualify for refit. Gap-scan synthetic single-leg DFS proxy returns and close-minus-venue-BE are not executable ROI or genuine CLV; NHL SOG early remains negative; Pinnacle-v-Dabble remains stopped.','',
        '**Nov 2 addendum:** All100 NBA '+result('2026-11-02','list:top100_all:nba')+', NFL '+result('2026-11-02','list:top100_all:nfl')+', NHL '+result('2026-11-02','list:top100_all:nhl')+'. Props50 empty for NBA/NFL/NHL. A/B/C each lost by one leg; BIG1/BIG2/SAFE25 each lost by four. All six pregame and four live requested combos officially NO/$0. Live legs are separate from pregame calibration.','',
        'Detailed exact receipts, per-leg misses and probabilities, bust rates and evidence-qualified causes: postmortem_2026-11-01.{md,json}, postmortem_2026-11-02.{md,json}, real_combo_forensics_2026-11-03.json. Full frozen v1 history: list_results_2026-11-03.json.']
    (OUT/'weekly_scorecard_2026-11-02.md').write_text('\n'.join(weekly)+'\n')
    g=audit['grading'];m=latest['calibration']['blended_prob'];snap=load('snapshot_check_2026-11-03.json')
    nov2=post['2026-11-02']['leg_type_bust_rates']
    log=['## 2026-11-03 ~PT daily run — Nov 1+2 finals (Nov 2 run missed)',
         '- App :8787, recorder and refresh loops left running. No bets/orders, paid odds pulls, backoff bypass, service restart, freeze rebuild or edits to concurrent research. Own paths staged only; commits remain local.',
         '- First read-only Python sqlite check: Nov1 PT pregame line rows 38,422 (T−6h 18,485 / T−2h 9,944 / T−60m 9,993); no later slots and max line capture 09:12 PT. Nov2 rows 85,945 (T−6h 24,717 / T−2h 30,550 / T−60m 24,642 / T−15m 6,036). DraftKings intentional blocked-source errors 9/24. Other Dabble/FanDuel/Pinnacle mapping, RotoWire/NFL injury parsing and timeouts retained. snapshot_check_2026-11-03.json records all source/slot receipts. Historical capture gap needs operator review; no backdating.',
         f"- Backup: /workspace/backups/master-betting/master.db.bak-20261103-preloop. All {audit['pick_log']['original_rows']:,} original pick-time rows, {audit['forecasts']['original_rows']:,} frozen forecast fields and {audit['list_snapshots']['original_rows']:,} original list snapshots unchanged. Historical exports through Nov2, original predictions and real-bet sources retain their hashes. {len(audit['frozen_files_changed'])} Nov3 exports advanced concurrently; no freeze/export writes by this run. Evidence: audit_2026-11-03.json and frozen_manifest_2026-11-03.json.",
         f"- Grading observed since backup: {g['pick_log']['newly_graded_existing']:,} existing picks, {g['ticket_log']['newly_graded_existing']} existing tickets, {g['forecasts']['newly_graded_existing']} existing forecasts; {g['pick_log']['new_rows']} appended picks, {g['ticket_log']['new_rows']} appended tickets, {g['list_grades_added']} list grades. Finished-event unresolved {audit['unresolved_finished']}; missing explicit player stats/participation and unsupported markets remain unresolved. No inferred zeros. Forecasters had already graded supported finals before this operator pass. Actual captured same-strike closes refreshed; 23 missing forecast close_nv fields filled from paired pregame real-book captures, 5,113 remain unavailable. Prediction fields unchanged; forecast_closes_2026-11-03.json.",
         '- Real Kalshi: Oct31 evening NFL 588.2x/39, 370.4x/31 and 500x/37 officially NO/$0. Nov2 A14.5x/B12.7x/C10.5x, BIG1 1111x/41, BIG2 1250x/49, SAFE25 (actual 44 legs/357.1x), LIVE1 83.3x, LIVE2B, LIVE3A and LIVE4M all officially NO/$0. Six other confirmed Nov1 fills also officially NO. Public exact-ticker responses use recorder shared spacing/backoff. Two truncated live receipt tickers resolved uniquely from retained acceptance logs plus confirmed fills; original source and immutable ledger rows retained, appended corrections supersede them. No inferred RFQ execution. venue_settlements_2026-11-03.json and exact_live_tickers_2026-11-03.json.',
         '- Frozen v1 grading: explicit python3 -m daily_top50 --grade ran. '+ '; '.join(d+' All100 '+', '.join(s.upper()+' '+result(d,'list:top100_all:'+s) for s in ('nba','nfl','nhl')) for d in ('2026-11-01','2026-11-02'))+'. Props50 NBA/NFL/NHL v1 empty both dates. Exact unique retained-ladder contracts supplement missing box-stat grades where official binary settlement exists; pending_kalshi_2026-11-03.json. All historical v1 results saved in list_results_2026-11-03.json; no rerender/rebuild.',
         f"- Iteration: {latest['n']:,} independent leg-day outcomes; {latest['eval_n']:,} evaluation legs. All-history blend hit {pc(m['hit_rate'])} vs predicted {pc(m['predicted'])}; eval LL current {latest['evaluation']['current']['log_loss']:.6f} vs candidate {latest['evaluation']['candidate']['log_loss']:.6f}. {latest['status']}. Promotion audit compared against preloop incumbent; rollback={promotion['rollback']}. Original forecasts preserved.",
         f"- Reliability: {rel['n_rows']:,} model-source rows, {rel['n_by_source']}; requested buckets, per-sport/market including alts. New qualifying priced 80%+ bucket(s): "+'; '.join(f"{r['source']} {r['league']} {r['bucket']}: N={r['n']}, predicted {pc(r['pred_mean'])}, hit {pc(r['hit_rate'])}, priced N={r['n_priced']}, hit {pc(r['hit_rate_priced'])}, Wilson {pc(r['wilson95_priced'][0])}–{pc(r['wilson95_priced'][1])} vs BE {pc(r['break_even_mean'])}" for r in notable)+'. This prespecified descriptive result does not establish OOS combo profitability.',
         f"- Calibrator: {gate['version']}, N={cal['n_rows']:,}, live={cal['live']}; {night_note}. Real-priced forward N={gate['vs_raw']['n']}/{gate['vs_raw']['games']} games: LL delta vs raw {gate['vs_raw']['diff']:+.6f}, CI {gate['vs_raw']['ci95']}; vs market {gate['vs_real_market']['diff']:+.6f}, CI {gate['vs_real_market']['ci95']}. No market-superiority/base-model promotion. Refits registered in registry/CHANGELOG; model-only Platt diagnostics undeployed.",
         f"- CLV: real same-line N={clv['all']['n']:,}/{clv['all']['games']} games, {100*clv['all']['mean_clv']:+.3f}pp, game95 {clv['all']['clv_ci95']}. ≥10pp lean cohort CI crosses zero; no new positive CLV. odds_hist.db historical real prices inspected; synthetic lab thresholds never used as real-line proof.",
         '- Labs/angles: R14 NOT_GO, no FDR survivor, all flags OFF. Revised priors/system research fail market/execution or sample gates. 38 prospective clue groups, at most seven PT dates, zero eligible refits (N>=300 and >=8 dates). No new paper GO or distribution fix; see angles_review_2026-11-03.md/json.',
         f"- Postmortems: Nov1 confident 80%+ {post['2026-11-01']['summary']['confident_pregame_80plus']['results']}; Nov2 {post['2026-11-02']['summary']['confident_pregame_80plus']['results']}. Frozen Less Nov1 {post['2026-11-01']['summary']['all_frozen_less_contracts']['results']}; Nov2 {post['2026-11-02']['summary']['all_frozen_less_contracts']['results']}. Nov2 pregame ticket instances {nov2['pregame']['results']} across {nov2['pregame']['total_instances']} legs; live {nov2['live']['results']} across {nov2['live']['total_instances']}. Receipt-derived pregame count is 242/227 wins, not the older coaching note's 249/238; live is 57/66, not 55/66. A and C share the Brandon Miller 2+ REB bust; B missed Dennis Schroder 2+ AST. Raw/saved/prior-only calibrated/captured-book/actuals, every busted leg, phase-separated bust rates and qualified cause hypotheses retained. No Nov1/2 Dabble receipt in real_entries; saved proposals explicitly unverified.",
         '- Weekly scorecard_2026-11-02.md catches up Oct26–Nov1, with Nov2 separate. Fixes: bd1cbc1 requires official combo settlement and supports retained TD ticker imports; 0a74cda appends exact-ticker receipt corrections without rewriting history; 3f2ebbe fixes forward-looking postmortem minutes baseline. Focused verification: '+test_summary+'. Dated scripts compile; explicit contract join tests abstain on ambiguous mappings/scalars and never cross-grade Dabble. Service code was not reloaded. Human follow-up: Nov1 capture-gap cause and source-backed evidence for unresolved stats/actual Dabble receipts, if any. No distribution/selector promotion.'
    ]
    text=(OUT/'daily_log.md').read_text();heading=log[0]
    entry='\n'.join(log)+'\n'
    if heading in text:
        start=text.index(heading);end=text.find('\n## ',start+len(heading))
        text=text[:start]+entry+(text[end:] if end>=0 else '')
    else:text=text+'\n'+entry
    (OUT/'daily_log.md').write_text(text)
    print('published weekly scorecard / daily log / run evidence; notable buckets',len(notable))


if __name__=='__main__':main()
