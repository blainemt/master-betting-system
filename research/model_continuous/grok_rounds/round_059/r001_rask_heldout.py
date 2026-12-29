"""Round 001 frozen R_ask (and R_model, R_gap) single tickets on held-out rows; selection code verbatim from round_001/run_r001_amended.py. Descriptive only."""
import json, numpy as np, pandas as pd
df=pd.read_csv('../heldout_2026-12-10_2026-12-15/rows.csv'); df=df[(df.ask>=.80)&(df.ask<=.95)].dropna(subset=['p','ask','y']).copy(); df['game']=df['game'].astype(str)
out={}
for K in (12,16):
    for dt in sorted(df.date.unique()):
        g=df[df.date==dt]
        if g.game.nunique()<K: out[f'{K}|{dt}']='skipped (games<K)'; continue
        g=g.assign(gap=g.p-g.ask); rec={}
        for rule,col,filt in (('R_ask','ask',None),('R_model','p',None),('R_gap','gap','gap>0')):
            gg=g.query(filt) if filt else g
            if gg.game.nunique()<K: rec[rule]=None; continue
            best=gg.sort_values([col,'ticker'],ascending=[False,True]).groupby('game',as_index=False).head(1)
            t=best.sort_values([col,'ticker'],ascending=[False,True]).head(K)
            rec[rule]=dict(misses=int((1-t.y).sum()),exp_miss_ask=round(float((1-t.ask).sum()),3),prod_ask=round(float(t.ask.prod()),4),all_hit=int(t.y.min()==1))
        out[f'{K}|{dt}']=rec
json.dump(out,open('r001_rask_heldout.json','w'),indent=1)
for k,v in out.items(): print(k,v)
