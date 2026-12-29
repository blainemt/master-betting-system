#!/usr/bin/env python3
"""AFL-23 research/paper-only worker: causal injury/lineup role shock, foul/blowout drivers, co-bust structure."""
import os, sys, json, math, argparse, collections, hashlib, importlib.util
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.')); OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
OUT.mkdir(parents=True, exist_ok=True)
ap = argparse.ArgumentParser(); ap.add_argument('--shard', type=int, default=int(os.environ.get('AGENT37_SHARD_INDEX', '0')))
SHARD = ap.parse_args().shard
NSH = 36
MAX = '2026-12-26'
NONSHADOW = ['NBA', 'NFL', 'NHL', 'NCAAF', 'MLB']
LEDGER = []; DETAILS = {}; CHECKS = {}

def find(n):
    h = sorted(IN.rglob(n))
    if not h: raise FileNotFoundError(n)
    return h[0]

def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, np.ndarray): return clean(o.tolist())
    if isinstance(o, np.integer): return int(o)
    if isinstance(o, np.bool_): return bool(o)
    if isinstance(o, (float, np.floating)): return float(o) if np.isfinite(o) else None
    if o is pd.NA or o is pd.NaT: return None
    return o

PREPATH = find('preregistration.json'); PRE = json.load(open(PREPATH))
assert len(PRE['primary_hypotheses']) <= 6
PREHASH = hashlib.sha256(PREPATH.read_bytes()).hexdigest()

def rd(n):
    d = pd.read_parquet(find(n))
    for c in d:
        if isinstance(d[c].dtype, pd.CategoricalDtype): d[c] = d[c].astype(object)
    for c in ['game_date', 'date_min', 'date_max', 'history_date', 'pt_date']:
        if c in d:
            v = d[c].dropna().astype(str).str[:10]
            bad = int((v >= '2026-12-27').sum()); assert bad == 0, (n, c, bad)
            CHECKS[n + ':' + c] = dict(rows=len(d), max=str(v.max()) if len(v) else None, rows_ge_2026_12_27=bad)
    if 'game_date' in d: d['game_date'] = d.game_date.astype(str).str[:10]
    return d.reset_index(drop=True)

B = rd('board23.parquet'); L = rd('legs23.parquet')
T = rd('tickets19.parquet'); W = rd('forward_tickets.parquet'); T20 = rd('tickets20.parquet')
DEC = pd.read_csv(find('ticket_decisions20.csv'))
DAILY = json.load(open(find('daily_flags21.json')))
for c in ['placed_date', 'game_date', 'date_max']:
    if c in DEC:
        v = DEC[c].dropna().astype(str).str[:10]; assert int((v >= '2026-12-27').sum()) == 0

def num(s): return pd.to_numeric(s, errors='coerce').astype(float)
def tb(s):
    if s.dtype == bool: return s.fillna(False).to_numpy(bool)
    return s.map(lambda v: str(v).strip().lower() in ('true', '1', 'yes', '1.0') if pd.notna(v) else False).to_numpy(bool)

# ---------- ticket frame ----------
L['combo'] = L.combo.astype(str); T['combo'] = T.combo.astype(str); T20['combo'] = T20.combo.astype(str); DEC['combo'] = DEC.combo.astype(str)
for D in (B, L):
    D['cluster_game'] = 'g:' + D.game_key.astype(str)
    D['pregame'] = tb(D.pregame)
