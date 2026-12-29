#!/usr/bin/env python3
"""Sweep 18 / H21 scorer. Prereg: prereg_2026-12-09_sweep18_H21_ncaab_book_gap.md. Read-only inputs."""
import sys, json, math, random, os, collections, urllib.request
import datetime as dt
ROOT='/workspace/master-betting'; OUT=ROOT+'/research/market_scout'
sys.path[:0]=[ROOT+'/research/cbb', ROOT]
import pandas as pd, numpy as np
from scipy.optimize import brentq
from model import gt_probability
import score_kalshi as SK
D0,D1=(sys.argv[1],sys.argv[2]) if len(sys.argv)>2 else ('2026-12-03','2026-12-08')
# --- sigmas from 2025+2026 seasons, DK close vs finals (no Kalshi involved)
cab=pd.read_parquet(ROOT+'/data/cbb/closing_all_books.parquet')
dk=cab[(cab.book=='DraftKings')].drop_duplicates('game_id',keep='last')
g=pd.read_parquet(ROOT+'/data/cbb/games.parquet')
h=g[g.season.isin([2025,2026])&g.final].merge(dk,on='game_id',suffixes=('','_b'))
sig_t=float(((h.home_score+h.away_score)-h.total).dropna().std())
sig_m=float(((h.home_score-h.away_score)+h.home_spread).dropna().std())
nsig=len(h)
# --- legs
def P(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
last={}
for l in open(ROOT+'/research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='ncaab' or r.get('market') not in ('spread','total'): continue
    try: tip=P(r['tip']); la=P(r['logged_at']); a=float(r['ask'])
    except: continue
    if not (D0<=r['tip'][:10]<=D1) or la>=tip or not (0<a<1): continue
    k=(r['ticker'],r['side'])
    if k not in last or la>last[k][0]: last[k]=(la,a,r['market'],r['tip'])
res={}
for f in (ROOT+'/research/forward_tracker/results.jsonl',OUT+'/sweep17_settlements.jsonl'):
    for l in open(f):
        try: x=json.loads(l); res[x['ticker']]=x.get('result')
        except: pass
tick=sorted({t for t,_ in last}); meta={}
for i in range(0,len(tick),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(tick[i:i+100])
    for m in json.load(urllib.request.urlopen(u,timeout=30)).get('markets',[]):
        meta[m['ticker']]=m
        if res.get(m['ticker']) not in ('yes','no'): res[m['ticker']]=m.get('result')
# --- per-event game rows
g27=g[g.season==2027].merge(dk[['game_id','home_spread','home_spread_odds','away_spread_odds','total','over_odds','under_odds']],on='game_id',how='left')
def imp(o): return 100/(o+100) if o>0 else -o/(-o+100)
byev=collections.defaultdict(list)
for t in tick:
    if t in meta: byev[meta[t]['event_ticker']].append(meta[t])
gamerow={}; drop=collections.Counter()
for ev,ms in byev.items():
    try: gm=SK.resolve_game(ev,ms,g27)
    except Exception as e: drop['unmapped_event']+=1; continue
    if pd.isna(gm.total) or pd.isna(gm.home_spread) or pd.isna(gm.over_odds) or pd.isna(gm.home_spread_odds): drop['no_dk_line']+=1; continue
    po=imp(gm.over_odds)/(imp(gm.over_odds)+imp(gm.under_odds))
    ph=imp(gm.home_spread_odds)/(imp(gm.home_spread_odds)+imp(gm.away_spread_odds))
    mt=brentq(lambda m: gt_probability(m,sig_t,gm.total)-po, 0, 400)
    mm=brentq(lambda m: gt_probability(m,sig_m,-gm.home_spread,True)-ph, -150, 150)
    gm=gm.copy(); gm['mean_total']=mt; gm['sd_total']=sig_t; gm['mean_margin']=mm; gm['sd_margin']=sig_m
    gamerow[ev]=gm
fee=lambda p: math.ceil(0.07*p*(1-p)*10000-1e-9)/10000
rows=[]
for (t,s),(la,a,mk,tip) in last.items():
    m=meta.get(t)
    if not m: drop['no_meta']+=1; continue
    gm=gamerow.get(m['event_ticker'])
    if gm is None: drop['leg_no_game']+=1; continue
    if res.get(t) not in ('yes','no'): drop['unsettled']+=1; continue
    try: py,_=SK.contract_probability(m,gm)
    except Exception as e: drop['unparsed']+=1; continue
    pb=py if s=='yes' else 1-py
    win=1.0 if res[t]==s else 0.0
    rows.append(dict(g=m['event_ticker'].split('-')[1],mk=mk,side=s,ask=a,pb=float(pb),gap=float(pb)-a-fee(a),win=win,pnl=win-a-fee(a),cost=a+fee(a),half='A' if tip[:10]<='2026-12-05' else 'B'))
def boot(rs,fn):
    G=collections.defaultdict(list)
    for r in rs: G[r['g']].append(r)
    ks=list(G); rnd=random.Random(20261209); bs=[]
    for _ in range(2000):
        smp=[r for k in (rnd.choice(ks) for _ in ks) for r in G[k]]
        bs.append(fn(smp))
    bs.sort(); return [round(bs[49],4),round(bs[1949],4)], len(G)
roi=lambda rs: sum(r['pnl'] for r in rs)/sum(r['cost'] for r in rs)
def stat(rs):
    if len(rs)<5: return {'n':len(rs)}
    ci,ng=boot(rs,roi)
    o=dict(n=len(rs),games=ng,hit=round(np.mean([r['win'] for r in rs]),4),ask=round(np.mean([r['ask'] for r in rs]),4),pbook=round(np.mean([r['pb'] for r in rs]),4),roi=round(roi(rs),4),ci=ci)
    for hh in 'AB':
        x=[r for r in rs if r['half']==hh]
        if x: o['roi_half_'+hh]=round(roi(x),4)
    return o
bri=lambda rs: float(np.mean([(r['pb']-r['win'])**2-(r['ask']-r['win'])**2 for r in rs]))
B=[(0.5,0.75),(0.75,0.9),(0.9,0.95),(0.95,0.995)]
out=dict(window=[D0,D1],sigma_total=round(sig_t,3),sigma_margin=round(sig_m,3),sigma_games=nsig,legs=len(last),scored=len(rows),dropped=dict(drop),
 H21a_gap_ge_003=stat([r for r in rows if r['gap']>=0.03]),
 desc_gap_le_m003=stat([r for r in rows if r['gap']<=-0.03]),
 H21b_brier_book_minus_ask={'mean':round(bri(rows),5),'ci':boot(rows,bri)[0]},H21c={})
for mk in ('spread','total'):
    for s in ('yes','no'):
        for lo,hi in B:
            x=[r for r in rows if r['mk']==mk and r['side']==s and lo<=r['ask']<hi]
            if len(x)>=20:
                out['H21c'][f'{mk}|{s}|{lo}-{hi}']=dict(n=len(x),ask_minus_pbook=round(float(np.mean([r['ask']-r['pb'] for r in x])),4),hit=round(float(np.mean([r['win'] for r in x])),4),ask=round(float(np.mean([r['ask'] for r in x])),4))
json.dump(out,open(OUT+f'/sweep18_H21_results_{D0}_{D1}.json','w'),indent=1)
print(json.dumps(out,indent=1))
