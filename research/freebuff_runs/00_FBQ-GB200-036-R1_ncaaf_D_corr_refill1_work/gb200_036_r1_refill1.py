#!/usr/bin/env python3
"""GB200-036-R1 refill pass 1: NCAAF same-game correlation vs independence.

Read-only research. Uses derived extracts only. No DB access, no bets.
Outputs confined to this work directory. Local compute is lightweight (<512 MB).
"""
import os, json, re, math
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss/inputs'
OUT = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work'
os.makedirs(OUT, exist_ok=True)

# ----------------------------- loading / parsing -----------------------------
def parse_suffix(ticker):
    """Return (team_token, line_number) for Kalshi NCAAF ticker suffixes."""
    suf = ticker.split('-')[-1]
    m = re.match(r'^([A-Z]+)(\d+)?$', suf)
    if m:
        return m.group(1), (float(m.group(2)) if m.group(2) else np.nan)
    if suf.isdigit():
        return None, float(suf)
    return None, np.nan

def market_of(ticker):
    if 'SPREAD' in ticker:
        return 'Spread'
    if 'TOTAL' in ticker:
        return 'Total'
    if 'GAME' in ticker:
        return 'ML'
    return 'Other'

k = pd.read_csv(f'{BASE}/kalshi_legs_85_95.csv.gz')
cf = k[k['sport'].astype(str).str.upper() == 'NCAAF'].copy()
cf['game_id'] = cf['game'].astype(str).str.split(':').str[-1]
parsed = cf['kalshi_ticker'].apply(lambda t: pd.Series(parse_suffix(t)))
parsed.columns = ['team_parse', 'num']
cf = pd.concat([cf, parsed], axis=1)
cf['mkt'] = cf['kalshi_ticker'].map(market_of)
cf['y'] = cf['outcome_hit'].astype(float)
cf['ask'] = cf['ask'].astype(float)
cf['bid'] = cf['bid'].astype(float)
cf['mid'] = (cf['ask'] + cf['bid']) / 2.0
cf['width'] = cf['ask'] - cf['bid']
cf['syes'] = (cf['side'].astype(str).str.lower() == 'yes').astype(int)
cf['date_s'] = cf['date'].astype(str)
cf['qmin'] = pd.to_numeric(cf['quote_minutes_before_start'], errors='coerce')

# Dual-side tickers: same ticker quoted on both yes and no inside 85-95c
# because the market is very wide. A single side is not identifiable; drop both
# in the primary universe and report sensitivity later.
side_n = cf.groupby('kalshi_ticker')['side'].nunique()
dual_tickers = sorted(side_n[side_n > 1].index.tolist())
cf['dual_side_ticker'] = cf['kalshi_ticker'].isin(dual_tickers)
dual_rows = cf[cf['dual_side_ticker']].copy()
dual_rows.to_csv(f'{OUT}/dual_side_tickers_036R1.csv', index=False)

legs = cf[~cf['dual_side_ticker']].reset_index(drop=True)
legs = legs[legs['mkt'].isin(['Spread', 'Total', 'ML'])].reset_index(drop=True)

# ----------------------------- pair construction ----------------------------
RANK = {'ML': 0, 'Spread': 1, 'Total': 2}
rows = []
for gid, sub in legs.groupby('game_id'):
    recs = sub[['kalshi_ticker', 'mkt', 'team_parse', 'num', 'y', 'ask', 'bid',
                'mid', 'width', 'syes', 'side', 'qmin', 'date_s', 'game_id']].to_dict('records')
    for a, b in combinations(recs, 2):
        # deterministic canonical ordering: ML, Spread, Total
        if (RANK[b['mkt']], b['kalshi_ticker']) < (RANK[a['mkt']], a['kalshi_ticker']):
            a, b = b, a
        same_team = bool(a['team_parse'] is not None and b['team_parse'] is not None
                         and a['team_parse'] == b['team_parse'])
        rows.append(dict(
            game_id=gid, date=a['date_s'],
            m1=a['mkt'], m2=b['mkt'], key='+'.join(sorted([a['mkt'], b['mkt']])),
            same_team=same_team,
            s1=a['syes'], s2=b['syes'], y1=a['y'], y2=b['y'],
            ask1=a['ask'], ask2=b['ask'], mid1=a['mid'], mid2=b['mid'],
            w1=a['width'], w2=b['width'], q1=a['qmin'], q2=b['qmin'],
            num1=a['num'], num2=b['num'],
            t1=a['kalshi_ticker'], t2=b['kalshi_ticker'],
        ))
pairs = pd.DataFrame(rows)
pairs['both'] = pairs['y1'] * pairs['y2']
pairs['ask_prod'] = pairs['ask1'] * pairs['ask2']
pairs['mid_prod'] = pairs['mid1'] * pairs['mid2']
pairs['same_side'] = pairs['s1'] == pairs['s2']
pairs['gap_abs'] = (pairs['num1'] - pairs['num2']).abs()

# ----------------------------- inference helpers -----------------------------
def phi_from_arrays(y1, y2):
    n = len(y1)
    if n == 0:
        return np.nan
    n11 = float(np.sum((y1 == 1) & (y2 == 1)))
    n1 = float(np.sum(y1))
    n2 = float(np.sum(y2))
    denom = math.sqrt(max(n1 * (n - n1) * n2 * (n - n2), 0.0))
    if denom == 0:
        return np.nan
    return (n11 * n - n1 * n2) / denom

