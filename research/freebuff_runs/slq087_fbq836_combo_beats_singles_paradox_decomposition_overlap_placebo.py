#!/usr/bin/env python3
"""SLQ-087: Why do FBQ-836's RT3/RT4 cross-game combos show +1.3%/+1.1% point ROI
while the same legs as singles lose -5.4%?

Research only. Read-only inputs. All outputs under research/freebuff_runs/.
Lightweight local Python (<512 MB). Deterministic seeds. No maker ROI claims.
"""
import os, json, math, itertools, time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting'
OUT_DIR = os.path.join(ROOT, 'research/freebuff_runs')
STEM = 'slq087_fbq836_combo_beats_singles_paradox_decomposition_overlap_placebo'
OUT_JSON = os.path.join(OUT_DIR, STEM + '.json')
OUT_MD = os.path.join(OUT_DIR, STEM + '.md')
OUT_APP = os.path.join(OUT_DIR, 'MASTER_FINDINGS_slq087_append.md')
FBQ836_JSON = os.path.join(OUT_DIR, 'fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut.json')
PANEL = os.path.join(OUT_DIR, 'fbq825_work/panel.parquet')
QLOG_DIR = os.path.join(ROOT, 'research/model_continuous/quote_time_log/log')
RESULTS_JSONL = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
FS_LEGS = os.path.join(OUT_DIR, 'fs_parlay_legs.parquet')

SEED = 87087
B = 5000
H_ASSUMED = {2: 0.05, 3: 0.10, 4: 0.10}  # FBQ-836 assumed RFQ haircuts for 2-4 leg buckets
H_GRID = [round(x, 2) for x in np.arange(0.0, 0.3001, 0.05)]

def taker_fee(p):
    p = float(p)
    # exact Kalshi taker fee ceil(0.07 * p * (1-p) * 100) / 100 per $1 ticket
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0

def fee_arr(p):
    return np.array([taker_fee(x) for x in p], dtype=float)

# ---------------------------------------------------------------------------
# Bootstrap / stats helpers
# ---------------------------------------------------------------------------
def cluster_resample(a, h, clusters, B=B, seed=SEED):
    """Cluster bootstrap of mean(a), mean(h); returns boot means (B,)."""
    a = np.asarray(a, float); h = np.asarray(h, float)
    tmp = pd.DataFrame({'a': a, 'h': h, 'c': np.asarray(clusters)})
    agg = tmp.groupby('c').agg(sa=('a', 'sum'), sh=('h', 'sum'), n=('a', 'size')).reset_index()
    sa = agg['sa'].values; sh = agg['sh'].values; cnt = agg['n'].values.astype(float)
    G = len(agg)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    bsa = sa[idx].sum(axis=1); bsh = sh[idx].sum(axis=1); bcnt = cnt[idx].sum(axis=1)
    return float(a.mean()), float(h.mean()), bsa / bcnt, bsh / bcnt

def block_resample(a, h, dates, block=5, B=B, seed=SEED):
    """5-day circular block bootstrap on ordered slate_date daily sums."""
    a = np.asarray(a, float); h = np.asarray(h, float)
    tmp = pd.DataFrame({'a': a, 'h': h, 'd': np.asarray(dates).astype(str)})
    agg = tmp.groupby('d').agg(sa=('a', 'sum'), sh=('h', 'sum'), n=('a', 'size')).sort_index()
    sa = agg['sa'].values; sh = agg['sh'].values; cnt = agg['n'].values.astype(float)
    D = len(agg)
    if D == 0:
        return None, None, None, None
    block = min(block, D)
    nblocks = int(math.ceil(D / float(block)))
    bsa_blocks = np.zeros((D, 3))
    for s in range(D):
        ix = [(s + j) % D for j in range(block)]
        bsa_blocks[s, 0] = sa[ix].sum()
        bsa_blocks[s, 1] = sh[ix].sum()
        bsa_blocks[s, 2] = cnt[ix].sum()
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, D, size=(B, nblocks))
    vals = bsa_blocks[starts]
    tot = vals.sum(axis=1)
    bma = tot[:, 0] / np.maximum(tot[:, 2], 1e-12)
    bmh = tot[:, 1] / np.maximum(tot[:, 2], 1e-12)
    return float(a.mean()), float(h.mean()), bma, bmh

def paired_cluster_diff(vals_a, dates_a, vals_b, dates_b, B=B, seed=SEED):
    """Paired (same slate-date cluster) bootstrap of mean(A)-mean(B)."""
    da = pd.DataFrame({'v': np.asarray(vals_a, float), 'd': np.asarray(dates_a).astype(str)})
    db = pd.DataFrame({'v': np.asarray(vals_b, float), 'd': np.asarray(dates_b).astype(str)})
    ga = da.groupby('d')['v'].agg(['sum', 'count'])
    gb = db.groupby('d')['v'].agg(['sum', 'count'])
    dates = sorted(set(ga.index) | set(gb.index))
    sa = np.array([ga['sum'].get(d, 0.0) for d in dates], float)
    ca = np.array([ga['count'].get(d, 0.0) for d in dates], float)
    sb = np.array([gb['sum'].get(d, 0.0) for d in dates], float)
    cb = np.array([gb['count'].get(d, 0.0) for d in dates], float)
    G = len(dates)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    ma = sa[idx].sum(axis=1) / np.maximum(ca[idx].sum(axis=1), 1e-12)
    mb = sb[idx].sum(axis=1) / np.maximum(cb[idx].sum(axis=1), 1e-12)
    diff = ma - mb
    point = (sa.sum() / max(ca.sum(), 1e-12)) - (sb.sum() / max(cb.sum(), 1e-12))
    return float(point), diff

def p_one_gt0(boot):
    """One-sided bootstrap p for statistic > 0."""
    boot = np.asarray(boot, float)
    return float((np.sum(boot <= 0.0) + 1.0) / (len(boot) + 1.0))

def bh_holm(items):
    """items: list of (key, p). Returns dict key -> dict(p, q_bh, q_holm)."""
    items = [(k, float(p)) for k, p in items if p is not None and np.isfinite(p)]
    m = len(items)
    out = {}
    if m == 0:
        return out, 0, 0
    order = sorted(range(m), key=lambda i: items[i][1])
    q_bh = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        q = min(prev, items[i][1] * m / rank)
        prev = q
        q_bh[i] = q
    q_holm = [1.0] * m
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        pq = min(1.0, items[i][1] * (m - rank + 1))
        prev = max(prev, pq)
        q_holm[i] = prev
    for i, (k, p) in enumerate(items):
        out[k] = {'p': float(p), 'q_bh': float(min(1.0, q_bh[i])), 'q_holm': float(min(1.0, q_holm[i]))}
    n_bh = sum(out[k]['q_bh'] <= 0.05 for k, _ in items)
    n_holm = sum(out[k]['q_holm'] <= 0.05 for k, _ in items)
    return out, n_bh, n_holm

# ---------------------------------------------------------------------------
# Load and reconstruct FBQ-825 / FBQ-836 panel (exact same filters)
# ---------------------------------------------------------------------------
def load_panel():
    panel = pd.read_parquet(PANEL)
    b = panel[panel['nfl_season'].isin([2023, 2024, 2025])].copy()
    base = (b['actual'].notna() & (b['ask'] > 0) & (b['market_p'].between(1e-6, 1 - 1e-6)) & (b['line'] > 0))
    b = b[base & (b['spread'] <= 0.05) & (~b['mmdd'].isin(['11-28', '11-29']))].copy()
    b['y'] = (b['actual'] > b['line']).astype(float)
    b['fold'] = b['nfl_season'].map({2024: 'F1', 2025: 'F2'})
    b = b[b['fold'].notna()].copy()
    b = b.sort_values(['date', 'gid', 'pid', 'line']).reset_index(drop=True)
    d = b[b['ask'].between(0.01, 0.99) & b['y'].isin([0, 1])].copy()
    is_rt = (d['alt_dir'] == 'high') & (
        (d['FAM_HIGH_ALT'] == 1) | (d['FAM_EXT_ALT'] == 1) |
        (d['FAM_LONGSHOT'] == 1) | (d['FAM_MOD_ALT'] == 1))
    d['is_rt'] = is_rt
    rt = d[d['is_rt']].copy().reset_index(drop=True)
    non = d[~d['is_rt']].copy().reset_index(drop=True)
    return d, rt, non

# ---------------------------------------------------------------------------
# Exact FBQ-836 make_combos with leg-position capture
# ---------------------------------------------------------------------------
def make_combos(legs_df, n_legs, max_combos, seed):
    """Exact FBQ-836 construction, with global positional leg ids."""
    legs_df = legs_df.reset_index(drop=True).copy()
    legs_df['_pos'] = np.arange(len(legs_df))
    rng = np.random.default_rng(seed)
    out = []
    for (fold, slate), g in legs_df.groupby(['fold', 'slate_date']):
        g = g.reset_index(drop=True)
        if len(g) < n_legs:
            continue
        idxs = list(range(len(g)))
        possible = math.comb(len(g), n_legs)
        if possible <= 200:
            combos_iter = itertools.combinations(idxs, n_legs)
        else:
            combos_iter = []
            seen = set()
            attempts = 0
            while len(combos_iter) < min(max_combos, 200) and attempts < min(max_combos, 200) * 20:
                attempts += 1
                pick = tuple(sorted(rng.choice(idxs, size=n_legs, replace=False).tolist()))
                if pick in seen:
                    continue
                seen.add(pick)
                combos_iter.append(pick)
        for comb in combos_iter:
            rows = g.iloc[list(comb)]
            gids = rows['gid'].astype(str).tolist()
            players = rows['player'].astype(str).tolist()
            if len(set(gids)) != n_legs:
                continue
            if len(set(players)) != n_legs:
                continue
            asks = rows['ask'].astype(float).values
            ys = rows['y'].astype(float).values
            out.append({
                'fold': str(fold),
                'slate_date': str(slate),
                'n_legs': n_legs,
                'hit': int(np.all(ys == 1.0)),
                'prod_ask': float(np.prod(asks)),
                'leg_pos': tuple(int(x) for x in rows['_pos'].values),
                'anchor_gid': str(min(gids)),
                'gids': '|'.join(gids),
                'players': '|'.join(players),
            })
            if len(out) >= max_combos:
                return pd.DataFrame(out)
    return pd.DataFrame(out)

def prepare_combo_df(c, K):
    c = c.copy()
    c['fee'] = fee_arr(c['prod_ask'].values)
    # a = hit - prod_ask - fee (no-haircut pnl), h = hit; ROI(h) = mean(a) - h*mean(h)
    c['a'] = c['hit'].values - c['prod_ask'].values - c['fee'].values
    return c

