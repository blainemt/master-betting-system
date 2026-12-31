import pandas as pd, numpy as np, re, json, os
from itertools import combinations

BASE = '/workspace/master-betting/research/gb200_zero_miss/inputs'
OUT = '/workspace/master-betting/research/freebuff_runs/gb200_036_work'
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(36)

# ---------- Load NCAAF legs from 85-95 universe ----------
k = pd.read_csv(f'{BASE}/kalshi_legs_85_95.csv.gz')
cf = k[k.sport.str.upper() == 'NCAAF'].copy()
cf['game_id'] = cf['game'].str.split(':').str[-1]
# canonical: keep the favourite/higher-ask row per ticker (single-row tickers dominate)
cf = cf.sort_values('ask', ascending=False).drop_duplicates('kalshi_ticker').reset_index(drop=True)

def mkt_of(t):
    if 'SPREAD' in t: return 'Spread'
    if 'TOTAL' in t: return 'Total'
    if 'GAME' in t: return 'ML'
    return 'Other'
def team_of(t):
    suf = t.split('-')[-1]
    m = re.match(r'^([A-Z]+)(\d+)?$', suf)
    return m.group(1) if m else None
def num_of(t):
    suf = t.split('-')[-1]
    m = re.match(r'^([A-Z]+)(\d+)?$', suf)
    return int(m.group(2)) if (m and m.group(2)) else None

cf['mkt'] = cf['kalshi_ticker'].map(mkt_of)
cf['team'] = cf['kalshi_ticker'].map(team_of)
cf['num'] = cf['kalshi_ticker'].map(num_of)
cf['y'] = cf['outcome_hit'].astype(float)
cf['p'] = cf['ask'].astype(float)
cf['date_s'] = cf['date'].astype(str)

# ---------- Build same-game pairs ----------
rows = []
for gid, sub in cf.groupby('game_id'):
    if len(sub) < 2: continue
    recs = sub[['kalshi_ticker','mkt','team','num','y','p','side']].to_dict('records')
    for a, b in combinations(recs, 2):
        # canonical market key
        key = tuple(sorted([a['mkt'], b['mkt']]))
        if a['mkt'] in ('Spread','ML') and b['mkt'] in ('Spread','ML'):
            same_team = (a['team'] == b['team'])
        else:
            same_team = None
        if a['mkt'] == 'Spread' and b['mkt'] == 'Spread' and same_team and a['num'] != b['num']:
            nested = True
        else:
            nested = False
        rows.append(dict(game_id=gid, date=sub['date'].iloc[0],
                         m1=a['mkt'], m2=b['mkt'], key=key,
                         same_team=same_team, nested=nested,
                         y1=a['y'], y2=b['y'], p1=a['p'], p2=b['p']))
pairs = pd.DataFrame(rows)
pairs['both'] = pairs.y1 * pairs.y2
pairs['indep_prod'] = None  # filled per-group later
pairs['both_ask'] = pairs.p1 * pairs.p2

def phi_from_pairs(df):
    # phi correlation between y1,y2 from 2x2 counts
    n = len(df)
    if n == 0: return np.nan
    n11 = df['both'].sum(); n1_ = df['y1'].sum(); n_1 = df['y2'].sum()
    n00 = n - n1_ - n_1 + n11
    denom = np.sqrt(max(n1_*(n-n1_)*(n_1)*(n-n_1), 0.0))
    if denom == 0: return np.nan
    return (n11*n - n1_*n_1)/denom

def group_stats(df, groups_n):
    n = len(df)
    h1 = df.y1.mean(); h2 = df.y2.mean()
    both = df.both.mean(); indep = h1*h2
    both_ask = df.both_ask.mean()
    return dict(n_pairs=int(n), n_games=int(groups_n), hit1=float(h1), hit2=float(h2),
                both=float(both), indep=float(indep), delta=float(both-indep),
                ask_prod=float(both_ask), delta_vs_ask=float(both-both_ask),
                phi=float(phi_from_pairs(df)))

def boot_cluster(df, games, B=300):
    """Cluster bootstrap by game for delta, both, indep, phi."""
    gids = df.game_id.unique()
    # precompute per-game arrays
    by_g = {g: d for g, d in df.groupby('game_id')}
    deltas=[]; boths=[]; indeps=[]; phis=[]; dsa=[]
    for _ in range(B):
        pick = rng.choice(gids, size=len(gids), replace=True)
        parts = [by_g[g] for g in pick]
        d = pd.concat(parts, ignore_index=True)
        s = group_stats(d, len(gids))
        deltas.append(s['delta']); boths.append(s['both']); indeps.append(s['indep'])
        phis.append(s['phi']); dsa.append(s['delta_vs_ask'])
    def ci(a):
        a = np.array([x for x in a if np.isfinite(x)])
        if len(a)==0: return [np.nan, np.nan]
        return [float(np.percentile(a,5)), float(np.percentile(a,95))]
    return dict(delta_ci90=ci(deltas), both_ci90=ci(boths), indep_ci90=ci(indeps),
                phi_ci90=ci(phis), dsa_ci90=ci(dsa))

