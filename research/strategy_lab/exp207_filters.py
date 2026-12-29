"""Exp 207: leg filters vs per-leg hit rate and 40/50/60-leg implied ticket hit rates. Spec exp207_SPEC_exploratory.md + ADDENDUM_1. Paper only, read-only."""
import sys, json, datetime, collections, itertools, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
HERE = Path(__file__).resolve().parent; R = HERE.parents[1]; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(R))
import exp202_tilt as T
import exp197_lib as L197
from research.live_snipe.preplacement_check import kalshi_taker_fee_per_contract as kfee
B = 2000; SEED = 20261208; RSEED = 20261207
PT = datetime.timezone(datetime.timedelta(hours=-8))
def tipday(r): return T.ts(r['tip']).astimezone(PT).date().isoformat()
def stat(legs_g, price, fee, y, rng):
    """legs_g: game id array; returns dict with h, u, CI, tickets"""
    df = pd.DataFrame(dict(g=legs_g, y=y, u=y - price - fee, pr=price + fee)); g = df.groupby('g').agg(y=('y', 'sum'), u=('u', 'sum'), pr=('pr', 'sum'), n=('y', 'size')); n = len(g)
    Y, U, P, N = g.y.values, g.u.values, g.pr.values, g.n.values.astype(float)
    h = Y.sum() / N.sum(); u = U.sum() / N.sum(); pr = P.sum() / N.sum()
    ix = rng.integers(0, n, size=(B, n)); hb = Y[ix].sum(1) / N[ix].sum(1); ub = U[ix].sum(1) / N[ix].sum(1)
    o = dict(n_legs=int(N.sum()), n_games=int(n), hit=round(float(h), 4), mean_price_plus_fee=round(float(pr), 4), hit_CI95=[round(float(np.percentile(hb, 2.5)), 4), round(float(np.percentile(hb, 97.5)), 4)],
             u_pp=round(float(u * 100), 2), u_CI95_pp=[round(float(np.percentile(ub, 2.5) * 100), 2), round(float(np.percentile(ub, 97.5) * 100), 2)], p_u_le_0=round(float((np.sum(ub <= 0) + 1) / (B + 1)), 4))
    for k in (40, 50, 60):
        o[f'ticket{k}_hit'] = round(float(h ** k), 5); o[f'ticket{k}_hit_CI95'] = [round(float(np.percentile(hb ** k, 2.5)), 5), round(float(np.percentile(hb ** k, 97.5)), 5)]
        o[f'ticket{k}_price_prob'] = round(float(pr ** k), 6); o[f'ticket{k}_hit_over_price_ratio'] = round(float((h / pr) ** k), 3)
    o['flags'] = ('TOO THIN (hit CI width > 6pp)' if o['hit_CI95'][1] - o['hit_CI95'][0] > 0.06 else '')
    return o
def perday(days):
    c = collections.Counter(days); v = [c[d] for d in sorted(c)]
    return dict(by_day=dict(sorted(c.items())), min=int(min(v)), median=float(np.median(v)), max=int(max(v)), days_ge_40=int(sum(x >= 40 for x in v)), n_days=len(v))
def pick(legs, keyf, seed):
    grp = collections.defaultdict(list)
    for r in legs: grp[keyf(r)].append(r)
    rng = np.random.default_rng(seed); out = []
    for k in sorted(grp, key=str):
        Lg = sorted(grp[k], key=lambda r: r['leg']); out.append(Lg[int(rng.integers(len(Lg)))])
    return out
def holm_bh(ps):
    names = list(ps); p = np.array([ps[k] for k in names]); m = len(p); o = np.argsort(p)
    holm = np.empty(m); run = 0
    for rank, i in enumerate(o): run = max(run, (m - rank) * p[i]); holm[i] = min(1, run)
    bh = np.empty(m); run = 1
    for rank in range(m - 1, -1, -1): i = o[rank]; run = min(run, p[i] * m / (rank + 1)); bh[i] = min(1, run)
    return {names[i]: dict(p=round(float(p[i]), 4), holm_p=round(float(holm[i]), 4), bh_q=round(float(bh[i]), 4)) for i in range(m)}
