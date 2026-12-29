#!/usr/bin/env python3
"""R119 sealed grader. Paper-only public results; requires independent coverage audit."""
import argparse
import collections
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
import numpy as np
import collector as c

BANDS=((.15,.30),(.30,.45),(.45,.60),(.90,.98))
PT=ZoneInfo('America/Los_Angeles')

def gated(now):
    if now < c.GRADE_AFTER: raise RuntimeError('R119 sealed: no files or settlements may be opened')

def fetch_event(ev):
    out={}; cursor=''
    while True:
        q=urllib.parse.urlencode({'event_ticker':ev,'limit':1000,**({'cursor':cursor} if cursor else {})})
        with urllib.request.urlopen('https://api.elections.kalshi.com/trade-api/v2/markets?'+q,timeout=30) as r: data=json.load(r)
        for m in data.get('markets',[]): out[m.get('ticker')]=(m.get('status'),m.get('result'))
        cursor=data.get('cursor') or ''
        if not cursor: return out

def records(schedule_path, receipt_dir):
    raw=Path(schedule_path).read_bytes(); schedule=json.loads(raw)
    # This is a documented human audit input, not independent proof of its own truth.
    if schedule.get('independent_verified') is not True or not schedule.get('source') or not schedule.get('audit_note'):
        raise RuntimeError('independent schedule/coverage audit required')
    games={}
    for x in schedule.get('games',[]):
        game=str(x['event_id']); start=c.parse(x['start_utc'])
        if game in games or not c.START <= start < c.END: raise RuntimeError('invalid schedule')
        games[game]=start
    if not games: raise RuntimeError('empty independent schedule')
    receipts=collections.defaultdict(list); identities={}; observations={}; invalid=set()
    for p in sorted(Path(receipt_dir).glob('*.json.gz')):
        with gzip.open(p,'rt',encoding='utf8') as f: d=json.load(f)
        game=str(d['game']); start=c.parse(d['start_utc']); observed=c.parse(d['observed_at'])
        if game not in games or start != games[game] or not c.REGISTERED <= observed < start:
            raise RuntimeError('invalid game identity or receipt chronology')
        if d.get('protocol')!='R119-LIT-NO': raise RuntimeError('wrong protocol')
        for tk in d['bad_tickers']: invalid.add(tk)
        for row in d['quotes']:
            tk=row['ticker']; identity=(game,row['kalshi_event'],row['market'],row['player'],row['line'],row['start_utc'])
            if tk in identities and identities[tk]!=identity: invalid.add(tk)
            identities[tk]=identity
            fetched=c.parse(row['fetched_at'])
            if not c.REGISTERED <= fetched <= observed or fetched >= start or str(row['event_id'])!=game or c.parse(row['start_utc'])!=start or row['league']!='nfl' or row['market'] not in c.MARKETS:
                raise RuntimeError('invalid quote receipt')
            key=(tk,fetched); signature=tuple(row.get(k) for k in c.FIELDS)
            if key in observations and observations[key]!=signature: invalid.add(tk)
            observations[key]=signature
        receipts[game].append((observed,d))
    if set(receipts)!=set(games): raise RuntimeError('missing games or extra receipts; coverage incomplete')
    if invalid: raise RuntimeError('conflicting ticker identities or ambiguous quotes require audit')
    unique={}
    for game in sorted(games):
        captures=sorted(receipts[game],key=lambda x:x[0]); last=captures[-1][1]
        if not last['quotes']: raise RuntimeError('empty final game receipt: coverage incomplete')
        for row in last['quotes']:
            if row['ticker'] in unique: raise RuntimeError('duplicate ticker')
            if c.eligible(row,games[game]): unique[row['ticker']]=(game,games[game],row)
    return unique, hashlib.sha256(raw).hexdigest(), len(games)

