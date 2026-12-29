#!/usr/bin/env python3
"""Deterministic, local, zero-LLM post-mortem audit for Kalshi and Dabble.

Examples:
  python3 research/loss_autopsy/postmortem_pipeline.py --slate 2026-12-25
  python3 research/loss_autopsy/postmortem_pipeline.py --latest
  python3 research/loss_autopsy/postmortem_pipeline.py --all
"""
import os, sys
sys.dont_write_bytecode=True
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import argparse, collections, datetime as dt, fcntl, json, time
from pm_common import *
import pm_kalshi, pm_dabble, pm_odds, pm_execution, pm_calibration, pm_counterfactual
from pm_sports import Sports, kalshi_box, SPORTS

CAUSES=('projection_error','injury','blowout_benching','ref_goalie_pace','model_market_disagreement','variance')

def public(x):
    if isinstance(x,dict):return {k:public(v) for k,v in x.items() if not str(k).startswith('_')}
    if isinstance(x,list):return [public(v) for v in x]
    return x

def enrich_kalshi(legs,tickets,sp,fetch=False):
    need=set()
    for l in legs:
        p=parse(l['ticker'])
        if p['sport'] in SPORTS and p['date'] and p['date']<=today():
            need.add((p['sport'],p['date'],p['code']))
    old=sp.online
    sp.online=bool(fetch and old)
    try:
        sp.prefetch_scoreboards((s,d) for s,d,c in need)
        games={}
        for s,d,c in sorted(need):
            g=sp.find_code(s,d,c)
            if g and g.get('final'):games[(s,d,c)]=g['id']
        sp.prefetch_boxes((s,e) for (s,d,c),e in games.items())
        memo={}
        changed=0
        for l in legs:
            p=parse(l['ticker']);gk=(p['sport'],p['date'],p['code'])
            if gk not in games:continue
            k=(l['ticker'],l.get('player'),l.get('team'))
            if k not in memo:memo[k]=kalshi_box(sp.box(p['sport'],games[gk]),l)
            info=memo[k]
            for fld in ('minutes','fouls','goalies','game_fga','game_fta','game_margin_abs','final','threes_attempted'):
                if l.get(fld) is None and info.get(fld) is not None:l[fld]=info[fld]
            if not l.get('team') and info.get('player') and l['sport']=='nhl':
                g=sp.box(p['sport'],games[gk])
                for pl in g.get('players',[]):
                    if pl.get('name')==info['player']:
                        l['team']=pl.get('team');break
            if not l.get('player') and info.get('player'):
                l['player']=info['player']
            if info.get('dnp'):
                l['dnp']=True;l['dnp_reason']=info.get('dnp_reason')
            if l.get('actual') is None and info.get('actual') is not None:
                l['actual']=info['actual'];l['actual_source']='ESPN final box score'
            if l.get('margin') is None and l.get('actual') is not None:
                l['margin']=margin(l['market'],l['side'],l.get('line'),l['actual'])
            if l['result']=='pending' and info.get('actual') is not None:
                a=info['actual'];m=l['market'];yes=None
                if m in ('MONEYLINE','1H_MONEYLINE'):
                    if a!=0:yes=a>0
                elif l.get('line') is not None:
                    yes=a>l['line']-.5 if is_game_market(m) else a>=l['line']
                if yes is not None:
                    l['result']='hit' if yes==(l['side']=='yes') else 'miss'
                    l['result_source']='ESPN final box score';changed+=1
        counts=collections.defaultdict(collections.Counter)
        for l in legs:counts[l['ticket']][l['result']]+=1
        for t in tickets:
            if t['ticket'] in counts:
                t['leg_counts']={k:counts[t['ticket']].get(k,0) for k in ('hit','miss','void','pending')}
        return changed
    finally:sp.online=old

