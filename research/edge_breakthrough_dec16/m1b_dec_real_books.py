"""Mission 1/4 secondary forward check on REAL Kalshi quotes (zero refit):
(a) NCAAB ncaab_legs (real YES ask ya / NO ask na => bids): taker vs maker by family/side/band, with cal model filter (cal_iso, frozen NOV-trained).
(b) fs_parlay_forward_legs (real Kalshi asks, Oct 13-Dec 16): structural NO, Exp231 veto, KL vs cents ranking using f_p_model, taker only (no bids)."""
import pandas as pd, numpy as np, os, sys, json
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); from common import *
n=pd.read_parquet('/workspace/master-betting/research/freebuff_runs/ncaab_legs.parquet')
n=n[n.a_ok.fillna(True)].copy()
# side price: a = ask of side bought; bid of side = 1 - ask of opposite side
n['bid']=np.where(n.side=='YES',1-n.na,1-n.ya); n['hit']=n.y
n=n[(n.a>0.02)&(n.a<0.98)&(n.bid>0.01)&(n.a-n.bid<=0.10)]
n['band']=pd.cut(n.a,[0,.2,.4,.6,.8,.9,1]).astype(str)
res=[]
for (sp,fam,side,band),g in n.groupby(['split','family','side','band']):
    if len(g)<80: continue
    for liq,pr,rate in (('taker',g.a,0.07),('maker',g.bid,0.0)):
        for kas in ((0,) if liq=='taker' else (0,.25)):
            w=np.where(g.hit==1,1-kas,1.0)
            m,lo,hi,p=cluster_ci(roi_rows(pr,g.hit,rate),g.game_id,weights=w,B=500)
            res.append(dict(split=sp,family=fam,side=side,band=band,liq=liq,adverse=kas,n=len(g),games=g.game_id.nunique(),hit=g.hit.mean(),price=float(pr.mean()),roi=m,lo=lo,hi=hi,p=p))
R=pd.DataFrame(res); R.to_csv(H+'/m1b_ncaab_maker_taker.csv',index=False)
pd.set_option('display.width',250)
# consistency: cells positive (lo>0) in BOTH NOV and FWD for maker
mk=R[(R.liq=='maker')&(R.adverse==0)].pivot_table(index=['family','side','band'],columns='split',values=['roi','lo','n'])
print("NCAAB maker@bid (fill 100%) cells by split:"); print(mk.round(3).to_string())
tk=R[(R.liq=='taker')].pivot_table(index=['family','side','band'],columns='split',values=['roi','lo'])
print("NCAAB taker:"); print(tk.round(3).to_string())
# model-filtered maker: cal_iso - bid > 0.02 (cal_iso trained on pre-NOV data per n_train), test NOV and FWD separately
for sp in ('NOV','FWD'):
    g=n[(n.split==sp)&((n.cal_iso-n.bid)>0.02)]
    for kas in (0,.25):
        w=np.where(g.hit==1,1-kas,1.0); m,lo,hi,p=cluster_ci(roi_rows(g.bid,g.hit,0.0),g.game_id,weights=w,B=500)
        print('model-filtered maker',sp,'AS',kas,len(g),round(m,4),round(lo,4),round(hi,4))
    g2=n[(n.split==sp)&((n.cal_iso-n.a-fee(n.a))>0.0)]
    m,lo,hi,p=cluster_ci(roi_rows(g2.a,g2.hit,0.07),g2.game_id,B=500); print('model-filtered taker',sp,len(g2),round(m,4),round(lo,4),round(hi,4))
    g.assign(outcome=g.hit,p_market=g.bid,p_model=g.cal_iso,gid=g.game_id,fee_type='maker')[['outcome','date','gid','p_market','p_model','fee_type']].to_csv(H+f'/preds_m1b_ncaab_maker_modelfilter_{sp}.csv',index=False)
# (b) props forward
f=pd.read_parquet('/workspace/master-betting/research/freebuff_runs/fs_parlay_forward_legs.parquet')
f=f[(f.ask>0.02)&(f.ask<0.98)&f.f_p_model.notna()].copy()
f['edge']=f.f_p_model-f.ask-fee(f.ask)
pm=f.f_p_model.clip(1e-4,1-1e-4); pr=f.ask.clip(1e-4,1-1e-4)
f['kl']=pm*np.log(pm/pr)+(1-pm)*np.log((1-pm)/(1-pr))
f['veto']=((f.f_p_model>=0.8)&(f.ask<0.8))|((f.f_p_model-f.ask)>=0.03)
out=[]
def ev(name,g):
    if len(g)<50: return
    m,lo,hi,p=cluster_ci(roi_rows(g.ask,g.hit,0.07),g.gid,B=500)
    out.append(dict(strategy=name,n=len(g),games=g.gid.nunique(),dates=g.date.nunique(),hit=g.hit.mean(),ask=g.ask.mean(),model=g.f_p_model.mean(),roi=m,lo=lo,hi=hi,p=p))
    g.assign(outcome=g.hit,p_market=g.ask,p_model=g.f_p_model)[['outcome','date','gid','p_market','p_model','sport','market','side']].to_csv(H+f'/preds_m1b_fwd_{name}.csv',index=False)
for sp in ('NBA','NHL','NCAAB'):
    s=f[f.sport==sp]
    ev(f'{sp}_all_NO',s[s.side=='NO']); ev(f'{sp}_all_YES',s[s.side=='YES'])
    ev(f'{sp}_edge_pos',s[s.edge>0]); ev(f'{sp}_edge_pos_veto',s[(s.edge>0)&~s.veto])
    pos=s[s.edge>0]
    if len(pos)>200:
        ev(f'{sp}_top10_KL',pos[pos.kl>=pos.kl.quantile(.9)]); ev(f'{sp}_top10_cents',pos[pos.edge>=pos.edge.quantile(.9)])
    ev(f'{sp}_NO_edge_pos_veto',s[(s.side=='NO')&(s.edge>0)&~s.veto])
O=pd.DataFrame(out); O.to_csv(H+'/m1b_fwd_props.csv',index=False); print(O.round(4).to_string(index=False))
