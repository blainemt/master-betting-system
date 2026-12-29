#!/usr/bin/env python3
"""NCAAB leg-selection grid (paper only; read-only on all inputs except its own outputs).

Re-run daily:  python3 research/ncaab/leg_grid/ncaab_leg_grid.py --refresh
  --refresh runs research/ncaab/capture/build_event_map.py and settle.py first (both ours, safe).
Outputs: research/ncaab/leg_grid/RESULTS.md, cells.json, cells.csv

Legs (one row = one Kalshi contract, last quote seen before tip):
  FWD     research/ncaab/capture/settled_last_pretip.parquet  (our capture, 7 series, real yes ask / no ask)
  LIVE    research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet tier=live, horizon=last, PT date < 2026-11-28
          (GAME/SPREAD/TOTAL only; NO ask = 1 - yes_bid, the real Kalshi identity; verified exact on FWD)
  BARRED  same file, PT date >= 2026-11-28 (Nov 28-29 is barred from the main score; shown separately)
  HIST    same file tier=historical (2025-26 season, retrospective candles; supplementary only)
Score per leg: y = 1 if the bought side wins; a = real ask in dollars (YES: yes ask, NO: 1 - yes bid);
  r = (y - a - 0.07*a*(1-a))*100  (cents per $1-payout contract, i.e. dollars per 100 contracts).
CIs: game-clustered bootstrap (resample game_id), 3000 draws, seed 0, 90% interval; p = two-sided p of mean r = 0 (bootstrap-SE normal approx). Multiple comparisons: Bonferroni and Benjamini-Hochberg over EVERY cell tried with n>0, using the
  normal-approx two-sided p from the game-clustered bootstrap SE (p column); plain bootstrap p resolution is only 1/3000.
Labels: TOO SHORT (n_days<14, cannot promote) | NO DATA | NOT AVAILABLE | UNSCORED (missing real bid)
  and for n_days>=14: NEGATIVE / NULL / POSITIVE-CANDIDATE (CI>0; still needs BH pass + the promotion rule).
Features are strictly as-of (prior finals of the same season only), from data/cbb/games.parquet.
"""
import argparse, json, subprocess, sys, re
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[3]
CAP = ROOT / 'research/ncaab/capture'
OUT = ROOT / 'research/ncaab/leg_grid'
CANDLES = ROOT / 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'
BARRED_FROM = pd.Timestamp('2026-11-28').date()
B = 3000
FEE = 0.07
MARKETS = ['GAME', 'SPREAD', 'TOTAL', 'TEAMTOTAL', '1H', '1HSPREAD', '1HTOTAL']
MAP = {'GAME': 'KXNCAAMBGAME', 'SPREAD': 'KXNCAAMBSPREAD', 'TOTAL': 'KXNCAAMBTOTAL', 'TEAMTOTAL': 'KXNCAAMBTEAMTOTAL',
       '1H': 'KXNCAAMB1H', '1HSPREAD': 'KXNCAAMB1HSPREAD', '1HTOTAL': 'KXNCAAMB1HTOTAL'}
LABEL = {v: k for k, v in MAP.items()}