def dabble_report(d,selected_slips,misses):
    slips=d['slips']
    gaps=[]
    for s in slips:
        for l in s['legs']:
            if l['result'] in ('pending','unresolved'):
                gaps.append(dict(slip_id=s['slip_id'],date=s['date'],placement=s['placement'],
                    slip_status=s['status'],player=l['player'],sport=l['sport'],game_date=l.get('game_date'),
                    label=l['label'],result=l['result'],reason=l.get('ungraded_reason')))
    legs=d['legs']
    dm=[l for l in legs if l['result']=='miss']
    hooks=[l for l in dm if l.get('exact_half_hook')]
    conflicts=[dict(slip_id=l['ticket'],label=l['label'],**l['grade_conflict']) for l in legs if l.get('grade_conflict')]
    by=collections.defaultdict(collections.Counter)
    for s in slips:by[s['placement']][s['status']]+=1
    real_unmapped=[e for e in d['unmapped_real_entries'] if e['status']!='recorded_result']
    return dict(
        scope='all Dabble slips through anchor slate',
        total_slips=len(slips),
        status_counts=dict(collections.Counter(s['status'] for s in slips)),
        by_placement={k:dict(v) for k,v in sorted(by.items())},
        graded_coverage=cov(sum(s['status']=='graded' for s in slips),sum(s['status']!='no_legs' for s in slips)),
        ungraded_settled_slip_gaps=[s['slip_id'] for s in slips if s['status']=='unresolved'],
        pending_slips=[s['slip_id'] for s in slips if s['status']=='pending'],
        no_leg_records=[s['slip_id'] for s in slips if s['status']=='no_legs'],
        unplaced_or_paper_slips=[s['slip_id'] for s in slips if s['placement']!='real'],
        gaps=gaps,grade_conflicts=conflicts,
        unmapped_real_entries=d['unmapped_real_entries'],
        unmapped_real_entries_without_result=len(real_unmapped),
        leg_results=dict(collections.Counter(l['result'] for l in legs)),
        exact_half_hooks=dict(n=len(hooks),missed_legs=len(dm),
            pct_of_misses=round(100*len(hooks)/len(dm),2) if dm else None,
            by_sport=dict(collections.Counter(l['sport'] for l in hooks)),
            by_stat=dict(collections.Counter(l['market'] for l in hooks)),
            by_side=dict(collections.Counter(l['dabble_side'] for l in hooks)),
            legs=[dict(slip_id=l['ticket'],date=l['date'],placement=l['placement'],label=l['label'],
                       actual=l['actual'],line=l['line']) for l in hooks]),
        selected_scope=dict(slips=len(selected_slips),
            status_counts=dict(collections.Counter(s['status'] for s in selected_slips)),
            missed_legs=len(misses),
            exact_half_hooks=sum(bool(l.get('exact_half_hook')) for s in selected_slips for l in s['legs'])),
        missed_leg_counterfactuals=misses,
        slips=public(slips))

def f(x,n=3):
    if x is None:return '—'
    if isinstance(x,float):return f'{x:.{n}f}'
    return str(x)

def cv(c):
    if not c:return '—'
    return f"{c['n']}/{c['total']} ({f(c['pct'],2)}%)" if c.get('pct') is not None else f"{c['n']}/{c['total']} (—)"

def cell(x):
    return str(x if x is not None else '—').replace('|','/').replace('\n',' ')

def table(out,headers,rows):
    out.append('| '+' | '.join(cell(h) for h in headers)+' |')
    out.append('|'+'|'.join('---' for _ in headers)+'|')
    for r in rows:out.append('| '+' | '.join(cell(v) for v in r)+' |')
    out.append('')

