"""Read-only reproducible study. Outputs are confined to this research directory.

Run with OPENBLAS_NUM_THREADS=1 python3 <this file>. Extract once, then replay
the sealed .json.gz inputs. --extract creates new inputs only, never overwrites.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import gzip
import hashlib
import itertools
import json
import math
import sqlite3
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from near_lock import NearLock, summary, wilson, covering_wheel, quote_cost, kelly

PT = ZoneInfo('America/Los_Angeles')
DATE_CLUSTER = {}


def stamp(t):
    if not t:
        return None
    try:
        d = datetime.fromisoformat(t.replace('Z','+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError,TypeError):
        return None


def day(t):
    return stamp(t).astimezone(PT).date().isoformat()


def digest(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def save(name,obj,exclusive=False):
    p=HERE/name
    if p.parent != HERE:
        raise ValueError('research directory only')
    if name.endswith('.gz'):
        with gzip.open(p, 'xt' if exclusive else 'wt') as f:
            json.dump(obj,f,allow_nan=False)
    else:
        with open(p,'x' if exclusive else 'w') as f:
            json.dump(obj,f,indent=2,allow_nan=False)
            f.write('\n')


def load(name):
    p=HERE/name
    with gzip.open(p,'rt') if name.endswith('.gz') else open(p) as f:
        return json.load(f)


def ro(name):
    c=sqlite3.connect(f'file:{ROOT/name}?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    c.execute('BEGIN')
    return c


def extract():
    protected={str(p.relative_to(ROOT)):digest(p) for d in ['data/real_bets','data/lists']
               for p in sorted((ROOT/d).rglob('*')) if p.is_file()}
    if not (HERE/'protected_before.json').exists():
        save('protected_before.json',protected,True)
    c=ro('data/master.db')
    sys.path.insert(0,str(ROOT/'scripts'))
    sys.path.insert(0,str(ROOT))
    from model_reliability import model_source, load as reliability_load, table
    reliability=reliability_load(c)
    save('all_source_reliability.json',dict(total=len(reliability),
         sources=dict(Counter(r['source'] for r in reliability)),
         by_sport=table(reliability,['source','league']),
         by_stat=table(reliability,['source','league','mtype'])),True)
    seen=set();picks=[];excluded=Counter()
    query="""SELECT p.*,e.start_utc AS event_start FROM pick_log p
             JOIN events e USING(event_id) WHERE p.result IN ('win','loss')
             AND p.model_prob IS NOT NULL ORDER BY p.shown_at,p.id"""
    for row in c.execute(query):
        r=dict(row)
        shown=stamp(r['shown_at']);start=stamp(r['event_start'])
        if not shown or not start or shown>=start or 'placed_in_game' in (r['flags'] or ''):
            excluded['in_game_or_missing_time']+=1;continue
        if not model_source(r) or not 0<r['model_prob']<1:
            excluded['non_model_or_invalid_probability']+=1;continue
        key=(r['league'],r['event_id'],r['player'] or '',r['market'],r['selection'],r['line'])
        if key in seen:
            excluded['repeated_display_or_venue']+=1;continue
        seen.add(key)
        keep=['id','league','event_id','player','market','selection','line','projected_stat',
              'projection_margin_sd','ranking_source','model_version','shown_at','event_start',
              'venue','venue_implied','prob_clv','clv_status','graded_at','flags']
        picks.append(dict({k:r[k] for k in keep},p=r['model_prob'],y=int(r['result']=='win'),date=day(r['event_start'])))
    c.close()
    save('picks.json.gz',picks,True)
    # Earliest own-model prediction of each selection across venues is the unit.
    # Different stats/rungs/players within a game are still dependent.
    save('pick_inventory.json',dict(n=len(picks),excluded=dict(excluded),by_league=dict(Counter(r['league'] for r in picks)),
         by_date=dict(sorted(Counter(r['date'] for r in picks).items()))),True)
    c=ro('data/snapshots.db')
    news=[dict(r) for r in c.execute('SELECT * FROM news_event')]
    lags=[dict(r) for r in c.execute('SELECT id,news_event_id,book,player,market,selection,as_of,pre_quote_at,first_move_at,seconds,line_move,prob_move FROM news_lag')]
    lineups=[dict(r) for r in c.execute('SELECT league,event_id,team,player,starter,fetched_at,status FROM lineup_snapshot')]
    save('news_features.json.gz',dict(news=news,lags=lags,lineups=lineups),True)
    # Relevant exact-strike quotes only; never scan raw_blob or copy the database.
    selected=[]
    for event in sorted({r['event_id'] for r in picks}):
        selected.extend(dict(r) for r in c.execute("""SELECT source,league,event_id,market,player,selection,line,price,fetched_at
                       FROM line_snapshot WHERE event_id=?""",(event,)))
    save('lines.json.gz',selected,True)
    ladder_inv=[dict(r) for r in c.execute('SELECT league,series,count(*) n,min(fetched_at) first,max(fetched_at) last FROM kalshi_ladder_snapshot GROUP BY league,series')]
    c.close()
    c=ro('data/game_lines.db')
    game_rows=[dict(r) for r in c.execute('''SELECT l.*,e.completed,e.source_event_id,
                 r.home_score,r.away_score FROM game_lines l JOIN game_events e USING(event_key)
                 LEFT JOIN game_results r USING(event_key)''')]
    save('game_lines.json.gz',game_rows,True);c.close()
    save('capture_inventory.json',dict(line_snapshots=len(selected),lineup_rows=len(lineups),
         news_events=len(news),news_lags=len(lags),ladder_inventory=ladder_inv,game_line_rows=len(game_rows)),True)
    # Reuse audited native settlement payloads, then the newer corrected Nov2/3 grades.
    old=json.loads((ROOT/'research/codex_portfolio_2026-11-02/tickets.json').read_text())
    newer=json.loads((ROOT/'research/catchup_recovery_2026_11_03/grading_v3/kalshi_grades.json').read_text())['tickets']
    updates={r['path']:r for r in newer}
    tickets=[]
    for t in old:
        t=json.loads(json.dumps(t));u=updates.get(t['source'])
        if u:
            bykey={(r['ticker'],r.get('side','yes')):r for r in u['legs']}
            for r in t['legs']:
                rr=bykey[(r['ticker'],r.get('side','yes'))]
                r['y']=1 if rr['result']=='win' else 0 if rr['result']=='loss' else None
                r['corrected_result']=rr['result']
            t['corrected_grade_counts']=u['counts']
        t['decision_date']=day(t['placed_at']) if stamp(t.get('placed_at')) else t['date']
        tickets.append(t)
    for u in newer:
        if any(t['source']==u['path'] for t in tickets):
            continue
        receipt=u['receipt'];legs=[]
        for i,r in enumerate(u['legs']):
            ticker=r['ticker'];parts=ticker.split('-');series=parts[0]
            league=next((v for k,v in [('NBA','nba'),('NHL','nhl'),('NFL','nfl'),('NCAAF','cfb'),('NCAAMB','cbb')] if k in series),'other')
            # Nov3's saved p was copied from ask and is explicitly not a model.
            p=r.get('model') if not r.get('market_probability_fallback') else None
            legs.append(dict(ticker=ticker,side=r.get('side','yes'),key=ticker+':'+r.get('side','yes'),
                 game=parts[1],series=series,league=league,player=r.get('player'),team=r.get('team'),
                 description=r.get('leg'),model_p=p,model_field='model' if p is not None else 'market_fallback_rejected',
                 ask=r.get('ask_now',r.get('price',r.get('ask'))),start_utc=r.get('start_utc'),
                 y=1 if r['result']=='win' else 0 if r['result']=='loss' else None))
        tickets.append(dict(id=Path(u['path']).stem,source=u['path'],date='2026-11-03',
                decision_date=day(receipt['placed_at']),placed_at=receipt['placed_at'],mode='pregame',
                legs=legs,stake=receipt['stake'],fees=receipt['fees'],yes_price=receipt['yes_price'],
                contracts=receipt['contracts'],prod_ask=receipt['prod_ask'],official_payout=u['official_payout']))
    save('tickets.json.gz',tickets,True)
    save('source_manifest.json',dict(extracted_at=datetime.now(timezone.utc).isoformat(),
         protected_files=len(protected),databases={n:dict(size=(ROOT/n).stat().st_size,access='sqlite mode=ro; query_only; read transaction') for n in ['data/master.db','data/snapshots.db','data/game_lines.db']},
         files={str(p.relative_to(ROOT)):digest(p) for p in [ROOT/'research/codex_portfolio_2026-11-02/tickets.json',ROOT/'research/catchup_recovery_2026_11_03/grading_v3/kalshi_grades.json',
         ROOT/'research/codex_live_2026-11-03/calibration_safe_legs.csv',ROOT/'research/codex_live_2026-11-03/test_safe_legs.csv']},
         snapshot_hashes={p.name:digest(p) for p in HERE.glob('*.gz')}),True)


def grouped(rows,keys,prob='p'):
    g=defaultdict(list)
    for r in rows:g[tuple(str(r.get(k)) for k in keys)].append(r)
    return [dict(key=list(k),**summary(v,prob)) for k,v in sorted(g.items())]


def bootstrap(values,clusters,n=3000):
    groups=defaultdict(list)
    for v,c in zip(values,clusters):groups[c].append(v)
    # Equal decision-date weight; repeated packets are not extra independent days.
    means=np.array([np.mean(v) for v in groups.values()])
    if len(means)<2:return dict(clusters=len(means),mean=float(means.mean()) if len(means) else None,ci95=None)
    rng=np.random.default_rng(20261104)
    draws=means[rng.integers(0,len(means),size=(n,len(means)))].mean(axis=1)
    return dict(clusters=len(means),mean=float(means.mean()),ci95=np.quantile(draws,[.025,.975]).tolist())


def classifier(picks):
    usable=[r for r in picks if r['date']<='2026-11-03']
    train=[r for r in usable if r['date']<='2026-10-27']
    # Embargo October 28 and very-early decision times. Event-date splitting
    # alone could include a forecast shown before the preceding slate finished.
    cal=[r for r in usable if '2026-10-29'<=r['date']<='2026-10-30'
         and stamp(r['shown_at'])>=stamp('2026-10-29T06:00:00-07:00')]
    test=[r for r in usable if r['date']>='2026-10-31'
          and stamp(r['shown_at'])>=stamp('2026-10-31T06:00:00-07:00')]
    clf=NearLock().fit(train,cal)
    for rows in [train,cal,test]:
        for r,p in zip(rows,clf.predict(rows)):
            r['cal_p']=float(p)
            r['p_band']=next((label for lo,hi,label in [(.97,1.01,'97+'),(.95,.97,'95-97'),(.92,.95,'92-95'),(.9,.92,'90-92'),(.85,.9,'85-90'),(0,.85,'<85')] if lo<=r['p']<hi),'other')
            m=r.get('projected_stat');l=r.get('line')
            ratio=l/m if m and m>0 and l is not None else None
            r['rung_ratio']='missing' if ratio is None else '<=.35' if ratio<=.35 else '.35-.50' if ratio<=.5 else '.50-.70' if ratio<=.7 else '.70-1' if ratio<=1 else '>1'
    results=dict(train=summary(train),calibration=summary(cal),test_raw=summary(test),test_calibrated=summary(test,'cal_p'),
         test_by_sport=grouped(test,['league']),test_high_buckets=grouped(test,['league','p_band']),
         test_rungs=grouped([r for r in test if r['selection'].lower() in ['over','yes'] and r['p']>=.85],['league','market','rung_ratio']),
         tail_admission={})
    for floor in [.85,.90,.92,.95,.97]:
        raw=[r for r in test if r['p']>=floor];calibrated=[r for r in test if r['cal_p']>=floor]
        admitted=[r for r in calibrated if clf.classify(r,floor)['near_lock']]
        first={}
        for r in raw:first.setdefault(r['event_id'],r)
        results['tail_admission'][str(floor)]=dict(raw=summary(raw),raw_one_first_leg_per_game=summary(list(first.values())),
            calibrated=summary(calibrated,'cal_p'),evidence_admitted=summary(admitted,'cal_p'))
    # Improvement CI clusters by game and date separately; alternate rungs are dependent.
    gains=[(r['p']-r['y'])**2-(r['cal_p']-r['y'])**2 for r in test]
    results['brier_gain_by_date']=bootstrap(gains,[r['date'] for r in test])
    results['brier_gain_by_game']=bootstrap(gains,[r['event_id'] for r in test])
    save('classifier_results.json',results);save('classifier_artifact.json',clf.artifact)
    save('classifier_test.json.gz',test)
    return clf


def ledger_analysis(tickets):
    unique={}
    for t in sorted(tickets,key=lambda t:t.get('placed_at') or t['date']):
        for r in t['legs']:
            unique.setdefault((r['ticker'],r['side'],t['mode']),dict(r,mode=t['mode'],date=t['decision_date'],event_id=r['ticker'].split('-')[1],p=r.get('model_p')))
    rows=list(unique.values());binary=[r for r in rows if r['y'] is not None]
    scored=[r for r in binary if r['p'] is not None]
    bytype=[]
    for r in scored:
        r['rung']=r['ticker'].split('-')[-1] if len(r['ticker'].split('-'))>=4 else 'game'
    bytype=grouped(scored,['mode','league','series','rung'])
    inv=dict(packets=len(tickets),appearances=sum(len(t['legs']) for t in tickets),
             unique_selections=len({(r['ticker'],r['side']) for r in rows}),mode_selections=len(rows),
             binary=len(binary),wins=sum(r['y'] for r in binary),unknown=len(rows)-len(binary),
             missing_own_probability=sum(r['model_p'] is None for r in rows),
             date_summary=grouped(scored,['date','mode']),leg_types=bytype,
             late_test_types=grouped([r for r in scored if r['date']>='2026-10-31'],['mode','series','rung']))
    pricing=[]
    for t in tickets:
        counts=Counter(r['ticker'].split('-')[1] for r in t['legs'])
        q=t.get('yes_price');a=t.get('prod_ask')
        if q and a:
            pricing.append(dict(id=t['id'],date=t['decision_date'],games=len(counts),legs=len(t['legs']),
                 max_per_game=max(counts.values()),retention=a/q,posted=1/a,
                 allin_multiple=t['contracts']/t['stake'] if t.get('contracts') and t.get('stake') else None))
    inv['pricing']=pricing
    inv['pricing_by_max_stack']={str(k):dict(n=len(v),median=float(np.median(v)),quartiles=np.quantile(v,[.25,.75]).tolist())
        for k in [1,2,3,4] if (v:=[r['retention'] for r in pricing if min(4,r['max_per_game'])==k])}
    save('ledger_results.json',inv)


def leg_prob(r,history,decision_date):
    p=r.get('model_p')
    if p is None:return None
    # Only settlements from an EARLIER PACIFIC EVENT DATE, with settlement time
    # already before this packet's midnight. This intentionally forgoes same-day updates.
    past=[x for x in history if x['league']==r['league'] and x['mode']==r['mode'] and x['settled_date']<decision_date]
    residual=sum(x['y']-x['model_p'] for x in past)/(len(past)+40)
    return max(.01,min(.98,p+residual-.03*40/(len(past)+40)))


def bounds(legs,cost):
    if not legs or cost is None:return (1.0,1.0)
    known_loss=any(r['y']==0 for r in legs)
    all_win=all(r['y']==1 for r in legs)
    return (1/cost if all_win else 0.0,0.0 if known_loss else 1/cost)


def ticket_value(legs,retention):
    if not legs:return dict(lo=1.,hi=1.,multiple=None,active=False)
    a=math.prod(r['ask'] for r in legs)
    c=quote_cost(a,retention)
    if c is None:return dict(lo=1.,hi=1.,multiple=None,active=False)
    lo,hi=bounds(legs,c)
    return dict(lo=lo,hi=hi,multiple=1/c,active=True)


def candidate_pool(t,history,floor,game_cap):
    pool=[]
    for r in t['legs']:
        x=dict(r,mode=t['mode']);p=leg_prob(x,history,t['decision_date'])
        if p is None or p<floor or not x.get('ask') or not 0<x['ask']<1:continue
        x['cal_p']=p
        pool.append(x)
    pool.sort(key=lambda r:(-math.log(r['cal_p']/r['ask']),r['ticker'],r['side']))
    seen=set();out=[]
    for r in pool:
        parts=r['ticker'].split('-');game=parts[1]
        # Same player/event multiple rungs are prohibited even in the stacked arm.
        family=(game,r.get('participant') or r.get('player') or parts[0])
        key=game if game_cap else family
        if key in seen:continue
        seen.add(key);out.append(r)
    return out


def portfolio(t,history,floor,k,structure,game_cap,retention):
    pool=candidate_pool(t,history,floor,game_cap)
    if structure=='single':
        design=[list(range(k))] if len(pool)>=k else []
    elif structure=='disjoint3':
        design=[list(range(j*k,(j+1)*k)) for j in range(3)] if len(pool)>=3*k else []
    else:
        # Fixed 12-ticket design, 4 uses/leg. Need >=3*k distinct legs.
        design=covering_wheel(3*k,12,4) if len(pool)>=3*k else []
    if not design:return dict(lo=1.,hi=1.,active=0,tickets=0,k=k,pool=len(pool),min_multiple=None,cash=True)
    values=[ticket_value([pool[i] for i in ix],retention) for ix in design]
    active=[v for v in values if v['active']]
    return dict(lo=float(np.mean([v['lo'] for v in values])),hi=float(np.mean([v['hi'] for v in values])),
             active=len(active),tickets=len(design),k=k,pool=len(pool),cash=not active,
             min_multiple=min([v['multiple'] for v in active],default=None),
             cashing=sum(v['lo']>0 and v['active'] for v in values),
             expected_independent=float(np.mean([math.prod(pool[i]['cal_p'] for i in ix)*(v['multiple'] or 1) for ix,v in zip(design,values)])))


def arm_summary(results,dates,fraction=.01):
    roi=[r['lo']-1 for r in results];upper=[r['hi']-1 for r in results]
    byday=defaultdict(list);bydayhi=defaultdict(list)
    for d,r in zip(dates,results):byday[d].append(r['lo']);bydayhi[d].append(r['hi'])
    daily={d:float(np.mean(v)) for d,v in sorted(byday.items())}
    dailyhi={d:float(np.mean(v)) for d,v in sorted(bydayhi.items())}
    log=float(sum(math.log1p(fraction*(v-1)) for v in daily.values()))
    def interval(values):
        groups=defaultdict(list)
        for d,v in values.items():groups[DATE_CLUSTER.get(d,d)].append(v-1)
        sums=np.array([sum(v) for v in groups.values()]);counts=np.array([len(v) for v in groups.values()])
        mean=float(sums.sum()/counts.sum()) if len(counts) else None
        if len(groups)<2:return dict(clusters=len(groups),mean=mean,ci95=None)
        ix=np.random.default_rng(20261104).integers(0,len(groups),(3000,len(groups)))
        draws=sums[ix].sum(axis=1)/counts[ix].sum(axis=1)
        return dict(clusters=len(groups),mean=mean,ci95=np.quantile(draws,[.025,.975]).tolist())
    return dict(packets=len(results),dates=len(daily),active_packets=sum(bool(r.get('active')) for r in results),
         roi=interval(daily),upper_roi=interval(dailyhi),log_growth=log,fraction=fraction,
         total_wealth=math.exp(log),daily_return=daily,daily_upper_return=dailyhi,
         cashing_packets=sum(r.get('cashing',int(r['lo']>0 and r.get('active',False)))>0 for r in results),
         mean_min_multiple=float(np.mean([r['min_multiple'] for r in results if r.get('min_multiple')])) if any(r.get('min_multiple') for r in results) else None)


def backtest(tickets):
    # A ticket placed one day can share a future NFL/game outcome with a ticket
    # placed on the next. Link those decision dates for uncertainty intervals.
    parent={t['decision_date']:t['decision_date'] for t in tickets}
    def find(d):
        while parent[d]!=d:d=parent[d]
        return d
    first={}
    for t in tickets:
        for r in t['legs']:
            event=r['ticker'].split('-')[1]
            if event in first:parent[find(t['decision_date'])]=find(first[event])
            else:first[event]=t['decision_date']
    DATE_CLUSTER.update({d:find(d) for d in parent})
    history=[];seen=set()
    for t in sorted(tickets,key=lambda x:x.get('placed_at') or x['date']):
        for r in t['legs']:
            key=(r['ticker'],r['side'],t['mode'])
            if key in seen or r.get('model_p') is None or r['y'] is None:continue
            settled=stamp(r.get('settlement_ts'))
            if not settled:continue
            history.append(dict(r,mode=t['mode'],settled_date=day(r['settlement_ts'])))
            seen.add(key)
    dates=[t['decision_date'] for t in tickets]
    arms=[];all_rows={}
    # 5 floors * 9 counts * 3 structures * 2 dependence treatments.
    # Selection uses early-date returns only, including abstention and cash.
    for cap,retention in [(True,.8),(False,.22)]:
        for floor,k,structure in itertools.product([.85,.90,.92,.95,.97],[2,4,6,8,12,16,20,30,40],['single','disjoint3','wheel12']):
            label=f'{"one_game" if cap else "stacked"}_{floor}_{k}_{structure}'
            results=[portfolio(t,history,floor,k,structure,cap,retention) for t in tickets]
            early=[(r,d) for r,d in zip(results,dates) if d<'2026-10-31']
            late=[(r,d) for r,d in zip(results,dates) if d>='2026-10-31']
            tr=arm_summary([r for r,d in early],[d for r,d in early])
            te=arm_summary([r for r,d in late],[d for r,d in late])
            arm=dict(label=label,game_cap=cap,retention=retention,floor=floor,k=k,structure=structure,train=tr,test=te)
            arms.append(arm);all_rows[label]=results
    # Cash competes against early-slate log-growth. Fraction selected on early dates.
    fractions=[0,.001,.0025,.005,.01,.025,.05]
    candidates=[]
    for arm in arms:
        if arm['train']['active_packets']<3:continue
        daily=list(arm['train']['daily_return'].values())
        for f in fractions:
            g=sum(math.log1p(f*(r-1)) for r in daily)
            candidates.append((g,-f,arm['label'],f))
    best=max(candidates) if candidates else (0,0,'cash',0)
    chosen=next((a for a in arms if a['label']==best[2]),None)
    selected=dict(arm=chosen,fraction=best[3],train_log=best[0])
    if chosen:
        ix=[i for i,d in enumerate(dates) if d>='2026-10-31']
        selected['test_at_frozen_fraction']=arm_summary([all_rows[chosen['label']][i] for i in ix],[dates[i] for i in ix],best[3])
    # Replays with no probability gate preserve Nov3 market-derived pools, for
    # diagnosing coverage only. They must not enter probability-based selection.
    mechanical=[];gated=defaultdict(list)
    for t in tickets:
        pool=t['legs'];n=len(pool)
        ds={'original':[list(range(n))], 'disjoint3':[list(range(j,n,3)) for j in range(3)],
            'wheel12_4uses':covering_wheel(n,12,4),'wheel12_3uses':covering_wheel(n,12,3),
            'leave_one_out':[list(range(j))+list(range(j+1,n)) for j in range(n)]}
        for name,design in ds.items():
            for retention in [.22,.7,.8,.9]:
                vals=[ticket_value([pool[i] for i in ix],retention) for ix in design]
                for target in [30,50,300,500,1500]:
                    admitted=[v if v['active'] and v['multiple']>=target else dict(lo=1.,hi=1.,active=False,multiple=None) for v in vals]
                    gated[(name,retention,target)].append(dict(date=t['decision_date'],
                        lo=float(np.mean([v['lo'] for v in admitted])),hi=float(np.mean([v['hi'] for v in admitted])),
                        active=sum(v['active'] for v in admitted),tickets=len(vals),
                        cashing=sum(v['active'] and v['lo']>0 for v in admitted),
                        min_multiple=min([v['multiple'] for v in admitted if v['active']],default=None)))
                mechanical.append(dict(id=t['id'],date=t['decision_date'],mode=t['mode'],structure=name,retention=retention,
                    lo=float(np.mean([v['lo'] for v in vals])),hi=float(np.mean([v['hi'] for v in vals])),
                    active=sum(v['active'] for v in vals),tickets=len(vals),
                    cashing=sum(v['active'] and v['lo']>0 for v in vals),
                    min_multiple=min([v['multiple'] for v in vals if v['active']],default=None),
                    max_multiple=max([v['multiple'] for v in vals if v['active']],default=None),
                    leg_count_min=min(map(len,design)),leg_count_max=max(map(len,design))))
    mech=[]
    for name,ret in itertools.product(ds,[.22,.7,.8,.9]):
        rs=[r for r in mechanical if r['structure']==name and r['retention']==ret]
        for window in ['all','early','late','nov3','late_through_nov2']:
            xs=[r for r in rs if window=='all' or (r['date']<'2026-10-31' if window=='early' else r['date']=='2026-11-03' if window=='nov3' else '2026-10-31'<=r['date']<='2026-11-02' if window=='late_through_nov2' else r['date']>='2026-10-31')]
            mech.append(dict(structure=name,retention=ret,window=window,**arm_summary(xs,[r['date'] for r in xs])))
    payout_gated=[]
    for (name,ret,target),rs in gated.items():
        for window in ['early','late']:
            xs=[r for r in rs if (r['date']<'2026-10-31')==(window=='early')]
            payout_gated.append(dict(structure=name,retention=ret,target=target,window=window,
                **arm_summary(xs,[r['date'] for r in xs])))
    actual=[]
    for t in tickets:
        if not t.get('contracts') or not t.get('stake'):continue
        value=t.get('combo_value')
        if value is None and t.get('official_payout') is not None:value=t['official_payout']/t['contracts']
        if value is None:continue
        actual.append(dict(id=t['id'],date=t['decision_date'],lo=value*t['contracts']/t['stake'],hi=value*t['contracts']/t['stake'],
             active=1,cashing=int(value>0),stake=t['stake'],payout=value*t['contracts']))
    save('backtest_results.json',dict(arms=arms,selected=selected,mechanical=mech,payout_gated=payout_gated,
          date_cluster=DATE_CLUSTER,actual_fills=dict(n=len(actual),stake=sum(r['stake'] for r in actual),payout=sum(r['payout'] for r in actual),
              all=arm_summary(actual,[r['date'] for r in actual]),late=arm_summary([r for r in actual if r['date']>='2026-10-31'],[r['date'] for r in actual if r['date']>='2026-10-31'])),
          selection_warning='Retrospective, few date clusters, modeled subset prices, no profitable arm promoted'))
    save('backtest_packets.json.gz',dict(grid=all_rows,mechanical=mechanical,packet_ids=[t['id'] for t in tickets]))


def live_analysis():
    import pandas as pd
    root=ROOT/'research/codex_live_2026-11-03'
    cal=pd.read_csv(root/'calibration_safe_legs.csv').replace({np.nan:None}).to_dict('records')
    test=pd.read_csv(root/'test_safe_legs.csv').replace({np.nan:None}).to_dict('records')
    for r in cal+test:
        r.update(y=int(r['hit']),date=r['slate_date'],event_id=str(r['game']))
    results=[]
    for family in sorted({r['family'] for r in test}):
        ca=[r for r in cal if r['family']==family and r['date']<'2026-02-08']
        va=[r for r in cal if r['family']==family and r['date']>='2026-02-08']
        te=[r for r in test if r['family']==family]
        results.append(dict(family=family,calibration=summary(ca),validation=summary(va),test=summary(te),
            research_near_lock_92=summary(te)['wilson95'][0]>=.92,
            separate_validation_passes_92=summary(va)['wilson95'][0]>=.92))
    save('live_results.json',dict(families=results,
        fixed_rule='Original eight clocks; first leg per game/family; p .92-.97. No test tuning.',
        quote_validation=False,production_promotion=False))


def correlation(tickets):
    unique={}
    for t in sorted(tickets,key=lambda t:t.get('placed_at') or t['date']):
        for r in t['legs']:
            if r['y'] is None or r.get('model_p') is None:continue
            unique.setdefault((r['ticker'],r['side'],t['mode']),dict(r,mode=t['mode'],date=t['decision_date']))
    games=defaultdict(list)
    for r in unique.values():games[(r['ticker'].split('-')[1],r['mode'])].append(r)
    pairs=defaultdict(list)
    for (game,mode),rs in games.items():
        for a,b in itertools.combinations(rs,2):
            pa=a['ticker'].split('-');pb=b['ticker'].split('-')
            # Exclude nested rungs of the same player/market, exact duplicates and
            # contradictory sides, all of which would fake dependence evidence.
            if a['ticker']==b['ticker'] or (a.get('player')==b.get('player') and pa[0]==pb[0]):continue
            kind=tuple(sorted((a['series'],b['series'])))
            product=a['model_p']*b['model_p']
            pairs[(mode,)+kind].append(dict(game=game,date=a['date'],y=a['y']*b['y'],product=product,
                residual=(a['y']-a['model_p'])*(b['y']-b['model_p']),
                same_team=bool(a.get('team') and a.get('team')==b.get('team'))))
    out=[]
    for kind,rs in sorted(pairs.items()):
        if len(rs)<8:continue
        out.append(dict(key=list(kind),pairs=len(rs),games=len({r['game'] for r in rs}),dates=len({r['date'] for r in rs}),
            joint_hit=float(np.mean([r['y'] for r in rs])),independent_model_joint=float(np.mean([r['product'] for r in rs])),
            residual_covariance_game_ci=bootstrap([r['residual'] for r in rs],[r['game'] for r in rs]),
            late_pairs=sum(r['date']>='2026-10-31' for r in rs)))
    # Break-even is Pjoint > cost, not merely covariance >0. At .22 retention
    # the required uplift over own marginal product is approximately 4.86x.
    examples=[]
    for p,ask in [(.95,.95),(.97,.95),(.85,.8),(.7,.6)]:
        c=quote_cost(ask*ask,.22)
        examples.append(dict(p=p,ask=ask,required_joint=c,frechet_upper=p,feasible_even_at_max_correlation=c is not None and c<p,
                             cost_without_ceiling=ask*ask/.22))
    save('correlation_results.json',dict(pairs=out,examples=examples,
          identification='Selected legs, repeated within games; covariance can include calibration error. No historical exact pair RFQs; no correlation edge identified.'))


def creative(picks):
    data=load('news_features.json.gz');lineups=data['lineups'];lags=data['lags'];news=data['news']
    lookup=defaultdict(list)
    for r in lineups:lookup[(r['event_id'],(r['player'] or '').lower())].append(r)
    for rs in lookup.values():rs.sort(key=lambda r:r['fetched_at'])
    for r in picks:
        before=[v for v in lookup.get((r['event_id'],(r['player'] or '').lower()),[]) if stamp(v['fetched_at'])<=stamp(r['shown_at'])]
        last=before[-1] if before else None
        r['role']='unknown' if last is None else ('starter:' if last['starter'] else 'bench:')+str(last['status'])
        mins=(stamp(r['event_start'])-stamp(r['shown_at'])).total_seconds()/60
        r['entry_window']='<=30m' if mins<=30 else '30-120m' if mins<=120 else '>120m'
    late=[r for r in picks if '2026-10-31'<=r['date']<='2026-11-03']
    # Snapshot movement at the SAME strike/source/side only. Start and end are
    # selected using fixed times, never most favorable observed prices.
    lines=load('lines.json.gz');quotes=defaultdict(list)
    for r in lines:quotes[(r['event_id'],r['player'] or '',r['market'],str(r['selection']).lower(),r['line'])].append(r)
    def implied(x):
        if x is None:return None
        x=float(x)
        if 0<x<1:return x
        return 100/(x+100) if x>=100 else -x/(-x+100) if x<=-100 else None
    movements=[]
    for r in late:
        rs=quotes.get((r['event_id'],r['player'] or '',r['market'],r['selection'].lower(),r['line']),[])
        bysource=defaultdict(list)
        for q in rs:bysource[q['source']].append(q)
        diffs=[]
        for source,qs in bysource.items():
            before=[q for q in qs if stamp(q['fetched_at'])<=stamp(r['shown_at']) and (stamp(r['shown_at'])-stamp(q['fetched_at'])).total_seconds()<=1800]
            closing=[q for q in qs if stamp(r['event_start'])>stamp(q['fetched_at'])>=stamp(r['event_start'])-__import__('datetime').timedelta(minutes=30)]
            if not before or not closing:continue
            a=max(before,key=lambda q:stamp(q['fetched_at']));b=max(closing,key=lambda q:stamp(q['fetched_at']))
            if stamp(b['fetched_at'])<=stamp(a['fetched_at']):continue
            pa,pb=implied(a['price']),implied(b['price'])
            if pa is not None and pb is not None:diffs.append(pb-pa)
        if diffs:movements.append(dict(r,raw_price_move=float(np.median(diffs))))
    lag_seconds=[r['seconds'] for r in lags if r.get('seconds') is not None]
    results=dict(roles=grouped(late,['league','role']),roles_high=grouped([r for r in late if r['p']>=.85],['league','role']),
          timing=grouped(late,['league','entry_window']),
          news_events=len(news),lag_rows=len(lags),detected_moves=len(lag_seconds),
          lag_median_seconds=float(np.median(lag_seconds)) if lag_seconds else None,
          movement_n=len(movements),movement_by_sport=grouped(movements,['league']),
          movement_by_date=bootstrap([r['raw_price_move'] for r in movements],[r['date'] for r in movements]),
          movement_note='Raw selected-side implied-price movement; vig not removed; no execution/causal timing claim.',
          news_execution_validation=False)
    save('creative_results.json',results)


def game_audit():
    rows=load('game_lines.json.gz');g=defaultdict(list)
    for r in rows:g[(r['sport'],r['closing_status'])].append(r)
    out=[]
    for k,rs in sorted(g.items(),key=lambda x:str(x[0])):
        out.append(dict(sport=k[0],status=k[1],rows=len(rs),events=len({r['event_key'] for r in rs}),
            binary_finals=sum(r['home_score'] is not None and r['away_score'] is not None for r in rs)))
    observed=[r for r in rows if r['closing_status']=='observed_pregame' and r['home_score'] is not None]
    # Earliest explicitly observed pregame line per event and family. No synthetic alts.
    unique={}
    for r in sorted(observed,key=lambda x:x['fetched_at']):unique.setdefault((r['event_key'],r['market']),r)
    diagnostics=[]
    for r in unique.values():
        if r['market']!='moneyline':continue
        def imp(p):return 100/(p+100) if p>0 else -p/(-p+100)
        if not r['home_price'] or not r['away_price']:continue
        ph,pa=imp(r['home_price']),imp(r['away_price']);nv=max(ph,pa)/(ph+pa)
        y=int(r['home_score']>r['away_score']) if ph>=pa else int(r['away_score']>r['home_score'])
        diagnostics.append(dict(p=nv,y=y,date=r['game_date'],event_id=r['event_key'],sport=r['sport']))
    save('game_results.json',dict(inventory=out,observed_first_moneyline=grouped(diagnostics,['sport']),
            very_heavy_favorite_market_only=grouped([r for r in diagnostics if r['p']>=.92],['sport']),
            note='Market favorite is a diagnostic, never our own model. No CFB/CBB in game_lines.db. No observed selected team-total tails. No generated alt rows count as real prices.'))


def theory():
    scenarios=[]
    for p,ask,ret in itertools.product([.85,.92,.95,.97],[.85,.90,.95],[.22,.7,.8,.9]):
        for target in [30,50,300,500,1500]:
            n=next((n for n in range(1,500) if quote_cost(ask**n,ret) is not None and 1/quote_cost(ask**n,ret)>=target),None)
            if n is None:continue
            c=quote_cost(ask**n,ret);joint=p**n;mult=1/c;f=kelly(joint,mult)
            scenarios.append(dict(p=p,ask=ask,retention=ret,target=target,legs=n,independent_joint=joint,multiple=mult,
                     ev=joint*mult-1,full_kelly=f,quarter_kelly=f/4,
                     log_growth=joint*math.log1p(f/4*(mult-1))+(1-joint)*math.log1p(-f/4) if f else 0))
    save('theory_results.json',dict(scenarios=scenarios,
         no_loss_minimum_samples={str(p):next(n for n in range(1,10000) if wilson(n,n)[0]>=p) for p in [.92,.95,.97]},
         coverage_examples=[dict(tickets=12,copies=c,minimum_survivors={str(m):max(0,12-m*c) for m in [1,2,3]},
              minimum_pool_per_ticket_leg=12/c) for c in [3,4]],
         formula='cost=q+0.07*q*(1-q), q=product(asks)/retention; E log= P log(1+f*(M-1))+(1-P) log(1-f)'))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--extract',action='store_true');args=parser.parse_args()
    if args.extract:extract()
    picks=load('picks.json.gz');tickets=load('tickets.json.gz')
    classifier(picks);ledger_analysis(tickets);backtest(tickets);live_analysis();correlation(tickets);creative(picks);game_audit();theory()
    before=load('protected_before.json')
    changed=[p for p,h in before.items() if not (ROOT/p).exists() or digest(ROOT/p)!=h]
    save('protected_after.json',dict(changed_by_concurrent_runs=changed,
        original_files_missing=[p for p in before if not (ROOT/p).exists()],
        task_source_write_paths=[],note='Concurrent protected changes are reported, never reverted.'))
    print(json.dumps(dict(done=True,picks=len(picks),packets=len(tickets),protected_external_changes=len(changed))))


if __name__=='__main__':main()
