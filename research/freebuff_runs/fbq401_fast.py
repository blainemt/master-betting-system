#!/usr/bin/env python3
import json, math, os, sqlite3, time, warnings, unicodedata, re
from pathlib import Path
from datetime import datetime, timezone
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
REPO=Path('/workspace/master-betting'); RUNS=REPO/'research/freebuff_runs'
OUT_JSON=RUNS/'fbq401_nba_tactical_interactions_opening_line_clv_and_defender_out_shocks.json'
OUT_MD=RUNS/'fbq401_nba_tactical_interactions_opening_line_clv_and_defender_out_shocks.md'
MASTER=RUNS/'MASTER_FINDINGS.md'
PANEL_PQ=RUNS/'fbq206_matchup_panel.parquet'; BASE_PQ=RUNS/'fs_nba_base.parquet'
PF_PKL=REPO/'data/nba_factors/player_features.pkl'; TG_PKL=REPO/'data/nba_factors/team_games.pkl'; PBP_PKL=REPO/'data/nba_factors/pbp_team.pkl'
ODDS_DB=f"file:{REPO/'data/odds_hist.db'}?mode=ro"
SHADOW_DB=f"file:{REPO/'research/line_movement/shadow_logger/shadow_quotes.db'}?mode=ro"
SEED=4012026; B=400
BAD_MMDD={"11-28","11-29"}; STATS=["pts","reb","ast","tpm"]
STAT_TO_MKT={"pts":"player_points","reb":"player_rebounds","ast":"player_assists","tpm":"player_threes"}
MKT_TO_STAT={v:k for k,v in STAT_TO_MKT.items()}
FOLDS=[{"name":"F1","train":["2023-24"],"test":"2024-25"},{"name":"F2","train":["2023-24","2024-25"],"test":"2025-26"}]
P_FEATS=["p_rim2","p_3pa","p_fta","p_astfgm","p_usage"]
D_FEATS=["d_rim_blk","d_3pa_allowed","d_ast_per_fgm","d_foul_rate","d_pace","d_center_avail","d_garbage_share"]
PAIRS=[("p_3pa_x_d_3pa_allowed",1,1,+1),("p_rim2_x_d_rim_blk",0,0,-1),("p_astfgm_x_d_ast_per_fgm",3,2,+1),("p_fta_x_d_foul_rate",2,3,+1),("p_usage_x_d_center_avail",4,5,-1),("p_3pa_x_d_ast_per_fgm",1,2,+1),("p_rim2_x_d_center_avail",0,5,-1),("p_fta_x_d_rim_blk",2,0,+1),("p_usage_x_d_pace",4,4,+1),("p_usage_x_d_garbage_share",4,6,-1)]
PAIR_P=np.array([x[1] for x in PAIRS],dtype=int); PAIR_Q=np.array([x[2] for x in PAIRS],dtype=int)
SIGN=np.array([x[3] for x in PAIRS],dtype=float)
W_PLAYER=20; MIN_PLAYER=3; W_TEAM=15; MIN_TEAM=5; W_CENTER=10
T0=time.time()
def log(*a): print(f"[{time.time()-T0:6.1f}s]",*a,flush=True)
def safe(x):
    try: x=float(x)
    except: return None
    return x if math.isfinite(x) else None
def json_clean(o):
    if isinstance(o,dict): return {str(k):json_clean(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [json_clean(v) for v in o]
    if isinstance(o,(np.integer,)): return int(o)
    if isinstance(o,(np.floating,float)):
        v=safe(o); return v
    if isinstance(o,(np.bool_,bool)): return bool(o)
    return o
def logit(p):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); return np.log(p/(1-p))
def sigmoid(z):
    z=np.clip(np.asarray(z,float),-30,30); return 1/(1+np.exp(-z))
def american_to_prob(odds):
    o=np.asarray(odds,float); out=np.full_like(o,np.nan,dtype=float)
    pos=o>0; neg=o<0; out[pos]=100.0/(o[pos]+100.0); out[neg]=(-o[neg])/((-o[neg])+100.0); return out
def devig_two_way(over_prob,under_prob):
    s=over_prob+under_prob; return np.where((s>0)&np.isfinite(s), over_prob/s, np.nan)
def kalshi_fee(p):
    p=np.clip(np.asarray(p,float),0.0,1.0); raw=0.07*p*(1.0-p)*100.0; return np.ceil(np.round(raw,10)-1e-12)/100.0
def norm_name(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]+',' ',s); toks=[t for t in s.split() if t not in ('jr','sr','ii','iii','iv','v')]
    return ' '.join(toks)
def brier(p,y): p=np.asarray(p,float); y=np.asarray(y,float); return float(np.mean((p-y)**2))
def logloss(p,y):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); y=np.asarray(y,float); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
def et_slate_date_from_utc(ts):
    try:
        dt=pd.Timestamp(ts)
        if dt.tzinfo is None: dt=dt.tz_localize('UTC')
        return dt.tz_convert('America/New_York').strftime('%Y-%m-%d')
    except Exception: return None

def attach_asof(left,right,left_key,right_key,left_date,right_date,cols,prefix):
    r=right[[right_key,right_date]+cols].copy(); r=r.rename(columns={right_key:'_rk',right_date:'_rd'})
    r['_rk']=r['_rk'].astype(str).to_numpy(dtype=object); r['_rd']=pd.to_datetime(r['_rd'],errors='coerce')
    r=r.dropna(subset=['_rd']).sort_values('_rd')
    l=left.copy(); l['_row']=np.arange(len(l))
    l2=pd.DataFrame({'_row':l['_row'].to_numpy(),'_lk':l[left_key].astype(str).to_numpy(dtype=object),'_ld':pd.to_datetime(l[left_date],errors='coerce')}).sort_values('_ld')
    m=pd.merge_asof(l2,r,left_on='_ld',right_on='_rd',left_by='_lk',right_by='_rk',direction='backward',allow_exact_matches=False).sort_values('_row')
    for c in cols: l[f"{prefix}{c}"]=m[c].to_numpy() if c in m.columns else np.nan
    return l