def render(s,cal,clv,ex,board,dab,misses,winners,fixes):
    o=[]
    full=s['mode']=='all'
    title='Full history' if full else 'Slate '+s['anchor_slate']
    o += [f"# Post-mortem audit — {title}",'',
          f"Anchor slate: {s['anchor_slate']} (Pacific). Local Python; zero LLM calls. Research only.",'',
          '## Coverage','',
          f"- Kalshi: {s['kalshi']['tickets']} settled/cashed-out tickets, {s['kalshi']['legs']} leg occurrences; "
          f"graded legs {cv(s['kalshi']['graded_legs'])}. Ticket results: {json.dumps(s['kalshi']['status_counts'],sort_keys=True)}.",
          f"- Kalshi recorded stake USD {f(s['kalshi']['stake'],2)}, recorded P&L USD {f(s['kalshi']['pnl'],2)}.",
          f"- Dabble through anchor: {dab['total_slips']} slips; {json.dumps(dab['status_counts'],sort_keys=True)}. "
          f"Selected scope: {dab['selected_scope']['slips']} slips.",
          f"- Unresolved Dabble slips whose games are past: {len(dab['ungraded_settled_slip_gaps'])}.",'',
          '## 1. Two-sided counterfactuals','',
          'Root causes are deterministic heuristic labels. Secondary evidence is retained as sub-tags in the JSONL.','']
    table(o,['Root cause','Kalshi missed occurrences','Dabble missed occurrences','Distinct missed legs'],
          [[c,s['root_causes']['kalshi'].get(c,0),s['root_causes']['dabble'].get(c,0),s['root_causes']['distinct'].get(c,0)] for c in CAUSES])
    o += [f"Opposite-side analysis emitted for {cv(s['opposite_side_coverage'])} of missed legs.",'']
    if not full:
        table(o,['Platform','Ticket','Missed leg','Actual','Margin','Root cause','Opposite price','Why not opposite'],
              [[m['platform'],m['tag'],m['label'],f(m['actual'],1),f(m['margin'],1),m['root_cause'],
                f(m['opposite_side_analysis']['opposite_implied_price']),m['opposite_side_analysis']['missed_signal_reason']]
               for m in misses])
    else:
        o += ['Every missed leg and its opposite-side analysis is in research/loss_autopsy/counterfactuals_all.jsonl.','']
    o += ['### Passed high-probability board legs','',
          f"- Dates with archived board data: {cv(board['dates'])}.",
          f"- Board legs: {board['board_legs']}; high probability (ask or model >= 0.80): {board['high_probability']}; "
          f"not placed: {board['passed_high_probability']}.",
          f"- Graded passed legs: {cv(board['graded'])}; winners {board['winners']}, losers {board['losers']}.",
          f"- All graded passed legs: hit rate {f(board['passed_hit_rate'])}; mean ask {f(board['passed_mean_ask'])}; "
          f"hypothetical profit buying one contract of each priced passed leg: USD {f(board['passed_hypothetical_profit_per_contract_sum'],2)} before fees.",
          f"- Priced passed legs with bid-ask spread <= 5 cents: {board['spread_cohorts']['spread_le_5c']['n']} legs, "
          f"hit rate {f(board['spread_cohorts']['spread_le_5c']['hit_rate'])}, mean ask {f(board['spread_cohorts']['spread_le_5c']['mean_ask'])}. "
          f"Spread > 5 cents: {board['spread_cohorts']['spread_gt_5c']['n']} legs, "
          f"hit rate {f(board['spread_cohorts']['spread_gt_5c']['hit_rate'])}, mean ask {f(board['spread_cohorts']['spread_gt_5c']['mean_ask'])}.",
          '- Winning passed legs are selected with hindsight; the full passed cohort above is the fairer comparison.',
          '- Explicit logged pass reasons take precedence; otherwise the reason is inferred from available fields.','']
    table(o,['Pass reason','Winning passed legs'],list(board['winner_pass_reasons'].items())[:20])
    table(o,['Sport | market | side','Winning passed legs'],list(board['winner_segments'].items()))
    examples=sorted(winners,key=lambda w:(-(w.get('winning_margin') or 0),w['ticker']))[:12]
    table(o,['Date','Passed winner','Side','Ask','Model','Winning margin','Reason'],
          [[w['date'],w.get('player') or w['ticker'],w['side'],f(w['ask']),f(w['model_p']),f(w['winning_margin'],1),w['pass_reason']] for w in examples])
    if board['missing_dates']:
        o += ['Dates without board data: '+', '.join(board['missing_dates'])+'.','']
    o += ['## 2. CLV and execution','',
          'CLV is closing probability minus entry price. Distinct legs are used for aggregates.','']
    rows=[]
    for p in ('kalshi','dabble'):
        for name,label in [('sharp','Sharp-book no-vig'),('kalshi_mid','Kalshi mid'),('soft_book_consensus','Non-sharp consensus (separate)')]:
            z=clv[p][name]
            rows.append([p,label,cv(z['coverage']),f(z['mean'],4),f(z['median'],4),f(z['positive_pct'],2)])
    table(o,['Platform','Benchmark','Coverage','Mean CLV','Median CLV','Positive %'],rows)
    for p in ('kalshi','dabble'):
        rows=[]
        for dim in ('sport','market','side','wave'):
            for val,b in clv[p]['by'].get(dim,{}).items():
                if dim=='wave' and full:continue
                rows.append([dim,val,b['legs'],cv(b['sharp']['coverage']),f(b['sharp']['mean'],4),f(b['sharp']['positive_pct'],1),
                             cv(b['kalshi_mid']['coverage']),f(b['kalshi_mid']['mean'],4),f(b['kalshi_mid']['positive_pct'],1)])
        if rows:
            o += [f'### {p.title()} CLV slices','']
            table(o,['Dimension','Value','Legs','Sharp coverage','Sharp mean','Sharp +%','Kalshi coverage','Kalshi mean','Kalshi +%'],rows)
    if full:o += ['Wave-level CLV for full history is in research/loss_autopsy/clv_execution_audit.json.','']
    e=ex['summary']
    o += ['### Combo fills','',
          f"Computed {cv(e['coverage'])} of settled combos. Median fair multiplier {f(e['median_fair_combo_mult'],2)}x; "
          f"median fill multiplier {f(e['median_realized_fill_mult'],2)}x. "
          f"Mean haircut {f(e['mean_haircut_pct'],2)}%; median {f(e['median_haircut_pct'],2)}%; "
          f"stake-weighted {f(e['stake_weighted_haircut_pct'],2)}%; estimated dollar drag USD {f(e['dollar_drag'],2)}.",'',
          f"Maker identified for {cv(ex['maker_coverage'])} of combos. "
          'The fill multiplier is the full winning payout divided by all-in stake, not the amount returned after settlement.','']
    table(o,['Maker / fallback channel','Fills','Computed','Mean haircut %','Median haircut %','Stake USD','Dollar drag USD'],
          [[k,v['tickets'],v['computed'],f(v['mean_haircut_pct'],2),f(v['median_haircut_pct'],2),f(v['stake'],2),f(v['dollar_drag'],2)]
           for k,v in ex['by_maker'].items()])
    table(o,['Execution channel','Fills','Computed','Mean haircut %','Dollar drag USD'],
          [[k,v['tickets'],v['computed'],f(v['mean_haircut_pct'],2),f(v['dollar_drag'],2)] for k,v in ex['by_execution_channel'].items()])
    o += ['## 3. Rolling calibration and leakage','',
          'Distinct legs only. Each forecast is scored on the legs where that forecast exists. Positive leakage = expected hits minus actual hits.','']
    rows=[]
    for w,ws in cal['windows'].items():
        for p,b in ws.items():
            m=b['overall']
            for name in ('model_p','cal_use','ask'):
                z=m['forecasts'][name]
                if z.get('n'):
                    rows.append([w,p,name,z['n'],f(z['predicted']),f(z['actual']),f(z['calibration_error']),
                                 f(z['surplus_leakage'],2),f(z['brier'],4),f(z['log_loss'],4),
                                 f"{z['wilson95'][0]:.3f}-{z['wilson95'][1]:.3f}"])
    table(o,['Window','Platform','Forecast','N','Predicted','Actual','Actual - predicted','Leakage','Brier','Log-loss','Wilson 95%'],rows)
    o += [f"Flagged slices: {len(cal['flagged'])}. All slices and windows are stored in the calibration JSON outputs.",'']
    rows=[]
    for x in cal['flagged'][:30]:
        m=x['metrics'];a=m['forecasts']['ask']
        if not a.get('n'):a=m['forecasts']['cal_use'] if m['forecasts']['cal_use'].get('n') else m['forecasts']['model_p']
        rows.append([x['severity'],x['window'],x['platform'],x['dimension'],x['value'],m['n'],f(m['actual_hit_rate']),
                     f(a.get('predicted')),f(a.get('surplus_leakage'),2),', '.join(x['flags'])])
    table(o,['Severity','Window','Platform','Dimension','Slice','N','Actual','Reference','Leakage','Flags'],rows)
    o += [f"Candidate fixes emitted: {len(fixes)}. Queue: research/loss_autopsy/feature_improvement_queue.jsonl.",'']
    table(o,['Severity','Target','Slice','Proposed fix'],
          [[x['severity'],x['target'],f"{x['affected_slice']['platform']} {x['affected_slice']['dimension']}={x['affected_slice']['value']}",x['proposal']]
           for x in fixes[:12]])
    o += ['## 4. Dabble coverage and hooks','']
    table(o,['Placement','Graded','Pending','Unresolved','No legs'],
          [[p]+[c.get(k,0) for k in ('graded','pending','unresolved','no_legs')] for p,c in dab['by_placement'].items()])
    h=dab['exact_half_hooks']
    o += [f"Exact 0.5 misses: {h['n']} of {h['missed_legs']} Dabble missed legs ({f(h['pct_of_misses'],2)}%).",'']
    if dab['gaps']:
        table(o,['Slip','Placement','Leg','Status','Reason'],
              [[g['slip_id'],g['placement'],g['label'],g['result'],g['reason']] for g in dab['gaps']])
    if dab['no_leg_records']:o += ['Records without legs: '+', '.join(dab['no_leg_records'])+'.','']
    if dab['unmapped_real_entries']:
        o += [f"Real Dabble entries without a matching slip file: {len(dab['unmapped_real_entries'])}; "
              f"{dab['unmapped_real_entries_without_result']} lack a recorded result. See dabble_audit.json.",'']
    if s['kalshi']['pending_leg_tickets']:
        o += ['## Kalshi legs still ungraded','']
        table(o,['Ticket','Date','Pending legs'],[[t['tag'] or t['ticket'],t['date'],t['pending']] for t in s['kalshi']['pending_leg_tickets']])
    o += ['## Data notes','',
          '- Missing values remain missing; no prices, makers, or outcomes are imputed.',
          '- Future board snapshot schema and automation: research/loss_autopsy/POSTMORTEM_README.md.','']
    if s['warnings']:
        o += ['Warnings:']+[f'- {w}' for w in s['warnings']]+['']
    return '\n'.join(o)

