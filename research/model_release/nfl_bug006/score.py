"""Score A/U/B/C per PREREG.md. Game-clustered bootstrap, 2000 draws, seed 20261203."""
import json,numpy as np,pandas as pd
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=pd.read_pickle(HERE/'work/preds.pkl')
u=pd.read_pickle(HERE/'work/d_unpatched.pkl');pp=pd.read_pickle(HERE/'work/d_patched.pkl')
aff=set(pp.loc[u.snap.values!=pp.snap.values,'player_id'])
names=sorted(set(pp.loc[u.snap.values!=pp.snap.values,'player_display_name']))
P['aff_player']=P.player_id.isin(aff)
MK=['targets6','player_receptions','player_reception_yds','player_pass_yds','player_rush_yds']
games=np.array(sorted(P.game_id.unique()));gi={g:i for i,g in enumerate(games)}
rng=np.random.default_rng(20261203);IDX=rng.integers(0,len(games),(2000,len(games)))
def boot(sub,col='d'):
 """sub has game_id and col; returns mean diff, ci lo/hi, one-sided p(diff>=0), n, n_games."""
 if len(sub)==0:return dict(n=0)
 s=np.zeros(len(games));c=np.zeros(len(games))
 g=sub.groupby('game_id')[col].agg(['sum','count'])
 ids=[gi[x] for x in g.index];s[ids]=g['sum'].values;c[ids]=g['count'].values
 num=s[IDX].sum(1);den=c[IDX].sum(1);ok=den>0;v=num[ok]/den[ok]
 return dict(n=int(len(sub)),games=int(len(g)),diff=float(sub[col].mean()),lo=float(np.quantile(v,.025)),hi=float(np.quantile(v,.975)),p_lt0=float(np.mean(v<0)),p_ge0=float(np.mean(v>=0)))
def pair(H,x,y,metric='loss'):
 """y minus x per row (rows aligned by row_id+market)."""
 a=P[(P.H==H)&(P.model==x)].set_index(['market','row_id']);b=P[(P.H==H)&(P.model==y)].set_index(['market','row_id'])
 assert a.index.equals(b.index)
 d=b[[metric,'game_id','aff_player','feat_differs','p','mean','y','line']].copy();d['d']=b[metric]-a[metric]
 d['dp']=b['p']-a['p'];d['dmean']=b['mean']-a['mean'];d['base_loss']=a[metric];d['mean_x']=a['mean']
 return d.reset_index()
R={}
def full(H,x,y):
 out={}
 for metric in ('loss','count','brier'):
  d=pair(H,x,y,metric);o={'pooled':boot(d)}
  o['by_market']={m:boot(d[d.market==m]) for m in MK}
  if metric=='loss':
   # Holm over 5 markets, one-sided p for diff<0 => p = share of draws >=0
   ps=sorted([(o['by_market'][m]['p_ge0'],m) for m in MK]);k=len(ps);adj={};run=0
   for i,(p,m) in enumerate(ps):run=max(run,min(1,(k-i)*p));adj[m]=run
   for m in MK:o['by_market'][m]['holm_p']=adj[m]
   o['affected_player']=boot(d[d.aff_player]);o['other_players']=boot(d[~d.aff_player])
   o['affected_rows']=boot(d[d.feat_differs]);o['unaffected_rows']=boot(d[~d.feat_differs])
   o['aff_player_by_market']={m:boot(d[(d.market==m)&d.aff_player]) for m in MK}
   ua=d[~d.feat_differs]
   o['unaffected_shift']=dict(n=int(len(ua)),mean_abs_dp=float(ua.dp.abs().mean()),p99_abs_dp=float(ua.dp.abs().quantile(.99)),max_abs_dp=float(ua.dp.abs().max()),share_abs_dp_gt_0p02=float((ua.dp.abs()>.02).mean()),mean_abs_dmean_rel=float((ua.dmean.abs()/ua.mean_x.clip(lower=.05)).mean()),max_abs_dmean=float(ua.dmean.abs().max()))
   af=d[d.feat_differs];o['affected_row_shift']=dict(n=int(len(af)),mean_abs_dp=float(af.dp.abs().mean()) if len(af) else None,max_abs_dp=float(af.dp.abs().max()) if len(af) else None,mean_dmean=float(af.dmean.mean()) if len(af) else None)
   o['n_aff_player_rows']=int(d.aff_player.sum());o['n_feat_diff_rows']=int(d.feat_differs.sum())
   o['mean_loss_x']=float(d.base_loss.mean());o['mean_loss_y']=float(d.loss.mean())
  out[metric]=o
 return out
for H,pairs in {'H1':[('A','B'),('A','U'),('A','C'),('U','B')],'H2':[('U','B')]}.items():
 for x,y in pairs:R[f'{H}:{y}-{x}']=full(H,x,y)
# reproduction details
rep={}
for H in ('H1','H2'):
 for m in MK:
  g=P[(P.H==H)&(P.market==m)]
  rep[f'{H}:{m}']={t:float(g[g.model==t].loss.mean()) for t in g.model.unique()}
 g=P[P.H==H];rep[f'{H}:pooled']={t:float(g[g.model==t].loss.mean()) for t in g.model.unique()}
a=P[(P.H=='H1')&(P.model=='A')].set_index(['market','row_id']);uu=P[(P.H=='H1')&(P.model=='U')].set_index(['market','row_id'])
rep['H1_U_vs_A_mean']={'mean_abs_diff':float((a['mean']-uu['mean']).abs().mean()),'rel':float(((a['mean']-uu['mean']).abs()/a['mean'].clip(lower=.05)).mean()),'max_abs_diff':float((a['mean']-uu['mean']).abs().max()),'corr':float(np.corrcoef(a['mean'],uu['mean'])[0,1]),'mean_abs_dp':float((a.p-uu.p).abs().mean()),'max_abs_dp':float((a.p-uu.p).abs().max())}
# stored 2025 holdout losses from live npz (chosen family) vs U on H2
st={}
import json as J
CH={m:e['chosen'] for m,e in J.load(open('/workspace/master-betting/models/v2/nfl/results.json'))['markets'].items()}
for m in MK:
 z=np.load(f'/workspace/master-betting/models/v2/nfl/artifacts/p0/{m}_{CH[m]}_holdout.npz',allow_pickle=True);st[m]={'n':len(z['loss']),'stored_loss':float(z['loss'].mean()),'stored_mean':float(z['mean'].mean())}
    
 g=P[(P.H=='H2')&(P.market==m)&(P.model=='U')];st[m].update(n_U=len(g),U_loss=float(g.loss.mean()),U_mean=float(g['mean'].mean()))
rep['H2_stored']=st
meta=dict(n_affected_players=len(aff),affected_names=names,n_changed_snap_rows=int((u.snap.values!=pp.snap.values).sum()),H1_games=int(P[P.H=='H1'].game_id.nunique()),H1_rows=int(((P.H=='H1')&(P.model=='A')).sum()),H2_rows=int(((P.H=='H2')&(P.model=='U')).sum()),H2_games=int(P[P.H=='H2'].game_id.nunique()))
json.dump(dict(meta=meta,repro=rep,results=R),open(HERE/'results.json','w'),indent=1)
print(json.dumps(meta,indent=1));print(json.dumps(rep,indent=1)[:6000])
