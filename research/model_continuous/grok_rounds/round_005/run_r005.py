#!/usr/bin/env python3
"""Grok round 005: DK close over rate on r003 tracker games vs board vs Nov baseline. Read-only."""
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
PT=ZoneInfo('America/Los_Angeles'); M='/workspace/master-betting/'
g=pd.read_parquet(M+'data/cbb/games.parquet'); g=g[(g.season==2027)&g.final&g.home_score.notna()&g.away_score.notna()].copy()
g['date']=g.start_utc.dt.tz_convert(PT).dt.strftime('%Y-%m-%d'); g['tot']=g.home_score+g.away_score
c=pd.read_parquet(M+'data/cbb/closing_lines.parquet'); c=c[(c.season==2027)&c.total.notna()].sort_values('priority').drop_duplicates('game_id')[['game_id','total']]
d=g.merge(c,on='game_id'); d=d[d.tot!=d.total].copy(); d['over']=(d.tot>d.total).astype(int); d['diff']=d.tot-d.total
lo=datetime(2026,12,3,tzinfo=PT); hi=datetime(2026,12,10,tzinfo=PT); legs={}
for ln in open(M+'research/forward_tracker/log.jsonl'):
    if '"ncaab"' not in ln or '"total"' not in ln: continue
    try: r=json.loads(ln); tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
    except Exception: continue
    if r.get('sport')!='ncaab' or r.get('market')!='total' or not(lo<=tip<hi) or la>=tip: continue
    k=r['leg']
    if k not in legs or r['logged_at']>=legs[k]['logged_at']: legs[k]=r
rows=[]
for r in legs.values():
    if r.get('ask') is None or r.get('bid') is None: continue
    if not(.75<=r['ask']<=.97 and r['bid']>0 and r['ask']-r['bid']<=.05+1e-9): continue
    lead=(datetime.fromisoformat(r['tip'])-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append((int(r['game_id']),lead))
L=pd.DataFrame(rows,columns=['gid','lead']); print('tracker legs lead h quantiles',L.lead.quantile([0,.5,.9,1]).round(2).tolist())
tg=set(L[L.lead<=3].gid); print('tracker primary games',len(tg))
wk=d[(d.date>='2026-12-03')&(d.date<='2026-12-09')]; base=d[d.date<'2026-12-03']; tr=wk[wk.game_id.isin(tg)]
def boot(s,col):
    dates=s.date.unique(); idx={k:v for k,v in s.groupby('date').indices.items()}; rng=np.random.default_rng(20261210); v=[]
    for _ in range(5000):
        z=np.concatenate([idx[dates[i]] for i in rng.integers(0,len(dates),len(dates))]); v.append(s[col].values[z].mean())
    return [round(float(np.percentile(v,2.5)),4),round(float(np.percentile(v,97.5)),4)]
out={}
for nm,s in [('Q1_tracker_dec3_9',tr),('Q2_board_dec3_9',wk),('Q3_board_pre_dec3',base)]:
    out[nm]=dict(n_games=len(s),dates=int(s.date.nunique()),over_rate=round(float(s.over.mean()),4),over_ci=boot(s,'over'),mean_tot_minus_close=round(float(s['diff'].mean()),2),diff_ci=boot(s,'diff'))
out['Q5_by_date']={k:dict(n=len(v),over=round(float(v.over.mean()),3),diff=round(float(v['diff'].mean()),2)) for k,v in wk.groupby('date')}
out['Q1_by_date']={k:dict(n=len(v),over=round(float(v.over.mean()),3)) for k,v in tr.groupby('date')}
out['tracker_games_missing_close_or_final']=len(tg-set(tr.game_id))
q1=out['Q1_tracker_dec3_9']['over_rate']; q2=out['Q2_board_dec3_9']['over_rate']
out['verdict']='OUTCOME-DRIVEN' if (q1<=.45 and q2<.48) else ('KALSHI-SPECIFIC' if q1>=.48 else 'MIXED')
json.dump(out,open(M+'research/model_continuous/grok_rounds/round_005/results.json','w'),indent=1); print(json.dumps(out,indent=1))