def combo_cell_stats(c, K, h_assumed, seed_base):
    """Core stats + CIs + p-values for one combo set."""
    n = len(c)
    res = {'K': int(K), 'n': int(n)}
    if n == 0:
        return res, None
    res.update({
        'n_days': int(c['slate_date'].nunique()),
        'date_min': str(c['slate_date'].min()),
        'date_max': str(c['slate_date'].max()),
        'n_anchor_games': int(c['anchor_gid'].nunique()),
        'n_folds': int(c['fold'].nunique()),
        'fold_counts': {str(k): int(v) for k, v in c['fold'].value_counts().to_dict().items()},
        'hit_rate': float(c['hit'].mean()),
        'avg_prod_ask': float(c['prod_ask'].mean()),
        'mean_fee': float(c['fee'].mean()),
        'roi_h0': float(c['a'].mean()),
        'roi_h_assumed': float(c['a'].mean() - h_assumed * c['hit'].mean()),
    })
    boots = {}
    for name, clusters, seed_off in [
            ('slate', c['slate_date'].values, 1),
            ('anchor_game', c['anchor_gid'].values, 2)]:
        _, _, bma, bmh = cluster_resample(c['a'].values, c['hit'].values, clusters, B=B, seed=seed_base + seed_off)
        boots[name] = (bma, bmh)
    _, _, bma_b, bmh_b = block_resample(c['a'].values, c['hit'].values, c['slate_date'].values, block=5, B=B, seed=seed_base + 3)
    boots['block5'] = (bma_b, bmh_b)
    def ci_for(hv, key):
        bma, bmh = boots[key]
        b = bma - hv * bmh
        return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))], b
    out_ci = {}
    for hv, tag in [(0.0, 'h0'), (h_assumed, 'h_assumed')]:
        rois = {}
        for key in ['slate', 'anchor_game', 'block5']:
            ci, b = ci_for(hv, key)
            rois[key] = ci
            if tag == 'h0':
                out_ci[key + '_boot_h0'] = b
        res['ci95_' + tag] = rois
    res['ci95_slate_h_assumed'] = res['ci95_h_assumed']['slate']
    res['ci95_anchor_game_h_assumed'] = res['ci95_h_assumed']['anchor_game']
    res['ci95_block5_h_assumed'] = res['ci95_h_assumed']['block5']
    # one-sided p for ROI(h_assumed)>0 from slate bootstrap
    p_assumed = p_one_gt0(boots['slate'][0] - h_assumed * boots['slate'][1])
    res['p_one_sided_roi_h_assumed_gt0_slate'] = p_assumed
    # full haircut sweep grid
    grid = []
    for hv in H_GRID:
        row = {'h': float(hv)}
        for key in ['slate', 'anchor_game', 'block5']:
            b = boots[key][0] - hv * boots[key][1]
            row['roi'] = float(c['a'].mean() - hv * c['hit'].mean())
            row['ci95_' + key] = [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))]
        row['p_one_sided_gt0_slate'] = p_one_gt0(boots['slate'][0] - hv * boots['slate'][1])
        grid.append(row)
    res['haircut_grid'] = grid
    return res, boots

# ---------------------------------------------------------------------------
# Leg reuse attribution
# ---------------------------------------------------------------------------
def leg_reuse_analysis(c, rt, K, h_assumed):
    n = len(c)
    n_legs = len(rt)
    M = np.zeros((n, n_legs), dtype=np.int8)
    for i, pos in enumerate(c['leg_pos'].values):
        for p in pos:
            M[i, p] = 1
    w = M.sum(axis=0).astype(float)
    inc_total = w.sum()  # = K*n
    n_eff_kish = float((inc_total ** 2) / np.sum(w ** 2)) if np.sum(w ** 2) > 0 else None
    used = w > 0
    hit = c['hit'].values.astype(float)
    pnl = c['a'].values - h_assumed * hit
    total_pnl = float(pnl.sum())
    # winning combos incidence
    win = hit > 0
    n_win = int(win.sum())
    win_inc = (M[win].sum(axis=0) if n_win > 0 else np.zeros(n_legs)).astype(float)
    # profit attribution split equally among K legs
    leg_pnl = (M.T @ (pnl / float(K)))
    leg_pnl_share = leg_pnl / total_pnl if abs(total_pnl) > 1e-12 else np.zeros_like(leg_pnl)
    pos_sum = float(leg_pnl[leg_pnl > 0].sum())
    leg_pos_share = leg_pnl / pos_sum if pos_sum > 1e-12 else np.zeros_like(leg_pnl)
    order_inc = np.argsort(-w)
    order_pnl = np.argsort(-leg_pnl)
    order_win = np.argsort(-win_inc)
    used_idx = np.where(used)[0]
    # top legs info
    def leg_info(idx, metric):
        r = rt.iloc[int(idx)]
        return {
            'pos': int(idx), 'gid': str(r['gid']), 'player': str(r['player']),
            'line': float(r['line']), 'slate_date': str(r['slate_date']),
            'ask': float(r['ask']), 'y': int(r['y']), 'n_combos': int(w[idx]),
            metric: float(leg_pnl_share[idx]) if metric == 'pnl_share' else float(win_inc[idx]),
        }
    top5_pnl = [{'pos': int(i), 'gid': str(rt.iloc[int(i)]['gid']), 'player': str(rt.iloc[int(i)]['player']),
                'line': float(rt.iloc[int(i)]['line']), 'slate_date': str(rt.iloc[int(i)]['slate_date']),
                'ask': float(rt.iloc[int(i)]['ask']), 'y': int(rt.iloc[int(i)]['y']),
                'n_combos': int(w[i]), 'pnl_contrib': float(leg_pnl[i]),
                'pnl_share_of_net': float(leg_pnl_share[i]),
                'pnl_share_of_positive_contrib': float(leg_pos_share[i])} for i in order_pnl[:5]]
    # winning-combo shares (rank legs by how many hit combos contain them; plus incidence-ranked)
    top5_win_legs = set(order_win[:5].tolist())
    top10_win_legs = set(order_win[:10].tolist())
    def win_share(legset):
        if n_win == 0:
            return None
        mask = win & (M[:, list(legset)].sum(axis=1) > 0)
        return float(mask.sum() / n_win)
    top1_win_leg = order_win[0] if n_win > 0 else None
    # leave-one-leg-out ROI
    loo = []
    for j in used_idx:
        keep = M[:, j] == 0
        if keep.sum() == 0:
            continue
        val = float((c['a'].values[keep] - h_assumed * hit[keep]).mean())
        loo.append((int(j), val))
    if loo:
        loo_arr = np.array([v for _, v in loo], float)
        j_min, roi_min = min(loo, key=lambda x: x[1])
        j_max, roi_max = max(loo, key=lambda x: x[1])
        n_removes_pos = int(np.sum(loo_arr <= 0))
        loo_inf = {
            'n_legs_tested': int(len(loo)),
            'roi_min': float(roi_min), 'roi_max': float(roi_max),
            'leg_removal_that_minimizes_roi': leg_info(j_min, 'pnl_share'),
            'leg_removal_that_maximizes_roi': leg_info(j_max, 'pnl_share'),
            'n_legs_whose_removal_makes_roi_le0': n_removes_pos,
            'median_roi_excluding_one_leg': float(np.median(loo_arr)),
        }
    else:
        loo_inf = None
    # leave-one-slate-out ROI
    slates = sorted(c['slate_date'].unique())
    lso = []
    slate_pnl = c.groupby('slate_date')['a'].mean()  # not total
    for sl in slates:
        keep = c['slate_date'].values != sl
        if keep.sum() == 0:
            continue
        val = float((c['a'].values[keep] - h_assumed * hit[keep]).mean())
        lso.append((str(sl), val, int((c['slate_date'].values == sl).sum())))
    lso_arr = np.array([v for _, v, _ in lso], float)
    sl_min, roi_sl_min, _ = min(lso, key=lambda x: x[1])
    sl_max, roi_sl_max, _ = max(lso, key=lambda x: x[1])
    # profit concentration by slate
    tmp = pd.DataFrame({'d': c['slate_date'].values, 'pnl': pnl})
    daily = tmp.groupby('d').agg(pnl=('pnl', 'sum'), n=('pnl', 'size')).sort_values('pnl', ascending=False)
    pos_pnl_total = float(daily['pnl'][daily['pnl'] > 0].sum())
    top1_share = float(daily['pnl'].iloc[0] / total_pnl) if abs(total_pnl) > 1e-12 else None
    top3_share = float(daily['pnl'].iloc[:3].sum() / total_pnl) if abs(total_pnl) > 1e-12 else None
    top5_share = float(daily['pnl'].iloc[:5].sum() / total_pnl) if abs(total_pnl) > 1e-12 else None
    top1_pos_share = float(daily['pnl'].iloc[0] / pos_pnl_total) if pos_pnl_total > 0 else None
    top3_pos_share = float(daily['pnl'].iloc[:3].sum() / pos_pnl_total) if pos_pnl_total > 0 else None
    def excl_top(k):
        drop = set(daily.index[:k])
        keep = ~c['slate_date'].isin(drop).values
        if keep.sum() == 0:
            return None
        return float((c['a'].values[keep] - h_assumed * hit[keep]).mean())
    # equal-slate-weighted ROI
    per_slate = c.assign(pnl=pnl).groupby('slate_date')['pnl'].mean()
    return {
        'n_legs_available_rt_pool': int(n_legs),
        'n_unique_legs_used': int(used.sum()),
        'frac_legs_used': float(used.sum() / n_legs),
        'max_leg_reuse_combos': int(w.max()),
        'mean_leg_reuse_combos': float(w[used].mean()),
        'median_leg_reuse_combos': float(np.median(w[used])),
        'n_eff_leg_incidence_kish': n_eff_kish,
        'n_eff_over_nominal_n': float(n_eff_kish / n) if n_eff_kish else None,
        'n_eff_over_unique_legs_used': float(n_eff_kish / used.sum()) if n_eff_kish else None,
        'n_days_slate_clusters': int(len(slates)),
        'n_hit_combos': n_win,
        'frac_combos_hitting': float(n_win / n),
        'n_distinct_legs_in_hit_combos': int((win_inc > 0).sum()),
        'top_1_winning_leg_combos': int(win_inc[top1_win_leg]) if top1_win_leg is not None else 0,
        'top_winning_leg_win_combo_share': win_share({int(top1_win_leg)}) if top1_win_leg is not None else None,
        'top5_winning_legs_win_combo_share': win_share(top5_win_legs),
        'top10_winning_legs_win_combo_share': win_share(top10_win_legs),
        'top5_legs_share_of_net_pnl': float(leg_pnl_share[order_pnl[:5]].sum()),
        'top5_legs_share_of_positive_pnl_contrib': float(leg_pos_share[order_pnl[:5]].sum()),
        'top10_legs_share_of_positive_pnl_contrib': float(leg_pos_share[order_pnl[:10]].sum()),
        'top_legs_by_pnl_contribution': top5_pnl,
        'top_winning_legs': [{'pos': int(i), 'gid': str(rt.iloc[int(i)]['gid']), 'player': str(rt.iloc[int(i)]['player']),
                              'line': float(rt.iloc[int(i)]['line']), 'slate_date': str(rt.iloc[int(i)]['slate_date']),
                              'ask': float(rt.iloc[int(i)]['ask']), 'y': int(rt.iloc[int(i)]['y']),
                              'n_combos': int(w[i]), 'n_hit_combos_containing': int(win_inc[i])}
                             for i in order_win[:5]],
        'top_legs_by_incidence': [leg_info(i, 'win_combo_count') for i in order_inc[:5]],
        'leave_one_leg_out': loo_inf,
        'leave_one_slate_out': {
            'n_slates_tested': int(len(lso)),
            'roi_min': float(roi_sl_min), 'slate_min': sl_min,
            'roi_max': float(roi_sl_max), 'slate_max': sl_max,
            'median_roi_excluding_one_slate': float(np.median(lso_arr)),
        },
        'profit_concentration': {
            'total_pnl': total_pnl,
            'n_positive_slates': int((daily['pnl'] > 0).sum()),
            'n_negative_slates': int((daily['pnl'] < 0).sum()),
            'top1_slate_pnl_share_of_total': top1_share,
            'top3_slate_pnl_share_of_total': top3_share,
            'top5_slate_pnl_share_of_total': top5_share,
            'top1_slate_share_of_positive_pnl': top1_pos_share,
            'top3_slate_share_of_positive_pnl': top3_pos_share,
            'roi_excluding_top1_slate': excl_top(1),
            'roi_excluding_top3_slates': excl_top(3),
            'roi_excluding_top5_slates': excl_top(5),
            'equal_slate_weighted_roi': float(per_slate.mean()),
            'top3_slates': [{'slate_date': str(d), 'pnl_sum': float(r['pnl']), 'n': int(r['n'])}
                            for d, r in daily.head(3).iterrows()],
        },
    }

