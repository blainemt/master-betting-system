#!/usr/bin/env python3
"""AFL-6 worker: ticket structure, same-player / cross-ticket exposure caps, pregame gate,
RFQ-aware multi-leg economics, $1 rollover vs multi-ticket allocation.
Research/paper only. Hard cutoff: every row must have date <= 2026-12-26."""
import argparse, json, math, os, re, time, traceback, warnings
from pathlib import Path
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
MAXD = '2026-12-26'
FEE = 0.07
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
BANDS = [0, 50, 100, 250, 500, 1000, 1e12]

def find(name):
    hits = sorted(IN.rglob(name))
    if not hits:
        raise FileNotFoundError(name)
    return hits[0]

def fee(p):
    p = np.asarray(p, float)
    return FEE * p * (1 - p)

def roi_net(hit, ask):
    cost = ask + fee(ask)
    return (hit - cost) / cost

def team_codes_from_game(g):
    s = re.sub(r'^\d\d[A-Z]{3}\d\d', '', g or '')
    return re.sub(r'^\d{4}', '', s)

def cluster_mean_t(x, clusters):
    x = np.asarray(x, float); c = np.asarray(clusters)
    ok = np.isfinite(x)
    x = x[ok]; c = c[ok]
    n = len(x)
    base = {'n': int(n), 'mean': float(np.mean(x)) if n else None, 't': None, 'se': None, 'p': None,
            'clusters': int(len(set(c.tolist()))) if n else 0}
    if n < 3: return base
    m = x.mean()
    s = pd.DataFrame({'r': x - m, 'c': c}).groupby('c').r.sum().values
    G = len(s)
    if G < 2: return base
    var = (s ** 2).sum() * G / (G - 1) / n ** 2
    se = math.sqrt(var) if var > 0 else 0.0
    if se <= 1e-12 or np.std(x) <= 1e-12:
        base.update({'degenerate': True}); return base
    t = m / se
    from scipy import stats
    p = 2 * stats.t.sf(abs(t), df=G - 1)
    base.update({'t': float(t), 'se': float(se), 'p': float(p), 'clusters': int(G)})
    return base

def _truthy(v):
    if v is None: return False
    if isinstance(v, float) and np.isnan(v): return False
    return bool(v)

def load():
    T = pd.read_parquet(find('ticket_legs.parquet'))
    assert T.game_date.notna().all() and str(T.game_date.max()) <= MAXD, 'cutoff violation ticket_legs'
    sd = T.slate_date_ticket.dropna().astype(str)
    assert len(sd) == 0 or sd.max() <= MAXD, 'cutoff violation slate_date_ticket'
    T = T[T.sport.isin(CORE)].copy()
    T = T[T.outcome.isin(['hit', 'miss'])].copy()
    T['hit'] = (T.outcome == 'hit').astype(int)
    T['ask'] = pd.to_numeric(T.ask, errors='coerce')
    T = T[T.ask.notna() & (T.ask > 0) & (T.ask <= 1)].copy()
    T['game_key'] = T.sport + ':' + T.game.fillna('')
    T['leg_key'] = T.market_ticker + '|' + T.side
    def leg_team(r):
        ts = team_codes_from_game(r.game)
        if r.is_prop and isinstance(r.pcode, str):
            for L in (3, 2, 4):
                if ts.startswith(r.pcode[:L]) or ts.endswith(r.pcode[:L]):
                    return r.sport + ':' + r.pcode[:L]
            return r.sport + ':' + r.pcode[:3]
        if isinstance(r.team, str) and r.team: return r.sport + ':' + r.team
        return None
    T['leg_team'] = T.apply(leg_team, axis=1)
    T['player_key'] = np.where(T.is_prop & T.pcode.notna(), T.sport + ':' + T.pcode.fillna(''), None)
    pg = T.placed_in_game.map(_truthy)
    T['in_game'] = (T.timing == 'in_game') | pg | T.leg_live_placement.map(_truthy) | T.ticket_live_ingame_flag.map(_truthy)
    T['timing_known'] = T.timing != 'unknown'
    T['nba_prot_yes'] = (T.sport == 'NBA') & T.prot.map(_truthy) & (T.side == 'yes')
    T['nba_pts_yes'] = (T.sport == 'NBA') & T.base_series.fillna('').str.startswith('KXNBAPTS') & (T.side == 'yes')
    T['roi'] = roi_net(T.hit.values, T.ask.values)
    T['brier'] = (T.hit - T.ask) ** 2
    T['slate'] = T.groupby('combo').game_date.transform('min')
    assert str(T.game_date.max()) <= MAXD
    return T

def rfq_table():
    m = pd.read_parquet(find('rfq_mult_rows.parquet'))
    m = m[m.slate_date.astype(str) <= MAXD].copy()
    r = m.filled_allin_mult / m.posted_mult
    ok = np.isfinite(r) & (r > 0)
    m = m[ok].copy()
    m['ratio'] = r[ok].values
    m['band'] = np.digitize(m.posted_mult.values, BANDS[1:-1], right=True)
    return m

BLAB = ['<50x', '50-100x', '100-250x', '250-500x', '500-1000x', '1000x+']

class Haircut:
    def __init__(self, m, ratios=None):
        rr = m.ratio.values if ratios is None else np.asarray(ratios, float)
        self.overall = float(np.median(rr))
        self.med = {}
        b = m.band.values
        for i in range(6):
            s = rr[b == i]
            self.med[i] = float(np.median(s)) if len(s) else self.overall
    def __call__(self, mult):
        mult = np.asarray(mult, float)
        idx = np.digitize(mult, BANDS[1:-1], right=True)
        flat = idx.ravel()
        out = np.array([self.med[int(i)] for i in flat]).reshape(mult.shape)
        return out

def haircut_info(m):
    h = Haircut(m)
    return {'n': int(len(m)), 'overall_median_ratio': h.overall, 'bands': BLAB,
            'median_ratio_by_band': {BLAB[i]: h.med[i] for i in range(6)},
            'n_by_band': {BLAB[i]: int((m.band == i).sum()) for i in range(6)},
            'max_slate_date': str(m.slate_date.max())}

def boot_haircuts(m, B=300, seed=7):
    rng = np.random.default_rng(seed)
    out = []
    groups = [np.where(m.band.values == i)[0] for i in range(6)]
    rr = m.ratio.values
    for b in range(B):
        new = rr.copy()
        for g in groups:
            if len(g):
                new[g] = rr[rng.choice(g, len(g), replace=True)]
        out.append(Haircut(m, new))
    return out