def stats(legs, rng):
    n=len(legs)
    if not n: return {'n':0,'games':0,'hits':0,'p_two_sided':1.0,'roi':None,'ci90':None,'lcb90':None,'statistical_lead':False}
    y=np.array([x['hit'] for x in legs],float); ask=np.array([x['ask'] for x in legs]); mid=np.array([x['mid_no'] for x in legs]); cost=ask+.07*ask*(1-ask)
    # Single contract fee rounding sensitivity; production fees must still be verified.
    rounded=ask+np.ceil((.07*ask*(1-ask))*100-1e-12)/100
    d=y-cost; groups=collections.defaultdict(list)
    for i,x in enumerate(legs): groups[x['game']].append(i)
    g=len(groups); mean=float(d.mean()); ci=lcb=roi_ci=None; p=1.
    if g>=10:
        sums=np.array([sum(d[idx]) for idx in groups.values()]); sizes=np.array([len(idx) for idx in groups.values()])
        draws=rng.integers(0,g,size=(10000,g)); total=sums[draws].sum(axis=1); count=sizes[draws].sum(axis=1); bs=total/count
        ci=[float(x) for x in np.quantile(bs,[.05,.95])]; lcb=float(np.quantile(bs,.10))
        cost_sums=np.array([sum(cost[idx]) for idx in groups.values()]); roi_bs=total/cost_sums[draws].sum(axis=1)
        roi_ci=[float(x) for x in np.quantile(roi_bs,[.05,.95])]
        p=min(1.,float((1+np.count_nonzero(np.abs(bs-mean)>=abs(mean)))/10001))
    def ll(pv):
        pv=np.clip(pv,1e-9,1-1e-9); return float(np.mean(-y*np.log(pv)-(1-y)*np.log(1-pv)))
    sundays=len({x['start'].astimezone(PT).date().isoformat() for x in legs if x['start'].astimezone(PT).weekday()==6})
    return {'n':n,'games':g,'sunday_slates':sundays,'hits':int(y.sum()),'mean_ask':float(ask.mean()),'hit_minus_ask':float(np.mean(y-ask)),'hit_minus_mid_no':float(np.mean(y-mid)), 'hit_minus_cost':mean,'roi':float((y.sum()-cost.sum())/cost.sum()),'rounded_fee_roi':float((y.sum()-rounded.sum())/rounded.sum()),'ask_log_loss':ll(ask),'mid_no_log_loss':ll(mid),'ask_brier':float(np.mean((y-ask)**2)),'mid_no_brier':float(np.mean((y-mid)**2)),'ci90':ci,'roi_ci90':roi_ci,'lcb90':lcb,'p_two_sided':p,'statistical_lead':False}

def grade(schedule, receipt_dir, now=None, fetch=fetch_event):
    now=now or dt.datetime.now(c.UTC); gated(now) # must precede every data read
    selected, schedule_hash, games=records(schedule,receipt_dir)
    events={}
    for _,(_,_,row) in selected.items():
        if row['kalshi_event'] not in events: events[row['kalshi_event']]=fetch(row['kalshi_event'])
    legs=[]; unresolved=[]
    for tk,(game,start,row) in selected.items():
        status,result=events[row['kalshi_event']].get(tk,(None,None))
        if status not in ('settled','finalized') or result not in ('yes','no'):
            unresolved.append(tk); continue
        ask=float(row['no_ask']); yes=float(row['yes_ask'])
        legs.append({'game':game,'start':start,'market':row['market'],'ask':ask,'mid_no':1-(yes+1-ask)/2,'hit':int(result=='no')})
    if unresolved: raise RuntimeError('unresolved settlements; no aggregates: '+str(len(unresolved)))
    rng=np.random.default_rng(1192026); cells=[]
    for market in sorted(c.MARKETS):
        for lo,hi in BANDS:
            s=stats([x for x in legs if x['market']==market and lo<=x['ask']<hi],rng)
            s.update(market=market,band=[lo,hi]); cells.append(s)
    order=sorted(range(16),key=lambda i:cells[i]['p_two_sided']); running=1.
    for rank in range(16,0,-1):
        i=order[rank-1]; running=min(running,cells[i]['p_two_sided']*16/rank); cells[i]['q_bh']=running
    for s in cells:
        s['statistical_lead']=bool(s['n']>=200 and s.get('sunday_slates',0)>=3 and s['roi'] is not None and s['roi']>0 and s['lcb90'] is not None and s['lcb90']>0 and s['q_bh']<=.10)
    return {'status':'COMPLETE_PENDING_INDEPENDENT_AUDIT','grade_at':now.isoformat(),'schedule_sha256':schedule_hash,'schedule_games':games,'cells':cells,'promotion':False}

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--schedule',required=True); ap.add_argument('--receipts',default=str(c.HERE/'receipts')); a=ap.parse_args()
    print(json.dumps(grade(a.schedule,a.receipts),sort_keys=True,indent=2))
