import numpy as np, pandas as pd, json, math, sqlite3, warnings
from scipy.special import expit
warnings.filterwarnings('ignore')
W='research/freebuff_runs/fbq988_work/'
SEED=98871; B=600

def cluster_t_p(d, clusters):
    d=np.asarray(d,float)
    if len(d)<2: return {'mean':float(np.mean(d)) if len(d) else None,'t':None,'p':None,'n_clusters':0}
    codes,uniq=pd.factorize(pd.Series(np.asarray(clusters)).astype(str)); C=len(uniq)
    if C<2: return {'mean':float(np.mean(d)),'t':None,'p':None,'n_clusters':C}
    mean=d.mean(); sums=np.bincount(codes,weights=d,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    T=sums-cnts*mean; var=float(np.sum(T**2)*(C/(C-1.0))/(len(d)**2))
    if not math.isfinite(var) or var<=0: return {'mean':float(mean),'t':0.0,'p':1.0,'n_clusters':C}
    se=math.sqrt(var); t=mean/se; p=float(2*stats_t_sf(abs(t),df=max(C-1,1)))
    return {'mean':float(mean),'t':float(t),'p':p,'n_clusters':C}

def stats_t_sf(x,df):
    from scipy import stats
    return stats.t.sf(x,df)

def cluster_boot_ci(d, clusters, B=B, seed=SEED):
    d=np.asarray(d,float)
    if len(d)<2: return None,None
    codes,uniq=pd.factorize(pd.Series(np.asarray(clusters)).astype(str)); C=len(uniq)
    if C<2: return None,None
    sums=np.bincount(codes,weights=d,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    rng=np.random.default_rng(seed); sb=[]
    for _ in range(B):
        idx=rng.integers(0,C,size=C); den=cnts[idx].sum()
        if den>0: sb.append(sums[idx].sum()/den)
    if not sb: return None,None
    lo,hi=np.percentile(sb,[2.5,97.5]); return float(lo),float(hi)

def fit_logit(X,y,l2=1e-6,maxit=35):
    X=np.asarray(X,float); y=np.asarray(y,float); b=np.zeros(X.shape[1])
    for it in range(maxit):
        z=np.clip(X@b,-30,30); p=expit(z); w=p*(1-p)+1e-9
        g=X.T@(y-p)-l2*b; H=(X*w[:,None]).T@X+l2*np.eye(X.shape[1])
        try: step=np.linalg.solve(H,g)
        except np.linalg.LinAlgError: step=np.linalg.lstsq(H,g,rcond=None)[0]
        b=b+step
        if np.max(np.abs(step))<1e-7: break
    return b

def logit(p):
    p=np.clip(np.asarray(p,float),1e-4,1-1e-4); return np.log(p/(1-p))
def loss_vec(p,y,kind):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); y=np.asarray(y,float)
    return (p-y)**2 if kind=='brier' else -(y*np.log(p)+(1-y)*np.log(1-p))

def wf_eval(df, feat_col, market_filter, model_desc):
    # df already filtered to market; has y, p_fair, date cluster, game cluster, feature
    d=df[df[feat_col].notna() & df['y'].notna()].copy()
    if len(d)==0: return None
    seasons=sorted(d['season'].astype(str).unique().tolist()) if 'season' in d.columns else []
    # for NFL use date expanding; for NBA use season expanding; determined by model_desc['wf_mode']
    preds=[]; basep=[]; featp=[]
    if model_desc['wf_mode']=='season':
        for i,seas in enumerate(seasons):
            if i==0: continue
            tr=d[d.season.astype(str)<seas]; te=d[d.season.astype(str)==seas]
            if len(tr)<100 or len(te)==0: continue
            mu=tr[feat_col].mean(); sd=tr[feat_col].std()
            if not np.isfinite(sd) or sd<=0: continue
            def Xmat(x):
                z=np.clip((x[feat_col].values-mu)/sd,-5,5)
                return np.column_stack([np.ones(len(x)),logit(x['p_fair'].values),z])
            b0=fit_logit(np.column_stack([np.ones(len(tr)),logit(tr.p_fair.values)]),tr.y.values)
            b1=fit_logit(Xmat(tr),tr.y.values)
            p0=expit(np.column_stack([np.ones(len(te)),logit(te.p_fair.values)])@b0)
            p1=expit(Xmat(te)@b1)
            out=te[['date','game_cluster','y']].copy()
            out['p0']=p0; out['p1']=p1; preds.append(out)
    else:
        # date expanding WF with min training dates and min rows
        dates=sorted(d['date'].astype(str).unique().tolist())
        for dt in dates:
            tr=d[d.date.astype(str)<dt]; te=d[d.date.astype(str)==dt]
            if len(tr)<model_desc.get('min_train',120) or tr.date.astype(str).nunique()<model_desc.get('min_dates',4) or len(te)==0: continue
            mu=tr[feat_col].mean(); sd=tr[feat_col].std()
            if not np.isfinite(sd) or sd<=0: continue
            def Xmat(x):
                z=np.clip((x[feat_col].values-mu)/sd,-5,5)
                return np.column_stack([np.ones(len(x)),logit(x['p_fair'].values),z])
            b0=fit_logit(np.column_stack([np.ones(len(tr)),logit(tr.p_fair.values)]),tr.y.values)
            b1=fit_logit(Xmat(tr),tr.y.values)
            p0=expit(np.column_stack([np.ones(len(te)),logit(te.p_fair.values)])@b0)
            p1=expit(Xmat(te)@b1)
            out=te[['date','game_cluster','y']].copy()
            out['p0']=p0; out['p1']=p1; preds.append(out)
    if not preds: return None
    o=pd.concat(preds,ignore_index=True)
    res={'n':int(len(o)),'n_dates':int(o.date.astype(str).nunique()),'n_games':int(o.game_cluster.astype(str).nunique()),
         'loss_base_brier':float(loss_vec(o.p0,o.y,'brier').mean()),'loss_model_brier':float(loss_vec(o.p1,o.y,'brier').mean()),
         'loss_base_logloss':float(loss_vec(o.p0,o.y,'logloss').mean()),'loss_model_logloss':float(loss_vec(o.p1,o.y,'logloss').mean())}
    for kind in ['brier','logloss']:
        delta=loss_vec(o.p1,o.y,kind)-loss_vec(o.p0,o.y,kind)
        td=cluster_t_p(delta,o.date.astype(str).values); tg=cluster_t_p(delta,o.game_cluster.astype(str).values)
        lo_d,hi_d=cluster_boot_ci(delta,o.date.astype(str).values,seed=SEED+1); lo_g,hi_g=cluster_boot_ci(delta,o.game_cluster.astype(str).values,seed=SEED+2)
        pv=max(td['p'],tg['p']) if (td['p'] is not None and tg['p'] is not None) else None
        res.update({f'{kind}_mean_delta':float(delta.mean()),f'{kind}_ci_date':[lo_d,hi_d] if lo_d is not None else None,
                    f'{kind}_ci_game':[lo_g,hi_g] if lo_g is not None else None,
                    f'{kind}_p_date':td['p'],f'{kind}_p_game':tg['p'],f'{kind}_p_used':pv})
    return res

results=[]

# ---------------- NFL PBP feature discovery ----------------
print('building NFL PBP features')
pbp=pd.read_parquet('research/feature_mart/pbp/nfl_plays.parquet')
teamopp=pd.read_parquet('research/feature_mart/pbp/nfl_team_opportunity.parquet')
for c in ['play_type','posteam','defteam']:
    pbp[c]=pbp[c].astype(str)
pbp['game_date']=pbp['game_date'].astype(str)
for c in ['xpass','pass_oe','epa','air_yards','yards_gained','yardline_100','down','ydstogo','game_seconds_remaining','qtr']:
    pbp[c]=pd.to_numeric(pbp[c],errors='coerce')
for c in ['pass_attempt','rush_attempt','complete_pass','qb_dropback','touchdown','interception','sack']:
    pbp[c]=pbp[c].astype(bool)
scrim=pbp[pbp.play_type.isin(['pass','run'])].copy()
scrim['play']=1
# per team-game offense aggregates
g=scrim.groupby(['game_date','game_id','posteam'],as_index=False).agg(
    plays=('play','sum'), pass_oe_mean=('pass_oe','mean'), epa_mean=('epa','mean'), td_rate=('touchdown','mean'),
    air_yards_sum=('air_yards','sum'), pass_att=('pass_attempt','sum'), field_pos=('yardline_100','mean'))
early=scrim[scrim.down.isin([1,2])]
ge=early.groupby(['game_date','game_id','posteam'],as_index=False).agg(early_pass=('pass_attempt','sum'),early_play=('play','sum'))
g=g.merge(ge,on=['game_date','game_id','posteam'],how='left')
g['early_pass_rate']=g.early_pass/g.early_play.replace(0,np.nan)
g['air_yards_per_pass']=g.air_yards_sum/g.pass_att.replace(0,np.nan)
g['finish_luck']=g.td_rate-g.epa_mean/6.5
# defense pressure per team-game
dpp=scrim.groupby(['game_date','game_id','defteam'],as_index=False).agg(def_dropbacks=('qb_dropback','sum'), def_sacks=('sack','sum'), def_ints=('interception','sum'))
dpp['def_pressure']= (dpp.def_sacks+dpp.def_ints)/dpp.def_dropbacks.replace(0,np.nan)
g=g.merge(dpp,left_on=['game_date','game_id','posteam'],right_on=['game_date','game_id','defteam'],how='left')
# red zone from teamopp
teamopp['game_date']=teamopp.game_date.astype(str)
rz=teamopp.groupby(['game_date','team'],as_index=False).agg(rz_pass=('team_red_zone_passes','sum'), rz_play=('team_red_zone_plays','sum'))
rz['rz_pass_share']=rz.rz_pass/rz.rz_play.replace(0,np.nan)
g=g.merge(rz,left_on=['game_date','posteam'],right_on=['game_date','team'],how='left')
# sort and build per-team history
g=g.sort_values(['game_date','game_id','posteam'])
feat_cols=['pass_oe_mean','early_pass_rate','air_yards_per_pass','rz_pass_share','finish_luck','def_pressure','field_pos','plays']
hist={team:[] for team in g.posteam.unique()}
for r in g.itertuples(index=False):
    if r.posteam not in hist: continue
    hist[r.posteam].append((str(r.game_date), {c: getattr(r,c) for c in feat_cols}))
all_dates=sorted(g.game_date.astype(str).unique())
def league_prior_mean(date,c):
    v=g.loc[g.game_date.astype(str)<date,c].dropna()
    return float(v.mean()) if len(v) else np.nan
def team_feat(team,date,shrink=2.0,k=6):
    if team not in hist: return {c:np.nan for c in feat_cols}
    prior=[rec for dt,rec in hist[team] if dt<date]
    prior=prior[-k:]
    out={}
    for c in feat_cols:
        vals=[x[c] for x in prior if x[c] is not None and np.isfinite(x[c])]
        lm=league_prior_mean(date,c)
        if not np.isfinite(lm): out[c]=np.nan
        elif not vals: out[c]=lm
        else: out[c]=(np.sum(vals)+shrink*lm)/(len(vals)+shrink)
    return out
# hist games NFL
hg=pd.read_parquet('research/freebuff_runs/fbq_fs_20261229_1455_0086_work/inputs/hist_games.parquet')
ng=pd.read_parquet('research/freebuff_runs/fbq950_work/bundle/nfl_games.parquet')
hg=hg[(hg.league=='NFL')&(hg.season_label=='2026-27')].copy()
hg['date_s']=hg.date_et.astype(str)
# map hist keys to pbp keys
alias={'JAC':'JAX','LAR':'LA'}
hg['home_pbp']=hg.home_team_key.map(lambda x: alias.get(x,x)); hg['away_pbp']=hg.away_team_key.map(lambda x: alias.get(x,x))
# verify via nfl_games date/home/away mapping
hg['game_cluster']=hg.game_id
# build team feature row for each game
rows=[]
for (gid,dt,ht,at,hk,ak),sub in hg.groupby(['game_id','date_s','home_pbp','away_pbp','home_team_key','away_team_key']):
    hf=team_feat(ht,dt); af=team_feat(at,dt)
    rec={'game_id':gid,'date_s':dt,'home_team':hk,'away_team':ak}
    for c in feat_cols:
        rec[f'{c}_diff']=hf[c]-af[c]
        rec[f'{c}_sum']=hf[c]+af[c]
    rows.append(rec)
fd=pd.DataFrame(rows)
hg=hg.merge(fd,on=['game_id','date_s'],how='left')
hg['date']=hg['date_s']
# name features
nfl_feats=[
 ('nfl_pass_oe_diff','pass_oe_mean_diff','NFL pass_oe prior-6 team-game shrunk mean, home-away; source research/feature_mart/pbp/nfl_plays.parquet columns posteam,defteam,play_type,pass_oe,game_date,game_id'),
 ('nfl_early_down_pass_diff','early_pass_rate_diff','NFL early-down (1st/2nd) pass share prior-6 shrunk, home-away; nfl_plays columns down,pass_attempt,play_type,game_date'),
 ('nfl_air_yards_per_att_diff','air_yards_per_pass_diff','NFL air yards per pass attempt prior-6 shrunk, home-away; nfl_plays columns air_yards,pass_attempt,play_type,game_date'),
 ('nfl_redzone_pass_share_diff','rz_pass_share_diff','NFL red-zone pass share prior-6 shrunk, home-away; nfl_team_opportunity columns team_red_zone_passes,team_red_zone_plays,game_date,team'),
 ('nfl_finish_luck_diff','finish_luck_diff','NFL finish luck (TD rate - EPA/6.5) prior-6 shrunk, home-away; nfl_plays columns touchdown,epa,play_type,game_date'),
 ('nfl_def_pressure_diff','def_pressure_diff','NFL defensive (sacks+INT)/dropback prior-6 shrunk, home-away; nfl_plays columns sack,interception,qb_dropback,play_type,game_date'),
 ('nfl_field_pos_diff','field_pos_diff','NFL offensive mean yardline_100 prior-6 shrunk, home-away; nfl_plays column yardline_100,play_type,game_date'),
 ('nfl_pace_total','plays_sum','NFL offensive scrimmage plays per game prior-6 shrunk, home+away; nfl_plays play_type,game_date,game_id'),
]
for feat_name,col,desc in nfl_feats:
    for mkt in ['spread','total']:
        d=hg[hg.market==mkt].copy()
        d['feature']=d[col]; d['y']=d.y_a.astype(float); d['p_fair']=d.p_fair_a.astype(float)
        r=wf_eval(d,'feature',mkt,{'wf_mode':'date','min_train':120,'min_dates':4})
        if r is None: continue
        rec={'cell_id':f'FEAT_{feat_name}_{mkt}','family':'feature','kind':'wf_feature','feature_name':feat_name,'market':mkt,
             'description':desc,'test':'NFL 2026-27 hist_games closing lines; expanding-date WF OOS (train prior dates>=120 rows/4 dates), logistic baseline logit(p_fair) vs +standardized feature; clusters=game/date',
             'seasons':'2026-27 (PBP feature_mart only contains 2026 season)','source':'research/feature_mart/pbp/nfl_plays.parquet & nfl_team_opportunity.parquet + hist_games.parquet','p':r['brier_p_used'],'p_used':r['brier_p_used'],**r}
        results.append(rec)
        print(rec['cell_id'],'n',r['n'],'dates',r['n_dates'],'brier base/model',round(r['loss_base_brier'],5),round(r['loss_model_brier'],5),'delta',round(r['brier_mean_delta'],6),'p',r['brier_p_used'])

# ---------------- DuckDB odds_hist NBA prop market microstructure ----------------
print('building DuckDB odds_hist NBA prop features')
abbr2name={'ATL':'Atlanta Hawks','BOS':'Boston Celtics','BKN':'Brooklyn Nets','CHA':'Charlotte Hornets','CHI':'Chicago Bulls','CLE':'Cleveland Cavaliers','DAL':'Dallas Mavericks','DEN':'Denver Nuggets','DET':'Detroit Pistons','GS':'Golden State Warriors','HOU':'Houston Rockets','IND':'Indiana Pacers','LAC':'Los Angeles Clippers','LAL':'Los Angeles Lakers','MEM':'Memphis Grizzlies','MIA':'Miami Heat','MIL':'Milwaukee Bucks','MIN':'Minnesota Timberwolves','NO':'New Orleans Pelicans','NY':'New York Knicks','OKC':'Oklahoma City Thunder','ORL':'Orlando Magic','PHI':'Philadelphia 76ers','PHX':'Phoenix Suns','POR':'Portland Trail Blazers','SAC':'Sacramento Kings','SA':'San Antonio Spurs','TOR':'Toronto Raptors','UTAH':'Utah Jazz','WSH':'Washington Wizards'}
con=sqlite3.connect('file:data/odds_hist.db?mode=ro',uri=True); con.execute('PRAGMA query_only=ON')
ev=pd.read_sql_query("select * from events where sport='basketball_nba'",con)
pl=pd.read_sql_query("select event_id,commence_time,snapshot_ts,book,market,player,line,over_price,under_price from prop_lines where sport='basketball_nba'",con)
print('odds_hist rows loaded',len(pl))
ev['commence_dt']=pd.to_datetime(ev.commence_time,utc=True); ev['local_date']=(ev.commence_dt-pd.Timedelta(hours=5)).dt.strftime('%Y-%m-%d')
ng2=pd.read_parquet('research/freebuff_runs/fbq950_work/bundle/nba_games.parquet')
ng2=ng2[(ng2.date>='2023-10-01')&(ng2.date<='2026-07-01')].copy()
ng2['home_full']=ng2.home.map(abbr2name); ng2['away_full']=ng2.away.map(abbr2name); ng2['date_s']=ng2.date.astype(str)
mm=ev.merge(ng2[['gid','date_s','home_full','away_full']],left_on=['home','away'],right_on=['home_full','away_full'],how='inner')
mm['dd']=(pd.to_datetime(mm.date_s)-pd.to_datetime(mm.local_date)).dt.days.abs()
def pick_gid(x):
    x=x[x.dd<=2]
    if len(x)==0: return None
    md=x.dd.min(); cand=x[x.dd==md].gid.astype(str).unique()
    return cand[0] if len(cand)==1 else None
em=mm.groupby('event_id').apply(pick_gid,include_groups=False).rename('gid').reset_index()
print('event->gid mapped',em.gid.notna().sum(),'of',len(ev))
pl=pl.merge(ev[['event_id','commence_dt']],on='event_id',how='left')
pl['snapshot_dt']=pd.to_datetime(pl.snapshot_ts,utc=True)
pl=pl[pl.snapshot_dt<pl.commence_dt].copy()
# normalize prices to implied; guard invalid
def am2imp(x):
    x=pd.to_numeric(x,errors='coerce'); out=np.where(x>0,100.0/(x+100.0),(-x)/((-x)+100.0)); out=np.where((x==0)|(~np.isfinite(out))|(out<=0)|(out>=1),np.nan,out); return out
pl['io']=am2imp(pl.over_price); pl['iu']=am2imp(pl.under_price)
pl=pl.dropna(subset=['io','iu'])
pl['overround']=pl.io+pl.iu
pl['p_over']=pl.io/pl.overround
pl['snap']=pl.snapshot_dt
# per event/market/book/player/line open and close snapshots
pl=pl.sort_values(['event_id','market','player','line','book','snap'])
# close per book
close=pl.groupby(['event_id','market','player','line','book'],as_index=False).tail(1).copy()
open_=pl.groupby(['event_id','market','player','line','book'],as_index=False).head(1).copy()
# aggregate per event/market: close vig median; dispersion across books at player/line; steam
close_vig=close.groupby(['event_id','market'],as_index=False).agg(prop_vig=('overround',lambda x: float(np.median(x)-1.0)))
disp_p=close.groupby(['event_id','market','player','line'],as_index=False).agg(p_over_std=('p_over',lambda x: float(np.std(x)) if len(x)>=2 else np.nan),p_over_close=('p_over','median'))
disp=disp_p.groupby(['event_id','market'],as_index=False).agg(prop_dispersion=('p_over_std','mean'))
# close/open median p_over by event/market/player/line
clp=close.groupby(['event_id','market','player','line'],as_index=False).p_over.median().rename(columns={'p_over':'p_close'})
opp=open_.groupby(['event_id','market','player','line'],as_index=False).p_over.median().rename(columns={'p_over':'p_open'})
st=clp.merge(opp,on=['event_id','market','player','line'],how='inner'); st['move']=st.p_close-st.p_open
steam=st.groupby(['event_id','market'],as_index=False).agg(prop_steam=('move','mean'))
# line-specific steam optional not used
feat_ev=close_vig.merge(disp,on=['event_id','market'],how='left').merge(steam,on=['event_id','market'],how='left')
print('feature events',len(feat_ev),'coverage',feat_ev.notna().mean().to_dict())
# hist legs NBA
hl=pd.read_parquet('research/freebuff_runs/fbq950_work/hist_legs.parquet')
hn=hl[hl.sport=='NBA'].copy(); hn['gid_s']=hn.gid.astype(str); em['gid_s']=em.gid.astype(str)
hn=hn.merge(em[['gid_s','event_id']].dropna(),on='gid_s',how='left')
mkmap={'pts':'player_points','reb':'player_rebounds','ast':'player_assists','tpm':'player_threes'}
hn['market_long']=hn.market.map(mkmap)
hn=hn.merge(feat_ev,left_on=['event_id','market_long'],right_on=['event_id','market'],how='left',suffixes=('','_mkt'))
# aligned steam
hn['steam_aligned']=np.where(hn.side.astype(str).str.upper()=='YES',hn.prop_steam,-hn.prop_steam)
for c in ['prop_vig','prop_dispersion','steam_aligned']:
    print(c,'nonnull',hn[c].notna().sum(),'of',len(hn),'uniq gids',hn.loc[hn[c].notna(),'gid'].nunique())
duck_feats=[
 ('odds_nba_prop_vig','prop_vig','NBA player-prop market mixture vig (median overround-1 at latest pregame snapshot across books at event/market); source data/odds_hist.db prop_lines columns snapshot_ts,commence_time,book,market,player,line,over_price,under_price'),
 ('odds_nba_prop_dispersion','prop_dispersion','NBA player-prop cross-book dispersion of de-vigged over probability at latest snapshot (avg within player/line std across books); source data/odds_hist.db prop_lines columns snapshot_ts,book,over_price,under_price,market,player,line'),
 ('odds_nba_prop_steam_aligned','steam_aligned','NBA player-prop consensus de-vig over-prob movement latest-minus-earliest snapshot at event/market averaged across players, aligned to leg side (+YES/-NO); source data/odds_hist.db prop_lines snapshot_ts,commence_time,over_price,under_price'),
]
for fname,col,desc in duck_feats:
    d=hn.copy(); d['feature']=d[col]; d['y']=d.hit.astype(float); d['p_fair']=d.fair.astype(float)
    d['season']=d.season.astype(str); d['date']=d.date.astype(str); d['game_cluster']=d.gid.astype(str)
    r=wf_eval(d,'feature',None,{'wf_mode':'season'})
    if r is None: print('none',fname); continue
    rec={'cell_id':f'FEAT_{fname}','family':'feature','kind':'wf_feature','feature_name':fname,'market':'NBA_props',
         'description':desc,'test':'NBA hist_legs 2023-24..2025-26; expanding-season WF OOS (train prior seasons, test next season; zero event overlap), logistic baseline logit(fair) vs +standardized feature; clusters=game/date',
         'seasons':'2023-24..2025-26','source':'data/odds_hist.db (SQLite read-only) + hist_legs.parquet','p':r['logloss_p_used'],'p_used':r['logloss_p_used'],**r}
    results.append(rec)
    print(rec['cell_id'],'n',r['n'],'dates',r['n_dates'],'logloss base/model',round(r['loss_base_logloss'],5),round(r['loss_model_logloss'],5),'delta',round(r['logloss_mean_delta'],6),'p',r['logloss_p_used'])

json.dump({'results':results,'meta':{'n_results':len(results),'n_candidates':8+3,'seed':SEED}},open(W+'feature_discovery.json','w'),indent=2,default=str)
print('saved feature_discovery.json n=',len(results))