def anchor_game(g):
    return g.game_key.value_counts().index[0]

def ticket_groups(T):
    return {c: g.drop_duplicates('leg_key').sort_values('leg_idx') for c, g in T.groupby('combo')}

def summarize_tickets(R, hc, boots=None):
    if R is None or len(R) == 0:
        return {'tickets': 0}
    R = R[np.isfinite(R.mult) & (R.mult > 0)].copy()
    if len(R) == 0:
        return {'tickets': 0}
    h = hc(R.mult.values)
    won = R.won.astype(float).values
    mv = R.mult.values
    posted_ret = won * mv - 1
    fill_ret = won * mv * h - 1
    q = 1.0 / (mv * h)
    # fee sensitivity A: fee deducted from payout, fee = 0.07*q*(1-q) per $1 payout
    fill_fee_ret = won * (mv * h - fee(q)) - 1
    # fee sensitivity B: fee charged on cost
    cost_fee = 1 + fee(q) / q
    fill_costfee_ret = won * mv * h / cost_fee - 1
    s = {'tickets': int(len(R)), 'dates': int(R.date.nunique()), 'games_anchor': int(R.anchor.nunique()),
         'mean_legs': float(R.n_legs.mean()), 'win_rate': float(won.mean()), 'indep_implied': float(R.indep.mean()),
         'ratio_realized_to_indep': float(won.mean() / R.indep.mean()) if R.indep.mean() > 0 else None,
         'median_mult': float(np.median(mv)), 'mean_mult': float(mv.mean()), 'mean_haircut': float(np.mean(h)),
         'ev_posted': float(posted_ret.mean()), 'ev_after_rfq': float(fill_ret.mean()),
         'ev_after_rfq_plus_payout_fee': float(fill_fee_ret.mean()), 'ev_after_rfq_plus_cost_fee': float(fill_costfee_ret.mean())}
    e1 = cluster_mean_t(won - R.indep.values, R.date.values)
    e2 = cluster_mean_t(won - R.indep.values, R.anchor.values)
    s['realized_minus_indep'] = e1['mean']; s['calib_t_date'] = e1['t']; s['calib_p_date'] = e1['p']
    s['calib_t_game'] = e2['t']; s['calib_p_game'] = e2['p']
    f1 = cluster_mean_t(fill_ret, R.date.values); f2 = cluster_mean_t(fill_ret, R.anchor.values)
    s['ev_rfq_t_date'] = f1['t']; s['ev_rfq_p_date'] = f1['p']; s['ev_rfq_t_game'] = f2['t']; s['ev_rfq_p_game'] = f2['p']
    s['ev_rfq_degenerate'] = bool(f1.get('degenerate') or f2.get('degenerate'))
    pay = won * mv * h
    s['wins'] = int(won.sum())
    s['top_payout_share'] = float(pay.max() / pay.sum()) if pay.sum() > 0 else None
    if len(pay) > 1 and pay.sum() > 0:
        s['ev_after_rfq_ex_top_payout'] = float((pay.sum() - pay.max()) / (len(pay) - 1) - 1)
    s['payout_fill_median'] = float(np.median(pay))
    denom = float(np.mean(won * mv))
    s['breakeven_flat_fill_ratio'] = float(1.0 / denom) if denom > 0 else None
    dh = float(np.mean(won * mv * h))
    s['breakeven_scale_on_curve'] = float(1.0 / dh) if dh > 0 else None
    if boots is not None:
        evs = np.array([float(np.mean(won * mv * bh(mv)) - 1) for bh in boots])
        s['boot_ev_rfq_p05'] = float(np.quantile(evs, 0.05)); s['boot_ev_rfq_p50'] = float(np.quantile(evs, 0.5))
        s['boot_ev_rfq_p95'] = float(np.quantile(evs, 0.95)); s['boot_share_positive'] = float((evs > 0).mean())
    return s

# ======================= TRACK 1 =======================
def apply_player_cap(g, mode):
    if mode == 'uncapped':
        return g
    is_p = g.player_key.notna().values
    if mode == 'max1_first':
        seen = set(); keep = []
        for p, ip in zip(g.player_key.tolist(), is_p):
            if ip and p in seen:
                keep.append(False); continue
            if ip: seen.add(p)
            keep.append(True)
        return g[np.array(keep, bool)]
    if mode in ('max1_highest_ask', 'max1_lowest_ask'):
        asc = mode == 'max1_lowest_ask'
        gp = g[is_p].sort_values(['ask', 'leg_idx'], ascending=[asc, True]).drop_duplicates('player_key')
        return pd.concat([gp, g[~is_p]]).sort_values('leg_idx')
    raise ValueError(mode)

def eval_ticket_set(groups, mode=None, transform=None):
    rows = []
    for combo, g in groups.items():
        k = apply_player_cap(g, mode) if mode else (transform(g) if transform else g)
        if len(k) < 2 or k.ask.isna().any():
            continue
        imp = float(np.prod(k.ask.values))
        rows.append({'combo': combo, 'date': g.slate.iloc[0], 'anchor': anchor_game(k), 'n_legs': len(k), 'n_orig': len(g),
                     'won': bool(k.hit.sum() == len(k)), 'indep': imp, 'mult': 1 / imp if imp > 0 else np.nan,
                     'n_bust': int(len(k) - k.hit.sum()), 'sports': ','.join(sorted(set(k.sport))),
                     'any_in_game': bool(k.in_game.any())})
    return pd.DataFrame(rows)

def paired_delta(Ra, Rb, col):
    if len(Ra) == 0 or len(Rb) == 0:
        return {'n': 0}
    M = Ra[['combo', 'date', 'anchor', col]].merge(Rb[['combo', col]], on='combo', suffixes=('_a', '_b'))
    if len(M) < 3:
        return {'n': int(len(M))}
    d = M[col + '_b'].astype(float).values - M[col + '_a'].astype(float).values
    t1 = cluster_mean_t(d, M.date.values); t2 = cluster_mean_t(d, M.anchor.values)
    return {'n': int(len(M)), 'dates': int(M.date.nunique()), 'games': int(M.anchor.nunique()),
            'delta': float(np.mean(d)), 't_date': t1['t'], 'p_date': t1['p'], 't_game': t2['t'], 'p_game': t2['p'],
            'degenerate': bool(t1.get('degenerate') or t2.get('degenerate'))}

def add_ev(R, hc):
    if len(R) == 0: return R
    R = R.copy()
    R['ev'] = R.won.astype(float) * R.mult * hc(R.mult.values) - 1
    R['w'] = R.won.astype(float)
    return R