# ---------------- T
rep, G, nl = T.build('report_2026-12-08.json'); assert len(G) == 7280 == rep['graded']
base = [r for r in G if not r['seed'] and r.get('cal_p') is not None and r.get('ask') is not None and r['cal_p'] >= 0.80 and r.get('spread') is not None]
for r in base: r['day'] = tipday(r); r['cap'] = min(r['cal_p'], r['ask']); r['fee_'] = r.get('fee') or 0.0
A = lambda r: r['spread'] <= 0.02; Bf = lambda r: not r.get('gap8')
D = {85: lambda r: r['cap'] >= .85, 90: lambda r: r['cap'] >= .90, 95: lambda r: r['cap'] >= .95}
var = {'base': lambda r: True, 'A': A, 'B': Bf, 'D85': D[85], 'D90': D[90], 'D95': D[95]}
for d in (85, 90, 95):
    var[f'A+D{d}'] = (lambda d: lambda r: A(r) and D[d](r))(d); var[f'B+D{d}'] = (lambda d: lambda r: Bf(r) and D[d](r))(d); var[f'A+B+D{d}'] = (lambda d: lambda r: A(r) and Bf(r) and D[d](r))(d)
var['A+B'] = lambda r: A(r) and Bf(r)
SL = {'TRAIN_Dec3_5': lambda d: '2026-12-03' <= d <= '2026-12-05', 'OOS_Dec6_7': lambda d: '2026-12-06' <= d <= '2026-12-07', 'ALL': lambda d: True}
res = dict(spec='exp207_SPEC_exploratory.md + exp207_ADDENDUM_1.md', run_at=datetime.datetime.now().isoformat(timespec='seconds'), B=B, seed=SEED, rung_seed=RSEED, T_base_legs=len(base), T_base_by_day=dict(sorted(collections.Counter(r['day'] for r in base).items())))
resT = {}
for nm, f in var.items():
    elig = [r for r in base if f(r)]; one = pick(elig, lambda r: (r['sport'], r['game_id'], r['market'], str(r.get('player')), str(r.get('team')), r['side']), RSEED); o = {}
    for sn, sf in SL.items():
        s = [r for r in one if sf(r['day'])]
        if len(s) < 5: o[sn] = dict(n_legs=len(s)); continue
        st = stat(np.array([r['gkey'] for r in s]), np.array([r['ask'] for r in s]), np.array([r['fee_'] for r in s]), np.array([r['y'] for r in s], float), np.random.default_rng(SEED))
        ds = sorted({r['day'] for r in s}); st['IDEA56'] = dict(n_legs=len(s), n_games=st['n_games'], n_days=len(ds), date_min=ds[0], date_max=ds[-1]); st['legs_per_day'] = perday([r['day'] for r in s])
        st['sports'] = dict(collections.Counter(r['sport'] for r in s)); st['flags'] = (st['flags'] + '; ' if st['flags'] else '') + 'TOO SHORT (n_days<14)' + ('; CANNOT BUILD A 40-LEG TICKET (median legs/day < 40)' if st['legs_per_day']['median'] < 40 else '')
        o[sn] = st
    resT[nm] = o
