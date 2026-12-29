"""Used (placed) NCAAB legs, Dec 3-8: accept_fill events in data/real_kalshi_combos.jsonl. Graded by Kalshi result cache when present, else ESPN final."""
import json,re,collections,sys,numpy as np,pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo
from scipy.stats import norm
R0='/workspace/master-betting/'; PT=ZoneInfo('America/Los_Angeles')
fin=json.load(open('espn_finals.json'))
fl=collections.defaultdict(list)
for l in open(R0+'research/cbb_track_2026-11-30/shadow/forecasts.jsonl'):
    r=json.loads(l); fl[str(r['game_id'])].append(r)
def gt(mean,sd,line,no_ties=False):
    b=np.floor(line)+.5; p=norm.sf((b-mean)/sd)
    if no_ties:
        z=norm.cdf((.5-mean)/sd)-norm.cdf((-.5-mean)/sd); p=(p-z*(b<0))/(1-z)
    return float(np.clip(p,1e-6,1-1e-6))
res={}
for k,v in json.load(open(R0+'research/calibration/market_results_cache.json')).items(): res[k]=v['result']
for l in open(R0+'research/forward_tracker/results.jsonl'):
    r=json.loads(l); res[r['ticker']]=r['result']
settle={}
rows=[json.loads(l) for l in open(R0+'data/real_kalshi_combos.jsonl')]
for r in rows:
    if r.get('event')=='settlement': settle[r.get('ticker')]=r
out=[]; seen=set()
for r in rows:
    if not str(r.get('event','')).startswith('accept_fill'): continue
    tk=r.get('ticker'); tag=r.get('tag')
    legs=[l for l in r.get('legs',[]) if isinstance(l,dict) and str(l.get('ticker','')).startswith('KXNCAAMB')]
    if not legs: continue
    for l in legs:
        gid=str(l['game']); tip=datetime.fromisoformat(l['tip']); d=tip.astimezone(PT).strftime('%Y-%m-%d')
        if not('2026-12-03'<=d<='2026-12-08'): continue
        mk=l['market'].replace('KXNCAAMB',''); side=l.get('side','yes')
        g=fin.get(gid); done=bool(g and g['completed'] and g['hs'] is not None)
        # forecast nearest before placement time
        F=[f for f in fl.get(gid,[]) if f['observed_at']<=(r.get('ts_pt') and datetime.fromisoformat(r['ts_pt']).astimezone().astimezone(ZoneInfo('UTC')).isoformat() or '9')]
        f=F[-1] if F else (fl[gid][-1] if fl.get(gid) else None)
        y=None; X=float(l['line']) if str(l.get('line','')).replace('.','',1).isdigit() else None
        resk=res.get(l['ticker'])
        yy=None
        if done:
            tot=g['hs']+g['as_']; mar=g['hs']-g['as_']
            if mk=='TOTAL': yy=int(tot>X)
            elif mk in('SPREAD','ML') and f is not None:
                pm=l.get('model_p'); 
                if side=='no': pm=1-pm if pm is not None else None
                # yes-side model p
                pyes=l['model_p'] if side=='yes' else 1-l['model_p']
                cand=[]
                for d_ in(1,-1):
                    pp=gt(d_*f['mean_margin'],f['sd_margin'],(X if mk=='SPREAD' else -0.5),True)
                    cand.append((abs(pp-pyes),d_))
                dd=min(cand)[1]; yy=int(dd*mar>(X if mk=='SPREAD' else 0))
        if resk in('yes','no'): y_k=int((resk=='yes')==(side=='yes')); 
        else: y_k=None
        ys=None if yy is None else (yy if side=='yes' else 1-yy)
        out.append(dict(ticket=tk,tag=tag,date=d,game=gid,ticker=l['ticker'],mkt=mk,side=side,strike=X,ask=l.get('ask'),p_adj=l.get('p_adj'),cal_p=l.get('cal_p'),cal_use=l.get('cal_use'),model_p=l.get('model_p'),
          y_final=ys,y_kalshi=y_k,done=done,teams=l.get('team'),tip=l['tip'],mean_total=f and f['mean_total'],sd_total=f and f['sd_total'],mean_margin=f and f['mean_margin'],sd_margin=f and f['sd_margin'],ask_at_place=l.get('ask_at_place'),fill_ts=r.get('ts_pt')))
U=pd.DataFrame(out); U['y']=U.y_kalshi.where(U.y_kalshi.notna(),U.y_final)
print(len(U),U.ticket.nunique(),U.date.value_counts().sort_index().to_dict())
print('final-vs-kalshi agree',((U.y_kalshi==U.y_final)|U.y_kalshi.isna()|U.y_final.isna()).mean(),'n both',(U.y_kalshi.notna()&U.y_final.notna()).sum())
print('graded',U.y.notna().sum(),'by mkt',U.groupby(['mkt','side']).y.agg(['size','count','mean']).to_string())
U.to_csv('panel_used_raw.csv',index=False)