PMODES = ['uncapped', 'max1_first', 'max1_highest_ask', 'max1_lowest_ask']

def track1_player(T, hc, boots):
    G = ticket_groups(T)
    res = {'modes': {}, 'note': 'Counterfactual ticket = real ticket legs after dropping same-player repeats; priced at product of leg asks (independence posted price) times empirical RFQ fill ratio band. Tickets left with <2 legs dropped.'}
    Rs = {mode: eval_ticket_set(G, mode=mode) for mode in PMODES}
    for mode in PMODES:
        R = Rs[mode]
        s = summarize_tickets(R, hc, boots)
        if len(R):
            s['legs_retained_share'] = float(R.n_legs.sum() / R.n_orig.sum())
            s['tickets_changed'] = int((R.n_legs < R.n_orig).sum())
        res['modes'][mode] = s
    base = add_ev(Rs['uncapped'], hc)
    res['paired_vs_uncapped'] = {}
    for mode in PMODES[1:]:
        R = add_ev(Rs[mode], hc)
        res['paired_vs_uncapped'][mode] = {'ev_after_rfq': paired_delta(base, R, 'ev'), 'win': paired_delta(base, R, 'w')}
    rep = set()
    for combo, g in G.items():
        pc = g.player_key.dropna().value_counts()
        if len(pc) and pc.max() > 1:
            rep.add(combo)
    res['tickets_with_same_player_repeat'] = len(rep)
    res['repeat_tickets_only'] = {mode: summarize_tickets(Rs[mode][Rs[mode].combo.isin(rep)] if len(Rs[mode]) else Rs[mode], hc) for mode in PMODES}
    bys = {}
    for mode in ['uncapped', 'max1_highest_ask', 'max1_first']:
        R = Rs[mode].copy()
        if len(R) == 0: continue
        R['dom'] = [sorted(set(x.split(',')), key=lambda z: (-x.split(',').count(z), z))[0] for x in R.sports]
        bys[mode] = {d: summarize_tickets(g, hc) for d, g in R.groupby('dom')}
    res['by_dominant_sport'] = bys
    dates = sorted(Rs['uncapped'].date.unique())
    wf = []; chosen_rows = []
    for i, d in enumerate(dates):
        if i < 8: continue
        best, bestv = None, -1e18
        for mode in PMODES:
            P = Rs[mode][Rs[mode].date < d]
            if len(P) < 20: continue
            v = float(np.mean(P.won.astype(float) * P.mult * hc(P.mult.values) - 1))
            if v > bestv: best, bestv = mode, v
        if best is None: continue
        cur = Rs[best][Rs[best].date == d]
        for _, r in cur.iterrows():
            chosen_rows.append({'date': d, 'chosen': best, 'combo': r.combo, 'won': r.won, 'mult': r.mult, 'indep': r.indep, 'anchor': r.anchor, 'n_legs': r.n_legs})
        wf.append({'date': d, 'chosen': best, 'prior_ev': bestv, 'n_tickets': int(len(cur))})
    C = pd.DataFrame(chosen_rows)
    wd = [w['date'] for w in wf]
    res['walk_forward_selection'] = {'choices': wf, 'oos': summarize_tickets(C, hc) if len(C) else {'tickets': 0},
                                     'oos_uncapped': summarize_tickets(Rs['uncapped'][Rs['uncapped'].date.isin(wd)], hc),
                                     'choice_counts': pd.Series([w['chosen'] for w in wf]).value_counts().to_dict() if wf else {}}
    return res, Rs

def reuse_portfolio(T, hc, order='combo', caps=(1, 2, 3, 5, 999), drop_mode='ticket'):
    G = ticket_groups(T)
    info = []
    for combo, g in G.items():
        if len(g) < 2: continue
        info.append({'combo': combo, 'slate': g.slate.iloc[0], 'mean_ask': float(g.ask.mean()), 'g': g})
    I = pd.DataFrame(info)
    out = {}; per_slate = {}
    for cap in caps:
        rows = []
        for slate, S in I.groupby('slate'):
            if order == 'combo':
                S = S.sort_values('combo')
            else:
                S = S.sort_values(['mean_ask', 'combo'], ascending=[False, True])
            cnt = {}
            for _, t in S.iterrows():
                g = t.g
                if drop_mode == 'ticket':
                    if any(cnt.get(lk, 0) >= cap for lk in g.leg_key):
                        continue
                    k = g
                else:
                    k = g[np.array([cnt.get(lk, 0) < cap for lk in g.leg_key], bool)]
                    if len(k) < 2: continue
                for lk in k.leg_key:
                    cnt[lk] = cnt.get(lk, 0) + 1
                imp = float(np.prod(k.ask.values))
                rows.append({'combo': t.combo, 'date': slate, 'anchor': anchor_game(k), 'n_legs': len(k), 'n_orig': len(g),
                             'won': bool(k.hit.sum() == len(k)), 'indep': imp, 'mult': 1 / imp if imp > 0 else np.nan})
        R = pd.DataFrame(rows)
        if len(R) == 0:
            out[str(cap)] = {'tickets': 0}; continue
        h = hc(R.mult.values)
        R['ret_fill'] = R.won.astype(float) * R.mult * h - 1
        s = summarize_tickets(R, hc)
        s['legs_retained_share'] = float(R.n_legs.sum() / R.n_orig.sum())
        P = R.groupby('date').agg(n=('ret_fill', 'size'), pnl_fill=('ret_fill', 'sum'), roi_fill=('ret_fill', 'mean'))
        s['slates'] = int(len(P))
        s['portfolio_total_pnl_fill'] = float(P.pnl_fill.sum())
        s['portfolio_total_staked'] = float(P.n.sum())
        s['portfolio_roi_on_staked'] = float(P.pnl_fill.sum() / P.n.sum())
        s['slate_pnl_fill_std'] = float(P.pnl_fill.std())
        sd_ = P.roi_fill.std()
        s['slate_roi_sharpe'] = float(P.roi_fill.mean() / sd_) if sd_ and sd_ > 0 else None
        q10 = float(P.roi_fill.quantile(0.10))
        s['slate_roi_cvar10'] = float(P.roi_fill[P.roi_fill <= q10].mean())
        s['worst_slate_roi'] = float(P.roi_fill.min())
        s['slate_roi_mean'] = float(P.roi_fill.mean())
        s['losing_slates_share'] = float((P.roi_fill < 0).mean())
        tt = cluster_mean_t(P.roi_fill.values, np.arange(len(P)))
        s['slate_roi_t'] = tt['t']; s['slate_roi_p'] = tt['p']
        out[str(cap)] = s
        per_slate[str(cap)] = P.reset_index()
    return out, per_slate

