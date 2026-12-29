"""NHL Specialist OOS check (Dec 17 2026): served NHL points-NO calibration (P(pts<=line) at model p 0.80-0.97,
the exact leg type the slate planner pools) and whether opponent-goalie context explains misses.
Preregistered (written before looking at outcomes):
  H1 opp starter = backup (goalie_flags `opp_backup`: not the team's modal starter over its last 10) -> NO hit rate below model p.
  H2 opp starter quality bottom tercile (opp_g_q, shrunk prior sv% minus league) -> NO hit rate below model p.
  H3 own team on B2B -> NO hit rate above model p.
  Discovery: slates 2026-10-21..2026-11-30. Holdout: 2026-12-01..2026-12-16. Promote (recommend) only if the effect has the
  same sign in both, |bias| >= 2 pts in holdout, and the holdout game-clustered 95% CI excludes 0.
Inputs (read-only, zero DB): data/predictions/nhl_<date>.json (canonical files; _rerun ignored),
  research/nhl/goalie_features_cache/{nhl_games.pkl,team_goalie_flags.pkl}. Outcomes only for players with toi>0 (model is conditional on TOI>0)."""
import json,glob,os,numpy as np,pandas as pd
from pathlib import Path
R=Path('/workspace/master-betting');H=R/'research/nhl';C=H/'goalie_features_cache';O=Path(__file__).parent
g=pd.read_pickle(C/'nhl_games.pkl');g=g[g.toi>0][['gameId','playerId','pts','team']]
f=pd.read_pickle(C/'team_goalie_flags.pkl')[['gameId','team','opp','backup','opp_backup','g_q','opp_g_q','team_b2b','opp_team_b2b']]
rows=[]
for p in sorted(glob.glob(str(R/'data/predictions/nhl_2026-*.json'))):
    b=os.path.basename(p)
    if 'rerun' in b or 'provenance' in b:continue
    d=json.load(open(p));date=d.get('date');mv=d.get('model_version')
    for k,v in d.get('players',{}).items():
        m=(v.get('markets') or {}).get('player_points')
        if not m or not m.get('pmf'):continue
        cdf=np.cumsum(m['pmf'])
        for line in (0.5,1.5,2.5):
            i=int(line-0.5)
            if i<len(cdf):rows.append(dict(date=date,model_version=mv,gameId=int(v['event_id']),playerId=int(v['athlete_id']),team=v.get('team'),line=line,p_no=float(cdf[i])))
X=pd.DataFrame(rows)
X=X.merge(g[['gameId','playerId','pts']],on=['gameId','playerId'],how='inner')
X['no']=(X.pts<=X.line-0.5).astype(float)
X=X.merge(f,on=['gameId','team'],how='left')
cov=dict(pred_rows=len(rows),played_rows=len(X),with_flags=int(X.opp_backup.notna().sum()),dates=[X.date.min(),X.date.max()],n_dates=int(X.date.nunique()),model_versions=X.model_version.value_counts().to_dict())
X=X[X.opp_backup.notna()]
band=X[(X.p_no>=0.80)&(X.p_no<=0.97)].copy()
q1=np.nanpercentile(X.opp_g_q,33.3)
def sl(D,m):
    D=D[m];n=len(D)
    if n<30:return dict(n=n)
    bias=D.no.mean()-D.p_no.mean();rng=np.random.default_rng(17);ug=D.gameId.unique();grp={u:i for u,i in D.groupby('gameId').indices.items()}
    a=D.no.values;pp=D.p_no.values;bs=[]
    for _ in range(1000):
        ii=np.concatenate([grp[u] for u in rng.choice(ug,len(ug))]);bs.append(a[ii].mean()-pp[ii].mean())
    return dict(n=n,games=len(ug),hit=round(a.mean(),4),p=round(pp.mean(),4),bias_pts=round(100*bias,2),ci=[round(100*np.percentile(bs,2.5),2),round(100*np.percentile(bs,97.5),2)])