res['T_variants'] = resT
fam = [k for k in var if k != 'base']
for sn in SL: res.setdefault('T_multiple_testing', {})[sn] = holm_bh({k: resT[k][sn]['p_u_le_0'] for k in fam if 'p_u_le_0' in resT[k].get(sn, {})})
# frozen selection on TRAIN
cand = [(k, resT[k]['TRAIN_Dec3_5']) for k in var if 'ticket50_hit' in resT[k].get('TRAIN_Dec3_5', {})]
elig_sel = [(k, s) for k, s in cand if s['legs_per_day']['median'] >= 40]
pool = elig_sel if elig_sel else cand; sel = max(pool, key=lambda x: x[1]['ticket50_hit'])[0]
res['SELECTED_on_TRAIN'] = dict(variant=sel, rule='median TRAIN legs/day >= 40 then max h^50' if elig_sel else 'NO variant had median TRAIN legs/day >= 40; picked max h^50 overall (cannot build 40-leg tickets)', candidates_meeting_40_per_day=[k for k, _ in elig_sel], OOS=resT[sel]['OOS_Dec6_7'], TRAIN=resT[sel]['TRAIN_Dec3_5'])
# all-rungs sensitivity on key variants
res['T_all_rungs_sensitivity'] = {}
for nm in ('base', 'A', 'B', 'D90', 'A+B+D90'):
    s = [r for r in base if var[nm](r) and SL['OOS_Dec6_7'](r['day'])]
    if len(s) >= 20: res['T_all_rungs_sensitivity'][nm] = stat(np.array([r['gkey'] for r in s]), np.array([r['ask'] for r in s]), np.array([r['fee_'] for r in s]), np.array([r['y'] for r in s], float), np.random.default_rng(SEED))
# by sport for base/A/D90 OOS+ALL (what drives the hit rate)
bs = {}
for nm in ('base', 'A', 'B', 'D90'):
    one = pick([r for r in base if var[nm](r)], lambda r: (r['sport'], r['game_id'], r['market'], str(r.get('player')), str(r.get('team')), r['side']), RSEED)
    for sp in sorted({r['sport'] for r in one}):
        s = [r for r in one if r['sport'] == sp]
        if len(s) >= 40: bs[f'{nm}|{sp}|ALL'] = stat(np.array([r['gkey'] for r in s]), np.array([r['ask'] for r in s]), np.array([r['fee_'] for r in s]), np.array([r['y'] for r in s], float), np.random.default_rng(SEED))
res['T_by_sport'] = bs
print('T done', flush=True)
# ---------------- H
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
def sf(k, mu, r): return nbinom.sf(np.asarray(k) - 1, r, r / (r + np.asarray(mu)))
def solve(line, p, r, hi0):
    k = np.floor(line) + 1; lo = np.full(len(p), 0.01); hi = np.full(len(p), hi0)
    for _ in range(70):
        m = (lo + hi) / 2; up = sf(k, m, r) < p; lo = np.where(up, m, lo); hi = np.where(up, hi, m)
    return (lo + hi) / 2