def valid_date(s):
    try:return dt.date.fromisoformat(s).isoformat()
    except ValueError:raise argparse.ArgumentTypeError('expected YYYY-MM-DD')

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    g=ap.add_mutually_exclusive_group()
    g.add_argument('--slate',type=valid_date,help='audit one slate date')
    g.add_argument('--all',action='store_true',help='audit full settled history')
    g.add_argument('--latest',action='store_true',help='audit latest available settled slate (default)')
    ap.add_argument('--fetch-odds',action='store_true',help='fetch missing historical sharp odds from The Odds API; cached per game')
    ap.add_argument('--max-odds-games',type=int,default=20,help='maximum games to fetch (default 20)')
    ap.add_argument('--max-odds-credits',type=int,default=5000,help='maximum Odds API credits per run (default 5000)')
    ap.add_argument('--enrich-boxes',action='store_true',help='fetch free ESPN box scores for Kalshi games not already cached')
    ap.add_argument('--offline',action='store_true',help='disable all network access')
    args=ap.parse_args(argv)
    if args.offline and (args.fetch_odds or args.enrich_boxes):
        ap.error('--offline cannot be combined with --fetch-odds or --enrich-boxes')
    os.makedirs(CACHE,exist_ok=True)
    lock=open(CACHE+'pipeline.lock','w')
    fcntl.flock(lock,fcntl.LOCK_EX)
    start=time.time()
    def mark(name):
        print(f'[{time.time()-start:.1f}s] {name}',file=sys.stderr,flush=True)

    sp=Sports(online=not args.offline)
    k=pm_kalshi.load();mark('loaded Kalshi')
    d=pm_dabble.load(sp);mark('graded Dabble')
    available=sorted({t['date'] for t in k['tickets'] if t.get('date') and t['date']<=today()} |
                     {s['date'] for s in d['slips'] if s.get('date') and s['date']<=today() and s['status']=='graded'})
    if not available and not args.slate:
        ap.error('no settled slates found')
    anchor=args.slate or available[-1]
    mode='all' if args.all else 'slate'
    select=(lambda x:bool(x.get('date')) and x['date']<=anchor) if mode=='all' else (lambda x:x.get('date')==anchor)
    tickets=[t for t in k['tickets'] if select(t)]
    kl=[l for l in k['legs'] if select(l)]
    ds=[s for s in d['slips'] if select(s)]
    dl=[l for s in ds for l in s['legs']]
    if mode=='slate' and not tickets and not ds:
        print(f'No Kalshi tickets or Dabble slips found for {anchor}.',file=sys.stderr)
        return 2

    # Single slates fetch free box scores by default; full history reuses cache unless requested.
    fetch_boxes=(args.enrich_boxes or mode=='slate') and not args.offline
    newly=enrich_kalshi(kl,tickets,sp,fetch=fetch_boxes);mark('enriched Kalshi box scores')
    legs=kl+dl

    history=[l for l in k['legs']+d['legs'] if l.get('date') and l['date']<=anchor]
    cal=pm_calibration.ledger(history,anchor);mark('calculated calibration')
    misses=[pm_counterfactual.missed(l) for l in legs if l['result']=='miss']
    dates={t['date'] for t in tickets}|{s['date'] for s in ds}
    if mode=='slate':dates={anchor}
    winners,board=pm_counterfactual.passed(k,dates,cal,sp,enrich=args.enrich_boxes and not args.offline)
    mark('built counterfactuals')

    rows,ostats=pm_odds.clv(legs,sp,fetch=args.fetch_odds,max_games=args.max_odds_games,max_credits=args.max_odds_credits)
    for l,r in zip(legs,rows):l['_sharp_close_p']=r.get('sharp_close_p')
    clv=pm_odds.aggregate(rows);mark('calculated CLV')
    erows=pm_execution.audit(tickets,kl)
    ex=pm_execution.report(erows,k['receipt_files'])

    distinct_misses=dedupe([l for l in legs if l['result']=='miss'])
    causes=dict(kalshi=dict(collections.Counter(m['root_cause'] for m in misses if m['platform']=='kalshi')),
                dabble=dict(collections.Counter(m['root_cause'] for m in misses if m['platform']=='dabble')),
                distinct=dict(collections.Counter(pm_counterfactual.classify(l)[0] for l in distinct_misses)))
    fixes=pm_calibration.candidates(cal,ex,causes['distinct'],anchor)
    queue=pm_calibration.update_queue(fixes)

    dall=dict(d)
    dall['slips']=[s for s in d['slips'] if s.get('date') and s['date']<=anchor]
    dall['legs']=[l for s in dall['slips'] for l in s['legs']]
    dall['unmapped_real_entries']=[e for e in d['unmapped_real_entries'] if not e.get('date') or e['date']<=anchor]
    dab=dabble_report(dall,ds,[m for m in misses if m['platform']=='dabble'])
    dab['calibration']={w:cal['windows'][w]['dabble'] for w in cal['windows']}

    graded=sum(l['result'] in ('hit','miss','void','push') for l in kl)
    summary=dict(schema_version=1,mode=mode,anchor_slate=anchor,llm_calls=0,
        kalshi=dict(tickets=len(tickets),legs=len(kl),status_counts=dict(collections.Counter(t['status'] for t in tickets)),
            graded_legs=cov(graded,len(kl)),leg_results=dict(collections.Counter(l['result'] for l in kl)),
            newly_graded_from_boxes=newly,stake=sum(t['stake'] or 0 for t in tickets),pnl=sum(t['pnl'] or 0 for t in tickets),
            tickets_missing_legs=[t['ticket'] for t in tickets if not t['n_legs']],
            pending_leg_tickets=[dict(ticket=t['ticket'],tag=t['tag'],date=t['date'],pending=t['leg_counts']['pending'])
                                 for t in tickets if t['leg_counts']['pending']],
            open_tickets=k['open_tickets']),
        dabble=dict(total_slips=dab['total_slips'],status_counts=dab['status_counts'],selected_scope=dab['selected_scope']),
        root_causes=causes,opposite_side_coverage=cov(sum(bool(m.get('opposite_side_analysis')) for m in misses),len(misses)),
        board={a:b for a,b in board.items() if a!='by_date'},
        clv={p:{a:b for a,b in clv[p].items() if a not in ('by','ticket_leg_occurrences')} for p in clv},
        odds_fetch=ostats,execution=ex['summary'],maker_coverage=ex['maker_coverage'],
        calibration_flags=len(cal['flagged']),improvement_queue=queue,
        warnings=sorted(set(WARNINGS)))
    md=render(summary,cal,clv,ex,board,dab,misses,winners,fixes)
    execution=dict(mode=mode,anchor_slate=anchor,clv=clv,odds_fetch=ostats,execution=ex,combos=erows,legs=rows)
    cf=misses+winners

    out=LA+'postmortems/'
    suffix=anchor
    if mode=='slate':
        write_text(out+f'postmortem_{suffix}.md',md)
        write_json(out+f'postmortem_{suffix}.json',dict(summary=summary,board=board,tickets=public(tickets)))
        write_jsonl(out+f'counterfactuals_{suffix}.jsonl',cf)
        write_json(out+f'calibration_{suffix}.json',cal)
        write_json(out+f'clv_execution_{suffix}.json',execution)
    else:
        write_json(out+'postmortem_all.json',dict(summary=summary,board=board,tickets=public(tickets)))

    is_latest=not available or anchor>=available[-1]
    if mode=='all':
        write_text(out+'postmortem_all.md',md)
        write_jsonl(LA+'counterfactuals_all.jsonl',cf)
    if mode=='all' or is_latest:
        write_text(out+'postmortem_latest.md',md)
        write_jsonl(LA+'counterfactuals_latest.jsonl',cf)
        write_json(LA+'calibration_leakage_ledger.json',cal)
        write_json(LA+'clv_execution_audit.json',execution)
        write_json(LA+'dabble_audit.json',dab)
    mark('wrote reports')
    print(json.dumps(dict(ok=True,mode=mode,anchor_slate=anchor,kalshi_tickets=len(tickets),dabble_slips=len(ds),
        missed_legs=len(misses),passed_winners=len(winners),runtime_seconds=round(time.time()-start,2),
        sports_network_calls=sp.network_calls,odds_fetch=ostats,llm_calls=0,
        report=rel(out+('postmortem_all.md' if mode=='all' else f'postmortem_{suffix}.md')))))
    return 0

if __name__=='__main__':
    sys.exit(main())