def cluster_stat(d, cluster_col):
    """Cluster-robust inference for covariance delta and pricing-gap vs mid.

    delta = mean(y1*y2) - mean(y1)*mean(y2)
    delta_mid = mean(y1*y2 - mid1*mid2)
    """
    n = len(d)
    G = int(d[cluster_col].nunique())
    if n < 2 or G < 2:
        return dict(se=np.nan, p=np.nan, se_mid=np.nan, p_mid=np.nan, G=G)
    y1 = d['y1'].to_numpy(dtype=float)
    y2 = d['y2'].to_numpy(dtype=float)
    both = d['both'].to_numpy(dtype=float)
    midp = d['mid_prod'].to_numpy(dtype=float)
    mu1 = y1.mean(); mu2 = y2.mean(); mu11 = both.mean()
    delta = mu11 - mu1 * mu2
    psi = (both - mu11) - mu2 * (y1 - mu1) - mu1 * (y2 - mu2)
    cl = d[cluster_col].to_numpy()
    sums = pd.Series(psi).groupby(cl).sum().to_numpy()
    var = (G / (G - 1.0)) * np.sum(sums ** 2) / (n ** 2)
    se = math.sqrt(var) if var > 0 else np.nan
    p = 2.0 * tdist.sf(abs(delta / se), df=G - 1) if (se and se > 0) else np.nan

    mu_mid = float(np.mean(both - midp))
    psi_mid = (both - midp) - mu_mid
    sums_mid = pd.Series(psi_mid).groupby(cl).sum().to_numpy()
    var_mid = (G / (G - 1.0)) * np.sum(sums_mid ** 2) / (n ** 2)
    se_mid = math.sqrt(var_mid) if var_mid > 0 else np.nan
    p_mid = 2.0 * tdist.sf(abs(mu_mid / se_mid), df=G - 1) if (se_mid and se_mid > 0) else np.nan
    return dict(se=se, p=p, se_mid=se_mid, p_mid=p_mid, G=G)

def summarize(d):
    n = len(d)
    if n == 0:
        return None
    y1 = d['y1'].to_numpy(dtype=float)
    y2 = d['y2'].to_numpy(dtype=float)
    both = d['both'].to_numpy(dtype=float)
    hit1 = float(y1.mean()); hit2 = float(y2.mean())
    joint = float(both.mean()); indep = hit1 * hit2
    delta = joint - indep
    mid_prod = float(d['mid_prod'].mean()); ask_prod = float(d['ask_prod'].mean())
    out = dict(
        n_pairs=int(n), n_games=int(d['game_id'].nunique()), n_dates=int(d['date'].nunique()),
        hit1=hit1, hit2=hit2, joint=joint, indep=indep, delta=delta,
        phi=phi_from_arrays(y1, y2),
        mid_prod=mid_prod, ask_prod=ask_prod,
        delta_mid=joint - mid_prod, delta_ask=joint - ask_prod,
        vig_ask_minus_mid=ask_prod - mid_prod,
    )
    cg = cluster_stat(d, 'game_id')
    cd = cluster_stat(d, 'date')
    out.update(
        se_game_delta=cg['se'], p_game_delta=cg['p'],
        se_date_delta=cd['se'], p_date_delta=cd['p'],
        se_game_mid=cg['se_mid'], p_game_mid=cg['p_mid'],
        se_date_mid=cd['se_mid'], p_date_mid=cd['p_mid'],
    )
    # conservative p = max(game-cluster, date-cluster)
    out['p_cons_delta'] = np.nanmax([out['p_game_delta'], out['p_date_delta']]) if np.isfinite(out['p_game_delta']) or np.isfinite(out['p_date_delta']) else np.nan
    out['p_cons_mid'] = np.nanmax([out['p_game_mid'], out['p_date_mid']]) if np.isfinite(out['p_game_mid']) or np.isfinite(out['p_date_mid']) else np.nan
    out['ci90_lo_delta'] = out['delta'] - 1.645 * cg['se'] if np.isfinite(cg['se']) else np.nan
    out['ci90_hi_delta'] = out['delta'] + 1.645 * cg['se'] if np.isfinite(cg['se']) else np.nan
    return out

def fold_of(date_s):
    # Same chronological fold edges as prior GB200-033/035/036 lanes.
    if date_s <= '2026-10-17':
        return 'F1'
    if date_s <= '2026-11-07':
        return 'F2'
    return 'F3'

# ----------------------------- variant definitions ---------------------------
new_specs = []
def add(name, family, rule, mask):
    new_specs.append(dict(name=name, family=family, rule=rule, mask=mask))

