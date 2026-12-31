import json, math, os, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')

OUT = 'research/freebuff_runs/00_FBQ-GB200-023-R1_work'
os.makedirs(OUT, exist_ok=True)

HOLDOUT_DATE = pd.Timestamp('2026-12-28')

# ---------- helpers ----------

def wilson_ci(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k/n
    denom = 1 + z*z/n
    center = (p + z*z/(2*n))/denom
    half = z*math.sqrt((p*(1-p) + z*z/(4*n))/n)/denom
    return (max(0, center-half), min(1, center+half))


def bh_fdr(pvals, q=0.10):
    m = len(pvals)
    if m == 0:
        return []
    order = np.argsort(pvals)
    ranked = np.empty(m)
    prev = 1.0
    for i in range(m-1, -1, -1):
        rank = i+1
        val = min(prev, pvals[order[i]] * m / rank)
        prev = val
        ranked[order[i]] = val
    return ranked.tolist()


def bootstrap_edge_p(hits, asks, n_boot=2000, seed=42):
    # paired bootstrap on (hit-ask) mean; two-sided p for mean!=0
    rng = np.random.default_rng(seed)
    x = (hits - asks).astype(float)
    n = len(x)
    if n < 5:
        return np.nan, np.nan, np.nan
    obs = x.mean()
    boots = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        boots.append(x[idx].mean())
    boots = np.array(boots)
    # centered bootstrap p-value
    centered = boots - obs
    p = 2*min((centered >= abs(obs)).mean(), (centered <= -abs(obs)).mean())
    p = min(1.0, max(0.0, p))
    lo, hi = np.quantile(boots, [0.05, 0.95])
    return float(p), float(lo), float(hi)


def summarize_mask(df, mask, name, family, sport='NCAAB', dataset=''):
    sub = df[mask].copy()
    n = len(sub)
    if n == 0:
        return {
            'family': family, 'dataset': dataset, 'sport': sport, 'rule': name,
            'n': 0, 'hits': 0, 'hit_rate': np.nan, 'price_mean': np.nan,
            'edge_pp': np.nan, 'wilson_lo': np.nan, 'wilson_hi': np.nan,
            'dates': 0, 'games': 0, 'p_edge_boot': np.nan, 'edge_boot_lo90': np.nan,
            'edge_boot_hi90': np.nan
        }
    hits = sub['hit'].astype(float).values
    prices = sub['price'].astype(float).values
    hit_rate = hits.mean()
    price_mean = prices.mean()
    edge = hit_rate - price_mean
    wl, wh = wilson_ci(hits.sum(), n)
    p_boot, lo90, hi90 = bootstrap_edge_p(pd.Series(hits), pd.Series(prices))
    dates = sub['slate_date'].nunique() if 'slate_date' in sub.columns else sub['date'].nunique() if 'date' in sub.columns else np.nan
    games = sub['game_key'].nunique() if 'game_key' in sub.columns else sub['gid'].nunique() if 'gid' in sub.columns else np.nan
    return {
        'family': family, 'dataset': dataset, 'sport': sport, 'rule': name,
        'n': int(n), 'hits': int(hits.sum()), 'hit_rate': float(hit_rate),
        'price_mean': float(price_mean), 'edge_pp': float(edge*100),
        'wilson_lo': float(wl), 'wilson_hi': float(wh),
        'dates': int(dates) if pd.notna(dates) else 0,
        'games': int(games) if pd.notna(games) else 0,
        'p_edge_boot': p_boot, 'edge_boot_lo90': lo90*100, 'edge_boot_hi90': hi90*100
    }


def add_bh(df, pcol='p_edge_boot'):
    out = df.copy()
    pvals = out[pcol].fillna(1.0).clip(0,1).values
    out['bh_q'] = bh_fdr(pvals, q=0.10)
    out['bh_pass_q10'] = out['bh_q'] <= 0.10
    m = len(out)
    out['bonf_p'] = np.minimum(1.0, out[pcol].fillna(1.0) * m)
    out['bonf_pass_05'] = out['bonf_p'] <= 0.05
    return out

# ---------- load real distinct CBB legs ----------
real = pd.read_parquet('research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
cbb = real[real['sport'].astype(str).str.lower().isin(['cbb','ncaab','college basketball'])].copy()
cbb['placed_date'] = pd.to_datetime(cbb['placed_date'], errors='coerce')
cbb['slate_date'] = cbb['placed_date'].dt.strftime('%Y-%m-%d')
cbb['price'] = pd.to_numeric(cbb['price'], errors='coerce')
cbb['hit'] = pd.to_numeric(cbb['hit'], errors='coerce')
cbb = cbb[cbb['hit'].isin([0,1]) & cbb['price'].notna()].copy()
cbb['is_holdout'] = cbb['is_holdout'].fillna(0).astype(int)
# 80-95 band
cbb_band = cbb[(cbb['price']>=0.80)&(cbb['price']<=0.95)].copy()
disc = cbb_band[cbb_band['is_holdout']==0].copy()
hold = cbb_band[cbb_band['is_holdout']==1].copy()

print('CBB real distinct band80-95 discovery', len(disc), 'holdout', len(hold))
print('disc dates', disc['slate_date'].nunique(), 'holdout dates', hold['slate_date'].nunique())

# ---------- load real_legs_preholdout for richer CBB context ----------
pre = pd.read_json('research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl', lines=True)
pre_cbb = pre[pre['sport'].astype(str).str.lower().isin(['cbb','ncaab','college basketball'])].copy()
pre_cbb['slate_date'] = pd.to_datetime(pre_cbb['slate_date'], errors='coerce')
pre_cbb['price'] = pd.to_numeric(pre_cbb['ask'], errors='coerce')
# result: W/L/?
pre_cbb['hit'] = pre_cbb['result'].map({'W':1,'L':0})
pre_cbb = pre_cbb[pre_cbb['hit'].isin([0,1]) & pre_cbb['price'].notna()].copy()
pre_cbb = pre_cbb[(pre_cbb['price']>=0.80)&(pre_cbb['price']<=0.95)].copy()
pre_cbb['is_holdout'] = (pre_cbb['slate_date'] >= HOLDOUT_DATE).astype(int)
pre_disc = pre_cbb[pre_cbb['is_holdout']==0].copy()
pre_hold = pre_cbb[pre_cbb['is_holdout']==1].copy()
# game key
pre_cbb['game_key'] = pre_cbb['event_id'].astype(str).where(pre_cbb['event_id'].notna(), pre_cbb['game'].astype(str))
pre_disc = pre_cbb[pre_cbb['is_holdout']==0].copy()
pre_hold = pre_cbb[pre_cbb['is_holdout']==1].copy()
print('preholdout CBB band', len(pre_cbb), 'disc', len(pre_disc), 'hold', len(pre_hold))
print('pre_disc dates', pre_disc['slate_date'].dt.strftime('%Y-%m-%d').nunique())

# ---------- load fs_parlay_legs NCAAB (supporting only, synthetic ask) ----------
fs = pd.read_parquet('research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
fs_cbb = fs[fs['sport']=='NCAAB'].copy()
fs_cbb['date'] = pd.to_datetime(fs_cbb['date'], errors='coerce')
fs_cbb['price'] = pd.to_numeric(fs_cbb['ask'], errors='coerce')
fs_cbb['hit'] = pd.to_numeric(fs_cbb['hit'], errors='coerce')
fs_cbb = fs_cbb[fs_cbb['hit'].isin([0,1]) & fs_cbb['price'].notna()].copy()
fs_band = fs_cbb[(fs_cbb['price']>=0.80)&(fs_cbb['price']<=0.95)].copy()
fs_band['slate_date'] = fs_band['date'].dt.strftime('%Y-%m-%d')
fs_band['game_key'] = fs_band['gid'].astype(str)
fs_disc = fs_band[fs_band['date'] < HOLDOUT_DATE].copy()
fs_hold = fs_band[fs_band['date'] >= HOLDOUT_DATE].copy()
print('fs NCAAB band', len(fs_band), 'disc', len(fs_disc), 'hold', len(fs_hold))

# ---------- load ncaab fc_finals for schedule-derived rest/b2b/3in4 ----------
fc = pd.read_parquet('research/gb200_zero_miss/ncaab/fc_finals.parquet')
# build team-game schedule
rows=[]
for _,r in fc.iterrows():
    gd = pd.to_datetime(r.get('gd') if pd.notna(r.get('gd')) else r.get('game_date'), errors='coerce')
    gid = r.get('gid')
    for side in ['home','away']:
        tid = r.get(f'{side}_id')
        if pd.isna(tid): continue
        rows.append({'team_id': int(tid), 'gid': str(gid), 'game_date': gd,
                     'side': side,
                     'team_score': r.get(f'{side}_score_l') if pd.notna(r.get(f'{side}_score_l')) else r.get(f'{side}_score'),
                     'opp_score': r.get('away_score_l') if side=='home' else r.get('home_score_l'),
                     'team_h1': r.get(f'{side}_h1'),
                     'pred_tempo': r.get('predicted_tempo'),
                     'tempo': r.get('tempo'),
                     'neutral': r.get('neutral_site'),
                     'min_games': r.get('min_games'),
                     'home_cont': r.get('home_continuity') if side=='home' else r.get('away_continuity'),
                     'away_cont': r.get('away_continuity') if side=='home' else r.get('home_continuity'),
                     'continuity': r.get('home_continuity') if side=='home' else r.get('away_continuity'),
                     'is_conf': r.get('home_conference') == r.get('away_conference')})
sched=pd.DataFrame(rows)
sched=sched.dropna(subset=['team_id','game_date']).copy()
sched=sched.sort_values(['team_id','game_date','gid'])
# compute rest/b2b/3in4
sched['prev_date']=sched.groupby('team_id')['game_date'].shift(1)
sched['rest_days']=(sched['game_date']-sched['prev_date']).dt.days
sched['b2b']=(sched['rest_days']==1).astype(float)
sched.loc[sched['rest_days'].isna(),'b2b']=np.nan
# 3-in-4: count games in prior 3 days including? three_in_four means 3 games in 4 days
# compute number of games in last 4 day window including current
# use rolling count by date
three=[]
for tid, g in sched.groupby('team_id'):
    dates=g['game_date'].tolist()
    for i,d in enumerate(dates):
        # games in window (d-3 days .. d) inclusive
        window=[x for x in dates if (d-x).days>=0 and (d-x).days<=3]
        three.append(len(window))
sched['games_in_4d']=three
sched['three_in_four']=(sched['games_in_4d']>=3).astype(float)
sched.loc[sched['rest_days'].isna(),'three_in_four']=np.nan # first game unknown
# prior game margin / blowout
sched['prev_team_score']=sched.groupby('team_id')['team_score'].shift(1)
sched['prev_opp_score']=sched.groupby('team_id')['opp_score'].shift(1)
sched['prev_margin']=pd.to_numeric(sched['prev_team_score'],errors='coerce')-pd.to_numeric(sched['prev_opp_score'],errors='coerce')
sched['prev_abs_margin']=sched['prev_margin'].abs()
sched['prev_blowout_15']=(sched['prev_abs_margin']>=15).astype(float)
sched['prev_blowout_20']=(sched['prev_abs_margin']>=20).astype(float)
sched.loc[sched['prev_margin'].isna(), ['prev_blowout_15','prev_blowout_20']]=np.nan
# games played count so far
sched['game_num']=sched.groupby('team_id').cumcount()+1

print('sched rows', len(sched), 'teams', sched['team_id'].nunique())
print('rest non_null', sched['rest_days'].notna().sum(), 'b2b rate', sched['b2b'].mean(), '3in4 rate', sched['three_in_four'].mean())

# ---------- join schedule features to oos_priced_legs ----------
oos = pd.read_parquet('research/gb200_zero_miss/ncaab/oos_priced_legs.parquet')
holdp = pd.read_parquet('research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet')

# need team id mapping via fc_finals by gid and team side
fc_key = fc[['gid','game_day','gd','home_id','away_id','neutral_site','predicted_tempo','min_games','home_continuity','away_continuity','home_games','away_games','home_prior_games','away_prior_games','is_conf']].copy() if False else None
# build per-gid info
fc2 = fc.copy()
fc2['gid_str']=fc2['gid'].astype(str)
fc2['gd_str']=pd.to_datetime(fc2['gd']).dt.strftime('%Y-%m-%d')

def enrich_priced(priced, sched):
    p=priced.copy()
    p['gid_str']=p['gid'].astype(str)
    p['gd_str']=pd.to_datetime(p['gd']).dt.strftime('%Y-%m-%d')
    # merge game info
    gcols=['gid_str','home_id','away_id','neutral_site','predicted_tempo','min_games','home_continuity','away_continuity','home_games','away_games','home_prior_games','away_prior_games','home_conference','away_conference','is_conf'] if 'is_conf' in fc2.columns else ['gid_str','home_id','away_id','neutral_site','predicted_tempo','min_games','home_continuity','away_continuity','home_games','away_games','home_prior_games','away_prior_games','home_conference','away_conference']
    ginfo=fc2[[c for c in gcols if c in fc2.columns]].drop_duplicates('gid_str')
    p=p.merge(ginfo,on='gid_str',how='left')
    # determine team_id for this leg
    # kind GAME/SPREAD/MONEYLINE etc: team column says 'home' or 'away'
    def get_tid(row):
        side=row.get('team')
        if side=='home': return row.get('home_id')
        if side=='away': return row.get('away_id')
        return np.nan
    p['team_id']=p.apply(get_tid,axis=1)
    # join schedule features
    scols=['team_id','gid','rest_days','b2b','three_in_four','games_in_4d','prev_margin','prev_abs_margin','prev_blowout_15','prev_blowout_20','game_num']
    ssmall=sched[scols].copy()
    ssmall['gid_str']=ssmall['gid'].astype(str)
    p=p.merge(ssmall[['team_id','gid_str','rest_days','b2b','three_in_four','games_in_4d','prev_margin','prev_abs_margin','prev_blowout_15','prev_blowout_20','game_num']], on=['team_id','gid_str'], how='left')
    # continuity for the team on this side
    p['team_continuity']=np.where(p['team']=='home', p.get('home_continuity'), p.get('away_continuity'))
    p['opp_continuity']=np.where(p['team']=='home', p.get('away_continuity'), p.get('home_continuity'))
    p['team_games']=np.where(p['team']=='home', p.get('home_games'), p.get('away_games'))
    p['is_conf_game']=(p.get('home_conference')==p.get('away_conference'))
    p['slate_date']=p['gd_str']
    p['game_key']=p['gid_str']
    p['price']=pd.to_numeric(p['ask'], errors='coerce')
    p['hit']=pd.to_numeric(p['y'], errors='coerce')
    return p

oos2=enrich_priced(oos, sched)
hold2=enrich_priced(holdp, sched)
for name,df in [('oos',oos2),('hold',hold2)]:
    b=df[(df['price']>=0.80)&(df['price']<=0.95)&df['hit'].isin([0,1])].copy()
    print(name,'band80-95',len(b),'rest_non_null',b['rest_days'].notna().sum(),'b2b_non_null',b['b2b'].notna().sum(),'3in4_non_null',b['three_in_four'].notna().sum(),'blowout_non_null',b['prev_blowout_20'].notna().sum(),'cont_non_null',b['team_continuity'].notna().sum(),'min_games_non_null',b['min_games'].notna().sum())

# save enriched
oos2.to_parquet(os.path.join(OUT,'oos_enriched.parquet'), index=False)
hold2.to_parquet(os.path.join(OUT,'hold_enriched.parquet'), index=False)
# also save sched summary
sched.to_csv(os.path.join(OUT,'team_schedule_features.csv'), index=False)
print('saved')
