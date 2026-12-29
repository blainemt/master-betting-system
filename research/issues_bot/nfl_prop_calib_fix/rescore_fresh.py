"""Issues Bot, Dec 9 2026. Fresh-input, strictly as-of re-score of every graded NFL player-prop leg.
Read-only everywhere: /tmp/nfl_graded.pkl (pick_log extract, master.db opened mode=ro), data/raw nflverse csvs,
frozen models/v2/nfl/artifacts/p0. For each slate date pt it rebuilds features with history d.date < pt
(exactly the predict_daily path: core.build -> v3 enrich -> p0.nfl_opportunity -> signal_mean) and re-prices
each leg's line with the artifact's own distribution. Writes only legs_fresh.csv in this folder."""
import sys, math, pickle
from pathlib import Path
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).parent
for p in (ROOT, ROOT/'models/v2/market', ROOT/'models/v2/nfl', ROOT/'research/nfl_specialist'): sys.path.insert(0,str(p))
from core import build
from p0 import nfl_opportunity
from v3_features import enrich
from v4_data import load_current
from models.lab.projection import apply as signal_mean
from models.harness import norm_name
from prep import load as load_legs
MK={'receptions':'player_receptions','reception_yds':'player_reception_yds','rush_yds':'player_rush_yds','pass_yds':'player_pass_yds'}
STAT={'receptions':'receptions','reception_yds':'receiving_yards','rush_yds':'rushing_yards','pass_yds':'passing_yards'}
L=load_legs()
L=L[L.mtype.isin(MK)&L.model_prob.notna()].copy()
L['namekey']=L.player.map(norm_name)
d,g=load_current()
g=g.copy(); g['gameday']=g.gameday.astype(str)
models={mk:pickle.load(open(ROOT/'models/v2/nfl/artifacts/p0'/f'{mk}.pkl','rb')) for mk in MK.values()}
s26=pd.read_csv(ROOT/'data/raw/nfl_v2/snap_counts_2026.csv'); s26['namekey']=s26.player.map(norm_name)
snapmap=s26.groupby(['game_id','namekey']).offense_pct.max().to_dict()
def p_over(M,mu,line):
    e=M.dist.export(mu)
    if e.get('pmf'):
        pmf=e['pmf']; k=math.floor(line)+1; return max(0.,1-sum(pmf[:k]))
    q=e['quantiles']; n=len(q); below=sum(1 for v in q if v<=line)
    return max(.5/(n+1),min(1-.5/(n+1),1-(below+.5)/(n+1)))
rows=[]
d26=d[d.season==2026]
coll={k for k,v in d26.groupby('namekey').player_id.nunique().items() if v>1}
for pt,legs in L.groupby('pt'):
    hist=d[d.date<pt]; h26=hist[hist.season==2026].sort_values('date')
    last=h26.groupby('namekey').tail(1).set_index('namekey')
    fut={}; info={}
    for nk in legs.namekey.unique():
        if nk not in last.index: info[nk]=dict(join='no_2026_history'); continue
        r=last.loc[nk]
        gm=g[(g.season==2026)&((g.home_team==r.team)|(g.away_team==r.team))&(g.gameday>=pt)]
        gm=gm[pd.to_datetime(gm.gameday)<=pd.Timestamp(pt)+pd.Timedelta(days=1)]
        if gm.empty: info[nk]=dict(join='no_game_for_last_team',team=r.team); continue
        gm=gm.iloc[0]
        fut[nk]=dict(player_id=r.player_id,player_display_name=r.player_display_name,position=r.position,team=r.team,season=2026,week=int(gm.week),game_id=gm.game_id,date=gm.gameday,future=True)
        info[nk]=dict(join='ok',team=r.team,game_id=gm.game_id,player_id=r.player_id,position=r.position)
    frame=pd.DataFrame()
    if fut:
        frame=build(hist,g.set_index('game_id',drop=False),future=list(fut.values()),future_only=True)
        if len(frame):
            frame=nfl_opportunity(enrich(frame,hist,g.set_index('game_id',drop=False)),hist)
    mu={}
    for mk,M in models.items():
        f=frame[frame.market==mk] if len(frame) else frame
        if len(f)==0: continue
        m=signal_mean(M,f[M.cols],'nfl',mk,pt)
        for (_,r),v in zip(f.iterrows(),m): mu[(r.player_id,mk)]=(float(v),float(r.snap3),float(r.get('pbp_available',np.nan)))
    for r in legs.itertuples():
        i=info.get(r.namekey,{}); mk=MK[r.mtype]; out=dict(id=r.id,venue=r.venue,pt=r.pt,week=r.week,player=r.player,mtype=r.mtype,selection=r.selection,line=r.line,
            model_prob=r.model_prob,mkt_p=r.mkt_p,y=r.y,actual=r.actual,proj_served=r.projected_stat,event_id=r.event_id,ranking_source=r.ranking_source,
            name_collision=r.namekey in coll, **{k:i.get(k) for k in ('join','team','game_id','position')})
        if i.get('join')=='ok':
            gid=i['game_id']; row=d[(d.player_id==i['player_id'])&(d.game_id==gid)]
            out['nflverse_stat']=float(row[STAT[r.mtype]].iloc[0]) if len(row) else np.nan
            out['in_weekly']=len(row)>0
            out['snap_pct_game']=snapmap.get((gid,r.namekey),np.nan)
            v=mu.get((i['player_id'],mk))
            if v:
                po=p_over(models[mk],v[0],r.line)
                out.update(mu_fresh=v[0],snap3_fresh=v[1],pbp_fresh=v[2],p_fresh=po if r.selection=='over' else 1-po)
            else: out['join']='no_feature_row'
        rows.append(out)
    print(pt,len(legs),'fut',len(fut),'frame',len(frame),flush=True)
R=pd.DataFrame(rows); R.to_csv(HERE/'legs_fresh.csv',index=False)
print('rows',len(R)); print(R.join.value_counts(dropna=False))