ss = pairs['key'] == 'Spread+Spread'
ss_st = ss & pairs['same_team']
ss_ct = ss & (~pairs['same_team'])
ss_same = ss & pairs['same_side']
ss_opp = ss & (~pairs['same_side'])
g = pairs['gap_abs']
for lab, m in [
    ('SS_same_team_same_side', ss_st & pairs['same_side']),
    ('SS_same_team_opp_side', ss_st & (~pairs['same_side'])),
    ('SS_cross_team_same_side', ss_ct & pairs['same_side']),
    ('SS_cross_team_opp_side', ss_ct & (~pairs['same_side'])),
    ('SS_same_team_same_side_gap1_3', ss_st & pairs['same_side'] & g.between(1, 3)),
    ('SS_same_team_same_side_gap4_7', ss_st & pairs['same_side'] & g.between(4, 7)),
    ('SS_same_team_same_side_gap8plus', ss_st & pairs['same_side'] & (g >= 8)),
    ('SS_cross_team_same_side_gap0', ss_ct & pairs['same_side'] & (g == 0)),
    ('SS_cross_team_same_side_gap1_3', ss_ct & pairs['same_side'] & g.between(1, 3)),
    ('SS_cross_team_same_side_gap4plus', ss_ct & pairs['same_side'] & (g >= 4)),
    ('SS_cross_team_opp_side_gap0', ss_ct & (~pairs['same_side']) & (g == 0)),
    ('SS_cross_team_opp_side_gap1_3', ss_ct & (~pairs['same_side']) & g.between(1, 3)),
    ('SS_cross_team_opp_side_gap4plus', ss_ct & (~pairs['same_side']) & (g >= 4)),
]:
    add(lab, 'Spread+Spread', lab, m)

tt = pairs['key'] == 'Total+Total'
tt_same = tt & pairs['same_side']
tt_opp = tt & (~pairs['same_side'])
tt_yes = tt & (pairs['s1'] == 1) & (pairs['s2'] == 1)
tt_no = tt & (pairs['s1'] == 0) & (pairs['s2'] == 0)
for lab, m in [
    ('TT_same_side', tt_same),
    ('TT_same_yes', tt_yes),
    ('TT_same_no', tt_no),
    ('TT_opp_side', tt_opp),
    ('TT_same_yes_gap1_3', tt_yes & g.between(1, 3)),
    ('TT_same_yes_gap4_7', tt_yes & g.between(4, 7)),
    ('TT_same_yes_gap8plus', tt_yes & (g >= 8)),
    ('TT_same_no_gap1_3', tt_no & g.between(1, 3)),
    ('TT_same_no_gap4_7', tt_no & g.between(4, 7)),
    ('TT_same_no_gap8plus', tt_no & (g >= 8)),
]:
    add(lab, 'Total+Total', lab, m)

ms = pairs['key'] == 'ML+Spread'
for team_lab, team_mask in [('same_team', ms & pairs['same_team']),
                            ('cross_team', ms & (~pairs['same_team']))]:
    for ml_s in [0, 1]:
        for sp_s in [0, 1]:
            if (team_lab == 'same_team' and ml_s == 0 and sp_s == 1) or \
               (team_lab == 'cross_team' and ml_s == 1 and sp_s == 1):
                continue  # structural zero cells (no observations)
            lab = f"MS_{team_lab}_ml{ml_s}_sp{sp_s}"
            add(lab, 'ML+Spread', lab, team_mask & (pairs['s1'] == ml_s) & (pairs['s2'] == sp_s))

mt = pairs['key'] == 'ML+Total'
for ml_s in [0, 1]:
    for tot_s in [0, 1]:
        lab = f"MT_ml{ml_s}_tot{tot_s}"
        add(lab, 'ML+Total', lab, mt & (pairs['s1'] == ml_s) & (pairs['s2'] == tot_s))

st = pairs['key'] == 'Spread+Total'
for sp_s in [0, 1]:
    for tot_s in [0, 1]:
        lab = f"ST_sp{sp_s}_tot{tot_s}"
        add(lab, 'Spread+Total', lab, st & (pairs['s1'] == sp_s) & (pairs['s2'] == tot_s))
for lab, m in [
    ('ST_both60', st & (pairs['q1'] == 60) & (pairs['q2'] == 60)),
    ('ST_both30', st & (pairs['q1'] == 30) & (pairs['q2'] == 30)),
    ('ST_same_quote', st & (pairs['q1'] == pairs['q2'])),
    ('ST_diff_quote', st & (pairs['q1'] != pairs['q2'])),
    ('ST_both_narrow_le1c', st & (pairs['w1'] <= 0.01) & (pairs['w2'] <= 0.01)),
    ('ST_any_wide_gt5c', st & ((pairs['w1'] > 0.05) | (pairs['w2'] > 0.05))),
    ('ST_both_ask85_89', st & (pairs['ask1'] < 0.90) & (pairs['ask2'] < 0.90)),
    ('ST_both_ask90_95', st & (pairs['ask1'] >= 0.90) & (pairs['ask2'] >= 0.90)),
    ('ST_spnum_le6', st & (pairs['num1'] <= 6)),
    ('ST_spnum7_9', st & (pairs['num1'] > 6) & (pairs['num1'] <= 9)),
    ('ST_spnum10_14', st & (pairs['num1'] > 9) & (pairs['num1'] <= 14)),
    ('ST_spnum15_20', st & (pairs['num1'] > 14) & (pairs['num1'] <= 20)),
    ('ST_spnum21plus', st & (pairs['num1'] > 20)),
    ('ST_total_le39', st & (pairs['num2'] <= 39)),
    ('ST_total40_44', st & (pairs['num2'] > 39) & (pairs['num2'] <= 44)),
    ('ST_total45_49', st & (pairs['num2'] > 44) & (pairs['num2'] <= 49)),
    ('ST_total50_54', st & (pairs['num2'] > 49) & (pairs['num2'] <= 54)),
    ('ST_total55_59', st & (pairs['num2'] > 54) & (pairs['num2'] <= 59)),
    ('ST_total60plus', st & (pairs['num2'] > 59)),
]:
    add(lab, 'Spread+Total', lab, m)
