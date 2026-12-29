"""Issues Bot, Dec 8 2026: root-cause trace of NFL receptions under-projection.
Read-only: reads data/predictions/nfl_*.json receipts, data/raw/nfl_week_*.csv, nfl_games.csv,
and FRESH nflverse snap counts downloaded to ./cache (never writes data/ or any DB).
For each graded Dabble leg (audit_D.pkl from research/nfl_specialist), finds the exact served
forecast (mean == projected_stat), recomputes the snap-derived features with complete snap data,
re-scores the frozen production artifact, and writes legs_rescored.csv."""
import sys, json, glob, os, math, pickle
from pathlib import Path
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).parent
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'models/v2/market')); sys.path.insert(0,str(ROOT/'models/v2/nfl'))
from models.harness import norm_name
from models.lab.projection import apply as signal_mean
MK={'receptions':'player_receptions','reception_yds':'player_reception_yds','rush_yds':'player_rush_yds','pass_yds':'player_pass_yds'}
games=pd.read_csv(ROOT/'data/raw/nfl_games.csv').set_index('game_id',drop=False)
cols=['player_id','player_display_name','position','team','season','week','game_id','attempts','sacks_suffered','targets']
d=pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_week_{s}.csv',usecols=cols,low_memory=False) for s in range(2025,2027)],ignore_index=True)
d=d[d.player_id.notna()&d.player_display_name.notna()].copy()
d['date']=d.game_id.map(games.gameday); d=d[d.date.notna()]
d['namekey']=d.player_display_name.map(norm_name)
s=pd.concat([pd.read_csv(HERE/f'cache/snap_counts_{y}.csv') for y in (2025,2026)])
s=s[s.player.notna()].copy(); s['namekey']=s.player.map(norm_name)
s=s.groupby(['game_id','team','namekey'],as_index=False).offense_pct.max().rename(columns={'offense_pct':'snap_true'})
d=d.merge(s,on=['game_id','team','namekey'],how='left'); d['snap_true']=d.snap_true.fillna(0)
for c in ('attempts','sacks_suffered','targets'): d[c]=pd.to_numeric(d[c],errors='coerce').fillna(0)
tdb=d.groupby(['game_id','team']).apply(lambda x:x.attempts.sum()+x.sacks_suffered.sum()).rename('team_db').reset_index()
d=d.merge(tdb,on=['game_id','team'],how='left').sort_values(['date','game_id'])
byp={k:v.to_dict('records') for k,v in d[d.position.isin(['WR','TE','QB','RB'])].groupby('player_id')}
def spell(pid,team,date):
    h=[x for x in byp.get(pid,[]) if x['date']<date]; out=[]
    for x in reversed(h):
        if x['team']!=team: break
        if (pd.Timestamp(date)-pd.Timestamp(x['date'])).days<=365: out.append(x)
    return out[::-1]
def ewma(v): return float(pd.Series(v).ewm(alpha=.35,adjust=False).mean().iloc[-1])
models={}
def model(mk):
    if mk not in models: models[mk]=pickle.load(open(ROOT/'models/v2/nfl/artifacts/p0'/f'{mk}.pkl','rb'))
    return models[mk]
# load forecast files per slate date (players only)
cache={}
def files(date):
    if date not in cache:
        out=[]
        for f in sorted(glob.glob(str(ROOT/f'data/predictions/nfl_{date}*.json'))):
            try: j=json.load(open(f))
            except Exception: continue
            if j.get('date')!=date: continue
            out.append((os.path.basename(f),j.get('generated'),j.get('players',{})))
        cache[date]=out
    return cache[date]
