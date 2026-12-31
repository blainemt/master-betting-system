import json, math, os, hashlib
import numpy as np
import pandas as pd

INP = '/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet'
OUT_DIR = '/workspace/master-betting/research/freebuff_runs/gb200_014_r1_work2'
os.makedirs(OUT_DIR, exist_ok=True)

df = pd.read_parquet(INP)
nhl = df[df['sport'].str.lower()=='nhl'].copy()
nhl['price'] = pd.to_numeric(nhl['price'], errors='coerce')
nhl = nhl[(nhl['price']>=0.80)&(nhl['price']<=0.95)].copy()
nhl['hit'] = pd.to_numeric(nhl['hit'], errors='coerce')
nhl = nhl[nhl['hit'].isin([0,1])].copy()
nhl['placed_date'] = pd.to_datetime(nhl['placed_date'])
nhl['disc'] = nhl['is_holdout'] == 0
nhl['hold'] = nhl['is_holdout'] == 1
# safety
assert (nhl.loc[nhl['hold'],'placed_date'] >= pd.Timestamp('2026-12-28')).all()
assert (nhl.loc[nhl['disc'],'placed_date'] < pd.Timestamp('2026-12-28')).all()

# folds by date tertiles on discovery
disc_dates = sorted(nhl.loc[nhl['disc'],'placed_date'].dt.date.unique())
# 3 folds
n = len(disc_dates)
folds = {}
for i,d in enumerate(disc_dates):
    if i < n/3: folds[d]='F1'
    elif i < 2*n/3: folds[d]='F2'
    else: folds[d]='F3'
nhl['fold'] = nhl['placed_date'].dt.date.map(folds)

def cluster_p(df_sub):
    # two-sided cluster-robust by game_key: test mean(hit-price)=0
    if len(df_sub)==0: return None
    g = df_sub.groupby('game_key').apply(lambda x: pd.Series({'n':len(x),'s':(x['hit']-x['price']).sum()}))
    if len(g) < 3: 
        # fallback simple binomial-ish normal approx
        mu = (df_sub['hit']-df_sub['price']).mean()
        se = (df_sub['hit']-df_sub['price']).std(ddof=1)/math.sqrt(len(df_sub))
        if se==0: return 1.0
        z = mu/se
        return float(2*(1-0.5*(1+math.erf(abs(z)/math.sqrt(2)))))
    G = len(g)
    total_n = g['n'].sum()
    mean_diff = g['s'].sum()/total_n
    # cluster-robust variance of mean
    # sum (s_g - n_g*mean_diff)^2 / (G-1) * G/(G-1?) standard cluster formula
    num = ((g['s'] - g['n']*mean_diff)**2).sum()
    var = (G/(G-1)) * num / (total_n**2)
    if var <= 0: return 1.0
    se = math.sqrt(var)
    z = mean_diff/se
    p = 2*(1-0.5*(1+math.erf(abs(z)/math.sqrt(2))))
    return float(p)

def summarize(df_sub, label):
    out={'rule':label,'n':int(len(df_sub)),'hits':int(df_sub['hit'].sum()),'hit_rate':float(df_sub['hit'].mean()) if len(df_sub) else None,'avg_price':float(df_sub['price'].mean()) if len(df_sub) else None}
    if len(df_sub):
        out['edge_pp'] = float((df_sub['hit'].mean()-df_sub['price'].mean())*100)
        out['games'] = int(df_sub['game_key'].nunique())
        out['dates'] = int(df_sub['placed_date'].dt.date.nunique())
        out['p_cluster'] = cluster_p(df_sub)
    else:
        out['edge_pp']=None; out['games']=0; out['dates']=0; out['p_cluster']=None
    return out

def fold_stability(df_disc, mask):
    # fold stability: count folds with same sign as overall discovery edge and n>=8
    sub = df_disc[mask(df_disc)]
    if len(sub)==0: return {'folds':'0/0','same_sign_folds':0,'valid_folds':0,'fold_detail':[]}
    overall_edge = (sub['hit']-sub['price']).mean()
    sign = 1 if overall_edge>=0 else -1
    detail=[]
    same=0; valid=0
    for f in ['F1','F2','F3']:
        sf = sub[sub['fold']==f]
        if len(sf)>=8 and sf['game_key'].nunique()>=2:
            valid+=1
            e = float((sf['hit']-sf['price']).mean())
            s = 1 if e>=0 else -1
            if s==sign: same+=1
            detail.append({'fold':f,'n':int(len(sf)),'hit':float(sf['hit'].mean()),'price':float(sf['price'].mean()),'edge_pp':e*100})
    return {'folds':f"{same}/{valid}",'same_sign_folds':same,'valid_folds':valid,'fold_detail':detail}