groups = {c: np.asarray(ix, int) for c, ix in L.groupby('combo', sort=False).indices.items()}
parent = {}
def root(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
def union(a, b):
    a = root(a); b = root(b)
    if a != b: parent[b] = a
for c in T.combo:
    root('ticket:' + c)
    for i in groups.get(c, []): union('ticket:' + c, str(L.cluster_game.iloc[i]))
T['cluster_game'] = [root('ticket:' + c) for c in T.combo]
T['stake'] = num(T.stake); T['pnl'] = num(T.pnl); T['payout'] = T.pnl + T.stake
T['eval_date'] = [min(pd.Timestamp(t, unit='s', tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d'), str(d)) if pd.notna(t) else str(d) for t, d in zip(T.placed_t, T.date_min)]
T['slate_game_date'] = T.game_date.astype(str)
T['game_date'] = T.eval_date
T['forward265'] = T.combo.isin(set(W.combo.astype(str)))
T['dec26'] = T.combo.isin(set(L.loc[L.game_date == MAX, 'combo']))
assert len(T) == 574 and int(T.forward265.sum()) == 265, (len(T), int(T.forward265.sum()))
T = T.merge(T20[['combo', 'posted_mult', 'enhanced_skip']], on='combo', how='left')
T = T.merge(DEC[['combo', 'keep_gate'] + [c for c in DEC.columns if c.startswith('keep_') and c != 'keep_gate']], on='combo', how='left')
T['keep_gate'] = tb(T.keep_gate)

# baseline replay via paper_risk_gate for combined_25x and verification of 'gate'
spec = importlib.util.spec_from_file_location('prg', find('paper_risk_gate.py')); prg = importlib.util.module_from_spec(spec); spec.loader.exec_module(prg)
legs20 = L.copy(); legs20['combo'] = legs20.combo.astype(str)
t20rec = T20.to_dict('records'); l20rec = legs20.to_dict('records')
gate_rep = prg.replay(t20rec, l20rec, DAILY, prg.compatibility_configs()['gate'])
comb_rep = prg.replay(t20rec, l20rec, DAILY, prg.Config())
gk = {d['combo']: bool(d['keep']) for d in gate_rep['decisions']}
ck = {d['combo']: bool(d['keep']) for d in comb_rep['decisions']}
T['keep_gate_replay'] = T.combo.map(gk).astype(bool)
T['keep_combined25'] = T.combo.map(ck).astype(bool)
GATE_MISMATCH = int((T.keep_gate_replay != T.keep_gate).sum())

ds = sorted(B.loc[B.sport.isin(NONSHADOW), 'game_date'].unique())
CUT = ds[int(math.floor(len(ds) * .20))]

# ---------- flags ----------
def flags(D):
    ask = num(D.ask).to_numpy(); pre = D.pregame.to_numpy(bool)
    high = pre & (ask >= .80 - 1e-12) & D.hit.isin([0, 1]).to_numpy()
    prop = D.leg_type.isin(['player_yes', 'player_no']).to_numpy()
    py = D.leg_type.eq('player_yes').to_numpy()
    f = {}
    injcov = D.inj_cov.fillna(False).astype(bool).to_numpy()
    f['inj_q_gtd'] = D.inj_q.fillna(False).astype(bool).to_numpy()
    f['inj_out_listed'] = D.inj_out.fillna(False).astype(bool).to_numpy()
    f['inj_return'] = D.inj_return.fillna(False).astype(bool).to_numpy()
    f['teammate_star_out'] = (num(D.inj_team_stars_out).fillna(0) > 0).to_numpy()
    f['team_any_out_2plus'] = (num(D.inj_team_out).fillna(0) >= 2).to_numpy()
    f['nhl_gtd_dtd'] = (D.nhl_gtd.fillna(False).astype(bool) | D.nhl_dtd.fillna(False).astype(bool)).to_numpy()
    f['nhl_demoted'] = D.nhl_demoted.fillna(False).astype(bool).to_numpy()
    f['nhl_pp1_lost'] = D.nhl_pp1_lost.fillna(False).astype(bool).to_numpy()
    f['nhl_bottom_line'] = D.nhl_bottom_line.fillna(False).astype(bool).to_numpy()
    f['nhl_absent_lineup'] = (num(D.nhl_in_snapshot) == 0).to_numpy()
    rwd = num(D.rw_drop_vs_mean).to_numpy(); rwp = num(D.rw_drop_vs_prev).to_numpy()
    f['rw_drop_ge6_vs_mean'] = np.nan_to_num(rwd, nan=-99) >= 6
    f['rw_drop_ge4_vs_prev'] = np.nan_to_num(rwp, nan=-99) >= 4
    f['rw_minutes_lt20'] = np.nan_to_num(num(D.rw_minutes).to_numpy(), nan=99) < 20
    f['role_shock_any'] = f['teammate_star_out'] | f['nhl_demoted'] | f['nhl_pp1_lost'] | f['rw_drop_ge6_vs_mean'] | f['rw_drop_ge4_vs_prev']
    f['status_risk_any'] = f['inj_q_gtd'] | f['inj_return'] | f['nhl_gtd_dtd']
    f['afl19_injury_listed'] = (num(D.injury_listed) == 1).to_numpy()
    f['afl19_injury_return_proxy'] = np.isin(num(D.games_since_missed_game).to_numpy(), [1, 2])
    # track 2
    spread = np.abs(num(D.pre_spread).to_numpy())
    starter = num(D.starter_rate_last_10).to_numpy()
    star = np.nan_to_num(starter, nan=-1) >= 0.5
    bench = np.nan_to_num(starter, nan=2) < 0.5
    f['blowout8_star'] = (np.nan_to_num(spread, nan=-1) >= 8) & star
    f['blowout10_star'] = (np.nan_to_num(spread, nan=-1) >= 10) & star
    f['blowout8_bench'] = (np.nan_to_num(spread, nan=-1) >= 8) & bench
    f['blowout12_any'] = np.nan_to_num(spread, nan=-1) >= 12
    f['spread_lt4'] = np.nan_to_num(spread, nan=99) < 4
    cv = num(D.minutes_cv_last_10).to_numpy()
    vol = np.nan_to_num(cv, nan=-1) >= 0.25
    b2b = (num(D.is_b2b).to_numpy() == 1) | (num(D.back_to_back).to_numpy() == 1)
    tif = num(D.three_in_four).to_numpy() == 1
    f['volatile_minutes'] = vol
    f['volatile_x_b2b'] = vol & b2b
    f['volatile_x_3in4'] = vol & tif
    f['volatile_or_b2b'] = vol | b2b
    pf36 = num(D.pf36_prior10).to_numpy(); pf19 = num(D.pf_per_36_last_10).to_numpy()
    f['foul_prone_pf36_ge4'] = np.nan_to_num(pf36, nan=-1) >= 4
    f['foul_prone_pf36_ge5'] = np.nan_to_num(np.where(np.isfinite(pf36), pf36, pf19), nan=-1) >= 5
    f['foul_prone_x_b2b'] = f['foul_prone_pf36_ge4'] & b2b
    f['foul_prone_x_blowout8'] = f['foul_prone_pf36_ge4'] & (np.nan_to_num(spread, nan=-1) >= 8)
    f['b2b'] = b2b
    base = dict(high=high, prop=prop, py=py)
    return f, base

BF, BB = flags(B); LF, LB = flags(L)

def uni_board(scope='forward', sport='CORE5', side='prop'):
    m = BB['high'] & (BB['prop'] if side == 'prop' else BB['py'] if side == 'py' else BB['prop'] & ~BB['py'])
    if sport == 'CORE5': m &= B.sport.isin(NONSHADOW).to_numpy()
    elif sport != 'ALL': m &= (B.sport == sport).to_numpy()
    if scope == 'forward': m &= (B.game_date >= CUT).to_numpy()
    elif scope == 'warmup': m &= (B.game_date < CUT).to_numpy()
    return B.loc[m].copy(), m

def uni_legs(scope='forward', sport='CORE5', side='prop', tickets='all'):
    m = LB['high'] & (LB['prop'] if side == 'prop' else LB['py'] if side == 'py' else LB['prop'] & ~LB['py'])
    if sport == 'CORE5': m &= L.sport.isin(NONSHADOW).to_numpy()
    elif sport != 'ALL': m &= (L.sport == sport).to_numpy()
    if tickets == 'forward265': m &= L.combo.isin(set(T.loc[T.forward265, 'combo'])).to_numpy()
    if tickets == 'dec26': m &= L.combo.isin(set(T.loc[T.dec26, 'combo'])).to_numpy()
    return m

# ---------- stats ----------
def cluster(effect, inf, labels):
    codes, un = pd.factorize(pd.Series(labels).astype(str), sort=False); g = len(un)
    if len(inf) < 3 or g < 2: return None, None
    sums = np.bincount(codes, weights=np.asarray(inf, float), minlength=g)
    se = math.sqrt(float((sums ** 2).sum()) * g / (g - 1))
    if se <= 1e-14: return None, None
    t = float(effect / se)
    return t, float(2 * stats.t.sf(abs(t), g - 1))

def ratio_stats(D, y, w, game_col, date_col='game_date'):
    y = np.asarray(y, float); w = np.asarray(w, float); tot = w.sum()
    if len(y) == 0 or tot <= 0: return dict(effect=None, t_game=None, t_date=None, p_game=None, p_date=None, p_conservative=None)
    m = float(y.sum() / tot); inf = (y - m * w) / tot
    tg, pg = cluster(m, inf, D[game_col]); td, pdte = cluster(m, inf, D[date_col])
    return dict(effect=m, t_game=tg, t_date=td, p_game=pg, p_date=pdte,
                p_conservative=max(pg, pdte) if pg is not None and pdte is not None else None)

def stability(D, gain, den, date_col='game_date'):
    gain = np.asarray(gain, float); den = np.asarray(den, float)
    if not len(D): return dict(ex_top=None, lodo_min=None, lodo_max=None)
    out = {}
    idx = int(np.nanargmax(gain)) if len(gain) else 0
    k = np.ones(len(D), bool); k[idx] = False
    out['ex_top'] = float(gain[k].sum() / den[k].sum()) if k.any() and den[k].sum() > 0 else None
    a = pd.DataFrame({'d': D[date_col].astype(str).to_numpy(), 'g': gain, 'w': den}).groupby('d').sum()
    if len(a) > 1:
        lo = ((gain.sum() - a.g) / (den.sum() - a.w)).replace([np.inf, -np.inf], np.nan).dropna()
        out['lodo_min'] = float(lo.min()) if len(lo) else None; out['lodo_max'] = float(lo.max()) if len(lo) else None
    else:
        out['lodo_min'] = None; out['lodo_max'] = None
    return out

def base_row(track, label, primary, kind, sport, forward):
    return dict(version='AFL-23', track=track, shard=SHARD, hypothesis=('PRIMARY|' + primary) if primary else f'{track}|{label}',
                primary=bool(primary), primary_id=primary, testing_family='primary_preregistered' if primary else 'exploratory_diagnostic',
                description=label, sport=sport, kind=kind, forward=bool(forward), shadow=bool(sport == 'NCAAB'),
                n=0, games=0, dates=0, effect=None, roi=None, t_game=None, t_date=None, p_game=None, p_date=None,
                p_conservative=None, ex_top=None, lodo_min=None, lodo_max=None, profit=None, max_game_date=None)

def flag_eval(D, mask, track, label, sport='CORE5', primary=None, forward=True, game_col='cluster_game'):
    D = D.reset_index(drop=True); mask = np.asarray(mask, bool)
    Z = D.loc[mask].reset_index(drop=True); U = D.loc[~mask]
    r = base_row(track, label, primary, 'flag', sport, forward)
    r['eligible_n'] = int(len(D)); r['n'] = int(len(Z))
    if len(Z):
        ex = num(Z.excess_bust).to_numpy(); hit = num(Z.hit).to_numpy(); cost = num(Z.cost).to_numpy()
        r.update(ratio_stats(Z, ex, np.ones(len(Z)), game_col))
        r.update(stability(Z, ex, np.ones(len(Z))))
        okc = np.isfinite(cost) & (cost > 0)
        r.update(games=int(Z[game_col].nunique()), dates=int(Z.game_date.nunique()), max_game_date=str(Z.game_date.max()),
                 bust_rate=float((1 - hit).mean()), mean_ask=float(num(Z.ask).mean()), excess_bust_pp=float(100 * np.nanmean(ex)),
                 roi=float((hit[okc] - cost[okc]).sum() / cost[okc].sum()) if okc.any() else None,
                 unflagged_n=int(len(U)), unflagged_excess_bust_pp=float(100 * num(U.excess_bust).mean()) if len(U) else None,
                 unflagged_bust_rate=float((1 - num(U.hit)).mean()) if len(U) else None)
        # lift vs unflagged (difference in excess bust)
        if len(U) >= 3:
            r['excess_bust_lift_vs_unflagged_pp'] = r['excess_bust_pp'] - r['unflagged_excess_bust_pp']
    LEDGER.append(clean(r)); return r

def ticket_eval(tm, veto, track, label, primary=None, sport='CORE5', extra=None):
    tm = np.asarray(tm, bool); Z = T.loc[tm].reset_index(drop=True); v = np.asarray(veto, bool)[tm]
    r = base_row(track, label, primary, 'ticket_veto', sport, True)
    r['n'] = int(len(Z))
    if len(Z):
        st = num(Z.stake).to_numpy(); pn = num(Z.pnl).to_numpy(); gain = np.where(v, -pn, 0.); k = ~v
        r.update(ratio_stats(Z, gain, st, 'cluster_game'))
        r.update(stability(Z, gain, st))
        days = Z.groupby('game_date').apply(lambda g: pd.Series(dict(base=g.pnl.sum(), kept=g.pnl[~v[g.index - g.index[0]] if False else slice(None)].sum())), include_groups=False) if False else None
        Zk = Z.assign(v=v)
        dd = Zk.groupby('game_date').apply(lambda g: pd.Series(dict(base=g.pnl.sum(), kept=g.pnl[~g.v].sum())), include_groups=False)
        ix = [i for c in Z.combo for i in groups.get(c, [])]
        r.update(games=int(L.iloc[ix].cluster_game.nunique()) if ix else 0, ticket_clusters=int(Z.cluster_game.nunique()),
                 dates=int(Z.game_date.nunique()), max_game_date=str(max(Z.date_max.astype(str).max(), Z.slate_game_date.max())),
                 flagged=int(v.sum()), retained=int(k.sum()), stake=float(st.sum()), profit=float(gain.sum()),
                 savings_usd=float(gain.sum()),
                 gross_losses_prevented_usd=float(-pn[v & (pn < 0)].sum()), foregone_profits_usd=float(pn[v & (pn > 0)].sum()),
                 baseline_pnl=float(pn.sum()), baseline_roi=float(pn.sum() / st.sum()) if st.sum() else None,
                 retained_pnl=float(pn[k].sum()), retained_stake=float(st[k].sum()),
                 retained_roi=float(pn[k].sum() / st[k].sum()) if st[k].sum() > 0 else None,
                 avoided_losing_tickets=int((v & (pn < 0)).sum()), missed_winning_tickets=int((v & (pn > 0)).sum()),
                 worst_day_baseline_usd=float(dd.base.min()), worst_day_retained_usd=float(dd.kept.min()),
                 effect_usd_per_ticket=float(gain.mean()))
        r['roi'] = float(gain.sum() / st.sum()) if st.sum() else None  # savings as share of baseline stake
    if extra: r.update(extra)
    LEDGER.append(clean(r)); return r

# ---------- co-bust pairs ----------
def pair_table(scope_combos=None):
    m = LB['high'] & LB['prop'] & L.player.notna().to_numpy() & (L.player.astype(str) != '').to_numpy()
    X = L.loc[m].copy()
    if scope_combos is not None: X = X[X.combo.isin(scope_combos)]
    X['bust_i'] = (num(X.hit) == 0).astype(int)
    X['pb'] = 1 - num(X.ask)
    rows = []
    for (c, g), gg in X.groupby(['combo', 'game_key']):
        gg = gg.drop_duplicates(['player'])
        if len(gg) < 2: continue
        recs = gg.to_dict('records')
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a, b = recs[i], recs[j]
                ta, tb_ = str(a.player_team), str(b.player_team)
                rel = 'teammate' if ta == tb_ and ta not in ('None', 'nan', '') else 'opposing'
                rows.append(dict(combo=c, game_key=g, game_date=a.game_date, sport=a.sport, cluster_game=a.cluster_game, rel=rel,
                                 bust_a=a.bust_i, bust_b=b.bust_i, joint=a.bust_i * b.bust_i, exp=a.pb * b.pb,
                                 pa=a.player, pb_=b.player, ask_a=a.ask, ask_b=b.ask))
    P = pd.DataFrame(rows)
    # game-script pairs: high-prob game leg + high-prob player prop in same game
    mg = LB['high'] & ~LB['prop']
    G = L.loc[mg].copy()
    if scope_combos is not None: G = G[G.combo.isin(scope_combos)]
    grows = []
    if len(G) and len(X):
        for (c, g), gg in G.groupby(['combo', 'game_key']):
            pp = X[(X.combo == c) & (X.game_key == g)].drop_duplicates(['player'])
            for a in gg.drop_duplicates(['ticker', 'side']).to_dict('records'):
                for b in pp.to_dict('records'):
                    ba = int(num(pd.Series([a['hit']])).iloc[0] == 0)
                    grows.append(dict(combo=c, game_key=g, game_date=a['game_date'], sport=a['sport'], cluster_game=a['cluster_game'],
                                      rel='gamescript_' + str(a['leg_type']), joint=ba * b['bust_i'], exp=(1 - a['ask']) * b['pb'],
                                      bust_a=ba, bust_b=b['bust_i']))
    GP = pd.DataFrame(grows)
    return P, GP

def pair_eval(P, track, label, primary=None, sport='CORE5', forward=True):
    r = base_row(track, label, primary, 'cobust_pair', sport, forward)
    r['n'] = int(len(P))
    if len(P):
        y = (P.joint - P.exp).to_numpy(float)
        r.update(ratio_stats(P, y, np.ones(len(P)), 'cluster_game'))
        r.update(stability(P, y, np.ones(len(P))))
        r.update(games=int(P.cluster_game.nunique()), dates=int(P.game_date.nunique()), tickets=int(P.combo.nunique()),
                 max_game_date=str(P.game_date.max()), joint_bust_rate=float(P.joint.mean()), expected_joint_rate=float(P.exp.mean()),
                 cobust_lift_pp=float(100 * y.mean()), lift_ratio=float(P.joint.mean() / P.exp.mean()) if P.exp.mean() > 0 else None,
                 marginal_bust_a=float(P.bust_a.mean()), marginal_bust_b=float(P.bust_b.mean()))
        # empirical independence: product of marginals
        r['empirical_independence_rate'] = float(P.bust_a.mean() * P.bust_b.mean())
    LEDGER.append(clean(r)); return r

# ---------- ticket-level new flags ----------
def ticket_leg_flag(legflag_name, high_only=True):
    f = LF[legflag_name]
    out = []
    for c in T.combo:
        ix = groups.get(c, np.array([], int))
        if len(ix) == 0: out.append(False); continue
        sel = f[ix] & LB['prop'][ix] & L.pregame.to_numpy(bool)[ix]
        if high_only: sel &= LB['high'][ix]
        out.append(bool(sel.any()))
    return np.array(out, bool)

FWD = T.forward265.to_numpy(bool)
D26 = T.dec26.to_numpy(bool)

# same-game distinct player count among high-prob pregame props
def ticket_samegame_multi():
    m = LB['high'] & LB['prop'] & L.player.notna().to_numpy()
    X = L.loc[m]
    cnt = X.groupby(['combo', 'game_key']).player.nunique()
    bad_any = set(cnt[cnt >= 2].index.get_level_values(0))
    team = X.groupby(['combo', 'game_key', 'player_team']).player.nunique()
    bad_team = set(team[team >= 2].index.get_level_values(0))
    opp = set()
    for (c, g), gg in X.groupby(['combo', 'game_key']):
        if gg.player.nunique() >= 2 and gg.player_team.astype(str).nunique() >= 2:
            opp.add(c)
    return (T.combo.isin(bad_any).to_numpy(), T.combo.isin(bad_team).to_numpy(), T.combo.isin(opp).to_numpy())

SG_ANY, SG_TEAM, SG_OPP = ticket_samegame_multi()

# anchor reuse: for each ticket, max number of OTHER tickets on same placed date sharing a high-prob leg (ticker+side)
def anchor_reuse():
    m = LB['high']
    X = L.loc[m, ['combo', 'ticker', 'side']].drop_duplicates()
    X['leg'] = X.ticker.astype(str) + '|' + X.side.astype(str)
    day = T.set_index('combo').placed_date if 'placed_date' in T else None
    if day is None:
        day = pd.Series([pd.Timestamp(t, unit='s', tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d') if pd.notna(t) else None for t in T.placed_t], index=T.combo)
    X['day'] = X.combo.map(day)
    cnt = X.groupby(['day', 'leg']).combo.nunique().rename('k').reset_index()
    X = X.merge(cnt, on=['day', 'leg'])
    mx = X.groupby('combo').k.max()
    return T.combo.map(mx).fillna(0).to_numpy(), X
REUSE, REUSE_X = anchor_reuse()

TASKS = []
def task(fn): TASKS.append(fn); return fn

# ===== Track 1 =====
T1_FLAGS = ['inj_q_gtd', 'inj_out_listed', 'inj_return', 'teammate_star_out', 'team_any_out_2plus', 'nhl_gtd_dtd', 'nhl_demoted',
            'nhl_pp1_lost', 'nhl_bottom_line', 'nhl_absent_lineup', 'rw_drop_ge6_vs_mean', 'rw_drop_ge4_vs_prev', 'rw_minutes_lt20',
            'role_shock_any', 'status_risk_any', 'afl19_injury_listed', 'afl19_injury_return_proxy']

@task
def t1_primary():
    D, m = uni_board('forward', 'CORE5', 'prop')
    flag_eval(D, BF['inj_q_gtd'][m], 'T1', 'P01 forward board high-prob player props: causal Q/GTD/Probable/Doubtful/DTD listing', primary='P01')
    D, m = uni_board('forward', 'CORE5', 'py')
    flag_eval(D, BF['inj_return'][m], 'T1', 'P02 forward board high-prob player YES: first/second game back after causal Out listing', primary='P02')
    D, m = uni_board('forward', 'CORE5', 'prop')
    flag_eval(D, BF['role_shock_any'][m], 'T1', 'P03 forward board high-prob player props: causal role shock (teammate star OUT / NHL demotion / RW minutes drop)', primary='P03')

@task
def t1_secondary_board():
    for scope in ['forward', 'all']:
        for side in ['prop', 'py', 'pn']:
            for sport in ['CORE5', 'NBA', 'NFL', 'NHL']:
                D, m = uni_board(scope, sport, side)
                if not len(D): continue
                for fl in T1_FLAGS:
                    flag_eval(D, BF[fl][m], 'T1', f'board {scope} {sport} {side}: {fl}', sport=sport, forward=(scope == 'forward'))

@task
def t1_secondary_legs():
    for tickets in ['forward265', 'all', 'dec26']:
        for side in ['prop', 'py']:
            m = uni_legs('all', 'CORE5', side, tickets)
            D = L.loc[m]
            if not len(D): continue
            for fl in T1_FLAGS:
                flag_eval(D, LF[fl][m], 'T1', f'ticket legs {tickets} CORE5 {side}: {fl}', forward=(tickets != 'all'))

@task
def t1_gate_increment():
    # each T1 flag as whole-ticket skip added on top of baselines
    base_keep = T.keep_gate.to_numpy(bool); comb_keep = T.keep_combined25.to_numpy(bool)
    for fl in T1_FLAGS + ['role_shock_any']:
        tf = ticket_leg_flag(fl)
        for bname, bk in [('gate', base_keep), ('combined_25x', comb_keep)]:
            for sname, sm in [('forward265', FWD), ('all574', np.ones(len(T), bool)), ('dec26', D26)]:
                veto = bk & tf
                r = ticket_eval(sm, veto, 'T1', f'tickets {sname}: incremental skip by {fl} on top of {bname}',
                                extra=dict(baseline=bname, incremental_skips=int((veto & sm).sum())))
                # dec26 subset savings
                r['dec26_savings_usd'] = float(-T.pnl[veto & D26].sum())
                r['dec26_incremental_skips'] = int((veto & D26).sum())

# ===== Track 2 =====
T2_FLAGS = ['blowout8_star', 'blowout10_star', 'blowout8_bench', 'blowout12_any', 'spread_lt4', 'volatile_minutes', 'volatile_x_b2b',
            'volatile_x_3in4', 'volatile_or_b2b', 'foul_prone_pf36_ge4', 'foul_prone_pf36_ge5', 'foul_prone_x_b2b', 'foul_prone_x_blowout8', 'b2b']

@task
def t2_primary():
    D, m = uni_board('forward', 'NBA', 'py')
    flag_eval(D, BF['blowout8_star'][m], 'T2', 'P04 forward NBA board high-prob player YES: |spread| >= 8 and starter role', sport='NBA', primary='P04')

@task
def t2_secondary():
    for scope in ['forward', 'all']:
        for side in ['py', 'prop', 'pn']:
            for sport in ['NBA', 'NHL', 'NFL', 'CORE5']:
                D, m = uni_board(scope, sport, side)
                if not len(D): continue
                for fl in T2_FLAGS:
                    flag_eval(D, BF[fl][m], 'T2', f'board {scope} {sport} {side}: {fl}', sport=sport, forward=(scope == 'forward'))
    for tickets in ['forward265', 'all', 'dec26']:
        for side in ['py', 'prop']:
            for sport in ['NBA', 'CORE5']:
                m = uni_legs('all', sport, side, tickets)
                D = L.loc[m]
                if not len(D): continue
                for fl in T2_FLAGS:
                    flag_eval(D, LF[fl][m], 'T2', f'ticket legs {tickets} {sport} {side}: {fl}', sport=sport, forward=(tickets != 'all'))

@task
def t2_referee_and_pace():
    DETAILS['referee_coverage'] = dict(note='nba_factors officials.pkl / summary_slim end 2026-10-20; Kalshi NBA board starts 2026-10-21',
                                       board_nba_games=int(B[B.sport == 'NBA'].game_key.nunique()))
    # pace interaction proxy: total line level? use pregame total not available; use minutes volatility x pace unavailable -> report coverage
    D, m = uni_board('forward', 'NBA', 'py')
    for fl in ['foul_prone_pf36_ge4', 'foul_prone_pf36_ge5']:
        for inter, nm_ in [(BF['volatile_minutes'], 'volatile'), (BF['blowout8_star'], 'blowout8_star')]:
            flag_eval(D, BF[fl][m] & inter[m], 'T2', f'board forward NBA py: {fl} x {nm_}', sport='NBA')

@task
def t2_gate_increment():
    base_keep = T.keep_gate.to_numpy(bool)
    for fl in T2_FLAGS:
        tf = ticket_leg_flag(fl)
        for sname, sm in [('forward265', FWD), ('dec26', D26), ('all574', np.ones(len(T), bool))]:
            veto = base_keep & tf
            r = ticket_eval(sm, veto, 'T2', f'tickets {sname}: incremental skip by {fl} on top of gate', extra=dict(incremental_skips=int((veto & sm).sum())))
            r['dec26_savings_usd'] = float(-T.pnl[veto & D26].sum())

# ===== Track 3 =====
@task
def t3_primary_pairs():
    fwd_c = set(T.loc[FWD, 'combo'])
    P, GP = pair_table(fwd_c)
    Pt = P[P.rel == 'teammate'] if len(P) else P
    pair_eval(Pt, 'T3', 'P05 forward real tickets: same-game teammate high-prob player-prop pairs co-bust lift', primary='P05')

@task
def t3_pairs_secondary():
    scopes = {'forward265': set(T.loc[FWD, 'combo']), 'all574': None, 'dec26': set(T.loc[D26, 'combo']),
              'gate_kept_forward': set(T.loc[FWD & T.keep_gate.to_numpy(bool), 'combo'])}
    for sn, sc in scopes.items():
        P, GP = pair_table(sc)
        if len(P):
            for rel in ['teammate', 'opposing']:
                pair_eval(P[P.rel == rel], 'T3', f'{sn}: same-game {rel} player-prop pairs co-bust', forward=(sn != 'all574'))
            for sp in ['NBA', 'NHL', 'NFL']:
                pair_eval(P[(P.rel == 'teammate') & (P.sport == sp)], 'T3', f'{sn}: same-game teammate pairs co-bust {sp}', sport=sp, forward=(sn != 'all574'))
            # same player pairs excluded by drop_duplicates; report both-bust share
        if len(GP):
            for rel in sorted(GP.rel.unique()):
                pair_eval(GP[GP.rel == rel], 'T3', f'{sn}: same-game {rel} + player-prop pairs co-bust', forward=(sn != 'all574'))
        if sn == 'dec26' and len(P):
            DETAILS['dec26_pairs'] = P.groupby('rel').agg(pairs=('joint', 'size'), joint=('joint', 'sum'), exp=('exp', 'sum')).reset_index().to_dict('records')

@task
def t3_primary_gate():
    base_keep = T.keep_gate.to_numpy(bool)
    v2 = SG_ANY | ticket_leg_flag('inj_q_gtd') | ticket_leg_flag('inj_return')
    veto = base_keep & v2
    r = ticket_eval(FWD, veto, 'T3', 'P06 forward 265 tickets: incremental v2 skip (same-game multi-player props / causal Q-GTD / return) on top of gate', primary='P06',
                    extra=dict(incremental_skips=int((veto & FWD).sum())))
    r['dec26_savings_usd'] = float(-T.pnl[veto & D26].sum()); r['dec26_incremental_skips'] = int((veto & D26).sum())

@task
def t3_gate_variants():
    base_keep = T.keep_gate.to_numpy(bool); comb_keep = T.keep_combined25.to_numpy(bool)
    variants = {
        'samegame_multi_player_props': SG_ANY,
        'samegame_teammate_props': SG_TEAM,
        'samegame_opposing_props': SG_OPP,
        'anchor_reuse_ge3': REUSE >= 3,
        'anchor_reuse_ge5': REUSE >= 5,
        'anchor_reuse_ge8': REUSE >= 8,
        'v2_prereg': SG_ANY | ticket_leg_flag('inj_q_gtd') | ticket_leg_flag('inj_return'),
        'v2_plus_role_shock': SG_ANY | ticket_leg_flag('inj_q_gtd') | ticket_leg_flag('inj_return') | ticket_leg_flag('role_shock_any'),
        'v2_plus_blowout8_star': SG_ANY | ticket_leg_flag('inj_q_gtd') | ticket_leg_flag('inj_return') | ticket_leg_flag('blowout8_star'),
        'status_or_role': ticket_leg_flag('status_risk_any') | ticket_leg_flag('role_shock_any'),
    }
    rows = []
    for vn, vf in variants.items():
        for bname, bk in [('gate', base_keep), ('combined_25x', comb_keep), ('none', np.ones(len(T), bool))]:
            veto = bk & vf
            for sname, sm in [('forward265', FWD), ('all574', np.ones(len(T), bool)), ('dec26', D26)]:
                r = ticket_eval(sm, veto, 'T3', f'tickets {sname}: {vn} skip on top of {bname}', extra=dict(baseline=bname, variant=vn, scope=sname, incremental_skips=int((veto & sm).sum())))
                r['dec26_savings_usd'] = float(-T.pnl[veto & D26].sum()); r['dec26_incremental_skips'] = int((veto & D26).sum())
                kept_after = bk & ~vf
                sub = sm
                rows.append(dict(variant=vn, baseline=bname, scope=sname, tickets=int(sub.sum()),
                                 baseline_kept=int((bk & sub).sum()), baseline_kept_pnl=float(T.pnl[bk & sub].sum()),
                                 incremental_skips=int((veto & sub).sum()), incremental_savings_usd=float(-T.pnl[veto & sub].sum()),
                                 retained_after=int((kept_after & sub).sum()), retained_pnl_after=float(T.pnl[kept_after & sub].sum()),
                                 retained_stake_after=float(T.stake[kept_after & sub].sum()),
                                 worst_day_baseline_kept=r.get('worst_day_baseline_usd'), worst_day_after=r.get('worst_day_retained_usd'),
                                 t_game=r.get('t_game'), t_date=r.get('t_date')))
    DETAILS['gate_v2_comparison'] = rows
    # baseline summaries
    bs = []
    for bname, bk in [('none', np.ones(len(T), bool)), ('gate', base_keep), ('combined_25x', comb_keep)]:
        for sname, sm in [('forward265', FWD), ('all574', np.ones(len(T), bool)), ('dec26', D26)]:
            k = bk & sm
            dd = T.loc[k].groupby('game_date').pnl.sum()
            bs.append(dict(baseline=bname, scope=sname, kept=int(k.sum()), pnl=float(T.pnl[k].sum()), stake=float(T.stake[k].sum()),
                           roi=float(T.pnl[k].sum() / T.stake[k].sum()) if T.stake[k].sum() else None,
                           worst_day=float(dd.min()) if len(dd) else None, skipped_pnl=float(T.pnl[~bk & sm].sum())))
    DETAILS['baseline_summary'] = bs

@task
def t3_anchor_and_dec26():
    # anchor-leg reuse autopsy
    X = REUSE_X.copy()
    X['dec26_ticket'] = X.combo.isin(set(T.loc[D26, 'combo']))
    bust = L.assign(leg=L.ticker.astype(str) + '|' + L.side.astype(str)).groupby('leg').agg(hit=('hit', 'min'), ask=('ask', 'max'), sport=('sport', 'first'), player=('player', 'first'), game_date=('game_date', 'first'), leg_type=('leg_type', 'first')).reset_index()
    X = X.merge(bust, on='leg', how='left')
    hi = X[(X.ask >= 0.8)]
    tab = hi.groupby('leg').agg(tickets=('combo', 'nunique'), hit=('hit', 'first'), ask=('ask', 'first'), sport=('sport', 'first'), player=('player', 'first'),
                                game_date=('game_date', 'first'), leg_type=('leg_type', 'first'), dec26_tickets=('dec26_ticket', 'sum')).reset_index()
    bins = [0, 1, 2, 4, 7, 1000]
    tab['reuse_bin'] = pd.cut(tab.tickets, bins=bins).astype(str)
    g = tab.groupby('reuse_bin').agg(legs=('leg', 'size'), bust_rate=('hit', lambda s: float((s == 0).mean())), mean_ask=('ask', 'mean')).reset_index()
    DETAILS['anchor_reuse_by_bin'] = g.to_dict('records')
    d = tab[tab.dec26_tickets > 0]
    DETAILS['dec26_anchor_reuse'] = dict(legs=int(len(d)), busted_legs=int((d.hit == 0).sum()),
                                         busted_occurrences=int(d.loc[d.hit == 0, 'dec26_tickets'].sum()),
                                         top_reused_busted=d[d.hit == 0].sort_values('dec26_tickets', ascending=False).head(15).astype(str).to_dict('records'))
    # Dec 26 autopsy v2 rows
    dec_c = set(T.loc[D26, 'combo'])
    Z = L[L.combo.isin(dec_c) & LB['high'] & (num(L.hit) == 0)].copy()
    Z['leg'] = Z.ticker.astype(str) + '|' + Z.side.astype(str)
    rows = []
    for leg, gg in Z.groupby('leg'):
        r0 = gg.iloc[0]
        flags_on = [fl for fl in T1_FLAGS + T2_FLAGS if bool(LF[fl][gg.index].any())]
        tks = set(gg.combo)
        rows.append(dict(leg=leg, sport=r0.sport, game_key=r0.game_key, game_date=r0.game_date, player=r0.player, hist_player=r0.hist_player,
                         leg_type=r0.leg_type, family=r0.family, ask=float(num(gg.ask).max()), occurrences=int(len(gg)), tickets=len(tks),
                         pregame_occurrences=int(gg.pregame.sum()),
                         tickets_kept_by_gate=int(sum(1 for c in tks if bool(T.set_index('combo').keep_gate.get(c, True)))),
                         inj_cov=bool(r0.inj_cov), inj_status=r0.inj_status, lu_cov=bool(r0.lu_cov), rw_cov=bool(r0.rw_cov),
                         rw_minutes=r0.rw_minutes, pre_spread=r0.pre_spread, flags=';'.join(flags_on)))
    DETAILS['dec26_autopsy_v2'] = rows
    # ticket-level dec26 table
    tk = []
    v2 = SG_ANY | ticket_leg_flag('inj_q_gtd') | ticket_leg_flag('inj_return')
    for i, t in T[D26].iterrows():
        tk.append(dict(combo=t.combo, pnl=float(t.pnl), stake=float(t.stake), forward265=bool(t.forward265), keep_gate=bool(t.keep_gate),
                       keep_combined25=bool(t.keep_combined25), samegame_multi=bool(SG_ANY[i]), v2_flag=bool(v2[i]), anchor_reuse_max=float(REUSE[i]),
                       n_legs=int(t.n_legs)))
    DETAILS['dec26_tickets'] = tk

def main():
    mine = [i for i in range(len(TASKS)) if i % NSH == SHARD]
    errors = {}
    for i in mine:
        try:
            TASKS[i]()
        except Exception as e:
            import traceback
            errors[TASKS[i].__name__] = traceback.format_exc()[-2000:]
    (OUT / 'ledger.json').write_text(json.dumps(clean(LEDGER), allow_nan=False))
    (OUT / 'details.json').write_text(json.dumps(clean(DETAILS), allow_nan=False))
    ver = dict(shard=SHARD, tasks=[TASKS[i].__name__ for i in mine], errors=errors, preregistration_sha256=PREHASH, checks=CHECKS,
               forward_cut=CUT, gate_replay_mismatch=GATE_MISMATCH, ledger_rows=len(LEDGER),
               max_game_date=max([v['max'] for v in CHECKS.values() if v['max']] or [None]),
               rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()))
    (OUT / 'verification.json').write_text(json.dumps(clean(ver), indent=1))
    if errors: print(json.dumps(errors)[:3000]); sys.exit(1)

main()
