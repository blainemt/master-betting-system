"""Descriptive follow-ups (not in BH family unless noted): game-line NO on 80-97c YES rungs pooled; exploratory maker/mid view."""
import pandas as pd, numpy as np, json
exec(open('tests.py').read().split('# ---------- data')[0])
b=pd.read_parquet('b_bets.parquet'); b['game']=b.eid.astype(str)
out={}
g=b[b.kind.isin(['spread','total'])&(b.yes_ask>=.80)&(b.yes_ask<=.97)]
for s in ['yes','no']:
    for sp in [['disc'],['val','hold'],['disc','val','hold']]:
        out[f'gameline_yes80-97|{s}|{"+".join(sp)}']=cstats(g[(g.side==s)&g.split.isin(sp)],boot=True)
# exploratory: hit vs mid (what a maker fill AT MID would earn before adverse selection), pooled by side/kind, OOS only
b['mid_side']=np.where(b.side=='yes',(b.yes_bid+b.yes_ask)/2,1-(b.yes_bid+b.yes_ask)/2)
for kd in ['prop','spread','total']:
    for s in ['yes','no']:
        d=b[(b.kind==kd)&(b.side==s)&b.split.isin(['val','hold'])]
        out[f'explor_mid|{kd}|{s}|OOS']=dict(n=len(d),games=d.game.nunique(),hit=round(d.y.mean(),4),mid=round(d.mid_side.mean(),4),ask=round(d.ask.mean(),4))
json.dump(out,open('followups.json','w'),indent=1); print(json.dumps(out,indent=1))