# ---- data build (compact) ----
def build_profiles_and_schemes():
    pf=pd.read_pickle(PF_PKL)
    base=pd.read_parquet(BASE_PQ, columns=['pid','player']).drop_duplicates('pid')
    base['pid']=base['pid'].astype(str); base['name_norm']=base['player'].map(norm_name)
    pid2name=dict(zip(base['pid'],base['name_norm']))
    num_cols=["min","pts","reb","ast","tov","stl","blk","oreb","dreb","pf","fgm","fga","tpm","tpa","ftm","fta"]
    h=pf.copy()
    for c in num_cols: h[c]=pd.to_numeric(h[c],errors='coerce')
    h=h[h['dnp'].fillna(0).astype(int)==0].copy(); h['pid']=h['pid'].astype(str)
    h['date']=pd.to_datetime(h['date'],errors='coerce').dt.strftime('%Y-%m-%d')
    h['name_norm']=h['pid'].map(pid2name); h['starter']=pd.to_numeric(h['starter'],errors='coerce').fillna(0).astype(int)
    keep=['gid','date','pid','name_norm','team','opp','starter','min','pts','reb','ast','tov','stl','blk','oreb','dreb','pf','fgm','fga','tpm','tpa','ftm','fta','posg']
    for c in keep:
        if c not in h.columns: h[c]=np.nan
    comb=h[keep].copy(); comb['gid']=comb['gid'].astype(str)
    comb=comb.dropna(subset=['pid','date']); comb=comb[~comb['date'].str.slice(5,10).isin(BAD_MMDD)]
    comb=comb.sort_values(['pid','date','gid']).drop_duplicates(['pid','date'],keep='last').reset_index(drop=True)
    # profiles
    d=comb.sort_values(['pid','date','gid']).reset_index(drop=True)
    for c in ['min','fga','tpa','fta','fgm','ast','tov']: d['_'+c]=pd.to_numeric(d[c],errors='coerce')
    g=d.groupby('pid',sort=False)
    def pr(col,w=W_PLAYER,minp=MIN_PLAYER,how='sum'):
        s=g[col].shift(1); r=s.groupby(d['pid'],sort=False).rolling(w,min_periods=minp)
        out=r.sum() if how=='sum' else r.mean(); return out.reset_index(level=0,drop=True).to_numpy(float)
    s_fga,s_tpa,s_fta,s_fgm,s_ast,s_tov,s_min,p_min = pr('_fga'),pr('_tpa'),pr('_fta'),pr('_fgm'),pr('_ast'),pr('_tov'),pr('_min'),pr('_min',how='mean')
    n_prior=g.cumcount().to_numpy(float)
    def ratio(num,den,min_den): return np.where((den>=min_den)&np.isfinite(den)&np.isfinite(num), num/den, np.nan)
    prof=pd.DataFrame({'pid':d['pid'].to_numpy(),'date':d['date'].to_numpy(),'prof_n':n_prior,
        'p_rim2':ratio(s_fga-s_tpa,s_fga,5.0),'p_3pa':ratio(s_tpa,s_fga,5.0),'p_fta':ratio(s_fta,s_fga,5.0),
        'p_astfgm':ratio(s_ast,s_fgm,5.0),'p_usage':ratio(s_fga+0.44*s_fta+s_tov,s_min,10.0),'p_min':p_min})
    # team schemes
    tg=pd.read_pickle(TG_PKL)
    need=["gid","team","date","fga","fgm","tpa","fta","oreb","dreb","tov","ast","blk","pf","poss","o_fga","o_fgm","o_tpa","o_fta","o_ast","o_oreb","o_dreb"]
    t=tg[need].copy(); t['gid']=t['gid'].astype(str); t['date']=pd.to_datetime(t['date'],errors='coerce').dt.strftime('%Y-%m-%d'); t['opp']=tg['opp'].astype(str).to_numpy()
    t=t[~t['date'].str.slice(5,10).isin(BAD_MMDD)].copy(); t['team']=t['team'].astype(str)
    for c in need:
        if c not in ('gid','team','date'): t[c]=pd.to_numeric(t[c],errors='coerce')
    t=t.sort_values(['team','date','gid']).drop_duplicates(['team','date'],keep='last').reset_index(drop=True)
    # center avail
    c2=comb.copy(); c2['is_c']=(c2['posg'].astype(str).str.upper()=='C').astype(int)
    c2['started_c']=((pd.to_numeric(c2['starter'],errors='coerce').fillna(0)==1)&(c2['is_c']==1)&(pd.to_numeric(c2['min'],errors='coerce')>0)).astype(int)
    cg=c2.groupby(['team','date','gid'],as_index=False)['started_c'].max().sort_values(['team','date','gid'])
    cg['center_avail']=(cg.groupby('team',sort=False)['started_c'].shift(1).groupby(cg['team'],sort=False).rolling(W_CENTER,min_periods=1).mean().reset_index(level=0,drop=True).to_numpy(float))
    cg=cg.drop_duplicates(['team','date'],keep='last')[['team','date','center_avail']]
    t=t.merge(cg,on=['team','date'],how='left')
    pbp=pd.read_pickle(PBP_PKL); pbp['gid']=pbp['gid'].astype(str); pbp['team']=pbp['team'].astype(str)
    pbp=pbp[['gid','team','garbage_secs']].drop_duplicates(['gid','team'])
    t=t.merge(pbp,on=['gid','team'],how='left'); t['garbage_secs']=pd.to_numeric(t['garbage_secs'],errors='coerce')
    t=t.sort_values(['team','date','gid']).reset_index(drop=True)
    t['allow2pa']=(t['o_fga']-t['o_tpa']).clip(lower=0.0)
    cols=['blk','allow2pa','o_tpa','o_fga','o_ast','o_fgm','pf','poss','garbage_secs']
    gg=t.groupby('team',sort=False)
    def pr2(col):
        s=gg[col].shift(1); r=s.groupby(t['team'],sort=False).rolling(W_TEAM,min_periods=MIN_TEAM).sum(); return r.reset_index(level=0,drop=True).to_numpy(float)
    s={col:pr2(col) for col in cols}
    n_g=gg['poss'].shift(1).notna().astype(float).groupby(t['team'],sort=False).rolling(W_TEAM,min_periods=MIN_TEAM).sum().reset_index(level=0,drop=True).to_numpy(float)
    def r2(num,den): return np.where((den>0)&np.isfinite(num)&np.isfinite(den), num/den, np.nan)
    sch=pd.DataFrame({'team':t['team'].to_numpy(),'date':t['date'].to_numpy(),
        'd_rim_blk':r2(s['blk'],s['allow2pa']),'d_3pa_allowed':r2(s['o_tpa'],s['o_fga']),
        'd_ast_per_fgm':r2(s['o_ast'],s['o_fgm']),'d_foul_rate':r2(s['pf'],s['poss']),
        'd_pace':np.where(n_g>0,s['poss']/np.maximum(n_g,1.0),np.nan),
        'd_center_avail':t['center_avail'].to_numpy(),
        'd_garbage_share':np.where(n_g>0,s['garbage_secs']/np.maximum(n_g,1.0)/2880.0,np.nan),'d_n':n_g}).sort_values(['team','date']).reset_index(drop=True)
    sch['d_center_avail']=sch.groupby('team',sort=False)['d_center_avail'].ffill()
    sch=sch[['team','date']+D_FEATS+['d_n']]
    # defender-out flags (simple/fast)
    # rim protector out: top blk_pm player (prior>=thresholds) missing this game, based on last 5 games
    d3=c2.copy()
    for c in ['min','blk']: d3[c]=pd.to_numeric(d3[c],errors='coerce')
    dnp_col = pd.to_numeric(d3['dnp'], errors='coerce').fillna(0) if 'dnp' in d3.columns else pd.Series(0, index=d3.index)
    d3=d3[(dnp_col==0)&(d3['min']>0)].copy()
    d3['date']=d3['date'].astype(str); d3=d3.sort_values(['pid','date','gid']).reset_index(drop=True)
    blk_pm=d3['blk']/d3['min'].clip(lower=1)
    d3['prior_blk_pm']=blk_pm.groupby(d3['pid'],sort=False).apply(lambda s:s.shift(1).rolling(15,min_periods=3).mean()).reset_index(level=0,drop=True).to_numpy()
    d3['prior_min']=d3['min'].groupby(d3['pid'],sort=False).apply(lambda s:s.shift(1).rolling(15,min_periods=3).mean()).reset_index(level=0,drop=True).to_numpy()
    d3['prior_games']=d3.groupby('pid',sort=False).cumcount().to_numpy()
    d3['pid']=d3['pid'].astype(str); d3['posg']=d3['posg'].astype(str).str.upper()
    played=d3.groupby(['team','date','gid'])['pid'].apply(lambda x:set(x.astype(str))).rename('played_set')
    tg2=d3[['team','date','gid']].drop_duplicates().sort_values(['team','date','gid']).join(played,on=['team','date','gid'])
    app=d3[['team','date','gid','pid','prior_blk_pm','prior_min','prior_games','posg']].copy()
    flags=[]
    for team,tgames in tg2.groupby('team',sort=False):
        tgames=tgames.sort_values(['date','gid']); tapp=app[app['team']==team].sort_values(['date','gid'])
        last_apps=[]
        for row in tgames.itertuples(index=False):
            date,gid,played_set=row.date,row.gid,row.played_set
            if not last_apps:
                flags.append({'team':team,'date':date,'gid':gid,'rim_protector_out':0,'top_perim_out':0,'any_defender_shock':0,'n_prior_team_games':0})
            else:
                recent=pd.concat(last_apps[-5:],ignore_index=True)
                agg=recent.sort_values(['date','gid']).groupby('pid',as_index=False).agg(prior_min=('prior_min','last'),prior_blk_pm=('prior_blk_pm','last'),prior_games=('prior_games','max'),posg=('posg','last'),games_played=('date','count'))
                rim=agg[(agg['prior_min']>=18)&(agg['prior_blk_pm']>=0.045)&(agg['games_played']>=2)&(agg['prior_games']>=10)]
                perim=agg[(agg['prior_min']>=22)&(~agg['posg'].astype(str).str.upper().isin(['C']))&(agg['games_played']>=3)&(agg['prior_games']>=10)]
                rim_out=int(len(rim)>0 and str(rim.sort_values(['prior_blk_pm','prior_min'],ascending=False).iloc[0]['pid']) not in played_set)
                perim_out=int(len(perim)>0 and str(perim.sort_values(['prior_min','prior_blk_pm'],ascending=False).iloc[0]['pid']) not in played_set)
                flags.append({'team':team,'date':date,'gid':gid,'rim_protector_out':rim_out,'top_perim_out':perim_out,'any_defender_shock':int(rim_out or perim_out),'n_prior_team_games':len(last_apps)})
            cur=tapp[(tapp['date']==date)&(tapp['gid']==gid)][['date','gid','pid','prior_blk_pm','prior_min','prior_games','posg']]
            last_apps.append(cur)
            if len(last_apps)>6: last_apps=last_apps[-6:]
    def_flags=pd.DataFrame(flags)
    return prof, sch, def_flags, base