for sp_s in [0, 1]:
    for tot_s in [0, 1]:
        add(f"ST_sp{sp_s}_tot{tot_s}_both60", 'Spread+Total',
            f"ST_sp{sp_s}_tot{tot_s}_both60",
            st & (pairs['s1'] == sp_s) & (pairs['s2'] == tot_s) &
            (pairs['q1'] == 60) & (pairs['q2'] == 60))
for sp_s in [0, 1]:
    for tot_s in [0, 1]:
        if (sp_s, tot_s) in [(0, 0), (0, 1)]:
            add(f"ST_sp{sp_s}_tot{tot_s}_both30", 'Spread+Total',
                f"ST_sp{sp_s}_tot{tot_s}_both30",
                st & (pairs['s1'] == sp_s) & (pairs['s2'] == tot_s) &
                (pairs['q1'] == 30) & (pairs['q2'] == 30))

# Prior-lane category rechecks (red-team; not counted as new variants)
prior_specs = [
    ('prior::Spread+Total', 'Spread+Total', st),
    ('prior::ML+Total', 'ML+Total', mt),
    ('prior::ML+Spread(same-team)', 'ML+Spread', ms & pairs['same_team']),
    ('prior::ML+Spread(cross-team)', 'ML+Spread', ms & (~pairs['same_team'])),
    ('prior::Spread+Spread(same-team nested)', 'Spread+Spread', ss & pairs['same_team']),
    ('prior::Total+Total(nested)', 'Total+Total', tt),
    ('prior::Spread+Spread(cross-team)', 'Spread+Spread', ss & (~pairs['same_team'])),
    ('prior::ML+ML(equivalent)', 'ML+ML', pairs['key'] == 'ML+ML'),
]

# ----------------------------- evaluate variants -----------------------------
def evaluate_variant(name, family, rule, mask, is_new=True):
    d = pairs[mask].copy()
    rec = dict(variant=name, family=family, rule=rule, is_new_variant=bool(is_new))
    s = summarize(d)
    if s is None:
        rec.update(dict(n_pairs=0, n_games=0, n_dates=0, evaluable=False,
                        fold_stability='0/0', fold_ok=False))
        return rec
    rec.update(s)
    rec['evaluable'] = bool(s['n_pairs'] >= 100 and s['n_games'] >= 30 and s['n_dates'] >= 5)
    d['fold'] = d['date'].map(fold_of)
    fold_deltas = []
    fold_info = []
    last_sign = np.sign(s['delta']) if s['delta'] != 0 else 0
    for f in ['F1', 'F2', 'F3']:
        df = d[d['fold'] == f]
        fs = summarize(df)
        if fs is None or fs['n_pairs'] == 0:
            rec[f'{f}_n'] = 0; rec[f'{f}_games'] = 0
            rec[f'{f}_delta'] = np.nan; rec[f'{f}_joint'] = np.nan
            continue
        rec[f'{f}_n'] = fs['n_pairs']; rec[f'{f}_games'] = fs['n_games']
        rec[f'{f}_delta'] = fs['delta']; rec[f'{f}_joint'] = fs['joint']
        if fs['n_pairs'] >= 30:
            fold_deltas.append(fs['delta'])
            fold_info.append((f, fs['n_pairs'], fs['delta']))
    eval_folds = len(fold_deltas)
    same = sum(1 for x in fold_deltas if np.sign(x) == last_sign)
    rec['folds_eval'] = eval_folds
    rec['folds_same'] = same
    rec['fold_stability'] = f"{same}/{eval_folds}" if eval_folds > 0 else '0/0'
    rec['fold_ok'] = bool(eval_folds >= 2 and same == eval_folds)
    return rec

records = []
for name, fam, mask in prior_specs:
    records.append(evaluate_variant(name, fam, name, mask, is_new=False))
for spec in new_specs:
    records.append(evaluate_variant(spec['name'], spec['family'], spec['rule'], spec['mask'], is_new=True))
ledger = pd.DataFrame(records)

# ----------------------------- multiplicity ----------------------------------
def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    q = np.full(m, np.nan)
    ok = np.isfinite(p)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return q
    order = idx[np.argsort(p[idx])]
    running = 1.0
    # BH step-up
    qv = np.empty(len(order))
    prev = 1.0
    for rank_rev in range(len(order) - 1, -1, -1):
        rank = rank_rev + 1
        val = p[order[rank_rev]] * len(order) / rank
        prev = min(prev, val)
        qv[rank_rev] = prev
    q[order] = np.minimum(qv, 1.0)
    return q