def reuse_concentration(T):
    X = T.drop_duplicates(['combo', 'leg_key'])
    occ = X.groupby(['slate', 'leg_key']).agg(tickets=('combo', 'nunique'), hit=('hit', 'first'), ask=('ask', 'first')).reset_index()
    bust = occ[occ.hit == 0]
    top = bust.sort_values('tickets', ascending=False).head(15)
    d26 = bust[bust.slate == '2026-12-26']
    return {'distinct_leg_slate': int(len(occ)), 'bust_leg_slate': int(len(bust)),
            'bust_occurrences': int(bust.tickets.sum()), 'bust_occurrences_per_distinct_bust': float(bust.tickets.sum() / max(len(bust), 1)),
            'share_bust_occurrences_from_legs_reused_ge3': float(bust[bust.tickets >= 3].tickets.sum() / max(bust.tickets.sum(), 1)),
            'top_reused_bust_legs': top.to_dict('records'),
            'dec26': {'distinct_bust_legs': int(len(d26)), 'bust_occurrences': int(d26.tickets.sum()),
                      'top5_share': float(d26.tickets.sort_values(ascending=False).head(5).sum() / max(d26.tickets.sum(), 1))},
            'reuse_distribution': {str(k): int(v) for k, v in occ.tickets.value_counts().sort_index().items()}}

# ======================= TRACK 2 =======================
KS = [2, 3, 4, 5, 6, 8, 10, 12, 16]
GRID = [(mg, mp, mt) for mg in (1, 2, 99) for mp in (1, 99) for mt in (1, 2, 99)]

def _none(x):
    return x is None or (isinstance(x, float) and np.isnan(x))

def pool_legs(T, pool):
    D = T.drop_duplicates(['leg_key', 'game_date']).copy()
    if pool == 'hp80':
        D = D[D.ask >= 0.80]
    elif pool == 'hp90':
        D = D[D.ask >= 0.90]
    elif pool == 'pregame_hp80':
        D = D[(D.ask >= 0.80) & ~D.in_game]
    elif pool == 'ex_ncaab_hp80':
        D = D[(D.ask >= 0.80) & (D.sport != 'NCAAB')]
    return D

def build_ticket(order, gk, pk, tk, K, mg, mp, mt):
    keep = []
    cg = {}; cp = {}; ct = {}
    for i in order:
        g = gk[i]
        if cg.get(g, 0) >= mg: continue
        p = pk[i]
        if p is not None and cp.get(p, 0) >= mp: continue
        t = tk[i]
        if t is not None and ct.get(t, 0) >= mt: continue
        keep.append(i)
        cg[g] = cg.get(g, 0) + 1
        if p is not None: cp[p] = cp.get(p, 0) + 1
        if t is not None: ct[t] = ct.get(t, 0) + 1
        if len(keep) == K: return keep
    return None

def simulate_grid(T, K, pools, policies, n_sims=120, seed=11):
    res = {}
    for pool in pools:
        D = pool_legs(T, pool)
        slates = []
        for date, S in D.groupby('game_date'):
            S = S.reset_index(drop=True)
            slates.append((date, S.game_key.tolist(), [None if _none(x) else x for x in S.player_key.tolist()],
                           [None if _none(x) else x for x in S.leg_team.tolist()], S.hit.values, S.ask.values))
        for policy in policies:
            for (mg, mp, mt) in GRID:
                rng = np.random.default_rng(seed + K * 1000 + mg * 100 + mp * 10 + mt)
                rows = []
                for date, gk, pk, tk, hit, ask in slates:
                    n = len(gk)
                    if n < K: continue
                    tickets = []
                    if policy == 'random':
                        for s in range(n_sims):
                            k = build_ticket(rng.permutation(n), gk, pk, tk, K, mg, mp, mt)
                            if k is not None: tickets.append(k)
                    else:
                        avail = np.ones(n, bool)
                        base_order = np.argsort(-ask, kind='stable')
                        for s in range(10):
                            order = [i for i in base_order if avail[i]]
                            if len(order) < K: break
                            k = build_ticket(order, gk, pk, tk, K, mg, mp, mt)
                            if k is None: break
                            tickets.append(k)
                            for i in k: avail[i] = False
                    for k in tickets:
                        imp = float(np.prod(ask[k]))
                        rows.append({'date': date, 'anchor': gk[k[0]], 'n_legs': K, 'won': bool(hit[k].sum() == K), 'indep': imp,
                                     'mult': 1 / imp if imp > 0 else np.nan, 'asks': tuple(float(a) for a in ask[k]),
                                     'n_games': len(set(gk[i] for i in k))})
                res[(pool, policy, mg, mp, mt)] = pd.DataFrame(rows)
    return res

def edge_threshold(asks_list, mult, h):
    """Uniform additive per-leg edge d (hit prob = ask + d) so that, assuming independence,
    mean(prod(min(1, ask_i + d)) * mult * h) = 1. Negative d: legs may underperform the ask and still break even."""
    if len(asks_list) == 0: return None
    A = [np.asarray(a, float) for a in asks_list]
    mh = np.asarray(mult, float) * np.asarray(h, float)
    def ev(d):
        vals = np.array([np.prod(np.minimum(1.0, a + d)) for a in A])
        return float(np.mean(vals * mh) - 1)
    lo, hi = -0.6, 0.6
    if ev(hi) < 0: return None
    if ev(lo) > 0: return float(lo)
    for _ in range(36):
        mid = (lo + hi) / 2
        if ev(mid) < 0: lo = mid
        else: hi = mid
    return float((lo + hi) / 2)

def track2(T, hc, boots, shard):
    K = KS[shard - 8]
    pools = ['all', 'hp80', 'hp90', 'pregame_hp80', 'ex_ncaab_hp80']
    sims = simulate_grid(T, K, pools, ['random', 'highest_ask'])
    cells = []
    for (pool, policy, mg, mp, mt), R in sims.items():
        rec = {'K': K, 'pool': pool, 'policy': policy, 'max_per_game': mg, 'max_per_player': mp, 'max_per_team': mt}
        if len(R) == 0:
            rec['tickets'] = 0; cells.append(rec); continue
        rec.update(summarize_tickets(R, hc, boots))
        h = hc(R.mult.values)
        rec['leg_edge_threshold_after_rfq'] = edge_threshold(R.asks.tolist(), R.mult.values, h)
        rec['ev_after_rfq_if_every_leg_certain'] = float(np.mean(R.mult.values * h) - 1)
        rec['share_tickets_fill_mult_below_1'] = float(np.mean(R.mult.values * h < 1.0))
        rec['leg_edge_threshold_posted'] = edge_threshold(R.asks.tolist(), R.mult.values, np.ones(len(R)))
        rec['mean_games_per_ticket'] = float(R.n_games.mean())
        cells.append(rec)
    return {'K': K, 'cells': cells}