D=pd.read_pickle(HERE/'audit_D.pkl')
rows=[]
for r in D.itertuples():
    mk=MK.get(r.mtype)
    if mk is None or pd.isna(r.projected_stat): continue
    hit=None
    for fn,gen,players in files(r.pt):
        pl=players.get(norm_name(r.player)); m=pl and pl['markets'].get(mk)
        if m and abs(m.get('mean',-1)-r.projected_stat)<1e-6: hit=(fn,gen,pl,m); break
    base=dict(id=r.id,pt=r.pt,week=r.week,player=r.player,mtype=r.mtype,selection=r.selection,line=r.line,model_prob=r.model_prob,mkt_p=r.mkt_p,y=r.y,actual=r.actual,proj_served=r.projected_stat)
    if not hit: rows.append(dict(base,matched=False)); continue
    fn,gen,pl,m=hit
    if 'serving_receipt' not in m: rows.append(dict(base,matched=True,file=fn,no_receipt=True)); continue
    F=dict(m['serving_receipt']['features']); M=model(mk)
    h=spell(pl['athlete_id'],pl['team'],r.pt)
    a=h[-8:]
    if len(h)<3: rows.append(dict(base,matched=True,file=fn,no_hist=True)); continue
    st=[x['snap_true'] for x in h]
    new=dict(F)
    new['snap3']=float(np.mean(st[-3:])); new['snap8']=float(np.mean(st[-8:])); new['snap_ewma']=ewma([x['snap_true'] for x in a])
    if 'routes_proxy' in F: new['routes_proxy']=new['snap_ewma']*F['team_attempts']
    if 'route_proxy' in F:
        snap=min(max(new['snap_ewma'],0),1); new['route_proxy']=F['dropbacks_projection']*snap
        # snaps_pass_situations: served value used snap=0 where snap data was missing; add the missing snap*dropbacks
        served_snaps=None
        # reconstruct which games were missing in the served snap series: served snap3/8 vs true
        sp_true=sum(x['snap_true']*x['team_db'] for x in a)
        T8=F['tprr_shrunk']*(F['snaps_pass_situations']+20)-4
        # scale our approximation so that a fully-snapped history reproduces served exactly when nothing was missing
        miss=[x for x in a if x['season']==2026]
        new['snaps_pass_situations']=max(F['snaps_pass_situations'],sp_true) if F['snap8']<new['snap8']-1e-6 else F['snaps_pass_situations']
        new['tprr_shrunk']=(T8+20*.2)/(new['snaps_pass_situations']+20)
        tg=new['route_proxy']*new['tprr_shrunk']; rec=tg*F['catch_rate_shrunk']
        new['targets_chain_h7']=max(.05,tg); new['receptions_chain_h7']=max(.05,rec); new['receiving_yards_chain_h7']=max(.05,rec*F['yprec_shrunk'])
    X0=pd.DataFrame([F])[M.cols]; X1=pd.DataFrame([new])[M.cols]
    mu0=float(signal_mean(M,X0,'nfl',mk,r.pt)[0]); mu1=float(signal_mean(M,X1,'nfl',mk,r.pt)[0])
    def p_side(mu):
        e=M.dist.export(mu)
        if e.get('pmf'):
            pmf=e['pmf']; k=math.floor(r.line)+1; over=max(0.,1-sum(pmf[:k]))
        else:
            q=e['quantiles']; n=len(q); below=sum(1 for v in q if v<=r.line); over=max(.5/(n+1),min(1-.5/(n+1),1-(below+.5)/(n+1)))
        return over if r.selection=='over' else 1-over
    hist2026=[x for x in h if x['season']==2026]
    rows.append(dict(base,matched=True,file=fn,generated=gen,team=pl['team'],gp_prior=len(hist2026),
        szn_rec_avg=None,served_snap3=F.get('snap3'),true_snap3=new['snap3'],served_snap8=F.get('snap8'),true_snap8=new['snap8'],
        served_route=F.get('route_proxy'),true_route=new.get('route_proxy'),served_rec_chain=F.get('receptions_chain_h7'),true_rec_chain=new.get('receptions_chain_h7'),
        mu_reproduced=mu0,mu_fixed=mu1,p_served_raw=p_side(mu0),p_fixed_raw=p_side(mu1),
        snap_zeroed_games=sum(1 for x in a if x['snap_true']>0)-0))
R=pd.DataFrame(rows); R.to_csv(HERE/'legs_rescored.csv',index=False)
print('legs',len(R),'matched',int(R.matched.sum()))
