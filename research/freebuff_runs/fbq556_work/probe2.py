import sys, os, time, pickle, glob, json
import numpy as np, pandas as pd
T0=time.time()
ROOT='/workspace/master-betting'
HERE=f'{ROOT}/research/freebuff_runs'
sys.path.insert(0, HERE)
import fbq495_nhl_adv_stats_shot_attempt_xgf_sog_alt_rungs as B
def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)

log('parse box & panels via fbq495')
bt,bp,nbox=B.parse_box_data()
team_all,own_lookup,date_lookup,tmeta=B.build_team_panel(bt)
pf,pfaudit=B.build_player_panel(bp,team_all,own_lookup,date_lookup)
log(f'box={nbox} team_all={len(team_all)} pf={len(pf)} seasons={pf.season.value_counts().to_dict() if "season" in pf else None}')

# player_feats oz_share
pfx=pickle.load(open(f'{ROOT}/data/projection_cache/nhl_situ/player_feats.pkl','rb'))
pfx['gid']=pfx.gid.astype(str); pfx['pid']=pfx.pid.astype(str)
pf['gid']=pf.gid.astype(str); pf['pid']=pf.pid.astype(str)
pf=pf.merge(pfx[['gid','pid','oz_share','pp_share5','pp_promo']], on=['gid','pid'], how='left')
log(f'oz_share coverage hist={pf[pf.season.isin(["2023-24","2024-25","2025-26"])].oz_share.notna().mean():.3f} 2026={pf[pf.season=="2026-27"].oz_share.notna().mean():.3f}')

# slim team postfo + fo
slim=pd.read_pickle(f'{HERE}/fbq556_work/slim_team.pkl')
full_t=pd.read_pickle(f'{HERE}/fbq556_work/full_team.pkl')
for df in (slim,full_t):
    for c in ['fo_won','fo_total','postfo_for','postfo_ag','postfo_win_for','postfo_lose_for','postfo_win_ag','postfo_lose_ag']:
        if c not in df.columns: df[c]=0.0
# team FO from team_games (covers through 2026-10-20) for all games; use own causal prior from team_games
tg=pd.read_pickle(f'{ROOT}/data/projection_cache/nhl_situ/team_games.pkl')
tg['gid']=tg.gid.astype(str); tg['team']=tg.team.map(B.norm_team); tg['opp']=tg.opp.map(B.norm_team)
tg['slate_date']=B.to_et_date(tg['start'])
tg['start_dt']=pd.to_datetime(tg['start'],utc=True,errors='coerce')
tg['fo_won']=pd.to_numeric(tg['fo_won'],errors='coerce'); tg['fo_total']=pd.to_numeric(tg['fo_total'],errors='coerce')