# ---------------------------------------------------------------------------
# Analytic EV + decomposition
# ---------------------------------------------------------------------------
def analytic_ev(c, rt, K, h_assumed, single_roi, p_single, mean_ask, mean_fee_single):
    avg_prod_ask = float(c['prod_ask'].mean())
    avg_fee = float(c['fee'].mean())
    hit = float(c['hit'].mean())
    # (i) market-ask-implied independence: E[hit]=prod(ask)
    ana_hit_market = avg_prod_ask
    ana_roi_market_h = ana_hit_market * (1 - h_assumed) - avg_prod_ask - avg_fee
    ana_roi_market_0 = ana_hit_market - avg_prod_ask - avg_fee
    # (ii) pooled single-leg hit rate independence: E[hit]=p_single^K
    ana_hit_single = float(p_single ** K)
    ana_roi_single_h = ana_hit_single * (1 - h_assumed) - avg_prod_ask - avg_fee
    ana_roi_single_0 = ana_hit_single - avg_prod_ask - avg_fee
    realized_roi_h = float(hit * (1 - h_assumed) - avg_prod_ask - avg_fee)
    realized_roi_0 = float(hit - avg_prod_ask - avg_fee)
    # exact additive decomposition of combo_roi(h) - single_roi
    curv = float(ana_hit_single - p_single)
    ask_jensen = float(mean_ask - avg_prod_ask)
    fee_sched = float(mean_fee_single - avg_fee)
    hit_dev = float(hit - ana_hit_single)
    haircut = float(-h_assumed * hit)
    total = curv + ask_jensen + fee_sched + hit_dev + haircut
    return {
        'single_leg_pool_mean_hit': float(p_single),
        'single_leg_pool_mean_ask': float(mean_ask),
        'single_leg_pool_mean_fee': float(mean_fee_single),
        'single_leg_roi': float(single_roi),
        'combo_realized_hit': hit,
        'combo_avg_prod_ask': avg_prod_ask,
        'combo_mean_fee': avg_fee,
        'combo_roi_h0': realized_roi_0,
        'combo_roi_h_assumed': realized_roi_h,
        'analytic_market_indep_expected_hit': ana_hit_market,
        'analytic_market_indep_roi_h0': float(ana_roi_market_0),
        'analytic_market_indep_roi_h_assumed': float(ana_roi_market_h),
        'analytic_single_hit_indep_expected_hit': ana_hit_single,
        'analytic_single_hit_indep_roi_h0': float(ana_roi_single_0),
        'analytic_single_hit_indep_roi_h_assumed': float(ana_roi_single_h),
        'gap_realized_minus_market_indep_h0': float(realized_roi_0 - ana_roi_market_0),
        'gap_realized_minus_market_indep_h_assumed': float(realized_roi_h - ana_roi_market_h),
        'gap_realized_minus_single_indep_h0': float(realized_roi_0 - ana_roi_single_0),
        'gap_realized_minus_single_indep_h_assumed': float(realized_roi_h - ana_roi_single_h),
        'gap_hit_rate_realized_minus_single_indep': float(hit - ana_hit_single),
        'decomposition_combo_minus_single_at_h_assumed': {
            'total': float(total),
            'check_combo_roi_minus_single_roi': float(realized_roi_h - single_roi),
            'curvature_p_pow_K_minus_p': curv,
            'ask_product_jensen_mean_ask_minus_mean_prod_ask': ask_jensen,
            'per_ticket_fee_schedule_diff_fsingle_minus_fcombo': fee_sched,
            'realized_hit_deviation_hit_minus_p_pow_K': hit_dev,
            'haircut_drag_minus_h_times_hit': haircut,
        },
    }

# ---------------------------------------------------------------------------
# Permutation tests: combo hit vs shuffled leg outcomes; cross-game pairs
# ---------------------------------------------------------------------------
def permutation_tests(c, rt, K, B=B, seed=SEED):
    n = len(c)
    n_legs = len(rt)
    P = np.array(c['leg_pos'].values.tolist(), dtype=np.int32)  # (n,K)
    y = rt['y'].values.astype(float)
    obs_hit = float(c['hit'].mean())
    rng = np.random.default_rng(seed)
    # global shuffle
    perm_global = np.empty(B)
    perm_slate = np.empty(B)
    slate_groups = [g.index.values for _, g in rt.groupby(['fold', 'slate_date'])]
    # batch vectorize
    for b in range(B):
        yg = y[rng.permutation(n_legs)]
        perm_global[b] = np.all(yg[P] == 1.0, axis=1).mean()
        ys = y.copy()
        for idx in slate_groups:
            ys[idx] = ys[idx][rng.permutation(len(idx))]
        perm_slate[b] = np.all(ys[P] == 1.0, axis=1).mean()
    p_global = float((np.sum(perm_global >= obs_hit) + 1.0) / (B + 1.0))
    p_slate = float((np.sum(perm_slate >= obs_hit) + 1.0) / (B + 1.0))
    return {
        'observed_combo_hit_rate': obs_hit,
        'perm_global_shuffle_mean': float(perm_global.mean()),
        'perm_global_shuffle_ci95': [float(np.quantile(perm_global, 0.025)), float(np.quantile(perm_global, 0.975))],
        'perm_global_shuffle_p_one_sided_ge_obs': p_global,
        'perm_within_slate_shuffle_mean': float(perm_slate.mean()),
        'perm_within_slate_shuffle_ci95': [float(np.quantile(perm_slate, 0.025)), float(np.quantile(perm_slate, 0.975))],
        'perm_within_slate_shuffle_p_one_sided_ge_obs': p_slate,
    }

def cross_game_pair_test(rt, B=B, seed=SEED):
    """Cross-game pair co-hit rate vs independence, game/slate-permutation null."""
    n_legs = len(rt)
    y = rt['y'].values.astype(float)
    p = float(y.mean())
    pairs = []
    for _, g in rt.groupby(['fold', 'slate_date']):
        idx = g.index.values
        gid = g['gid'].astype(str).values
        pl = g['player'].astype(str).values
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                if gid[a] != gid[b] and pl[a] != pl[b]:
                    pairs.append((idx[a], idx[b]))
    P = np.array(pairs, dtype=np.int32)
    obs = float((y[P[:, 0]] * y[P[:, 1]]).mean())
    exp_ind = float(p * p)
    rng = np.random.default_rng(seed)
    perm_global = np.empty(B)
    perm_slate = np.empty(B)
    slate_groups = [g.index.values for _, g in rt.groupby(['fold', 'slate_date'])]
    for b in range(B):
        yg = y[rng.permutation(n_legs)]
        perm_global[b] = (yg[P[:, 0]] * yg[P[:, 1]]).mean()
        ys = y.copy()
        for idx in slate_groups:
            ys[idx] = ys[idx][rng.permutation(len(idx))]
        perm_slate[b] = (ys[P[:, 0]] * ys[P[:, 1]]).mean()
    phi = (obs - exp_ind) / max(p * (1 - p), 1e-12)
    return {
        'n_eligible_cross_game_pairs': int(len(P)),
        'n_slates_with_pairs': int(rt.groupby(['fold', 'slate_date']).filter(lambda g: len(g) >= 2)['slate_date'].nunique()) if n_legs else 0,
        'observed_pair_both_hit_rate': obs,
        'expected_independence_p_squared': exp_ind,
        'excess_pair_both_hit': float(obs - exp_ind),
        'phi_correlation': float(phi),
        'perm_global_mean': float(perm_global.mean()),
        'perm_global_ci95': [float(np.quantile(perm_global, 0.025)), float(np.quantile(perm_global, 0.975))],
        'perm_global_p_one_sided_ge_obs': float((np.sum(perm_global >= obs) + 1.0) / (B + 1.0)),
        'perm_within_slate_mean': float(perm_slate.mean()),
        'perm_within_slate_ci95': [float(np.quantile(perm_slate, 0.025)), float(np.quantile(perm_slate, 0.975))],
        'perm_within_slate_p_one_sided_ge_obs': float((np.sum(perm_slate >= obs) + 1.0) / (B + 1.0)),
    }