for pcol, qcol, metric in [('p_cons_delta', 'q_bh_delta', 'delta'),
                           ('p_cons_mid', 'q_bh_mid', 'mid')]:
    ledger[qcol] = np.nan
    # new evaluable family
    mask_new = ledger['is_new_variant'] & ledger['evaluable']
    ledger.loc[mask_new, qcol] = bh_adjust(ledger.loc[mask_new, pcol].values)
    # combined evaluable family (new + prior rechecks)
    mask_all = ledger['evaluable']
    ledger[f'{qcol}_combined'] = np.nan
    ledger.loc[mask_all, f'{qcol}_combined'] = bh_adjust(ledger.loc[mask_all, pcol].values)
    # Bonferroni within new evaluable
    m_new_eval = int(mask_new.sum())
    ledger[f'p_bonf_{metric}'] = np.nan
    ledger.loc[mask_new, f'p_bonf_{metric}'] = np.minimum(1.0, ledger.loc[mask_new, pcol].values * max(m_new_eval, 1))
    ledger.loc[mask_new, f'bonf_pass_{metric}'] = ledger.loc[mask_new, f'p_bonf_{metric}'].values <= 0.05
    ledger.loc[mask_new, f'bh_pass_{metric}'] = ledger.loc[mask_new, qcol].values <= 0.10
    ledger.loc[mask_all, f'bh_pass_combined_{metric}'] = ledger.loc[mask_all, f'{qcol}_combined'].values <= 0.10

# mark discovery-pass (BH + Bonferroni + fold_ok)
for metric in ['delta', 'mid']:
    ledger[f'discovery_pass_{metric}'] = (
        ledger['is_new_variant'] & ledger['evaluable'] &
        ledger[f'bh_pass_{metric}'].fillna(False) &
        ledger[f'bonf_pass_{metric}'].fillna(False) &
        ledger['fold_ok']
    )

ledger.to_csv(f'{OUT}/ledger_new_NCAAF_036R1.csv', index=False)

# Base category summary table (all 8, primary/unconditional)
base_records = []
for name, fam, mask in prior_specs:
    d = pairs[mask]
    s = summarize(d)
    if s is None:
        continue
    s.update(dict(rule=name.replace('prior::', ''), family=fam))
    base_records.append(s)
base_df = pd.DataFrame(base_records)
base_df.to_csv(f'{OUT}/base_categories_036R1.csv', index=False)

# ----------------------------- real ticket groups ----------------------------
def norm_mkt(ticker):
    x = str(ticker)
    if 'GAME' in x:
        return 'Moneyline'
    if 'SPREAD' in x:
        return 'Spread'
    if 'TEAMTOTAL' in x:
        return 'TeamTotal'
    if 'TOTAL' in x:
        return 'Total'
    return 'Other'

def build_real_groups_from_export():
    t = pd.read_csv('/workspace/master-betting/research/claude_handoff/real_ticket_legs_export.csv')
    c = t[t['sport'].astype(str).str.lower().isin(['ncaaf', 'cfb'])].copy()
    c['ts_utc'] = pd.to_datetime(c['time_placed_utc'], utc=True, errors='coerce')
    c['et'] = c['ts_utc'].dt.tz_convert('America/New_York')
    c['slate_date_et'] = c['et'].dt.strftime('%Y-%m-%d')
    c['mkt'] = c['market_or_ticker'].map(norm_mkt)
    groups = []
    for (tk, gk), sub in c.groupby(['ticket_id', 'game_or_event']):
        if len(sub) < 2:
            continue
        # all same-game groups are size 2 in this export; keep size>=2 and use min
        sub = sub.sort_values('leg_index') if 'leg_index' in sub.columns else sub
        r1 = sub.iloc[0]; r2 = sub.iloc[1]
        settled = (r1['leg_result'] in ('hit', 'miss')) and (r2['leg_result'] in ('hit', 'miss'))
        joint = 1.0 if (r1['leg_result'] == 'hit' and r2['leg_result'] == 'hit') else (0.0 if settled else np.nan)
        fill1 = r1['fill_price']; fill2 = r2['fill_price']
        fill_prod = (float(fill1) * float(fill2)) if (pd.notna(fill1) and pd.notna(fill2)) else np.nan
        mix = '+'.join(sorted([r1['mkt'], r2['mkt']]))
        groups.append(dict(
            ticket_id=tk, game_or_event=gk, slate_date_et=r1['slate_date_et'],
            time_placed_utc=r1['time_placed_utc'], mix=mix,
            settled=bool(settled), joint_hit=joint,
            res1=r1['leg_result'], res2=r2['leg_result'],
            fill1=fill1, fill2=fill2, fill_prod=fill_prod,
            side1=r1['side'], side2=r2['side'],
            ticker1=r1['market_or_ticker'], ticker2=r2['market_or_ticker'],
        ))
    return pd.DataFrame(groups)

real_groups = build_real_groups_from_export()
real_groups['is_holdout'] = real_groups['slate_date_et'] >= '2026-12-28'
real_groups.to_csv(f'{OUT}/real_ticket_groups_036R1.csv', index=False)