DISP = json.load(open(R / 'models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
key = ['gid', 'pid', 'market']
def rfor_nba(m, line):
    b = int(min(line // 10, 3 if m == 'player_points' else 1 if m in ('player_assists', 'player_rebounds') else 0)) * 10
    k = f'nba|PROP:{m}|{b}:{b+10}'; return DISP[k]['dispersion'] if k in DISP else DISP[f'nba|PROP:{m}|0:10']['dispersion']
def build_H(sport):
    Q = pd.read_pickle(R / f'data/engine/quotes_{sport}.pkl'); Q = Q[Q.actual.notna() & (Q.p_over_nv > 0.02) & (Q.p_over_nv < 0.98)].copy()
    if sport == 'nfl': Q = Q[Q.market == 'player_receptions']
    mod = Q[Q.modal].groupby(key).agg(season=('season', 'first'), date=('date', 'first'), line=('line', 'first'), actual=('actual', 'first'), p=('p_over_nv', 'mean')).reset_index()
    rmap = {}
    if sport == 'nba': mod['r'] = [rfor_nba(m, l) for m, l in zip(mod.market, mod.line)]; hi0 = 80.0
    elif sport == 'nhl':
        for mk in mod.market.unique(): rmap[mk] = DISP[f'nhl|PROP:{mk}|0:10']['dispersion']
        mod['r'] = mod.market.map(rmap); hi0 = 400.0
    else:
        tr = mod[mod.season <= mod.season.min() + 1]
        def nll(lr):
            r = np.exp(lr); mu = solve(tr.line.values, tr.p.values, r, 400.0); return -nbinom.logpmf(tr.actual.values.astype(int), r, r / (r + mu)).mean()
        rmap['player_receptions'] = float(np.exp(minimize_scalar(nll, bounds=(np.log(0.3), np.log(500)), method='bounded').x)); mod['r'] = rmap['player_receptions']; hi0 = 400.0
    mod['mu'] = solve(mod.line.values, mod.p.values, mod.r.values, hi0)
    Q = Q.merge(mod[key + ['line']].rename(columns={'line': 'mline'}), on=key); off = Q[~Q.modal]
    lo = off[off.line < off.mline].groupby(key).book.nunique().rename('n_lo'); hi = off[off.line > off.mline].groupby(key).book.nunique().rename('n_hi')
    d = mod.merge(lo, on=key, how='left').merge(hi, on=key, how='left').fillna({'n_lo': 0, 'n_hi': 0})
    d['sk'] = np.where((d.n_lo > 0) & (d.n_hi == 0), 'off_below', np.where((d.n_hi > 0) & (d.n_lo == 0), 'off_above', np.where(d.n_hi + d.n_lo > 0, 'both', 'none')))
    rows = []
    for mk, g in d.groupby('market'):
        for o in range(0, 25):
            t = g.copy(); t['thr'] = np.floor(t.line) + 1 - o; t = t[t.thr >= 1]; t['pm'] = sf(t.thr.values, t.mu.values, t.r.values); rows.append(t)
    Lh = pd.concat(rows); Lh = Lh[(Lh.pm >= 0.80) & (Lh.pm < 0.99)].copy(); Lh['y'] = (Lh.actual >= Lh.thr).astype(int); Lh['sport'] = sport
    Lh['oos'] = Lh.season == d.season.max()
    return Lh[['sport', 'gid', 'pid', 'market', 'season', 'date', 'sk', 'pm', 'y', 'oos']], dict(r=rmap, n_player_game_markets=len(d), classes=d.sk.value_counts().to_dict(), latest_season=int(d.season.max()))
HL = []; Hmeta = {}
for sp in ('nba', 'nhl', 'nfl'):
    h, m = build_H(sp); HL.append(h); Hmeta[sp] = m; print('H', sp, len(h), m['classes'], flush=True)
H = pd.concat(HL, ignore_index=True); H['fee'] = [kfee(p) for p in H.pm.values]; H['above'] = H.sk == 'off_above'
res['H_meta'] = Hmeta
def hpick(df, seed):
    rng = np.random.default_rng(seed); df = df.copy(); df['rk'] = rng.random(len(df)); df = df.sort_values(['sport', 'gid', 'pid', 'market', 'rk'])
    return df.groupby(['sport', 'gid', 'pid', 'market']).head(1)
hv = {}
for cn, cf in (('ABOVE', lambda d: d.above), ('NOT-ABOVE', lambda d: ~d.above)):
    for fl in (0, 85, 90): hv[f'{cn}' + (f'+pm>={fl}' if fl else '')] = (cf, fl)
resH = {}
def hstat(s):
    st = stat((s.sport + ':' + s.gid).values, s.pm.values, s.fee.values, s.y.values.astype(float), np.random.default_rng(SEED)); ds = sorted(s.date.unique())
    st['IDEA56'] = dict(n_legs=len(s), n_games=st['n_games'], n_days=len(ds), date_min=str(ds[0]), date_max=str(ds[-1])); pdv = s.groupby('date').size().values; st['legs_per_game_date'] = dict(median=float(np.median(pdv)), max=int(pdv.max()), days_ge_40=int((pdv >= 40).sum()), n_dates=len(pdv))
    st['flags'] = (st['flags'] + '; ' if st['flags'] else '') + 'priced at the book-implied pm, NOT a Kalshi ask'; return st
for nm, (cf, fl) in hv.items():
    sub = H[cf(H) & (H.pm >= (fl / 100 if fl else 0.80))]; one = hpick(sub, RSEED); o = {}
    for sn, m in (('TRAIN_earlier_seasons', ~one.oos), ('OOS_latest_season', one.oos), ('ALL', one.oos | ~one.oos)):
        s = one[m]; o[sn] = hstat(s) if len(s) >= 40 else dict(n_legs=len(s))
    resH[nm] = o
for cn, cf in (('ABOVE', lambda d: d.above), ('NOT-ABOVE', lambda d: ~d.above)):
    for sp in ('nba', 'nhl', 'nfl'):
        s = hpick(H[cf(H) & (H.sport == sp)], RSEED); o = {}
        for sn, m in (('OOS_latest_season', s.oos), ('ALL', s.oos | ~s.oos)):
            z = s[m]; o[sn] = hstat(z) if len(z) >= 40 else dict(n_legs=len(z))
        resH[f'{cn}|{sp}'] = o
res['H_variants'] = resH
famH = [k for k in hv if k.count('|') == 0]
for sn in ('TRAIN_earlier_seasons', 'OOS_latest_season', 'ALL'): res.setdefault('H_multiple_testing', {})[sn] = holm_bh({k: resH[k][sn]['p_u_le_0'] for k in famH if 'p_u_le_0' in resH[k].get(sn, {})})
# ABOVE minus NOT-ABOVE gap in y - pm
one = hpick(H[H.pm >= 0.80], RSEED); gap = {}
for sp in ('pooled', 'nba', 'nhl', 'nfl'):
    for sn, m in (('ALL', np.ones(len(one), bool)), ('OOS_latest_season', one.oos.values)):
        s = one[m & ((one.sport == sp).values if sp != 'pooled' else True)]; gk = (s.sport + ':' + s.gid).values; e = (s.y - s.pm).values; ab = s.above.values
        df = pd.DataFrame(dict(g=gk, e=e, ab=ab)); a = df[df.ab]; n_ = df[~df.ab]
        if len(a) < 40 or len(n_) < 40: gap[f'{sp}|{sn}'] = dict(n_above=len(a), n_not=len(n_)); continue
        gs = sorted(df.g.unique()); gi = {g: i for i, g in enumerate(gs)}
        def agg(x): z = x.groupby('g').e.agg(['sum', 'count']).reindex(gs).fillna(0); return z['sum'].values, z['count'].values.astype(float)
        sa, na = agg(a); sn_, nn = agg(n_); rng = np.random.default_rng(SEED); ix = rng.integers(0, len(gs), size=(B, len(gs)))
        d_ = (sa[ix].sum(1) / np.maximum(na[ix].sum(1), 1) - sn_[ix].sum(1) / nn[ix].sum(1)) * 100
        gap[f'{sp}|{sn}'] = dict(n_above=int(len(a)), n_not_above=int(len(n_)), gap_above_pp=round(float(sa.sum() / na.sum() * 100), 2), gap_not_above_pp=round(float(sn_.sum() / nn.sum() * 100), 2), above_minus_not_pp=round(float((sa.sum() / na.sum() - sn_.sum() / nn.sum()) * 100), 2), CI95=[round(float(np.percentile(d_, 2.5)), 2), round(float(np.percentile(d_, 97.5)), 2)], n_games=len(gs))
res['H_above_minus_not_above_gap_y_minus_pm'] = gap
print('H done', flush=True)
# ---------------- autopsy on real tickets
df, aud, unm, nrg = L197.load()
trk = {r['leg']: r for r in G}
df['leg'] = df.ticker + ':' + df.side; df['trk'] = df.leg.map(lambda k: k in trk)
df['spread'] = df.leg.map(lambda k: trk[k]['spread'] if k in trk else np.nan); df['gap8'] = df.leg.map(lambda k: bool(trk[k].get('gap8')) if k in trk else np.nan)
df['cap'] = np.minimum(df.cal.astype(float), df.ask.astype(float))
def keep(row, name):
    parts = name.split('+'); known = True; ok = True
    for p in parts:
        if p == 'base': continue
        if p == 'A': v = None if row.spread != row.spread else row.spread <= 0.02
        elif p == 'B': v = None if row.gap8 != row.gap8 else (not row.gap8)
        else: v = None if row.cap != row.cap else row.cap >= int(p[1:]) / 100
        if v is None: known = False
        elif not v: return 'dropped'
    return 'kept' if known else 'unknown'
fl_names = [k for k in var if k != 'base']
miss = df[df.y == 0]; hit = df[df.y == 1]; aut = dict(n_graded_tickets=int(df.ref.nunique()), n_legs=len(df), n_missed=len(miss), n_hit=len(hit), leg_hit_rate=round(float(df.y.mean()), 4), tracker_matched_legs=int(df.trk.sum()), audit=aud, unmatched=len(unm),
    legs_dates=dict(sorted(df.legdate.value_counts().items())), date_min=str(df.legdate.min()), date_max=str(df.legdate.max()), n_games=int(df.game.nunique()),
    nov28_29=dict(note='NOT SCOREABLE: Nov 28-29 legs files (data/real_bets) have no per-leg outcomes (result blank / status active) and no cal p or spread; no regrade rows exist for those tickets', graded_legs=0))
tk = df.groupby('ref').agg(n=('y', 'size'), miss=('y', lambda s: int((1 - s).sum())), tag=('tag', 'first'), d=('legdate', 'min')); big = tk[tk.n >= 40]
aut['real_tickets_ge40_legs'] = dict(n=int(len(big)), wins=int((big.miss == 0).sum()), tags=sorted(big.tag.tolist()), misses_each=big.miss.tolist()); aut['tickets_all'] = dict(n=int(len(tk)), wins=int((tk.miss == 0).sum()))
aut['empirical_leg_hit_rate_ticket_implied'] = {k: round(float(df.y.mean() ** k), 5) for k in (40, 50, 60)}
vs = {}
for nm in fl_names:
    dm = miss.apply(lambda r: keep(r, nm), axis=1); dh = hit.apply(lambda r: keep(r, nm), axis=1); allk = df.apply(lambda r: keep(r, nm), axis=1)
    per = df.assign(k=allk).groupby('ref').apply(lambda g: pd.Series(dict(miss=int((g.y == 0).sum()), miss_not_dropped=int(((g.y == 0) & (g.k != 'dropped')).sum()), kept=int((g.k != 'dropped').sum()), n=len(g))))
    sv = per[(per.miss > 0) & (per.miss_not_dropped == 0)]
    vs[nm] = dict(misses_dropped=int((dm == 'dropped').sum()), misses_unknown=int((dm == 'unknown').sum()), misses_kept=int((dm == 'kept').sum()), pct_misses_dropped=round(float((dm == 'dropped').mean() * 100), 1),
                  hits_dropped=int((dh == 'dropped').sum()), hits_unknown=int((dh == 'unknown').sum()), pct_hits_dropped=round(float((dh == 'dropped').mean() * 100), 1),
                  lost_tickets_with_every_known_miss_dropped=int(len(sv)), lost_tickets=int((per.miss > 0).sum()), median_kept_legs_per_ticket=float(per.kept.median()))
    vs[nm]['precision_dropped_is_miss'] = round(float((dm == 'dropped').sum() / max(1, (dm == 'dropped').sum() + (dh == 'dropped').sum())), 3)
aut['variants'] = vs
aut['miss_rate_by_sport_family_side'] = {}
df['fam'] = df.ticker.str.split('-').str[0]; 
g = df.groupby(['fam', 'side']).y.agg(['size', 'mean']).reset_index(); g = g[g['size'] >= 25].sort_values('mean')
aut['miss_rate_by_sport_family_side'] = [dict(family=r.fam, side=r.side, n=int(r['size']), hit=round(float(r['mean']), 3)) for _, r in g.iterrows()]
aut['missed_legs'] = [dict(tag=r.tag, date=r.legdate, ticker=r.ticker, side=r.side, ask=r.ask, cal=r.cal, spread=None if r.spread != r.spread else r.spread, gap8=None if r.gap8 != r.gap8 else bool(r.gap8), dropped_by=[nm for nm in fl_names if keep(r, nm) == 'dropped'][:6]) for _, r in miss.iterrows()]
res['AUTOPSY_real_tickets'] = aut
json.dump(res, open(HERE / 'exp207_filters_results.json', 'w'), indent=1, default=str); print('wrote results')
