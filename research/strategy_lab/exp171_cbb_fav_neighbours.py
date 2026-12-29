"""Exp 171: neighbourhood of NCAAB winner favourites 93-99.5c. Prereg exp171_PREREG_cbb_fav_neighbours.md. Paper/offline, read-only."""
import json, numpy as np, pandas as pd
R='/workspace/master-betting'; B, SEED = 4000, 171
sc=pd.read_parquet(f'{R}/research/cbb_track_2026-11-30/data/scored_contracts.parquet')
sc=sc[(sc.bid>0)&(sc.ask<1)&(sc.bid<=sc.ask)&sc.y.isin([0,1])].copy()
sc['spr']=sc.ask-sc.bid; sc=sc[sc.spr<=0.06+1e-9]
sc['day']=pd.to_datetime(sc.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
assert sc[sc.phase=='replay_2026'].day.max()<='2026-11-30'
g=pd.read_parquet(f'{R}/research/cbb_track_2026-11-30/data/games.parquet'); g=g[g.final==True].copy()
g['start']=pd.to_datetime(g.start_utc,utc=True); g=g.sort_values('start'); pri={}; mg=[]
for r in g.itertuples():
    mg.append(min(pri.get((r.season,r.home_id),0),pri.get((r.season,r.away_id),0)))
    pri[r.season,r.home_id]=pri.get((r.season,r.home_id),0)+1; pri[r.season,r.away_id]=pri.get((r.season,r.away_id),0)+1
g['min_games']=mg; sc['game_id']=sc.game_id.astype(str); g['game_id']=g.game_id.astype(str)
sc=sc.merge(g[['game_id','min_games']],on='game_id',how='left')
yes=sc.assign(side='yes',a=sc.ask,yy=sc.y); no=sc.assign(side='no',a=1-sc.bid,yy=1-sc.y)
L=pd.concat([yes,no],ignore_index=True); L['r']=L.yy-L.a-0.07*L.a*(1-L.a)
L['slice']=np.where(L.phase=='development','DEV',np.where((L.phase=='replay_2026')&(L.day>='2026-11-01')&(L.day<='2026-11-27'),'HOLD','x'))
def band(fam,lo,hi,incl=False):
    m=(L.family==fam)&(L.a>=lo-1e-9)&((L.a<=hi+1e-9) if incl else (L.a<hi-1e-9)); return m
cells={'L0':band('winner',.93,.995,True),'N1':band('winner',.90,.93),'N2':band('winner',.85,.90),'N3':band('winner',.80,.85),
 'N4':band('spread',.93,.995,True),'N5':band('total',.93,.995,True),'N6':band('spread',.90,.93),'N7':band('total',.90,.93)}
cells['N8a']=cells['L0']&(L.side=='yes'); cells['N8b']=cells['L0']&(L.side=='no')
cells['N9']=cells['L0']&(L.spr<=.02+1e-9); cells['N10']=cells['L0']&(L.min_games>=5)
def stat(d,seed):
    if len(d)==0: return dict(n=0)
    by=d.groupby('game_id').agg(s=('r','sum'),n=('r','size'),sy=('yy','sum'),sa=('a','sum'))
    ix=np.random.default_rng(seed).integers(0,len(by),(B,len(by)))
    rs=by.s.values[ix].sum(1)/by.n.values[ix].sum(1); m=float(d.r.mean()); sd=float(rs.std())
    return dict(n=int(len(d)),games=int(by.shape[0]),days=int(d.day.nunique()),date_min=d.day.min(),date_max=d.day.max(),
      hit=round(float(d.yy.mean()),4),ask=round(float(d.a.mean()),4),r=round(m,4),ci=[round(float(np.percentile(rs,2.5)),4),round(float(np.percentile(rs,97.5)),4)],
      z=round(m/sd,2) if sd>0 else None,too_short=d.day.nunique()<14)
out={'prereg_sha':open('exp171_PREREG_SHA256.txt').read().split()[0],'cells':{}}
for i,(k,m) in enumerate(cells.items()):
    out['cells'][k]={s:stat(L[m&(L.slice==s)],SEED+10*i+j) for j,s in enumerate(['DEV','HOLD'])}
c=out['cells']; s0=np.sign(c['L0']['HOLD']['r'])
same=[k for k in ['N1','N2','N3','N4','N5','N6','N7'] if c[k]['HOLD'].get('n',0) and np.sign(c[k]['HOLD']['r'])==s0]
crit={'L0_HOLD_ci_lo_gt0':c['L0']['HOLD']['ci'][0]>0,'L0_DEV_ci_lo_gt0':c['L0']['DEV']['ci'][0]>0,
 'neighbours_same_sign':f'{len(same)}/7 {same}','neigh_ge_2of3':len(same)>=14/3,'L0_HOLD_absz_ge_3.73':abs(c['L0']['HOLD']['z'])>=3.73}
out['criteria']=crit; out['verdict']='REPLICATED' if all(v for k,v in crit.items() if k!='neighbours_same_sign') else 'NOT REPLICATED'
gc=pd.read_csv('leg_selection_grid_cells.csv'); gg=gc[gc.fam.isin(['1H_WIN','1Q_WIN','1P_WIN'])&gc.cell.str.contains('0.90-0.99')]
out['grid_period_winner_context']=gg[['cell','status','primary_n','primary_n_days','primary_r','late_r','forward_n','forward_r']].to_dict('records')
json.dump(out,open('exp171_cbb_fav_neighbours_results.json','w'),indent=1,default=str)
for k,v in c.items(): print(k,'DEV',{x:v['DEV'].get(x) for x in ['n','games','days','r','ci','z']},'| HOLD',{x:v['HOLD'].get(x) for x in ['n','games','days','hit','ask','r','ci','z']})
print(crit, out['verdict']); print(json.dumps(out['grid_period_winner_context'],indent=0))