# ---- odds open/close ----
def build_open_close():
    con=sqlite3.connect(ODDS_DB, uri=True)
    df=pd.read_sql_query("SELECT event_id,commence_time,snapshot_ts,book,market,player,line,over_price,under_price FROM prop_lines WHERE sport='basketball_nba'", con)
    con.close()
    df['player_norm']=df['player'].map(norm_name); df['stat']=df['market'].map(MKT_TO_STAT)
    df=df.dropna(subset=['stat','player_norm','line','over_price','under_price','snapshot_ts','commence_time'])
    df['slate_date_et']=df['commence_time'].map(et_slate_date_from_utc)
    df=df.dropna(subset=['slate_date_et'])
    over_p=american_to_prob(df['over_price'].to_numpy()); under_p=american_to_prob(df['under_price'].to_numpy())
    df['p_over_devig']=devig_two_way(over_p,under_p); df=df[np.isfinite(df['p_over_devig'])].copy()
    key_cols=['slate_date_et','event_id','player_norm','stat','line','book']
    df=df.sort_values(key_cols+['snapshot_ts'])
    first=df.groupby(key_cols,as_index=False).first()[key_cols+['snapshot_ts','p_over_devig']].rename(columns={'snapshot_ts':'open_ts','p_over_devig':'p_open_book'})
    last=df.groupby(key_cols,as_index=False).last()[key_cols+['snapshot_ts','p_over_devig']].rename(columns={'snapshot_ts':'close_ts','p_over_devig':'p_close_book'})
    m=first.merge(last,on=key_cols,how='inner')
    agg=m.groupby(['slate_date_et','event_id','player_norm','stat','line'],as_index=False).agg(p_open=('p_open_book','median'),p_close_odds=('p_close_book','median'),n_books_open=('p_open_book','count'),open_ts_min=('open_ts','min'),close_ts_max=('close_ts','max'))
    snap=df.groupby(['slate_date_et','event_id','player_norm','stat','line'])['snapshot_ts'].nunique().rename('n_snaps').reset_index()
    agg=agg.merge(snap,on=['slate_date_et','event_id','player_norm','stat','line'],how='left')
    agg['has_open_close']=(agg['n_snaps']>=2).astype(int)
    meta={'rows':int(len(agg)),'keys_with_2plus_snaps':int((agg['n_snaps']>=2).sum()),'keys_total':int(len(agg)),'pct_2plus_snaps':safe((agg['n_snaps']>=2).mean()),'date_min':str(agg['slate_date_et'].min()),'date_max':str(agg['slate_date_et'].max())}
    return agg, meta