# define variants (NEW / refill-focused)
variants = []

def add(name, mask_fn, rationale):
    variants.append({'name':name,'mask':mask_fn,'rationale':rationale})

# Baselines
add('NHL all 80-95 pregame+live (baseline)', lambda d: pd.Series(True, index=d.index), 'baseline')
add('NHL pregame only', lambda d: d['live']==False, 'exclude live (pregame-knowable)')
add('NHL live only', lambda d: d['live']==True, 'live only')

# mtype2 splits (some red-team but needed as base; mark)
add('mtype2=prop_pts', lambda d: d['mtype2']=='prop_pts', 'prop_pts')
add('mtype2=prop_goal', lambda d: d['mtype2']=='prop_goal', 'prop_goal')
add('mtype2=prop_ast', lambda d: d['mtype2']=='prop_ast', 'prop_ast')
add('mtype2=total', lambda d: d['mtype2']=='total', 'total')
add('mtype2=team_total', lambda d: d['mtype2']=='team_total', 'team_total')
add('mtype2=spread (mtype2)', lambda d: d['mtype2']=='spread', 'spread only (mtype2)')
add('mtype2=alt_spread', lambda d: d['mtype2']=='alt_spread', 'alt_spread only')
add('spread-like (spread or alt_spread)', lambda d: d['mtype2'].isin(['spread','alt_spread']), 'combined spread-like')
add('mtype2=moneyline', lambda d: d['mtype2']=='moneyline', 'moneyline')

# price bands pregame (new granularity for actionability)
for lo,hi,label in [(0.80,0.85,'80-85'),(0.85,0.90,'85-90'),(0.90,0.92,'90-92'),(0.92,0.95,'92-95'),(0.90,0.95,'90-95')]:
    add(f'pregame price {label}', lambda d,lo=lo,hi=hi: (d['live']==False)&(d['price']>=lo)&(d['price']<hi if hi<0.95 else d['price']<=hi), f'pregame price {label}')
# red-team 92-95 inclusive
add('pregame price 92-95 inclusive', lambda d: (d['live']==False)&(d['price']>=0.92)&(d['price']<=0.95), 'red-team high price')

# prop_pts focused (largest mass) - NEW combos
add('prop_pts pregame', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False), 'prop_pts pregame base')
add('prop_pts pregame side=no', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['side']=='no'), 'prop_pts pregame NO')
add('prop_pts pregame side=yes', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['side']=='yes'), 'prop_pts pregame YES')
add('prop_pts pregame price 80-85', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['price']>=0.80)&(d['price']<0.85), 'prop_pts low band')
add('prop_pts pregame price 85-90', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['price']>=0.85)&(d['price']<0.90), 'prop_pts mid band')
add('prop_pts pregame price 90-92', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['price']>=0.90)&(d['price']<0.92), 'prop_pts 90-92')
add('prop_pts pregame price 92-95', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['price']>=0.92)&(d['price']<=0.95), 'prop_pts 92-95')
add('prop_pts pregame price 90-95', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['price']>=0.90)&(d['price']<=0.95), 'prop_pts 90-95')
add('prop_pts pregame opp_b2b', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['opp_b2b']==True), 'prop_pts opp on b2b')
add('prop_pts pregame opp_rested', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['opp_b2b']==False), 'prop_pts opp rested')
add('prop_pts pregame b2b', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['b2b']==True), 'prop_pts player b2b')
add('prop_pts pregame not b2b', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['b2b']==False), 'prop_pts player rested')
add('prop_pts pregame rest>=3', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(pd.to_numeric(d['rest_days'],errors='coerce')>=3), 'prop_pts rest>=3')
add('prop_pts pregame home', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['home_away']=='home'), 'prop_pts home')
add('prop_pts pregame away', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['home_away']=='away'), 'prop_pts away')
add('prop_pts pregame lead_h<=1h', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(pd.to_numeric(d['lead_h'],errors='coerce')<=1), 'prop_pts late pregame')
add('prop_pts pregame lead_h>3h', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(pd.to_numeric(d['lead_h'],errors='coerce')>3), 'prop_pts early pregame')
add('prop_pts pregame clean_rest (no b2b, opp rested)', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['b2b']==False)&(d['opp_b2b']==False), 'clean rest')
add('prop_pts pregame fatigue (b2b or opp_b2b)', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&((d['b2b']==True)|(d['opp_b2b']==True)), 'fatigue involved')