res=dict(coverage=cov,opp_g_q_bottom_tercile_cut=round(float(q1),5),periods={})
for nm,(a,b) in {'discovery':('2026-10-21','2026-11-30'),'holdout':('2026-12-01','2026-12-16'),'all':('2026-10-21','2026-12-16')}.items():
    D=band[(band.date>=a)&(band.date<=b)]
    r={'all_band':sl(D,np.ones(len(D),bool))}
    for lo,hi in ((0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,0.97)):r[f'p_{lo}-{hi}']=sl(D,((D.p_no>=lo)&(D.p_no<hi)).values)
    for L in (1.5,2.5):r[f'line_{L}']=sl(D,(D.line==L).values)
    r['H1_opp_backup']=sl(D,(D.opp_backup==1).values);r['H1_ctrl_opp_starter']=sl(D,(D.opp_backup==0).values)
    r['H2_opp_q_bottom']=sl(D,(D.opp_g_q<=q1).values);r['H2_ctrl_rest']=sl(D,(D.opp_g_q>q1).values)
    r['H3_own_b2b']=sl(D,(D.team_b2b==1).values);r['H3_ctrl_rest']=sl(D,(D.team_b2b==0).values)
    res['periods'][nm]=r
def verdict(h,ctrl):
    d=res['periods']['discovery'][h];o=res['periods']['holdout'][h]
    if 'bias_pts' not in d or 'bias_pts' not in o:return 'INSUFFICIENT'
    ok=np.sign(d['bias_pts'])==np.sign(o['bias_pts']) and abs(o['bias_pts'])>=2 and (o['ci'][0]>0 or o['ci'][1]<0)
    return 'PROMOTE (recommend)' if ok else 'NO EDGE'
res['verdicts']={h:verdict(h,None) for h in ('H1_opp_backup','H2_opp_q_bottom','H3_own_b2b')}
json.dump(res,open(O/'results.json','w'),indent=1,default=str);print(json.dumps(res,indent=1,default=str))
# ---- addendum (same run): residual bias after the slate planner's family_table_shrink (observed today: p_cal = 0.9863 x model_p)
SH=0.9863;band['p_cal']=band.p_no*SH;res['shrink_residual']={}
for nm,(a,b) in {'discovery':('2026-10-21','2026-11-30'),'holdout':('2026-12-01','2026-12-16')}.items():
    D=band[(band.date>=a)&(band.date<=b)].copy();D['p_no']=D.p_cal;rr={}
    for lo,hi in ((0.78,0.84),(0.84,0.88),(0.88,0.92),(0.92,0.96)):rr[f'pcal_{lo}-{hi}']=sl(D,((D.p_no>=lo)&(D.p_no<hi)).values)
    res['shrink_residual'][nm]=rr
import csv
pool=list(csv.DictReader(open(R/'research/slate_planner/2026-12-17_leg_pool.csv')))
hb=res['shrink_residual']['holdout'];out=[]
for x in pool:
    pc=float(x['model_p_cal']);ask=float(x['kalshi_ask']) if x['kalshi_ask'] else None
    k=next((k for k in hb if float(k.split('_')[1].split('-')[0])<=pc<float(k.split('-')[1])),None)
    adj=pc+(hb[k]['bias_pts']/100 if k and 'bias_pts' in hb[k] else 0)
    out.append(dict(leg=x['leg_id'],player=x['player'],p_cal=pc,ask=ask,edge_pts=None if ask is None else round(100*(pc-ask),2),holdout_adj_p=round(adj,4),adj_edge_pts=None if ask is None else round(100*(adj-ask),2)))
res['today_pool_recheck']=dict(n=len(out),n_edge_pos_raw=sum(1 for o in out if o['edge_pts'] and o['edge_pts']>0),n_edge_pos_after_holdout_residual=sum(1 for o in out if o['adj_edge_pts'] and o['adj_edge_pts']>0),
  mean_edge_raw=round(float(np.mean([o['edge_pts'] for o in out if o['edge_pts'] is not None])),2),mean_edge_adj=round(float(np.mean([o['adj_edge_pts'] for o in out if o['adj_edge_pts'] is not None])),2))
json.dump(out,open(O/'today_pool_recheck.json','w'),indent=1)
json.dump(res,open(O/'results.json','w'),indent=1,default=str);print(json.dumps({k:res[k] for k in ('shrink_residual','today_pool_recheck')},indent=1))