def add_team_priors(tg_df, slim_df, full_df):
    # combine FO observed: prefer team_games where available, else full_t
    tg_df=tg_df.sort_values(['team','start_dt','gid']).reset_index(drop=True)
    # postfo prior from slim (all) + full (2026-27 later): use slim through Dec 3 and full for Dec 4-22
    pf_post=slim_df[['gid','slate_date','team','opp','postfo_for','postfo_ag','postfo_win_for']].copy()
    pf_post['slate_date']=pf_post.slate_date.astype(str)
    # full for 2026-27 games not in slim or replace all 2026-27
    ft=full_df[['gid','slate_date','team','opp','postfo_for','postfo_ag','postfo_win_for']].copy()
    ft['slate_date']=ft.slate_date.astype(str)
    # use full for all 2026-27 gids present (superset with zone details), slim for rest
    ft_g=set(ft.gid.astype(str))
    pf_post=pf_post[~pf_post.gid.astype(str).isin(ft_g)]
    pf_post=pd.concat([pf_post,ft],ignore_index=True)
    pf_post['postfo_rate']=pf_post['postfo_for']/np.maximum(pf_post['postfo_win_for']*0+ 56.0,1) # per game
    # join postfo to team rows by gid/team
    tg_df=tg_df.drop(columns=[c for c in ['postfo_for','postfo_ag','postfo_win_for'] if c in tg_df.columns], errors='ignore')
    tg_df=tg_df.merge(pf_post[['gid','team','postfo_for','postfo_ag','postfo_win_for']], on=['gid','team'], how='left')
    tg_df['postfo_for']=tg_df.postfo_for.fillna(0.0)
    tg_df['postfo_ag']=tg_df.postfo_ag.fillna(0.0)
    tg_df['postfo_win_for']=tg_df.postfo_win_for.fillna(0.0)
    # causal EW / rolling priors by team sorted start_dt
    tg_df=tg_df.sort_values(['team','start_dt','gid']).reset_index(drop=True)
    g=tg_df.groupby('team',sort=False)
    def prev_roll(col, w=10, sh=0):
        return g[col].transform(lambda s: s.shift(1).rolling(w,min_periods=0).sum()).fillna(0.0)
    n_prior=g.cumcount().astype(float)
    n_eff=np.minimum(n_prior,10.0)
    fo_won_s=prev_roll('fo_won'); fo_tot_s=prev_roll('fo_total')
    tg_df['fo_pct_prior']=(fo_won_s+10*0.5)/(fo_tot_s+10.0)
    tg_df['fo_won_prior_per_game']=(fo_won_s+10*0.5)/(n_eff+10.0)
    pfor_s=prev_roll('postfo_for'); pag_s=prev_roll('postfo_ag'); pwin_s=prev_roll('postfo_win_for')
    # league mean from first season
    L=np.nanmean(tg_df.loc[tg_df.season.astype(str).str[:4]=='2023','postfo_for']) if 'season' in tg_df else 3.7
    if not np.isfinite(L): L=3.7
    tg_df['postfo10_for_prior']=(pfor_s+10*L)/(n_eff+10.0)
    tg_df['postfo10_allow_prior']=(pag_s+10*L)/(n_eff+10.0)
    tg_df['postfo10_win_prior']=(pwin_s+10*(L*0.5))/(n_eff+10.0)
    own=tg_df[['gid','team','fo_pct_prior','postfo10_for_prior','postfo10_allow_prior','postfo10_win_prior','fo_won_prior_per_game']].copy()
    own_look=own.rename(columns={'team':'opp','fo_pct_prior':'opp_fo_pct_prior','postfo10_for_prior':'opp_postfo10_for_prior','postfo10_allow_prior':'opp_postfo10_allow_prior','postfo10_win_prior':'opp_postfo10_win_prior','fo_won_prior_per_game':'opp_fo_won_prior_per_game'})
    out=tg_df.merge(own_look,on=['gid','opp'],how='left')
    return out

team_hist=add_team_priors(tg[tg.gid.astype(str).str[:4].isin(['2023','2024','2025'])].copy(), slim, full_t)
# 2026-27 team seed: use full_t team games all 2026-27, need fo from full_t and start_dt/date
full_t['start_dt']=pd.to_datetime(full_t['slate_date']+' 12:00',errors='coerce')
full_t['season']='2026-27'
team_26=add_team_priors(full_t.copy(), slim, full_t)
team_prior=pd.concat([team_hist,team_26],ignore_index=True)
own_cols=['gid','team','fo_pct_prior','postfo10_for_prior','postfo10_allow_prior','postfo10_win_prior']
opp_cols=['gid','opp','opp_fo_pct_prior','opp_postfo10_for_prior','opp_postfo10_allow_prior','opp_postfo10_win_prior']
# attach to pf by gid,team then gid,opp
pf=pf.drop(columns=[c for c in ['fo_pct_prior','postfo10_for_prior','postfo10_allow_prior','postfo10_win_prior'] if c in pf],errors='ignore')
pf=pf.merge(team_prior[own_cols],on=['gid','team'],how='left')
pf=pf.merge(team_prior[opp_cols],on=['gid','opp'],how='left')
log(f'team prior coverage pf hist={pf[pf.season.isin(["2023-24","2024-25","2025-26"])].fo_pct_prior.notna().mean():.3f} 2026={pf[pf.season=="2026-27"].fo_pct_prior.notna().mean():.3f}')

# player PBP features (2026-27) causal rolling priors
fp=pd.read_pickle(f'{HERE}/fbq556_work/full_player.pkl')
fp['gid']=fp.gid.astype(str); fp['pid']=fp.pid.astype(str)
for c in ['fo_taken','fo_won','oz_fo_taken','oz_fo_won','dz_fo_taken','postfo_sog10','postoz_sog10','sog_obs','goals_obs','assists_obs']:
    fp[c]=pd.to_numeric(fp.get(c),errors='coerce').fillna(0.0)
