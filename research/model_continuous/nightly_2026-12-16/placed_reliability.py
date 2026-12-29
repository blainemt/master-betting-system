#!/usr/bin/env python3
"""Placed-leg reliability (data/real_kalshi_combos.jsonl latest leg_grades per combo), deduped by market_ticker+side.
Cells: NBA/NHL game lines (spread, total, team total), NBA p>=.95 (all markets), NFL p in [.80,.90), CFB all. p = p_cal if present else model_p.
Also expanding-window walk-forward shrink q=ask+w(p-ask) by date (>=3 training dates). Selected/exposed legs; diagnostic only."""
import json,re,datetime as dt,numpy as np,pandas as pd
R='/workspace/master-betting';latest={}
for l in open(R+'/data/real_kalshi_combos.jsonl'):
    try:z=json.loads(l)
    except ValueError:continue
    if z.get('row_type')=='leg_grades':latest[z['ticker']]=z
M={'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12};rows={}
for z in latest.values():
    for a in z.get('legs',[]):
        t=a.get('market_ticker','');s=a.get('side');o=a.get('outcome')
        p=a.get('p_cal') if a.get('p_cal') is not None else a.get('model_p');ask=a.get('side_ask')
        if o not in('hit','miss') or p is None or ask is None or not(0<ask<1):continue
        m=re.search(r'-(\d\d)([A-Z]{3})(\d\d)',t)
        if not m:continue
        d=dt.date(2000+int(m.group(1)),M[m.group(2)],int(m.group(3))).isoformat()
        rows[(t,s)]=dict(ticker=t,side=s,series=t.split('-')[0],date=d,game=t.split('-')[1],p=float(p),ask=float(ask),y=int(o=='hit'))
D=pd.DataFrame(rows.values())
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(d,col):
    t=d.groupby('game')[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy()
    if len(n)<5:return [round(float(s.sum()/n.sum()),4),None]
    i=np.random.default_rng(20261216).integers(0,len(n),(10000,len(n)));b=s[i].sum(1)/n[i].sum(1);return [round(float(s.sum()/n.sum()),4),np.quantile(b,[.025,.975]).round(4).tolist()]
cells={'nba_spread':D.series=='KXNBASPREAD','nba_total':D.series=='KXNBATOTAL','nba_teamtotal':D.series=='KXNBATEAMTOTAL','nhl_spread':D.series=='KXNHLSPREAD','nhl_total':D.series=='KXNHLTOTAL',
 'nba_all_p>=.95':D.series.str.startswith('KXNBA')&(D.p>=.95),'nfl_all_p[.80,.90)':D.series.str.startswith('KXNFL')&(D.p>=.80)&(D.p<.90),'cfb_all':D.series.str.startswith('KXNCAAF')}
out={}
for k,sel in cells.items():
    z=D[sel].copy()
    if not len(z):out[k]={'n':0};continue
    z['hp']=z.y-z.p;z['ha']=z.y-z.ask;z['bd']=(z.p-z.y)**2-(z.ask-z.y)**2
    dates=sorted(z.date.unique());sc=[];W={}
    for i,d in enumerate(dates):
        tr=z[z.date<d]
        if tr.date.nunique()<3:continue
        ws=np.linspace(0,1,101);w=float(ws[int(np.argmin([ll(tr.y,tr.ask+w*(tr.p-tr.ask)).mean() for w in ws]))]);W[d]=w
        s=z[z.date==d].copy();s['q']=s.ask+w*(s.p-s.ask);sc.append(s)
    wf=None
    if sc:
        S=pd.concat(sc);S['bq']=(S.q-S.y)**2-(S.ask-S.y)**2;S['bqp']=(S.q-S.y)**2-(S.p-S.y)**2
        wf=dict(n=len(S),games=int(S.game.nunique()),dates=int(S.date.nunique()),last_w=list(W.values())[-1],brier_q_minus_ask=boot(S,'bq'),brier_q_minus_p=boot(S,'bqp'))
    out[k]=dict(n=len(z),games=int(z.game.nunique()),dates=f'{dates[0]}..{dates[-1]} ({len(dates)})',hit=round(z.y.mean(),4),mean_p=round(z.p.mean(),4),mean_ask=round(z.ask.mean(),4),hit_minus_p=boot(z,'hp'),hit_minus_ask=boot(z,'ha'),brier_p_minus_ask=boot(z,'bd'),walk_forward_shrink=wf)
json.dump(out,open('placed_reliability.json','w'),indent=1);[print(k,v) for k,v in out.items()]