def actual_tickets_by_size(T, hc, boots):
    G = ticket_groups(T)
    R = eval_ticket_set(G)
    R['kb'] = pd.cut(R.n_legs, [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 25, 40, 200], right=True).astype(str)
    out = {'all': summarize_tickets(R, hc, boots), 'by_legs': {}}
    for b, g in R.groupby('kb'):
        out['by_legs'][b] = summarize_tickets(g, hc, boots)
    K = pd.read_parquet(find('tickets.parquet'))
    K = K[K.date_max.astype(str) <= MAXD]
    out['receipts'] = {'tickets': int(len(K)), 'stake': float(K.stake.sum()), 'pnl': float(K.pnl.sum()),
                       'roi': float(K.pnl.sum() / K.stake.sum()), 'winners_pnl_pos': int((K.pnl > 0).sum()),
                       'result_counts': K.ticket_result.value_counts().to_dict()}
    Rp = eval_ticket_set({c: g for c, g in G.items() if not g.in_game.any()})
    out['actual_tickets_no_in_game_leg'] = summarize_tickets(Rp, hc, boots)
    # actual tickets with caps applied (max 1 per game, max 1 per player) -- leg removal in original order
    def cap_fn(mg, mp):
        def f(g):
            keep = []; cg = {}; cp = {}
            for _, r in g.iterrows():
                if cg.get(r.game_key, 0) >= mg: continue
                if isinstance(r.player_key, str) and cp.get(r.player_key, 0) >= mp: continue
                keep.append(r); cg[r.game_key] = cg.get(r.game_key, 0) + 1
                if isinstance(r.player_key, str): cp[r.player_key] = cp.get(r.player_key, 0) + 1
            return pd.DataFrame(keep) if keep else g.iloc[0:0]
        return f
    out['actual_tickets_capped'] = {}
    for mg, mp in [(1, 1), (1, 99), (2, 1), (2, 99)]:
        Rc = eval_ticket_set(G, transform=cap_fn(mg, mp))
        s = summarize_tickets(Rc, hc, boots)
        if len(Rc):
            s['legs_retained_share'] = float(Rc.n_legs.sum() / Rc.n_orig.sum())
            s['by_legs'] = {b: summarize_tickets(g, hc) for b, g in Rc.assign(kb=pd.cut(Rc.n_legs, [1, 3, 5, 8, 12, 16, 200]).astype(str)).groupby('kb')}
        out['actual_tickets_capped'][f'g{mg}|p{mp}'] = s
    return out

# ======================= TRACK 3 =======================
def leg_eval(D):
    if len(D) == 0: return {'n': 0}
    gap = cluster_mean_t((D.hit - D.ask).values, D.game_key.values)
    gapd = cluster_mean_t((D.hit - D.ask).values, D.game_date.values)
    rr = cluster_mean_t(D.roi.values, D.game_key.values)
    rrd = cluster_mean_t(D.roi.values, D.game_date.values)
    return {'n': int(len(D)), 'games': int(D.game_key.nunique()), 'dates': int(D.game_date.nunique()),
            'hit_rate': float(D.hit.mean()), 'bust_rate': float(1 - D.hit.mean()), 'mean_ask': float(D.ask.mean()),
            'hit_minus_ask': gap['mean'], 'gap_t_game': gap['t'], 'gap_p_game': gap['p'], 'gap_t_date': gapd['t'], 'gap_p_date': gapd['p'],
            'roi_net': rr['mean'], 'roi_t_game': rr['t'], 'roi_p_game': rr['p'], 'roi_t_date': rrd['t'], 'roi_p_date': rrd['p'],
            'brier': float(D.brier.mean())}

RULES3 = {
    'baseline_all': lambda D: np.ones(len(D), bool),
    'pregame_gate': lambda D: ~D.in_game.values,
    'excl_ask_0.80_0.85': lambda D: ~((D.ask >= 0.80) & (D.ask < 0.85)).values,
    'excl_ask_lt_0.85': lambda D: ~(D.ask < 0.85).values,
    'excl_ask_lt_0.88': lambda D: ~(D.ask < 0.88).values,
    'excl_nba_prot_yes': lambda D: ~D.nba_prot_yes.values,
    'excl_nba_pts_yes': lambda D: ~D.nba_pts_yes.values,
    'pregame_gate+excl_ask_lt_0.85': lambda D: (~D.in_game.values) & ~(D.ask < 0.85).values,
    'pregame_gate+excl_ask_lt_0.88': lambda D: (~D.in_game.values) & ~(D.ask < 0.88).values,
    'pregame_gate+excl_nba_prot_yes': lambda D: (~D.in_game.values) & ~D.nba_prot_yes.values,
    'pregame_gate+excl_nba_pts_yes': lambda D: (~D.in_game.values) & ~D.nba_pts_yes.values,
    'pregame_gate+excl_ask_lt_0.85+nba_prot_yes+nba_pts_yes': lambda D: (~D.in_game.values) & ~(D.ask < 0.85).values & ~D.nba_prot_yes.values & ~D.nba_pts_yes.values,
    'pregame_gate+excl_ask_0.80_0.85': lambda D: (~D.in_game.values) & ~((D.ask >= 0.80) & (D.ask < 0.85)).values,
}