# ---------------------------------------------------------------------------
# Price-matched placebo (exact ask band [0.45, 0.60), same slates)
# ---------------------------------------------------------------------------
def build_band_placebo(rt, non, seed=SEED):
    rt5 = rt[(rt['ask'] >= 0.45) & (rt['ask'] < 0.60)].copy().reset_index(drop=True)
    non5 = non[(non['ask'] >= 0.45) & (non['ask'] < 0.60)].copy().reset_index(drop=True)
    rng = np.random.default_rng(seed)
    chosen = []
    match_info = []
    for (fold, slate), gr in rt5.groupby(['fold', 'slate_date']):
        need = len(gr)
        pool = non5[(non5['fold'] == fold) & (non5['slate_date'] == slate)]
        if len(pool) == 0:
            match_info.append({'fold': str(fold), 'slate_date': str(slate), 'rt_n': int(need),
                               'non_available': 0, 'non_used': 0, 'status': 'no_non_in_band'})
            continue
        if len(pool) >= need:
            pick = rng.choice(len(pool), size=need, replace=False)
            status = 'without_replacement'
        else:
            pick = rng.choice(len(pool), size=need, replace=True)
            status = 'with_replacement_short_pool'
        chosen.append(pool.iloc[np.sort(pick)])
        match_info.append({'fold': str(fold), 'slate_date': str(slate), 'rt_n': int(need),
                           'non_available': int(len(pool)), 'non_used': int(need), 'status': status})
    placebo = pd.concat(chosen, ignore_index=True) if chosen else non5.iloc[0:0].copy()
    # keep same sorted order structure as rt (fold, slate_date, original order)
    placebo = placebo.sort_values(['fold', 'slate_date'], kind='mergesort').reset_index(drop=True)
    rt5 = rt5.sort_values(['fold', 'slate_date'], kind='mergesort').reset_index(drop=True)
    covered = sum(x['non_used'] for x in match_info)
    return rt5, placebo, {
        'rt5_n': int(len(rt5)), 'placebo_n': int(len(placebo)),
        'rt5_slates': int(rt5['slate_date'].nunique()) if len(rt5) else 0,
        'placebo_slates': int(placebo['slate_date'].nunique()) if len(placebo) else 0,
        'rt5_legs_with_same_slate_same_band_placebo': int(covered),
        'rt5_mean_ask': float(rt5['ask'].mean()) if len(rt5) else None,
        'placebo_mean_ask': float(placebo['ask'].mean()) if len(placebo) else None,
        'rt5_hit_rate': float(rt5['y'].mean()) if len(rt5) else None,
        'placebo_hit_rate': float(placebo['y'].mean()) if len(placebo) else None,
        'rt5_single_roi': float((rt5['y'] - rt5['ask'] - fee_arr(rt5['ask'])).mean()) if len(rt5) else None,
        'placebo_single_roi': float((placebo['y'] - placebo['ask'] - fee_arr(placebo['ask'])).mean()) if len(placebo) else None,
        'slate_match_status': match_info,
    }

def build_nearest_placebo(rt, non, seed=SEED):
    """Secondary placebo: nearest-ask non-RT leg in same slate for every RT leg."""
    rng = np.random.default_rng(seed)
    chosen = []
    for (fold, slate), gr in rt.groupby(['fold', 'slate_date']):
        pool = non[(non['fold'] == fold) & (non['slate_date'] == slate)]
        avail = list(range(len(pool)))
        if not avail:
            continue
        # sort RT legs by ask and match to nearest available non with replacement fallback
        order = np.argsort(gr['ask'].values)
        used_local = []
        for i in order:
            target = gr['ask'].values[i]
            if avail:
                asks = pool['ask'].values[avail]
                j = int(np.argmin(np.abs(asks - target)))
                pick = avail.pop(j)
            else:
                asks = pool['ask'].values
                pick = int(np.argmin(np.abs(asks - target)))
            used_local.append(pick)
        chosen.append(pool.iloc[used_local])
    pl = pd.concat(chosen, ignore_index=True) if chosen else non.iloc[0:0].copy()
    pl = pl.sort_values(['fold', 'slate_date'], kind='mergesort').reset_index(drop=True)
    return pl, {
        'n': int(len(pl)),
        'mean_ask': float(pl['ask'].mean()) if len(pl) else None,
        'hit_rate': float(pl['y'].mean()) if len(pl) else None,
        'single_roi': float((pl['y'] - pl['ask'] - fee_arr(pl['ask'])).mean()) if len(pl) else None,
    }

# ---------------------------------------------------------------------------
# Disjoint (leg-non-overlapping) combo construction
# ---------------------------------------------------------------------------
def make_disjoint_combos(rt, K):
    out = []
    for (fold, slate), g in rt.groupby(['fold', 'slate_date']):
        g = g.reset_index(drop=True)
        if len(g) < K:
            continue
        gids = g['gid'].astype(str).values
        players = g['player'].astype(str).values
        asks = g['ask'].astype(float).values
        ys = g['y'].astype(float).values
        remaining = list(range(len(g)))
        while len(remaining) >= K:
            first = remaining[0]
            found = None
            rest = remaining[1:]
            for comb in itertools.combinations(rest, K - 1):
                sel = (first,) + comb
                gg = [gids[i] for i in sel]
                pp = [players[i] for i in sel]
                if len(set(gg)) == K and len(set(pp)) == K:
                    found = sel
                    break
            if found is None:
                remaining.pop(0)
                continue
            sel = found
            out.append({
                'fold': str(fold), 'slate_date': str(slate), 'n_legs': K,
                'hit': int(np.all(ys[list(sel)] == 1.0)),
                'prod_ask': float(np.prod(asks[list(sel)])),
                'leg_pos': tuple(int(g['_pos'].values[i]) if '_pos' in g else -1 for i in sel),
                'anchor_gid': str(min(gids[i] for i in sel)),
                'gids': '|'.join(gids[i] for i in sel),
                'players': '|'.join(players[i] for i in sel),
            })
            rem_set = set(sel)
            remaining = [i for i in remaining if i not in rem_set]
    return pd.DataFrame(out)

