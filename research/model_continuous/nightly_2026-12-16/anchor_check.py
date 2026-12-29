#!/usr/bin/env python3
"""Post-promotion check of the Dec 8 CBB market anchor (research/cbb/market_anchor.py) on forward-tracker CBB spread/total legs.
Last pre-tip snapshot per leg; implied line from all same-slot tracker quotes of that game; production-style p = min(cal_p, anchor p). Read-only."""
import json,sys,collections
import numpy as np,pandas as pd
sys.path.insert(0,'/workspace/master-betting')
from research.cbb.market_anchor import implied_lines,anchored_side_p
R='/workspace/master-betting'
H=pd.read_csv('health_rows_last.csv.gz');H=H[H.sport=='ncaab']
res={(r.ticker,r.side):r.y for r in H.itertuples()}
rows=[]
for l in open(R+'/research/forward_tracker/log.jsonl'):
    if '"ncaab"' not in l:continue
    try:r=json.loads(l)
    except ValueError:continue
    if r.get('src')!='live' or r['logged_at']>=r['tip'] and pd.Timestamp(r['logged_at'])>=pd.Timestamp(r['tip']):continue
    if pd.Timestamp(r['logged_at'])>=pd.Timestamp(r['tip']):continue
    rows.append(r)
D=pd.DataFrame(rows);D['date']=pd.to_datetime(D.tip,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');D=D[D.date.between('2026-12-03','2026-12-15')]
out=[]
for gid,G in D.groupby('game_id'):
    G=G.copy();G['la']=pd.to_datetime(G.logged_at,utc=True)
    # last pre-tip snapshot per leg (same as health_last)
    last=G.sort_values('la').groupby('leg').tail(1)
    away,home=G.teams.iloc[0].split('@',1)
    legs=[]
    for r in last.itertuples():
        b,a=r.bid,r.ask
        if b is None or a is None or not(0<b<=a<1):continue
        yb,ya=(b,a) if r.side=='yes' else (1-a,1-b)
        if r.market=='total':legs.append(dict(game=gid,bet_side='yes',mkt='TOTAL',side='over',X=r.threshold,yes_bid=yb,yes_ask=ya))
        elif r.market in('spread','moneyline'):
            sd='home' if r.team==home else 'away' if r.team==away else None
            if sd is None:continue
            legs.append(dict(game=gid,bet_side='yes',mkt='SPREAD' if r.market=='spread' else 'ML',side=sd,X=r.threshold if r.market=='spread' else None,yes_bid=yb,yes_ask=ya))
    # dedupe pseudo-yes legs by (mkt,X,side)
    seen={};[seen.__setitem__((x['mkt'],x['X'],x['side']),x) for x in legs];L=implied_lines(list(seen.values())).get(str(gid),{})
    for r in last.itertuples():
        if r.market not in('total','spread') or (r.ticker,r.side) not in res:continue
        sd='over' if r.market=='total' else ('home' if r.team==home else 'away' if r.team==away else None)
        if sd is None or r.cal_p!=r.cal_p:continue
        pa=anchored_side_p(r.market.upper(),r.threshold,sd,r.side,L.get('total'),L.get('home_margin'),r.model_p)
        if pa is None:continue
        out.append(dict(date=r.date,game=str(gid),market=r.market,side=r.side,ask=r.ask,bid=r.bid,cal=r.cal_p,anch=min(r.cal_p,pa),y=res[(r.ticker,r.side)]))
O=pd.DataFrame(out);O.to_csv('anchor_rows.csv.gz',index=False,compression='gzip')
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(d,col,unit,seed=20261210):
    t=d.groupby(unit)[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy();v=s.sum()/n.sum()
    if len(n)<5:return [float(v),None]
    i=np.random.default_rng(seed).integers(0,len(n),(10000,len(n)));b=s[i].sum(1)/n[i].sum(1);return [float(v),np.quantile(b,[.025,.975]).round(5).tolist()]
rep={}
for (lab,dsel) in [('dec10_post_promotion',O.date=='2026-12-10'),('dec09_10_post_promotion',O.date>='2026-12-09'),('dec03_08_pre_promotion_exposed',O.date<'2026-12-09')]:
    for m in('spread','total'):
        for filt in ('all','spread<=.10'):
            d=O[dsel&(O.market==m)].copy()
            if filt!='all':d=d[(d.ask-d.bid)<=.10]
            if not len(d):continue
            d['b_anch_ask']=(d.anch-d.y)**2-(d.ask-d.y)**2;d['b_anch_cal']=(d.anch-d.y)**2-(d.cal-d.y)**2;d['l_anch_ask']=ll(d.y,d.anch)-ll(d.y,d.ask);d['l_anch_cal']=ll(d.y,d.anch)-ll(d.y,d.cal)
            rep[f'{lab}|{m}|{filt}']=dict(n=len(d),games=int(d.game.nunique()),hit=round(d.y.mean(),4),mean_anch=round(d.anch.mean(),4),mean_cal=round(d.cal.mean(),4),mean_ask=round(d.ask.mean(),4),lowered_share=round(float((d.anch<d.cal).mean()),4),
              brier_anch_minus_ask=boot(d,'b_anch_ask','game'),brier_anch_minus_cal=boot(d,'b_anch_cal','game'),ll_anch_minus_ask=boot(d,'l_anch_ask','game'),ll_anch_minus_cal=boot(d,'l_anch_cal','game'))
json.dump(rep,open('anchor_check.json','w'),indent=1);[print(k,v) for k,v in rep.items()]