# ---------- Categories ----------
def cat_of(row):
    key = row['key']
    if key == ('Spread','Total'): return 'Spread+Total'
    if key == ('ML','Spread'):
        return 'ML+Spread(same-team)' if row['same_team'] else 'ML+Spread(cross-team)'
    if key == ('ML','Total'): return 'ML+Total'
    if key == ('Spread','Spread'):
        if row['nested']: return 'Spread+Spread(same-team nested)'
        return 'Spread+Spread(same-team)' if row['same_team'] else 'Spread+Spread(cross-team)'
    if key == ('Total','Total'): return 'Total+Total(nested)'
    if key == ('ML','ML'): return 'ML+ML(same-game)'
    return '+'.join(key)

pairs['cat'] = pairs.apply(cat_of, axis=1)

summary = {}
for cat, d in pairs.groupby('cat'):
    s = group_stats(d, d.game_id.nunique())
    s.update(boot_cluster(d, d.game_id.nunique(), B=300))
    summary[cat] = s

# all same-game pairs pooled (weighted) & cross-game control not needed
# time folds: chronological 3 folds by date
dates = sorted(cf['date_s'].unique())
fold_edges = [dates[0], dates[len(dates)//3], dates[2*len(dates)//3], dates[-1]]
def fold_of(dt):
    if dt < fold_edges[1]: return 'F1'
    if dt < fold_edges[2]: return 'F2'
    return 'F3'
pairs['fold'] = pairs['date'].astype(str).map(fold_of)

fold_summary = {}
for cat, d in pairs.groupby('cat'):
    fs = {}
    for fold, dd in d.groupby('fold'):
        s = group_stats(dd, dd.game_id.nunique())
        fs[fold] = dict(n_pairs=s['n_pairs'], both=s['both'], indep=s['indep'], delta=s['delta'], phi=s['phi'])
    fold_summary[cat] = fs

# ---------- Multiple-testing ledger ----------
# variants = each category x (overall + 3 folds) => count
ledger = []
for cat, s in summary.items():
    # two-sided binomial-ish z on delta using cluster SE approx from bootstrap
    ci = s['delta_ci90']
    ledger.append(dict(variant=f'cat::{cat}', scope='all', n_pairs=s['n_pairs'],
                       n_games=s['n_games'], both=round(s['both'],4), indep=round(s['indep'],4),
                       delta=round(s['delta'],4), phi=round(s['phi'],4),
                       delta_ci90_lo=round(ci[0],4), delta_ci90_hi=round(ci[1],4)))
    for fold, fs in fold_summary[cat].items():
        ledger.append(dict(variant=f'cat::{cat}', scope=fold, n_pairs=fs['n_pairs'],
                           n_games=None, both=round(fs['both'],4), indep=round(fs['indep'],4),
                           delta=round(fs['delta'],4), phi=round(fs['phi'],4),
                           delta_ci90_lo=None, delta_ci90_hi=None))

# BH on overall categories (p approximate via permutation of game labels within category)
# do a label-permutation p-value clustered by game for delta for each category
perm_stats = {}
for cat, d in pairs.groupby('cat'):
    obs = d.both.mean() - d.y1.mean()*d.y2.mean()
    gids = d.game_id.unique()
    # permutation: shuffle y2 within the pair pool grouped by game? Simpler: swap y1/y2 within random pairs
    cnt = 0; B=500
    y1v = d.y1.values.copy(); y2v = d.y2.values.copy()
    for _ in range(B):
        idx = rng.permutation(len(d))
        b = (y1v * y2v[idx]).mean()
        delta = b - y1v.mean()*y2v[idx].mean()
        if abs(delta) >= abs(obs): cnt += 1
    perm_stats[cat] = dict(obs=float(obs), p_perm=float((cnt+1)/(B+1)))

ledger_df = pd.DataFrame(ledger)
ledger_df.to_csv(f'{OUT}/gb200_036_variant_ledger.csv', index=False)

# BH q=0.10 over overall categories
cats_sorted = sorted(perm_stats.items(), key=lambda x: x[1]['p_perm'])
m = len(cats_sorted)
bh = []
for rank,(cat,ps) in enumerate(cats_sorted, start=1):
    q_thresh = 0.10 * rank / m
    bh.append((cat, ps['p_perm'], q_thresh))
    perm_stats[cat]['bh_q'] = 0.10
    perm_stats[cat]['bh_pass'] = bool(ps['p_perm'] <= q_thresh)

# ---------- Real combo tickets ----------
d = pd.read_parquet(f'{BASE}/real_distinct_legs.parquet')
c = d[d.sport == 'cfb'].copy()
real_groups = []
for (tk, gk), sub in c.groupby(['ticket','game_key']):
    if len(sub) >= 2:
        actual_joint = float(sub['hit'].min())
        prod_price = float(sub['price'].prod())
        real_groups.append(dict(ticket=tk, game_key=gk, n=int(len(sub)),
                                price_prod=prod_price, actual_joint=actual_joint,
                                hit_mean=float(sub['hit'].mean()),
                                market_mix='+'.join(sorted(sub['mtype2'].fillna('na').unique()))))
real_groups_df = pd.DataFrame(real_groups)

# Dec 25-26 preholdout real legs (ncaaf tickets)
rows = [json.loads(l) for l in open(f'{BASE}/real_legs_preholdout.jsonl')]
pf = pd.DataFrame(rows)
nf = pf[pf.sport == 'ncaaf'].copy()
nf['game'] = nf['ticker'].str.extract(r'-(2[0-9][A-Z]{3}[0-9]{2}[A-Z]+)-')[0]
pre_groups = []
for (tk, gk), sub in nf.groupby(['combo','game']):
    if len(sub) >= 2:
        pre_groups.append(dict(combo=tk, game=gk, n=int(len(sub)),
                               price_prod=float(sub['ask'].astype(float).prod()),
                               results=','.join(sub['result'].astype(str)),
                               hit_all=bool((sub['result']=='hit').all()),
                               any_unfinalized=bool((sub['result']=='unfinalized').any())))
pre_groups_df = pd.DataFrame(pre_groups)

# ---------- Same-player check ----------
sp_kalshi = int(cf['player'].notna().sum()) if 'player' in cf.columns else 0
sp_real = int(c[ (c['mtype2'].isin(['player','player_prop'])) ].shape[0])
fs = pd.read_parquet(f'{BASE}/fs_parlay_legs.parquet', columns=['sport'])
fs_sports = fs['sport'].value_counts().to_dict()

out = dict(
    n_legs=int(len(cf)), n_games=int(cf.game_id.nunique()), n_dates=int(cf.date_s.nunique()),
    date_min=cf.date_s.min(), date_max=cf.date_s.max(), base_hit=float(cf.y.mean()),
    mkt_counts=cf['mkt'].value_counts().to_dict(),
    n_pair_total=int(len(pairs)),
    category_summary=summary,
    fold_summary=fold_summary,
    permutation=perm_stats,
    bh_table=bh,
    ledger_variants=int(len(ledger_df)),
    real_same_game_groups=real_groups_df.to_dict('records'),
    real_same_game_group_count=int(len(real_groups_df)),
    prematch_dec25_26_same_game=pre_groups_df.to_dict('records'),
    same_player_kalshi_legs=sp_kalshi,
    fs_parlay_sports=fs_sports,
    ncaaf_in_fs_parlay=int(fs_sports.get('NCAAF', 0) + fs_sports.get('CFB', 0)),
    holdout_rows_ncaaf=int((c.get('is_holdout', pd.Series(dtype=float)).fillna(0).astype(int) == 1).sum()),
)
with open(f'{OUT}/gb200_036_summary.json', 'w') as f:
    json.dump(out, f, indent=1, default=str)

print(json.dumps({k: out[k] for k in ['n_legs','n_games','n_dates','base_hit','mkt_counts','n_pair_total','ledger_variants','same_player_kalshi_legs','ncaaf_in_fs_parlay','holdout_rows_ncaaf']}, indent=1))
print('\n=== CATEGORY SUMMARY ===')
ct = pd.DataFrame(summary).T
cols=['n_pairs','n_games','hit1','hit2','both','indep','delta','ask_prod','delta_vs_ask','phi']
print(ct[cols].round(4).to_string())
print('\n=== CIs ===')
for cat,s in summary.items():
    print(cat, 'deltaCI', [round(x,4) for x in s['delta_ci90']], 'phiCI', [round(x,4) for x in s['phi_ci90']], 'dsaCI',[round(x,4) for x in s['dsa_ci90']])
print('\n=== FOLDS ===')
for cat,fs in fold_summary.items():
    print(cat, {f:(round(v['delta'],4), round(v['phi'],3), v['n_pairs']) for f,v in fs.items()})
print('\n=== PERM/BH ===')
for cat,ps in perm_stats.items():
    print(cat, round(ps['obs'],4), 'p=',round(ps['p_perm'],4), 'pass=',ps['bh_pass'])
print('\n=== REAL SAME-GAME GROUPS ===')
print(real_groups_df.to_string())
print('\n=== PREHOLD Dec25-26 same-game groups ===')
print(pre_groups_df.to_string())