# prop_goal focused
add('prop_goal pregame', lambda d: (d['mtype2']=='prop_goal')&(d['live']==False), 'prop_goal pregame')
add('prop_goal pregame price 80-89', lambda d: (d['mtype2']=='prop_goal')&(d['live']==False)&(d['price']>=0.80)&(d['price']<0.89), 'prop_goal 80-89')
add('prop_goal pregame price 89-95', lambda d: (d['mtype2']=='prop_goal')&(d['live']==False)&(d['price']>=0.89)&(d['price']<=0.95), 'prop_goal 89-95')
add('prop_goal pregame price 92-95', lambda d: (d['mtype2']=='prop_goal')&(d['live']==False)&(d['price']>=0.92)&(d['price']<=0.95), 'prop_goal 92-95')

# side
add('side=no pregame', lambda d: (d['live']==False)&(d['side']=='no'), 'NO side pregame')
add('side=yes pregame', lambda d: (d['live']==False)&(d['side']=='yes'), 'YES side pregame')

# totals
add('total pregame side=no', lambda d: (d['mtype2']=='total')&(d['live']==False)&(d['side']=='no'), 'total NO pregame')
add('total pregame side=yes', lambda d: (d['mtype2']=='total')&(d['live']==False)&(d['side']=='yes'), 'total YES pregame')

# model/cal_p availability (new)
add('has model_p pregame', lambda d: (d['live']==False)&d['model_p'].notna(), 'model_p present')
add('no model_p pregame', lambda d: (d['live']==False)&d['model_p'].isna(), 'no model_p')
add('has cal_p >= price pregame', lambda d: (d['live']==False)&d['cal_p'].notna()&(pd.to_numeric(d['cal_p'],errors='coerce')>=d['price']), 'cal_p agrees/above')
add('has cal_p < price pregame', lambda d: (d['live']==False)&d['cal_p'].notna()&(pd.to_numeric(d['cal_p'],errors='coerce')<d['price']), 'cal_p below price')
add('cal_p gap >= 0.05 pregame', lambda d: (d['live']==False)&d['cal_p'].notna()&((pd.to_numeric(d['cal_p'],errors='coerce')-d['price'])>=0.05), 'cal_p edge >=5pp')
add('cal_p gap < -0.05 pregame', lambda d: (d['live']==False)&d['cal_p'].notna()&((pd.to_numeric(d['cal_p'],errors='coerce')-d['price'])<=-0.05), 'cal_p below by 5pp')

# prot
add('prot=True', lambda d: d['prot']==True, 'protected')
add('prot=False pregame', lambda d: (d['prot']==False)&(d['live']==False), 'not protected pregame')

# rest combos
add('pregame rest>=3', lambda d: (d['live']==False)&(pd.to_numeric(d['rest_days'],errors='coerce')>=3), 'rest >=3')
add('pregame b2b', lambda d: (d['live']==False)&(d['b2b']==True), 'b2b')
add('pregame opp_b2b', lambda d: (d['live']==False)&(d['opp_b2b']==True), 'opp b2b')

# away/home
add('pregame away', lambda d: (d['live']==False)&(d['home_away']=='away'), 'away')
add('pregame home', lambda d: (d['live']==False)&(d['home_away']=='home'), 'home')

# NEW combined: prop_pts pregame side=no price 85-92 (sweet spot test)
add('prop_pts pregame side=no price 85-92', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['side']=='no')&(d['price']>=0.85)&(d['price']<0.92), 'sweet spot combo')
add('prop_pts pregame side=no price 90-95', lambda d: (d['mtype2']=='prop_pts')&(d['live']==False)&(d['side']=='no')&(d['price']>=0.90)&(d['price']<=0.95), 'high price pts no')

# anti-portfolio: high price but negative model gap (if any)
add('pregame price>=90 & no model_p', lambda d: (d['live']==False)&(d['price']>=0.90)&d['model_p'].isna(), 'high price no model')

# team_total
add('team_total pregame', lambda d: (d['mtype2']=='team_total')&(d['live']==False), 'team_total pregame')

print('variants:', len(variants))
# dedupe by name
seen=set(); uniq=[]
for v in variants:
    if v['name'] in seen: 
        continue
    seen.add(v['name']); uniq.append(v)
variants=uniq
print('unique variants:', len(variants))

disc = nhl[nhl['disc']].copy()
hold = nhl[nhl['hold']].copy()