def real_summary(df):
    if len(df) == 0:
        return dict(n_groups=0, n_games=0, joint_hit=np.nan, mean_fill_prod=np.nan,
                    n_with_fill=0, gap_vs_fill=np.nan)
    settled = df[df['joint_hit'].notna()]
    return dict(
        n_groups=int(len(settled)),
        n_games=int(settled['game_or_event'].nunique()),
        joint_hit=float(settled['joint_hit'].mean()) if len(settled) else np.nan,
        mean_fill_prod=float(settled['fill_prod'].mean()) if settled['fill_prod'].notna().any() else np.nan,
        n_with_fill=int(settled['fill_prod'].notna().sum()),
        gap_vs_fill=(float(settled['joint_hit'].mean() - settled['fill_prod'].mean())
                     if len(settled) and settled['fill_prod'].notna().any() else np.nan),
    )

real_summary_rows = []
for scope, cond in [
    ('all_export', real_groups['settled']),
    ('discovery_export', real_groups['settled'] & (~real_groups['is_holdout'])),
    ('holdout_export', real_groups['settled'] & real_groups['is_holdout']),
]:
    s = real_summary(real_groups[cond])
    s['scope'] = scope
    real_summary_rows.append(s)
by_mix_rows = []
for (hold, mix), sub in real_groups[real_groups['settled']].groupby(
        ['is_holdout', 'mix'], dropna=False):
    s = real_summary(sub)
    s.update(dict(scope='holdout_export' if hold else 'discovery_export', mix=mix))
    by_mix_rows.append(s)
real_summary_df = pd.DataFrame(real_summary_rows)
real_by_mix_df = pd.DataFrame(by_mix_rows)
real_summary_df.to_csv(f'{OUT}/real_ticket_summary_036R1.csv', index=False)
real_by_mix_df.to_csv(f'{OUT}/real_ticket_by_mix_036R1.csv', index=False)

# real_distinct_legs cfb groups
rd = pd.read_parquet(f'{BASE}/real_distinct_legs.parquet')
rdc = rd[rd['sport'].astype(str).str.lower().isin(['cfb', 'ncaaf'])].copy()
rd_groups = []
for (tk, gk), sub in rdc.groupby(['ticket', 'game_key']):
    if len(sub) < 2:
        continue
    rd_groups.append(dict(
        ticket=tk, game_key=gk, placed_date=str(sub['placed_date'].iloc[0]),
        n=len(sub),
        mix='+'.join(sorted(sub['mtype2'].astype(str).unique())),
        joint_hit=float(sub['hit'].min()),
        ask_prod=float(sub['price'].astype(float).prod()),
        price_mean=float(sub['price'].astype(float).mean()),
        holdout_flag=int(sub['is_holdout'].fillna(0).astype(int).max()),
    ))
rd_groups_df = pd.DataFrame(rd_groups)
rd_groups_df.to_csv(f'{OUT}/real_distinct_groups_036R1.csv', index=False)
rd_summary = dict(
    n_groups=int(len(rd_groups_df)),
    n_games=int(rd_groups_df['game_key'].nunique()) if len(rd_groups_df) else 0,
    joint_hit=float(rd_groups_df['joint_hit'].mean()) if len(rd_groups_df) else np.nan,
    mean_ask_prod=float(rd_groups_df['ask_prod'].mean()) if len(rd_groups_df) else np.nan,
    gap_vs_ask=float(rd_groups_df['joint_hit'].mean() - rd_groups_df['ask_prod'].mean()) if len(rd_groups_df) else np.nan,
    holdout_groups=int((rd_groups_df['holdout_flag'] == 1).sum()) if len(rd_groups_df) else 0,
    placed_min=str(rd_groups_df['placed_date'].min()) if len(rd_groups_df) else None,
    placed_max=str(rd_groups_df['placed_date'].max()) if len(rd_groups_df) else None,
)
rd_mix_rows = []
for mix, sub in rd_groups_df.groupby('mix'):
    rd_mix_rows.append(dict(mix=mix, n=len(sub), joint_hit=float(sub['joint_hit'].mean()),
                            ask_prod=float(sub['ask_prod'].mean()),
                            gap=float(sub['joint_hit'].mean() - sub['ask_prod'].mean())))
rd_mix_df = pd.DataFrame(rd_mix_rows)
rd_mix_df.to_csv(f'{OUT}/real_distinct_by_mix_036R1.csv', index=False)

# ----------------------------- holdout audits --------------------------------
raw_exp = pd.read_csv('/workspace/master-betting/research/claude_handoff/real_ticket_legs_export.csv',
                      usecols=['sport', 'time_placed_utc', 'leg_result'])
