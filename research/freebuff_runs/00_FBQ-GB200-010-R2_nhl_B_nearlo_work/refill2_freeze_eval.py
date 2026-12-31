#!/usr/bin/env python3
"""GB200-010-R2: freeze refill rules on discovery only, score once on holdout.

Freezes (1) all 25 discovery near-lock candidates passing the pre-set GB200-010
relaxed selection rule, (2) top 10 pre-set 80-95 priority rules (new masks),
(3) top 10 new non-candidate reference rules by conservative p. Then scores
all frozen rules once on holdout (is_holdout == 1, ET slate dates 2026-12-28/29)
and writes compact JSON + per-slate counts. No tuning on holdout.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
IN = ROOT / 'research/gb200_zero_miss/inputs'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R2_nhl_B_nearlo_work'
PRIOR = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010_work'
PRIOR.mkdir(parents=True, exist_ok=True)
WORK.mkdir(parents=True, exist_ok=True)
import sys
sys.path.insert(0, str(PRIOR))
from rules_nhl import ATOMS, mask_for  # noqa: E402


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key):
    if len(sub) < 2:
        return 1.0, 0
    r = (sub['hit'].to_numpy(float) - sub['price'].to_numpy(float))
    n = len(r)
    mu = r.mean()
    groups = sub[key].to_numpy()
    u = pd.Series(r - mu).groupby(groups).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0, G
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    return float(stats.t.sf(t, df=G - 1)), G


def stats_for(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, wilson_lo=None,
                    wilson_hi=None, p_edge_game=None, p_edge_date=None,
                    p_edge_binom=None, p_edge_cons=None, n_games=0, n_dates=0)
    k = int(sub['hit'].sum())
    h = k / n
    p = float(sub['price'].mean())
    e = h - p
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, 'game_key')
    pd_, nd = cluster_p_one_sided(sub, 'slate_date_et')
    p0 = min(max(p, 1e-9), 1 - 1e-9)
    pb = float(stats.binom.sf(k - 1, n, p0)) if k > 0 else 1.0
    return dict(n=int(n), hits=k, hit=round(h, 6), price=round(p, 6), edge=round(e, 6),
                wilson_lo=None if wlo is None else round(wlo, 6),
                wilson_hi=None if whi is None else round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_binom=round(pb, 6), p_edge_cons=round(min(1.0, max(pg, pd_, pb)), 6),
                n_games=int(ng), n_dates=int(nd))


# ---------------- load + derive NHL frame (same as scan) ----------------
df = pd.read_parquet(IN / 'real_distinct_legs.parquet')
nhl = df[df['sport'].str.lower() == 'nhl'].copy().reset_index(drop=True)
st = pd.to_datetime(nhl['start'], utc=True).dt.tz_convert('America/New_York')
nhl['slate_date_et'] = st.dt.strftime('%Y-%m-%d')
nhl['start_hour_et'] = st.dt.hour
nhl['weekday_et'] = st.dt.dayofweek
nhl['weekend_et'] = nhl['weekday_et'] >= 5
nhl['price_cent'] = (nhl['price'] * 100).round().astype(int)
nhl['fallback_cal_eq_price'] = (nhl['cal_p'].notna()) & (np.isclose(nhl['cal_p'].fillna(-1), nhl['price']))
nhl['has_model'] = nhl['model_p'].notna() | nhl['cal_p'].notna()
# player_multi_leg on full nhl (same as scan)
nhl['player_multi_leg'] = False
pm = nhl[nhl['player'].notna()].groupby(['game_key', 'player']).size()
multi_keys = set(pm[pm >= 2].index.tolist())
nhl['player_multi_leg'] = [((g, p) in multi_keys) if pd.notna(p) else False
                           for g, p in zip(nhl['game_key'], nhl['player'])]
# joined preholdout features: only preholdout keys exist; holdout gets NaN -> rules no coverage
rows = []
with open(IN / 'real_legs_preholdout.jsonl') as f:
    for line in f:
        r = json.loads(line)
        if str(r.get('sport', '')).lower() == 'nhl':
            rows.append(r)
rl = pd.DataFrame(rows)
rl['key'] = rl['ticker'].astype(str) + '|' + rl['side'].astype(str)
feat_cols = ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min',
             'n_prior', 'pos', 'stat', 'line', 'live_state_reason']
rlg = rl.sort_values('live_state_reason', na_position='last').groupby('key').agg(
    {c: 'first' for c in feat_cols})
nhl['key'] = nhl['market_ticker'].astype(str) + '|' + nhl['side'].astype(str)
nhl = nhl.merge(rlg, left_on='key', right_index=True, how='left')
for c in ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min', 'n_prior']:
    nhl[c] = pd.to_numeric(nhl[c], errors='coerce')
nhl['has_live_state_text'] = nhl['live_state_reason'].notna()

disc = nhl[nhl['is_holdout'] == 0].copy().reset_index(drop=True)
hold = nhl[nhl['is_holdout'] == 1].copy().reset_index(drop=True)
date_counts = disc.groupby('slate_date_et').size().sort_index()
cum = date_counts.cumsum() / date_counts.sum()
fold_of_date = {d: (1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)) for d, c in cum.items()}
disc['fold'] = disc['slate_date_et'].map(fold_of_date)

# ---------------- rule token evaluator ----------------
TOKEN_FUNCS = {
    # old/new atoms not in rules_nhl.ATOMS
    'price_cent=95': lambda d: d['price_cent'] == 95,
    'price_cent=96': lambda d: d['price_cent'] == 96,
    'price_cent=97': lambda d: d['price_cent'] == 97,
    'price_band[0.95,0.96)': lambda d: (d['price'] >= 0.95) & (d['price'] < 0.96),
    'price_band[0.96,0.97)': lambda d: (d['price'] >= 0.96) & (d['price'] < 0.97),
    'price_band[0.93,0.95)': lambda d: (d['price'] >= 0.93) & (d['price'] < 0.95),
    'l10_side_rate>=0.6': lambda d: d['l10_side_rate'] >= 0.6,
    'l10_side_rate>=0.7': lambda d: d['l10_side_rate'] >= 0.7,
    'l10_side_rate>=0.8': lambda d: d['l10_side_rate'] >= 0.8,
    'l10_side_rate>=0.9': lambda d: d['l10_side_rate'] >= 0.9,
    'l10_side_rate<=0.5': lambda d: d['l10_side_rate'] <= 0.5,
    'l10_reach<=0.1': lambda d: d['l10_reach'] <= 0.1,
    'l10_reach>=0.5': lambda d: d['l10_reach'] >= 0.5,
    'l10_mean>=1.0': lambda d: d['l10_mean'] >= 1.0,
    'l10_mean>=1.5': lambda d: d['l10_mean'] >= 1.5,
    'l5_min<15': lambda d: d['l5_min'] < 15,
    'l5_min>=20': lambda d: d['l5_min'] >= 20,
    'season_min>=18': lambda d: d['season_min'] >= 18,
    'pos=C': lambda d: d['pos'] == 'C',
    'pos=D': lambda d: d['pos'] == 'D',
    'pos=wing': lambda d: d['pos'].isin(['L', 'R']),
    'stat=pts': lambda d: d['stat'] == 'pts',
    'stat=goals': lambda d: d['stat'] == 'goals',
    'stat=ast': lambda d: d['stat'] == 'ast',
    'has_model=True': lambda d: d['has_model'] == True,  # noqa: E712
    'fallback_cal_eq_price=True': lambda d: d['fallback_cal_eq_price'] == True,  # noqa: E712
    'model_p-price>=0.05': lambda d: (d['model_p'] - d['price']) >= 0.05,
    'cal_p-price>=0.05': lambda d: (d['cal_p'] - d['price']) >= 0.05,
    'model_p<price': lambda d: d['model_p'] < d['price'],
    'has_live_state_text': lambda d: d['has_live_state_text'] == True,  # noqa: E712
    'lead_h<=1': lambda d: (d['lead_h'] > 0) & (d['lead_h'] <= 1),
    'lead_h(2,4]': lambda d: (d['lead_h'] > 2) & (d['lead_h'] <= 4),
    'lead_h>12': lambda d: d['lead_h'] > 12,
    'rest_days==2': lambda d: d['rest_days'] == 2,
    'rest_days==3': lambda d: d['rest_days'] == 3,
    'rest_days>=4': lambda d: d['rest_days'] >= 4,
    'n_tickets=1': lambda d: d['n_tickets'] == 1,
    'player_multi_leg': lambda d: d['player_multi_leg'] == True,  # noqa: E712
    # base labels used in triple rule strings
    'base_price95_away': lambda d: (d['price'] >= 0.95) & (d['home_away'] == 'away'),
    'base_price93_oppb2b': lambda d: (d['price'] >= 0.93) & (d['opp_b2b'] == True),  # noqa: E712
    'base_price95_live': lambda d: (d['price'] >= 0.95) & (d['live'] == True),  # noqa: E712
    'base_price95': lambda d: d['price'] >= 0.95,
    'base_band90_95': lambda d: (d['price'] >= 0.90) & (d['price'] < 0.95),
    'base_band80_95': lambda d: (d['price'] >= 0.80) & (d['price'] < 0.95),
}
TOKEN_FUNCS['live=False'] = lambda d: d['live'] == False  # noqa: E712
TOKEN_FUNCS['n_tickets=1'] = lambda d: d['n_tickets'] == 1


def eval_rule(d, rule):
    m = np.ones(len(d), dtype=bool)
    for p in [x.strip() for x in rule.split(' & ')]:
        if p in ATOMS:
            mm = ATOMS[p](d)
        elif p in TOKEN_FUNCS:
            mm = TOKEN_FUNCS[p](d)
        else:
            raise KeyError(f'unknown token: {p!r} in rule {rule!r}')
        m = m & mm.fillna(False).to_numpy(bool)
    return m


# ---------------- load discovery scan summary + choose frozen rules ----------------
summary = json.load(open(WORK / 'refill2_scan_summary.json'))
ledger = pd.read_csv(WORK / 'refill2_variants_ledger.csv')
cands = pd.DataFrame(summary['candidates'])
candidate_rules = cands['rule'].tolist()

# Priority 80-95 pre-set selection (discovery only): n>=40, edge>0, all folds
# tested have positive edge, conservative p<=0.05, mean price 0.80-0.95.
prio_pool = ledger[
    (ledger['n'] >= 40) & (ledger['edge'] > 0) &
    (ledger['folds_tested'] >= 2) &
    (ledger['folds_same_sign'] == ledger['folds_tested']) &
    (ledger['p_edge_cons'] <= 0.05) &
    (ledger['price'] >= 0.80) & (ledger['price'] < 0.95) &
    (~ledger['rule'].isin(candidate_rules))
].sort_values('p_edge_cons')
priority_rules = prio_pool['rule'].head(10).tolist()

# New non-candidate reference rules: top 10 by conservative p among n>=10,
# excluding candidates and priority rules; plus explicit price/candidate refinements
# if present and not already included.
ref_pool = ledger[
    (ledger['n'] >= 10) &
    (~ledger['rule'].isin(candidate_rules)) &
    (~ledger['rule'].isin(priority_rules))
].sort_values('p_edge_cons')
ref_rules = ref_pool['rule'].head(10).tolist()
for extra in [
    'price>=0.95 & home_away=away & live=False',
    'price>=0.95 & home_away=away & mtype=props',
    'price>=0.93 & opp_b2b=True & live=False',
]:
    if extra in set(ledger['rule']) and extra not in ref_rules and extra not in candidate_rules:
        ref_rules.append(extra)

all_rules = []
for group, rules in [('near_lock_candidate', candidate_rules),
                     ('priority_80_95', priority_rules),
                     ('new_reference', ref_rules)]:
    for r in rules:
        if r not in [x[1] for x in all_rules]:
            all_rules.append((group, r))

manifest = dict(
    frozen_at_pt='2026-12-30',
    selection_basis='discovery only (is_holdout==0), pre-holdout; GB200-010-R2 refill pass 2',
    discovery_universe='NHL real_distinct_legs is_holdout==0, ET slate dates 2026-10-28..2026-12-27',
    holdout_universe='NHL real_distinct_legs is_holdout==1, ET slate dates 2026-12-28/29 (frozen, scored once)',
    candidate_rule='n>=20 & hit>=0.97 & wilson_lo>=0.85 & folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2',
    priority_rule='n>=40 & edge>0 & folds_tested>=2 & folds_same_sign==folds_tested & p_edge_cons<=0.05 & mean price in [0.80,0.95); top 10 by p_edge_cons, excluding near-lock candidates',
    verdict_rule_near_lock='CONFIRMED requires holdout n>=10, hit>=0.97, edge>=-0.01; NOT CONFIRMED if holdout n>=10 and (hit<0.97 or edge<-0.01) or n=5-9 with (hit<0.90 or edge<-0.02); else INCONCLUSIVE (n=0 -> INCONCLUSIVE no coverage)',
    verdict_rule_priority='CONFIRMED requires holdout n>=10, holdout edge>=+0.01 and holdout hit>=price; NOT CONFIRMED if holdout n>=10 and edge<=0; else INCONCLUSIVE (n=0 -> INCONCLUSIVE no coverage)',
    near_lock_candidates=candidate_rules,
    priority_80_95_rules=priority_rules,
    new_reference_rules=ref_rules,
    frozen_rule_count=len(all_rules),
    variant_count_refill=summary['variant_count_total'],
)
with open(WORK / 'frozen_manifest_refill2.json', 'w') as f:
    json.dump(manifest, f, indent=1)


def fold_stats(sub):
    res = {}
    for f in (1, 2, 3):
        res[str(f)] = stats_for(sub[sub['fold'] == f])
    return res


def verdict_for(group, hold_stats):
    n = hold_stats['n']
    if n == 0:
        return 'INCONCLUSIVE', 'holdout n=0 (no coverage)'
    if group == 'near_lock_candidate':
        if n >= 10:
            if hold_stats['hit'] >= 0.97 and hold_stats['edge'] >= -0.01:
                return 'CONFIRMED', 'holdout n>=10, hit>=0.97, edge>=-0.01'
            return 'NOT CONFIRMED', 'holdout n>=10 but hit<0.97 or edge<-0.01'
        if 5 <= n <= 9 and (hold_stats['hit'] < 0.90 or hold_stats['edge'] < -0.02):
            return 'NOT CONFIRMED', 'holdout n=5-9 with hit<0.90 or edge<-0.02'
        return 'INCONCLUSIVE', f'holdout n={n} too small'
    else:
        if n >= 10:
            if hold_stats['edge'] >= 0.01 and hold_stats['hit'] >= hold_stats['price']:
                return 'CONFIRMED', 'holdout n>=10, edge>=+0.01'
            return 'NOT CONFIRMED', 'holdout n>=10 but edge<=0 or hit<price'
        return 'INCONCLUSIVE', f'holdout n={n} too small'


# ---------------- score frozen rules on discovery + holdout ONCE ----------------
results = []
for group, rule in all_rules:
    dm = eval_rule(disc, rule)
    dsub = disc[dm].copy()
    dstat = stats_for(dsub)
    folds = fold_stats(dsub)
    eval_folds = [f for f in ('1', '2', '3') if folds[f]['n'] >= 5]
    fold_hits = [folds[f]['hit'] for f in eval_folds]
    dstat['folds_tested'] = len(eval_folds)
    dstat['folds_same_sign'] = sum(1 for f in eval_folds if (folds[f]['edge'] or 0) > 0)
    dstat['min_fold_hit'] = round(min(fold_hits), 4) if fold_hits else None
    dstat['folds'] = folds
    hm = eval_rule(hold, rule)
    hsub = hold[hm].copy()
    hstat = stats_for(hsub)
    verdict, reason = verdict_for(group, hstat)
    results.append(dict(group=group, rule=rule, discovery=dstat, holdout=hstat,
                        verdict=verdict, verdict_reason=reason))

# holdout BH q=0.10 on conservative edge p across frozen rules
m_all = len(results)
p = np.array([r['holdout']['p_edge_cons'] if r['holdout']['n'] > 0 and r['holdout']['p_edge_cons'] is not None else 1.0 for r in results])
order = np.argsort(p)
q = np.empty(m_all)
prev = 1.0
for rank_pos in range(m_all - 1, -1, -1):
    i = order[rank_pos]
    rank = rank_pos + 1
    val = min(prev, p[i] * m_all / rank)
    q[i] = min(1.0, val)
    prev = val
for i, r in enumerate(results):
    r['holdout']['q_bh_edge_holdout'] = round(float(q[i]), 6)
    r['holdout']['bonf_sig_edge_holdout'] = bool(p[i] <= 0.10 / m_all)

# prior GB200-010 holdout results (informational, already scored once there)
prior_eval = json.load(open(PRIOR / 'eval_frozen_holdout.json'))
prior_candidate_holdout = []
for r in prior_eval.get('results', []):
    if r.get('is_candidate'):
        prior_candidate_holdout.append(dict(rule=r['rule'], discovery=r['disc'],
                                            holdout=r['hold'], verdict=r['verdict']))

# ---------------- per-slate counts (ET slate date) ----------------
all_nhl = nhl.copy()
# key rule masks for per-slate counts
per_slate_defs = {
    'legs': np.ones(len(all_nhl), dtype=bool),
    'price>=0.95': (all_nhl['price'] >= 0.95).to_numpy(),
    'price>=0.97': (all_nhl['price'] >= 0.97).to_numpy(),
    'price>=0.98': (all_nhl['price'] >= 0.98).to_numpy(),
    'cal_p>=0.97': (all_nhl['cal_p'] >= 0.97).fillna(False).to_numpy(),
    'model_p>=0.98': (all_nhl['model_p'] >= 0.98).fillna(False).to_numpy(),
    'live&price>=0.95': ((all_nhl['live'] == True) & (all_nhl['price'] >= 0.95)).fillna(False).to_numpy(),  # noqa: E712
    'pregame_away&price>=0.95': eval_rule(all_nhl, 'price>=0.95 & home_away=away & live=False'),
    'price>=0.93&opp_b2b': eval_rule(all_nhl, 'price>=0.93 & opp_b2b=True'),
}
# add first 3 priority rules if new
for rule in priority_rules[:3]:
    per_slate_defs[rule] = eval_rule(all_nhl, rule)

slate_rows = []
for d, grp in all_nhl.groupby('slate_date_et'):
    row = dict(slate_date_et=d, split='holdout' if grp['is_holdout'].iloc[0] == 1 else 'discovery',
               games=int(grp['game_key'].nunique()), n_legs=int(len(grp)))
    for name, mask in per_slate_defs.items():
        idx = grp.index
        row[name] = int(mask[idx].sum())
    slate_rows.append(row)
per_slate = pd.DataFrame(slate_rows).sort_values('slate_date_et')
per_slate.to_csv(WORK / 'per_slate_counts_refill2.csv', index=False)

# summary stats per slate for discovery/holdout
per_slate_summary = {}
for split in ['discovery', 'holdout']:
    s = per_slate[per_slate['split'] == split]
    per_slate_summary[split] = dict(
        slates=int(len(s)),
        mean_legs=round(float(s['n_legs'].mean()), 3),
        price95_mean_per_slate=round(float(s['price>=0.95'].mean()), 3),
        price95_slates_with_any=int((s['price>=0.95'] > 0).sum()),
        price97_mean_per_slate=round(float(s['price>=0.97'].mean()), 3),
        price97_slates_with_any=int((s['price>=0.97'] > 0).sum()),
        price98_total=int(s['price>=0.98'].sum()),
        live95_mean_per_slate=round(float(s['live&price>=0.95'].mean()), 3),
        pregame_away95_mean_per_slate=round(float(s['pregame_away&price>=0.95'].mean()), 3),
        pregame_away95_total=int(s['pregame_away&price>=0.95'].sum()),
    )

eval_out = dict(
    frozen_rule_count=len(all_rules),
    near_lock_candidate_count=len(candidate_rules),
    priority_rule_count=len(priority_rules),
    reference_rule_count=len(ref_rules),
    variant_count_refill=summary['variant_count_total'],
    holdout_n=int(len(hold)),
    holdout_et_dates=sorted(hold['slate_date_et'].unique().tolist()),
    holdout_et_counts=hold['slate_date_et'].value_counts().sort_index().to_dict(),
    discovery_n=int(len(disc)),
    results=results,
    prior_gb200_010_candidate_holdout=prior_candidate_holdout,
    per_slate_summary=per_slate_summary,
)

# compact per_slate for JSON (keep only key cols to avoid bloat)
keep_cols = ['slate_date_et', 'split', 'games', 'n_legs', 'price>=0.95', 'price>=0.97',
             'price>=0.98', 'live&price>=0.95', 'pregame_away&price>=0.95']
eval_out['per_slate_counts'] = per_slate[keep_cols].to_dict('records')
with open(WORK / 'eval_frozen_holdout_refill2.json', 'w') as f:
    json.dump(eval_out, f, indent=1, default=str)

print('frozen rules:', len(all_rules), 'candidates', len(candidate_rules), 'priority', len(priority_rules), 'ref', len(ref_rules))
print('holdout n', len(hold), 'ET dates', eval_out['holdout_et_counts'])
print('\nPRIORITY RULES:')
for r in priority_rules:
    x = next(z for z in results if z['rule'] == r)
    print(f"  {r}: D n={x['discovery']['n']} hit={x['discovery']['hit']} price={x['discovery']['price']} edge={x['discovery']['edge']} folds={x['discovery']['folds_same_sign']}/{x['discovery']['folds_tested']} | H n={x['holdout']['n']} hit={x['holdout']['hit']} price={x['holdout']['price']} edge={x['holdout']['edge']} -> {x['verdict']}")
print('\nNEAR-LOCK CANDIDATES:')
for r in candidate_rules:
    x = next(z for z in results if z['rule'] == r)
    print(f"  {r}: D n={x['discovery']['n']} hit={x['discovery']['hit']} price={x['discovery']['price']} edge={x['discovery']['edge']} wins={x['discovery']['wilson_lo']} folds={x['discovery']['folds_same_sign']}/{x['discovery']['folds_tested']} minfh={x['discovery']['min_fold_hit']} | H n={x['holdout']['n']} hit={x['holdout']['hit']} price={x['holdout']['price']} edge={x['holdout']['edge']} -> {x['verdict']} ({x['verdict_reason']})")
print('\nREFERENCE:')
for r in ref_rules:
    x = next(z for z in results if z['rule'] == r)
    print(f"  {r}: D n={x['discovery']['n']} hit={x['discovery']['hit']} price={x['discovery']['price']} edge={x['discovery']['edge']} | H n={x['holdout']['n']} hit={x['holdout']['hit']} price={x['holdout']['price']} edge={x['holdout']['edge']} -> {x['verdict']}")
print('\nverdict counts:', pd.Series([r['verdict'] for r in results]).value_counts().to_dict())
print('holdout BH q<=0.10 passes:', int((q <= 0.10).sum()), 'bonf:', int((p <= 0.10 / m_all).sum()))
print('\nper_slate_summary:', per_slate_summary)