rows=[]
for v in variants:
    m_disc = v['mask'](disc)
    m_hold = v['mask'](hold)
    ds = disc[m_disc]
    hs = hold[m_hold]
    sdisc = summarize(ds, v['name'])
    shold = summarize(hs, v['name'])
    fs = fold_stability(disc, v['mask'])
    rows.append({
        'name': v['name'],
        'rationale': v['rationale'],
        'disc_n': sdisc['n'], 'disc_hit': sdisc['hit_rate'], 'disc_price': sdisc['avg_price'], 'disc_edge_pp': sdisc['edge_pp'], 'disc_games': sdisc['games'], 'disc_dates': sdisc['dates'], 'disc_p': sdisc['p_cluster'],
        'folds': fs['folds'], 'same_sign_folds': fs['same_sign_folds'], 'valid_folds': fs['valid_folds'],
        'hold_n': shold['n'], 'hold_hit': shold['hit_rate'], 'hold_price': shold['avg_price'], 'hold_edge_pp': shold['edge_pp'], 'hold_games': shold['games'], 'hold_dates': shold['dates'], 'hold_p': shold['p_cluster'],
    })

res = pd.DataFrame(rows)
# BH
pvals = res['disc_p'].dropna()
m = len(pvals)
res['disc_p_rank'] = res['disc_p'].rank(method='min')
# compute BH q
def bh(ps):
    ps = np.asarray(ps, dtype=float)
    m = len(ps)
    order = np.argsort(ps)
    ranked = ps[order]
    q = ranked * m / (np.arange(m)+1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty_like(q)
    out[order]=q
    return np.clip(out,0,1)

maskp = res['disc_p'].notna()
res.loc[maskp,'bh_q'] = bh(res.loc[maskp,'disc_p'].values)
res.loc[~maskp,'bh_q'] = np.nan
res['bh_pass_0_10'] = res['bh_q'] <= 0.10
res['bonf_pass_0_05'] = res['disc_p'] <= (0.05/m if m else np.nan)

# verdict
verdicts=[]
for _,r in res.iterrows():
    if r['disc_n'] < 30 or pd.isna(r['disc_p']):
        verdicts.append('INCONCLUSIVE (small n)')
    elif r['hold_n'] < 10 or r['hold_games'] < 3:
        # holdout too small
        # can still be NOT CONFIRMED if discovery fails badly? but holdout is structurally small
        if r['bh_pass_0_10'] and r['same_sign_folds']>=2 and r['valid_folds']>=2:
            verdicts.append('INCONCLUSIVE (holdout n<10/games<3)')
        else:
            verdicts.append('NOT CONFIRMED (disc fails multiplicity/folds; holdout small)')
    else:
        disc_sign = 1 if (r['disc_edge_pp'] or 0) >= 0 else -1
        hold_sign = 1 if (r['hold_edge_pp'] or 0) >= 0 else -1
        same = disc_sign == hold_sign
        if r['bh_pass_0_10'] and r['same_sign_folds']>=2 and same:
            verdicts.append('CONFIRMED')
        elif not same:
            verdicts.append('NOT CONFIRMED (holdout sign flip)')
        else:
            verdicts.append('NOT CONFIRMED (fails BH/folds)')
res['verdict']=verdicts

res.to_csv(os.path.join(OUT_DIR,'variant_results.csv'), index=False)
res.to_json(os.path.join(OUT_DIR,'variant_results.json'), orient='records', indent=2)
# summary
summary = {
    'n_variants': int(len(res)),
    'n_bh_pass': int(res['bh_pass_0_10'].sum()),
    'n_bonf_pass': int(res['bonf_pass_0_05'].sum()),
    'disc_legs': int(len(disc)), 'hold_legs': int(len(hold)),
    'disc_dates': int(disc['placed_date'].dt.date.nunique()),
    'hold_dates': int(hold['placed_date'].dt.date.nunique()),
    'disc_games': int(disc['game_key'].nunique()),
    'hold_games': int(hold['game_key'].nunique()),
}
open(os.path.join(OUT_DIR,'summary.json'),'w').write(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
# print key rows
cols=['name','disc_n','disc_hit','disc_price','disc_edge_pp','disc_p','folds','hold_n','hold_hit','hold_price','hold_edge_pp','bh_q','verdict']
print('\n---KEY---')
for _,r in res.sort_values(['disc_p','disc_n'], ascending=[True,False]).head(20).iterrows():
    print({k:(round(r[k],4) if isinstance(r[k],float) else r[k]) for k in cols})