def kept_vs_all(D, keep):
    keep = np.asarray(keep, bool)
    if len(D) == 0: return {}
    if keep.all() or keep.sum() < 3:
        return {'delta_roi_kept_minus_all': 0.0 if keep.all() else None, 'removed': int(len(D) - keep.sum())}
    roi = D.roi.values
    n = len(D); nk = int(keep.sum())
    w = keep / nk - 1.0 / n
    tg = cluster_mean_t(roi * w * n, D.game_key.values); td = cluster_mean_t(roi * w * n, D.game_date.values)
    bg = (D.hit.values - D.ask.values).astype(float)
    bg_t = cluster_mean_t(bg * w * n, D.game_key.values); bd_t = cluster_mean_t(bg * w * n, D.game_date.values)
    return {'delta_roi_kept_minus_all': float(roi[keep].mean() - roi.mean()), 'droi_t_game': tg['t'], 'droi_p_game': tg['p'], 'droi_t_date': td['t'], 'droi_p_date': td['p'],
            'delta_gap_kept_minus_all': float(bg[keep].mean() - bg.mean()), 'dgap_t_game': bg_t['t'], 'dgap_p_game': bg_t['p'], 'dgap_t_date': bd_t['t'], 'dgap_p_date': bd_t['p'],
            'removed': int(n - nk), 'removed_share': float(1 - nk / n),
            'roi_removed': float(roi[~keep].mean()), 'bust_removed': float(1 - D.hit.values[~keep].mean()),
            'degenerate': bool(tg.get('degenerate') or td.get('degenerate'))}

def track3_legs(T, scope, occurrence=False):
    D = (T if occurrence else T.drop_duplicates('leg_key')).copy()
    D = D[D.ask >= 0.80]
    if scope != 'ALL':
        D = D[D.sport == scope]
    res = {'scope': scope, 'occurrence_weighted': occurrence, 'rules': {}, 'timing_breakdown': {}}
    for tm, g in D.groupby('timing'):
        res['timing_breakdown'][tm] = leg_eval(g)
    res['in_game_flag'] = {'in_game': leg_eval(D[D.in_game]), 'not_in_game': leg_eval(D[~D.in_game])}
    dates = sorted(D.game_date.unique())
    oos_dates = set(dates[8:])
    for rn, fn in RULES3.items():
        keep = np.asarray(fn(D), bool)
        e = leg_eval(D[keep])
        e.update(kept_vs_all(D, keep))
        e['brier_all'] = float(D.brier.mean())
        e['brier_delta_kept_minus_all'] = float(D.brier.values[keep].mean() - D.brier.mean()) if keep.sum() else None
        Do = D[D.game_date.isin(oos_dates)]
        ko = np.asarray(fn(Do), bool)
        eo = leg_eval(Do[ko]); eo.update(kept_vs_all(Do, ko))
        e['oos_from_date'] = dates[8] if len(dates) > 8 else None
        e['oos'] = eo
        dec = D[D.game_date >= '2026-12-01']
        kd = np.asarray(fn(dec), bool)
        ed = leg_eval(dec[kd]); ed.update(kept_vs_all(dec, kd))
        e['dec'] = ed
        res['rules'][rn] = e
    return res

def track3_tickets(T, hc, boots):
    G = ticket_groups(T)
    rules = {
        'baseline_all_tickets': lambda g: g,
        'drop_tickets_with_any_in_game_leg': lambda g: g if not g.in_game.any() else g.iloc[0:0],
        'drop_in_game_legs': lambda g: g[~g.in_game],
        'drop_legs_ask_0.80_0.85': lambda g: g[~((g.ask >= 0.80) & (g.ask < 0.85))],
        'drop_legs_ask_lt_0.85': lambda g: g[~(g.ask < 0.85)],
        'drop_legs_ask_lt_0.88': lambda g: g[~(g.ask < 0.88)],
        'drop_nba_prot_yes': lambda g: g[~g.nba_prot_yes],
        'drop_nba_pts_yes': lambda g: g[~g.nba_pts_yes],
        'drop_in_game_legs+ask_lt_0.85': lambda g: g[(~g.in_game) & ~(g.ask < 0.85)],
        'drop_in_game_legs+ask_lt_0.88': lambda g: g[(~g.in_game) & ~(g.ask < 0.88)],
        'drop_in_game_legs+nba_prot_yes+nba_pts_yes': lambda g: g[(~g.in_game) & ~g.nba_prot_yes & ~g.nba_pts_yes],
        'drop_in_game_legs+ask_lt_0.85+prot+pts': lambda g: g[(~g.in_game) & ~(g.ask < 0.85) & ~g.nba_prot_yes & ~g.nba_pts_yes],
        'drop_in_game_legs+same_player_max1_highest_ask': lambda g: apply_player_cap(g[~g.in_game], 'max1_highest_ask'),
    }
    Rs = {rn: eval_ticket_set(G, transform=fn) for rn, fn in rules.items()}
    out = {}
    for rn, R in Rs.items():
        s = summarize_tickets(R, hc, boots)
        if len(R):
            s['legs_retained_share'] = float(R.n_legs.sum() / R.n_orig.sum())
        out[rn] = s
    base = add_ev(Rs['baseline_all_tickets'], hc)
    paired = {}
    for rn, R in Rs.items():
        if rn == 'baseline_all_tickets' or len(R) == 0: continue
        r2 = add_ev(R, hc)
        paired[rn] = {'ev_after_rfq': paired_delta(base, r2, 'ev'), 'win': paired_delta(base, r2, 'w')}
    return {'rules': out, 'paired_vs_baseline': paired,
            'tickets_with_any_in_game_leg': int(sum(bool(g.in_game.any()) for g in G.values()))}

# ======================= TRACK 4 =======================
def pick_anchor(S, K, max_game=1, max_player=1, rank='highest_ask', rng=None):
    S = S.reset_index(drop=True)
    n = len(S)
    if rank == 'highest_ask':
        order = np.argsort(-S.ask.values, kind='stable')
    else:
        order = rng.permutation(n)
    gk = S.game_key.tolist()
    pk = [None if _none(x) else x for x in S.player_key.tolist()]
    tk = [None] * n
    k = build_ticket(order, gk, pk, tk, K, max_game, max_player, 99)
    return None if k is None else S.iloc[k]

def fill_mult(mult, hc):
    return mult * float(hc(np.array([mult]))[0])

