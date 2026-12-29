import numpy as np, pandas as pd, importlib.util, json
from pathlib import Path
spec=importlib.util.spec_from_file_location("mfs","/workspace/master-betting/research/freebuff_runs/maker_fill_simulator.py")
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
E=pd.read_parquet('panel_entries.parquet')
E['fold']=np.where(E.slate_et<='2026-12-10','F1',np.where(E.slate_et<='2026-12-17','F2','F3'))
fee=lambda p: m.kalshi_fee_ceil(p,m.FEE_MAKER_RATE)
E['fill_B']=(E.fut_min_ask<=E.bid+1e-9)
E['fill_C']=(E.fut_min_ask<=E.bid-0.01+1e-9)
E['cand']=E.model_p.notna() & ((E.model_p-E.mid)>=0.05)
E['pnlB']=(E.hit-E.bid-fee(E.bid))*E.fill_B
E['pnlAll_mid']=E.hit-E.mid-fee(E.mid)
E['pnlAll_bid']=E.hit-E.bid-fee(E.bid)
rows=[]
for (s,mk),g in E.groupby(['sport','market_type']):
    if g.model_p.notna().sum()<100: continue
    gp=g[g.model_p.notna()]
    rows.append(dict(seg=f"{s}|{mk}",n=len(gp),
        brier_model=float(((gp.model_p-gp.hit)**2).mean()),
        brier_mid=float(((gp.mid-gp.hit)**2).mean()),
        brier_close=float(((gp.ask_close-gp.hit)**2).mean()),
        mean_model_minus_mid=float((gp.model_p-gp.mid).mean()),
        ev_all_at_mid_c=float(100*gp.pnlAll_mid.mean()),
        ev_all_at_bid_c=float(100*gp.pnlAll_bid.mean()),
        ev_nofill_signal_c=float(100*(gp.hit-gp.mid-fee(gp.mid))[gp.model_p-gp.mid>=0.05].mean()),
        n_cand=int((gp.model_p-gp.mid>=0.05).sum())))
df=pd.DataFrame(rows)
pd.set_option('display.width',250)
print(df.round(4).to_string())
# per-fold candidate fills EV (absolute, B fills, net maker fee)
out=[]
c=E[E.cand & E.fill_B]
for (s,mk,f),g in c.groupby(['sport','market_type','fold']):
    out.append((s,mk,f,len(g),round(100*g.pnlB.sum()/len(g),2) if len(g) else None, round(float(100*g.hit.mean()),1), round(float(100*(g.L if False else g.bid).mean()),1)))
print(pd.DataFrame(out,columns=['sport','mk','fold','n','evB_c','hit_pct','bid_c']).to_string())