# ---------------------------------------------------------------- features (as-of, prior finals only)
def team_features(g):
    """per game: pair pace, home/away rest days, home/away prior points allowed per game."""
    g = g.copy()
    g['start'] = pd.to_datetime(g['start_utc'], utc=True)
    g['day'] = pd.to_datetime(g['game_day'].astype(str))
    rows = []
    for side, opp in (('home', 'away'), ('away', 'home')):
        rows.append(pd.DataFrame(dict(game_id=g.game_id, season=g.season, start=g.start, day=g.day, team=g[f'{side}_id'],
                                      side=side, pf=g[f'{side}_score'], pa=g[f'{opp}_score'], tempo=g['tempo'],
                                      final=g.final.astype(bool))))
    t = pd.concat(rows).sort_values(['team', 'season', 'start', 'game_id'])
    gb = t.groupby(['team', 'season'], sort=False)
    t['prev_day'] = gb['day'].shift(1)
    t['rest'] = (t['day'] - t['prev_day']).dt.days
    fin = t.final & t.pa.notna()
    t['pa_f'] = t.pa.where(fin); t['tempo_f'] = t.tempo.where(fin)
    t['n_pa'] = gb['pa_f'].transform(lambda s: s.notna().cumsum().shift(1))
    t['cum_pa'] = gb['pa_f'].transform(lambda s: s.fillna(0).cumsum().shift(1))
    t['n_tp'] = gb['tempo_f'].transform(lambda s: s.notna().cumsum().shift(1))
    t['cum_tp'] = gb['tempo_f'].transform(lambda s: s.fillna(0).cumsum().shift(1))
    t['def_allowed'] = (t.cum_pa / t.n_pa).where(t.n_pa >= 4)
    t['pace'] = (t.cum_tp / t.n_tp).where(t.n_tp >= 4)
    h = t[t.side == 'home'].set_index('game_id'); a = t[t.side == 'away'].set_index('game_id')
    f = pd.DataFrame(index=h.index)
    f['rest_h'] = h.rest; f['rest_a'] = a.rest.reindex(f.index)
    f['def_h'] = h.def_allowed; f['def_a'] = a.def_allowed.reindex(f.index)
    f['pace_pair'] = (h.pace + a.pace.reindex(f.index)) / 2
    f['def_pair'] = f.def_h + f.def_a
    f['season'] = h.season
    return f


def tertile_cuts(f, col):
    s = f[col].dropna()
    return s.quantile(1 / 3), s.quantile(2 / 3)