fp['points_obs']=fp['goals_obs']+fp['assists_obs']
fp=fp.sort_values(['pid','slate_date','gid']).reset_index(drop=True)
g=fp.groupby('pid',sort=False)
W=15
def prior_sum(col,w=W):
    return g[col].transform(lambda s: s.shift(1).rolling(w,min_periods=0).sum()).fillna(0.0)
z_t=prior_sum('oz_fo_taken'); d_t=prior_sum('dz_fo_taken'); fo_t=prior_sum('fo_taken',20); fo_w=prior_sum('fo_won',20)
fp['pbp_oz_share_prior']=(z_t+10.0)/(z_t+d_t+20.0)
fp['pbp_fo_pct_prior']=(fo_w+10.0)/(fo_t+20.0)
fp['pbp_oz_fo_rate_prior']=(prior_sum('oz_fo_won',10)+0.5)/(np.minimum(g.cumcount(),10).astype(float)+10.0)
fp['pbp_postfo_sog10_prior']=(prior_sum('postfo_sog10',10)+0.0)/(np.minimum(g.cumcount(),10).astype(float)+5.0)
fp['pbp_postoz_sog10_prior']=(prior_sum('postoz_sog10',10)+0.0)/(np.minimum(g.cumcount(),10).astype(float)+5.0)
fp['pbp_sog_rate_prior']=(prior_sum('sog_obs',10)+0.0)/(np.minimum(g.cumcount(),10).astype(float)+5.0)
fp['pbp_pts_rate_prior']=(prior_sum('points_obs',10)+0.0)/(np.minimum(g.cumcount(),10).astype(float)+5.0)
fp['is_center']=(fp.pos_code.astype(str)=='C').astype(float)
pcols=['gid','pid','pbp_oz_share_prior','pbp_fo_pct_prior','pbp_oz_fo_rate_prior','pbp_postfo_sog10_prior','pbp_postoz_sog10_prior','pbp_sog_rate_prior','pbp_pts_rate_prior','is_center','pos_code']
pf=pf.merge(fp[pcols].drop_duplicates(['gid','pid']), on=['gid','pid'], how='left')
log(f'pbp player feature coverage pf 2026={pf[pf.season=="2026-27"].pbp_fo_pct_prior.notna().mean():.3f} is_center={pf.is_center.mean():.3f}')

# shared derived features
def add_derived(df):
    ozn=df.get('oz_share',pd.Series(np.nan,index=df.index)).astype(float)
    oz=ozn.fillna(df.get('pbp_oz_share_prior',pd.Series(np.nan,index=df.index)).astype(float)).fillna(0.5)
    df['oz_use']=oz
    df['ozc']=oz-0.5
    df['fo_own']=df['fo_pct_prior'].astype(float)
    df['fo_opp']=df['opp_fo_pct_prior'].astype(float)
    df['fo_diff']=df['fo_own']-df['fo_opp']
    df['opp_fo_weak']=0.5-df['fo_opp']
    df['oz_x_fo_diff']=df['ozc']*df['fo_diff']
    df['oz_x_opp_weak']=df['ozc']*df['opp_fo_weak']
    df['oz_x_own_fo']=df['ozc']*(df['fo_own']-0.5)
    df['fo_diff_x_pp']=df['fo_diff']*df['pp_share_prior']
    df['opp_weak_x_pp']=df['opp_fo_weak']*df['pp_share_prior']
    df['oz_x_pp']=df['ozc']*df['pp_share_prior']
    df['oz_x_postfo']=df['ozc']*(df['postfo10_for_prior']-3.7)/3.7
    df['fo_diff_x_postfo']=df['fo_diff']*(df['postfo10_for_prior']-3.7)/3.7
    df['postfo_x_pp']=(df['postfo10_for_prior']-3.7)/3.7*df['pp_share_prior']
    df['opp_postfo_allow_x_oz']=df['ozc']*(df['opp_postfo10_allow_prior']-3.7)/3.7
    df['fo_diff_x_sog']=df['fo_diff']*df['sog_rate60_prior'].astype(float)/60.
    df['opp_weak_x_sog']=df['opp_fo_weak']*df['sog_rate60_prior'].astype(float)/60.
    df['fwd_x_fo_diff']=(1-df['pos_D'].astype(float))*df['fo_diff']
    df['fwd_x_oz']=(1-df['pos_D'].astype(float))*df['ozc']
    df['pp_share5_x_oz']=df['pp_share5'].astype(float)*df['ozc']
    df['pp_promo_x_fo_diff']=df['pp_promo'].astype(float)*df['fo_diff']
    df['toi_x_oz']=df['toi_prior'].astype(float)/20.*df['ozc']
    # pbp-only
    if 'pbp_fo_pct_prior' in df:
        df['center_x_fo_diff']=df['is_center'].astype(float)*df['fo_diff']
        df['center_x_opp_weak']=df['is_center'].astype(float)*df['opp_fo_weak']
        df['center_x_oz']=df['is_center'].astype(float)*df['ozc']
        df['player_fo_diff']=df['pbp_fo_pct_prior'].astype(float)-df['fo_opp']
        df['player_fo_x_oz']=df['player_fo_diff']*df['ozc']
        df['pbp_postfo_x_oz']=(df['pbp_postfo_sog10_prior'].astype(float)-0.2)*df['ozc']
        df['pbp_postfo_x_fodiff']=(df['pbp_postfo_sog10_prior'].astype(float)-0.2)*df['fo_diff']
        df['pbp_oz_share_x_fo_diff']=df['pbp_oz_share_prior'].astype(float)*df['fo_diff']
    return df