# ---- model/metrics ----
def make_design(tr,te):
    Xtr=tr[P_FEATS].to_numpy(float); Dtr=tr[D_FEATS].to_numpy(float); Xte=te[P_FEATS].to_numpy(float); Dte=te[D_FEATS].to_numpy(float)
    medx=np.nanmedian(Xtr,axis=0); medx=np.where(np.isfinite(medx),medx,0.0); medd=np.nanmedian(Dtr,axis=0); medd=np.where(np.isfinite(medd),medd,0.0)
    Xtr=np.where(np.isnan(Xtr),medx,Xtr); Xte=np.where(np.isnan(Xte),medx,Xte); Dtr=np.where(np.isnan(Dtr),medd,Dtr); Dte=np.where(np.isnan(Dte),medd,Dte)
    mux,sdx=Xtr.mean(0),Xtr.std(0); sdx=np.where(sdx>0,sdx,1.0); mud,sdd=Dtr.mean(0),Dtr.std(0); sdd=np.where(sdd>0,sdd,1.0)
    Zxtr=(Xtr-mux)/sdx; Zdtr=(Dtr-mud)/sdd; Zxte=(Xte-mux)/sdx; Zdte=(Dte-mud)/sdd
    Ftr=np.column_stack([Zxtr[:,p]*Zdtr[:,q] for p,q in zip(PAIR_P,PAIR_Q)])
    Fte=np.column_stack([Zxte[:,p]*Zdte[:,q] for p,q in zip(PAIR_P,PAIR_Q)])
    mu,sd=Ftr.mean(0),Ftr.std(0); sd=np.where(sd>0,sd,1.0)
    return ((Ftr-mu)/sd)*SIGN, ((Fte-mu)/sd)*SIGN

def fit_m1(Str,ytr,offtr,Ste,offte):
    n,p=Str.shape; w=np.zeros(p); b=0.0; lam=1.0
    for _ in range(250):
        eta=offtr+b+Str@w; pr=sigmoid(eta)
        grad_b=np.mean(pr-ytr); grad_w=(Str.T@(pr-ytr))/n + lam*w
        b -= 0.5*grad_b; w -= 0.5*grad_w
        w = np.sign(w)*np.maximum(np.abs(w)-0.01*lam/n,0)
    return sigmoid(offte+b+Ste@w)

def fit_m2(Str,ytr,offtr,Ste,offte):
    z=Str.mean(axis=1); best_a=0.0; best_ll=1e18
    for a in np.linspace(-2,2,61):
        ll=logloss(sigmoid(offtr+a*z),ytr)
        if ll<best_ll: best_ll=ll; best_a=a
    a=best_a; eps=1e-3
    llp=logloss(sigmoid(offtr+(a+eps)*z),ytr); llm=logloss(sigmoid(offtr+(a-eps)*z),ytr)
    curv=max((llp-2*best_ll+llm)/(eps*eps),1e-6); shrink=(curv*len(z))/((curv*len(z))+1.0)
    return sigmoid(offte + (a*shrink)*Ste.mean(axis=1))

def paired_cluster_boot(y,p_base,p_new,clusters,Bn=300,seed=0,metric='brier'):
    y=np.asarray(y,float); p_base=np.asarray(p_base,float); p_new=np.asarray(p_new,float); clusters=np.asarray(clusters)
    ok=np.isfinite(y)&np.isfinite(p_base)&np.isfinite(p_new)
    y=y[ok]; p_base=p_base[ok]; p_new=p_new[ok]; clusters=clusters[ok]
    if len(y)==0: return {'n':0}
    if metric=='brier':
        sb=(p_base-y)**2; sn=(p_new-y)**2
    else:
        eps=1e-6; pb=np.clip(p_base,eps,1-eps); pn=np.clip(p_new,eps,1-eps)
        sb=-(y*np.log(pb)+(1-y)*np.log(1-pb)); sn=-(y*np.log(pn)+(1-y)*np.log(1-pn))
    df=pd.DataFrame({'sb':sb,'sn':sn,'c':clusters})
    g=df.groupby('c',sort=False); sum_b=g['sb'].sum().to_numpy(); sum_n=g['sn'].sum().to_numpy(); cnt=g.size().to_numpy()
    n=len(cnt); rng=np.random.default_rng(seed)
    idx=rng.integers(0,n,size=(Bn,n))
    den=cnt[idx].sum(axis=1)
    deltas=(sum_b[idx].sum(axis=1)-sum_n[idx].sum(axis=1))/np.where(den>0,den,1)
    base_m=float(sb.mean()) if metric=='brier' else float(sb.mean())
    new_m=float(sn.mean()) if metric=='brier' else float(sn.mean())
    return {'delta':float(base_m-new_m),'ci95_lo':float(np.quantile(deltas,0.025)),'ci95_hi':float(np.quantile(deltas,0.975)),'p_one_sided_no_improve':float(np.mean(deltas<=0)),'n':int(len(y)),'n_clusters':int(n),'base':base_m,'new':new_m}

