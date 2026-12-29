# CLA-042: Odds API historical NFL — closing-line value, alt ladders and props

**STATUS: DRAFT IN PROGRESS — analysis running. Do not rely on this file until this line is removed.**

## Appendix A. Analysis library (executed from this file)

<!-- CLA042-LIB-BEGIN -->
```python
# CLA-042 analysis library. Read-only over parquet / CSV. Opens no database, writes nothing.
import glob, os, warnings
import numpy as np, pandas as pd
from scipy.stats import norm
warnings.filterwarnings('ignore')
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 600)
ROOT = '/workspace/master-betting'
OA = ROOT + '/data/odds_api_historical'
RES = ROOT + '/data/raw/nfl_games.csv'
SEED = 20261226
TEAM = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF',
        'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE',
        'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
        'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX', 'Kansas City Chiefs': 'KC',
        'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC', 'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA',
        'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
        'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'San Francisco 49ers': 'SF',
        'Seattle Seahawks': 'SEA', 'Tampa Bay Buccaneers': 'TB', 'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}
US_RETAIL = ['draftkings', 'fanduel', 'betmgm', 'williamhill_us', 'betrivers', 'fanatics', 'bovada', 'betus', 'mybookieag']
SHARPISH = ['pinnacle', 'circasports', 'lowvig', 'betonlineag', 'matchbook']
BOOKS = SHARPISH + US_RETAIL + ['gtbets', 'everygame', 'sport888']


def imp(a):
    """American odds -> implied probability (vig included)."""
    a = np.asarray(a, float)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(a < 0, -a / (-a + 100.0), 100.0 / (a + 100.0))


def slot_of(weekday, gametime):
    """Kick-off window from nflverse weekday + ET gametime."""
    try:
        h = int(str(gametime).split(':')[0])
    except Exception:
        return 'other'
    if h >= 19:
        return {'Thursday': 'TNF', 'Sunday': 'SNF', 'Monday': 'MNF'}.get(weekday, 'other_night')
    if weekday == 'Sunday':
        return 'Sun_early' if h < 15 else 'Sun_late'
    return 'other_day'


def results():
    g = pd.read_csv(RES)
    g = g[g.result.notna() & g.spread_line.notna()].copy()
    g['slot'] = [slot_of(w, t) for w, t in zip(g.weekday, g.gametime)]
    g['prime'] = g.slot.isin(['TNF', 'SNF', 'MNF', 'other_night'])
    g['phase'] = np.where(g.game_type != 'REG', 'playoffs', np.where(g.week >= 15, 'wk15+', np.where(g.week <= 4, 'wk1-4', 'wk5-14')))
    g['c'] = g.spread_line.abs()                                   # favourite's closing spread (>= 0)
    g['fm'] = np.where(g.spread_line >= 0, g.result, -g.result)    # favourite's final margin (home = fav on pick'em)
    return g


# ---------- key-number margin model: discretised normal x weight on |margin|, centred so P(cover close) = 0.5 ----------
MS = np.arange(-70, 71)
MUG = np.arange(-6, 32.01, 0.125)


def _pm(mu, sig, w):
    pm = norm.pdf((MS[None, :] - np.asarray(mu, float)[:, None]) / sig) * w[np.abs(MS)][None, :]
    return pm / pm.sum(1, keepdims=True)


def _mu_of_c(cs, sig, w):
    pg = _pm(MUG, sig, w); out = []
    for c in cs:
        x = MS - c
        cov = (pg * (x > 0)[None, :]).sum(1) + 0.5 * (pg * (x == 0)[None, :]).sum(1)
        out.append(np.interp(0.5, cov, MUG))
    return np.array(out)


def fit_margin(d, sig, iters=25):
    w = np.ones(71)
    obs = np.bincount(d.fm.abs().astype(int).clip(0, 70), minlength=71).astype(float)
    uc = np.sort(d.c.unique()); idx = np.searchsorted(uc, d.c.values)
    for _ in range(iters):
        pm = _pm(_mu_of_c(uc, sig, w)[idx], sig, w)
        e = np.zeros(71); np.add.at(e, np.abs(MS), pm.sum(0))
        r = np.where(e > 0, obs / np.maximum(e, 1e-9), 1.0)
        r[25:] = obs[25:].sum() / max(e[25:].sum(), 1e-9)
        w = w * r ** 0.7
    pm = _pm(_mu_of_c(uc, sig, w)[idx], sig, w)
    ll = -np.log(pm[np.arange(len(d)), (d.fm.values.astype(int) + 70)]).mean()
    return w, ll


_RES = results()
SIG = 13.0                                   # chosen on 2015-2023 log loss (grid 12.0 .. 15.0)
W, _ = fit_margin(_RES[(_RES.season >= 2015) & (_RES.season <= 2023)], SIG)
TSIG = 13.2                                  # SD of (total - closing total), 2015-2026
_MU = {}


def fav_pmf(c):
    """PMF over favourite margin -70..70 for a game whose market favourite spread is c."""
    c = round(float(c) * 2) / 2
    if c not in _MU:
        _MU[c] = _mu_of_c([c], SIG, W)[0]
    pm = norm.pdf((MS - _MU[c]) / SIG) * W[np.abs(MS)]
    return pm / pm.sum()


def Gf(c, h):
    """P(favourite margin + h > 0) + 0.5 P(push), market favourite spread c."""
    pm = fav_pmf(c); x = MS + h
    return float((pm * (x > 0)).sum() + 0.5 * (pm * (x == 0)).sum())


def home_p(L, Lref):
    """P(home covers handicap L) (+ half push) when the market home handicap is Lref."""
    return Gf(-Lref, L) if Lref <= 0 else 1 - Gf(Lref, -L)


def home_pv(L, Lref):
    """Vector form of home_p, evaluated once per distinct (line, reference) pair. NaN in -> NaN out."""
    d = pd.DataFrame({'L': np.asarray(L, float), 'R': np.asarray(Lref, float)})
    u = d.dropna().drop_duplicates()
    u['v'] = [home_p(a, b) for a, b in zip(u.L, u.R)]
    return d.merge(u, on=['L', 'R'], how='left').v.values


_TR = _RES[(_RES.season >= 2015) & (_RES.season <= 2023) & _RES.total_line.notna()]
TRES = np.sort((_TR.total - _TR.total_line).values)         # empirical (total - closing total), right-skewed


def _surv(d):
    d = np.asarray(d, float)
    return 1 - (np.searchsorted(TRES, d, 'right') + np.searchsorted(TRES, d, 'left')) / (2.0 * len(TRES))


def over_p(L, t, normal=False):
    """P(total > L) (+ half push) when the market total is t. Empirical residual distribution, lightly smoothed."""
    d = np.asarray(L, float) - np.asarray(t, float)
    if normal:
        return 1 - norm.cdf(d / TSIG)
    return (_surv(d - 0.5) + 2 * _surv(d) + _surv(d + 0.5)) / 4.0


# ---------- loaders ----------
def load_games():
    ev = pd.read_parquet(OA + '/events/sport=nfl/events.parquet')
    tg = pd.read_parquet(OA + '/targets/sport=nfl/game_snapshot_targets.parquet')
    ev['tip'] = pd.to_datetime(ev.commence_time, utc=True)
    ev['gameday'] = ev.tip.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    ev['h'] = ev.home_team.map(TEAM); ev['a'] = ev.away_team.map(TEAM)
    g = _RES[_RES.season >= 2024]
    G = ev.merge(g, left_on=['h', 'a', 'gameday'], right_on=['home_team', 'away_team', 'gameday'], how='inner', suffixes=('', '_g'))
    G = G[G.event_id.isin(tg.event_id)].copy()
    tg['snap'] = pd.to_datetime(tg.snapshot_ts, utc=True)
    return G, tg


def load_quotes(G, tg):
    """One row per (event, snapshot, book, featured market), pregame, two-sided. Side A = home / Over."""
    fs = sorted(glob.glob(OA + '/game_snapshots/sport=nfl/*.parquet'))
    cols = ['snapshot_ts', 'event_id', 'commence_time', 'home_team', 'away_team', 'bookmaker', 'market',
            'market_last_update', 'outcome', 'point', 'price']
    tip = G.set_index('event_id').tip; k = ['event_id', 'bookmaker', 'market']; parts = []
    for f in fs:                                                    # one file = one snapshot; pair the sides per file
        S = pd.read_parquet(f, columns=cols)
        S = S[S.event_id.isin(tip.index) & S.market.isin(['h2h', 'spreads', 'totals']) & S.price.notna()]
        if S.empty:
            continue
        S = S.assign(snap=pd.to_datetime(S.snapshot_ts, utc=True), tipr=pd.to_datetime(S.commence_time, utc=True),
                     upd=pd.to_datetime(S.market_last_update, utc=True), tip=S.event_id.map(tip))
        S = S[(S.snap < S.tipr) & (S.snap < S.tip)]                # drop in-play rows on both clocks
        if S.empty:
            continue
        tot = S.market == 'totals'
        side = np.where(tot, np.where(S.outcome == 'Over', 'A', np.where(S.outcome == 'Under', 'B', '')),
                        np.where(S.outcome == S.home_team, 'A', np.where(S.outcome == S.away_team, 'B', '')))
        S = S.assign(q=imp(S.price))
        A = S[side == 'A'].drop_duplicates(k).set_index(k)[['snap', 'point', 'q', 'price', 'upd']]
        B = S[side == 'B'].drop_duplicates(k).set_index(k)[['point', 'q', 'price']]
        parts.append(A.join(B, lsuffix='_a', rsuffix='_b', how='inner').reset_index())
    Q = pd.concat(parts, ignore_index=True); del parts
    Q['ovr'] = Q.q_a + Q.q_b - 1
    Q = Q[(Q.ovr > -0.02) & (Q.ovr < 0.15)].copy()                 # drop junk / suspended prices
    Q['p'] = Q.q_a / (Q.q_a + Q.q_b); Q['line'] = Q.point_a
    Q = Q.merge(G[['event_id', 'tip', 'season']], on='event_id')
    Q['mtt'] = (Q.tip - Q.snap).dt.total_seconds() / 60; Q['age'] = (Q.snap - Q.upd).dt.total_seconds()
    Q = Q.merge(tg[['event_id', 'snap', 'role']], on=['event_id', 'snap'], how='left')
    return Q, len(fs)


def restate(df, pcol, lcol, tocol):
    """Probability pcol quoted at line lcol, restated at line tocol (side A), using the margin / total model."""
    out = df[pcol].values.astype(float).copy(); m = df.market.values
    s = (m == 'spreads'); t = (m == 'totals')
    d = df[s]; out[s] = d[pcol].values + home_pv(d[tocol].values, d.cs.values) - home_pv(d[lcol].values, d.cs.values)
    d = df[t]; out[t] = d[pcol].values + over_p(d[tocol].values, d.ctot.values) - over_p(d[lcol].values, d.ctot.values)
    return out


def role_table(G, Q):
    """Quotes at the three roles with Pinnacle references, CLV, ex-ante edge and settlement."""
    RQ = Q[Q.role.notna()].copy()
    pin = RQ[RQ.bookmaker == 'pinnacle'].set_index(['event_id', 'market', 'role'])[['line', 'p']]
    pc = pin.xs('close', level='role').rename(columns={'line': 'pl_c', 'p': 'pp_c'})
    RQ = RQ.merge(pin.rename(columns={'line': 'pl_r', 'p': 'pp_r'}), left_on=['event_id', 'market', 'role'], right_index=True, how='left')
    RQ = RQ.merge(pc, left_on=['event_id', 'market'], right_index=True, how='left')
    cl = RQ[(RQ.role == 'close') & (RQ.market == 'spreads')].groupby('event_id').line.median().rename('cs')
    ct = RQ[(RQ.role == 'close') & (RQ.market == 'totals')].groupby('event_id').line.median().rename('ctot')
    RQ = RQ.merge(cl, on='event_id', how='left').merge(ct, on='event_id', how='left')
    RQ = RQ[RQ.pp_c.notna() & RQ.pp_r.notna()].copy()
    for c in ['line', 'pl_r', 'pl_c']:
        RQ[c] = RQ[c].fillna(0)
    RQ['pinr_at_b'] = restate(RQ, 'pp_r', 'pl_r', 'line')         # Pinnacle, same snapshot, at the book's line
    RQ['pinc_at_b'] = restate(RQ, 'pp_c', 'pl_c', 'line')         # Pinnacle close, at the book's line
    RQ['dev'] = RQ.p - RQ.pinr_at_b
    RQ['clv_a'] = RQ.pinc_at_b - RQ.q_a; RQ['clv_b'] = (1 - RQ.pinc_at_b) - RQ.q_b
    RQ['edge_a'] = RQ.pinr_at_b - RQ.q_a; RQ['edge_b'] = (1 - RQ.pinr_at_b) - RQ.q_b
    RQ = RQ.merge(G[['event_id', 'result', 'total', 'slot', 'prime', 'phase', 'week', 'game_type']], on='event_id')
    m = RQ.market.values
    xa = np.where(m == 'h2h', RQ.result.values, np.where(m == 'spreads', RQ.result.values + RQ.line.values, RQ.total.values - RQ.line.values))
    RQ['win_a'] = np.where(xa > 0, 1.0, np.where(xa == 0, np.nan, 0.0)); RQ['win_b'] = np.where(xa < 0, 1.0, np.where(xa == 0, np.nan, 0.0))
    RQ['roi_a'] = np.where(np.isnan(RQ.win_a), 0.0, RQ.win_a / RQ.q_a - 1); RQ['roi_b'] = np.where(np.isnan(RQ.win_b), 0.0, RQ.win_b / RQ.q_b - 1)
    return RQ


def long_sides(D):
    """Two rows per quote: one per side, with that side's price, CLV, edge and result."""
    A = D.assign(side='A', clv=D.clv_a, edge=D.edge_a, win=D.win_a, roi=D.roi_a, q=D.q_a, pfair=D.pinc_at_b)
    B = D.assign(side='B', clv=D.clv_b, edge=D.edge_b, win=D.win_b, roi=D.roi_b, q=D.q_b, pfair=1 - D.pinc_at_b)
    return pd.concat([A, B], ignore_index=True)


def cboot(df, col, cluster='event_id', B=2000, seed=SEED):
    """Cluster-bootstrap 95% interval for the mean of col (NaN rows dropped)."""
    d = df[[cluster, col]].dropna()
    s = d.groupby(cluster)[col].agg(['sum', 'size']); n = len(s)
    if n < 5:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed); idx = rng.integers(0, n, size=(B, n))
    est = s['sum'].values[idx].sum(1) / s['size'].values[idx].sum(1)
    return (float(np.quantile(est, .025)), float(np.quantile(est, .975)))


def load_event_odds(kind):
    fs = sorted(glob.glob(OA + '/event_odds/sport=nfl/kind=' + kind + '/*.parquet'))
    E = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    E = E[E.market.notna() & E.price.notna()].copy()
    E['snap'] = pd.to_datetime(E.snapshot_ts, utc=True); E['tipr'] = pd.to_datetime(E.commence_time, utc=True)
    E['q'] = imp(E.price)
    return E[E.snap < E.tipr].copy(), len(fs)


def devig(qa, qb, method='prop'):
    """No-vig P(A) from two raw implied probabilities."""
    qa = np.asarray(qa, float); qb = np.asarray(qb, float)
    if method == 'prop':
        return qa / (qa + qb)
    if method == 'add':
        return qa - (qa + qb - 1) / 2
    if method == 'power':
        lo = np.full_like(qa, 0.3); hi = np.full_like(qa, 5.0)
        for _ in range(60):
            k = (lo + hi) / 2; s = qa ** k + qb ** k
            lo = np.where(s >= 1, k, lo); hi = np.where(s < 1, k, hi)
        k = (lo + hi) / 2
        return qa ** k / (qa ** k + qb ** k)
    if method == 'shin':
        s = qa + qb; z = np.zeros_like(qa)
        for _ in range(200):
            pa = (np.sqrt(z ** 2 + 4 * (1 - z) * qa ** 2 / s) - z) / (2 * (1 - z))
            pb = (np.sqrt(z ** 2 + 4 * (1 - z) * qb ** 2 / s) - z) / (2 * (1 - z))
            z = np.clip(z + 0.5 * (pa + pb - 1), 0, 0.4)
        return pa / (pa + pb)
    raise ValueError(method)


CORE = ['pinnacle', 'lowvig', 'betonlineag', 'draftkings', 'fanduel', 'betmgm', 'williamhill_us', 'betrivers', 'bovada', 'betus']


def main_lines(Q):
    """Consensus (median of CORE books) home handicap and total per event and role."""
    R0 = Q[Q.role.notna() & Q.bookmaker.isin(CORE)]
    s = R0[R0.market == 'spreads'].groupby(['event_id', 'role']).line.median().unstack('role').add_prefix('s_')
    t = R0[R0.market == 'totals'].groupby(['event_id', 'role']).line.median().unstack('role').add_prefix('t_')
    return s.join(t, how='outer')


def ladder_table(G, Q, kind='close_alts'):
    """Alt spread / total rungs, two-sided, one row per (event, book, market, line). Side A = home / Over."""
    E, nf = load_event_odds(kind)
    E = E[E.market.isin(['alternate_spreads', 'alternate_totals']) & E.event_id.isin(G.event_id)].copy()
    tot = E.market == 'alternate_totals'
    E['hl'] = np.where(tot, E.point, np.where(E.outcome == E.home_team, E.point, -E.point))
    E['side'] = np.where(tot, np.where(E.outcome == 'Over', 'A', 'B'), np.where(E.outcome == E.home_team, 'A', 'B'))
    k = ['event_id', 'bookmaker', 'market', 'hl']
    A = E[E.side == 'A'].drop_duplicates(k).set_index(k)[['q', 'price']]
    B = E[E.side == 'B'].drop_duplicates(k).set_index(k)[['q', 'price']]
    L = A.join(B, lsuffix='_a', rsuffix='_b', how='inner').reset_index()
    L['ovr'] = L.q_a + L.q_b - 1
    L = L[(L.ovr > 0) & (L.ovr < 0.30)].copy()
    ml = main_lines(Q)[['s_close', 't_close']].rename(columns={'s_close': 'cs', 't_close': 'ctot'})
    L = L.merge(ml, left_on='event_id', right_index=True, how='inner')
    L = L.merge(G[['event_id', 'season', 'result', 'total', 'week', 'game_type', 'slot', 'prime', 'phase']], on='event_id')
    L = L[L.cs.notna() & L.ctot.notna()].copy()
    sp = (L.market == 'alternate_spreads').values
    L['pm_a'] = np.nan
    L.loc[sp, 'pm_a'] = home_pv(L.hl.values[sp], L.cs.values[sp])
    L.loc[~sp, 'pm_a'] = over_p(L.hl.values[~sp], L.ctot.values[~sp])
    x = np.where(sp, L.result.values + L.hl.values, L.total.values - L.hl.values)
    L['win_a'] = np.where(x > 0, 1.0, np.where(x == 0, np.nan, 0.0))
    L['half'] = (L.hl % 1 != 0)
    return L, nf


def ladder_long(L):
    """One row per rung side: raw price q, no-vig variants, model prob pm, result, leg type and cushion vs the main line."""
    out = []
    for s in ['A', 'B']:
        a = s == 'A'
        D = L.copy()
        D['side'] = s
        D['q'] = D.q_a if a else D.q_b
        qo = D.q_b if a else D.q_a
        D['p_prop'] = devig(D.q.values, qo.values, 'prop'); D['p_pow'] = devig(D.q.values, qo.values, 'power'); D['p_add'] = devig(D.q.values, qo.values, 'add')
        D['pm'] = D.pm_a if a else 1 - D.pm_a
        D['win'] = D.win_a if a else 1 - D.win_a
        sp = D.market == 'alternate_spreads'
        th = np.where(a, D.hl, -D.hl); tm = np.where(a, D.cs, -D.cs)          # team's handicap, team's main handicap
        D['cushion'] = np.where(sp, th - tm, np.where(a, D.ctot - D.hl, D.hl - D.ctot))
        D['th'] = np.where(sp, th, D.hl)
        D['leg'] = np.where(sp, np.where(tm < 0, 'spread_fav', np.where(tm > 0, 'spread_dog', 'spread_pk')), 'total_over' if a else 'total_under')
        D['main_abs'] = np.where(sp, np.abs(D.cs), D.ctot)
        out.append(D)
    return pd.concat(out, ignore_index=True)


SHARP4 = ['pinnacle', 'circasports', 'lowvig', 'betonlineag']


def steam_rows(G, Q, max_gap=70, thr=0.01, K=4, min_books=8):
    """Windows = consecutive snapshots of one game <= max_gap minutes apart. A book 'moves' when its no-vig price,
    restated at its earlier line, shifts by >= thr. Steam: >= K books move the same way, <= 1 the other way, and at
    least one of SHARP4 is among the movers. Returns (windows, book rows at the window end with prices and results)."""
    ml = main_lines(Q)[['s_close', 't_close']].rename(columns={'s_close': 'cs', 't_close': 'ctot'})
    Q = Q.merge(ml, left_on='event_id', right_index=True, how='left')
    gk = ['event_id', 'market', 'bookmaker']
    B = Q[Q.bookmaker.isin(BOOKS)].sort_values(gk + ['snap']).copy()
    B['snap0'] = B.groupby(gk).snap.shift(1); B['line0'] = B.groupby(gk).line.shift(1); B['p0'] = B.groupby(gk).p.shift(1)
    B = B[B.snap0.notna()].copy(); B['gap'] = (B.snap - B.snap0).dt.total_seconds() / 60
    B = B[B.gap <= max_gap].copy()
    for c in ['line', 'line0']:
        B[c] = B[c].fillna(0)
    B['d'] = restate(B, 'p', 'line', 'line0') - B.p0
    B['up'] = B.d >= thr; B['dn'] = B.d <= -thr
    B['sup'] = B.up & B.bookmaker.isin(SHARP4); B['sdn'] = B.dn & B.bookmaker.isin(SHARP4)
    wk = ['event_id', 'market', 'snap']
    Wn = B.groupby(wk).agg(n=('d', 'size'), up=('up', 'sum'), dn=('dn', 'sum'), sup=('sup', 'sum'), sdn=('sdn', 'sum'),
                           med=('d', 'median'), mtt=('mtt', 'first'), gap=('gap', 'first')).reset_index()
    Wn = Wn[Wn.n >= min_books].copy()
    Wn['dir'] = np.where((Wn.up >= K) & (Wn.dn <= 1) & (Wn.sup >= 1), 1, np.where((Wn.dn >= K) & (Wn.up <= 1) & (Wn.sdn >= 1), -1, 0))
    Wn['nmove'] = np.where(Wn.dir > 0, Wn.up, np.where(Wn.dir < 0, Wn.dn, 0))
    B = B.merge(Wn[wk + ['dir', 'nmove', 'n']], on=wk, how='inner')
    pin = Q[Q.bookmaker == 'pinnacle']
    pr = pin.set_index(wk)[['line', 'p']].rename(columns={'line': 'pl_r', 'p': 'pp_r'})
    pc = pin[pin.role == 'close'].set_index(['event_id', 'market'])[['line', 'p']].rename(columns={'line': 'pl_c', 'p': 'pp_c'})
    B = B.merge(pr, left_on=wk, right_index=True, how='left').merge(pc, left_on=['event_id', 'market'], right_index=True, how='left')
    for c in ['pl_r', 'pl_c']:
        B[c] = B[c].fillna(0)
    B['pinr_at_b'] = restate(B, 'pp_r', 'pl_r', 'line'); B['pinc_at_b'] = restate(B, 'pp_c', 'pl_c', 'line')
    B = B.merge(G[['event_id', 'result', 'total']], on='event_id')
    m = B.market.values
    xa = np.where(m == 'h2h', B.result.values, np.where(m == 'spreads', B.result.values + B.line.values, B.total.values - B.line.values))
    s = np.where(B.dir.values >= 0, 1, -1)                              # steam side (side A when no steam)
    B['q_s'] = np.where(s > 0, B.q_a, B.q_b)                           # price of the steam side at the window end
    B['win_s'] = np.where(xa * s > 0, 1.0, np.where(xa == 0, np.nan, 0.0))
    B['roi_s'] = np.where(np.isnan(B.win_s), 0.0, B.win_s / B.q_s - 1)
    B['q_f'] = np.where(s > 0, B.q_b, B.q_a)                           # fade side
    B['win_f'] = 1 - B.win_s; B['roi_f'] = np.where(np.isnan(B.win_f), 0.0, B.win_f / B.q_f - 1)
    B['fair_c'] = np.where(s > 0, B.pinc_at_b, 1 - B.pinc_at_b)        # Pinnacle close fair value of the steam side
    B['fair_r'] = np.where(s > 0, B.pinr_at_b, 1 - B.pinr_at_b)        # Pinnacle fair value at the window end
    B['clv_s'] = B.fair_c - B.q_s; B['cont'] = B.fair_c - B.fair_r     # CLV of following; continuation after the window
    B['mover'] = B.d * s >= thr; B['lag'] = B.d.abs() < 0.0025
    return Wn, B


PROP_STAT = {'player_pass_yds': 'passing_yards', 'player_pass_yds_alternate': 'passing_yards',
             'player_rush_yds': 'rushing_yards', 'player_rush_yds_alternate': 'rushing_yards',
             'player_reception_yds': 'receiving_yards', 'player_reception_yds_alternate': 'receiving_yards',
             'player_receptions': 'receptions', 'player_receptions_alternate': 'receptions',
             'player_pass_tds': 'passing_tds', 'player_anytime_td': 'any_td'}


def norm_name(s):
    s = str(s).lower().replace('.', '').replace("'", '').replace('-', ' ')
    w = [x for x in s.split() if x not in ('jr', 'sr', 'ii', 'iii', 'iv', 'v')]
    return ' '.join(w)


def props_table(G, kind='close'):
    """Player-prop quotes joined to nflverse player-week stats. val is NaN when the player has no stat row
    for that team and week (inactive, or played without recording a stat: the file cannot tell which)."""
    E, nf = load_event_odds(kind)
    E = E[E.market.isin(list(PROP_STAT))].merge(G[['event_id', 'season', 'week', 'h', 'a']], on='event_id')
    cols = ['passing_yards', 'passing_tds', 'rushing_yards', 'rushing_tds', 'receptions', 'receiving_yards', 'receiving_tds',
            'special_teams_tds', 'def_tds']
    fr = []
    for season in sorted(E.season.unique()):
        st = pd.read_csv(ROOT + '/data/raw/nfl_week_%d.csv' % season, usecols=['player_display_name', 'week', 'team'] + cols)
        st[cols] = st[cols].fillna(0)
        st['any_td'] = st.rushing_tds + st.receiving_tds + st.special_teams_tds + st.def_tds
        st['nm'] = st.player_display_name.map(norm_name); st['season'] = season
        fr.append(st)
    st = pd.concat(fr, ignore_index=True)
    lg = st.melt(id_vars=['season', 'week', 'team', 'nm'], value_vars=sorted(set(PROP_STAT.values())), var_name='stat', value_name='val')
    lg = lg.drop_duplicates(['season', 'week', 'team', 'nm', 'stat'])
    E['nm'] = E.player.map(norm_name); E['stat'] = E.market.map(PROP_STAT)
    k = ['season', 'week', 'nm', 'stat']
    E = E.merge(lg.rename(columns={'team': 'h', 'val': 'vh'}), on=k + ['h'], how='left')
    E = E.merge(lg.rename(columns={'team': 'a', 'val': 'va'}), on=k + ['a'], how='left')
    E['val'] = E.vh.fillna(E.va)
    o = E.outcome.values; v = E.val.values; p = E.point.values
    win = np.where(o == 'Over', v > p, np.where(o == 'Under', v < p, np.where(o == 'Yes', v >= 1, v < 1))).astype(float)
    push = np.isin(o, ['Over', 'Under']) & (v == p)
    E['win'] = np.where(np.isnan(v) | push, np.nan, win)
    E['has_row'] = E.val.notna()
    return E, nf


def calib(D, by, pcols=('q', 'p_prop', 'p_pow', 'p_add', 'pm'), cluster='event_id'):
    """Calibration by group: hit rate vs each probability column, with game-clustered 95% CI of the gap (pp)."""
    rows = []
    for key, x in D.groupby(by, observed=True):
        x = x[x.win.notna()]
        if len(x) == 0:
            continue
        r = {'grp': key, 'n': len(x), 'games': x[cluster].nunique(), 'hit': 100 * x.win.mean()}
        for c in pcols:
            lo, hi = cboot(x.assign(_d=x.win - x[c]), '_d', cluster=cluster)
            r[c] = 100 * x[c].mean(); r['hit-' + c] = 100 * (x.win - x[c]).mean(); r[c + '_lo'] = 100 * lo; r[c + '_hi'] = 100 * hi
        rows.append(r)
    return pd.DataFrame(rows)


# ============================== report tables ==============================
REPORT = ROOT + '/research/claude_architect/reports/cla-042_odds_api_historical_nfl_closing_line_value__alt.md'
OUT = {}
BK = ['pinnacle', 'lowvig', 'betonlineag', 'matchbook', 'circasports', 'draftkings', 'fanduel', 'betmgm', 'williamhill_us',
      'betrivers', 'fanatics', 'bovada', 'betus', 'mybookieag']
EDGE_BOOKS = US_RETAIL + ['lowvig', 'betonlineag']
ROLE_LAB = [('open', 'T-96h'), ('t60', 'T-60'), ('close', 'close')]


def md(df, nd=2):
    def f(v):
        if isinstance(v, (float, np.floating)):
            return '' if np.isnan(v) else ('%.' + str(nd) + 'f') % v
        if isinstance(v, (int, np.integer)):
            return '%d' % v
        return str(v)
    num = [pd.api.types.is_numeric_dtype(df[c]) for c in df.columns]
    head = '| ' + ' | '.join(str(c) for c in df.columns) + ' |'
    sep = '|' + '|'.join('---:' if n else '---' for n in num) + '|'
    return '\n'.join([head, sep] + ['| ' + ' | '.join(f(v) for v in r) + ' |' for r in df.itertuples(index=False, name=None)])


def put(name, df, nd=2):
    OUT[name] = md(df, nd)
    print('\n[' + name + ']'); print(OUT[name])


def save_cache():
    """Keep generated tables in a cache block at the end of the report (the only file this study writes)."""
    txt = open(REPORT).read()
    for k, v in OUT.items():
        a = '<!--CACHE ' + k + '-->'; b = '<!--/CACHE ' + k + '-->'
        blk = a + '\n' + v + '\n' + b
        txt = (txt.split(a)[0] + blk + txt.split(b, 1)[1]) if a in txt else (txt.rstrip('\n') + '\n' + blk + '\n')
    open(REPORT, 'w').write(txt)
    print('cached', len(OUT), 'tables')


def ci(m, lo, hi, nd=2):
    f = '%.' + str(nd) + 'f'
    return (f + ' [' + f + ', ' + f + ']') % (m, lo, hi)


def rt(s):
    s = pd.Series(s).dropna(); n = len(s)
    if n == 0:
        return ''
    p = s.mean()
    return '%.1f ± %.1f (n=%d)' % (100 * p, 196 * np.sqrt(p * (1 - p) / n), n)


def ctx():
    G, tg = load_games(); Q, nf = load_quotes(G, tg)
    print('snapshot files', nf, 'games', len(G), G.groupby('season').size().to_dict(), 'quotes', len(Q))
    return {'G': G, 'tg': tg, 'Q': Q, 'nf': nf}


def run_inv(C):
    G, Q = C['G'], C['Q']; R = Q[Q.role.notna()]; rows = []
    for s, g in G.groupby('season'):
        q = Q[Q.event_id.isin(g.event_id)]; r = R[R.event_id.isin(g.event_id)]
        ps = r[(r.bookmaker == 'pinnacle') & (r.market == 'spreads')]
        rows.append({'season': s, 'games with result': len(g), 'regular': int((g.game_type == 'REG').sum()), 'playoff': int((g.game_type != 'REG').sum()),
                     'first kick-off': g.gameday.min(), 'last kick-off': g.gameday.max(),
                     'pregame snapshots per game': q.groupby('event_id').snap.nunique().mean(),
                     'books with a spread at close (median)': r[(r.role == 'close') & (r.market == 'spreads')].groupby('event_id').bookmaker.nunique().median(),
                     'Pinnacle spread at T-96h': ps[ps.role == 'open'].event_id.nunique(), 'at T-60': ps[ps.role == 't60'].event_id.nunique(),
                     'at close': ps[ps.role == 'close'].event_id.nunique()})
    put('inv', pd.DataFrame(rows), 1)
    lag = R.drop_duplicates(['event_id', 'role']).groupby('role').mtt.agg(['min', 'median', 'max']).reindex(['open', 't60', 'close']).reset_index()
    lag.columns = ['role', 'min minutes before kick-off', 'median', 'max']
    put('lag', lag, 1)
    age = R.groupby('role').age.agg(['median', lambda s: s.quantile(.9), lambda s: s.quantile(.99)]).reindex(['open', 't60', 'close']).reset_index()
    age.columns = ['role', 'median quote age, s', 'p90', 'p99']
    put('age', age, 0)


def run_A(C):
    """Book-level tables: hold, deviation from Pinnacle, CLV, ex-ante edge rule, lead-lag, closing accuracy."""
    G, Q = C['G'], C['Q']; RQ = role_table(G, Q); D = RQ[RQ.bookmaker.isin(BK)]
    cl = D[D.role == 'close']
    t = (cl.groupby(['bookmaker', 'market']).ovr.mean() * 100).unstack('market')
    t['games'] = cl[cl.market == 'spreads'].groupby('bookmaker').event_id.nunique()
    t = t.reindex([b for b in BK if b in t.index]).reset_index()[['bookmaker', 'games', 'h2h', 'spreads', 'totals']]
    t.columns = ['book', 'games', 'moneyline hold %', 'spread hold %', 'total hold %']
    put('hold', t.assign(games=t.games.fillna(0).astype(int)))
    x = D[D.bookmaker != 'pinnacle'].assign(ad=lambda d: d.dev.abs() * 100)
    t = x.groupby(['bookmaker', 'market', 'role']).ad.mean().unstack(['market', 'role'])
    g2 = x[x.role == 'close'].assign(g=lambda d: (d.ad >= 2) * 100.0).groupby(['bookmaker', 'market']).g.mean().unstack('market')
    out = pd.DataFrame({'book': [b for b in BK if b in t.index]})
    for mk, lab in [('spreads', 'spread'), ('totals', 'total'), ('h2h', 'ML')]:
        for r, rl in ROLE_LAB:
            out[lab + ' ' + rl] = t[(mk, r)].reindex(out.book).values
        out[lab + ' >=2pp at close %'] = g2[mk].reindex(out.book).values
    put('dev', out)
    Lg = long_sides(D)
    for mk in ['spreads', 'totals', 'h2h']:
        rows = []
        for b in BK:
            r = {'book': b}
            for role, rl in ROLE_LAB[:2]:
                v = Lg[(Lg.market == mk) & (Lg.role == role) & (Lg.bookmaker == b)].clv * 100
                if len(v) < 60:
                    continue
                r.update({rl + ' bets': len(v), rl + ' mean': v.mean(), rl + ' sd': v.std(), rl + ' p10': v.quantile(.1), rl + ' p90': v.quantile(.9),
                          rl + ' >0 %': (v > 0).mean() * 100})
            if len(r) > 1:
                rows.append(r)
        put('clv_' + mk, pd.DataFrame(rows))
    rows = []
    for mk in ['spreads', 'totals', 'h2h']:
        for role, rl in ROLE_LAB[:2]:
            for lab, sel in [('Pinnacle', ['pinnacle']), ('US retail, 9 books', US_RETAIL)]:
                v = Lg[(Lg.market == mk) & (Lg.role == role) & Lg.bookmaker.isin(sel)].clv * 100
                rows.append({'market': mk, 'bet at': rl, 'book': lab, 'bets': len(v), 'mean': v.mean(), 'sd': v.std(), 'p5': v.quantile(.05), 'p25': v.quantile(.25),
                             'median': v.median(), 'p75': v.quantile(.75), 'p95': v.quantile(.95), '>0 %': (v > 0).mean() * 100, '>=+2pp %': (v >= 2).mean() * 100})
    put('clvq', pd.DataFrame(rows))
    rows = []
    for mk in ['spreads', 'totals', 'h2h']:
        for role, rl in ROLE_LAB:
            x = Lg[(Lg.market == mk) & (Lg.role == role) & Lg.bookmaker.isin(EDGE_BOOKS) & (Lg.edge > 0)]
            if len(x) < 20:
                continue
            a, b = cboot(x, 'clv'); c, d = cboot(x, 'roi')
            rows.append({'market': mk, 'bet at': rl, 'bets': len(x), 'games': x.event_id.nunique(), 'mean edge at bet, pp': 100 * x.edge.mean(),
                         'CLV vs Pinnacle close, pp [95% CI]': ci(100 * x.clv.mean(), 100 * a, 100 * b), 'avg price %': 100 * x.q.mean(), 'hit %': 100 * x.win.mean(),
                         'ROI % [95% CI]': ci(100 * x.roi.mean(), 100 * c, 100 * d, 1)})
    put('edge', pd.DataFrame(rows))
    bc = RQ[RQ.role == 'close'].set_index(['event_id', 'market', 'bookmaker'])[['line', 'p']].rename(columns={'line': 'bl_c', 'p': 'bp_c'})
    X = RQ[(RQ.role != 'close') & RQ.bookmaker.isin(BK) & (RQ.bookmaker != 'pinnacle')].merge(bc, left_on=['event_id', 'market', 'bookmaker'], right_index=True, how='inner')
    X['bl_c'] = X.bl_c.fillna(0); X['bc_at_b'] = restate(X, 'bp_c', 'bl_c', 'line')
    X['d_pin'] = X.pinc_at_b - X.pinr_at_b; X['d_book'] = X.bc_at_b - X.p
    X = X[X.dev.abs() > 0.005]

    def ll(x):
        s = x.assign(a=x.dev * x.d_pin, b=-x.dev * x.d_book, c=x.dev ** 2).groupby('event_id')[['a', 'b', 'c']].sum().values
        rng = np.random.default_rng(SEED); S = s[rng.integers(0, len(s), size=(1000, len(s)))].sum(1)
        q = lambda v: np.quantile(v, [.025, .975])
        return (s[:, 0].sum() / s[:, 2].sum(), q(S[:, 0] / S[:, 2]), s[:, 1].sum() / s[:, 2].sum(), q(S[:, 1] / S[:, 2]), q((S[:, 1] - S[:, 0]) / S[:, 2]))

    def llrow(x, d):
        bp, cp, bb, cb, cd = ll(x)
        d.update({'gaps': len(x), 'games': x.event_id.nunique(), 'mean abs gap, pp': 100 * x.dev.abs().mean(),
                  'share closed by Pinnacle moving [95% CI]': ci(bp, cp[0], cp[1]), 'share closed by the book moving [95% CI]': ci(bb, cb[0], cb[1]),
                  'book minus Pinnacle, 95% CI': '[%.2f, %.2f]' % (cd[0], cd[1])})
        return d
    rows = []
    for mk in ['spreads', 'totals', 'h2h']:
        for role, rl in ROLE_LAB[:2]:
            x = X[(X.market == mk) & (X.role == role) & X.bookmaker.isin(US_RETAIL)]
            rows.append(llrow(x, {'market': mk, 'from': rl}))
    put('leadlag', pd.DataFrame(rows))
    rows = []
    for mk in ['spreads', 'totals']:
        for b in ['lowvig', 'betonlineag', 'matchbook', 'draftkings', 'fanduel', 'betmgm', 'williamhill_us', 'betrivers', 'bovada']:
            x = X[(X.market == mk) & (X.role == 't60') & (X.bookmaker == b)]
            if x.event_id.nunique() >= 40:
                rows.append(llrow(x, {'market': mk, 'book': b}))
    put('leadlag_book', pd.DataFrame(rows))
    c = RQ[(RQ.role == 'close') & (RQ.market == 'h2h') & RQ.win_a.notna()]
    c = c.assign(b=(c.p - c.win_a) ** 2, bp=(c.pp_c - c.win_a) ** 2); rows = []
    for b in BK[1:]:
        x = c[c.bookmaker == b]
        if len(x) < 100:
            continue
        lo, hi = cboot(x.assign(z=x.b - x.bp), 'z')
        rows.append({'book': b, 'games': len(x), 'Brier': x.b.mean(), 'Pinnacle Brier, same games': x.bp.mean(),
                     'difference x1000 [95% CI]': ci(1000 * (x.b - x.bp).mean(), 1000 * lo, 1000 * hi)})
    put('acc', pd.DataFrame(rows), 4)


def run_B(C):
    """Movement tables: Pinnacle move sizes, momentum, key numbers, follow / fade on spreads and totals."""
    G, Q = C['G'], C['Q']; RQ = role_table(G, Q); pin = RQ[RQ.bookmaker == 'pinnacle']; rows = []; mom = []
    for mk in ['spreads', 'totals', 'h2h']:
        w = pin[pin.market == mk].pivot(index='event_id', columns='role', values=['line', 'p', 'pinc_at_b'])
        for a, al in [('open', 'T-96h to close'), ('t60', 'T-60 to close')]:
            dl = (w[('line', 'close')] - w[('line', a)]).dropna(); dp = ((w[('pinc_at_b', a)] - w[('p', a)]) * 100).dropna()
            h = mk == 'h2h'
            rows.append({'market': mk, 'window': al, 'games': len(dp), 'line unchanged %': np.nan if h else (dl == 0).mean() * 100,
                         'moved >=1 pt %': np.nan if h else (dl.abs() >= 1).mean() * 100, 'moved >=2 pt %': np.nan if h else (dl.abs() >= 2).mean() * 100,
                         'mean abs, pt': np.nan if h else dl.abs().mean(), 'mean abs, pp': dp.abs().mean(), 'sd, pp': dp.std(), 'median abs, pp': dp.abs().median(),
                         'p90 abs, pp': dp.abs().quantile(.9), '>=2pp %': (dp.abs() >= 2).mean() * 100, '>=5pp %': (dp.abs() >= 5).mean() * 100})
        ww = w.dropna(); full = ww[('pinc_at_b', 'open')] - ww[('p', 'open')]; late = ww[('pinc_at_b', 't60')] - ww[('p', 't60')]; early = full - late
        big = early.abs() >= 0.03
        mom.append({'market': mk, 'games': len(ww), 'sd of T-96h to T-60 move, pp': 100 * early.std(), 'sd of T-60 to close move, pp': 100 * late.std(),
                    'correlation early vs late': np.corrcoef(early, late)[0, 1], 'last-hour share of move variance %': 100 * late.var() / (late.var() + early.var()),
                    'early moves >=3pp': int(big.sum()), 'late move same sign %': 100 * (np.sign(early[big]) == np.sign(late[big])).mean(),
                    'mean late move in early direction, pp': 100 * (late[big] * np.sign(early[big])).mean()})
    put('moves', pd.DataFrame(rows)); put('momentum', pd.DataFrame(mom))
    ml = main_lines(Q); gi = G.set_index('event_id')[['season', 'result', 'total', 'slot', 'prime', 'phase', 'roof']]
    M = ml.join(gi, how='inner').dropna(subset=['s_open', 's_close']).copy()
    sgn = np.where(M.s_close < 0, 1, np.where(M.s_close > 0, -1, np.where(M.s_open <= 0, 1, -1)))
    M['fo'] = -M.s_open * sgn; M['ft'] = -M.s_t60 * sgn; M['fc'] = -M.s_close * sgn; M['fm'] = M.result * sgn; M['d'] = M.fc - M.fo
    rows = []
    for k in [3, 7, 6, 10, 14]:
        on = M[M.fo == k]; near = M[(M.fo - k).abs() == 0.5]
        cross = ((M.fo < k) & (M.fc > k)) | ((M.fo > k) & (M.fc < k))
        rows.append({'key': k, 'opened on key': len(on), 'still on key at close %': 100 * (on.fc == k).mean(), 'opened half a point away': len(near),
                     'of those, moved onto key %': 100 * (near.fc == k).mean(), 'of those, unchanged %': 100 * (near.d == 0).mean(),
                     'crossed through key, games': int(cross.sum()), 'closed on key': int((M.fc == k).sum()),
                     'favourite won by exactly key': int((M.fm == k).sum()), 'underdog won by exactly key': int((M.fm == -k).sum())})
    put('key', pd.DataFrame(rows), 1)
    put('keyall', pd.DataFrame([{'games': len(M), 'unchanged %': 100 * (M.d == 0).mean(), 'moved toward favourite %': 100 * (M.d > 0).mean(),
                                 'moved toward underdog %': 100 * (M.d < 0).mean(), 'mean move, pt': M.d.mean(), 'mean abs move, pt': M.d.abs().mean(),
                                 'moved >=1 pt %': 100 * (M.d.abs() >= 1).mean(), 'moved >=2 pt %': 100 * (M.d.abs() >= 2).mean()}]))
    t = M.groupby('fo').agg(games=('d', 'size'), unch=('d', lambda s: 100 * (s == 0).mean()), mad=('d', lambda s: s.abs().mean())).reset_index()
    t = t[t.fo.isin([1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5.5, 6, 6.5, 7, 7.5, 8.5, 9.5, 10, 10.5, 13.5, 14])]
    t.columns = ['favourite spread at T-96h', 'games', 'unchanged at close %', 'mean abs move, pt']
    put('stick', t, 1)

    def ats(fm, line):
        x = fm - line
        return np.where(x > 0, 1.0, np.where(x == 0, np.nan, 0.0))
    M['cov_c'] = ats(M.fm, M.fc); M['cov_o'] = ats(M.fm, M.fo); rows = []
    for lab, x in [('all games', M), ('moved toward favourite', M[M.d > 0]), ('moved toward underdog', M[M.d < 0]), ('unchanged', M[M.d == 0]),
                   ('toward favourite by >=1 pt', M[M.d >= 1]), ('toward underdog by >=1 pt', M[M.d <= -1])]:
        rows.append({'consensus move T-96h to close': lab, 'games': len(x), 'favourite covers closing line %': rt(x.cov_c),
                     'favourite covers T-96h line %': rt(x.cov_o), 'favourite wins outright %': rt((x.fm > 0).astype(float))})
    put('follow_sp', pd.DataFrame(rows))
    mv = M[M.d != 0].copy(); s = np.sign(mv.d)
    mv['early'] = np.where(s > 0, mv.cov_o, 1 - mv.cov_o); mv['late'] = np.where(s > 0, mv.cov_c, 1 - mv.cov_c); rows = []
    for lab, x in [('all seasons', mv)] + [(str(k), v) for k, v in mv.groupby('season')]:
        rows.append({'season': lab, 'games with a move': len(x), 'side the market moved toward covers the T-96h line %': rt(x.early),
                     'same side covers the closing line %': rt(x.late)})
    put('follow_sp_season', pd.DataFrame(rows))
    T = ml.join(gi, how='inner').dropna(subset=['t_open', 't_close']).copy(); T['d'] = T.t_close - T.t_open; T['dl'] = T.t_close - T.t_t60; rows = []
    for lab, v in [('T-96h to close', T.d), ('T-60 to close', T.dl.dropna())]:
        rows.append({'window': lab, 'games': len(v), 'unchanged %': 100 * (v == 0).mean(), 'up %': 100 * (v > 0).mean(), 'down %': 100 * (v < 0).mean(),
                     'mean move, pt': v.mean(), 'mean abs, pt': v.abs().mean(), '>=1 pt %': 100 * (v.abs() >= 1).mean(), '>=2 pt %': 100 * (v.abs() >= 2).mean(),
                     '>=3 pt %': 100 * (v.abs() >= 3).mean()})
    put('tot_moves', pd.DataFrame(rows))

    def ou(tot, line):
        x = tot - line
        return np.where(x > 0, 1.0, np.where(x == 0, np.nan, 0.0))
    T['ov_c'] = ou(T.total, T.t_close); T['ov_o'] = ou(T.total, T.t_open); rows = []
    for lab, x in [('all games', T), ('total moved up', T[T.d > 0]), ('total moved down', T[T.d < 0]), ('unchanged', T[T.d == 0]), ('up by >=1 pt', T[T.d >= 1]),
                   ('down by >=1 pt', T[T.d <= -1]), ('last hour up', T[T.dl > 0]), ('last hour down', T[T.dl < 0])]:
        rows.append({'consensus total move': lab, 'games': len(x), 'Over wins at closing number %': rt(x.ov_c), 'Over wins at T-96h number %': rt(x.ov_o),
                     'mean final minus closing total': (x.total - x.t_close).mean()})
    put('follow_tot', pd.DataFrame(rows))
    mv = T[T.d != 0].copy(); s = np.sign(mv.d)
    mv['early'] = np.where(s > 0, mv.ov_o, 1 - mv.ov_o); mv['late'] = np.where(s > 0, mv.ov_c, 1 - mv.ov_c); rows = []
    for lab, x in [('all seasons', mv)] + [(str(k), v) for k, v in mv.groupby('season')]:
        rows.append({'season': lab, 'games with a move': len(x), 'side the market moved toward wins at the T-96h number %': rt(x.early),
                     'same side wins at the closing number %': rt(x.late)})
    put('follow_tot_season', pd.DataFrame(rows))
    J = M[['d', 'cov_c', 'fm']].join(T[['d', 'ov_c', 'prime', 'phase', 'slot']].rename(columns={'d': 'dt'}), how='inner'); rows = []
    for col in ['prime', 'phase']:
        for k, x in J.groupby(col):
            rows.append({'split': col, 'group': str(k), 'games': len(x), 'mean abs spread move, pt': x.d.abs().mean(), 'spread moved >=1 pt %': 100 * (x.d.abs() >= 1).mean(),
                         'mean abs total move, pt': x.dt.abs().mean(), 'total moved down %': 100 * (x.dt < 0).mean(), 'favourite covers close %': rt(x.cov_c),
                         'Over at close %': rt(x.ov_c)})
    put('mv_split', pd.DataFrame(rows))


def _lad_fmt(t):
    o = pd.DataFrame({'group': t.grp.astype(str), 'rung-sides': t.n, 'games': t.games, 'price %': t.q, 'hit %': t.hit})
    o['hit − price [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-q'], t.q_lo, t.q_hi)]
    o['additive no-vig %'] = t.p_add
    o['hit − additive [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-p_add'], t.p_add_lo, t.p_add_hi)]
    o['hit − proportional'] = t['hit-p_prop']; o['hit − power'] = t['hit-p_pow']
    o['model %'] = t.pm
    o['hit − model [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-pm'], t.pm_lo, t.pm_hi)]
    return o


def run_C(C):
    """Alt-ladder tables: calibration by price band, leg type, book, season; consensus; dispersion; key-number mass."""
    G, Q = C['G'], C['Q']; L, nfa = ladder_table(G, Q); D = ladder_long(L)
    print('ladder files', nfa, 'games', L.event_id.nunique(), L.groupby('season').event_id.nunique().to_dict())
    hb = L[(np.maximum(L.q_a, L.q_b) >= 0.80) & (np.maximum(L.q_a, L.q_b) < 0.98)]
    t = pd.DataFrame({'games': L.groupby('bookmaker').event_id.nunique(), 'rungs': L.groupby('bookmaker').size(),
                      'hold %, all rungs': 100 * L.groupby('bookmaker').ovr.mean(), 'hold %, rungs with a side at 80-98c': 100 * hb.groupby('bookmaker').ovr.mean(),
                      'half-point rungs %': 100 * L.groupby('bookmaker').half.mean()}).reset_index().rename(columns={'bookmaker': 'book'})
    put('lad_inv', t)
    put('lad_season', pd.DataFrame([{'season': s, 'games': x.event_id.nunique(), 'two-sided rungs': len(x), 'books': x.bookmaker.nunique()} for s, x in L.groupby('season')]))
    D['band'] = pd.cut(D.q, [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98, 1.0], right=False).astype(str)
    H = D[D.half & (D.q >= 0.5)]
    put('lad_band', _lad_fmt(calib(H, 'band')))
    put('lad_band_sp', _lad_fmt(calib(H[H.market == 'alternate_spreads'], 'band')))
    put('lad_band_tot', _lad_fmt(calib(H[H.market == 'alternate_totals'], 'band')))
    H2 = H[(H.q >= 0.80) & (H.q < 0.98) & (H.leg != 'spread_pk')]
    put('lad_leg', _lad_fmt(calib(H2, 'leg'))); put('lad_legband', _lad_fmt(calib(H2, ['leg', 'band'])))
    put('lad_book', _lad_fmt(calib(H2, 'bookmaker'))); put('lad_bysea', _lad_fmt(calib(H2, 'season'))); put('lad_sealeg', _lad_fmt(calib(H2, ['season', 'leg'])))
    put('lad_prime', _lad_fmt(calib(H2, ['prime', 'leg']))); put('lad_phase', _lad_fmt(calib(H2, ['phase', 'leg'])))
    I = D[(~D.half) & (D.q >= 0.80) & (D.q < 0.98)]
    put('lad_int', pd.DataFrame([{'integer-line rung-sides at 80-98c': len(I), 'push %': 100 * I.win.isna().mean(), 'hit % excluding pushes': 100 * I.win.mean(),
                                  'price %': 100 * I.q.mean(), 'additive no-vig %': 100 * I.p_add.mean()}]))
    k = ['event_id', 'market', 'hl', 'side']
    Cn = D[D.half].groupby(k).agg(nb=('q', 'size'), q_min=('q', 'min'), q=('q', 'median'), p_add=('p_add', 'mean'), p_prop=('p_prop', 'mean'), p_pow=('p_pow', 'mean'),
                                  rng=('p_add', lambda s: s.max() - s.min()), sd=('p_add', 'std'), pm=('pm', 'first'), win=('win', 'first'), leg=('leg', 'first'),
                                  season=('season', 'first')).reset_index()
    C3 = Cn[(Cn.nb >= 3) & (Cn.q >= 0.80) & (Cn.q < 0.98) & (Cn.leg != 'spread_pk')].copy()
    C3['band'] = pd.cut(C3.q, [0.8, 0.85, 0.9, 0.95, 0.98], right=False).astype(str)

    def cons(by):
        t = calib(C3, by, pcols=('q', 'q_min', 'p_add', 'p_prop', 'pm'))
        o = pd.DataFrame({'group': t.grp.astype(str), 'rungs': t.n, 'games': t.games, 'median price %': t.q, 'best price %': t.q_min, 'hit %': t.hit})
        o['hit − best price [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-q_min'], t.q_min_lo, t.q_min_hi)]
        o['hit − additive consensus [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-p_add'], t.p_add_lo, t.p_add_hi)]
        o['hit − proportional'] = t['hit-p_prop']
        o['hit − model [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-pm'], t.pm_lo, t.pm_hi)]
        return o
    put('lad_cons', cons('band')); put('lad_consleg', cons('leg')); put('lad_conssea', cons('season'))
    t = C3.groupby('band').agg(rungs=('rng', 'size'), sd=('sd', lambda s: 100 * s.mean()), rng=('rng', lambda s: 100 * s.mean()), p90=('rng', lambda s: 100 * s.quantile(.9)),
                               ge3=('rng', lambda s: 100 * (s >= 0.03).mean()), ge5=('rng', lambda s: 100 * (s >= 0.05).mean())).reset_index()
    t.columns = ['median price band', 'rungs', 'mean SD across books, pp', 'mean range, pp', 'p90 range, pp', 'range >=3pp %', 'range >=5pp %']
    put('lad_disp', t)
    C3['gap'] = C3.p_add - C3.pm
    t = C3.groupby('leg').gap.agg(['size', 'mean', 'std']).reset_index(); t['mean'] *= 100; t['std'] *= 100
    t.columns = ['leg', 'rungs', 'mean book minus model, pp', 'sd, pp']
    put('lad_gapleg', t)
    C3['gb'] = pd.cut(C3.gap, [-1, -0.03, -0.01, 0.01, 0.03, 1], labels=['book 3pp+ below model', 'book 1-3pp below', 'within 1pp', 'book 1-3pp above', 'book 3pp+ above']).astype(str)
    t = calib(C3, 'gb', pcols=('p_add', 'pm'))
    o = pd.DataFrame({'book consensus vs model': t.grp.astype(str), 'rungs': t.n, 'games': t.games, 'hit %': t.hit, 'additive %': t.p_add, 'model %': t.pm})
    o['hit − additive [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-p_add'], t.p_add_lo, t.p_add_hi)]
    o['hit − model [95% CI]'] = [ci(a, b, c) for a, b, c in zip(t['hit-pm'], t.pm_lo, t.pm_hi)]
    put('lad_gap', o)
    S = L[(L.market == 'alternate_spreads') & L.half & (L.cs != 0)].copy()
    S['p_add'] = devig(S.q_a.values, S.q_b.values, 'add'); hf = (S.cs < 0).values
    S['fh'] = np.where(hf, S.hl, -S.hl); S['pf'] = np.where(hf, S.p_add, 1 - S.p_add); S['qf'] = np.where(hf, S.q_a, S.q_b)
    S['c'] = S.cs.abs(); S['fm'] = np.where(hf, S.result, -S.result)
    W1 = S.set_index(['event_id', 'bookmaker', 'fh'])[['pf', 'qf']]; gm = S.drop_duplicates('event_id')[['event_id', 'c', 'fm']]; rows = []
    for kk in [-7, -3, 1, 2, 3, 4, 6, 7, 8, 10, 14, 17]:
        j = W1.xs(-(kk - 0.5), level='fh').join(W1.xs(-(kk + 0.5), level='fh'), lsuffix='_lo', rsuffix='_hi', how='inner').reset_index()
        j['imp'] = j.pf_lo - j.pf_hi; j = j.merge(gm, on='event_id')
        j['model'] = [fav_pmf(c)[70 + kk] for c in j.c]; j['act'] = (j.fm == kk).astype(float)
        g = j.groupby('event_id').agg(imp=('imp', 'mean'), model=('model', 'first'), act=('act', 'first'), drop=('qf_lo', 'mean'), drop2=('qf_hi', 'mean'))
        lo, hi = cboot(j.assign(z=j.act - j.imp), 'z')
        rows.append({'favourite margin': kk, 'games': len(g), 'ladder-implied %': 100 * g.imp.mean(), 'model %': 100 * g.model.mean(), 'realised %': 100 * g.act.mean(),
                     'realised n': int(g.act.sum()), 'realised − implied [95% CI]': ci(100 * (g.act.mean() - g.imp.mean()), 100 * lo, 100 * hi),
                     'raw price drop across the number, c': 100 * (g['drop'] - g.drop2).mean()})
    put('keymass', pd.DataFrame(rows))


def run_D(C):
    """Steam tables."""
    G, Q = C['G'], C['Q']; W, B = steam_rows(G, Q)
    when = lambda m: np.where(m <= 10, '1 final hour', np.where(m <= 1500, '2 10 min to 25 h out', '3 more than 25 h out'))
    W['when'] = when(W.mtt.values); rows = []
    for (mk, wn), x in W.groupby(['market', 'when']):
        rows.append({'market': mk, 'window ends': wn[2:], 'windows': len(x), 'steam windows': int((x.dir != 0).sum()), 'steam %': 100 * (x.dir != 0).mean(),
                     'median books moving in a steam window': x[x.dir != 0].nmove.median(), 'median books quoted': x.n.median()})
    put('steam_freq', pd.DataFrame(rows), 1)
    S = B[B.dir != 0].merge(G[['event_id', 'spread_line', 'prime', 'phase']], on='event_id'); S['when'] = when(S.mtt.values)
    P1 = S[S.bookmaker == 'pinnacle'].copy(); rows = []
    for (mk, wn), x in P1.groupby(['market', 'when']):
        a, b = cboot(x, 'win_s'); c, d = cboot(x, 'cont'); e, f = cboot(x, 'roi_s'); g, h = cboot(x, 'roi_f')
        rows.append({'market': mk, 'window ends': wn[2:], 'steam windows': len(x), 'games': x.event_id.nunique(), 'Pinnacle price of steam side %': 100 * x.q_s.mean(),
                     'steam side hit % [95% CI]': ci(100 * x.win_s.mean(), 100 * a, 100 * b, 1), 'follow ROI % [95% CI]': ci(100 * x.roi_s.mean(), 100 * e, 100 * f, 1),
                     'fade ROI % [95% CI]': ci(100 * x.roi_f.mean(), 100 * g, 100 * h, 1), 'Pinnacle continuation to close, pp [95% CI]': ci(100 * x.cont.mean(), 100 * c, 100 * d)})
    put('steam_follow', pd.DataFrame(rows))
    F = P1[(P1.when == '1 final hour') & (P1.market != 'h2h')]; rows = []
    for lab, x in [('all seasons', F)] + [(str(k), v) for k, v in F.groupby('season')]:
        a, b = cboot(x, 'win_s')
        rows.append({'season': lab, 'final-hour steam windows, spreads + totals': len(x), 'games': x.event_id.nunique(),
                     'steam side hit at Pinnacle close % [95% CI]': ci(100 * x.win_s.mean(), 100 * a, 100 * b, 1), 'follow ROI %': 100 * x.roi_s.mean()})
    put('steam_season', pd.DataFrame(rows))
    favhome = P1.spread_line > 0
    P1['toward'] = np.where(P1.market == 'totals', np.where(P1.dir > 0, 'over', 'under'), np.where((P1.dir > 0) == favhome, 'favourite', 'underdog')); rows = []
    for (mk, tw), x in P1[P1.when == '1 final hour'].groupby(['market', 'toward']):
        a, b = cboot(x, 'win_s')
        rows.append({'market': mk, 'steam toward': tw, 'windows': len(x), 'price %': 100 * x.q_s.mean(), 'hit % [95% CI]': ci(100 * x.win_s.mean(), 100 * a, 100 * b, 1),
                     'follow ROI %': 100 * x.roi_s.mean()})
    put('steam_dir', pd.DataFrame(rows))
    S['grp'] = np.where(S.mover, 'books that moved (post-move price)', np.where(S.lag, 'books that had not moved', 'partial move')); rows = []
    R1 = S[S.bookmaker.isin(US_RETAIL)]
    for mk in ['spreads', 'totals', 'h2h']:
        for wn in ['1 final hour', '2 10 min to 25 h out']:
            for gname in ['books that moved (post-move price)', 'books that had not moved']:
                x = R1[(R1.market == mk) & (R1.when == wn) & (R1.grp == gname)]
                if len(x) < 30:
                    continue
                a, b = cboot(x, 'clv_s'); c, d = cboot(x, 'roi_s')
                rows.append({'market': mk, 'window ends': wn[2:], 'US retail quotes': gname, 'bets': len(x), 'games': x.event_id.nunique(), 'price %': 100 * x.q_s.mean(),
                             'value vs Pinnacle close, pp [95% CI]': ci(100 * x.clv_s.mean(), 100 * a, 100 * b), 'hit %': 100 * x.win_s.mean(),
                             'follow ROI % [95% CI]': ci(100 * x.roi_s.mean(), 100 * c, 100 * d, 1)})
    put('steam_books', pd.DataFrame(rows))


def _syn():
    g = results(); g = g[g.total_line.notna() & (g.c > 0)].copy()
    g['era'] = pd.cut(g.season, [1998, 2014, 2023, 2026], labels=['1999-2014', '2015-2023', '2024-2026']).astype(str); fr = []
    for c0 in [10.0, 13.5, 17.0]:
        for leg in ['spread_fav', 'spread_dog', 'total_over', 'total_under']:
            d = g[['game_id', 'season', 'era', 'slot', 'prime', 'phase', 'c', 'fm', 'total', 'total_line', 'roof']].copy(); d['leg'] = leg; d['c0'] = c0
            if leg == 'spread_fav':
                h = -d.c + c0; h = np.where(h % 1 == 0, h + 0.5, h); d['pm'] = [Gf(c, x) for c, x in zip(d.c, h)]; d['win'] = (d.fm + h > 0).astype(float)
            elif leg == 'spread_dog':
                h = d.c + c0; h = np.where(h % 1 == 0, h + 0.5, h); d['pm'] = [1 - Gf(c, -x) for c, x in zip(d.c, h)]; d['win'] = (-d.fm + h > 0).astype(float)
            elif leg == 'total_over':
                l = d.total_line - c0; l = np.where(l % 1 == 0, l - 0.5, l); d['pm'] = over_p(l, d.total_line.values); d['win'] = (d.total > l).astype(float)
            else:
                l = d.total_line + c0; l = np.where(l % 1 == 0, l + 0.5, l); d['pm'] = 1 - over_p(l, d.total_line.values); d['win'] = (d.total < l).astype(float)
            fr.append(d)
    X = pd.concat(fr, ignore_index=True); X['event_id'] = X.game_id
    return X


def _syn_tab(d, by, lab):
    out = []
    for k, x in d.groupby(by, observed=True):
        lo, hi = cboot(x.assign(z=x.win - x.pm), 'z', B=1000)
        r = dict(zip(lab, k if isinstance(k, tuple) else (k,)))
        r.update({'games': x.game_id.nunique(), 'model %': 100 * x.pm.mean(), 'hit %': 100 * x.win.mean(),
                  'hit − model, pp [95% CI]': ci(100 * (x.win - x.pm).mean(), 100 * lo, 100 * hi)})
        out.append(r)
    return pd.DataFrame(out)


def run_E():
    """Long-history tables from the results file (closing lines as recorded by nflverse)."""
    g = results(); g = g[g.total_line.notna()].copy()
    g['era'] = pd.cut(g.season, [1998, 2014, 2023, 2026], labels=['1999-2014', '2015-2023', '2024-2026']).astype(str)
    g['favcov'] = np.where(g.fm > g.c, 1.0, np.where(g.fm == g.c, np.nan, 0.0)); g.loc[g.c == 0, 'favcov'] = np.nan
    g['over'] = np.where(g.total > g.total_line, 1.0, np.where(g.total == g.total_line, np.nan, 0.0))
    g['sb'] = pd.cut(g.c, [0.4, 2.75, 3.25, 6.75, 9.75, 30], labels=['1-2.5', '3', '3.5-6.5', '7-9.5', '10+']).astype(str)
    t = g[g.c > 0].pivot_table(index='sb', columns='era', values='favcov', aggfunc=rt).reindex(['1-2.5', '3', '3.5-6.5', '7-9.5', '10+'])
    t.loc['all'] = g[g.c > 0].groupby('era').favcov.apply(rt)
    put('ats_era', t.reset_index().rename(columns={'sb': 'closing spread'}))
    put('ats_season', pd.DataFrame([{'season': s, 'games': len(x), 'favourite covers %': 100 * x.favcov.mean(), 'favourite wins outright %': 100 * (x.fm > 0).mean(),
                                     'Over %': 100 * x.over.mean(), 'mean final minus closing total': (x.total - x.total_line).mean()}
                                    for s, x in g[g.season >= 2015].groupby('season')]), 1)
    m = g[g.home_moneyline.notna() & g.away_moneyline.notna()].copy()
    qh = imp(m.home_moneyline); qa = imp(m.away_moneyline); fh = qh >= qa
    m['qf'] = np.where(fh, qh, qa); m['qd'] = np.where(fh, qa, qh); m['ovr'] = m.qf + m.qd - 1
    m['pp'] = m.qf / (m.qf + m.qd); m['pa'] = m.qf - m.ovr / 2; m['pw'] = devig(m.qf.values, m.qd.values, 'power')
    m['fw'] = np.where(m.result == 0, np.nan, np.where(fh, m.result > 0, m.result < 0).astype(float))
    m['pb'] = pd.cut(m.pp, [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 1.0], right=False).astype(str)

    def cal(x):
        x = x[x.fw.notna()]; n = len(x); h = x.fw.mean()
        return {'games': n, 'raw price %': 100 * x.qf.mean(), 'favourite won %': 100 * h, 'se': 100 * np.sqrt(h * (1 - h) / n), 'hit − raw': 100 * (h - x.qf.mean()),
                'hit − proportional': 100 * (h - x.pp.mean()), 'hit − additive': 100 * (h - x.pa.mean()), 'hit − power': 100 * (h - x.pw.mean())}
    put('ml_cal', pd.DataFrame([dict({'proportional no-vig band': k}, **cal(x)) for k, x in m.groupby('pb')]))
    put('ml_era', pd.DataFrame([dict({'favourites >= 80% no-vig': k}, **cal(x)) for k, x in m[m.pp >= 0.8].groupby('era')] + [dict({'favourites >= 80% no-vig': 'all 2006-2026'}, **cal(m[m.pp >= 0.8]))]))
    print('moneyline sample', len(m), m.season.min(), m.season.max(), 'mean overround %.2f' % (100 * m.ovr.mean()))
    rows = []
    for lab, d in [('2015-2026', g[g.season >= 2015]), ('1999-2026', g)]:
        for col in ['prime', 'slot', 'phase']:
            for k, x in d.groupby(col):
                if len(x) < 100:
                    continue
                e = x.fm - x.c
                rows.append({'seasons': lab, 'split': col, 'group': str(k), 'games': len(x), 'favourite covers %': rt(x.favcov), 'Over %': rt(x.over),
                             'favourite wins %': 100 * (x.fm > 0).mean(), 'mean closing spread': x.c.mean(), 'mean final minus closing total': (x.total - x.total_line).mean(),
                             'sd of margin error': e.std(), 'sd of total error': (x.total - x.total_line).std()})
    put('split_hist', pd.DataFrame(rows))
    X = _syn()
    put('syn_cush', _syn_tab(X, ['c0', 'leg'], ['cushion, pt', 'leg'])); put('syn_era', _syn_tab(X, ['era', 'leg'], ['era', 'leg']))
    Y = X[X.season >= 2015].copy(); Y['dome'] = np.where(Y.roof.isin(['dome', 'closed']), 'dome or closed roof', 'outdoors or open')
    put('syn_prime', _syn_tab(Y, ['prime', 'leg'], ['primetime', 'leg'])); put('syn_prime_all', _syn_tab(X, ['prime', 'leg'], ['primetime', 'leg']))
    put('syn_phase', _syn_tab(Y, ['phase', 'leg'], ['phase', 'leg'])); put('syn_phase_all', _syn_tab(X, ['phase', 'leg'], ['phase', 'leg']))
    Y['fam'] = np.where(Y.leg.str.startswith('spread'), 'spread legs', 'total legs')
    put('syn_slot', _syn_tab(Y[Y.slot != 'other'], ['slot', 'fam'], ['slot', 'family'])); put('syn_roof', _syn_tab(Y, ['dome', 'leg'], ['roof', 'leg']))


def run_F(C):
    """Player-prop tables (Phase 1 window only)."""
    G = C['G']; E, nf = props_table(G, 'close')
    print('prop files', nf, 'rows', len(E), 'events', E.event_id.nunique(), 'players', E.nm.nunique(), 'rows with a stat row %.1f%%' % (100 * E.has_row.mean()))
    A = E[E.market.str.endswith('_alternate') & (E.outcome == 'Over') & (E.q >= 0.5)].copy()
    A['band'] = pd.cut(A.q, [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98, 1.0], right=False).astype(str); A['win0'] = A.win.fillna(0.0)

    def tab(Dx, by, lab):
        out = []
        for k, x in Dx.groupby(by):
            y = x[x.win.notna()]
            if len(y) < 30:
                continue
            lo, hi = cboot(y.assign(z=y.win - y.q), 'z')
            out.append({lab: str(k), 'quotes': len(y), 'games': y.event_id.nunique(), 'players': y.nm.nunique(), 'price %': 100 * y.q.mean(), 'hit %': 100 * y.win.mean(),
                        'hit − price [95% CI]': ci(100 * (y.win - y.q).mean(), 100 * lo, 100 * hi, 1), 'hit % if no-stat-row = loss': 100 * x.win0.mean()})
        return pd.DataFrame(out)
    put('prop_band', tab(A, 'band', 'raw price band')); H = A[(A.q >= 0.8) & (A.q < 0.98)]
    put('prop_mkt', tab(H, 'market', 'market, 80-98c')); put('prop_book', tab(H, 'bookmaker', 'book, 80-98c'))
    Cn = H.groupby(['event_id', 'nm', 'market', 'point']).agg(nb=('q', 'size'), q=('q', 'median'), qmin=('q', 'min'), win=('win', 'first')).reset_index()
    Cn = Cn[(Cn.nb >= 3) & Cn.win.notna()]; a, b = cboot(Cn.assign(z=Cn.win - Cn.qmin), 'z'); c, d = cboot(Cn.assign(z=Cn.win - Cn.q), 'z')
    put('prop_cons', pd.DataFrame([{'rungs quoted by >=3 books, 80-98c': len(Cn), 'games': Cn.event_id.nunique(), 'median price %': 100 * Cn.q.mean(), 'best price %': 100 * Cn.qmin.mean(),
                                    'hit %': 100 * Cn.win.mean(), 'hit − median price [95% CI]': ci(100 * (Cn.win - Cn.q).mean(), 100 * c, 100 * d, 1),
                                    'hit − best price [95% CI]': ci(100 * (Cn.win - Cn.qmin).mean(), 100 * a, 100 * b, 1)}]))
    M = E[E.market.isin(['player_pass_yds', 'player_rush_yds', 'player_reception_yds', 'player_receptions', 'player_pass_tds'])]
    k = ['event_id', 'bookmaker', 'market', 'nm', 'point']
    o = M[M.outcome == 'Over'].drop_duplicates(k).set_index(k)[['q', 'win']]; u = M[M.outcome == 'Under'].drop_duplicates(k).set_index(k)[['q']]
    T = o.join(u, lsuffix='_o', rsuffix='_u', how='inner').reset_index(); T['p'] = T.q_o / (T.q_o + T.q_u); T['ovr'] = T.q_o + T.q_u - 1; T = T[T.win.notna()]; rows = []
    for lab, x in [('all main props', T)] + list(T.groupby('market')):
        lo, hi = cboot(x.assign(z=x.win - x.p), 'z')
        rows.append({'market': lab, 'quotes': len(x), 'hold %': 100 * x.ovr.mean(), 'Over no-vig %': 100 * x.p.mean(), 'Over hit %': 100 * x.win.mean(),
                     'hit − no-vig [95% CI]': ci(100 * (x.win - x.p).mean(), 100 * lo, 100 * hi, 1)})
    put('prop_main', pd.DataFrame(rows))
```
<!-- CLA042-LIB-END -->
<!--CACHE ats_era-->
| closing spread | 1999-2014 | 2015-2023 | 2024-2026 |
|---|---|---|---|
| 1-2.5 | 51.0 ± 3.6 (n=741) | 48.3 ± 4.1 (n=557) | 49.2 ± 7.2 (n=185) |
| 3 | 47.1 ± 3.8 (n=660) | 47.2 ± 5.5 (n=318) | 56.6 ± 9.4 (n=106) |
| 3.5-6.5 | 49.8 ± 2.6 (n=1396) | 46.8 ± 3.4 (n=818) | 51.9 ± 5.7 (n=293) |
| 7-9.5 | 48.7 ± 3.5 (n=786) | 49.7 ± 5.0 (n=384) | 40.6 ± 8.5 (n=128) |
| 10+ | 46.5 ± 4.3 (n=518) | 48.2 ± 5.6 (n=307) | 59.5 ± 11.2 (n=74) |
| all | 49.0 ± 1.5 (n=4101) | 47.9 ± 2.0 (n=2384) | 50.8 ± 3.5 (n=786) |
<!--/CACHE ats_era-->
<!--CACHE ats_season-->
| season | games | favourite covers % | favourite wins outright % | Over % | mean final minus closing total |
|---:|---:|---:|---:|---:|---:|
| 2015 | 267 | 45.9 | 62.9 | 47.3 | 0.4 |
| 2016 | 267 | 52.5 | 64.8 | 53.4 | 0.0 |
| 2017 | 267 | 52.0 | 69.7 | 46.8 | -0.5 |
| 2018 | 267 | 45.7 | 65.2 | 47.0 | -0.1 |
| 2019 | 267 | 46.7 | 64.0 | 49.6 | 0.5 |
| 2020 | 269 | 44.2 | 66.9 | 50.8 | 1.3 |
| 2021 | 285 | 46.6 | 62.1 | 45.7 | -0.5 |
| 2022 | 284 | 45.3 | 65.8 | 44.5 | -0.2 |
| 2023 | 285 | 52.0 | 67.4 | 46.3 | 0.7 |
| 2024 | 285 | 52.7 | 70.5 | 53.9 | 1.5 |
| 2025 | 285 | 48.6 | 65.6 | 51.9 | 1.1 |
| 2026 | 228 | 51.1 | 67.1 | 53.5 | 1.2 |
<!--/CACHE ats_season-->
<!--CACHE ml_cal-->
| proportional no-vig band | games | raw price % | favourite won % | se | hit − raw | hit − proportional | hit − additive | hit − power |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [0.5, 0.6) | 1652 | 57.02 | 54.42 | 1.23 | -2.60 | -1.04 | -1.19 | -1.27 |
| [0.6, 0.7) | 1830 | 66.56 | 63.39 | 1.13 | -3.17 | -1.39 | -1.80 | -2.00 |
| [0.7, 0.8) | 1399 | 76.80 | 75.63 | 1.15 | -1.18 | 0.92 | 0.22 | -0.14 |
| [0.8, 0.85) | 349 | 84.46 | 81.38 | 2.08 | -3.08 | -0.86 | -1.73 | -2.21 |
| [0.85, 0.9) | 225 | 89.69 | 90.22 | 1.98 | 0.53 | 3.03 | 1.97 | 1.33 |
| [0.9, 1.0) | 52 | 94.05 | 96.15 | 2.67 | 2.11 | 4.64 | 3.49 | 2.75 |
<!--/CACHE ml_cal-->
<!--CACHE ml_era-->
| favourites >= 80% no-vig | games | raw price % | favourite won % | se | hit − raw | hit − proportional | hit − additive | hit − power |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1999-2014 | 326 | 86.42 | 85.89 | 1.93 | -0.53 | 1.29 | 0.54 | 0.13 |
| 2015-2023 | 217 | 87.67 | 84.33 | 2.47 | -3.34 | -0.67 | -1.77 | -2.41 |
| 2024-2026 | 83 | 88.53 | 89.16 | 3.41 | 0.63 | 4.19 | 2.73 | 1.83 |
| all 2006-2026 | 626 | 87.13 | 85.78 | 1.40 | -1.35 | 1.00 | 0.03 | -0.52 |
<!--/CACHE ml_era-->
<!--CACHE split_hist-->
| seasons | split | group | games | favourite covers % | Over % | favourite wins % | mean closing spread | mean final minus closing total | sd of margin error | sd of total error |
|---|---|---|---:|---|---|---:|---:|---:|---:|---:|
| 2015-2026 | prime | False | 2574 | 48.7 ± 2.0 (n=2510) | 50.2 ± 1.9 (n=2553) | 65.97 | 5.28 | 0.80 | 12.71 | 13.11 |
| 2015-2026 | prime | True | 682 | 48.2 ± 3.8 (n=660) | 45.2 ± 3.8 (n=675) | 66.13 | 5.07 | -0.86 | 12.47 | 13.53 |
| 2015-2026 | slot | MNF | 218 | 46.5 ± 6.7 (n=213) | 43.5 ± 6.6 (n=216) | 61.93 | 5.09 | -1.20 | 12.96 | 12.50 |
| 2015-2026 | slot | SNF | 217 | 48.1 ± 6.7 (n=212) | 45.5 ± 6.7 (n=213) | 65.44 | 4.92 | -0.97 | 12.78 | 14.15 |
| 2015-2026 | slot | Sun_early | 1639 | 48.7 ± 2.5 (n=1594) | 49.0 ± 2.4 (n=1625) | 65.77 | 5.21 | 0.70 | 12.70 | 13.25 |
| 2015-2026 | slot | Sun_late | 821 | 48.3 ± 3.4 (n=807) | 51.8 ± 3.4 (n=815) | 65.29 | 5.32 | 0.84 | 12.78 | 13.09 |
| 2015-2026 | slot | TNF | 189 | 50.8 ± 7.3 (n=181) | 47.3 ± 7.1 (n=188) | 69.31 | 5.12 | 0.14 | 11.69 | 13.86 |
| 2015-2026 | slot | other_day | 114 | 51.4 ± 9.4 (n=109) | 55.8 ± 9.2 (n=113) | 73.68 | 6.01 | 1.96 | 12.53 | 11.19 |
| 2015-2026 | phase | playoffs | 133 | 44.3 ± 8.5 (n=131) | 48.1 ± 8.6 (n=131) | 63.16 | 5.25 | 0.24 | 12.55 | 14.03 |
| 2015-2026 | phase | wk1-4 | 762 | 45.9 ± 3.6 (n=743) | 49.0 ± 3.6 (n=759) | 61.81 | 4.70 | 0.49 | 12.88 | 13.39 |
| 2015-2026 | phase | wk15+ | 627 | 49.9 ± 4.0 (n=609) | 51.0 ± 3.9 (n=623) | 70.02 | 6.07 | 1.00 | 12.54 | 13.33 |
| 2015-2026 | phase | wk5-14 | 1734 | 49.6 ± 2.4 (n=1687) | 48.6 ± 2.4 (n=1715) | 66.61 | 5.17 | 0.25 | 12.61 | 13.04 |
| 1999-2026 | prime | False | 6278 | 48.5 ± 1.3 (n=6079) | 50.0 ± 1.2 (n=6191) | 66.25 | 5.37 | 0.87 | 13.16 | 13.37 |
| 1999-2026 | prime | True | 1226 | 50.3 ± 2.8 (n=1192) | 47.6 ± 2.8 (n=1207) | 66.88 | 5.19 | -0.07 | 13.17 | 13.58 |
| 1999-2026 | slot | MNF | 373 | 49.5 ± 5.1 (n=366) | 46.6 ± 5.1 (n=369) | 65.68 | 5.32 | -0.44 | 13.31 | 13.01 |
| 1999-2026 | slot | SNF | 460 | 49.8 ± 4.6 (n=448) | 48.3 ± 4.6 (n=451) | 65.22 | 4.92 | 0.21 | 13.74 | 13.87 |
| 1999-2026 | slot | Sun_early | 3777 | 48.1 ± 1.6 (n=3655) | 48.8 ± 1.6 (n=3725) | 66.27 | 5.31 | 0.61 | 13.07 | 13.43 |
| 1999-2026 | slot | Sun_late | 1912 | 48.9 ± 2.3 (n=1863) | 51.8 ± 2.3 (n=1884) | 65.69 | 5.43 | 1.10 | 13.28 | 13.22 |
| 1999-2026 | slot | TNF | 283 | 52.6 ± 5.9 (n=274) | 47.8 ± 5.9 (n=278) | 69.61 | 5.29 | -0.24 | 12.26 | 13.81 |
| 1999-2026 | slot | other | 259 | 46.9 ± 6.2 (n=245) | 48.8 ± 6.1 (n=258) | 66.80 | 5.53 | 1.40 | 13.31 | 14.15 |
| 1999-2026 | slot | other_day | 330 | 52.5 ± 5.5 (n=316) | 53.7 ± 5.4 (n=324) | 68.79 | 5.57 | 2.13 | 13.45 | 12.92 |
| 1999-2026 | slot | other_night | 110 | 49.0 ± 9.6 (n=104) | 46.8 ± 9.4 (n=109) | 70.91 | 5.60 | 0.45 | 12.71 | 13.77 |
| 1999-2026 | phase | playoffs | 309 | 45.4 ± 5.6 (n=302) | 48.3 ± 5.6 (n=302) | 63.43 | 5.45 | 1.01 | 13.52 | 13.93 |
| 1999-2026 | phase | wk1-4 | 1733 | 46.9 ± 2.4 (n=1676) | 48.9 ± 2.4 (n=1714) | 63.65 | 4.91 | 0.49 | 13.25 | 13.39 |
| 1999-2026 | phase | wk15+ | 1386 | 49.1 ± 2.7 (n=1345) | 50.1 ± 2.7 (n=1367) | 68.54 | 6.02 | 1.00 | 13.37 | 13.81 |
| 1999-2026 | phase | wk5-14 | 4076 | 49.8 ± 1.6 (n=3948) | 49.7 ± 1.5 (n=4015) | 66.98 | 5.29 | 0.69 | 13.02 | 13.24 |
<!--/CACHE split_hist-->
<!--CACHE syn_cush-->
| cushion, pt | leg | games | model % | hit % | hit − model, pp [95% CI] |
|---:|---|---:|---:|---:|---|
| 10.00 | spread_dog | 7473 | 78.55 | 78.63 | 0.08 [-0.82, 0.99] |
| 10.00 | spread_fav | 7473 | 82.25 | 80.62 | -1.63 [-2.63, -0.74] |
| 10.00 | total_over | 7473 | 78.50 | 79.35 | 0.85 [-0.07, 1.71] |
| 10.00 | total_under | 7473 | 78.34 | 76.92 | -1.43 [-2.36, -0.48] |
| 13.50 | spread_dog | 7473 | 85.18 | 84.50 | -0.67 [-1.47, 0.15] |
| 13.50 | spread_fav | 7473 | 88.99 | 87.31 | -1.67 [-2.43, -0.92] |
| 13.50 | total_over | 7473 | 86.23 | 86.65 | 0.41 [-0.30, 1.18] |
| 13.50 | total_under | 7473 | 84.97 | 83.82 | -1.14 [-1.93, -0.30] |
| 17.00 | spread_dog | 7473 | 90.23 | 89.66 | -0.58 [-1.25, 0.10] |
| 17.00 | spread_fav | 7473 | 93.25 | 91.25 | -2.00 [-2.65, -1.37] |
| 17.00 | total_over | 7473 | 92.10 | 92.19 | 0.09 [-0.51, 0.68] |
| 17.00 | total_under | 7473 | 89.62 | 88.77 | -0.85 [-1.52, -0.17] |
<!--/CACHE syn_cush-->
<!--CACHE syn_era-->
| era | leg | games | model % | hit % | hit − model, pp [95% CI] |
|---|---|---:|---:|---:|---|
| 1999-2014 | spread_dog | 4221 | 84.58 | 83.23 | -1.35 [-2.34, -0.35] |
| 1999-2014 | spread_fav | 4221 | 88.21 | 85.77 | -2.44 [-3.42, -1.50] |
| 1999-2014 | total_over | 4221 | 85.62 | 85.96 | 0.34 [-0.52, 1.29] |
| 1999-2014 | total_under | 4221 | 84.32 | 82.48 | -1.84 [-2.96, -0.80] |
| 2015-2023 | spread_dog | 2454 | 84.76 | 86.15 | 1.39 [0.04, 2.64] |
| 2015-2023 | spread_fav | 2454 | 88.09 | 86.86 | -1.23 [-2.40, -0.04] |
| 2015-2023 | total_over | 2454 | 85.62 | 85.67 | 0.05 [-1.16, 1.25] |
| 2015-2023 | total_under | 2454 | 84.32 | 84.34 | 0.02 [-1.24, 1.34] |
| 2024-2026 | spread_dog | 798 | 84.75 | 83.96 | -0.79 [-2.93, 1.55] |
| 2024-2026 | spread_fav | 798 | 88.13 | 88.26 | 0.14 [-1.83, 2.13] |
| 2024-2026 | total_over | 798 | 85.53 | 87.80 | 2.27 [0.27, 4.16] |
| 2024-2026 | total_under | 798 | 84.26 | 83.25 | -1.01 [-3.14, 1.29] |
<!--/CACHE syn_era-->
<!--CACHE syn_prime-->
| primetime | leg | games | model % | hit % | hit − model, pp [95% CI] |
|---:|---|---:|---:|---:|---|
| 0 | spread_dog | 2570 | 84.76 | 85.69 | 0.93 [-0.28, 2.16] |
| 0 | spread_fav | 2570 | 88.07 | 87.17 | -0.90 [-2.10, 0.31] |
| 0 | total_over | 2570 | 85.60 | 86.82 | 1.22 [0.07, 2.30] |
| 0 | total_under | 2570 | 84.30 | 83.64 | -0.66 [-1.90, 0.61] |
| 1 | spread_dog | 682 | 84.72 | 85.29 | 0.57 [-1.74, 3.02] |
| 1 | spread_fav | 682 | 88.22 | 87.34 | -0.88 [-3.11, 1.33] |
| 1 | total_over | 682 | 85.59 | 83.82 | -1.77 [-4.36, 0.43] |
| 1 | total_under | 682 | 84.30 | 85.68 | 1.38 [-1.16, 3.77] |
<!--/CACHE syn_prime-->
<!--CACHE syn_prime_all-->
| primetime | leg | games | model % | hit % | hit − model, pp [95% CI] |
|---:|---|---:|---:|---:|---|
| 0 | spread_dog | 6249 | 84.64 | 84.44 | -0.20 [-1.01, 0.62] |
| 0 | spread_fav | 6249 | 88.15 | 86.39 | -1.77 [-2.55, -1.05] |
| 0 | total_over | 6249 | 85.61 | 86.45 | 0.84 [0.07, 1.56] |
| 0 | total_under | 6249 | 84.31 | 83.11 | -1.20 [-2.01, -0.45] |
| 1 | spread_dog | 1224 | 84.69 | 83.36 | -1.33 [-3.32, 0.49] |
| 1 | spread_fav | 1224 | 88.21 | 86.44 | -1.78 [-3.47, -0.02] |
| 1 | total_over | 1224 | 85.60 | 84.07 | -1.53 [-3.31, 0.24] |
| 1 | total_under | 1224 | 84.31 | 83.50 | -0.81 [-2.58, 1.07] |
<!--/CACHE syn_prime_all-->
<!--CACHE syn_phase-->
| phase | leg | games | model % | hit % | hit − model, pp [95% CI] |
|---|---|---:|---:|---:|---|
| playoffs | spread_dog | 133 | 84.67 | 88.22 | 3.55 [-1.54, 8.14] |
| playoffs | spread_fav | 133 | 88.16 | 86.72 | -1.44 [-7.23, 3.29] |
| playoffs | total_over | 133 | 85.59 | 84.96 | -0.63 [-5.90, 4.62] |
| playoffs | total_under | 133 | 84.30 | 84.46 | 0.16 [-6.11, 5.66] |
| wk1-4 | spread_dog | 761 | 84.98 | 87.82 | 2.85 [0.77, 4.79] |
| wk1-4 | spread_fav | 761 | 88.17 | 85.11 | -3.06 [-5.23, -0.81] |
| wk1-4 | total_over | 761 | 85.60 | 85.46 | -0.14 [-2.16, 2.04] |
| wk1-4 | total_under | 761 | 84.31 | 83.40 | -0.91 [-3.49, 1.24] |
| wk15+ | spread_dog | 627 | 84.42 | 83.68 | -0.74 [-3.14, 1.84] |
| wk15+ | spread_fav | 627 | 87.97 | 87.61 | -0.36 [-2.75, 1.68] |
| wk15+ | total_over | 627 | 85.60 | 87.40 | 1.80 [-0.69, 3.99] |
| wk15+ | total_under | 627 | 84.30 | 82.93 | -1.37 [-3.87, 1.55] |
| wk5-14 | spread_dog | 1731 | 84.78 | 85.13 | 0.35 [-1.18, 1.85] |
| wk5-14 | spread_fav | 1731 | 88.12 | 88.02 | -0.09 [-1.42, 1.20] |
| wk5-14 | total_over | 1731 | 85.60 | 86.17 | 0.58 [-0.79, 1.88] |
| wk5-14 | total_under | 1731 | 84.30 | 84.75 | 0.45 [-0.98, 1.85] |
<!--/CACHE syn_phase-->
<!--CACHE syn_phase_all-->
| phase | leg | games | model % | hit % | hit − model, pp [95% CI] |
|---|---|---:|---:|---:|---|
| playoffs | spread_dog | 308 | 84.41 | 86.15 | 1.74 [-1.89, 5.17] |
| playoffs | spread_fav | 308 | 88.29 | 83.87 | -4.42 [-8.26, -0.92] |
| playoffs | total_over | 308 | 85.61 | 86.58 | 0.97 [-2.28, 3.89] |
| playoffs | total_under | 308 | 84.31 | 82.03 | -2.28 [-6.29, 1.61] |
| wk1-4 | spread_dog | 1725 | 84.86 | 84.71 | -0.15 [-1.67, 1.39] |
| wk1-4 | spread_fav | 1725 | 88.20 | 85.08 | -3.12 [-4.65, -1.65] |
| wk1-4 | total_over | 1725 | 85.61 | 85.74 | 0.13 [-1.30, 1.49] |
| wk1-4 | total_under | 1725 | 84.31 | 83.59 | -0.72 [-2.38, 0.85] |
| wk15+ | spread_dog | 1385 | 84.38 | 83.37 | -1.01 [-2.79, 0.89] |
| wk15+ | spread_fav | 1385 | 88.06 | 85.80 | -2.26 [-3.82, -0.61] |
| wk15+ | total_over | 1385 | 85.61 | 85.61 | -0.00 [-1.57, 1.58] |
| wk15+ | total_under | 1385 | 84.31 | 81.59 | -2.72 [-4.53, -0.97] |
| wk5-14 | spread_dog | 4055 | 84.68 | 84.23 | -0.44 [-1.41, 0.53] |
| wk5-14 | spread_fav | 4055 | 88.17 | 87.35 | -0.82 [-1.68, 0.04] |
| wk5-14 | total_over | 4055 | 85.61 | 86.31 | 0.70 [-0.21, 1.63] |
| wk5-14 | total_under | 4055 | 84.31 | 83.62 | -0.69 [-1.70, 0.38] |
<!--/CACHE syn_phase_all-->
<!--CACHE syn_slot-->
| slot | family | games | model % | hit % | hit − model, pp [95% CI] |
|---|---|---:|---:|---:|---|
| MNF | spread legs | 218 | 86.46 | 84.10 | -2.36 [-4.98, 0.40] |
| MNF | total legs | 218 | 84.94 | 86.31 | 1.37 [-1.37, 3.82] |
| SNF | spread legs | 217 | 86.52 | 86.02 | -0.50 [-3.28, 1.97] |
| SNF | total legs | 217 | 84.94 | 84.33 | -0.61 [-3.16, 2.00] |
| Sun_early | spread legs | 1635 | 86.43 | 86.80 | 0.37 [-0.59, 1.29] |
| Sun_early | total legs | 1635 | 84.96 | 85.15 | 0.19 [-0.65, 1.10] |
| Sun_late | spread legs | 821 | 86.41 | 85.67 | -0.74 [-2.07, 0.51] |
| Sun_late | total legs | 821 | 84.95 | 84.94 | -0.01 [-1.35, 1.29] |
| TNF | spread legs | 189 | 86.45 | 89.24 | 2.79 [0.08, 5.27] |
| TNF | total legs | 189 | 84.95 | 83.95 | -1.00 [-4.09, 1.81] |
| other_day | spread legs | 114 | 86.26 | 86.70 | 0.44 [-2.96, 3.92] |
| other_day | total legs | 114 | 84.95 | 88.60 | 3.65 [0.12, 7.00] |
| other_night | spread legs | 58 | 86.39 | 86.21 | -0.19 [-5.45, 4.58] |
| other_night | total legs | 58 | 84.97 | 83.05 | -1.92 [-7.38, 2.97] |
<!--/CACHE syn_slot-->
<!--CACHE syn_roof-->
| roof | leg | games | model % | hit % | hit − model, pp [95% CI] |
|---|---|---:|---:|---:|---|
| dome or closed roof | spread_dog | 921 | 84.84 | 85.09 | 0.25 [-1.75, 2.19] |
| dome or closed roof | spread_fav | 921 | 88.14 | 87.69 | -0.44 [-2.51, 1.30] |
| dome or closed roof | total_over | 921 | 85.59 | 87.44 | 1.85 [0.05, 3.70] |
| dome or closed roof | total_under | 921 | 84.30 | 82.59 | -1.71 [-3.98, 0.39] |
| outdoors or open | spread_dog | 2331 | 84.72 | 85.81 | 1.10 [-0.13, 2.30] |
| outdoors or open | spread_fav | 2331 | 88.09 | 87.02 | -1.07 [-2.39, 0.09] |
| outdoors or open | total_over | 2331 | 85.60 | 85.70 | 0.10 [-1.16, 1.34] |
| outdoors or open | total_under | 2331 | 84.30 | 84.66 | 0.35 [-0.89, 1.64] |
<!--/CACHE syn_roof-->
<!--CACHE inv-->
| season | games with result | regular | playoff | first kick-off | last kick-off | pregame snapshots per game | books with a spread at close (median) | Pinnacle spread at T-96h | at T-60 | at close |
|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| 2024 | 285 | 272 | 13 | 2024-09-05 | 2025-02-09 | 38.9 | 19.0 | 265 | 285 | 284 |
| 2025 | 285 | 272 | 13 | 2025-09-04 | 2026-02-08 | 37.7 | 24.0 | 273 | 285 | 285 |
| 2026 | 228 | 228 | 0 | 2026-09-09 | 2026-12-25 | 36.4 | 25.0 | 218 | 228 | 228 |
<!--/CACHE inv-->
<!--CACHE lag-->
| role | min minutes before kick-off | median | max |
|---|---:|---:|---:|
| open | 5760.3 | 5764.4 | 5764.9 |
| t60 | 60.3 | 64.4 | 64.9 |
| close | 1.4 | 4.4 | 5.4 |
<!--/CACHE lag-->
<!--CACHE age-->
| role | median quote age, s | p90 | p99 |
|---|---:|---:|---:|
| open | 38 | 85 | 299 |
| t60 | 30 | 76 | 293 |
| close | 32 | 88 | 340 |
<!--/CACHE age-->
<!--CACHE hold-->
| book | games | moneyline hold % | spread hold % | total hold % |
|---|---:|---:|---:|---:|
| pinnacle | 797 | 2.78 | 2.47 | 2.94 |
| lowvig | 796 | 3.70 | 2.45 | 3.43 |
| betonlineag | 797 | 3.69 | 4.70 | 4.74 |
| matchbook | 710 | 0.68 | 1.71 | 2.20 |
| circasports | 78 | 3.50 | 4.72 | 4.76 |
| draftkings | 797 | 4.26 | 4.67 | 4.71 |
| fanduel | 796 | 4.06 | 4.83 | 4.79 |
| betmgm | 775 | 4.34 | 4.16 | 4.67 |
| williamhill_us | 794 | 4.40 | 4.72 | 4.77 |
| betrivers | 797 | 5.24 | 5.43 | 5.33 |
| fanatics | 511 | 4.48 | 4.72 | 4.75 |
| bovada | 788 | 4.11 | 4.68 | 4.72 |
| betus | 797 | 3.78 | 4.67 | 4.75 |
| mybookieag | 789 | 4.73 | 4.71 | 4.77 |
<!--/CACHE hold-->
<!--CACHE dev-->
| book | spread T-96h | spread T-60 | spread close | spread >=2pp at close % | total T-96h | total T-60 | total close | total >=2pp at close % | ML T-96h | ML T-60 | ML close | ML >=2pp at close % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| lowvig | 0.62 | 0.49 | 0.61 | 2.14 | 0.72 | 0.63 | 0.68 | 2.39 | 0.52 | 0.55 | 0.68 | 3.20 |
| betonlineag | 0.66 | 0.69 | 0.77 | 4.52 | 0.72 | 0.65 | 0.70 | 3.14 | 0.52 | 0.58 | 0.71 | 4.09 |
| matchbook | 0.43 | 0.49 | 0.63 | 2.25 | 0.36 | 0.52 | 0.67 | 3.31 | 0.63 | 0.66 | 0.82 | 6.48 |
| circasports | 0.77 | 0.84 | 0.87 | 5.13 | 0.74 | 0.59 | 0.81 | 5.13 | 0.65 | 0.68 | 0.91 | 11.54 |
| draftkings | 0.85 | 1.08 | 1.20 | 18.70 | 0.73 | 0.82 | 0.93 | 11.31 | 1.03 | 0.93 | 1.05 | 12.80 |
| fanduel | 0.93 | 0.85 | 0.92 | 8.92 | 0.91 | 0.82 | 0.82 | 6.66 | 0.91 | 0.78 | 0.91 | 7.41 |
| betmgm | 0.86 | 0.86 | 0.98 | 11.10 | 0.76 | 0.78 | 0.84 | 4.92 | 0.82 | 0.75 | 0.89 | 7.45 |
| williamhill_us | 0.77 | 0.91 | 0.94 | 8.19 | 0.74 | 0.75 | 0.84 | 5.16 | 0.68 | 0.67 | 0.79 | 4.91 |
| betrivers | 0.95 | 1.00 | 1.08 | 15.06 | 0.92 | 0.87 | 0.95 | 7.06 | 0.91 | 0.88 | 1.00 | 11.28 |
| fanatics | 0.58 | 0.76 | 0.82 | 5.48 | 0.47 | 0.60 | 0.65 | 2.15 | 0.49 | 0.61 | 0.72 | 2.54 |
| bovada | 0.53 | 0.89 | 1.00 | 11.42 | 0.47 | 0.84 | 0.94 | 8.62 | 0.31 | 0.64 | 0.80 | 7.60 |
| betus | 0.78 | 0.73 | 0.77 | 4.39 | 0.73 | 0.69 | 0.76 | 3.89 | 0.57 | 0.59 | 0.69 | 2.73 |
| mybookieag | 0.92 | 0.91 | 0.99 | 10.65 | 0.72 | 0.75 | 0.87 | 5.58 | 0.82 | 0.69 | 0.85 | 6.21 |
<!--/CACHE dev-->
<!--CACHE clv_spreads-->
| book | T-96h bets | T-96h mean | T-96h sd | T-96h p10 | T-96h p90 | T-96h >0 % | T-60 bets | T-60 mean | T-60 sd | T-60 p10 | T-60 p90 | T-60 >0 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pinnacle | 1512 | -1.46 | 3.82 | -5.92 | 3.02 | 34.33 | 1594 | -1.23 | 1.11 | -2.54 | 0.04 | 10.66 |
| lowvig | 1498 | -1.22 | 3.79 | -5.57 | 3.13 | 36.05 | 1592 | -1.22 | 1.16 | -2.62 | 0.20 | 13.32 |
| betonlineag | 1502 | -2.34 | 3.80 | -6.73 | 2.03 | 25.37 | 1594 | -2.35 | 1.29 | -4.01 | -0.65 | 3.39 |
| matchbook | 1468 | -1.12 | 3.77 | -5.53 | 3.15 | 36.38 | 1560 | -0.57 | 1.11 | -1.91 | 0.76 | 28.46 |
| circasports | 120 | -2.37 | 4.43 | -6.89 | 2.13 | 30.00 | 156 | -2.36 | 1.59 | -4.26 | -0.47 | 8.97 |
| draftkings | 1502 | -2.35 | 3.98 | -6.98 | 2.33 | 25.90 | 1594 | -2.34 | 1.74 | -4.56 | -0.18 | 8.47 |
| fanduel | 1510 | -2.41 | 3.92 | -6.89 | 2.07 | 25.30 | 1592 | -2.41 | 1.46 | -4.23 | -0.62 | 5.21 |
| betmgm | 1474 | -2.32 | 3.98 | -7.07 | 2.42 | 26.39 | 1536 | -2.10 | 1.61 | -4.18 | -0.06 | 9.31 |
| williamhill_us | 1492 | -2.36 | 3.90 | -6.78 | 2.09 | 25.47 | 1570 | -2.35 | 1.56 | -4.33 | -0.43 | 6.62 |
| betrivers | 1512 | -2.69 | 4.00 | -7.49 | 2.01 | 23.15 | 1594 | -2.69 | 1.67 | -4.84 | -0.53 | 5.58 |
| fanatics | 970 | -2.36 | 3.94 | -6.83 | 2.12 | 25.36 | 1026 | -2.36 | 1.40 | -4.13 | -0.61 | 5.07 |
| bovada | 1456 | -2.35 | 3.90 | -6.97 | 2.23 | 25.14 | 1572 | -2.34 | 1.70 | -4.19 | -0.52 | 6.23 |
| betus | 1434 | -2.33 | 3.89 | -6.80 | 2.10 | 25.59 | 1592 | -2.34 | 1.36 | -4.01 | -0.65 | 4.46 |
| mybookieag | 1404 | -2.36 | 3.98 | -6.98 | 2.35 | 25.71 | 1576 | -2.35 | 1.56 | -4.34 | -0.34 | 6.79 |
<!--/CACHE clv_spreads-->
<!--CACHE clv_totals-->
| book | T-96h bets | T-96h mean | T-96h sd | T-96h p10 | T-96h p90 | T-96h >0 % | T-60 bets | T-60 mean | T-60 sd | T-60 p10 | T-60 p90 | T-60 >0 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pinnacle | 1512 | -1.72 | 3.61 | -5.90 | 2.44 | 28.84 | 1594 | -1.47 | 1.26 | -2.95 | 0.03 | 10.41 |
| lowvig | 1498 | -1.71 | 3.57 | -5.82 | 2.39 | 28.70 | 1592 | -1.71 | 1.33 | -3.40 | -0.04 | 9.86 |
| betonlineag | 1502 | -2.37 | 3.59 | -6.49 | 1.76 | 22.30 | 1594 | -2.37 | 1.35 | -4.09 | -0.67 | 4.20 |
| matchbook | 1468 | -1.38 | 3.58 | -5.66 | 2.82 | 32.49 | 1556 | -0.77 | 1.22 | -2.27 | 0.72 | 24.29 |
| circasports | 120 | -2.38 | 5.18 | -8.95 | 4.19 | 29.17 | 156 | -2.38 | 1.23 | -4.09 | -0.67 | 3.85 |
| draftkings | 1502 | -2.36 | 3.69 | -6.69 | 1.93 | 23.17 | 1594 | -2.35 | 1.55 | -4.40 | -0.30 | 6.40 |
| fanduel | 1510 | -2.39 | 3.69 | -6.65 | 1.90 | 21.99 | 1592 | -2.39 | 1.49 | -4.31 | -0.52 | 4.96 |
| betmgm | 1512 | -2.33 | 3.65 | -6.65 | 1.89 | 22.35 | 1572 | -2.34 | 1.47 | -4.21 | -0.52 | 5.28 |
| williamhill_us | 1492 | -2.39 | 3.64 | -6.64 | 1.89 | 21.92 | 1570 | -2.38 | 1.45 | -4.21 | -0.54 | 4.78 |
| betrivers | 1430 | -2.64 | 3.72 | -6.87 | 1.64 | 20.49 | 1474 | -2.65 | 1.59 | -4.75 | -0.60 | 4.68 |
| fanatics | 970 | -2.38 | 3.67 | -6.53 | 1.77 | 20.82 | 1024 | -2.38 | 1.21 | -3.94 | -0.82 | 2.54 |
| bovada | 1456 | -2.37 | 3.64 | -6.64 | 1.88 | 22.25 | 1574 | -2.36 | 1.61 | -4.24 | -0.47 | 5.84 |
| betus | 1434 | -2.38 | 3.54 | -6.44 | 1.70 | 21.69 | 1592 | -2.38 | 1.35 | -4.09 | -0.67 | 4.15 |
| mybookieag | 1400 | -2.38 | 3.68 | -6.65 | 1.89 | 22.07 | 1576 | -2.38 | 1.45 | -4.21 | -0.55 | 4.76 |
<!--/CACHE clv_totals-->
<!--CACHE clv_h2h-->
| book | T-96h bets | T-96h mean | T-96h sd | T-96h p10 | T-96h p90 | T-96h >0 % | T-60 bets | T-60 mean | T-60 sd | T-60 p10 | T-60 p90 | T-60 >0 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pinnacle | 1512 | -1.66 | 3.46 | -5.53 | 2.30 | 27.58 | 1594 | -1.39 | 1.23 | -2.82 | -0.03 | 9.28 |
| lowvig | 1434 | -1.85 | 3.44 | -5.73 | 2.18 | 27.13 | 1564 | -1.85 | 1.52 | -3.83 | 0.03 | 10.36 |
| betonlineag | 1438 | -1.85 | 3.44 | -5.73 | 2.19 | 27.12 | 1566 | -1.85 | 1.58 | -3.86 | 0.14 | 11.05 |
| matchbook | 1472 | -0.66 | 3.44 | -4.55 | 3.18 | 40.22 | 1558 | -0.27 | 1.31 | -1.87 | 1.36 | 41.53 |
| circasports | 116 | -1.72 | 3.91 | -6.19 | 2.74 | 37.07 | 156 | -1.75 | 1.74 | -4.19 | 0.62 | 17.95 |
| draftkings | 1502 | -2.13 | 3.67 | -6.45 | 2.16 | 26.76 | 1594 | -2.13 | 1.79 | -4.44 | 0.21 | 11.98 |
| fanduel | 1510 | -2.03 | 3.69 | -6.32 | 2.26 | 27.02 | 1592 | -2.03 | 1.74 | -4.22 | 0.19 | 12.06 |
| betmgm | 1500 | -2.19 | 3.67 | -6.49 | 2.08 | 25.47 | 1570 | -2.16 | 1.75 | -4.42 | 0.06 | 11.02 |
| williamhill_us | 1490 | -2.21 | 3.59 | -6.28 | 1.94 | 23.62 | 1570 | -2.20 | 1.69 | -4.43 | -0.04 | 9.75 |
| betrivers | 1510 | -2.62 | 3.73 | -7.06 | 1.73 | 22.12 | 1594 | -2.63 | 1.84 | -5.05 | -0.37 | 7.47 |
| fanatics | 970 | -2.24 | 3.57 | -6.41 | 1.96 | 22.89 | 1026 | -2.23 | 1.63 | -4.29 | -0.18 | 8.19 |
| bovada | 1458 | -2.05 | 3.54 | -6.19 | 2.11 | 24.14 | 1572 | -2.07 | 1.57 | -3.92 | -0.33 | 6.93 |
| betus | 1366 | -1.88 | 3.41 | -5.89 | 2.15 | 26.13 | 1546 | -1.89 | 1.46 | -3.79 | -0.08 | 9.38 |
| mybookieag | 1410 | -2.73 | 3.57 | -6.85 | 1.47 | 19.65 | 1576 | -2.36 | 1.75 | -4.50 | -0.17 | 8.82 |
<!--/CACHE clv_h2h-->
<!--CACHE clvq-->
| market | bet at | book | bets | mean | sd | p5 | p25 | median | p75 | p95 | >0 % | >=+2pp % |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| spreads | T-96h | Pinnacle | 1512 | -1.46 | 3.82 | -7.40 | -3.73 | -1.46 | 0.87 | 4.50 | 34.33 | 15.21 |
| spreads | T-96h | US retail, 9 books | 12754 | -2.40 | 3.94 | -8.56 | -4.82 | -2.38 | 0.02 | 3.72 | 25.33 | 10.87 |
| spreads | T-60 | Pinnacle | 1594 | -1.23 | 1.11 | -3.07 | -1.90 | -1.22 | -0.56 | 0.58 | 10.66 | 0.69 |
| spreads | T-60 | US retail, 9 books | 13652 | -2.37 | 1.58 | -4.99 | -3.40 | -2.38 | -1.33 | 0.22 | 6.46 | 0.40 |
| totals | T-96h | Pinnacle | 1512 | -1.72 | 3.61 | -7.39 | -3.74 | -1.70 | 0.33 | 3.97 | 28.84 | 12.96 |
| totals | T-96h | US retail, 9 books | 12706 | -2.40 | 3.66 | -8.06 | -4.51 | -2.38 | -0.32 | 3.27 | 21.91 | 9.36 |
| totals | T-60 | Pinnacle | 1594 | -1.47 | 1.26 | -3.63 | -2.14 | -1.46 | -0.78 | 0.67 | 10.41 | 0.82 |
| totals | T-60 | US retail, 9 books | 13568 | -2.40 | 1.48 | -4.78 | -3.30 | -2.38 | -1.46 | -0.00 | 4.92 | 0.34 |
| h2h | T-96h | Pinnacle | 1512 | -1.66 | 3.46 | -6.92 | -3.55 | -1.68 | 0.23 | 3.65 | 27.58 | 11.71 |
| h2h | T-96h | US retail, 9 books | 12716 | -2.23 | 3.62 | -7.82 | -4.37 | -2.23 | -0.06 | 3.32 | 24.27 | 10.02 |
| h2h | T-60 | Pinnacle | 1594 | -1.39 | 1.23 | -3.40 | -2.11 | -1.32 | -0.67 | 0.47 | 9.28 | 0.88 |
| h2h | T-60 | US retail, 9 books | 13640 | -2.19 | 1.71 | -5.08 | -3.28 | -2.16 | -1.09 | 0.60 | 9.57 | 0.80 |
<!--/CACHE clvq-->
<!--CACHE edge-->
| market | bet at | bets | games | mean edge at bet, pp | CLV vs Pinnacle close, pp [95% CI] | avg price % | hit % | ROI % [95% CI] |
|---|---|---:|---:|---:|---|---:|---:|---|
| spreads | T-96h | 299 | 186 | 0.49 | -0.13 [-0.72, 0.45] | 51.48 | 61.38 | 18.7 [1.7, 34.4] |
| spreads | T-60 | 410 | 227 | 0.51 | 0.17 [-0.01, 0.36] | 51.47 | 54.52 | 5.7 [-9.9, 20.0] |
| spreads | close | 567 | 291 | 0.56 | 0.56 [0.51, 0.62] | 51.52 | 58.12 | 12.3 [-0.8, 24.5] |
| totals | T-96h | 168 | 119 | 0.49 | -0.56 [-1.50, 0.37] | 51.75 | 48.50 | -6.1 [-25.4, 14.9] |
| totals | T-60 | 189 | 128 | 0.56 | -0.27 [-0.58, 0.07] | 51.66 | 53.76 | 3.9 [-14.4, 22.5] |
| totals | close | 253 | 158 | 0.51 | 0.51 [0.42, 0.63] | 51.81 | 55.02 | 6.1 [-12.1, 25.5] |
| h2h | T-96h | 611 | 247 | 0.64 | 0.63 [0.24, 1.03] | 26.98 | 26.51 | -12.0 [-37.5, 15.2] |
| h2h | T-60 | 799 | 280 | 0.65 | 0.70 [0.57, 0.82] | 24.83 | 21.15 | -17.8 [-47.5, 16.1] |
| h2h | close | 1290 | 367 | 0.73 | 0.73 [0.67, 0.79] | 26.11 | 23.57 | -15.6 [-36.8, 7.5] |
<!--/CACHE edge-->
<!--CACHE leadlag-->
| market | from | gaps | games | mean abs gap, pp | share closed by Pinnacle moving [95% CI] | share closed by the book moving [95% CI] | book minus Pinnacle, 95% CI |
|---|---|---:|---:|---:|---|---|---|
| spreads | T-96h | 3640 | 735 | 1.22 | 0.09 [-0.09, 0.30] | 0.70 [0.51, 0.89] | [0.22, 0.98] |
| spreads | T-60 | 4256 | 791 | 1.28 | 0.05 [0.01, 0.10] | 0.32 [0.28, 0.37] | [0.19, 0.34] |
| totals | T-96h | 3447 | 726 | 1.13 | 0.27 [0.06, 0.47] | 0.71 [0.52, 0.91] | [0.04, 0.84] |
| totals | T-60 | 3917 | 779 | 1.15 | 0.19 [0.12, 0.26] | 0.34 [0.30, 0.39] | [0.05, 0.27] |
| h2h | T-96h | 3417 | 753 | 1.17 | 0.06 [-0.10, 0.23] | 0.77 [0.61, 0.91] | [0.39, 1.01] |
| h2h | T-60 | 3796 | 790 | 1.12 | 0.03 [-0.02, 0.09] | 0.30 [0.26, 0.34] | [0.18, 0.35] |
<!--/CACHE leadlag-->
<!--CACHE leadlag_book-->
| market | book | gaps | games | mean abs gap, pp | share closed by Pinnacle moving [95% CI] | share closed by the book moving [95% CI] | book minus Pinnacle, 95% CI |
|---|---|---:|---:|---:|---|---|---|
| spreads | lowvig | 272 | 272 | 1.02 | 0.37 [0.27, 0.48] | 0.37 [0.27, 0.47] | [-0.18, 0.19] |
| spreads | betonlineag | 425 | 425 | 1.08 | 0.21 [0.13, 0.29] | 0.38 [0.31, 0.45] | [0.04, 0.30] |
| spreads | matchbook | 285 | 285 | 0.88 | 0.52 [0.40, 0.65] | 0.10 [-0.01, 0.21] | [-0.63, -0.22] |
| spreads | draftkings | 566 | 566 | 1.42 | 0.02 [-0.03, 0.08] | 0.17 [0.12, 0.22] | [0.07, 0.23] |
| spreads | fanduel | 490 | 490 | 1.23 | 0.11 [0.04, 0.17] | 0.25 [0.20, 0.31] | [0.04, 0.25] |
| spreads | betmgm | 461 | 461 | 1.26 | 0.03 [-0.04, 0.10] | 0.26 [0.21, 0.31] | [0.12, 0.33] |
| spreads | williamhill_us | 524 | 524 | 1.23 | 0.04 [-0.03, 0.11] | 0.36 [0.30, 0.42] | [0.21, 0.44] |
| spreads | betrivers | 563 | 563 | 1.32 | 0.01 [-0.05, 0.07] | 0.37 [0.31, 0.43] | [0.26, 0.45] |
| spreads | bovada | 437 | 437 | 1.41 | 0.05 [-0.01, 0.13] | 0.38 [0.21, 0.56] | [0.10, 0.55] |
| totals | lowvig | 384 | 384 | 1.04 | 0.36 [0.25, 0.47] | 0.47 [0.38, 0.58] | [-0.08, 0.32] |
| totals | betonlineag | 400 | 400 | 1.06 | 0.35 [0.23, 0.46] | 0.49 [0.39, 0.60] | [-0.07, 0.36] |
| totals | matchbook | 293 | 293 | 0.93 | 0.79 [0.66, 0.92] | -0.04 [-0.17, 0.08] | [-1.06, -0.61] |
| totals | draftkings | 466 | 466 | 1.23 | 0.15 [0.07, 0.23] | 0.28 [0.21, 0.35] | [0.01, 0.25] |
| totals | fanduel | 485 | 485 | 1.18 | 0.19 [0.11, 0.28] | 0.36 [0.28, 0.43] | [0.02, 0.31] |
| totals | betmgm | 466 | 466 | 1.13 | 0.22 [0.13, 0.31] | 0.32 [0.25, 0.39] | [-0.03, 0.24] |
| totals | williamhill_us | 447 | 447 | 1.12 | 0.22 [0.13, 0.30] | 0.36 [0.28, 0.44] | [-0.00, 0.29] |
| totals | betrivers | 492 | 492 | 1.18 | 0.11 [0.02, 0.18] | 0.33 [0.28, 0.40] | [0.11, 0.36] |
| totals | bovada | 449 | 449 | 1.28 | 0.16 [0.09, 0.24] | 0.32 [0.21, 0.43] | [-0.01, 0.31] |
<!--/CACHE leadlag_book-->
<!--CACHE acc-->
| book | games | Brier | Pinnacle Brier, same games | difference x1000 [95% CI] |
|---|---:|---:|---:|---|
| lowvig | 779 | 0.2069 | 0.2070 | -0.16 [-0.69, 0.35] |
| betonlineag | 780 | 0.2068 | 0.2070 | -0.17 [-0.71, 0.39] |
| matchbook | 769 | 0.2077 | 0.2082 | -0.50 [-1.09, 0.12] |
| draftkings | 794 | 0.2074 | 0.2078 | -0.38 [-1.16, 0.46] |
| fanduel | 793 | 0.2078 | 0.2079 | -0.13 [-0.83, 0.55] |
| betmgm | 789 | 0.2070 | 0.2074 | -0.39 [-1.08, 0.32] |
| williamhill_us | 791 | 0.2072 | 0.2074 | -0.14 [-0.71, 0.48] |
| betrivers | 768 | 0.2088 | 0.2089 | -0.10 [-0.89, 0.68] |
| fanatics | 509 | 0.2102 | 0.2103 | -0.06 [-0.77, 0.68] |
| bovada | 786 | 0.2080 | 0.2080 | -0.08 [-0.83, 0.62] |
| betus | 767 | 0.2063 | 0.2064 | -0.04 [-0.57, 0.49] |
| mybookieag | 786 | 0.2074 | 0.2075 | -0.11 [-0.73, 0.54] |
<!--/CACHE acc-->