raw_cfb = raw_exp[raw_exp['sport'].astype(str).str.lower().isin(['ncaaf', 'cfb'])].copy()
raw_cfb['ts_utc'] = pd.to_datetime(raw_cfb['time_placed_utc'], utc=True, errors='coerce')
raw_cfb['slate_date_et'] = raw_cfb['ts_utc'].dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
raw_cfb['is_holdout'] = raw_cfb['slate_date_et'] >= '2026-12-28'
holdout_audit = dict(
    kalshi_ncaaf_rows=int(len(cf)),
    kalshi_ncaaf_primary_legs=int(len(legs)),
    kalshi_ncaaf_dual_side_tickers=int(len(dual_tickers)),
    kalshi_ncaaf_dates=int(cf['date_s'].nunique()),
    kalshi_ncaaf_date_min=str(cf['date_s'].min()),
    kalshi_ncaaf_date_max=str(cf['date_s'].max()),
    kalshi_ncaaf_holdout_rows=int((pd.to_datetime(cf['date_s'], errors='coerce') >= pd.Timestamp('2026-12-28')).sum()),
    real_distinct_cfb_rows=int(len(rdc)),
    real_distinct_cfb_holdout_rows=int((rdc['is_holdout'].fillna(0).astype(int) == 1).sum()),
    real_distinct_cfb_placed_max=str(rdc['placed_date'].max()),
    real_ticket_export_cfb_rows=int(len(raw_cfb)),
    export_holdout_rows_total=int(raw_cfb['is_holdout'].sum()),
    export_holdout_rows_settled=int((raw_cfb['is_holdout'] & raw_cfb['leg_result'].isin(['hit', 'miss'])).sum()),
    export_holdout_rows_unfinalized=int((raw_cfb['is_holdout'] & (~raw_cfb['leg_result'].isin(['hit', 'miss']))).sum()),
    export_holdout_same_game_groups=int(real_groups['is_holdout'].sum()),
    export_holdout_same_game_groups_settled=int((real_groups['is_holdout'] & real_groups['settled']).sum()),
    fs_parlay_ncaaf_rows=0,
    live_states_ncaaf_rows=0,
)

# same-player audit
fs_cols = pd.read_parquet(f'{BASE}/fs_parlay_legs.parquet', columns=['sport'])
fs_sports = fs_cols['sport'].value_counts().to_dict()
holdout_audit['fs_parlay_sports'] = fs_sports
holdout_audit['fs_parlay_ncaaf_rows'] = int(fs_sports.get('NCAAF', 0) + fs_sports.get('CFB', 0))
# Live states: count ncaaf by streaming jsonl (only field check)
live_ncaaf = 0
live_total = 0
with open(f'{BASE}/live_states_preholdout.jsonl') as fh:
    for line in fh:
        if not line.strip():
            continue
        live_total += 1
        try:
            j = json.loads(line)
            lg = str(j.get('league', '')).lower()
            if lg in ('ncaaf', 'cfb'):
                live_ncaaf += 1
        except Exception:
            pass
holdout_audit['live_states_total_rows'] = live_total
holdout_audit['live_states_ncaaf_rows'] = live_ncaaf

# ----------------------------- external historical check ---------------------
hist_rows = []
for season in [2023, 2024]:
    s = pd.read_parquet(f'/workspace/master-betting/data/lake/sport=ncaaf/table=schedule/season={season}/part.parquet')
    s = s[(s['completed'] == True)].dropna(subset=['home_points', 'away_points']).copy()
    s['margin'] = s['home_points'] - s['away_points']
    s['total_pts'] = s['home_points'] + s['away_points']
    cl = pd.read_parquet(f'/workspace/master-betting/data/lake/sport=ncaaf/table=closing_lines_espn/season={season}/part.parquet')
    gcl = cl.groupby('game_id').agg(home_spread=('home_spread', 'median'),
                                    total=('total', 'median')).reset_index()
    d = s.merge(gcl, on='game_id')
    d = d.dropna(subset=['home_spread', 'total'])
    fav_margin = np.where(d['home_spread'] < 0, d['margin'], -d['margin'])
    for off in [0, 7, 14, 21]:
        fav_cover = (fav_margin > (d['home_spread'].abs() + off)).astype(float)
        over = (d['total_pts'] > (d['total'] + off)).astype(float)
        n = len(d)
        hit1 = fav_cover.mean(); hit2 = over.mean()
        both = (fav_cover * over).mean()
        indep = hit1 * hit2
        phi = phi_from_arrays(fav_cover.to_numpy(), over.to_numpy())
        hist_rows.append(dict(season=season, offset=off, n_games=n,
                              fav_cover_rate=hit1, over_rate=hit2,
                              joint=both, indep=indep, delta=both - indep, phi=phi))
hist_df = pd.DataFrame(hist_rows)
hist_df.to_csv(f'{OUT}/historical_external_036R1.csv', index=False)
hist_summary = hist_df.groupby('season').agg(phi_mean=('phi', 'mean'), phi_min=('phi', 'min'),
                                             phi_max=('phi', 'max'), delta_mean=('delta', 'mean')).reset_index().to_dict('records')