# ---------------------------------------------------------------- load legs
def load_fwd(g):
    d = pd.read_parquet(CAP / 'settled_last_pretip.parquet')
    for c in ('ya', 'yb', 'na'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    d['event'] = d.ticker.str.rsplit('-', n=1).str[0]
    d['dataset'] = 'FWD'
    d['mkt'] = d.series.map(LABEL)
    d['side'] = d.side.fillna(0).astype(int)
    st = pd.to_datetime(g.set_index('game_id').start_utc.reindex(d.game_id).values, utc=True)
    d['date'] = st.tz_convert('America/Los_Angeles').date
    d['game_id'] = d.game_id.astype('int64')
    return d[['dataset', 'ticker', 'event', 'mkt', 'game_id', 'strike', 'side', 'ya', 'yb', 'na', 'outcome', 'date']]


def load_candles(g):
    from_dir = CAP
    sys.path.insert(0, str(from_dir))
    from build_event_map import name_key, team_from
    d = pd.read_parquet(CANDLES)
    d = d[d.series.isin([MAP['GAME'], MAP['SPREAD'], MAP['TOTAL']]) & (d.horizon == 'last')].copy()
    d = d[d.result.isin(['yes', 'no'])]
    d['outcome'] = (d.result == 'yes').astype(int)
    d['ya'] = pd.to_numeric(d.yes_ask, errors='coerce'); d['yb'] = pd.to_numeric(d.yes_bid, errors='coerce')
    d['na'] = 1 - d.yb
    d['mkt'] = d.series.map(LABEL)
    d['game_id'] = d.game_id.astype('int64')
    d['strike'] = d.floor_strike
    gi = g.drop_duplicates('game_id').set_index('game_id')
    d = d[d.game_id.isin(gi.index)].copy()
    d['date'] = pd.to_datetime(d.scheduled_start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.date
    # team side for GAME / SPREAD from the yes_sub_title
    keys = {}
    for gid, r in gi.iterrows():
        hk = {name_key(r[f'home_{x}']) for x in ('name', 'display', 'abbr') if pd.notna(r[f'home_{x}'])}
        ak = {name_key(r[f'away_{x}']) for x in ('name', 'display', 'abbr') if pd.notna(r[f'away_{x}'])}
        keys[gid] = (hk, ak)
    def side_of(r):
        if r.mkt == 'TOTAL':
            return 0
        t = r.yes_sub_title if r.mkt == 'GAME' else team_from(r.series, re.sub(r' wins by over.*', ' wins by over', r.yes_sub_title or '') if False else r.yes_sub_title, None)
        if r.mkt == 'SPREAD':
            m = re.match(r'^(.*?) wins by over', r.yes_sub_title or ''); t = m and m[1]
        if not t:
            return np.nan
        n = name_key(t); hk, ak = keys[r.game_id]
        return 1 if (n in hk and n not in ak) else (-1 if (n in ak and n not in hk) else np.nan)
    d['side'] = [side_of(r) for r in d.itertuples()]
    d['event'] = d.event_ticker
    d['dataset'] = np.where(d.tier == 'historical', 'HIST', np.where(d.date >= BARRED_FROM, 'BARRED', 'LIVE'))
    return d[['dataset', 'ticker', 'event', 'mkt', 'game_id', 'strike', 'side', 'ya', 'yb', 'na', 'outcome', 'date']]


def enrich(d, g, f, cuts):
    d = d.copy()
    d['side'] = d.side.fillna(0)
    gi = g.drop_duplicates('game_id').set_index('game_id')
    d['neutral'] = gi.neutral.reindex(d.game_id).values.astype(bool)
    ff = f.reindex(d.game_id)
    for c in ('rest_h', 'rest_a', 'def_h', 'def_a', 'pace_pair', 'def_pair'):
        d[c] = ff[c].values
    # as-of side-team vs opponent
    sd = d.side
    d['rest_team'] = np.where(sd == 1, d.rest_h, np.where(sd == -1, d.rest_a, np.nan))
    d['rest_opp'] = np.where(sd == 1, d.rest_a, np.where(sd == -1, d.rest_h, np.nan))
    d['rest_gap'] = d.rest_team - d.rest_opp
    d['rest_min'] = np.fmin(d.rest_h, d.rest_a)
    d['opp_def'] = np.where(sd == 1, d.def_a, np.where(sd == -1, d.def_h, np.nan))  # opp points allowed per game
    d['ya'] = pd.to_numeric(d.ya, errors='coerce'); d['na'] = pd.to_numeric(d.na, errors='coerce')
    # blowout-risk proxy: favourite's pre-tip moneyline mid probability in the same game
    gm = d[d.mkt == 'GAME'].copy()
    gm['mid'] = (gm.ya + gm.yb) / 2
    fav = gm.groupby('game_id').mid.max()
    d['fav_p'] = d.game_id.map(fav)
    gmx = gm.set_index('ticker')
    # is this leg's team the favourite (GAME/SPREAD)
    gtm = gm.groupby(['game_id', 'side']).mid.max()
    d['team_mid'] = [gtm.get((gid, s), np.nan) if s != 0 else np.nan for gid, s in zip(d.game_id, d.side)]
    d['is_fav'] = d.team_mid >= 0.5
    # ladder structure: group = event, market, side
    grp = d.groupby(['dataset', 'event', 'mkt', 'side'], sort=False)
    d['_dist'] = (d.ya - 0.5).abs()
    # coin-flip source: rung closest to 0.5 within [0.45, 0.55]
    idx = d[(d.ya >= 0.45) & (d.ya <= 0.55) & d.strike.notna()].groupby(['dataset', 'event', 'mkt', 'side'])._dist.idxmin()
    d['flip_src'] = False; d.loc[idx.values, 'flip_src'] = True
    d['flip_tgt'] = False
    for key, sub in d[d.strike.notna()].groupby(['dataset', 'event', 'mkt', 'side'], sort=False):
        s = sub.sort_values('strike')
        src = s[s.flip_src]
        if len(src) != 1:
            continue
        hi = s[s.strike > src.strike.iloc[0]]
        if len(hi):
            d.loc[hi.index[0], 'flip_tgt'] = True
    # safest floor rung per ladder: highest ya in [0.75, 0.90]
    ok = d[(d.ya >= 0.75) & (d.ya <= 0.90) & d.strike.notna()]
    idx2 = ok.groupby(['dataset', 'event', 'mkt', 'side']).ya.idxmax()
    d['floor_rung'] = False; d.loc[idx2.values, 'floor_rung'] = True
    # buckets
    lo, hi_ = cuts['pace']; d['pace_b'] = np.where(d.pace_pair.isna(), '', np.where(d.pace_pair >= hi_, 'high', np.where(d.pace_pair <= lo, 'low', 'mid')))
    lo, hi_ = cuts['def']; d['def_b'] = np.where(d.def_pair.isna(), '', np.where(d.def_pair >= hi_, 'weak_def', np.where(d.def_pair <= lo, 'strong_def', 'mid')))
    lo, hi_ = cuts['oppdef']
    d['oppdef_b'] = np.where(d.opp_def.isna(), '', np.where(d.opp_def >= hi_, 'opp_weak_def', np.where(d.opp_def <= lo, 'opp_strong_def', 'mid')))
    d['blow_b'] = np.where(d.fav_p.isna(), '', np.where(d.fav_p >= 0.85, 'blowout_risk_hi', 'blowout_risk_lo'))
    return d


# ---------------------------------------------------------------- cell grid
def cells():
    C = []  # (name, family, markets, side(YES/NO), filter fn on df)
    def add(name, fam, mkts, side, fn, need_team=False):
        C.append(dict(name=name, family=fam, mkts=mkts, side=side, fn=fn, need_team=need_team))
    team_m = ['GAME', 'SPREAD', 'TEAMTOTAL', '1H', '1HSPREAD']
    for m in MARKETS:
        fam = {'GAME': 'moneyline', 'SPREAD': 'alt_spread', 'TOTAL': 'game_total', 'TEAMTOTAL': 'team_total',
               '1H': 'first_half', '1HSPREAD': 'first_half', '1HTOTAL': 'first_half'}[m]
        for s in ('YES', 'NO'):
            add(f'base|{m}|{s}', fam, [m], s, lambda d: d.index == d.index)
    for m in ('SPREAD', 'TOTAL', 'TEAMTOTAL', '1HSPREAD', '1HTOTAL'):
        add(f'NO_high_alt|{m}|yesask 0.15-0.35', 'no_high_alt', [m], 'NO', lambda d: (d.ya >= 0.15) & (d.ya <= 0.35) & d.strike.notna())
        add(f'NO_high_alt|{m}|yesask<0.15', 'no_high_alt', [m], 'NO', lambda d: (d.ya < 0.15) & d.strike.notna())
        add(f'flip_NO_next_higher_rung|{m}', 'flip_coinflip', [m], 'NO', lambda d: d.flip_tgt)
        add(f'flip_control_YES_coinflip_rung|{m}', 'flip_coinflip', [m], 'YES', lambda d: d.flip_src)
    for m in MARKETS:
        for s, col in (('YES', 'ya'), ('NO', 'na')):
            add(f'floor_{col}_0.75-0.90|{m}|{s}', 'low_floor', [m], s, lambda d, col=col: (d[col] >= 0.75) & (d[col] <= 0.90))
            add(f'floor_{col}_>=0.90|{m}|{s}', 'low_floor', [m], s, lambda d, col=col: d[col] > 0.90)
    for s, col in (('YES', 'ya'), ('NO', 'na')):
        add(f'floor_{col}_0.75-0.90|ALL|{s}', 'low_floor', MARKETS, s, lambda d, col=col: (d[col] >= 0.75) & (d[col] <= 0.90))
        add(f'floor_{col}_>=0.90|ALL|{s}', 'low_floor', MARKETS, s, lambda d, col=col: d[col] > 0.90)
    add('mix|ALL|floor>=0.75 either side (YES+NO pooled)', 'yes_no_mix', MARKETS, 'MIX', lambda d: True)
    add('mix|ALL|floor>=0.90 either side (YES+NO pooled)', 'yes_no_mix', MARKETS, 'MIX90', lambda d: True)
    for m in ('TOTAL', 'SPREAD', 'TEAMTOTAL', '1HTOTAL'):
        add(f'best_threshold_analog|{m}|YES safest rung ya 0.75-0.90 per ladder', 'best_threshold', [m], 'YES', lambda d: d.floor_rung)
    for m in ('GAME', 'SPREAD', 'TOTAL', 'TEAMTOTAL', '1HTOTAL'):
        for s in ('YES', 'NO'):
            for b in ('blowout_risk_hi', 'blowout_risk_lo'):
                add(f'blowout|{m}|{s}|{b}', 'blowout_risk', [m], s, lambda d, b=b: d.blow_b == b)
    for m in ('TOTAL', 'TEAMTOTAL', '1HTOTAL'):
        for s in ('YES', 'NO'):
            for b in ('high', 'low'):
                add(f'pace|{m}|{s}|pair_pace_{b}_tercile', 'pace', [m], s, lambda d, b=b: d.pace_b == b)
    for m in ('GAME', 'SPREAD', 'TEAMTOTAL', '1HSPREAD'):
        for s in ('YES', 'NO'):
            for h, v in (('home', 1), ('away', -1)):
                add(f'home_away|{m}|{s}|{h}', 'home_away', [m], s, lambda d, v=v: (d.side == v) & (~d.neutral))
    for m in ('GAME', 'SPREAD'):
        for s in ('YES', 'NO'):
            add(f'rest|{m}|{s}|team_rest_edge>=+2d', 'rest', [m], s, lambda d: d.rest_gap >= 2)
            add(f'rest|{m}|{s}|team_rest_edge<=-2d', 'rest', [m], s, lambda d: d.rest_gap <= -2)
    for m in ('TOTAL', 'TEAMTOTAL'):
        for s in ('YES', 'NO'):
            add(f'rest|{m}|{s}|min_rest<=2d', 'rest', [m], s, lambda d: d.rest_min <= 2)
            add(f'rest|{m}|{s}|min_rest>=4d', 'rest', [m], s, lambda d: d.rest_min >= 4)
    for m in ('SPREAD', 'TEAMTOTAL'):
        for s in ('YES', 'NO'):
            for b in ('opp_weak_def', 'opp_strong_def'):
                add(f'opp_defense|{m}|{s}|{b}', 'opp_defense', [m], s, lambda d, b=b: d.oppdef_b == b)
    for s in ('YES', 'NO'):
        for b in ('weak_def', 'strong_def'):
            add(f'opp_defense|TOTAL|{s}|combined_{b}', 'opp_defense', ['TOTAL'], s, lambda d, b=b: d.def_b == b)
    return C


NOT_AVAILABLE = [
    ('best_threshold_per_player', 'no player-prop Kalshi NCAAB markets are listed/captured; team-level analog scored above'),
    ('by_minutes_role', 'needs player-level Kalshi legs; data/cbb/participation.parquet has minutes but no NCAAB player market exists to price'),
    ('second_half_lines', 'Kalshi lists no 2H series (capture covers KXNCAAMB 1H, 1HSPREAD, 1HTOTAL only)'),
    ('YES/NO mix as parlay', 'no ticket/payout structure for NCAAB here; pooled single-leg mix scored instead (not a combo return)'),
]


# ---------------------------------------------------------------- scoring
def score_leg(d, side):
    if side in ('MIX', 'MIX90'):
        thr = 0.75 if side == 'MIX' else 0.90
        yes = d[(d.ya >= thr) & (d.ya <= 0.99)].assign(a=lambda x: x.ya, y=lambda x: x.outcome, bought='YES')
        no = d[(d.na >= thr) & (d.na <= 0.99)].assign(a=lambda x: x.na, y=lambda x: 1 - x.outcome, bought='NO')
        if side == 'MIX90':
            pass
        e = pd.concat([yes, no])
    elif side == 'YES':
        e = d[(d.ya >= 0.01) & (d.ya <= 0.99)].assign(a=lambda x: x.ya, y=lambda x: x.outcome)
    else:
        e = d[(d.na >= 0.01) & (d.na <= 0.99)].assign(a=lambda x: x.na, y=lambda x: 1 - x.outcome)
    e = e.copy()
    e['r'] = (e.y - e.a - FEE * e.a * (1 - e.a)) * 100
    return e


def boot(e, rng):
    gs = e.groupby('game_id').agg(S=('r', 'sum'), N=('r', 'size'))
    S = gs.S.values; N = gs.N.values.astype(float); G = len(S)
    if G < 2:
        return (np.nan, np.nan, np.nan)
    idx = rng.integers(0, G, (B, G))
    m = S[idx].sum(1) / N[idx].sum(1)
    lo, hi = np.percentile(m, [5, 95])
    p = 2 * min((m <= 0).mean(), (m >= 0).mean()); p = max(p, 1 / (B + 1))
    from math import erfc, sqrt
    se = m.std(ddof=1)
    pn = erfc(abs(m.mean()) / se / sqrt(2)) if se > 0 else np.nan   # normal-approx p from the bootstrap SE (finer resolution)
    return lo, hi, pn


def run_cell(c, d, ds, split_date, rng):
    base = d[(d.dataset == ds) & d.mkt.isin(c['mkts'])]
    out = dict(cell=c['name'], family=c['family'], dataset=ds, side=c['side'])
    if len(base) == 0:
        return dict(out, n=0, label='NO DATA (series/market not in this dataset)')
    sel = base[c['fn'](base)] if c['side'] not in ('MIX', 'MIX90') else base
    miss_bid = int(sel.na.isna().sum()) if c['side'] in ('NO', 'MIX', 'MIX90') else 0
    e = score_leg(sel, c['side'])
    if len(e) == 0:
        return dict(out, n=0, n_missing_bid=miss_bid, label='NO DATA (empty after filters)' if miss_bid == 0 else 'UNSCORED (missing real NO bid)')
    lo, hi, p = boot(e, rng)
    early = e[e.date < split_date]; late = e[e.date >= split_date]
    out.update(n=len(e), n_games=int(e.game_id.nunique()), n_days=int(e.date.nunique()),
               hit=float(e.y.mean()), mean_ask=float(e.a.mean()), r=float(e.r.mean()), ci_lo=lo, ci_hi=hi, p=p,
               r_early=float(early.r.mean()) if len(early) else np.nan, n_early=len(early),
               r_late=float(late.r.mean()) if len(late) else np.nan, n_late=len(late), n_missing_bid=miss_bid)
    return out


def label_rows(R):
    R = R.copy()
    sc = R[(R.n.fillna(0) > 0) & R.p.notna()]
    m = len(sc)
    R['p_bonf'] = np.nan; R['q_bh'] = np.nan
    pv = sc.p.values
    order = np.argsort(pv); ranks = np.empty(m); ranks[order] = np.arange(1, m + 1)
    q = pv * m / ranks
    qs = np.minimum.accumulate(q[order][::-1])[::-1]; q2 = np.empty(m); q2[order] = np.minimum(qs, 1)
    R.loc[sc.index, 'p_bonf'] = np.minimum(pv * m, 1); R.loc[sc.index, 'q_bh'] = q2
    labs = []
    for r in R.itertuples():
        if r.n == 0 or pd.isna(r.n):
            labs.append(r.label); continue
        if r.n_days < 14:
            labs.append('TOO SHORT (n_days<14; cannot promote)'); continue
        if pd.isna(r.p):
            labs.append('NULL (single game, no CI)'); continue
        thin = ' [thin: n_games<100]' if r.n_games < 100 else ''
        if r.ci_hi < 0: labs.append('NEGATIVE (CI<0)' + thin)
        elif r.ci_lo > 0:
            labs.append(('POSITIVE-CANDIDATE, survives BH q<0.10' if r.q_bh < 0.10 else 'POSITIVE-CANDIDATE but FAILS multiple-comparison (BH q>=0.10)') + thin + ' - promotion rule not applied')
        else: labs.append('NULL (CI includes 0)' + thin)
    R['label'] = labs
    return R, m


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--refresh', action='store_true')
    a = ap.parse_args()
    if a.refresh:
        for s in ('build_event_map.py', 'settle.py'):
            subprocess.run([sys.executable, str(CAP / s)], check=True, stdout=subprocess.DEVNULL)
    g = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
    f = team_features(g)
    cuts = dict(pace=tertile_cuts(f, 'pace_pair'), **{'def': tertile_cuts(f, 'def_pair')}, oppdef=tertile_cuts(f, 'def_h'))
    legs = pd.concat([load_fwd(g), load_candles(g)], ignore_index=True)
    legs = enrich(legs, g, f, cuts).reset_index(drop=True)
    rng = np.random.default_rng(0)
    C = cells()
    rows = []
    for ds in ('FWD', 'LIVE', 'BARRED', 'HIST'):
        dd = legs[legs.dataset == ds]
        split = sorted(dd.date.unique())[len(dd.date.unique()) // 2] if len(dd) else None
        for c in C:
            rows.append(run_cell(c, legs, ds, split, rng) if len(dd) else dict(cell=c['name'], family=c['family'], dataset=ds, side=c['side'], n=0, label='NO DATA'))
    R = pd.DataFrame(rows)
    R['n'] = R.n.fillna(0)
    R, m = label_rows(R)
    R.to_csv(OUT / 'cells.csv', index=False)
    meta = dict(cells_tried=len(R), cells_with_data=int((R.n > 0).sum()), bh_family=int(m), datasets={ds: dict(legs=int((legs.dataset == ds).sum()),
                games=int(legs[legs.dataset == ds].game_id.nunique()), n_days=int(legs[legs.dataset == ds].date.nunique()),
                date_min=str(legs[legs.dataset == ds].date.min()), date_max=str(legs[legs.dataset == ds].date.max())) for ds in ('FWD', 'LIVE', 'BARRED', 'HIST')},
                tertile_cuts={k: [float(x) for x in v] for k, v in cuts.items()}, generated=pd.Timestamp.now(tz='America/Los_Angeles').isoformat(),
                missing_no_bid_legs=int(legs.na.isna().sum()))
    (OUT / 'cells.json').write_text(json.dumps(dict(meta=meta, cells=json.loads(R.to_json(orient='records'))), indent=1))
    write_md(R, meta, m)
    print(json.dumps(meta, indent=1))


def fmt(r):
    if r.n == 0:
        return f'| {r.cell} | {r.dataset} | 0 | - | - | - | - | - | - | {r.label} |'
    ci = f'[{r.ci_lo:+.1f}, {r.ci_hi:+.1f}]' if pd.notna(r.ci_lo) else 'n/a'
    return (f'| {r.cell} | {r.dataset} | {int(r.n)} | {int(r.n_games)} | {int(r.n_days)} | {r.hit*100:.1f}% vs {r.mean_ask*100:.1f}% | '
            f'{r.r:+.2f} | {ci} | {r.r_early:+.1f} ({int(r.n_early)}) / {r.r_late:+.1f} ({int(r.n_late)}) | {r.label} |')


def write_md(R, meta, m):
    L = ['# NCAAB leg-selection grid RESULTS', '',
         f'Generated {meta["generated"]} (PT). Script: `research/ncaab/leg_grid/ncaab_leg_grid.py --refresh`. Paper only. No cell is promoted here.', '',
         f'**Cells tried: {meta["cells_tried"]} (cell x dataset); {meta["cells_with_data"]} had n>0; {meta["bh_family"]} of them have a bootstrap p and form the multiple-comparison family.** '
         f'Bonferroni threshold p<{0.05/max(m,1):.5f}; Benjamini-Hochberg q<0.10 used for the label. Expect ~{0.05*m:.0f} false "significant" cells at 5% by chance alone.', '',
         'Strategy Lab files `research/strategy_lab/leg_selection_grid.py` and `LEG_SELECTION_LEADERBOARD.md` did NOT exist when this was written; '
         'cell definitions and the n_days>=14 / TOO SHORT rule follow the relayed request and EXPERIMENT_LOG IDEA-56, the promotion rule was NOT applied (report only).', '',
         '## Datasets', '', '| dataset | legs | games | n_days | dates (PT) | note |', '|---|---|---|---|---|---|']
    notes = {'FWD': 'own capture, last quote before tip, real yes ask and no ask (no_ask = 1 - yes_bid on every row)',
             'LIVE': 'candles tier=live horizon=last, Nov 1-27; GAME/SPREAD/TOTAL only; NO ask = 1 - yes_bid',
             'BARRED': 'Nov 28+ from the same file; barred from the main score, shown separately',
             'HIST': '2025-26 retrospective candles; supplementary, not forward evidence'}
    for k, v in meta['datasets'].items():
        L.append(f'| {k} | {v["legs"]} | {v["games"]} | {v["n_days"]} | {v["date_min"]}..{v["date_max"]} | {notes[k]} |')
    L += ['', '## Headline counts (label by dataset, cells with data)', '', '| dataset | cells with data | TOO SHORT | NEGATIVE | NULL | POSITIVE-CANDIDATE | BH q<0.10 | Bonferroni p<0.05 |', '|---|---|---|---|---|---|---|---|']
    for ds in ('FWD', 'LIVE', 'BARRED', 'HIST'):
        x = R[(R.dataset == ds) & (R.n > 0)]
        k = x.label.str.split(' ').str[0]
        L.append(f'| {ds} | {len(x)} | {(k=="TOO").sum()} | {(k=="NEGATIVE").sum()} | {(k=="NULL").sum()} | {(k=="POSITIVE-CANDIDATE").sum()} | {(x.q_bh<0.10).sum()} | {(x.p_bonf<0.05).sum()} |')
    L += ['', 'Caveats: GAME legs come in mirror pairs (both teams of one game), SPREAD/TOTAL ladders put many correlated rungs in one game, so n legs overstates information; CIs cluster on game_id. '
          'FWD (our capture) is 2 Pacific dates, so every FWD cell is TOO SHORT. LIVE/HIST carry candle quotes (last candle before tip), not our own capture. '
          'pace/def features need >=4 prior finals per team, so those cells skew to later dates (early/late split is lopsided there). Everything is paper only.', '',
          '## NOT AVAILABLE for NCAAB', ''] + [f'- **{a}**: {b}' for a, b in NOT_AVAILABLE]
    L += ['', f'Missing real NO bid legs: {meta["missing_no_bid_legs"]} (any NO/mix cell drops them and reports n_missing_bid in cells.csv; nothing is approximated). '
              'Legs with yes ask or no ask outside 0.01-0.99 are not scorable for that side and are excluded.', '',
          'Columns: cell | dataset | n legs | n games | n_days | hit vs mean ask | fee-adj r (cents per $1 contract = $ per 100 contracts) | 90% game-clustered CI | early / late r (n) split at dataset median date | label', '']
    hdr = '| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |\n|---|---|---|---|---|---|---|---|---|---|'
    for fam in R.family.unique():
        L += [f'## {fam}', '', hdr]
        for r in R[R.family == fam].itertuples():
            if r.n > 0 or r.dataset == 'FWD':
                L.append(fmt(r))
        L.append('')
    (OUT / 'RESULTS.md').write_text('\n'.join(L))


if __name__ == '__main__':
    main()