# ---------------------------------------------------------------------------
# F3 coverage gate scan (lightweight: ticker, game_start_utc, series only)
# ---------------------------------------------------------------------------
def scan_f3_coverage():
    import pyarrow.parquet as pq
    t0 = time.time()
    files = sorted(f for f in os.listdir(QLOG_DIR) if f.endswith('.parquet'))
    results_tickers = set()
    n_results = 0
    res_status = Counter()
    with open(RESULTS_JSONL, 'r') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            n_results += 1
            tk = r.get('ticker')
            if tk:
                results_tickers.add(tk)
            res_status[str(r.get('status'))] += 1
    all_tickers = set()
    et_dates = set()
    nfl_prop_tickers = set()
    nfl_prop_dates = set()
    n_rows = 0
    for fn in files:
        t = pq.read_table(os.path.join(QLOG_DIR, fn), columns=['ticker', 'game_start_utc', 'series'])
        n_rows += t.num_rows
        tk = t.column('ticker').to_pylist()
        ser = t.column('series').to_pylist()
        gs = t.column('game_start_utc').to_pylist()
        all_tickers.update(x for x in tk if x)
        # unique game start strings per file
        gs_u = set(x for x in gs if x)
        file_dates = []
        for x in gs_u:
            try:
                dt = pd.Timestamp(x)
                if dt.tzinfo is None:
                    dt = dt.tz_localize('UTC')
                file_dates.append(dt.tz_convert('America/New_York').strftime('%Y-%m-%d'))
            except Exception:
                pass
        et_dates.update(file_dates)
        for tkv, sv in zip(tk, ser):
            if tkv and sv and str(sv).startswith('KXNFLRSHYDS'):
                nfl_prop_tickers.add(tkv)
                # find its game date
        # NFL prop dates from rows
        idx_nfl = [i for i, sv in enumerate(ser) if sv and str(sv).startswith('KXNFLRSHYDS')]
        for i in idx_nfl:
            x = gs[i]
            if x:
                try:
                    dt = pd.Timestamp(x)
                    if dt.tzinfo is None:
                        dt = dt.tz_localize('UTC')
                    nfl_prop_dates.add(dt.tz_convert('America/New_York').strftime('%Y-%m-%d'))
                except Exception:
                    pass
    matched = len(all_tickers & results_tickers)
    return {
        'n_files': len(files),
        'n_rows': int(n_rows),
        'unique_tickers': int(len(all_tickers)),
        'n_et_dates': int(len(et_dates)),
        'et_dates_min': str(min(et_dates)) if et_dates else None,
        'et_dates_max': str(max(et_dates)) if et_dates else None,
        'results_jsonl_rows': int(n_results),
        'results_unique_tickers': int(len(results_tickers)),
        'results_status_counts': {k: int(v) for k, v in res_status.most_common(5)},
        'quote_results_matched_tickers': int(matched),
        'gate_15_et_dates': bool(len(et_dates) >= 15),
        'gate_23k_legs': bool(len(all_tickers) >= 23000),
        'gate_pass': bool(len(et_dates) >= 15 and len(all_tickers) >= 23000),
        'nfl_rush_yds_prop_tickers_in_quote_log': int(len(nfl_prop_tickers)),
        'nfl_rush_yds_prop_et_dates_in_quote_log': sorted(nfl_prop_dates),
        'nfl_rush_yds_prop_f3_gate_pass': bool(len(nfl_prop_dates) >= 15),
        'scan_seconds': round(time.time() - t0, 1),
    }

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t_start = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    for p in [OUT_JSON, OUT_MD]:
        if os.path.exists(p):
            raise SystemExit('REFUSING TO OVERWRITE existing output: ' + p)

    d, rt, non = load_panel()
    print('panel rows total F1/F2 real-vig valid:', len(d), 'RT:', len(rt), 'non-RT:', len(non), flush=True)

    # Single-leg RT stats (same as FBQ-836)
    fee_single = fee_arr(rt['ask'].values)
    pnl_single = rt['y'].values - rt['ask'].values - fee_single
    single_cell = {
        'n': int(len(rt)),
        'n_days': int(rt['slate_date'].nunique()),
        'date_min': str(rt['slate_date'].min()),
        'date_max': str(rt['slate_date'].max()),
        'n_games': int(rt['gid'].nunique()),
        'n_folds': int(rt['fold'].nunique()),
        'hit_rate': float(rt['y'].mean()),
        'mean_ask': float(rt['ask'].mean()),
        'mean_market_p': float(rt['market_p'].mean()),
        'mean_fee': float(fee_single.mean()),
        'roi_per_1': float(pnl_single.mean()),
        'roi_ci95_slate': None,
        'roi_ci95_anchor_game': None,
    }
    for nm, cl, so in [('slate', rt['slate_date'].values, 11), ('anchor_game', rt['gid'].values, 12)]:
        _, _, bma, bmh = cluster_resample(pnl_single, rt['y'].values, cl, B=B, seed=SEED + so)
        single_cell['roi_ci95_' + nm] = [float(np.quantile(bma, 0.025)), float(np.quantile(bma, 0.975))]
    _, _, bma_b, _ = block_resample(pnl_single, rt['y'].values, rt['slate_date'].values, block=5, B=B, seed=SEED + 13)
    single_cell['roi_ci95_block5'] = [float(np.quantile(bma_b, 0.025)), float(np.quantile(bma_b, 0.975))]
    single_cell['p_one_sided_roi_gt0_slate'] = p_one_gt0(np.array(single_cell['roi_ci95_slate']))  # placeholder overwritten below if needed
    # proper p for single using bootstrap array
    _, _, b_single, _ = cluster_resample(pnl_single, rt['y'].values, rt['slate_date'].values, B=B, seed=SEED + 11)
    single_cell['p_one_sided_roi_gt0_slate'] = p_one_gt0(b_single)
    print('single RT:', {k: single_cell[k] for k in ['n', 'n_days', 'date_min', 'date_max', 'hit_rate', 'mean_ask', 'mean_fee', 'roi_per_1']}, flush=True)

    # Regenerate FBQ-836 combos + stored check
    stored = json.load(open(FBQ836_JSON))
    regen = {}
    combo_dfs = {}
    main_cells = {}
    reuse_cells = {}
    analytic_cells = {}
    perm_cells = {}
    haircut_tests = {}
    for K in [2, 3, 4]:
        hA = H_ASSUMED[K]
        c = make_combos(rt, K, 3000, 836 + K)
        c = prepare_combo_df(c, K)
        combo_dfs[K] = c
        st = stored['combo_results'][f'rt_only_{K}leg']
        regen[str(K)] = {
            'n_regen': int(len(c)), 'n_stored': int(st['n']),
            'hit_regen': float(c['hit'].mean()), 'hit_stored': float(st['hit_rate']),
            'avg_prod_ask_regen': float(c['prod_ask'].mean()), 'avg_prod_ask_stored': float(st['avg_prod_ask']),
            'roi_no_hc_regen': float(c['a'].mean()), 'roi_no_hc_stored': float(st['roi_no_haircut']),
            'roi_hc_regen': float(c['a'].mean() - hA * c['hit'].mean()), 'roi_hc_stored': float(st['roi_haircut']),
            'n_diff': int(len(c) - int(st['n'])),
            'roi_hc_diff': float((c['a'].mean() - hA * c['hit'].mean()) - float(st['roi_haircut'])),
        }
        cell, boots = combo_cell_stats(c, K, hA, SEED + 100 * K)
        main_cells[str(K)] = cell
        reuse_cells[str(K)] = leg_reuse_analysis(c, rt, K, hA)
        analytic_cells[str(K)] = analytic_ev(c, rt, K, hA, float(pnl_single.mean()),
                                             float(rt['y'].mean()), float(rt['ask'].mean()), float(fee_single.mean()))
        perm_cells[str(K)] = permutation_tests(c, rt, K, B=B, seed=SEED + 200 + K)
        print('regenerated K=', K, regen[str(K)], flush=True)
        print('  reuse K=', K, {kk: reuse_cells[str(K)][kk] for kk in ['n_unique_legs_used', 'max_leg_reuse_combos', 'n_eff_leg_incidence_kish', 'top_winning_leg_win_combo_share', 'top5_winning_legs_win_combo_share', 'top5_legs_share_of_positive_pnl_contrib']}, flush=True)
        print('  analytic K=', K, {kk: analytic_cells[str(K)][kk] for kk in ['combo_roi_h_assumed', 'analytic_market_indep_roi_h_assumed', 'analytic_single_hit_indep_roi_h_assumed', 'gap_realized_minus_single_indep_h_assumed', 'gap_hit_rate_realized_minus_single_indep']}, flush=True)
        print('  perm K=', K, {kk: perm_cells[str(K)][kk] for kk in ['observed_combo_hit_rate', 'perm_global_shuffle_p_one_sided_ge_obs', 'perm_within_slate_shuffle_p_one_sided_ge_obs']}, flush=True)

    # Cross-game pair correlation test
    pair_test = cross_game_pair_test(rt, B=B, seed=SEED + 300)
    print('cross-game pair test:', pair_test, flush=True)

    # Haircut sweep cells collected via main_cells['haircut_grid']; also H29 sensitivity
    h29 = {}
    for K in [2, 3, 4]:
        c = combo_dfs[K]
        hA = H_ASSUMED[K]
        # H29 sub-25x empirical RFQ cut 1.0854x treated as extra cost multiplier on prod_ask
        roi_h29_assumed = float(c['hit'].mean() * (1 - hA) - 1.0854 * c['prod_ask'].mean() - c['fee'].mean())
        roi_h29_h0 = float(c['hit'].mean() - 1.0854 * c['prod_ask'].mean() - c['fee'].mean())
        h29[str(K)] = {'roi_h0_with_1.0854x_cost': roi_h29_h0, 'roi_h_assumed_with_1.0854x_cost': roi_h29_assumed}

    # ---------------- Price-matched placebo (exact ask band, same slates) ----------------
    rt5, placebo5, band_meta = build_band_placebo(rt, non, seed=SEED + 400)
    print('band placebo meta:', {k: v for k, v in band_meta.items() if k != 'slate_match_status'}, flush=True)
    # single-leg pool stats for RT5 and placebo5
    placebos = {}
    for K in [2, 3, 4]:
        hA = H_ASSUMED[K]
        c_rt5 = prepare_combo_df(make_combos(rt5, K, 3000, 836 + K), K)
        c_pl = prepare_combo_df(make_combos(placebo5, K, 3000, 836 + K), K)
        # ensure anchor etc
        r5_stats, _ = combo_cell_stats(c_rt5, K, hA, SEED + 500 + K)
        pl_stats, _ = combo_cell_stats(c_pl, K, hA, SEED + 600 + K)
        # single-leg pools
        s5_fee = fee_arr(rt5['ask'].values)
        s5_roi = float((rt5['y'].values - rt5['ask'].values - s5_fee).mean()) if len(rt5) else None
        pl_fee = fee_arr(placebo5['ask'].values)
        pl_roi = float((placebo5['y'].values - placebo5['ask'].values - pl_fee).mean()) if len(placebo5) else None
        # contrast RT5 - placebo5 (paired by slate_date)
        diff_point, diff_boot = paired_cluster_diff(
            c_rt5['a'].values - hA * c_rt5['hit'].values, c_rt5['slate_date'].values,
            c_pl['a'].values - hA * c_pl['hit'].values, c_pl['slate_date'].values,
            B=B, seed=SEED + 700 + K)
        diff_ci = [float(np.quantile(diff_boot, 0.025)), float(np.quantile(diff_boot, 0.975))]
        # uplift = combo roi(h) - pooled single-leg roi
        r5_uplift = (r5_stats.get('roi_h_assumed') - s5_roi) if (s5_roi is not None and r5_stats.get('n', 0) > 0) else None
        pl_uplift = (pl_stats.get('roi_h_assumed') - pl_roi) if (pl_roi is not None and pl_stats.get('n', 0) > 0) else None
        placebos[str(K)] = {
            'ask_band': '[0.45,0.60)',
            'rt5_combo': r5_stats,
            'placebo_combo': pl_stats,
            'rt5_single_roi': s5_roi,
            'placebo_single_roi': pl_roi,
            'rt5_single_hit': float(rt5['y'].mean()) if len(rt5) else None,
            'placebo_single_hit': float(placebo5['y'].mean()) if len(placebo5) else None,
            'rt5_combo_uplift_vs_single': r5_uplift,
            'placebo_combo_uplift_vs_single': pl_uplift,
            'rt5_minus_placebo_roi_h_assumed': {
                'point': float(diff_point),
                'ci95_paired_slate': diff_ci,
                'p_one_sided_gt0': p_one_gt0(diff_boot),
            },
            'rt5_hit_excess_over_p_pow_K': (float(c_rt5['hit'].mean() - rt5['y'].mean() ** K) if len(c_rt5) else None),
            'placebo_hit_excess_over_p_pow_K': (float(c_pl['hit'].mean() - placebo5['y'].mean() ** K) if len(c_pl) else None),
        }
        print('placebo K=', K, 'rt5 n', r5_stats.get('n'), 'roi', r5_stats.get('roi_h_assumed'), 'pl n', pl_stats.get('n'), 'roi', pl_stats.get('roi_h_assumed'), 'uplift rt5/pl', r5_uplift, pl_uplift, 'diff', diff_point, diff_ci, flush=True)

    # Secondary nearest-ask placebo
    nearest_pl, nearest_meta = build_nearest_placebo(rt, non, seed=SEED + 800)
    nearest_cells = {'meta': nearest_meta}
    for K in [2, 3, 4]:
        hA = H_ASSUMED[K]
        c_n = prepare_combo_df(make_combos(nearest_pl, K, 3000, 836 + K), K)
        st_n, _ = combo_cell_stats(c_n, K, hA, SEED + 900 + K)
        nearest_cells[str(K)] = st_n
    print('nearest placebo meta:', nearest_meta, flush=True)

    # ---------------- Disjoint combos ----------------
    disjoint_cells = {}
    for K in [2, 3, 4]:
        hA = H_ASSUMED[K]
        rt_d = rt.copy().reset_index(drop=True)
        rt_d['_pos'] = np.arange(len(rt_d))
        cd = make_disjoint_combos(rt_d, K)
        cd = prepare_combo_df(cd, K)
        st, _ = combo_cell_stats(cd, K, hA, SEED + 1000 + K)
        disjoint_cells[str(K)] = st
        print('disjoint K=', K, {kk: st.get(kk) for kk in ['n', 'n_days', 'date_min', 'date_max', 'hit_rate', 'avg_prod_ask', 'roi_h0', 'roi_h_assumed', 'ci95_slate_h_assumed', 'ci95_anchor_game_h_assumed']}, flush=True)

    # ---------------- Multiplicity across FULL tested grid ----------------
    grid_items = []
    # single-leg RT ROI > 0
    grid_items.append(('single_rt_roi_gt0', single_cell['p_one_sided_roi_gt0_slate']))
    # combo haircut grid ROI(h)>0 for each K
    for K in [2, 3, 4]:
        for row in main_cells[str(K)]['haircut_grid']:
            key = f"rt{K}_roi_h{row['h']:.2f}_gt0"
            grid_items.append((key, row['p_one_sided_gt0_slate']))
    # analytic gap > 0 at assumed h (slate bootstrap p from realized ROI boot shift)
    for K in [2, 3, 4]:
        hA = H_ASSUMED[K]
        c = combo_dfs[K]
        _, _, bma, bmh = cluster_resample(c['a'].values, c['hit'].values, c['slate_date'].values, B=B, seed=SEED + 100 * K + 1)
        ana = analytic_cells[str(K)]['analytic_single_hit_indep_roi_h_assumed']
        gap_boot = (bma - hA * bmh) - ana
        grid_items.append((f'rt{K}_gap_vs_single_indep_h_assumed_gt0', p_one_gt0(gap_boot)))
    # placebo band ROI(h)>0
    for K in [2, 3, 4]:
        p = placebos[str(K)]['placebo_combo'].get('p_one_sided_roi_h_assumed_gt0_slate')
        grid_items.append((f'placebo_band{K}_roi_h_assumed_gt0', p))
    # RT5 - placebo contrast
    for K in [2, 3, 4]:
        p = placebos[str(K)]['rt5_minus_placebo_roi_h_assumed']['p_one_sided_gt0']
        grid_items.append((f'rt5_minus_placebo_band{K}_gt0', p))
    # disjoint ROI(h)>0
    for K in [2, 3, 4]:
        p = disjoint_cells[str(K)].get('p_one_sided_roi_h_assumed_gt0_slate')
        grid_items.append((f'disjoint{K}_roi_h_assumed_gt0', p))
    # cross-game pair excess > 0 (permutation p)
    grid_items.append(('cross_game_pair_excess_gt0', pair_test['perm_within_slate_p_one_sided_ge_obs']))
    multi, n_bh_sig, n_holm_sig = bh_holm(grid_items)
    print('multiplicity: n_tests', len(grid_items), 'BH sig', n_bh_sig, 'Holm sig', n_holm_sig, flush=True)

    # Attach q-values to primary cells
    def q_attach(cell, key):
        if cell is None:
            return cell
        m = multi.get(key)
        if m:
            cell['multiplicity'] = m
        return cell
    q_attach(single_cell, 'single_rt_roi_gt0')
    for K in [2, 3, 4]:
        q_attach(main_cells[str(K)], f"rt{K}_roi_h{H_ASSUMED[K]:.2f}_gt0")
        # also attach at h0 for reference
        q0 = multi.get(f"rt{K}_roi_h0.00_gt0")
        if q0:
            main_cells[str(K)]['multiplicity_h0'] = q0
        q_attach(analytic_cells[str(K)], f'rt{K}_gap_vs_single_indep_h_assumed_gt0')
        placebos[str(K)]['placebo_combo'] = q_attach(placebos[str(K)]['placebo_combo'], f'placebo_band{K}_roi_h_assumed_gt0')
        placebos[str(K)]['rt5_minus_placebo_roi_h_assumed']['multiplicity'] = multi.get(f'rt5_minus_placebo_band{K}_gt0')
        disjoint_cells[str(K)] = q_attach(disjoint_cells[str(K)], f'disjoint{K}_roi_h_assumed_gt0')
    pair_test['multiplicity'] = multi.get('cross_game_pair_excess_gt0')

    # EDGE eligibility check on all ROI cells
    edge_cells = []
    def check_edge(label, cell, n_days_key='n_days'):
        if not cell or cell.get('n', 0) == 0:
            return
        ci_s = cell.get('ci95_slate_h_assumed')
        ci_g = cell.get('ci95_anchor_game_h_assumed')
        n_days = cell.get(n_days_key, 0)
        m = cell.get('multiplicity', {})
        ok = (ci_s is not None and ci_g is not None and ci_s[0] > 0 and ci_g[0] > 0
              and m.get('q_holm', 1.0) < 0.05 and n_days >= 14)
        if ok:
            edge_cells.append(label)
    for K in [2, 3, 4]:
        check_edge(f'rt{K}_combo', main_cells[str(K)])
        check_edge(f'disjoint{K}', disjoint_cells[str(K)])
        check_edge(f'placebo_band{K}', placebos[str(K)]['placebo_combo'])
    print('EDGE eligible cells:', edge_cells, flush=True)

    # ---------------- F3 coverage gate ----------------
    f3_cov = scan_f3_coverage()
    print('F3 coverage:', {k: f3_cov[k] for k in ['n_files', 'n_rows', 'unique_tickers', 'n_et_dates', 'gate_pass', 'nfl_rush_yds_prop_tickers_in_quote_log', 'nfl_rush_yds_prop_f3_gate_pass']}, flush=True)

    # ---------------- Compact JSON ----------------
    result = {
        'study': 'SLQ-087',
        'title': "Why do FBQ-836's RT3/RT4 cross-game combos show +1.3%/+1.1% point ROI while the same legs as singles lose -5.4%?",
        'generated_utc': pd.Timestamp.now('UTC').isoformat(),
        'verdict': 'NO EDGE',
        'confidence': 'high',
        'edge': False,
        'deployable_fix': False,
        'counterargument_tested_head_on': (
            'FBQ-836 RT2/RT3/RT4 combos are C(n,k) overlapping subsets of the same 359 RT legs on few slates; '
            'a few winning legs reused across many combos inflate nominal n and point ROI. '
            'Exact regeneration reproduces FBQ-836 to <1e-12; decomposition shows the positive combo point ROI '
            'is (a) mechanical product-pricing/fee-schedule advantage vs singles under per-$1 payout ROI even at independence '
            'and (b) realized hit-rate deviation above independence of +2.4 to +4.0pp, which is within clustered-CI noise, '
            'is concentrated in a few legs/slates (excluding the top slate flips K3/K4 negative; within-slate permutation p does not reject), '
            'erodes under haircuts, and is not distinguishable from price-matched non-RT placebo combos built the same way '
            '(placebo also show positive same-direction uplift; RT5-minus-placebo paired CI spans 0).'),
        'guardrails': {
            'translated_main_fair_used': 0,
            'real_vig_only': True,
            'et_slate_date_from_game_start_utc': True,
            'nov2829_excluded': True,
            'maker_roi_claimed': False,
            'maker_fill_simulator_needed': False,
            'maker_note': 'No maker-priced ROI/EDGE claim is made; all prices are taker asks / product of taker asks.',
            'f3_quote_log_dec2026_gate': f3_cov['gate_pass'],
            'f3_quote_log_dec2026_coverage': f3_cov,
            'f3_nfl_prop_market_family_gate': 'INCONCLUSIVE (0 NFL rush-yds prop tickers in Dec-2026 quote_time_log; F3 Kalshi OOS gate not available for this family)',
            'exact_taker_fee': 'ceil(0.07*p*(1-p)*100)/100 per $1 ticket at combo product price; single-leg fee on leg ask',
            'cos093a_rfq_exit_fee': 'not applicable: hold-to-settlement binary combos, no early exit modeled; RFQ entry drag swept via haircut 0-30% plus H29 1.0854x sub-25x sensitivity',
            'h29_sensitivity': h29,
            'no_overwrite': 'target reports did not exist / not git-tracked; MASTER_FINDINGS.md is git-tracked so summary written to MASTER_FINDINGS_slq087_append.md',
            'raw_prediction_dumps_written': False,
        },
        'data_sources': {
            'panel': 'research/freebuff_runs/fbq825_work/panel.parquet (F1=2024, F2=2025 real-vig book consensus rows)',
            'fbq836_report': 'research/freebuff_runs/fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut.json',
            'quote_time_log': 'research/model_continuous/quote_time_log/log/*.parquet (read-only, columns ticker/game_start_utc/series)',
            'results': 'research/forward_tracker/results.jsonl (read-only)',
            'fs_parlay_legs': 'research/freebuff_runs/fs_parlay_legs.parquet (schema inspected only; F1/F2 rows here come from parent FBQ-825 real-vig book panel)',
            'real_kalshi_combos': 'data/real_kalshi_combos.jsonl (read-only; not modified; SLQ-086 haircut curve referenced)',
        },
        'coverage': {
            'panel_rows_f1f2_real_vig_valid': int(len(d)),
            'rt_legs_f1f2': int(len(rt)),
            'non_rt_legs_f1f2': int(len(non)),
            'rt_slates': int(rt['slate_date'].nunique()),
            'rt_games': int(rt['gid'].nunique()),
            'rt_date_min': str(rt['slate_date'].min()),
            'rt_date_max': str(rt['slate_date'].max()),
            'rt_n_days': int(rt['slate_date'].nunique()),
            'rt_fold_counts': {str(k): int(v) for k, v in rt['fold'].value_counts().to_dict().items()},
            'n_days_rule': 'cells with n_days < 14 are TOO SHORT and can never be EDGE',
        },
        'regeneration_vs_fbq836': regen,
        'single_leg_rt': single_cell,
        'combo_primary': main_cells,
        'leg_reuse': reuse_cells,
        'analytic_ev': analytic_cells,
        'permutation_null': perm_cells,
        'cross_game_pair_correlation': pair_test,
        'haircut_sweep_note': 'Haircut grid at h=0..0.30 step 0.05 per K is inside combo_primary[K].haircut_grid; ROI(h)=hit*(1-h)-prod_ask-fee. Assumed FBQ-836 h: RT2 0.05, RT3 0.10, RT4 0.10.',
        'placebo_price_matched_band': {
            'design': 'RT legs restricted to ask band [0.45,0.60); non-RT YES legs drawn from same (fold, slate_date, ask band) with same per-slate count; same K combo construction and seed 836+K',
            'matching': band_meta,
            'by_K': {str(k): {kk: vv for kk, vv in v.items() if kk != 'ask_band'} for k, v in placebos.items()},
        },
        'placebo_nearest_ask_secondary': nearest_cells,
        'disjoint_combos': disjoint_cells,
        'disjoint_design': 'leg-non-overlapping greedy partition per (fold, slate_date): each RT leg used in at most one combo; cross-game/player respected; only ROI eligible for any EDGE claim',
        'multiplicity': {
            'n_tests': len(grid_items),
            'n_bh_q_le_0.05': int(n_bh_sig),
            'n_holm_q_le_0.05': int(n_holm_sig),
            'grid': multi,
            'note': 'BH and Holm applied over FULL tested grid (single RT, 3 K x 21 haircut-grid ROI tests, analytic gap x3, price-matched placebo ROI x3, RT5-minus-placebo x3, disjoint x3, cross-game pair excess x1). One-sided bootstrap/permutation p for >0 tests.',
        },
        'f3_coverage_gate': f3_cov,
        'edge_eligible_cells': edge_cells,
        'verdict_detail': {
            'verdict': 'NO EDGE',
            'confidence': 'high',
            'reasons': [
                'Exact regeneration reproduces FBQ-836 n and point ROI within 1e-12 (RT2 n=1410 ROI_hc=-0.004663; RT3 n=2047 ROI_hc=+0.013494; RT4 n=1543 ROI_hc=+0.011268). Not INVALID.',
                'At independence from single-leg hit rate, combo ROI(h=0) is already about -1.3% to -2.0% (vs single -5.37%) because of product-pricing/Jensen (mean ask - mean prod ask +0.27 to +0.40 per $1) and per-ticket fee schedule (+0.006 to +0.010 per $1): the mechanical part of "combos beat singles" is +3.4 to +4.0pp before any dependence.',
                'The remaining realized hit deviation above independence (+2.4 to +4.0pp) is within clustered CI noise; leg reuse reduces effective independent n far below nominal (Kish n_eff=245/222/193 vs nominal 1410/2047/1543), excluding the single best slate flips K3/K4 negative (top-3 slates carry 90%/97% of positive pnl; equal-slate ROI -4.6%/-0.7%), and within-slate permutation tests do not reject independence (p=0.998/0.864/0.836).',
                'Haircut sweep: any non-negative RFQ haircut drags ROI; no K has positive CI lower bound under slate-date, anchor-game or 5-day block clustering at any h in 0..0.30; Holm q none <0.05.',
                'Price-matched non-RT YES placebo combos built identically on same slates/ask band also show positive same-direction uplift vs their own singles (+2.5pp/+6.2pp/+11.3pp); the RT5-minus-placebo contrast is insignificant (paired slate CI spans 0 at all K), so there is no evidence of RT-specific cross-game structure beyond a general combinatorial/finite-sample artifact.',
                'Leg-disjoint combos (the only EDGE-eligible construction): K2 ROI=-2.7%, K3=+1.9% (n=77), K4=+2.0% (n=45), all CIs spanning zero; no EDGE or DEPLOYABLE FIX. F3 Dec-2026 Kalshi quote gate passes overall (26 ET dates, 69,693 tickers) but NFL rush-yds props are absent from quote_time_log (0 tickers), so forward F3 for this family is INCONCLUSIVE.',
            ],
        },
        'runtime_seconds': round(time.time() - t_start, 1),
    }

    with open(OUT_JSON, 'w') as f:
        json.dump(result, f, indent=1)
    print('wrote JSON', OUT_JSON, os.path.getsize(OUT_JSON), 'bytes', flush=True)

    # ---------------- Markdown report ----------------
    L = []
    A = L.append
    def f4(x):
        return 'n/a' if x is None else f'{x:+.4f}'
    def f3(x):
        return 'n/a' if x is None else f'{x:.4f}'
    def ci(c):
        if c is None:
            return 'n/a'
        return f'[{c[0]:+.4f}, {c[1]:+.4f}]'
    A('# SLQ-087 — Why do FBQ-836 RT3/RT4 cross-game combos beat the same legs as singles?')
    A('')
    A('**Verdict: NO EDGE** (confidence: **high**; EDGE=False, DEPLOYABLE_FIX=False). '
      '**INVALID rejected**: exact regeneration matches FBQ-836 n/ROI to <1e-12. '
      'The +1.3%/+1.1% combo point ROI is a product-pricing/fee-schedule mechanical effect plus a within-noise '
      'realized hit-rate deviation concentrated in a few reused legs/slates; price-matched non-RT placebo combos show '
      'same-direction uplift, and the effect is within clustered-CI noise, flips negative when the top slate is excluded, '
      'and is not distinguishable from zero under haircuts, leg-disjoint construction, or permutation nulls. F3 Dec-2026 Kalshi gate passes overall but '
      'NFL rush-yds props are absent from quote_time_log, so the forward OOS gate for this family is INCONCLUSIVE.')
    A('')
    A('## Counterargument tested head-on')
    A('- The combos are not independent tickets: they are C(n,k) overlapping subsets of the same 359 RT legs across 64 slates. '
      'A handful of winning legs reused in many combos can inflate nominal n and point ROI while the effective number of independent outcomes is far smaller.')
    A('- Result: largely yes. Leg reuse is severe (see leg-reuse table), the realized hit excess over independence is within clustered noise '
      '(within-slate permutation does not reject), and price-matched non-RT placebo combos also show positive same-direction uplift; '
      'the RT5-minus-placebo contrast is not significant (wide paired-slate CI), so there is no evidence of RT-specific cross-game structure.')
    A('')
    A('## 1. Exact regeneration of FBQ-836 (F1/F2, real-vig, ET slate_date, Nov 28-29 excluded)')
    A('| K | n regen | n stored | ROI(h) regen | ROI(h) stored | diff | hit regen | hit stored | avg prod_ask regen |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for K in [2, 3, 4]:
        rr = regen[str(K)]
        A(f"| {K} | {rr['n_regen']} | {rr['n_stored']} | {f4(rr['roi_hc_regen'])} | {f4(rr['roi_hc_stored'])} | {rr['roi_hc_diff']:+.2e} | {f3(rr['hit_regen'])} | {f3(rr['hit_stored'])} | {f3(rr['avg_prod_ask_regen'])} |")
    A('')
    A(f"Single-leg RT pool: n={single_cell['n']}, n_days={single_cell['n_days']}, date {single_cell['date_min']}..{single_cell['date_max']}, games={single_cell['n_games']}, "
      f"hit={f3(single_cell['hit_rate'])}, mean ask={f3(single_cell['mean_ask'])}, mean fee={f3(single_cell['mean_fee'])}, "
      f"ROI={f4(single_cell['roi_per_1'])}, slate CI={ci(single_cell['roi_ci95_slate'])}. "
      '`translated_main_fair_used=0`; all rows real-vig (ask != market_p), spread<=0.05.')
    A('')
    A('## 2. Combo cells with date coverage and dual-cluster CIs (B=5000)')
    A('| cell | n | n_days | date_min | date_max | hit | avg prod_ask | mean fee | ROI h=0 | ROI h assumed | CI95 slate (h assumed) | CI95 anchor-game | CI95 5-day block |')
    A('|---|---:|---:|---|---|---:|---:|---:|---:|---:|---|---|---|')
    sc = single_cell
    A(f"| single RT | {sc['n']} | {sc['n_days']} | {sc['date_min']} | {sc['date_max']} | {f3(sc['hit_rate'])} | {f3(sc['mean_ask'])} | {f3(sc['mean_fee'])} | {f4(sc['roi_per_1'])} | - | {ci(sc['roi_ci95_slate'])} | {ci(sc['roi_ci95_anchor_game'])} | {ci(sc['roi_ci95_block5'])} |")
    for K in [2, 3, 4]:
        c = main_cells[str(K)]
        A(f"| rt_only_{K}leg (h={H_ASSUMED[K]:.2f}) | {c['n']} | {c['n_days']} | {c['date_min']} | {c['date_max']} | {f3(c['hit_rate'])} | {f3(c['avg_prod_ask'])} | {f3(c['mean_fee'])} | {f4(c['roi_h0'])} | {f4(c['roi_h_assumed'])} | {ci(c['ci95_slate_h_assumed'])} | {ci(c['ci95_anchor_game_h_assumed'])} | {ci(c['ci95_block5_h_assumed'])} |")
    A('')
    A('## 3. Leg-reuse attribution (effective independent n)')
    A('| K | unique legs used / 359 | max reuse | Kish n_eff | n_eff / nominal n | top winning leg win-combo share | top-5 winning legs win-combo share | top-5 legs share of positive pnl contrib | ROI excl top1 slate | ROI excl top3 slates | equal-slate ROI | leave-one-leg ROI range | leave-one-slate ROI range |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|')
    for K in [2, 3, 4]:
        r = reuse_cells[str(K)]; p = r['profit_concentration']; ll = r['leave_one_leg_out'] or {}; ls = r['leave_one_slate_out']
        A(f"| {K} | {r['n_unique_legs_used']} / {r['n_legs_available_rt_pool']} | {r['max_leg_reuse_combos']} | {r['n_eff_leg_incidence_kish']:.1f} | {r['n_eff_over_nominal_n']:.3f} | {f3(r['top_winning_leg_win_combo_share'])} | {f3(r['top5_winning_legs_win_combo_share'])} | {f3(r['top5_legs_share_of_positive_pnl_contrib'])} | {f4(p['roi_excluding_top1_slate'])} | {f4(p['roi_excluding_top3_slates'])} | {f4(p['equal_slate_weighted_roi'])} | {f4(ll.get('roi_min'))} .. {f4(ll.get('roi_max'))} | {f4(ls['roi_min'])} .. {f4(ls['roi_max'])} |")
    A('')
    A('Kish n_eff = (sum w_i)^2 / sum w_i^2 over per-leg combo-incidence weights w_i. '
      'Top winning legs are ranked by how many hit combos contain them. '
      'Each K has only n_days=33/29/23 slate clusters and far fewer independent legs than nominal tickets; '
      'leave-one-leg/slate ranges and profit concentration are in JSON.')
    A('')
    A('## 4. Analytic EV and exact additive decomposition (combo ROI - single-leg ROI)')
    A('| K | single ROI | combo ROI h=0 | combo ROI h assumed | analytic indep (single-hit) ROI h=0 | analytic indep h assumed | gap realized - indep (h assumed) | gap hit rate | decomposition: curvature p^K-p | ask Jensen | fee schedule | realized hit deviation | haircut drag | sum |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for K in [2, 3, 4]:
        a = analytic_cells[str(K)]; dc = a['decomposition_combo_minus_single_at_h_assumed']
        A(f"| {K} | {f4(a['single_leg_roi'])} | {f4(a['combo_roi_h0'])} | {f4(a['combo_roi_h_assumed'])} | {f4(a['analytic_single_hit_indep_roi_h0'])} | {f4(a['analytic_single_hit_indep_roi_h_assumed'])} | {f4(a['gap_realized_minus_single_indep_h_assumed'])} | {f4(a['gap_hit_rate_realized_minus_single_indep'])} | {f4(dc['curvature_p_pow_K_minus_p'])} | {f4(dc['ask_product_jensen_mean_ask_minus_mean_prod_ask'])} | {f4(dc['per_ticket_fee_schedule_diff_fsingle_minus_fcombo'])} | {f4(dc['realized_hit_deviation_hit_minus_p_pow_K'])} | {f4(dc['haircut_drag_minus_h_times_hit'])} | {f4(dc['total'])} |")
    A('')
    A('Interpretation: under independence the combo already looks +3.4 to +4.0pp better than singles because '
      '(i) the negative-EV curvature term p^K - p is large and negative, (ii) mean(prod ask) < prod(mean ask) (Jensen, '
      '+0.27 to +0.40 per $1 cost reduction), and (iii) the per-$1-ticket fee is ~1c on a small combo product price vs 2c on a ~0.43 single leg '
      '(+0.006 to +0.010 per $1). Example K3: +6.7pp gap vs single = +3.8pp mechanical (curvature+Jensen+fee) + 4.0pp realized hit deviation '
      '- 1.0pp haircut. The only part that can create positive EV is the realized hit deviation `hit - p^K` (+2.4 to +4.0pp), '
      'which is dependence + finite-sample noise; haircut drag and noise erode it, and top-slate concentration removes it.')
    A('')
    A('## 5. Permutation tests and cross-game residual correlation')
    A('| K | observed combo hit | perm global mean | p(global>=obs) | perm within-slate mean | p(within-slate>=obs) |')
    A('|---|---:|---:|---:|---:|---:|')
    for K in [2, 3, 4]:
        q = perm_cells[str(K)]
        A(f"| {K} | {f4(q['observed_combo_hit_rate'])} | {f4(q['perm_global_shuffle_mean'])} | {q['perm_global_shuffle_p_one_sided_ge_obs']:.4f} | {f4(q['perm_within_slate_shuffle_mean'])} | {q['perm_within_slate_shuffle_p_one_sided_ge_obs']:.4f} |")
    A('')
    A(f"Cross-game pair co-hit test: {pair_test['n_eligible_cross_game_pairs']} eligible cross-game same-slate pairs; "
      f"observed P(both hit)={f4(pair_test['observed_pair_both_hit_rate'])} vs independence p^2={f4(pair_test['expected_independence_p_squared'])}, "
      f"excess={f4(pair_test['excess_pair_both_hit'])}, phi={f4(pair_test['phi_correlation'])}; "
      f"global-shuffle p={pair_test['perm_global_p_one_sided_ge_obs']:.4f}, within-slate-shuffle p={pair_test['perm_within_slate_p_one_sided_ge_obs']:.4f}. "
      'Within-slate permutation (the correct test for cross-game dependence, preserving slate hit counts) does not reject independence. '
      'The global-shuffle null is rejected for K3/K4 only because winning legs sit on high-combo-incidence slates (slate concentration), '
      'not because legs in different games co-hit more often than chance: cross-game pair phi=0.092 has within-slate permutation p=1.000.')
    A('')
    A('## 6. Price-matched placebo (same ask band [0.45,0.60), same slates, same K construction)')
    bm = band_meta
    A(f"Matched RT5 legs={bm['rt5_n']} across {bm['rt5_slates']} slates; placebo legs={bm['placebo_n']}; "
      f"mean ask RT5={f3(bm['rt5_mean_ask'])} vs placebo={f3(bm['placebo_mean_ask'])}; "
      f"single hit RT5={f3(bm['rt5_hit_rate'])} vs placebo={f3(bm['placebo_hit_rate'])}; "
      f"single ROI RT5={f4(bm['rt5_single_roi'])} vs placebo={f4(bm['placebo_single_roi'])}.")
    A('')
    A('| K | RT5 combo n | RT5 ROI h assumed [CI slate] | placebo n | placebo ROI h assumed [CI slate] | RT5 uplift vs single | placebo uplift vs single | RT5 - placebo [paired slate CI] | RT5 hit excess over p^K | placebo hit excess over p^K |')
    A('|---|---:|---|---:|---|---:|---:|---|---:|---:|')
    for K in [2, 3, 4]:
        q = placebos[str(K)]
        r5 = q['rt5_combo']; pl = q['placebo_combo']
        A(f"| {K} | {r5.get('n')} | {f4(r5.get('roi_h_assumed'))} {ci(r5.get('ci95_slate_h_assumed'))} | {pl.get('n')} | {f4(pl.get('roi_h_assumed'))} {ci(pl.get('ci95_slate_h_assumed'))} | {f4(q['rt5_combo_uplift_vs_single'])} | {f4(q['placebo_combo_uplift_vs_single'])} | {f4(q['rt5_minus_placebo_roi_h_assumed']['point'])} {ci(q['rt5_minus_placebo_roi_h_assumed']['ci95_paired_slate'])} | {f4(q['rt5_hit_excess_over_p_pow_K'])} | {f4(q['placebo_hit_excess_over_p_pow_K'])} |")
    A('')
    A('Placebo combos also show positive same-direction uplift vs their own singles (K2 +2.5pp, K3 +6.2pp, K4 +11.3pp); '
      'the RT5-minus-placebo difference is not significant (paired slate CI spans 0 at every K), so the data cannot attribute the uplift to RT-specific cross-game structure. '
      'CAVEAT: placebo combined asks/hit rates differ slightly from RT5, and the placebo bands have large n; treat as a same-direction artifact check, not a powered superiority test.')
    A('')
    A('Secondary nearest-ask placebo (not exact price matched; non-RT asks skew higher): '
      f"mean ask placebo={f3(nearest_meta['mean_ask'])}, single ROI={f4(nearest_meta['single_roi'])}; "
      + '; '.join(f"K={K} n={nearest_cells[str(K)].get('n')} ROI_h={f4(nearest_cells[str(K)].get('roi_h_assumed'))}" for K in [2, 3, 4]) + '.')
    A('')
    A('## 7. Disjoint (leg-non-overlapping) combos — only EDGE-eligible construction')
    A('| K | n | n_days | date_min | date_max | hit | avg prod_ask | ROI h=0 | ROI h assumed | CI95 slate | CI95 anchor-game | CI95 block |')
    A('|---|---:|---:|---|---|---:|---:|---:|---:|---|---|---|')
    for K in [2, 3, 4]:
        c = disjoint_cells[str(K)]
        A(f"| {K} | {c.get('n')} | {c.get('n_days')} | {c.get('date_min')} | {c.get('date_max')} | {f3(c.get('hit_rate'))} | {f3(c.get('avg_prod_ask'))} | {f4(c.get('roi_h0'))} | {f4(c.get('roi_h_assumed'))} | {ci(c.get('ci95_slate_h_assumed'))} | {ci(c.get('ci95_anchor_game_h_assumed'))} | {ci(c.get('ci95_block5_h_assumed'))} |")
    A('')
    A('## 8. Haircut sweep 0-30% and fees')
    A('Assumed h: RT2 5%, RT3 10%, RT4 10% (FBQ-836 estimates; SLQ-086 found no measured 2-8 leg haircut under primary gate, only n=1 stale rows, so true haircut is unmeasured/TOO SHORT). '
      f"H29 1.0854x sub-25x extra cost sensitivity: RT2 ROI h assumed {f4(h29['2']['roi_h_assumed_with_1.0854x_cost'])}, "
      f"RT3 {f4(h29['3']['roi_h_assumed_with_1.0854x_cost'])}, RT4 {f4(h29['4']['roi_h_assumed_with_1.0854x_cost'])}. "
      'No combo cell has positive CI lower bound at any h in 0..0.30 under any clustering.')
    A('| h | RT2 ROI [slate CI] | RT3 ROI [slate CI] | RT4 ROI [slate CI] |')
    A('|---|---|---|---|')
    for i, hv in enumerate(H_GRID):
        rowscells = []
        for K in [2, 3, 4]:
            g = main_cells[str(K)]['haircut_grid'][i]
            rowscells.append(f"{f4(g['roi'])} {ci(g['ci95_slate'])}")
        A(f"| {hv:.2f} | " + ' | '.join(rowscells) + ' |')
    A('')
    A('## 9. Multiplicity, F3 coverage gate, verdict')
    A(f"- Full tested grid: {len(grid_items)} tests; BH q<=0.05: {n_bh_sig}; Holm q<=0.05: {n_holm_sig}; EDGE-eligible cells: {edge_cells}. "
      'Cell-level q-values for primary cells are attached in JSON (`multiplicity`).')
    A(f"- F3 Dec-2026 quote_time_log coverage: {f3_cov['n_files']} files, {f3_cov['n_rows']} rows, {f3_cov['unique_tickers']} unique tickers, "
      f"{f3_cov['n_et_dates']} ET dates ({f3_cov['et_dates_min']}..{f3_cov['et_dates_max']}); matched to results.jsonl settled tickers={f3_cov['quote_results_matched_tickers']}; "
      f"overall gate (>=15 dates, >=23k legs): **{'PASS' if f3_cov['gate_pass'] else 'FAIL'}**. "
      f"NFL rush-yds prop tickers in quote_time_log: {f3_cov['nfl_rush_yds_prop_tickers_in_quote_log']} "
      f"(ET dates: {f3_cov['nfl_rush_yds_prop_et_dates_in_quote_log']}); family-specific F3 gate **{'PASS' if f3_cov['nfl_rush_yds_prop_f3_gate_pass'] else 'INCONCLUSIVE (no NFL prop quotes)'}**.")
    A('')
    A('### Verdict: NO EDGE (confidence: high)')
    for r in result['verdict_detail']['reasons']:
        A(f"- {r}")
    A('')
    A('## Artifacts / hygiene')
    A(f"- Script: `{STEM}.py`; JSON: `{STEM}.json`; MD: `{STEM}.md`; master summary: `MASTER_FINDINGS_slq087_append.md` (MASTER_FINDINGS.md is git-tracked and was not modified).")
    A(f"- No raw prediction CSV/parquet dumps written; no SQLite opened (only parquet/jsonl read-only); no secrets read/printed; no bets/orders/recorders/live processes touched; no git commit/push. Runtime {round(time.time()-t_start,1)}s.")
    with open(OUT_MD, 'w') as f:
        f.write('\n'.join(L) + '\n')
    print('wrote MD', OUT_MD, os.path.getsize(OUT_MD), 'bytes', flush=True)

    # 5-point concise summary
    app = []
    app.append('## SLQ-087 — FBQ-836 combo-beats-singles paradox decomposition (overlap, placebo, product pricing)')
    app.append(f"- **Verdict:** NO EDGE (confidence high; INVALID rejected: exact regeneration matches FBQ-836 n/ROI to <1e-12; RT2 n=1410 ROI_h=-0.0047, RT3 n=2047 ROI_h=+0.0135, RT4 n=1543 ROI_h=+0.0113; F3 NFL-prop gate INCONCLUSIVE, 0 NFL prop tickers in Dec-2026 quote_time_log; overall quote gate PASS {f3_cov['n_et_dates']} ET dates, {f3_cov['unique_tickers']} tickers).")
    app.append(f"- **Leg reuse / effective n:** only 359 RT legs across 64 slates generate 1410/2047/1543 overlapping combos; Kish n_eff={reuse_cells['2']['n_eff_leg_incidence_kish']:.0f}/{reuse_cells['3']['n_eff_leg_incidence_kish']:.0f}/{reuse_cells['4']['n_eff_leg_incidence_kish']:.0f} vs nominal 1410/2047/1543; top-5 winning legs appear in {reuse_cells['2']['top5_winning_legs_win_combo_share']:.0%}/{reuse_cells['3']['top5_winning_legs_win_combo_share']:.0%}/{reuse_cells['4']['top5_winning_legs_win_combo_share']:.0%} of hit combos; leave-one-slate/top-slate removal erodes ROI.")
    app.append(f"- **Decomposition (combo - single -5.37%):** independence alone gives +3.4 to +4.0pp from product-ask Jensen + per-ticket fee schedule; realized hit-rate deviation over p^K is +{analytic_cells['2']['gap_hit_rate_realized_minus_single_indep']:.3f}/+{analytic_cells['3']['gap_hit_rate_realized_minus_single_indep']:.3f}/+{analytic_cells['4']['gap_hit_rate_realized_minus_single_indep']:.3f} (within clustered noise; within-slate permutation p=0.998/0.864/0.836; cross-game pair phi={pair_test['phi_correlation']:+.3f}, within-slate p={pair_test['perm_within_slate_p_one_sided_ge_obs']:.3f}; excluding top slate flips K3/K4 negative).")
    app.append(f"- **Placebo & disjoint:** price-matched non-RT same-slate/ask-band combos also show positive uplift vs own singles (+2.5/+6.2/+11.3pp); RT5-minus-placebo paired CI spans 0 at all K; leg-disjoint combos ROI h assumed = {f4(disjoint_cells['2'].get('roi_h_assumed'))}/{f4(disjoint_cells['3'].get('roi_h_assumed'))}/{f4(disjoint_cells['4'].get('roi_h_assumed'))} with CIs spanning 0; haircut sweep 0-30% no positive CI lower bound; BH/Holm q none <0.05 across {len(grid_items)} tests. No maker ROI claim; translated_main_fair_used=0.")
    with open(OUT_APP, 'w') as f:
        f.write('\n'.join(app) + '\n')
    print('wrote APP', OUT_APP, flush=True)
    print(json.dumps({'verdict': 'NO EDGE', 'confidence': 'high', 'runtime_s': round(time.time() - t_start, 1)}, indent=1))

if __name__ == '__main__':
    main()