pf=add_derived(pf)
log(f'derived done; hist rows={len(pf)}')

# load hist legs & f3 legs using fbq495 loaders
hist,haudit=B.load_hist_legs(pf)
log(f'hist legs={len(hist)} bands={haudit["band_counts"]}')
# attach our derived features (load_hist_legs merged psub only fixed cols; merge by gid,pid)
fc=['gid','pid','oz_share','oz_use','ozc','fo_own','fo_opp','fo_diff','opp_fo_weak','oz_x_fo_diff','oz_x_opp_weak','oz_x_own_fo','fo_diff_x_pp','opp_weak_x_pp','oz_x_pp','oz_x_postfo','fo_diff_x_postfo','postfo_x_pp','opp_postfo_allow_x_oz','fo_diff_x_sog','opp_weak_x_sog','fwd_x_fo_diff','fwd_x_oz','pp_share5','pp_promo','pp_share5_x_oz','pp_promo_x_fo_diff','toi_x_oz','postfo10_for_prior','postfo10_allow_prior','fo_pct_prior','opp_fo_pct_prior']
hist=hist.drop(columns=[c for c in fc if c!='gid' and c!='pid' and c in hist.columns],errors='ignore')
hist=hist.merge(pf[fc].drop_duplicates(['gid','pid']),on=['gid','pid'],how='left')
print('hist feature coverage:', {c:round(hist[c].notna().mean(),3) for c in ['oz_use','fo_diff','oz_x_fo_diff','postfo10_for_prior','opp_postfo10_allow_prior','toi_prior'] if c in hist})
print('hist by season/stat/band n:')
print(hist.groupby(['season','stat','band']).size().to_string())

res_map,res_counts=B.load_results_map()
rd=pd.DataFrame({'ticker':list(res_map.keys()),'y':list(res_map.values())})
gcov=B.global_f3_coverage(rd)
raudit=B.results_dec_audit()
log(f'F3 global cov={gcov} results={raudit}')
f3,faudit=B.load_f3_legs(pf,bp,(own_lookup,date_lookup),res_map,gcov,raudit)
log(f'F3 legs={len(f3)} bands={faudit["legs_band_counts"]} dates={faudit["legs_dates"]}')
f3=add_derived(f3)
log(f'F3 feature coverage: oz_share={f3.oz_share.notna().mean():.3f} oz_use={f3.oz_use.notna().mean():.3f} fo_diff={f3.fo_diff.notna().mean():.3f} pbp_fo={f3.get("pbp_fo_pct_prior",pd.Series(dtype=float)).notna().mean() if "pbp_fo_pct_prior" in f3 else -1:.3f} is_center={f3.get("is_center",pd.Series(dtype=float)).notna().mean() if "is_center" in f3 else -1:.3f}')
print('f3 dates:', sorted(f3.date.unique().tolist()))
print('f3 band counts:', f3.band.value_counts().to_dict())
print('f3 band35_70 dates:', f3.loc[f3.band=="35_70","date"].nunique(), 'n', (f3.band=="35_70").sum())
# save probe pf/f3/hist for quick model probe? no, just finish
pickle.dump({'hist':hist,'f3':f3,'pf_cols':pf.columns.tolist()}, open(f'{HERE}/fbq556_work/probe2.pkl','wb'))
print('done secs', round(time.time()-T0,1))
