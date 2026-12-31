import json, math, os, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')

OUT = 'research/freebuff_runs/00_FBQ-GB200-023-R1_work'
os.makedirs(OUT, exist_ok=True)
HOLDOUT_DATE = pd.Timestamp('2026-12-28')
BAND_LO, BAND_HI = 0.80, 0.95
BOOT = 1500
SEED = 20261229

def wilson_ci(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    p = k/n
    denom = 1 + z*z/n
    center = (p + z*z/(2*n))/denom
    half = z*math.sqrt((p*(1-p) + z*z/(4*n))/n)/denom
    return (max(0, center-half), min(1, center+half))

def bh_fdr(pvals, q=0.10):
    m = len(pvals)
    if m == 0: return []
    order = np.argsort(pvals)
    ranked = np.empty(m)
    prev = 1.0
    for i in range(m-1, -1, -1):
        rank = i+1
        val = min(prev, pvals[order[i]] * m / rank)
        prev = val
        ranked[order[i]] = val
    return ranked.tolist()

def bootstrap_edge_p(hits, asks, n_boot=BOOT, seed=SEED):
    x = (np.asarray(hits, float) - np.asarray(asks, float))
    n = len(x)
    if n < 10:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    obs = float(x.mean())
    idx = rng.integers(0, n, (n_boot, n))
    boots = x[idx].mean(axis=1)
    centered = boots - obs
    p = 2*min(float((centered >= abs(obs)).mean()), float((centered <= -abs(obs)).mean()))
    p = min(1.0, max(0.0, p))
    lo, hi = np.quantile(boots, [0.05, 0.95])
    return p, float(lo), float(hi)

def summarize(df, mask, rule, family, dataset):
    sub = df.loc[mask].copy()
    n = len(sub)
    if n == 0:
        return {'family':family,'dataset':dataset,'sport':'NCAAB','rule':rule,'n':0,'hits':0,'hit_rate':np.nan,'price_mean':np.nan,'edge_pp':np.nan,'wilson_lo':np.nan,'wilson_hi':np.nan,'dates':0,'games':0,'p_boot':np.nan,'boot_lo90_pp':np.nan,'boot_hi90_pp':np.nan}
    hits = sub['hit'].astype(float)
    prices = sub['price'].astype(float)
    hr = float(hits.mean()); pm = float(prices.mean()); edge = hr-pm
    wl,wh = wilson_ci(int(hits.sum()), n)
    pboot, lo90, hi90 = bootstrap_edge_p(hits.values, prices.values)
    dates = sub['slate_date'].nunique() if 'slate_date' in sub else np.nan
    games = sub['game_key'].nunique() if 'game_key' in sub else np.nan
    return {'family':family,'dataset':dataset,'sport':'NCAAB','rule':rule,'n':int(n),'hits':int(hits.sum()),'hit_rate':hr,'price_mean':pm,'edge_pp':edge*100,'wilson_lo':wl,'wilson_hi':wh,'dates':int(dates) if pd.notna(dates) else 0,'games':int(games) if pd.notna(games) else 0,'p_boot':pboot,'boot_lo90_pp':(lo90*100 if pd.notna(lo90) else np.nan),'boot_hi90_pp':(hi90*100 if pd.notna(hi90) else np.nan)}

# ---- load schedule features ----
fc = pd.read_parquet('research/gb200_zero_miss/ncaab/fc_finals.parquet')
fc2 = fc.copy()
fc2['gid_str']=fc2['gid'].astype(str)
fc2['gd_str']=pd.to_datetime(fc2['gd']).dt.strftime('%Y-%m-%d')

rows=[]
for _,r in fc2.iterrows():
    gd = pd.to_datetime(r.get('gd'), errors='coerce')
    gid = str(r.get('gid'))
    for side in ['home','away']:
        tid = r.get(f'{side}_id')
        if pd.isna(tid): continue
        rows.append({'team_id': int(tid), 'gid_str': gid, 'game_date': gd,
                     'side': side,
                     'team_score': r.get(f'{side}_score_l') if pd.notna(r.get(f'{side}_score_l')) else r.get(f'{side}_score'),
                     'opp_score': r.get('away_score_l') if side=='home' else r.get('home_score_l'),
                     'team_h1': r.get(f'{side}_h1'),
                     'continuity': r.get('home_continuity') if side=='home' else r.get('away_continuity'),
                     'opp_continuity': r.get('away_continuity') if side=='home' else r.get('home_continuity'),
                     'team_games': r.get('home_games') if side=='home' else r.get('away_games'),
                     'min_games': r.get('min_games'),
                     'pred_tempo': r.get('predicted_tempo'),
                     'neutral': r.get('neutral_site'),
                     'is_conf': (r.get('home_conference') == r.get('away_conference')) if pd.notna(r.get('home_conference')) and pd.notna(r.get('away_conference')) else np.nan,
                     })
sched=pd.DataFrame(rows).dropna(subset=['team_id','game_date']).sort_values(['team_id','game_date','gid_str'])
sched['prev_date']=sched.groupby('team_id')['game_date'].shift(1)
sched['rest_days']=(sched['game_date']-sched['prev_date']).dt.days
sched['b2b']=(sched['rest_days']==1).astype(float)
sched.loc[sched['rest_days'].isna(),'b2b']=np.nan
# 3-in-4: count games in prior 3 calendar days including current
# efficient per team
three=[]; four=[]
for tid,g in sched.groupby('team_id'):
    dates=g['game_date'].tolist()
    for i,d in enumerate(dates):
        w4=[x for x in dates if 0 <= (d-x).days <= 3] # window of 4 calendar days
        w5=[x for x in dates if 0 <= (d-x).days <= 4]
        three.append(len(w4))
        four.append(len(w5))
sched['games_in_4d']=three
sched['games_in_5d']=four
sched['three_in_four']=(sched['games_in_4d']>=3).astype(float)
sched.loc[sched['rest_days'].isna(),'three_in_four']=np.nan
sched['four_in_five']=(sched['games_in_5d']>=4).astype(float)
sched.loc[sched['rest_days'].isna(),'four_in_five']=np.nan
sched['prev_team_score']=sched.groupby('team_id')['team_score'].shift(1)
sched['prev_opp_score']=sched.groupby('team_id')['opp_score'].shift(1)
sched['prev_margin']=pd.to_numeric(sched['prev_team_score'],errors='coerce')-pd.to_numeric(sched['prev_opp_score'],errors='coerce')
sched['prev_abs_margin']=sched['prev_margin'].abs()
sched['prev_blowout_15']=(sched['prev_abs_margin']>=15).astype(float)
sched['prev_blowout_20']=(sched['prev_abs_margin']>=20).astype(float)
sched.loc[sched['prev_margin'].isna(), ['prev_blowout_15','prev_blowout_20']]=np.nan
sched['game_num']=sched.groupby('team_id').cumcount()+1
# minutes field from fc_finals is game length (40) not player minutes - ignore for role/minutes

# ---- enrich priced legs ----

def enrich_priced(path):
    p=pd.read_parquet(path)
    p['gid_str']=p['gid'].astype(str)
    p['gd_str']=pd.to_datetime(p['gd']).dt.strftime('%Y-%m-%d')
    gcols=['gid_str','home_id','away_id','home_conference','away_conference']
    ginfo=fc2[[c for c in gcols if c in fc2.columns]].drop_duplicates('gid_str')
    p=p.merge(ginfo,on='gid_str',how='left')
    p['team_id']=np.where(p['team']=='home', p['home_id'], np.where(p['team']=='away', p['away_id'], np.nan))
    scols=['team_id','gid_str','rest_days','b2b','three_in_four','four_in_five','games_in_4d','prev_margin','prev_abs_margin','prev_blowout_15','prev_blowout_20','game_num','continuity','opp_continuity','team_games','min_games','pred_tempo','neutral','is_conf']
    ssmall=sched[scols].copy()
    p=p.merge(ssmall,on=['team_id','gid_str'],how='left',suffixes=('','_s'))
    # prefer schedule continuity/min_games
    for col in ['continuity','opp_continuity','team_games','min_games','pred_tempo','neutral','is_conf']:
        if col+'_s' in p.columns:
            p[col]=p[col+'_s'].where(p[col+'_s'].notna(), p.get(col))
    p['slate_date']=p['gd_str']
    p['game_key']=p['gid_str']
    p['price']=pd.to_numeric(p['ask'], errors='coerce')
    p['hit']=pd.to_numeric(p['y'], errors='coerce')
    # market type
    p['mtype']=p['kind'].astype(str).str.upper()
    p['is_total']=(p['mtype']=='TOTAL')
    p['is_spread']=(p['mtype']=='SPREAD')
    p['is_ml']=(p['mtype']=='GAME')
    return p

oos=enrich_priced('research/gb200_zero_miss/ncaab/oos_priced_legs.parquet')
hold=enrich_priced('research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet')

# band filter
for df in (oos,hold):
    df['in_band']=(df['price']>=BAND_LO)&(df['price']<=BAND_HI)&df['hit'].isin([0,1])
    df['side_name']=df['side'].astype(str).str.upper()

oosb=oos[oos['in_band']].copy()
holdb=hold[hold['in_band']].copy()
print('OOS band', len(oosb), 'dates', oosb['slate_date'].nunique(), 'games', oosb['game_key'].nunique(), 'hit', oosb['hit'].mean(), 'price', oosb['price'].mean())
print('HOLD band', len(holdb), 'dates', holdb['slate_date'].nunique(), 'games', holdb['game_key'].nunique(), 'hit', holdb['hit'].mean(), 'price', holdb['price'].mean())

# coverage
for col in ['rest_days','b2b','three_in_four','prev_abs_margin','prev_blowout_20','game_num','continuity','min_games','team_games','pred_tempo','is_conf','neutral']:
    print('cov', col, 'oos', oosb[col].notna().sum(), 'hold', holdb[col].notna().sum())

# ---- define candidate filters ----
# pregame-knowable only: rest_days, b2b, three_in_four, four_in_five, games_in_4d, prev_margin/blowout, game_num, continuity, min_games/team_games (season games played), pred_tempo, is_conf, neutral
# NOTE: minutes/role (player minutes) NOT available for NCAAB in supplied extracts. We test schedule-rest and team-context proxies.

filters = []
def add(name, mask_oos, mask_hold, family, note=''):
    filters.append({'name':name,'family':family,'mask_oos':mask_oos,'mask_hold':mask_hold,'note':note})

# baseline
add('baseline_all', pd.Series(True,index=oosb.index), pd.Series(True,index=holdb.index), 'baseline')

# rest/b2b/3in4
add('rest_eq_0_b2b', oosb['b2b']==1, holdb['b2b']==1, 'rest_b2b')
add('rest_1day_b2b', (oosb['rest_days']==1), (holdb['rest_days']==1), 'rest_b2b')
add('rest_2days', oosb['rest_days']==2, holdb['rest_days']==2, 'rest_b2b')
add('rest_3plus', oosb['rest_days']>=3, holdb['rest_days']>=3, 'rest_b2b')
add('rest_4plus', oosb['rest_days']>=4, holdb['rest_days']>=4, 'rest_b2b')
add('rest_7plus', oosb['rest_days']>=7, holdb['rest_days']>=7, 'rest_b2b')
add('three_in_four', oosb['three_in_four']==1, holdb['three_in_four']==1, 'rest_b2b')
add('not_three_in_four', oosb['three_in_four']==0, holdb['three_in_four']==0, 'rest_b2b')
add('four_in_five', oosb['four_in_five']==1, holdb['four_in_five']==1, 'rest_b2b')
add('rest_le2', oosb['rest_days']<=2, holdb['rest_days']<=2, 'rest_b2b')
add('rest_ge2_no_b2b', oosb['rest_days']>=2, holdb['rest_days']>=2, 'rest_b2b')

# blowout previous game
add('prev_blowout20', oosb['prev_blowout_20']==1, holdb['prev_blowout_20']==1, 'blowout')
add('prev_not_blowout20', oosb['prev_blowout_20']==0, holdb['prev_blowout_20']==0, 'blowout')
add('prev_blowout15', oosb['prev_blowout_15']==1, holdb['prev_blowout_15']==1, 'blowout')
add('prev_not_blowout15', oosb['prev_blowout_15']==0, holdb['prev_blowout_15']==0, 'blowout')
add('prev_margin_abs_ge25', oosb['prev_abs_margin']>=25, holdb['prev_abs_margin']>=25, 'blowout')
add('prev_margin_abs_le5', oosb['prev_abs_margin']<=5, holdb['prev_abs_margin']<=5, 'blowout')
add('prev_close_game_le10', oosb['prev_abs_margin']<=10, holdb['prev_abs_margin']<=10, 'blowout')
add('prev_win', oosb['prev_margin']>0, holdb['prev_margin']>0, 'blowout')
add('prev_loss', oosb['prev_margin']<0, holdb['prev_margin']<0, 'blowout')
add('prev_big_win_ge15', oosb['prev_margin']>=15, holdb['prev_margin']>=15, 'blowout')
add('prev_big_loss_ge15', oosb['prev_margin']<=-15, holdb['prev_margin']<=-15, 'blowout')

# role/minutes proxy: continuity / team_games / min_games / game_num (pregame knowable)
# continuity = roster continuity; min_games in fc seems like min games played by teams in matchup; team_games = games so far
add('continuity_ge0_50', oosb['continuity']>=0.50, holdb['continuity']>=0.50, 'role_proxy')
add('continuity_lt0_20', oosb['continuity']<0.20, holdb['continuity']<0.20, 'role_proxy')
add('continuity_020_050', (oosb['continuity']>=0.20)&(oosb['continuity']<0.50), (holdb['continuity']>=0.20)&(holdb['continuity']<0.50), 'role_proxy')
add('team_games_ge10', oosb['team_games']>=10, holdb['team_games']>=10, 'role_proxy')
add('team_games_lt8', oosb['team_games']<8, holdb['team_games']<8, 'role_proxy')
add('team_games_8_9', (oosb['team_games']>=8)&(oosb['team_games']<=9), (holdb['team_games']>=8)&(holdb['team_games']<=9), 'role_proxy')
add('min_games_ge10', oosb['min_games']>=10, holdb['min_games']>=10, 'role_proxy')
add('min_games_lt8', oosb['min_games']<8, holdb['min_games']<8, 'role_proxy')
add('early_season_game_num_le5', oosb['game_num']<=5, holdb['game_num']<=5, 'role_proxy')
add('mid_season_game_num_ge10', oosb['game_num']>=10, holdb['game_num']>=10, 'role_proxy')

# tempo/context (pregame)
add('tempo_ge72', oosb['pred_tempo']>=72, holdb['pred_tempo']>=72, 'context')
add('tempo_lt68', oosb['pred_tempo']<68, holdb['pred_tempo']<68, 'context')
add('conf_game', oosb['is_conf']==True, holdb['is_conf']==True, 'context')
add('nonconf_game', oosb['is_conf']==False, holdb['is_conf']==False, 'context')
add('neutral_site', oosb['neutral']==True, holdb['neutral']==True, 'context')
add('not_neutral', oosb['neutral']==False, holdb['neutral']==False, 'context')

# market type / side (controls - not the target but needed for confounding)
for m in ['TOTAL','SPREAD','GAME']:
    add(f'mtype_{m.lower()}', oosb['mtype']==m, holdb['mtype']==m, 'market_control')
for side in ['YES','NO']:
    add(f'side_{side.lower()}', oosb['side_name']==side, holdb['side_name']==side, 'market_control')

# interactions: rest/b2b x market type
add('b2b_total', (oosb['b2b']==1)&(oosb['is_total']), (holdb['b2b']==1)&(holdb['is_total']), 'interaction')
add('b2b_spread', (oosb['b2b']==1)&(oosb['is_spread']), (holdb['b2b']==1)&(holdb['is_spread']), 'interaction')
add('b2b_ml', (oosb['b2b']==1)&(oosb['is_ml']), (holdb['b2b']==1)&(holdb['is_ml']), 'interaction')
add('rest3plus_total', (oosb['rest_days']>=3)&(oosb['is_total']), (holdb['rest_days']>=3)&(holdb['is_total']), 'interaction')
add('rest3plus_spread', (oosb['rest_days']>=3)&(oosb['is_spread']), (holdb['rest_days']>=3)&(holdb['is_spread']), 'interaction')
add('three_in_four_total', (oosb['three_in_four']==1)&(oosb['is_total']), (holdb['three_in_four']==1)&(holdb['is_total']), 'interaction')
add('three_in_four_spread', (oosb['three_in_four']==1)&(oosb['is_spread']), (holdb['three_in_four']==1)&(holdb['is_spread']), 'interaction')
add('prev_blowout20_total', (oosb['prev_blowout_20']==1)&(oosb['is_total']), (holdb['prev_blowout_20']==1)&(holdb['is_total']), 'interaction')
add('prev_blowout20_spread', (oosb['prev_blowout_20']==1)&(oosb['is_spread']), (holdb['prev_blowout_20']==1)&(holdb['is_spread']), 'interaction')
add('prev_blowout20_ml', (oosb['prev_blowout_20']==1)&(oosb['is_ml']), (holdb['prev_blowout_20']==1)&(holdb['is_ml']), 'interaction')
add('not_b2b_total', (oosb['b2b']==0)&(oosb['is_total']), (holdb['b2b']==0)&(holdb['is_total']), 'interaction')
add('not_b2b_spread', (oosb['b2b']==0)&(oosb['is_spread']), (holdb['b2b']==0)&(holdb['is_spread']), 'interaction')
add('rest3plus_ml', (oosb['rest_days']>=3)&(oosb['is_ml']), (holdb['rest_days']>=3)&(holdb['is_ml']), 'interaction')

# combos
add('b2b_and_blowout20', (oosb['b2b']==1)&(oosb['prev_blowout_20']==1), (holdb['b2b']==1)&(holdb['prev_blowout_20']==1), 'combo')
add('b2b_or_3in4', ((oosb['b2b']==1)|(oosb['three_in_four']==1)), ((holdb['b2b']==1)|(holdb['three_in_four']==1)), 'combo')
add('rested_ge3_not_blowout', (oosb['rest_days']>=3)&(oosb['prev_blowout_20']==0), (holdb['rest_days']>=3)&(holdb['prev_blowout_20']==0), 'combo')
add('short_rest_le2_and_blowout20', (oosb['rest_days']<=2)&(oosb['prev_blowout_20']==1), (holdb['rest_days']<=2)&(holdb['prev_blowout_20']==1), 'combo')
add('conf_b2b', (oosb['is_conf']==True)&(oosb['b2b']==1), (holdb['is_conf']==True)&(holdb['b2b']==1), 'combo')
add('nonconf_b2b', (oosb['is_conf']==False)&(oosb['b2b']==1), (holdb['is_conf']==False)&(holdb['b2b']==1), 'combo')
add('low_cont_lt20_b2b', (oosb['continuity']<0.20)&(oosb['b2b']==1), (holdb['continuity']<0.20)&(holdb['b2b']==1), 'combo')
add('high_cont_ge50_b2b', (oosb['continuity']>=0.50)&(oosb['b2b']==1), (holdb['continuity']>=0.50)&(holdb['b2b']==1), 'combo')
add('early_season_le5_b2b', (oosb['game_num']<=5)&(oosb['b2b']==1), (holdb['game_num']<=5)&(holdb['b2b']==1), 'combo')

# price sub-bands
for lo,hi,name in [(0.80,0.85,'band_80_85'),(0.85,0.90,'band_85_90'),(0.90,0.95,'band_90_95')]:
    m_o=(oosb['price']>=lo)&(oosb['price']<(hi if hi<0.95 else 0.951))
    m_h=(holdb['price']>=lo)&(holdb['price']<(hi if hi<0.95 else 0.951))
    add(name, m_o, m_h, 'price_band')
    add(name+'_b2b', m_o&(oosb['b2b']==1), m_h&(holdb['b2b']==1), 'price_band_x_rest')
    add(name+'_not_b2b', m_o&(oosb['b2b']==0), m_h&(holdb['b2b']==0), 'price_band_x_rest')

# totals-only (largest N) focus
add('total_b2b', (oosb['is_total'])&(oosb['b2b']==1), (holdb['is_total'])&(holdb['b2b']==1), 'total_focus')
add('total_not_b2b', (oosb['is_total'])&(oosb['b2b']==0), (holdb['is_total'])&(holdb['b2b']==0), 'total_focus')
add('total_3in4', (oosb['is_total'])&(oosb['three_in_four']==1), (holdb['is_total'])&(holdb['three_in_four']==1), 'total_focus')
add('total_rest3plus', (oosb['is_total'])&(oosb['rest_days']>=3), (holdb['is_total'])&(holdb['rest_days']>=3), 'total_focus')
add('total_prev_blowout20', (oosb['is_total'])&(oosb['prev_blowout_20']==1), (holdb['is_total'])&(holdb['prev_blowout_20']==1), 'total_focus')
add('total_prev_close_le10', (oosb['is_total'])&(oosb['prev_abs_margin']<=10), (holdb['is_total'])&(holdb['prev_abs_margin']<=10), 'total_focus')

print('num filters', len(filters))

# ---- evaluate discovery ----
rows=[]
for f in filters:
    r=summarize(oosb, f['mask_oos'], f['name'], f['family'], 'oos_discovery')
    r['note']=f['note']
    rows.append(r)
res=pd.DataFrame(rows)
# BH within family and overall
res=res.sort_values(['family','rule']).reset_index(drop=True)
res['bh_q_family']=np.nan
res['bh_pass_family_q10']=False
for fam, idx in res.groupby('family').indices.items():
    pvals=res.loc[idx,'p_boot'].fillna(1.0).clip(0,1).values
    q=bh_fdr(pvals,0.10)
    res.loc[idx,'bh_q_family']=q
    res.loc[idx,'bh_pass_family_q10']=np.array(q)<=0.10
# overall
pvals=res['p_boot'].fillna(1.0).clip(0,1).values
res['bh_q_all']=bh_fdr(pvals,0.10)
res['bh_pass_all_q10']=res['bh_q_all']<=0.10
m=len(res)
res['bonf_p_all']=np.minimum(1.0, res['p_boot'].fillna(1.0)*m)
res['bonf_pass_05_all']=res['bonf_p_all']<=0.05

# discovery fold stability by slate_date order (4 folds)
# assign folds
dates_sorted=sorted(oosb['slate_date'].dropna().unique())
fold_map={}
for i,d in enumerate(dates_sorted):
    fold_map[d]=i % 4
oosb=oosb.copy()
oosb['fold']=oosb['slate_date'].map(fold_map)

fold_rows=[]
for f in filters:
    sub=oosb.loc[f['mask_oos']]
    fold_hits=[]
    for fold in range(4):
        sf=sub[sub['fold']==fold]
        if len(sf)>=20:
            fold_hits.append(float(sf['hit'].mean()-sf['price'].mean()))
    fold_rows.append({'rule':f['name'],'n_folds_valid':len(fold_hits),'fold_edge_pp_mean':(np.mean(fold_hits)*100 if fold_hits else np.nan),'fold_edge_pp_min':(np.min(fold_hits)*100 if fold_hits else np.nan),'fold_edge_pp_max':(np.max(fold_hits)*100 if fold_hits else np.nan),'fold_same_sign':(len(fold_hits)>=2 and (all(x>0 for x in fold_hits) or all(x<0 for x in fold_hits)))})
fold_df=pd.DataFrame(fold_rows)
res=res.merge(fold_df,on='rule',how='left')

res.to_csv(os.path.join(OUT,'discovery_ledger.csv'), index=False)

# ---- freeze candidates ----
# Criteria: n>=100, dates>=5, games>=30, BH pass family q10, fold_same_sign, abs(edge)>=1pp
candidates=res[(res['n']>=100)&(res['dates']>=5)&(res['games']>=30)&(res['bh_pass_family_q10'])&(res['fold_same_sign'])&(res['edge_pp'].abs()>=1.0)].copy()
candidates=candidates.sort_values(['bh_q_family','p_boot'])
candidates.to_csv(os.path.join(OUT,'frozen_candidates.csv'), index=False)
print('candidates', len(candidates))

# ---- holdout scoring (one pass) ----
hold_rows=[]
for _,cand in candidates.iterrows():
    f=next(x for x in filters if x['name']==cand['rule'])
    r=summarize(holdb, f['mask_hold'], cand['rule'], cand['family'], 'holdout')
    # add discovery info
    r['disc_n']=int(cand['n']); r['disc_hit']=cand['hit_rate']; r['disc_price']=cand['price_mean']; r['disc_edge_pp']=cand['edge_pp']
    r['disc_bh_q_family']=cand['bh_q_family']; r['disc_bh_q_all']=cand['bh_q_all']; r['disc_folds_same_sign']=bool(cand['fold_same_sign'])
    # verdict
    if r['n'] < 30 or r['dates'] < 2:
        verdict='INCONCLUSIVE'
    else:
        same_sign = (np.sign(r['edge_pp']) == np.sign(cand['edge_pp'])) if pd.notna(r['edge_pp']) else False
        # also require holdout hit-rate not below 80%? no - the question is effect on 80-95 legs; edge sign replication matters
        # but also check if still >=80% hit
        if same_sign and abs(r['edge_pp'])>=0.5:
            verdict='CONFIRMED_DIRECTION'
        elif same_sign:
            verdict='WEAK_CONFIRM'
        else:
            verdict='NOT_CONFIRMED'
    r['verdict']=verdict
    hold_rows.append(r)
hold_res=pd.DataFrame(hold_rows)
hold_res.to_csv(os.path.join(OUT,'holdout_results.csv'), index=False)

# ---- also score ALL filters on holdout for transparency (marked as not frozen) ----
all_hold=[]
for f in filters:
    r=summarize(holdb, f['mask_hold'], f['name'], f['family'], 'holdout_all')
    all_hold.append(r)
all_hold_df=pd.DataFrame(all_hold)
all_hold_df.to_csv(os.path.join(OUT,'holdout_all_filters.csv'), index=False)

# ---- baseline summaries ----
baseline = {
 'oos_band': summarize(oosb, pd.Series(True,index=oosb.index),'baseline_all','baseline','oos'),
 'hold_band': summarize(holdb, pd.Series(True,index=holdb.index),'baseline_all','baseline','hold'),
 'oos_band_dates': sorted(oosb['slate_date'].unique().tolist()),
 'hold_band_dates': sorted(holdb['slate_date'].unique().tolist()),
 'n_filters_tested': len(filters),
 'n_candidates_frozen': len(candidates),
}
with open(os.path.join(OUT,'summary.json'),'w') as f: json.dump(baseline,f,indent=2,default=str)

# ---- monotonic checks ----
mono={}
# rest buckets
for name, masko, maskh in [('rest==1(b2b)', oosb['rest_days']==1, holdb['rest_days']==1),
                           ('rest==2', oosb['rest_days']==2, holdb['rest_days']==2),
                           ('rest==3', oosb['rest_days']==3, holdb['rest_days']==3),
                           ('rest>=4', oosb['rest_days']>=4, holdb['rest_days']>=4)]:
    so=oosb[masko]; sh=holdb[maskh]
    mono[name]={'oos_n':len(so),'oos_hit':float(so['hit'].mean()) if len(so) else None,'oos_edge_pp':float((so['hit']-so['price']).mean()*100) if len(so) else None,
                'hold_n':len(sh),'hold_hit':float(sh['hit'].mean()) if len(sh) else None,'hold_edge_pp':float((sh['hit']-sh['price']).mean()*100) if len(sh) else None}
with open(os.path.join(OUT,'monotonic_rest.json'),'w') as f: json.dump(mono,f,indent=2)

print('done')
print('baseline oos', baseline['oos_band'])
print('baseline hold', baseline['hold_band'])