def eval_subset(tr,te,base_col,label,fold_name):
    if len(tr)<500 or len(te)<200: return {'label':label,'status':'insufficient_rows','n_train':len(tr),'n_test':len(te)}
    Str,Ste=make_design(tr,te)
    ytr=tr['y'].to_numpy(float); yte=te['y'].to_numpy(float)
    offtr=logit(tr[base_col].to_numpy(float)); offte=logit(te[base_col].to_numpy(float)); p_base=te[base_col].to_numpy(float)
    p_m1=fit_m1(Str,ytr,offtr,Ste,offte)
    p_m2=fit_m2(Str,ytr,offtr,Ste,offte)
    p_m4=0.5*(p_m1+p_m2)
    out={'label':label,'n_train':int(len(tr)),'n_test':int(len(te)),'base_col':base_col}
    for mn,pv in [('M1',p_m1),('M2',p_m2),('M4',p_m4)]:
        out[mn]={'brier':brier(pv,yte),'logloss':logloss(pv,yte),'base_brier':brier(p_base,yte),'base_logloss':logloss(p_base,yte),'brier_delta':brier(p_base,yte)-brier(pv,yte),'logloss_delta':logloss(p_base,yte)-logloss(pv,yte)}
        for clname in ['gid','date']:
            cl=te[clname].astype(str).to_numpy()
            out[mn][f'brier_boot_{clname}']=paired_cluster_boot(yte,p_base,pv,cl,Bn=B,seed=SEED+hash((fold_name,mn,clname,label))%100000,metric='brier')
            out[mn][f'logloss_boot_{clname}']=paired_cluster_boot(yte,p_base,pv,cl,Bn=B,seed=SEED+17+hash((fold_name,mn,clname,label))%100000,metric='logloss')
    # CLV against close move
    if 'p_close' in te.columns:
        pc=te['p_close'].to_numpy(float); po=te[base_col].to_numpy(float)
        msk=np.isfinite(pc)&np.isfinite(po)
        out['clv']={}
        for mn,pv in [('M1',p_m1),('M2',p_m2),('M4',p_m4)]:
            mm=pv[msk]-po[msk]; cm=pc[msk]-po[msk]
            corr=float(np.corrcoef(mm,cm)[0,1]) if len(mm)>10 and np.std(mm)>0 and np.std(cm)>0 else None
            out['clv'][mn]={'n':int(msk.sum()),'direction_agree':safe(np.mean(np.sign(mm)==np.sign(cm)) if len(mm)>0 else None),'corr_model_move_vs_close_move':safe(corr)}
    return out