def rollover_paths(T, hc):
    D = T.drop_duplicates(['leg_key', 'game_date']).copy()
    D = D[~D.in_game]
    dates = sorted(D.game_date.unique())
    strategies = {}
    for K in [1, 2, 3, 4, 5]:
        strategies[f'rollover_{K}leg_highest_ask'] = ('anchor', K, 'highest_ask', 0.80)
    for K in [2, 3, 4, 5]:
        strategies[f'rollover_{K}leg_highest_ask_min0.90'] = ('anchor', K, 'highest_ask', 0.90)
        strategies[f'rollover_{K}leg_random_hp80'] = ('anchor', K, 'random', 0.80)
    for K in [6, 8, 10, 12, 16]:
        strategies[f'lottery_{K}leg_hp80_random_1ticket'] = ('lot1', K, 'random', 0.80)
        strategies[f'lottery_{K}leg_hp80_random_5tickets'] = ('lot5', K, 'random', 0.80)
    strategies['lottery_actual_tickets_equal_split'] = ('actual', None, None, None)
    G = ticket_groups(T)
    actual_by_slate = {}
    for combo, g in G.items():
        if len(g) < 2: continue
        actual_by_slate.setdefault(g.slate.iloc[0], []).append(g)
    out = {}
    for name, (kind, K, rank, minask) in strategies.items():
        rng = np.random.default_rng(123)
        daily = []
        for d in dates:
            S = D[(D.game_date == d) & (D.ask >= (minask or 0))]
            if kind == 'anchor' and K == 1:
                if len(S) == 0: continue
                leg = S.sort_values(['ask', 'leg_key'], ascending=[False, True]).iloc[0]
                cost = float(leg.ask + fee(leg.ask))
                daily.append({'date': d, 'gross_mult': (1.0 / cost) if leg.hit == 1 else 0.0, 'posted_return_mult': (1.0 / leg.ask) if leg.hit == 1 else 0.0,
                              'won': float(leg.hit == 1), 'n_legs': 1, 'implied': float(leg.ask), 'posted_mult': 1.0 / float(leg.ask)})
                continue
            if kind == 'anchor':
                if len(S) < K: continue
                if rank == 'random':
                    rets = []; wons = []; mults = []; imps = []; pret = []
                    for rep in range(200):
                        p = pick_anchor(S, K, rank='random', rng=rng)
                        if p is None: continue
                        imp = float(np.prod(p.ask.values)); mult = 1 / imp
                        w = bool(p.hit.sum() == K)
                        rets.append(fill_mult(mult, hc) if w else 0.0); pret.append(mult if w else 0.0)
                        wons.append(w); mults.append(mult); imps.append(imp)
                    if not rets: continue
                    daily.append({'date': d, 'gross_mult': float(np.mean(rets)), 'posted_return_mult': float(np.mean(pret)), 'posted_mult': float(np.mean(mults)),
                                  'won': float(np.mean(wons)), 'n_legs': K, 'implied': float(np.mean(imps))})
                else:
                    p = pick_anchor(S, K, rank='highest_ask')
                    if p is None: continue
                    imp = float(np.prod(p.ask.values)); mult = 1 / imp
                    w = bool(p.hit.sum() == K)
                    daily.append({'date': d, 'gross_mult': fill_mult(mult, hc) if w else 0.0, 'posted_return_mult': mult if w else 0.0,
                                  'won': float(w), 'n_legs': K, 'implied': imp, 'posted_mult': mult, 'haircut': fill_mult(mult, hc) / mult})
            elif kind in ('lot1', 'lot5'):
                if len(S) < K: continue
                ntk = 1 if kind == 'lot1' else 5
                rets = []; wons = []; pret = []
                for rep in range(150):
                    vals = []; ws = []; pv = []
                    for j in range(ntk):
                        p = pick_anchor(S, K, max_game=99, max_player=99, rank='random', rng=rng)
                        if p is None: continue
                        imp = float(np.prod(p.ask.values)); mult = 1 / imp
                        w = bool(p.hit.sum() == K)
                        vals.append(fill_mult(mult, hc) if w else 0.0); pv.append(mult if w else 0.0); ws.append(w)
                    if vals:
                        rets.append(float(np.mean(vals))); wons.append(float(np.mean(ws))); pret.append(float(np.mean(pv)))
                if not rets: continue
                daily.append({'date': d, 'gross_mult': float(np.mean(rets)), 'posted_return_mult': float(np.mean(pret)), 'won': float(np.mean(wons)), 'n_legs': K})
            elif kind == 'actual':
                gs = actual_by_slate.get(d, [])
                if not gs: continue
                vals = []; ws = []; pv = []
                for g in gs:
                    imp = float(np.prod(g.ask.values)); mult = 1 / imp if imp > 0 else np.nan
                    w = bool(g.hit.sum() == len(g))
                    vals.append(fill_mult(mult, hc) if w else 0.0); pv.append(mult if w else 0.0); ws.append(w)
                daily.append({'date': d, 'gross_mult': float(np.mean(vals)), 'posted_return_mult': float(np.mean(pv)), 'won': float(np.mean(ws)),
                              'n_legs': float(np.mean([len(g) for g in gs])), 'tickets': len(gs)})
        Dd = pd.DataFrame(daily)
        if len(Dd) == 0:
            out[name] = {'days': 0}; continue
        gm = Dd.gross_mult.values.astype(float)
        s = {'days': int(len(Dd)), 'first_date': str(Dd.date.min()), 'last_date': str(Dd.date.max()),
             'mean_daily_return_mult': float(gm.mean()), 'ev_per_dollar': float(gm.mean() - 1),
             'median_daily_return_mult': float(np.median(gm)), 'hit_rate': float(Dd.won.mean()),
             'days_zero': int((gm <= 0).sum()), 'compound_ending_bankroll_from_1': float(np.prod(gm)),
             'flat_1usd_daily_total_pnl': float((gm - 1).sum()), 'flat_1usd_daily_roi': float((gm - 1).mean()),
             'mean_legs': float(Dd.n_legs.mean())}
        if 'posted_return_mult' in Dd:
            s['ev_per_dollar_posted'] = float(Dd.posted_return_mult.mean() - 1)
        if 'posted_mult' in Dd:
            s['mean_posted_mult'] = float(Dd.posted_mult.mean())
        if 'haircut' in Dd:
            s['mean_haircut'] = float(Dd.haircut.mean())
        if 'implied' in Dd:
            s['mean_indep_implied'] = float(Dd.implied.mean())
        tt = cluster_mean_t(gm - 1, Dd.date.values)
        s['ev_t_date'] = tt['t']; s['ev_p_date'] = tt['p']
        rng2 = np.random.default_rng(5)
        comps = []
        for b in range(1000):
            idx = rng2.integers(0, len(gm), len(gm))
            comps.append(float(np.prod(gm[idx])))
        s['boot_compound_p05'] = float(np.quantile(comps, 0.05)); s['boot_compound_p50'] = float(np.quantile(comps, 0.5)); s['boot_compound_p95'] = float(np.quantile(comps, 0.95))
        s['daily'] = Dd.to_dict('records')
        out[name] = s
    return out

