"""Read-only Kalshi close and settlement lookup; never substitute last trade for ask."""
import json
import sqlite3
from .storage import path

def close_for(row,snapshot=None):
    flags=json.loads(row.get('flags') or '[]')
    ticker=next((f.split(':',1)[1] for f in flags if f.startswith('kalshi-ticker:')),None)
    side=next((f.split(':',1)[1] for f in flags if f.startswith('kalshi-side:')),None)
    if not ticker or side not in ('yes','no'):return dict(close_status='no close captured',prob_clv=None,line_clv=None)
    with sqlite3.connect('file:'+str(snapshot or path())+'?mode=ro',uri=True) as c:
        q=c.execute('SELECT '+side+'_ask,fetched_at FROM kalshi_ladder_snapshot WHERE ticker=? AND fetched_at<? ORDER BY fetched_at DESC,id DESC LIMIT 1',(ticker,row['start_utc'])).fetchone()
    if not q or q[0] is None:return dict(close_status='no close captured',prob_clv=None,line_clv=None)
    return dict(close_status='captured',close_at=q[1],close_ask=q[0],prob_clv=q[0]-row['venue_price'],line_clv=None)

def settled(row):
    # Stored official market result takes priority and avoids DNP/void misgrading.
    flags=json.loads(row.get('flags') or '[]')
    ticker=next((f.split(':',1)[1] for f in flags if f.startswith('kalshi-ticker:')),None)
    side=next((f.split(':',1)[1] for f in flags if f.startswith('kalshi-side:')),None)
    if not ticker:return None,None
    with sqlite3.connect('file:'+str(path())+'?mode=ro',uri=True) as c:
        q=c.execute('SELECT body FROM kalshi_alt_cache WHERE key=?',('settlement:'+ticker,)).fetchone()
    if not q:return None,None
    m=json.loads(q[0]);result=m.get('result')
    if result not in ('yes','no'):return None,None  # fractional fair-value settlement unresolved
    return ('win' if result==side else 'loss'),m.get('expiration_value')

def review(rows,cluster='event_id'):
    """Addendum A ratio-of-cost ROI, 9,999 game/day bootstrap, fixed seed."""
    import math
    import random
    settled=[r for r in rows if r.get('net') is not None and r.get('cost',0)>0]
    groups={}
    for r in settled:groups.setdefault(r[cluster],[]).append(r)
    def ratio(rs):
        return sum(r['net'] for r in rs)/sum(r['cost'] for r in rs) if rs else None
    rng=random.Random(20261021);values=list(groups.values());boots=[]
    if len(values)>=10:
        for _ in range(9999):boots.append(ratio([r for group in rng.choices(values,k=len(values)) for r in group]))
        boots.sort()
    ci=[boots[249],boots[9749]] if boots else None
    clv=[r['prob_clv'] for r in rows if r.get('prob_clv') is not None and abs(r['prob_clv'])>1e-12]
    clv_ci=None
    if clv:
        n=len(clv);p=sum(v>0 for v in clv)/n;z=1.95996398454;d=1+z*z/n
        mid=(p+z*z/(2*n))/d;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
        clv_ci=[mid-half,mid+half]
        # Conservatively widen for within-game/day dependence.
        cg={}
        for r in rows:
            if r.get('prob_clv') is not None and abs(r['prob_clv'])>1e-12:cg.setdefault(r[cluster],[]).append(int(r['prob_clv']>0))
        if len(cg)>=10:
            cs=[];vs=list(cg.values())
            for _ in range(9999):
                xs=[v for g in rng.choices(vs,k=len(vs)) for v in g];cs.append(sum(xs)/len(xs))
            cs.sort();clv_ci=[min(clv_ci[0],cs[249]),max(clv_ci[1],cs[9749])]
    n=len(settled)
    stop=n>=100 and clv_ci is not None and clv_ci[1]<.5
    go=n>=200 and clv_ci is not None and clv_ci[0]>.5 and ci is not None and ci[0]>0
    return dict(n=n,remaining=max(0,200-n),roi=ratio(settled),roi_ci95=ci,clv_n=len(clv),clv_ci95=clv_ci,clv_win_rate=sum(v>0 for v in clv)/len(clv) if clv else None,hit_rate=sum(r.get('hit',False) for r in settled)/n if n else None,go=go,pause_new_entries=stop or go,status='stop: CLV CI upper <50%' if stop else 'GO criteria met; paused for review' if go else 'paper: collecting evidence',automatic_promotion=False,bootstrap_draws=9999,seed=20261021)