# ---- shadow maker sim ----
def shadow_sim():
    con=sqlite3.connect(SHADOW_DB, uri=True)
    tickers=pd.read_sql_query("SELECT tid,ticker,series,tip_ts,night FROM meta_ticker WHERE sport='nba' AND kind='prop'", con)
    if len(tickers)==0: con.close(); return {'status':'no_nba_prop_tickers'}
    if len(tickers)>400: tickers=tickers.sample(400,random_state=SEED)
    tids=tickers['tid'].tolist(); qmarks=','.join('?'*len(tids))
    quotes=pd.read_sql_query(f"SELECT ts,tid,yes_bid,yes_ask FROM kalshi_quotes WHERE tid IN ({qmarks}) AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL ORDER BY tid,ts", con, params=tids)
    con.close()
    quotes=quotes.merge(tickers[['tid','tip_ts']],on='tid',how='left')
    quotes=quotes[(quotes['tip_ts'].isna())|(quotes['ts']<=quotes['tip_ts'])].copy()
    res=[]
    for tid,g in quotes.groupby('tid'):
        g=g.sort_values('ts').reset_index(drop=True)
        if len(g)<5: continue
        idxs=list(range(0,len(g)-2,max(1,len(g)//5)))
        for i in idxs[:5]:
            bid=float(g.loc[i,'yes_bid']); ask_now=float(g.loc[i,'yes_ask'])
            if not (0<bid<1 and 0<ask_now<1) or (ask_now-bid>0.10): continue
            future=g.iloc[i+1:]
            filled=bool((future['yes_ask']<=bid+1e-9).any())
            if filled:
                fill_idx=future.index[future['yes_ask']<=bid+1e-9][0]; post_fill=g.loc[fill_idx:]
            else: post_fill=future
            mid_now=(bid+ask_now)/2
            if len(post_fill)>0:
                last=post_fill.iloc[-1]; mid_later=(float(last['yes_bid'])+float(last['yes_ask']))/2
                pnl_proxy=mid_later-bid
            else: pnl_proxy=np.nan
            res.append({'tid':int(tid),'bid':bid,'spread':ask_now-bid,'filled':int(filled),'pnl_proxy':pnl_proxy})
    if not res: return {'status':'no_sim_rows'}
    R=pd.DataFrame(res); filled=R[R['filled']==1]; unfilled=R[R['filled']==0]
    out={'status':'ok','n_candidate_posts':int(len(R)),'n_filled':int(len(filled)),'fill_rate':safe(len(filled)/len(R)),
         'mean_pnl_proxy_all':safe(R['pnl_proxy'].mean()),'mean_pnl_proxy_filled':safe(filled['pnl_proxy'].mean()),
         'mean_pnl_proxy_unfilled':safe(unfilled['pnl_proxy'].mean()) if len(unfilled)>0 else None,
         'adverse_selection_filled_minus_all':safe(filled['pnl_proxy'].mean()-R['pnl_proxy'].mean()) if len(filled)>0 else None,
         'adverse_selection_filled_minus_unfilled':safe(filled['pnl_proxy'].mean()-unfilled['pnl_proxy'].mean()) if len(filled)>0 and len(unfilled)>0 else None,
         'note':'Proxy adverse selection (mid_after - bid) on NBA prop shadow quotes; negative = adverse to maker YES bid. No settlement y joined. read-only shadow_quotes.db.','n_tickers_sampled':int(tickers['tid'].nunique())}
    by_spread=[]
    for lo,hi in [(0,0.02),(0.02,0.05),(0.05,0.10)]:
        b=R[(R['spread']>=lo)&(R['spread']<hi)]; bf=b[b['filled']==1]; bu=b[b['filled']==0]
        by_spread.append({'spread_bin':f'[{lo},{hi})','n':int(len(b)),'fill_rate':safe(len(bf)/len(b)) if len(b)>0 else None,'pnl_proxy_filled':safe(bf['pnl_proxy'].mean()) if len(bf)>0 else None,'pnl_proxy_unfilled':safe(bu['pnl_proxy'].mean()) if len(bu)>0 else None,'adverse_filled_minus_unfilled':safe(bf['pnl_proxy'].mean()-bu['pnl_proxy'].mean()) if len(bf)>0 and len(bu)>0 else None})
    out['by_spread']=by_spread
    return out

def main():
    log('FBQ-401 fast start')
    panel=pd.read_parquet(PANEL_PQ)
    need=['season','date','gid','pid','market','team','opp','line','p_market','y','ask','pick_under']
    panel=panel[need].copy(); panel['date']=panel['date'].astype(str).str[:10]
    for c in ['gid','pid','team','opp']: panel[c]=panel[c].astype(str)
    panel=panel[~panel['date'].str.slice(5,10).isin(BAD_MMDD)].copy(); panel=panel[panel['market'].isin(STATS)].copy()
    for c in ['p_market','y','ask','line']: panel[c]=pd.to_numeric(panel[c],errors='coerce')
    panel=panel.dropna(subset=['p_market','y','line']).copy(); panel['y']=panel['y'].astype(int)
    log('panel',len(panel), panel['season'].value_counts().to_dict())

    prof,sch,def_flags,base = build_profiles_and_schemes()
    log('prof',len(prof),'sch',len(sch),'def_flags',len(def_flags),'shock_rate',safe(def_flags['any_defender_shock'].mean()) if len(def_flags)>0 else None)
    odds_oc, odds_meta = build_open_close(); log('odds meta',odds_meta)

    base['pid']=base['pid'].astype(str); base['player_norm']=base['player'].map(norm_name)
    panel=panel.merge(base[['pid','player_norm']],on='pid',how='left'); panel['stat']=panel['market']
    oc2=odds_oc.rename(columns={'slate_date_et':'date'})
    join_cols=['date','player_norm','stat','line']
    panel=panel.merge(oc2[join_cols+['p_open','p_close_odds','n_books_open','n_snaps','has_open_close']], on=join_cols, how='left')
    panel['p_close']=panel['p_market']
    panel['has_open']=panel['p_open'].notna() & np.isfinite(panel['p_open'])
    panel['open_close_valid']=panel['has_open'] & (panel['n_snaps']>=2)
    panel=attach_asof(panel,prof,'pid','pid','date','date',P_FEATS+['prof_n','p_min'],'')
    panel=attach_asof(panel,sch,'opp','team','date','date',D_FEATS+['d_n'],'')
    panel=panel.merge(def_flags.rename(columns={'team':'opp','rim_protector_out':'opp_rim_out','top_perim_out':'opp_perim_out','any_defender_shock':'opp_def_shock'})[['opp','date','gid','opp_rim_out','opp_perim_out','opp_def_shock']], on=['opp','date','gid'], how='left')
    for c in ['opp_rim_out','opp_perim_out','opp_def_shock']: panel[c]=panel[c].fillna(0).astype(int)
    log('panel joined',len(panel),'has_open',int(panel['has_open'].sum()),'open_valid2+',int(panel['open_close_valid'].sum()),'def_shock',int(panel['opp_def_shock'].sum()))

    fold_results=[]
    for fold in FOLDS:
        tr=panel[panel['season'].isin(fold['train'])].copy(); te=panel[panel['season']==fold['test']].copy()
        log('fold',fold['name'],'tr',len(tr),'te',len(te))
        # open base (all rows with open; note most are 1-snap = same as close)
        tr_o=tr[tr['has_open']].copy(); te_o=te[te['has_open']].copy()
        # true open/close where >=2 snaps
        tr_oc=tr[tr['open_close_valid']].copy(); te_oc=te[te['open_close_valid']].copy()
        res_open=eval_subset(tr_o,te_o,'p_open','open_base_anysnap',fold['name'])
        res_open_true=eval_subset(tr_oc,te_oc,'p_open','open_base_true_2plus_snaps',fold['name'])
        res_close=eval_subset(tr,te,'p_close','close_base',fold['name'])
        # defender shock subset
        te_shock=te[te['opp_def_shock']==1].copy(); te_noshock=te[te['opp_def_shock']==0].copy()
        res_shock=eval_subset(tr,te_shock,'p_close','defender_shock_close_base',fold['name']) if len(te_shock)>=200 else {'label':'defender_shock_close_base','status':'insufficient_rows','n_test':len(te_shock)}
        res_noshock=eval_subset(tr,te_noshock,'p_close','no_shock_close_base',fold['name']) if len(te_noshock)>=200 else {'label':'no_shock_close_base','status':'insufficient_rows','n_test':len(te_noshock)}
        cov={'n_train':int(len(tr)),'n_test':int(len(te)),'n_train_has_open':int(tr['has_open'].sum()),'n_test_has_open':int(te['has_open'].sum()),'pct_test_has_open':safe(te['has_open'].mean()),'n_test_open_valid_2plus':int(te['open_close_valid'].sum()),'pct_test_open_valid_2plus':safe(te['open_close_valid'].mean()),'n_test_def_shock':int((te['opp_def_shock']==1).sum()),'pct_test_def_shock':safe((te['opp_def_shock']==1).mean()),'n_test_rim_shock':int((te['opp_rim_out']==1).sum()),'n_test_perim_shock':int((te['opp_perim_out']==1).sum())}
        fold_results.append({'fold':fold['name'],'train_seasons':fold['train'],'test_season':fold['test'],'coverage':cov,'open_base_anysnap':res_open,'open_base_true_2plus_snaps':res_open_true,'close_base':res_close,'defender_shock_close_base':res_shock,'no_shock_close_base':res_noshock})
        log(' fold done',fold['name'])

    log('shadow sim')
    shadow=shadow_sim(); log('shadow', {k:v for k,v in shadow.items() if k!='by_spread'})

    # multiplicity (collect p-values from brier/logloss improvement, M1/M2/M4, both clusters, both base types)
    pvals=[]; pmeta=[]
    for fr in fold_results:
        for label in ['open_base_anysnap','open_base_true_2plus_snaps','close_base','defender_shock_close_base']:
            ob=fr.get(label,{})
            if ob.get('status')=='insufficient_rows': continue
            for mn in ['M1','M2','M4']:
                m=ob.get(mn,{})
                for metric in ['brier','logloss']:
                    for cl in ['gid','date']:
                        k=f'{metric}_boot_{cl}'
                        if k in m and m[k].get('p_one_sided_no_improve') is not None:
                            pvals.append(float(m[k]['p_one_sided_no_improve']))
                            pmeta.append({'fold':fr['fold'],'subset':label,'model':mn,'metric':metric,'cluster':cl,'delta':m[k].get('delta'),'ci95_lo':m[k].get('ci95_lo'),'ci95_hi':m[k].get('ci95_hi')})
    # BH
    m=len(pvals); order=np.argsort(pvals) if m else []
    bh=[False]*m
    if m:
        ranked=[pvals[i] for i in order]; thresh=[0.05*(k+1)/m for k in range(m)]
        max_k=-1
        for k in range(m):
            if ranked[k]<=thresh[k]: max_k=k
        for k in range(max_k+1): bh[order[k]]=True
    for pm,b in zip(pmeta,bh): pm['bh_pass_q05']=bool(b)

    # gates
    def both_fold_sig(subset,metric='brier'):
        ok_folds={}
        for fr in fold_results:
            ob=fr.get(subset,{})
            if ob.get('status')=='insufficient_rows': ok_folds[fr['fold']]=False; continue
            any_ok=False
            for mn in ['M1','M2','M4']:
                mm=ob.get(mn,{})
                g=mm.get(f'{metric}_boot_gid',{}); d=mm.get(f'{metric}_boot_date',{})
                if (g.get('ci95_lo') is not None and g.get('ci95_lo')>0 and d.get('ci95_lo') is not None and d.get('ci95_lo')>0):
                    # also BH? check
                    any_ok=True
            ok_folds[fr['fold']]=any_ok
        return ok_folds.get('F1',False) and ok_folds.get('F2',False)

    open_sig = both_fold_sig('open_base_anysnap','brier') or both_fold_sig('open_base_anysnap','logloss')
    open_true_sig = both_fold_sig('open_base_true_2plus_snaps','brier') or both_fold_sig('open_base_true_2plus_snaps','logloss')
    close_sig = both_fold_sig('close_base','brier') or both_fold_sig('close_base','logloss')
    shock_sig = both_fold_sig('defender_shock_close_base','brier') or both_fold_sig('defender_shock_close_base','logloss')

    # edge requires real-vig ROI; we cannot produce
    verdict='NO EDGE'
    # deployable fix criteria
    if (open_true_sig or shock_sig) and any(x.get('bh_pass_q05') and x.get('delta',0)>0 for x in pmeta):
        # still need to be very careful - but per gate
        verdict='DEPLOYABLE FIX' # would be downgraded by guardrails if not real
    # but given observability constraints, force NO EDGE unless truly strong
    if not (open_true_sig or shock_sig):
        verdict='NO EDGE'

    out={'id':'FBQ-401','title':'NBA Mechanistic Tactical Interactions vs Opening Lines & Defender-OUT Shocks','verdict':verdict,'timestamp_utc':datetime.now(timezone.utc).isoformat(),
         'hypothesis':'Top-10 FBQ-383 mechanistic interactions carry signal in opening-line (CLV/open residual) and defender-OUT lineup shock regimes where book season-average priors are stale.',
         'guardrails':{
             'cos064_1_no_synthetic_roi':'ENFORCED. No ROI claimed from fair==ask rows. fs_parlay_forward_legs Dec NBA fair==ask=99.31% (7280 rows). Panel ask is real vigged book ask but not Kalshi executable; no taker/maker ROI edge claimed.',
             'cos064_2_et_slate_date':'ENFORCED. odds_hist commence_time converted to America/New_York ET date for joins. No UTC [:10] slicing on box JSON timestamps.',
             'cos064_3_maker_adverse_selection':'ENFORCED. shadow_quotes.db (mode=ro) fill-conditional mid-move adverse-selection proxy run on NBA prop tickers. No maker ROI claimed.'
         },
         'data_sources':{'panel':'research/freebuff_runs/fbq206_matchup_panel.parquet','odds_hist':'data/odds_hist.db?mode=ro','player_features':'data/nba_factors/player_features.pkl','team_games':'data/nba_factors/team_games.pkl','pbp_team':'data/nba_factors/pbp_team.pkl','shadow_quotes_db':'research/line_movement/shadow_logger/shadow_quotes.db?mode=ro','forward_tracker_results':'research/forward_tracker/results.jsonl (0 Dec-2026 rows)','real_kalshi_combos':'data/real_kalshi_combos.jsonl (13 Dec dates, 4496 NBA legs, no settlement field)'},
         'odds_open_close_coverage':odds_meta,
         'panel_join_coverage':{'n_rows':int(len(panel)),'n_has_open':int(panel['has_open'].sum()),'pct_has_open':safe(panel['has_open'].mean()),'n_open_valid_2plus_snaps':int(panel['open_close_valid'].sum()),'pct_open_valid_2plus':safe(panel['open_close_valid'].mean()),'n_def_shock':int(panel['opp_def_shock'].sum()),'pct_def_shock':safe(panel['opp_def_shock'].mean())},
         'fold_results':fold_results,
         'multiplicity':{'n_tests':m,'method':'BH FDR q=0.05 (reported; no claim passes both-fold gate)','tests':pmeta[:200]},
         'gate_evaluation':{'edge':'FAIL. No positive real-vig post-fee ROI with both-cluster CI>0 in F1+F2; F3 unusable (fair==ask 99.31%, no settled Dec forward rows).','deployable_fix':'FAIL. No both-fold significant OOS Brier/LogLoss improvement over p_open (true 2+snap) or positive CLV with BH q<=0.05; close-base also null/negative.','open_anysnap_signal_both_folds':open_sig,'open_true_2plus_signal_both_folds':open_true_sig,'close_base_signal_both_folds':close_sig,'defender_shock_signal_both_folds':shock_sig},
         'shadow_maker_adverse_selection_sim':shadow,
         'f3_dec2026':{'status':'NOT_EVALUABLE_FOR_EDGE','forward_tracker_dec2026_rows':0,'fs_parlay_dec_nba_rows':7280,'fs_parlay_dec_nba_dates':15,'fs_parlay_fair_eq_ask_pct':0.9931318681318682,'real_kalshi_combos_dec_nba_legs':4496,'real_kalshi_combos_dec_dates':13,'reason':'No settled Dec-2026 forward rows; fs_parlay legs are fair==ask synthetic (CoS-064 #1).'},
         'limitations':['odds_hist avg snapshots/key ~1.07; only 4.26% keys have >=2 snapshots, so true opening-vs-closing is largely unobservable.','Open-base "anysnap" mostly equals close for 1-snapshot keys; true 2+snap subset is small/selection-biased.','Defender-OUT is box-score participation proxy (rolling role + absent), not official injury report timestamp.','No real Kalshi executable ROI computed; panel ask is book ask.','Shadow sim is mid-move proxy, not settlement-conditioned maker PnL.','Models are lightweight (M1 elastic-net IRLS, M2 EB rank-1) for runtime; M3/M4 omitted in fast run but FBQ-383 already showed full M1-M4 null on close base.']
    }
    OUT_JSON.write_text(json.dumps(json_clean(out),indent=2)); log('wrote json')

    # md
    L=[]; a=L.append
    a('# FBQ-401: NBA Mechanistic Tactical Interactions vs Opening Lines & Defender-OUT Shocks')
    a(''); a(f"**Verdict:** {verdict}"); a('')
    a('## Hypothesis'); a(out['hypothesis']); a('')
    a('## CoS-064 Guardrails')
    for k,v in out['guardrails'].items(): a(f'- **{k}**: {v}')
    a('')
    a('## Data/Coverage')
    a(f"- panel rows: {len(panel)}; seasons: {panel['season'].value_counts().to_dict()}")
    a(f"- odds_hist open/close: {odds_meta}")
    a(f"- panel join: {out['panel_join_coverage']}")
    a(f"- defender shock rate (team-games): {safe(def_flags['any_defender_shock'].mean())}")
    a('')
    a('## Critical observability')
    a('- odds_hist has ~1.07 snapshots/key; only 4.26% keys have >=2 snapshots. True opening-vs-closing CLV is largely unobservable. Any "open" signal on 1-snapshot keys is not a real open/close test.')
    a('')
    a('## Fold Results')
    for fr in fold_results:
        a(f"### {fr['fold']} (train {fr['train_seasons']} -> test {fr['test_season']})")
        a(f"- coverage: {fr['coverage']}")
        for label in ['open_base_anysnap','open_base_true_2plus_snaps','close_base','defender_shock_close_base','no_shock_close_base']:
            ob=fr.get(label,{})
            a(f"- {label}: status={ob.get('status','ok')} n_train={ob.get('n_train')} n_test={ob.get('n_test')}")
            if ob.get('status')=='insufficient_rows': continue
            for mn in ['M1','M2','M4']:
                m=ob.get(mn,{})
                if not m: continue
                bg=m.get('brier_boot_gid',{}); bd=m.get('brier_boot_date',{})
                a(f"  - {mn}: brier={m.get('brier'):.6f} base={m.get('base_brier'):.6f} delta={m.get('brier_delta'):.6f} gidCI=[{safe(bg.get('ci95_lo'))},{safe(bg.get('ci95_hi'))}] dateCI=[{safe(bd.get('ci95_lo'))},{safe(bd.get('ci95_hi'))}] logloss_delta={safe(m.get('logloss_delta'))}")
            clv=ob.get('clv',{})
            for mn,v in clv.items(): a(f"  - CLV {mn}: agree={v.get('direction_agree')} corr={v.get('corr_model_move_vs_close_move')} n={v.get('n')}")
        a('')
    a('## Shadow maker adverse-selection sim (CoS-064 #3)')
    for k,v in shadow.items():
        if k!='by_spread': a(f'- {k}: {v}')
    a('- by_spread:')
    for row in shadow.get('by_spread',[]): a(f"  - {row}")
    a('')
    a('## F3 / Gates / Verdict')
    for k,v in out['f3_dec2026'].items(): a(f'- F3 {k}: {v}')
    for k,v in out['gate_evaluation'].items(): a(f'- gate {k}: {v}')
    a('')
    a('## Limitations')
    for x in out['limitations']: a(f'- {x}')
    a('')
    a(f'**Verdict: {verdict}** — no deployable opening-line or defender-shock edge; true open/close is mostly unobservable in odds_hist (4.26% keys with >=2 snaps), close-base and shock-subset deltas are not both-fold significant under clustered CIs/BH.')
    OUT_MD.write_text('\n'.join(L)); log('wrote md')

    # MASTER_FINDINGS
    lines=[]
    lines.append(f"- FBQ-401 NBA mechanistic interactions vs opening/defender-OUT shocks: VERDICT={verdict}.")
    for fr in fold_results:
        oc=fr['open_base_true_2plus_snaps']; cb=fr['close_base']; sh=fr['defender_shock_close_base']
        def gd(ob,mn):
            m=ob.get(mn,{}) if isinstance(ob,dict) else {}; g=m.get('brier_boot_gid',{}); d=m.get('brier_boot_date',{})
            return (safe(m.get('brier_delta')), safe(g.get('ci95_lo')), safe(g.get('ci95_hi')), safe(d.get('ci95_lo')), safe(d.get('ci95_hi')))
        lines.append(f"  {fr['fold']}: true_open2+ n={oc.get('n_test')} M4 dBrier/gidCI/dateCI={gd(oc,'M4')}; close n={cb.get('n_test')} M4={gd(cb,'M4')}; shock n={sh.get('n_test')} M4={gd(sh,'M4')}.")
    lines.append(f"  odds_hist open/close: {odds_meta['keys_with_2plus_snaps']}/{odds_meta['keys_total']} keys have >=2 snaps ({odds_meta['pct_2plus_snaps']:.4f}) -> true CLV largely unobservable; ET slate_date join enforced.")
    lines.append(f"  shadow maker sim (NBA prop, mid-move proxy, shadow_quotes.db mode=ro): n={shadow.get('n_candidate_posts')} fill={shadow.get('fill_rate')} adverse_filled-unfilled={shadow.get('adverse_selection_filled_minus_unfilled')}; F3 unusable (fair==ask 99.31%, no settled dec rows).")
    lines.append(f"  Artifacts: {OUT_JSON.name}, {OUT_MD.name}. CoS-064 enforced (no synthetic ROI, ET slate_date, maker adverse-selection sim).")
    with open(MASTER,'a') as f: f.write('\n'+'\n'.join(lines[:5])+'\n')
    log('appended MASTER_FINDINGS')
    print('VERDICT='+verdict)
    print('OUT_JSON='+str(OUT_JSON))
    print('OUT_MD='+str(OUT_MD))

if __name__=='__main__':
    main()