# ======================= main =======================
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--shard', type=int, required=True)
    a = ap.parse_args()
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    res = {'shard': a.shard}
    try:
        T = load()
        m = rfq_table()
        hc = Haircut(m)
        boots = boot_haircuts(m, B=300)
        res['data'] = {'rows': int(len(T)), 'tickets': int(T.combo.nunique()), 'max_game_date': str(T.game_date.max()),
                       'min_game_date': str(T.game_date.min()), 'rows_ge_2026_12_27': int((T.game_date.astype(str) >= '2026-12-27').sum()),
                       'in_game_rows': int(T.in_game.sum()), 'sports': T.sport.value_counts().to_dict()}
        assert res['data']['rows_ge_2026_12_27'] == 0
        res['rfq_haircut'] = haircut_info(m)
        s = a.shard
        if s == 0:
            r, Rs = track1_player(T, hc, boots); res['track'] = 'T1_same_player_caps'; res.update(r)
        elif s == 1:
            out, _ = reuse_portfolio(T, hc, order='combo', drop_mode='ticket'); res['track'] = 'T1_reuse_caps_ticket_drop_combo_order'; res['caps'] = out
            res['concentration'] = reuse_concentration(T)
        elif s == 2:
            out, _ = reuse_portfolio(T, hc, order='mean_ask_desc', drop_mode='ticket'); res['track'] = 'T1_reuse_caps_ticket_drop_highask_order'; res['caps'] = out
        elif s == 3:
            out, _ = reuse_portfolio(T, hc, order='combo', drop_mode='leg'); res['track'] = 'T1_reuse_caps_leg_drop_combo_order'; res['caps'] = out
        elif s == 4:
            out, _ = reuse_portfolio(T, hc, order='mean_ask_desc', drop_mode='leg'); res['track'] = 'T1_reuse_caps_leg_drop_highask_order'; res['caps'] = out
        elif s == 5:
            G = ticket_groups(T)
            T2 = pd.concat([apply_player_cap(g, 'max1_highest_ask') for g in G.values()])
            out, _ = reuse_portfolio(T2, hc, order='combo', drop_mode='ticket'); res['track'] = 'T1_player_cap_then_reuse_caps'; res['caps'] = out
        elif s == 6:
            out, PS = reuse_portfolio(T, hc, order='combo', drop_mode='ticket')
            caps = ['1', '2', '3', '5', '999']
            dates = sorted(set().union(*[set(PS[c].date) for c in caps if c in PS]))
            choices = []
            for i, d in enumerate(dates):
                if i < 8: continue
                best, bv = None, -1e18
                for c in caps:
                    if c not in PS: continue
                    P = PS[c][PS[c].date < d]
                    if len(P) < 5: continue
                    v = float(P.roi_fill.mean())
                    if v > bv: best, bv = c, v
                if best is None: continue
                cur = PS[best][PS[best].date == d]
                unc = PS['999'][PS['999'].date == d]
                choices.append({'date': d, 'chosen': best, 'roi_fill': float(cur.roi_fill.mean()) if len(cur) else None,
                                'roi_fill_uncapped': float(unc.roi_fill.mean()) if len(unc) else None})
            C = pd.DataFrame(choices)
            res['track'] = 'T1_walk_forward_reuse_cap'
            res['choices'] = choices
            if len(C):
                dlt = (C.roi_fill - C.roi_fill_uncapped).astype(float).values
                tt = cluster_mean_t(dlt, C.date.values)
                tu = cluster_mean_t(C.roi_fill.astype(float).values, C.date.values)
                res['oos'] = {'dates': int(len(C)), 'mean_roi_fill_selected': float(C.roi_fill.mean()), 'mean_roi_fill_uncapped': float(C.roi_fill_uncapped.mean()),
                              'delta': tt['mean'], 't_date': tt['t'], 'p_date': tt['p'], 'selected_level_t_date': tu['t'], 'selected_level_p_date': tu['p'],
                              'choice_counts': C.chosen.value_counts().to_dict()}
        elif s == 7:
            res['track'] = 'T1_dec26_and_dec_caps'
            r, Rs = track1_player(T, hc, boots)
            res['player_caps_dec26'] = {mode: summarize_tickets(R[R.date == '2026-12-26'], hc) for mode, R in Rs.items()}
            res['player_caps_dec'] = {mode: summarize_tickets(R[R.date >= '2026-12-01'], hc) for mode, R in Rs.items()}
            res['concentration'] = reuse_concentration(T)
        elif 8 <= s <= 16:
            res['track'] = 'T2_rfq_grid'; res.update(track2(T, hc, boots, s))
        elif s == 17:
            res['track'] = 'T2_actual_tickets_by_size'; res.update(actual_tickets_by_size(T, hc, boots))
        elif s == 18:
            res['track'] = 'T3_legs_ALL'; res.update(track3_legs(T, 'ALL'))
        elif s == 19:
            res['track'] = 'T3_legs_NBA'; res.update(track3_legs(T, 'NBA'))
        elif s == 20:
            res['track'] = 'T3_legs_NFL'; res.update(track3_legs(T, 'NFL'))
        elif s == 21:
            res['track'] = 'T3_legs_NHL'; res.update(track3_legs(T, 'NHL'))
        elif s == 22:
            res['track'] = 'T3_legs_NCAAB_shadow'; res.update(track3_legs(T, 'NCAAB'))
        elif s == 23:
            res['track'] = 'T3_legs_occurrence_weighted_ALL'; res.update(track3_legs(T, 'ALL', occurrence=True))
        elif s == 24:
            res['track'] = 'T3_tickets'; res.update(track3_tickets(T, hc, boots))
        elif s == 25:
            res['track'] = 'T3_legs_ALL_known_timing_only'; res.update(track3_legs(T[T.timing_known | T.in_game], 'ALL'))
        elif 26 <= s <= 35:
            res['track'] = 'T4_portfolio'
            full = rollover_paths(T, hc)
            names = sorted(full.keys())
            mine = [n for i, n in enumerate(names) if i % 10 == (s - 26)]
            res['strategies'] = {n: full[n] for n in mine}
            res['strategy_names_all'] = names
        else:
            raise ValueError('bad shard')
        res['status'] = 'ok'
    except Exception as e:
        res['status'] = 'error'; res['error'] = repr(e); res['traceback'] = traceback.format_exc()
    res['seconds'] = time.time() - t0
    def dflt(o):
        if hasattr(o, 'item'): return o.item()
        return str(o)
    with open(OUT / 'result.json', 'w') as f:
        json.dump(res, f, indent=1, default=dflt)
    print(json.dumps({'shard': a.shard, 'status': res['status'], 'seconds': res['seconds'], 'error': res.get('error')}))

if __name__ == '__main__':
    main()