def scorecards(rows,tickets):
    from .schedule import utc,LOCAL
    singles=[]
    for r in rows:
        if 'paper:kalshi_alt' not in json.loads(r.get('flags') or '[]'):continue
        cost=r.get('venue_implied');result=r.get('result')
        singles.append(dict(r,cost=cost,net=(int(result=='win')-cost) if cost and result in ('win','loss') else None,hit=result=='win'))
    unique={}
    for r in sorted(singles,key=lambda r:r['id']):unique.setdefault(r['leg_key'],r)
    singles=list(unique.values())
    from datetime import datetime,timezone
    now=datetime.now(timezone.utc)
    byid={r['id']:r for r in rows};synthetic=[]
    for t in tickets:
        if t['mode']!='paper:kalshi_alt_parlay':continue
        if json.loads(t.get('rules_json') or '{}').get('report_only'):continue  # 12-leg: outside Addendum A gate
        legs=[byid.get(i) for i in json.loads(t.get('legs_ids_json') or '[]')]
        if not legs or any(l is None for l in legs):continue
        close=[]
        for l in legs:
            if utc(l['start_utc'])>=now:break
            q=close_for(l)
            if q.get('close_ask') is None:break
            from models.lab.kalshi_alt import fee
            close.append(q['close_ask']+fee(q['close_ask']))
        import math
        cost=t['stake'];clv=math.prod(close)-cost if len(close)==len(legs) else None
        synthetic.append(dict(cost=cost,net=t['payout']-cost if t['payout'] is not None else None,hit=bool(t['payout'] and t['payout']>cost),prob_clv=clv,slate_day=utc(t['shown_at']).astimezone(LOCAL).date().isoformat()))
    cards={'paper:kalshi_alt':review(singles),'paper:kalshi_alt_parlay':review(synthetic,'slate_day')}
    cards['paper:kalshi_alt']['frozen_n']=len(singles)
    cards['paper:kalshi_alt_parlay'].update(frozen_n=len(synthetic),limitations=['Synthetic product of asks incl. per-leg fees; independence assumed; large tickets may remain underpowered.'])
    return cards

def capture_settlements(c,client,a,now):
    """Bounded, cached public settlement capture for the main recorder or companion."""
    from datetime import timedelta
    from .schedule import utc
    from .kalshi_alt import BASE
    with a.db() as master:
        rows=master.execute("SELECT flags FROM pick_log WHERE result IS NULL AND (flags LIKE '%paper:kalshi_alt%' OR flags LIKE '%paper:nfl_alt_dist%') AND start_utc<?",((now-timedelta(hours=3)).isoformat(),)).fetchall()
    tickers={f.split(':',1)[1] for r in rows for f in json.loads(r[0]) if f.startswith('kalshi-ticker:')}
    for ticker in sorted(tickers)[:20]:
        key='settlement:'+ticker
        if c.execute('SELECT 1 FROM kalshi_alt_cache WHERE key=?',(key,)).fetchone():continue
        previous=c.execute('SELECT fetched_at FROM kalshi_alt_cache WHERE key=?',('poll:'+key,)).fetchone()
        if previous and (now-utc(previous[0])).total_seconds()<300:continue
        c.execute('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',('poll:'+key,'{}',now.isoformat()));c.commit()
        m=client.json(BASE+'/markets/'+ticker).get('market',{})
        if m.get('status') in ('settled','finalized'):
            c.execute('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',(key,json.dumps(m),now.isoformat()));c.commit()