# ----------------------------- summary json ----------------------------------
new_eval = ledger[ledger['is_new_variant'] & ledger['evaluable']]
all_eval = ledger[ledger['evaluable']]
summary = dict(
    study='GB200-036-R1 refill pass 1 — NCAAF same-game correlation (D_correlation)',
    research_only=True,
    universe=dict(
        ncaaf_raw_rows=int(len(cf)),
        ncaaf_primary_legs=int(len(legs)),
        dual_side_tickers=int(len(dual_tickers)),
        dual_side_rows=int(len(dual_rows)),
        n_games=int(legs['game_id'].nunique()),
        n_dates=int(legs['date_s'].nunique()),
        date_min=str(legs['date_s'].min()),
        date_max=str(legs['date_s'].max()),
        base_hit=float(legs['y'].mean()),
        base_ask=float(legs['ask'].mean()),
        base_mid=float(legs['mid'].mean()),
        market_counts=legs['mkt'].value_counts().to_dict(),
        n_pair_total=int(len(pairs)),
        n_pair_categories=pairs['key'].value_counts().to_dict(),
    ),
    holdout_audit=holdout_audit,
    variants=dict(
        prior_recheck=8,
        new_tested=int(sum(1 for r in records if r['is_new_variant'])),
        new_evaluable=int(len(new_eval)),
        new_skipped_small=int(sum(1 for r in records if r['is_new_variant'] and not r['evaluable'])),
        total_ledger_rows=int(len(ledger)),
        combined_evaluable=int(len(all_eval)),
        new_bh_pass_delta=int(new_eval['bh_pass_delta'].fillna(False).sum()),
        new_bonf_pass_delta=int(new_eval['bonf_pass_delta'].fillna(False).sum()),
        new_discovery_pass_delta=int(new_eval['discovery_pass_delta'].fillna(False).sum()),
        new_bh_pass_mid=int(new_eval['bh_pass_mid'].fillna(False).sum()),
        new_bonf_pass_mid=int(new_eval['bonf_pass_mid'].fillna(False).sum()),
        new_discovery_pass_mid=int(new_eval['discovery_pass_mid'].fillna(False).sum()),
        combined_bh_pass_delta=int(all_eval['bh_pass_combined_delta'].fillna(False).sum()),
        combined_bonf_pass_delta=int((all_eval['p_cons_delta'] <= (0.05 / max(len(all_eval), 1))).fillna(False).sum()),
        fold_ok_new_eval=int(new_eval['fold_ok'].fillna(False).sum()),
    ),
    base_categories=base_df.to_dict('records'),
    real_export_summary=real_summary_rows,
    real_export_by_mix=by_mix_rows,
    real_distinct_summary=rd_summary,
    real_distinct_by_mix=rd_mix_rows,
    real_distinct_placed_dates=rdc['placed_date'].astype(str).value_counts().sort_index().to_dict(),
    historical_external_summary=hist_summary,
    leakage_notes=[
        'No Kalshi NCAAF holdout rows on/after 2026-12-28 in the 85-95 extract (max date 2026-11-28).',
        'real_distinct_legs cfb has 0 is_holdout rows; max placed_date 2026-12-26; Dec-28 games were placed Dec-25 (pre-holdout by placement).',
        'Supplemental real_ticket_legs_export has holdout rows placed >=2026-12-28 ET: 5 settled same-game 2-leg groups (13 legs, all from HOU-ORE) and 3 unfinalized same-game groups (PSU-UK / LOU-AUB). Holdout is one game; cannot confirm any rule.',
        'No NCAAF player-prop legs exist in any extract; same-player correlation is an empty cell, not a null.',
    ],
)
with open(f'{OUT}/summary_036R1.json', 'w') as fh:
    json.dump(summary, fh, indent=1, default=str)

# concise stdout summary
print('=== GB200-036-R1 summary ===')
print(json.dumps({
    'n_legs_primary': len(legs), 'n_pair_total': len(pairs),
    'new_tested': summary['variants']['new_tested'],
    'new_evaluable': summary['variants']['new_evaluable'],
    'new_bh_delta': summary['variants']['new_bh_pass_delta'],
    'new_bonf_delta': summary['variants']['new_bonf_pass_delta'],
    'new_disc_delta': summary['variants']['new_discovery_pass_delta'],
    'new_bh_mid': summary['variants']['new_bh_pass_mid'],
    'new_bonf_mid': summary['variants']['new_bonf_pass_mid'],
    'new_disc_mid': summary['variants']['new_discovery_pass_mid'],
    'combined_bh_delta': summary['variants']['combined_bh_pass_delta'],
    'holdout_audit': {k: v for k, v in holdout_audit.items() if k not in ('fs_parlay_sports',)},
}, indent=1))
print('\n-- new evaluable top by |delta| --')
cols = ['variant','n_pairs','n_games','joint','indep','delta','p_cons_delta','q_bh_delta',
        'fold_stability','delta_mid','p_cons_mid','q_bh_mid','discovery_pass_delta','discovery_pass_mid']
tmp = new_eval.sort_values('delta', key=lambda s: s.abs(), ascending=False)
print(tmp[cols].head(25).to_string(index=False))
print('\n-- new discovery pass delta --')
print(tmp[tmp['discovery_pass_delta'] == True][cols].to_string(index=False))
print('\n-- new discovery pass mid --')
print(new_eval[new_eval['discovery_pass_mid'] == True][cols].to_string(index=False))
print('\n-- base categories --')
print(base_df[['rule','n_pairs','n_games','joint','indep','delta','phi','ask_prod','mid_prod','delta_mid','p_cons_delta']].to_string(index=False))
print('\n-- real export summaries --')
print(real_summary_df.to_string(index=False))
print(real_by_mix_df.to_string(index=False))
print('\n-- real distinct summary --', rd_summary)
print(rd_mix_df.to_string(index=False))
print('\n-- historical external --')
print(hist_df.to_string(index=False))
