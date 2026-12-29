#!/usr/bin/env python3
"""Exp 307 - CoS-051: favored-team positive alt-spread cushions (NHL fav +1.5, NBA, NFL, NCAAB)
plus a daily $1 rollover baseline on real Kalshi asks, and a physicality data-availability audit.

Read-only. SQLite is opened ONLY as data/odds_hist.db?mode=ro (inventory). Paper only.
Outputs: research/strategy_lab/exp307_cos051_fav_alt_spread_cushions.json (+ _cells.csv)
"""
import json, math, os, glob, re, sqlite3, collections
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting'
OUT = os.path.join(ROOT, 'research/strategy_lab')
RNG = np.random.default_rng(307)
B = 2000
RES = {'exp': 307, 'title': 'CoS-051 favored-team positive alt-spread cushions', 'limits': 'read-only; odds_hist.db mode=ro only'}


def fee(p):
    """Kalshi taker fee per contract in dollars, rounded up to the cent (per-contract convention used across freebuff studies)."""
    return math.ceil(round(0.07 * p * (1 - p) * 100, 9)) / 100.0


def clustered_ci(vals, clusters, B=B, alpha=0.05):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return [None, None, None]
    df = pd.DataFrame({'v': vals, 'c': np.asarray(clusters)})
    g = df.groupby('c').v.agg(['sum', 'count'])
    s = g['sum'].values; n = g['count'].values; k = len(s)
    if k < 2:
        return [float(vals.mean()), None, None]
    idx = RNG.integers(0, k, size=(B, k))
    bs = s[idx].sum(1) / n[idx].sum(1)
    return [float(vals.mean()), float(np.quantile(bs, alpha / 2)), float(np.quantile(bs, 1 - alpha / 2))]


def boot_p(vals, clusters, B=B):
    """two-sided cluster bootstrap p-value for mean != 0"""
    vals = np.asarray(vals, float)
    df = pd.DataFrame({'v': vals, 'c': np.asarray(clusters)})
    g = df.groupby('c').v.agg(['sum', 'count'])
    s = g['sum'].values; n = g['count'].values; k = len(s)
    if k < 2 or len(vals) == 0:
        return None
    idx = RNG.integers(0, k, size=(B, k))
    bs = s[idx].sum(1) / n[idx].sum(1)
    m = vals.mean()
    centered = bs - m
    p = (np.sum(np.abs(centered) >= abs(m)) + 1) / (B + 1)
    return float(p)


def bh(pvals):
    p = np.asarray([1.0 if x is None else x for x in pvals]); m = len(p)
    order = np.argsort(p); q = np.empty(m); prev = 1.0
    for rank, i in enumerate(order[::-1]):
        r = m - rank
        prev = min(prev, p[i] * m / r); q[i] = prev
    return q.tolist()


def holm(pvals):
    p = np.asarray([1.0 if x is None else x for x in pvals]); m = len(p)
    order = np.argsort(p); adj = np.empty(m); run = 0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * p[i]); adj[i] = min(1.0, run)
    return adj.tolist()


# ---------------------------------------------------------------- inventory: odds_hist.db (mode=ro)
con = sqlite3.connect('file:%s/data/odds_hist.db?mode=ro' % ROOT, uri=True)
inv = [dict(sport=a, market=b, rows=c, events=d, dmin=e, dmax=f) for a, b, c, d, e, f in
       con.execute('select sport, market, count(*), count(distinct event_id), min(commence_time), max(commence_time) from prop_lines group by sport, market')]
tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
con.close()
RES['odds_hist_inventory'] = dict(tables=tables, markets=inv,
    note='odds_hist.db holds ONLY player-prop lines (NBA pts/reb/ast/threes, NHL points/SOG, NFL rec/recyds/rushyds). No spreads, moneylines, alt-spreads, puck lines, NCAAB.')

cells = []  # rows for multiplicity


def summarize_hit(d, hitcol, label, sport, season, priced=False):
    n = len(d)
    out = dict(sport=sport, season=str(season), cell=label, n=int(n), n_games=int(d['gid'].nunique()) if n else 0,
               n_days=int(d['date'].nunique()) if n else 0,
               date_min=str(d['date'].min()) if n else None, date_max=str(d['date'].max()) if n else None)
    if n == 0:
        return out
    h = d[hitcol].astype(float)
    m, lo, hi = clustered_ci(h.values, d['date'].values)
    out.update(hit=round(float(h.mean()), 4), hit_date_ci95=[None if lo is None else round(lo, 4), None if hi is None else round(hi, 4)])
    if 'pfav' in d:
        out['mean_pfav'] = round(float(d['pfav'].mean()), 4)
    if priced:
        a = d['ask'].astype(float)
        diff = (h - a).values
        m, lo, hi = clustered_ci(diff, d['date'].values)
        f = np.array([fee(x) for x in a])
        pnl = h.values - a.values - f
        roi = pnl / (a.values + f)
        rm, rlo, rhi = clustered_ci(roi, d['date'].values)
        _, glo, ghi = clustered_ci(diff, d['gid'].values)
        out.update(mean_ask=round(float(a.mean()), 4), hit_minus_ask=round(float(diff.mean()), 4),
                   hit_minus_ask_date_ci95=[None if lo is None else round(lo, 4), None if hi is None else round(hi, 4)],
                   hit_minus_ask_game_ci95=[None if glo is None else round(glo, 4), None if ghi is None else round(ghi, 4)],
                   mean_fee=round(float(f.mean()), 4),
                   roi_fee_adj=round(float(roi.mean()), 4), roi_date_ci95=[None if rlo is None else round(rlo, 4), None if rhi is None else round(rhi, 4)],
                   p_boot_hit_minus_ask=boot_p(diff, d['date'].values))
    out['too_short'] = out['n_days'] < 14
    return out


# ---------------------------------------------------------------- NHL historical (book closing ML + puck line), 2023-24..2026-27 Oct 20
g = pd.read_pickle(os.path.join(ROOT, 'research/nhl_factors/games_analysis.pkl'))
g = g.dropna(subset=['close_p_ml']).copy()
g['gid'] = g['gid'].astype(str)
g['home_fav'] = g.close_p_ml > 0.5
g['pfav'] = np.maximum(g.close_p_ml, 1 - g.close_p_ml)
g['mfav'] = np.where(g.home_fav, g.margin, -g.margin)
g['fav_ml_win'] = (g.mfav > 0).astype(int)
g['fav_p15'] = (g.mfav > -1.5).astype(int)
g['fav_p25'] = (g.mfav > -2.5).astype(int)
g['dog_p15'] = (g.mfav < 1.5).astype(int)
g['fav_m15'] = (g.mfav > 1.5).astype(int)
# offered (vig-included) implied probs
g['fav_ml_imp'] = np.where(g.home_fav, 1 / g.close_d_ml_h, 1 / g.close_d_ml_a)
plfav_is_mlfav = (g.close_pl_fav_home.astype(float) == g.home_fav.astype(float))
g['dog_p15_imp'] = np.where(plfav_is_mlfav, 1 / g.close_d_pl_dog, 1 / g.close_d_pl_fav)  # ML-underdog +1.5 offered implied
g['season_lbl'] = g.season.map({2023: '2023-24', 2024: '2024-25', 2025: '2025-26', 2026: '2026-27'})
nhl_hist = []
tiers = [(0.50, 0.55), (0.55, 0.60), (0.60, 0.65), (0.65, 0.70), (0.70, 0.80), (0.80, 1.01), (0.65, 1.01)]
for season, ds in list(g.groupby('season_lbl')) + [('ALL', g)]:
    for lo_, hi_ in tiers:
        d = ds[(ds.pfav >= lo_) & (ds.pfav < hi_)]
        for hc, lab in [('fav_ml_win', 'fav_ML'), ('fav_p15', 'fav_+1.5'), ('fav_p25', 'fav_+2.5'), ('dog_p15', 'dog_+1.5(standard PL)')]:
            r = summarize_hit(d, hc, '%s|pfav[%.2f,%.2f)' % (lab, lo_, hi_), 'NHL', season)
            if hc == 'fav_ml_win' and len(d):
                r['mean_fav_ml_offered_implied'] = round(float(d.fav_ml_imp.mean()), 4)
            if hc == 'dog_p15' and len(d):
                dd = d.dropna(subset=['dog_p15_imp'])
                r['mean_dog_p15_offered_implied'] = round(float(dd.dog_p15_imp.mean()), 4) if len(dd) else None
            if hc == 'fav_ml_win' and len(d):
                r['share_fav_lost_by_1'] = round(float(((d.mfav < 0) & (d.mfav > -1.5)).mean()), 4)
                r['share_fav_lost_by_2plus'] = round(float((d.mfav <= -2).mean()), 4)
            nhl_hist.append(r)
RES['nhl_hist_book'] = dict(source='research/nhl_factors/games_analysis.pkl (closing no-vig ML close_p_ml, closing puck line decimals, final margin incl. OT/SO)',
                            n_games=int(len(g)), date_min=str(g.date.min()), date_max=str(g.date.max()),
                            price_note='Books quote only the standard puck line (fav -1.5 / dog +1.5). The reverse line (ML favorite +1.5) has NO historical price in our data, so historical NHL fav+1.5 is hit-rate only; break-even ask computed from hit rate.',
                            cells=nhl_hist)

# ---------------------------------------------------------------- NHL 2026-27 outcomes from NHL public schedule files saved by NHL specialist (scores only)
rows = []
for fp in sorted(glob.glob(os.path.join(ROOT, 'research/nhl/cos050_cos051_2026-12-22/sched/*.json'))):
    s = json.load(open(fp))
    for w in s.get('gameWeek', []):
        for gm in w['games']:
            if gm.get('gameType') != 2 or gm.get('gameState') not in ('OFF', 'FINAL'):
                continue
            rows.append(dict(gid=str(gm['id']), date=w['date'], start=gm['startTimeUTC'], away=gm['awayTeam']['abbrev'], home=gm['homeTeam']['abbrev'],
                             ascore=gm['awayTeam'].get('score'), hscore=gm['homeTeam'].get('score')))
sch = pd.DataFrame(rows).drop_duplicates('gid')
sch = sch.dropna(subset=['ascore', 'hscore'])
sch['start'] = pd.to_datetime(sch.start, utc=True)
# Kalshi settled results: KXNHLGAME winner, KXNHLSPREAD team wins by over k
kg = json.load(open(os.path.join(ROOT, 'research/nhl/cos050_cos051_2026-12-22/all_KXNHLGAME.json')))
ks = json.load(open(os.path.join(ROOT, 'research/nhl/cos050_cos051_2026-12-22/all_KXNHLSPREAD.json')))
MON = {m: i + 1 for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'])}


def parse_ev(ev):
    m = re.match(r'^[A-Z]+-(\d\d)([A-Z]{3})(\d\d)([A-Z]+)$', ev)
    if not m:
        return None
    return pd.Timestamp(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3))), m.group(4)


win = {}
for m in kg:
    if m.get('result') not in ('yes', 'no'):
        continue
    ev = m['event_ticker']; t = m['ticker'].split('-')[-1]
    p = parse_ev(ev)
    if p is None:
        continue
    win.setdefault(ev, dict(date=p[0], teams=p[1], winner=None))
    if m['result'] == 'yes':
        win[ev]['winner'] = t
sp_rows = []
for m in ks:
    if m.get('result') not in ('yes', 'no'):
        continue
    ev = m['event_ticker']; suf = m['ticker'].split('-')[-1]
    p = parse_ev(ev)
    mm = re.match(r'^([A-Z]+)(\d+)$', suf)
    if p is None or not mm:
        continue
    sp_rows.append(dict(ev=ev, date=p[0], team=mm.group(1), k=float(m['floor_strike']), yes=(m['result'] == 'yes'), vol=float(m.get('volume_fp') or 0)))
sp = pd.DataFrame(sp_rows)
# structure facts
struct = dict(spread_events=int(sp.ev.nunique()), spread_markets=int(len(sp)),
              strikes=sorted(sp.k.unique().tolist()),
              events_with_both_teams_1p5=None, game_events=len(win),
              spread_date_min=str(sp.date.min().date()), spread_date_max=str(sp.date.max().date()))
b15 = sp[sp.k == 1.5].groupby('ev').team.nunique()
struct['events_with_both_teams_1p5'] = int((b15 == 2).sum()); struct['events_with_1p5'] = int(len(b15))
struct['note'] = ('KXNHLSPREAD lists "TEAM wins by over k.5" for BOTH teams at 1.5 in nearly every event. '
                  'Favorite +1.5 == NO on the UNDERDOG\'s "wins by over 1.5" market. There is no separate "+1.5" contract.')
# map events to schedule games by date (ET) and team abbrevs
alias = {'NJ': 'NJD', 'SJ': 'SJS', 'LA': 'LAK', 'TB': 'TBL', 'WAS': 'WSH'}
sch['et_date'] = sch.start.dt.tz_convert('America/New_York').dt.date
key = {}
for r in sch.itertuples():
    key[(r.et_date, frozenset([r.home, r.away]))] = r
    key[(r.date if isinstance(r.date, str) else str(r.date), frozenset([r.home, r.away]))] = r


def split_teams(teams, date):
    cands = []
    for i in range(2, len(teams) - 1):
        a, h = teams[:i], teams[i:]
        a2, h2 = alias.get(a, a), alias.get(h, h)
        for dd in [date.date(), (date - pd.Timedelta(days=1)).date()]:
            for dkey in [dd, str(dd)]:
                if (dkey, frozenset([a2, h2])) in key:
                    cands.append((a2, h2, key[(dkey, frozenset([a2, h2]))]))
    return cands[0] if cands else None


# pregame Kalshi ML price from public trade tape (last trade >= 5 min before scheduled start), per team
tr = pd.read_parquet(os.path.join(ROOT, 'research/freebuff_runs/ess001_trades.parquet'))
tr = tr[tr.series == 'KXNHLGAME'].copy()
tr['ts'] = pd.to_datetime(tr.trade_ts, utc=True, format='ISO8601')
tr['yes_px'] = np.where(tr.side == 'yes', tr.p_taker, 1 - tr.p_taker)
tr['team'] = tr.ticker.str.split('-').str[-1]
tr['ev'] = tr.gid.str.replace('KXNHLGAME', 'KXNHLSPREAD', regex=False)

nhl_k = []
unmapped = 0
for ev, grp in sp.groupby('ev'):
    w = win.get(ev.replace('KXNHLSPREAD', 'KXNHLGAME'))
    if w is None or w['winner'] is None:
        continue
    mt = split_teams(w['teams'], w['date'])
    if mt is None:
        unmapped += 1; continue
    a, h, srow = mt
    winner = alias.get(w['winner'], w['winner'])
    # pregame prices per team
    tt = tr[tr.ev == ev]
    px = {}
    for team, dteam in tt.groupby('team'):
        pre = dteam[dteam.ts <= srow.start - pd.Timedelta(minutes=5)]
        if len(pre):
            px[alias.get(team, team)] = float(pre.sort_values('ts').yes_px.iloc[-1])
    if len(px) < 2:
        continue
    teams = list(px)
    fav = max(teams, key=lambda t_: px[t_])
    dog = [t_ for t_ in teams if t_ != fav][0]
    pf = px[fav] / (px[fav] + px[dog])
    fav_margin = (srow.hscore - srow.ascore) if fav == h else (srow.ascore - srow.hscore)
    fav_won = (winner == fav)
    # fav +1.5 outcome from schedule margin (final incl OT/SO; a 1-goal margin either way)
    rec = dict(gid=ev, date=str(w['date'].date()), fav=fav, dog=dog, pfav=pf, fav_px=px[fav], fav_ml_win=int(fav_won),
               fav_p15=int(fav_margin > -1.5), fav_p25=int(fav_margin > -2.5), fav_margin=fav_margin)
    for k in (1.5, 2.5):
        dgm = grp[(grp.team.map(lambda t_: alias.get(t_, t_))) == dog]
        dgm = dgm[dgm.k == k]
        if len(dgm):
            rec['dog_won_by_over_%s' % k] = int(dgm.yes.iloc[0])
    nhl_k.append(rec)
nk = pd.DataFrame(nhl_k)
RES['kalshi_nhl_structure'] = struct
if len(nk):
    # consistency: fav+1.5 should equal NOT(dog won by over 1.5)
    cons = nk.dropna(subset=['dog_won_by_over_1.5'])
    agree = float((cons.fav_p15 == (1 - cons['dog_won_by_over_1.5'])).mean()) if len(cons) else None
    out = []
    for lo_, hi_ in tiers:
        d = nk[(nk.pfav >= lo_) & (nk.pfav < hi_)]
        for hc, lab in [('fav_ml_win', 'fav_ML'), ('fav_p15', 'fav_+1.5'), ('fav_p25', 'fav_+2.5')]:
            out.append(summarize_hit(d, hc, '%s|kalshi_prefav[%.2f,%.2f)' % (lab, lo_, hi_), 'NHL_KALSHI', '2026-27'))
    RES['nhl_kalshi_2026_27_outcomes'] = dict(n_games=int(len(nk)), date_min=str(nk.date.min()), date_max=str(nk.date.max()), n_days=int(nk.date.nunique()),
                                              unmapped_events=unmapped, fav_p15_equals_not_dog_minus15_agreement=agree,
                                              fav_price_note='pfav = Kalshi pregame YES trade price of ML favorite, normalized by both teams (last trade >=5 min pre-start, ess001 tape); tape covers only a subset of games',
                                              price_note='No pregame KXNHLSPREAD asks on disk (settled market snapshots carry post-settlement quotes only) -> hit rates only',
                                              cells=out)
else:
    RES['nhl_kalshi_2026_27_outcomes'] = dict(n_games=0, unmapped_events=unmapped)

# ---------------------------------------------------------------- NBA historical: closing spread -> ML prob via walk-forward normal model
nb = pd.read_csv(os.path.join(ROOT, 'research/freebuff_runs/fbq189_games_clean.csv'))
nb['gid'] = nb.gid.astype(str)
nb['exp_home_margin'] = -nb.hs
seasons = ['2023-24', '2024-25', '2025-26']
nb['pfav'] = np.nan; nb['home_fav'] = np.nan
nb_sd = {}
for i, s in enumerate(seasons):
    prior = nb[nb.season.isin(seasons[:i])] if i > 0 else nb[nb.season == s]  # first season: in-sample sd (hit rates only anyway)
    sd = float((prior.margin - prior.exp_home_margin).std())
    nb_sd[s] = dict(sd=round(sd, 3), fitted_on=('in-sample (first season)' if i == 0 else seasons[:i]))
    m = nb.season == s
    from scipy.stats import norm
    ph = norm.cdf(nb.loc[m, 'exp_home_margin'] / sd)
    nb.loc[m, 'home_fav'] = (nb.loc[m, 'exp_home_margin'] > 0).astype(float)
    nb.loc[m, 'pfav'] = np.maximum(ph, 1 - ph)
nb = nb[nb.home_fav.notna()].copy()
nb['mfav'] = np.where(nb.home_fav == 1, nb.margin, -nb.margin)
nb['fav_ml_win'] = (nb.mfav > 0).astype(int)
nba_cush = [2.5, 4.5, 6.5, 8.5, 10.5]
for c in nba_cush:
    nb['fav_p%s' % c] = (nb.mfav > -c).astype(int)
    nb['dog_p%s' % c] = (nb.mfav < c).astype(int)
nba_hist = []
nba_tiers = [(0.50, 0.60), (0.60, 0.65), (0.65, 0.70), (0.70, 0.80), (0.80, 1.01), (0.65, 1.01)]
for season, ds in list(nb.groupby('season')) + [('ALL', nb)]:
    for lo_, hi_ in nba_tiers:
        d = ds[(ds.pfav >= lo_) & (ds.pfav < hi_)]
        nba_hist.append(summarize_hit(d, 'fav_ml_win', 'fav_ML|pfav[%.2f,%.2f)' % (lo_, hi_), 'NBA', season))
        for c in nba_cush:
            nba_hist.append(summarize_hit(d, 'fav_p%s' % c, 'fav_+%s|pfav[%.2f,%.2f)' % (c, lo_, hi_), 'NBA', season))
        for c in [6.5, 10.5]:
            nba_hist.append(summarize_hit(d, 'dog_p%s' % c, 'dog_+%s|pfav[%.2f,%.2f)' % (c, lo_, hi_), 'NBA', season))
RES['nba_hist'] = dict(source='research/freebuff_runs/fbq189_games_clean.csv (closing home spread hs, final margin), 3 seasons',
                       ml_prob_model='P(home win)=Phi(-hs/sd), sd of (margin+hs) fit on PRIOR seasons only (walk-forward); 2023-24 sd in-sample',
                       sd=nb_sd, price_note='No NBA alt-spread prices in read-only data -> hit rates only', n_games=int(len(nb)),
                       date_min=str(nb.date.min()), date_max=str(nb.date.max()), cells=nba_hist)

# ---------------------------------------------------------------- NFL historical: closing moneylines (nflverse public file)
nf = pd.read_csv(os.path.join(ROOT, 'data/raw/nfl_games.csv'))
nf = nf[(nf.season >= 2021) & nf.home_score.notna() & nf.home_moneyline.notna() & nf.away_moneyline.notna() & nf.spread_line.notna() & (nf.home_moneyline != 0) & (nf.away_moneyline != 0)].copy()
nf['gid'] = nf.game_id; nf['date'] = nf.gameday


def imp(ml):
    return np.where(ml < 0, -ml / (-ml + 100), 100 / (ml + 100))


nf['ih'] = imp(nf.home_moneyline.values); nf['ia'] = imp(nf.away_moneyline.values)
nf['ph'] = nf.ih / (nf.ih + nf.ia)
nf['home_fav'] = nf.spread_line > 0
nf.loc[nf.spread_line == 0, 'home_fav'] = nf.loc[nf.spread_line == 0, 'ph'] > 0.5
nf['pfav'] = np.where(nf.home_fav, nf.ph, 1 - nf.ph)
nf['fav_ml_imp'] = np.where(nf.home_fav, nf.ih, nf.ia)
nf['mfav'] = np.where(nf.home_fav, nf.result, -nf.result)
nf['fav_ml_win'] = (nf.mfav > 0).astype(int)
nfl_cush = [2.5, 3.5, 6.5, 7.5, 10.5]
for c in nfl_cush:
    nf['fav_p%s' % c] = (nf.mfav > -c).astype(int)
    nf['dog_p%s' % c] = (nf.mfav < c).astype(int)
nfl_hist = []
nfl_tiers = [(0.50, 0.60), (0.60, 0.65), (0.65, 0.70), (0.70, 0.80), (0.80, 1.01), (0.65, 1.01)]
for season, ds in list(nf.groupby('season')) + [('ALL', nf)]:
    for lo_, hi_ in nfl_tiers:
        d = ds[(ds.pfav >= lo_) & (ds.pfav < hi_)]
        r = summarize_hit(d, 'fav_ml_win', 'fav_ML|pfav[%.2f,%.2f)' % (lo_, hi_), 'NFL', season)
        if len(d):
            r['mean_fav_ml_offered_implied'] = round(float(d.fav_ml_imp.mean()), 4)
        nfl_hist.append(r)
        for c in nfl_cush:
            nfl_hist.append(summarize_hit(d, 'fav_p%s' % c, 'fav_+%s|pfav[%.2f,%.2f)' % (c, lo_, hi_), 'NFL', season))
        for c in [3.5, 7.5]:
            nfl_hist.append(summarize_hit(d, 'dog_p%s' % c, 'dog_+%s|pfav[%.2f,%.2f)' % (c, lo_, hi_), 'NFL', season))
RES['nfl_hist'] = dict(source='data/raw/nfl_games.csv (nflverse; closing moneylines, spread_line, final scores), seasons 2021-2026',
                       price_note='No NFL alt-spread prices in read-only data -> hit rates only; ties push (counted as fav+cushion hit since margin 0 > -c)',
                       n_games=int(len(nf)), date_min=str(nf.date.min()), date_max=str(nf.date.max()), cells=nfl_hist)

# ---------------------------------------------------------------- NCAAB historical: book main spread + ML (fs_parlay_legs) + scores
pl = pd.read_parquet(os.path.join(ROOT, 'research/freebuff_runs/fs_parlay_legs.parquet'))
cb = pl[pl.sport == 'NCAAB'].copy()
cb['who'] = cb.entity.str.split('|').str[-1]
ml = cb[(cb.market == 'moneyline') & (cb.side == 'YES')][['gid', 'who', 'fair', 'ask', 'season', 'date']].copy()
opp_ml = cb[(cb.market == 'moneyline') & (cb.side == 'NO')][['gid', 'fair', 'ask']].rename(columns={'fair': 'fair_o', 'ask': 'ask_o'})
ml = ml.merge(opp_ml, on='gid')
ml_o = ml[['gid', 'season', 'date']].copy()
ml_o['who'] = np.where(ml.who == 'home_or_over', 'away_or_under', 'home_or_over')
ml_o['fair'] = ml.fair_o; ml_o['ask'] = ml.ask_o
ml = pd.concat([ml[['gid', 'who', 'fair', 'ask', 'season', 'date']], ml_o], ignore_index=True)
spm = cb[(cb.market == 'spread') & (cb.side == 'YES') & (cb.who != 'opp')][['gid', 'who', 'line', 'ask']].rename(columns={'ask': 'spread_ask', 'line': 'spread_line'})
sc = pd.read_parquet(os.path.join(ROOT, 'research/freebuff_runs/fs_ncaab_features.parquet'), columns=['game_id', 'home_score', 'away_score'])
sc['game_id'] = sc.game_id.astype(str)
games = []
for gid, d in ml.groupby('gid'):
    if len(d) != 2:
        continue
    d = d.sort_values('fair', ascending=False)
    fav = d.iloc[0]; dog = d.iloc[1]
    if fav.fair == dog.fair:
        continue
    games.append(dict(gid=gid, season=fav.season, date=fav.date, fav_who=fav.who, pfav=fav.fair / (fav.fair + dog.fair), fav_ml_ask=fav.ask))
cg = pd.DataFrame(games).merge(sc, left_on='gid', right_on='game_id')
cg = cg.merge(spm, left_on=['gid', 'fav_who'], right_on=['gid', 'who'], how='left')
cg['home_margin'] = cg.home_score - cg.away_score
cg['mfav'] = np.where(cg.fav_who == 'home_or_over', cg.home_margin, -cg.home_margin)
cg['fav_ml_win'] = (cg.mfav > 0).astype(int)
# favorite's main spread handicap: home_or_over YES wins if margin - line > 0 -> handicap -line; away_or_under YES wins if margin + line > 0 -> handicap +line
cg['fav_main_handicap'] = np.where(cg.fav_who == 'home_or_over', -cg.spread_line, cg.spread_line)
nc_cush = [2.5, 4.5, 6.5, 8.5, 10.5]
for c in nc_cush:
    cg['fav_p%s' % c] = (cg.mfav > -c).astype(int)
nc_hist = []
nc_tiers = [(0.50, 0.60), (0.60, 0.65), (0.65, 0.70), (0.70, 0.80), (0.80, 0.90), (0.90, 1.01), (0.65, 1.01)]
for season, ds in list(cg.groupby('season')) + [('ALL', cg)]:
    for lo_, hi_ in nc_tiers:
        d = ds[(ds.pfav >= lo_) & (ds.pfav < hi_)]
        r = summarize_hit(d, 'fav_ml_win', 'fav_ML|pfav[%.2f,%.2f)' % (lo_, hi_), 'NCAAB', season)
        if len(d):
            r['mean_fav_ml_book_ask'] = round(float(d.fav_ml_ask.mean()), 4)
            dm = d.dropna(subset=['fav_main_handicap'])
            r['mean_fav_main_spread_handicap'] = round(float(dm.fav_main_handicap.mean()), 2) if len(dm) else None
        nc_hist.append(r)
        for c in nc_cush:
            nc_hist.append(summarize_hit(d, 'fav_p%s' % c, 'fav_+%s|pfav[%.2f,%.2f)' % (c, lo_, hi_), 'NCAAB', season))
RES['ncaab_hist'] = dict(source='research/freebuff_runs/fs_parlay_legs.parquet (NCAAB book ML fair/ask, main spread) + fs_ncaab_features.parquet scores',
                         price_note='Only MAIN book spreads exist historically (no alt cushions) -> cushion hit rates only', n_games=int(len(cg)),
                         date_min=str(cg.date.min()), date_max=str(cg.date.max()), cells=nc_hist)

# ---------------------------------------------------------------- NCAAB REAL Kalshi asks (ncaab_legs.parquet, Nov 1 - Dec 16 2026)
nl = pd.read_parquet(os.path.join(ROOT, 'research/freebuff_runs/ncaab_legs.parquet'))
nl = nl[nl.a_ok == True].copy()
gm_ = nl[nl.family == 'GAME'].copy()
gm_['team'] = gm_.ticker.str.split('-').str[-1]
# team YES probability: p column is side prob; yes prob = p if YES else 1-p
gm_['p_team_yes'] = np.where(gm_.side == 'YES', gm_.p, 1 - gm_.p)
favmap = {}
for gid, d in gm_.groupby('game_id'):
    t = d.groupby('team').p_team_yes.mean()
    if len(t) != 2:
        continue
    t = t.sort_values(ascending=False)
    if t.iloc[0] == t.iloc[1]:
        continue
    favmap[gid] = (t.index[0], t.index[1], float(t.iloc[0] / t.sum()))
spn = nl[nl.family == 'SPREAD'].copy()
spn['tk_team'] = spn.ticker.str.split('-').str[-1].str.replace(r'\d+$', '', regex=True)
spn['k'] = spn.strike.astype(float)
# Build candidate legs: for each spread ticker (team T, strike k): YES = T -k ; NO = opponent +k
recs = []
for r in spn.itertuples():
    fm = favmap.get(r.game_id)
    if fm is None:
        continue
    fav, dog, pf = fm
    if r.tk_team not in (fav, dog):
        continue
    yes_is_fav = (r.tk_team == fav)
    # YES leg
    yes_won = int(r.y) if r.side == 'YES' else 1 - int(r.y)
    recs.append(dict(gid=r.game_id, date=str(pd.Timestamp(r.date).date()), ticker=r.ticker, side='YES', ask=r.ya, hit=yes_won,
                     pfav=pf, team_is_fav=yes_is_fav, k=r.k, lag=r.lag_min))
    recs.append(dict(gid=r.game_id, date=str(pd.Timestamp(r.date).date()), ticker=r.ticker, side='NO', ask=r.na, hit=1 - yes_won,
                     pfav=pf, team_is_fav=yes_is_fav, k=r.k, lag=r.lag_min))
L = pd.DataFrame(recs)
# outcome orientation: khit True means ticker team won by > k. Verify via corr? trust khit definition from file (khit == team covers -k)
# favorite cushion +k: NO on dog's "wins by over k" => side NO and team_is_fav False
L['leg_type'] = np.where((L.side == 'NO') & (~L.team_is_fav), 'fav_+k (NO on dog -k)',
                  np.where((L.side == 'YES') & (L.team_is_fav), 'fav_-k (YES fav -k)',
                  np.where((L.side == 'NO') & (L.team_is_fav), 'dog_+k (NO on fav -k)', 'dog_-k (YES dog -k)')))
L = L[(L.ask > 0.01) & (L.ask < 0.995)]
# de-duplicate (ticker, side)
L = L.drop_duplicates(['ticker', 'side'])
nc_real = []
kband = [(1.5, 3.5), (4.5, 6.5), (7.5, 10.5), (11.5, 20.5), (21.5, 80)]
for lt in ['fav_+k (NO on dog -k)', 'dog_+k (NO on fav -k)', 'fav_-k (YES fav -k)']:
    for lo_, hi_ in [(0.55, 0.65), (0.65, 0.80), (0.80, 1.01), (0.65, 1.01)]:
        for kb in kband:
            d = L[(L.leg_type == lt) & (L.pfav >= lo_) & (L.pfav < hi_) & (L.k >= kb[0]) & (L.k <= kb[1])]
            if len(d) == 0:
                continue
            r = summarize_hit(d, 'hit', '%s|pfav[%.2f,%.2f)|k[%s,%s]' % (lt, lo_, hi_, kb[0], kb[1]), 'NCAAB_KALSHI', '2026-27', priced=True)
            nc_real.append(r)
# matched-ask comparison vs NCAAB ML and props at same ask band
mlk = gm_.copy()
mlk['hit'] = mlk.y.astype(int); mlk['ask'] = mlk.a; mlk['gid'] = mlk.game_id; mlk['date'] = mlk.date.astype(str).str[:10]
mlk = mlk.drop_duplicates(['ticker', 'side'])
ask_bands = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.99)]
matched = []
favc = L[L.leg_type == 'fav_+k (NO on dog -k)']
dogc = L[L.leg_type == 'dog_+k (NO on fav -k)']
for lo_, hi_ in ask_bands + [(0.80, 0.99)]:
    for name, d in [('ncaab_fav_cushion', favc), ('ncaab_dog_cushion', dogc), ('ncaab_moneyline', mlk)]:
        dd = d[(d.ask >= lo_) & (d.ask < hi_)]
        if len(dd):
            matched.append(summarize_hit(dd, 'hit', '%s|ask[%.2f,%.2f)' % (name, lo_, hi_), 'NCAAB_KALSHI', '2026-27', priced=True))
RES['ncaab_kalshi_real_asks'] = dict(source='research/freebuff_runs/ncaab_legs.parquet (Kalshi KXNCAAMBSPREAD/KXNCAMBGAME yes/no asks, graded)',
                                     n_rows=int(len(L)), n_games=int(L.gid.nunique()), n_days=int(L.date.nunique()), date_min=str(L.date.min()), date_max=str(L.date.max()),
                                     lag_note='quote lag_min median %.1f (minutes before start?)' % float(nl.lag_min.median()),
                                     cushion_cells=nc_real, matched_ask_band=matched)

# ---------------------------------------------------------------- placed real-combo spread legs (real_kalshi_combos.jsonl + legs files), graded
rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')) if l.strip()]
legs = []
for r in rows:
    for kk in ('legs', 'receipt_legs'):
        v = r.get(kk)
        if isinstance(v, list):
            legs += [x for x in v if isinstance(x, dict)]
    lf = r.get('legs_file')
    if lf:
        p_ = lf if os.path.isabs(lf) else os.path.join(ROOT, lf)
        if os.path.exists(p_):
            try:
                d = json.load(open(p_))
                LL = d if isinstance(d, list) else (d.get('legs') or [])
                legs += [x for x in LL if isinstance(x, dict)]
            except Exception:
                pass
placed = collections.defaultdict(dict)
for x in legs:
    t = x.get('market_ticker') or x.get('ticker') or x.get('kalshi_ticker') or ''
    if 'SPREAD' not in t:
        continue
    side = x.get('side')
    if side not in ('yes', 'no'):
        continue
    key_ = (t, side)
    rec = placed[key_]
    a = x.get('side_ask')
    if a is None and side == 'yes':
        a = x.get('yes_ask', x.get('market_ask'))
    if a is None:
        a = x.get('ask', x.get('market_ask'))
    if a is not None and 'ask' not in rec:
        try:
            a = float(a); a = a / 100 if a > 1 else a
            rec['ask'] = a
        except Exception:
            pass
    res = x.get('result')
    if res in ('yes', 'no') and 'result' not in rec:
        rec['result'] = res
    if x.get('in_game'):
        rec['live'] = True
pl_rows = []
for (t, side), rec in placed.items():
    parts = t.split('-')
    ser = parts[0]
    mm = re.match(r'^([A-Z]+)(\d+)$', parts[-1])
    ev = parts[1] if len(parts) > 2 else ''
    p = parse_ev(parts[0] + '-' + ev) if len(parts) > 2 else None
    if not mm or p is None:
        continue
    pl_rows.append(dict(series=ser, ticker=t, ev=parts[0] + '-' + ev, date=str(p[0].date()), team=mm.group(1), k=int(mm.group(2)) - 0.5, side=side,
                        ask=rec.get('ask'), result=rec.get('result'), live=rec.get('live', False)))
PL = pd.DataFrame(pl_rows)
placed_summary = {}
if len(PL):
    PL['hit'] = np.where(PL.result.isna(), np.nan, (PL.side == PL.result).astype(float))
    for ser, d in PL.groupby('series'):
        placed_summary[ser] = dict(unique_legs=int(len(d)), with_ask=int(d.ask.notna().sum()), graded=int(d.hit.notna().sum()),
                                   graded_with_ask=int((d.hit.notna() & d.ask.notna()).sum()), sides=d.side.value_counts().to_dict(),
                                   live=int(d.live.sum()), date_min=str(d.date.min()), date_max=str(d.date.max()), n_days=int(d.date.nunique()))
    # NHL placed: classify fav cushion using Kalshi pregame ML from tape where available
    nhl_pl = PL[(PL.series == 'KXNHLSPREAD') & PL.hit.notna() & PL.ask.notna() & (~PL.live)].copy()
    cls = []
    pxmap = {}
    for ev, d in tr.groupby('ev'):
        w = win.get(ev.replace('KXNHLSPREAD', 'KXNHLGAME'))
        if w is None:
            continue
        mt = split_teams(w['teams'], w['date'])
        if mt is None:
            continue
        a_, h_, srow = mt
        px = {}
        for team, dteam in d.groupby('team'):
            pre = dteam[dteam.ts <= srow.start - pd.Timedelta(minutes=5)]
            if len(pre):
                px[alias.get(team, team)] = float(pre.sort_values('ts').yes_px.iloc[-1])
        if len(px) == 2:
            fav = max(px, key=lambda t_: px[t_])
            pxmap[ev] = (fav, px[fav] / sum(px.values()))
    for r in nhl_pl.itertuples():
        f = pxmap.get(r.ev)
        team = alias.get(r.team, r.team)
        if f is None:
            cls.append(None); continue
        fav = f[0]
        if r.side == 'no' and team != fav:
            cls.append('fav_+k')
        elif r.side == 'no' and team == fav:
            cls.append('dog_+k')
        elif r.side == 'yes' and team == fav:
            cls.append('fav_-k')
        else:
            cls.append('dog_-k')
    nhl_pl['leg_type'] = cls
    # fallback classification from NHL specialist pregame CSV (favorite = higher Kalshi pregame ML mid)
    _csv = pd.read_csv(os.path.join(ROOT, 'research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv'))
    _favmap = dict(zip(_csv.event, _csv.fav))
    cls2 = []
    for i_, r in enumerate(nhl_pl.itertuples()):
        if cls[i_] is not None:
            cls2.append(cls[i_]); continue
        fav = _favmap.get(r.ev.replace('KXNHLSPREAD-', ''))
        if fav is None:
            cls2.append(None); continue
        if r.side == 'no' and r.team != fav:
            cls2.append('fav_+k')
        elif r.side == 'no' and r.team == fav:
            cls2.append('dog_+k')
        else:
            cls2.append('other')
    nhl_pl['leg_type'] = cls2
    nhl_pl['strike'] = nhl_pl.k
    nhl_pl['gid'] = nhl_pl.ev
    out = []
    for (lt, kk), d in nhl_pl.groupby(['leg_type', 'strike']):
        out.append(summarize_hit(d, 'hit', 'placed_%s|k=%s' % (lt, kk), 'NHL_PLACED', '2026-27', priced=True))
    for lt, d in nhl_pl.groupby('leg_type'):
        out.append(summarize_hit(d, 'hit', 'placed_%s|all_k' % lt, 'NHL_PLACED', '2026-27', priced=True))
    placed_summary['nhl_classified'] = dict(classified=int(nhl_pl.leg_type.notna().sum()), unclassified=int(nhl_pl.leg_type.isna().sum()), cells=out)
RES['placed_spread_legs'] = placed_summary

# ---------------------------------------------------------------- daily $1 rollover baseline on real Kalshi asks
fw = pd.read_parquet(os.path.join(ROOT, 'research/freebuff_runs/fs_parlay_forward_legs.parquet'))
fw = fw[(fw.price_source == 'kalshi_ask') & fw.ask.notna() & fw.hit.notna()].copy()
fw = fw[~fw.date.astype(str).str[:10].isin(['2026-11-28', '2026-11-29'])]
fw['date'] = fw.date.astype(str).str[:10]
keycols = [c for c in ['gid', 'entity', 'market', 'side', 'line'] if c in fw.columns]
fw = fw.sort_values('date').drop_duplicates(keycols)
fw['band'] = pd.cut(fw.ask, [0, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98, 1.0], right=False)
lead = []
for (sport, market, side, band), d in fw.groupby(['sport', 'market', 'side', 'band'], observed=True):
    if len(d) < 30:
        continue
    r = summarize_hit(d.assign(gid=d.gid.astype(str)), 'hit', '%s|%s|%s|ask%s' % (sport, market, side, band), sport, '2026-27', priced=True)
    lead.append(r)
pv = [r.get('p_boot_hit_minus_ask') for r in lead]
for r, q, h in zip(lead, bh(pv), holm(pv)):
    r['bh_q'] = round(q, 4); r['holm_p'] = round(h, 4)
lead_sorted = sorted(lead, key=lambda r: -(r.get('roi_fee_adj') or -9))
RES['real_ask_leaderboard'] = dict(source='research/freebuff_runs/fs_parlay_forward_legs.parquet (kalshi_ask), unique legs, Nov 28-29 excluded',
                                   n_legs=int(len(fw)), n_days=int(fw.date.nunique()), date_min=str(fw.date.min()), date_max=str(fw.date.max()),
                                   n_cells_tested=len(lead), top15_by_fee_adj_roi=lead_sorted[:15], bottom5=lead_sorted[-5:],
                                   n_cells_roi_ci_above_0=int(sum(1 for r in lead if r.get('roi_date_ci95') and r['roi_date_ci95'][0] is not None and r['roi_date_ci95'][0] > 0)),
                                   n_cells_bh_q_le_05=int(sum(1 for r in lead if r['bh_q'] <= 0.05)),
                                   n_cells_bh_q_le_05_positive=int(sum(1 for r in lead if r['bh_q'] <= 0.05 and (r.get('hit_minus_ask') or 0) > 0)))
# overall by ask band
band_rows = []
for band, d in fw.groupby('band', observed=True):
    band_rows.append(summarize_hit(d.assign(gid=d.gid.astype(str)), 'hit', 'ALL|ask%s' % band, 'ALL', '2026-27', priced=True))
RES['real_ask_leaderboard']['by_ask_band'] = band_rows

# rollover math
roll = []
for M in [1.5, 2, 3, 5, 10, 25]:
    p_leg = 1 / M
    for exe, H in [('single_direct', 1.0), ('combo_rfq_<25x', 0.93 if M < 25 else 0.50), ('combo_rfq_500x+', 0.50)]:
        f = fee(p_leg)
        for delta in [0.0, 0.01, 0.02]:
            p_true = min(0.999, p_leg + delta)
            # cost per $1 payout contract = ask + fee; posted multiple M = 1/ask for singles; haircut H reduces payout
            cost = p_leg + f
            growth = p_true * H / cost  # expected wealth multiplier per day if whole bankroll rolled
            roll.append(dict(target_mult=M, execution=exe, haircut=H, leg_or_ticket_price=round(p_leg, 4), fee=f, edge_per_leg=delta,
                             p_win=round(p_true, 4), exp_wealth_mult_per_day=round(growth, 4), exp_log_growth=round(p_true * math.log(max(H / cost, 1e-9)) if H / cost > 0 else float('nan'), 4),
                             p_reach_100_if_edge0_upper=None))
RES['rollover_math'] = dict(note='Daily $1 pure rollover: whole bankroll on one ticket per day. exp_wealth_mult_per_day = p_win * H / (price + fee). Fee = ceil(0.07*p*(1-p)) per contract. '
                                 'For any p_win <= 1, growth <= H/(price+fee); break-even requires edge delta >= (price+fee)/H - price.', rows=roll)
be = []
for M in [1.5, 2, 3, 5, 10, 25]:
    p_leg = 1 / M; f = fee(p_leg)
    for exe, H in [('single_direct', 1.0), ('rfq_H0.93', 0.93), ('rfq_H0.50', 0.50)]:
        need = (p_leg + f) / H
        be.append(dict(target_mult=M, execution=exe, fee=f, breakeven_true_p=round(need, 4), breakeven_edge_pp=round((need - p_leg) * 100, 2), feasible=need <= 1))
RES['rollover_math']['breakeven'] = be

# ---------------------------------------------------------------- physicality availability
phys = {}
pat = re.compile(r'height|weight|fta|ft_rate|ftr|foul|paint|rim|blk|block|hits|pim|pen|oreb|dreb|phys|contest|pressure|sack|yac|drawn', re.I)
for fp in sorted(glob.glob(os.path.join(ROOT, 'research/freebuff_runs/*.parquet'))):
    import pyarrow.parquet as pq
    names = pq.read_schema(fp).names
    hits = [c for c in names if pat.search(c) and c not in ('is_block', 'roof_open', 'tight_spread', 'sample_size')]
    if hits:
        phys[os.path.basename(fp)] = hits
raw = {}
for d in ['data/raw/nba_v2/rosters', 'data/raw/nhl_v2/rosters', 'data/raw/nba_v2/box', 'data/raw/nhl_v2/box', 'data/raw/nba_box', 'data/raw/nhl_box']:
    fs = glob.glob(os.path.join(ROOT, d, '**'), recursive=True)
    raw[d] = len([f for f in fs if os.path.isfile(f)])
RES['physicality_availability'] = dict(parquet_columns=phys, raw_file_counts=raw,
                                       raw_notes='NHL rosters (data/raw/nhl_v2/rosters) carry heightInInches/weightInPounds; NBA rosters (data/raw/nba_v2/rosters) carry height/weight; NBA box scores carry freeThrowsAttempted, fouls, pointsInPaint, rebounds; NHL box carries hits, blockedShots, pim. Raw coverage is recent 2026-27 snapshots only (small file counts).')

# ---------------------------------------------------------------- multiplicity over priced cushion cells
priced_cells = [r for r in nc_real + matched if 'p_boot_hit_minus_ask' in r]
if priced_cells:
    pv = [r['p_boot_hit_minus_ask'] for r in priced_cells]
    for r, q, h in zip(priced_cells, bh(pv), holm(pv)):
        r['bh_q'] = round(q, 4); r['holm_p'] = round(h, 4)
    RES['ncaab_priced_multiplicity'] = dict(m=len(priced_cells), bh_q_le_05=int(sum(1 for r in priced_cells if r['bh_q'] <= 0.05)),
                                            bh_q_le_05_positive=int(sum(1 for r in priced_cells if r['bh_q'] <= 0.05 and r['hit_minus_ask'] > 0)),
                                            holm_le_05=int(sum(1 for r in priced_cells if r['holm_p'] <= 0.05)))

# fee drag table
RES['fee_drag'] = [dict(p=p, fee_per_contract=fee(p), fee_pct_of_price=round(fee(p) / p, 4), upside_if_win=round(1 - p, 2), fee_share_of_upside=round(fee(p) / (1 - p), 4),
                        breakeven_hit=round(p + fee(p), 4)) for p in [0.80, 0.85, 0.90, 0.92, 0.95, 0.97]]


# ================================================================ NHL 2026-27 REAL Kalshi pregame asks (NHL specialist CSV, commit 6673420e9)
def fee_cc(p):
    """Current-era taker fee per contract: 0.07*p*(1-p), centicent rounding (~continuous; Exp 133)."""
    return 0.07 * p * (1 - p)

nh = pd.read_csv(os.path.join(ROOT, 'research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv'))
nh['gid'] = nh.event
_al = {'NJ': 'NJD', 'SJ': 'SJS', 'LA': 'LAK', 'TB': 'TBL', 'WAS': 'WSH'}
_f = nh.fav.map(lambda x: _al.get(x, x))
_m = np.where(_f == nh.home, nh.score_home - nh.score_away, nh.score_away - nh.score_home)
checks = dict(n=int(len(nh)), no_ask_equals_1_minus_dog_yes_bid=float(np.isclose(nh.fav_plus15_no_ask, 1 - nh.dog_m15_yes_bid).mean()),
              fav_margin_matches_scores=float((_m == nh.fav_margin).mean()), hit_matches_margin=float(((_m > -1.5).astype(int) == nh.fav_plus15_hit).mean()),
              hit_matches_settled_dog_m15_result=float(((nh.dog_m15_result == 'no').astype(int) == nh.fav_plus15_hit).mean()),
              fav_is_ml_favorite=float((nh.p_fav_ml_mid >= 0.5).mean()),
              width_counts={str(k): int(v) for k, v in (nh.fav_plus15_no_ask - nh.fav_plus15_no_bid).round(2).value_counts().items()},
              ot_so_games=int((nh.last_period != 'REG').sum()), ot_so_fav_p15_hit=float(nh.loc[nh.last_period != 'REG', 'fav_plus15_hit'].mean()))
nh['ask'] = nh.fav_plus15_no_ask
nh['hit'] = nh.fav_plus15_hit.astype(int)
nh['pfav'] = nh.p_fav_ml_mid
nh['fav_ml_win'] = (nh.fav_margin > 0).astype(int)
nh['dog_p15_hit'] = (nh.fav_margin < 1.5).astype(int)
nh['dog_p15_ask'] = nh.dog_plus15_via_no_fav_m15_ask
nh['month'] = nh.date.str[:7]

def nhl_cell(d, label, hitcol='hit', askcol='ask'):
    dd = d.rename(columns={hitcol: '_h', askcol: '_a'})[['gid', 'date', '_h', '_a']].rename(columns={'_h': 'hit', '_a': 'ask'})
    dd = dd.dropna()
    r = summarize_hit(dd, 'hit', label, 'NHL_KALSHI_REAL', '2026-27', priced=True)
    if len(dd):
        h = dd.hit.values; a = dd.ask.values
        f1 = np.array([fee(x) for x in a]); f2 = fee_cc(a)
        for tag, f in [('ceil', f1), ('centicent', f2)]:
            pnl = h - a - f
            m, lo, hi = clustered_ci(pnl, dd.date.values)
            roi = pnl / (a + f); _, rlo, rhi = clustered_ci(roi, dd.date.values)
            r['pnl_per_contract_%s' % tag] = round(float(pnl.mean()), 4)
            r['pnl_per_contract_%s_date_ci95' % tag] = [None if lo is None else round(lo, 4), None if hi is None else round(hi, 4)]
            r['roi_%s' % tag] = round(float(roi.mean()), 4)
            r['roi_%s_date_ci95' % tag] = [None if rlo is None else round(rlo, 4), None if rhi is None else round(rhi, 4)]
            r['mean_fee_%s' % tag] = round(float(np.mean(f)), 4)
        r['p_boot_pnl_centicent'] = boot_p(h - a - f2, dd.date.values)
    return r

nhl_real = [nhl_cell(nh, 'fav_+1.5|ALL')]
for lo_, hi_ in tiers:
    nhl_real.append(nhl_cell(nh[(nh.pfav >= lo_) & (nh.pfav < hi_)], 'fav_+1.5|pfav[%.2f,%.2f)' % (lo_, hi_)))
for lo_, hi_ in [(0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.88), (0.88, 0.93)]:
    nhl_real.append(nhl_cell(nh[(nh.ask >= lo_) & (nh.ask < hi_)], 'fav_+1.5|ask[%.2f,%.2f)' % (lo_, hi_)))
for mth, d in nh.groupby('month'):
    nhl_real.append(nhl_cell(d, 'fav_+1.5|month=%s' % mth))
# time split: first half vs second half of dates (holdout-style stability check)
_dates = sorted(nh.date.unique()); _cut = _dates[len(_dates) // 2]
nhl_real.append(nhl_cell(nh[nh.date < _cut], 'fav_+1.5|first_half(<%s)' % _cut))
nhl_real.append(nhl_cell(nh[nh.date >= _cut], 'fav_+1.5|second_half(>=%s)' % _cut))
for lo_, hi_ in [(0.65, 1.01), (0.50, 1.01)]:
    d = nh[(nh.pfav >= lo_) & (nh.pfav < hi_)]
    nhl_real.append(nhl_cell(d, 'fav_ML|pfav[%.2f,%.2f)' % (lo_, hi_), 'fav_ml_win', 'fav_ml_ask'))
    nhl_real.append(nhl_cell(d, 'dog_+1.5|pfav[%.2f,%.2f)' % (lo_, hi_), 'dog_p15_hit', 'dog_p15_ask'))
nhl_real.append(nhl_cell(nh, 'fav_ML|ALL', 'fav_ml_win', 'fav_ml_ask'))
nhl_real.append(nhl_cell(nh, 'dog_+1.5|ALL', 'dog_p15_hit', 'dog_p15_ask'))
# Nov 28-29 slice flagged separately
nhl_real.append(nhl_cell(nh[nh.date.isin(['2026-11-28', '2026-11-29'])], 'fav_+1.5|Nov28-29_FLAGGED'))
pv = [r.get('p_boot_pnl_centicent') for r in nhl_real]
for r, q, h in zip(nhl_real, bh(pv), holm(pv)):
    r['bh_q'] = round(q, 4); r['holm_p'] = round(h, 4)
RES['nhl_kalshi_2026_27_real_asks'] = dict(
    source='research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv (NHL specialist, commit 6673420e9; Kalshi public 1-min candles, last quote >=1 min pre-puck). fav_+1.5 ask = NO ask on underdog -1.5 = 1 - dog yes bid.',
    checks=checks, n_games=int(len(nh)), n_days=int(nh.date.nunique()), date_min=str(nh.date.min()), date_max=str(nh.date.max()),
    fee_note='ceil = ceil(0.07*p*(1-p)) per contract (conservative, brief convention); centicent = 0.07*p*(1-p) (current-era rule per Exp 133). ROI = pnl/(ask+fee).',
    multiplicity=dict(m=len(nhl_real), bh_q_le_05=int(sum(1 for r in nhl_real if r['bh_q'] <= 0.05)),
                      bh_q_le_05_positive=int(sum(1 for r in nhl_real if r['bh_q'] <= 0.05 and r.get('pnl_per_contract_centicent', 0) > 0))),
    cells=nhl_real)

# ================================================================ NBA: specialist 2026-27 check (cc3b7e6b0) + multi-season cross-check by spread size
sp_nba = pd.read_csv('/workspace/ns4_cos/hist2_rows.csv')
sp_nba['gid'] = sp_nba.ev
sp_nba['resid'] = sp_nba.fav_margin - sp_nba.S
from scipy.stats import norm
nba_chk = dict(specialist_rows=int(len(sp_nba)), date_min=str(sp_nba.date.min()), date_max=str(sp_nba.date.max()), n_days=int(sp_nba.date.nunique()),
               resid_mean=round(float(sp_nba.resid.mean()), 3), resid_sd=round(float(sp_nba.resid.std()), 3),
               resid_robust_sd=round(float(1.4826 * (sp_nba.resid - sp_nba.resid.median()).abs().median()), 3))
cush_all = [1.5, 3.5, 5.5, 7.5, 9.5, 10.5, 11.5, 13.5, 15.5]
tab = []
for k in cush_all:
    h = (sp_nba.fav_margin > -k).astype(float)
    _, lo, hi = clustered_ci(h.values, sp_nba.date.values)
    row = dict(cushion=k, n=int(len(h)), hit=round(float(h.mean()), 4), date_ci95=[round(lo, 4), round(hi, 4)], listed=int(sp_nba['listed%s' % k].sum()) if 'listed%s' % k in sp_nba else None)
    for sd in (12.0, 12.5, 13.0):
        # normal prediction using each game's spread and mean residual 0
        row['normal_sd%s' % sd] = round(float(norm.cdf((sp_nba.S + k) / sd).mean()), 4)
    tab.append(row)
nba_chk['specialist_cushion_table'] = tab
bybin = []
for b, d in sp_nba.groupby('favbin'):
    for k in [3.5, 5.5, 7.5, 9.5, 11.5, 13.5]:
        bybin.append(dict(favbin=b, cushion=k, n=int(len(d)), hit=round(float((d.fav_margin > -k).mean()), 4)))
nba_chk['specialist_by_fav_size'] = bybin
# multi-season: our closing-spread data, same spread-size bins; seasons as walk-forward folds
nb['S'] = nb.hs.abs()
nb['favbin'] = pd.cut(nb.S, [0, 3.5, 6.5, 9.5, 99], labels=['<=3.5', '4-6.5', '7-9.5', '10+'], include_lowest=True)
nb['resid'] = nb.mfav - nb.S
multi = []
for season, ds in list(nb.groupby('season')) + [('ALL', nb)]:
    for b, d in list(ds.groupby('favbin', observed=True)) + [('ALL', ds)]:
        for k in [3.5, 5.5, 7.5, 9.5, 10.5, 11.5, 13.5]:
            h = (d.mfav > -k).astype(float)
            if len(d) == 0:
                continue
            _, lo, hi = clustered_ci(h.values, d.date.values)
            multi.append(dict(season=str(season), favbin=str(b), cushion=k, n=int(len(d)), n_days=int(d.date.nunique()), hit=round(float(h.mean()), 4),
                              date_ci95=[None if lo is None else round(lo, 4), None if hi is None else round(hi, 4)],
                              normal_sd12_5=round(float(norm.cdf((d.S + k) / 12.5).mean()), 4)))
    multi.append(dict(season=str(season), favbin='ALL', cushion='resid', n=int(len(ds)), resid_mean=round(float(ds.resid.mean()), 3), resid_sd=round(float(ds.resid.std()), 3),
                      resid_robust_sd=round(float(1.4826 * (ds.resid - ds.resid.median()).abs().median()), 3),
                      kurtosis=round(float(ds.resid.kurt()), 3)))
nba_chk['multiseason_by_spread_size'] = multi
nba_chk['note'] = ('Specialist 325 games use DK pickcenter spread (timing unverified); multi-season uses closing spreads from fbq189_games_clean.csv. '
                   'No historical pregame KXNBASPREAD asks on disk, so NBA cushion edge vs Kalshi price cannot be measured historically. '
                   'Favorite +X.5 on Kalshi = NO on underdog "wins by over X.5"; no_ask = 1 - dog yes bid; half-point strikes only (no pushes); OT counts; underdog ladder has gaps.')
# live Dec 23 band verification
live = pd.DataFrame(json.load(open('/workspace/ns4_cos/live_cushions.json')))
lb = live[(live.cushion_no_ask >= 0.85) & (live.cushion_no_ask <= 0.95)]
nba_chk['live_dec23_band'] = dict(n_legs=int(len(lb)), mean_no_ask=round(float(lb.cushion_no_ask.mean()), 4), median_width=float(lb.width.median()),
                                 median_depth=float(lb.depth_at_no_ask.median()), mean_fee_centicent=round(float(fee_cc(lb.cushion_no_ask).mean()), 4),
                                 mean_breakeven_centicent=round(float((lb.cushion_no_ask + fee_cc(lb.cushion_no_ask)).mean()), 4),
                                 mean_fee_ceil=round(float(np.mean([fee(x) for x in lb.cushion_no_ask])), 4),
                                 no_ask_equals_1_minus_dog_yes_bid=float(np.isclose(live.cushion_no_ask, 1 - live.dog_yes_bid).mean()))
RES['nba_specialist_crosscheck'] = nba_chk

# ================================================================ fee comparison for NCAAB real-ask cushion cells (centicent)
for r in nc_real + matched:
    if 'mean_ask' in r and r['mean_ask'] is not None:
        a = r['mean_ask']; fcc = fee_cc(a)
        r['roi_centicent_approx'] = round((r['hit'] - a - fcc) / (a + fcc), 4)
for r in lead:
    if 'mean_ask' in r and r['mean_ask'] is not None:
        a = r['mean_ask']; fcc = fee_cc(a)
        r['roi_centicent_approx'] = round((r['hit'] - a - fcc) / (a + fcc), 4)
RES['fee_drag_compare'] = [dict(p=p, fee_ceil=fee(p), fee_centicent=round(fee_cc(p), 4), breakeven_ceil=round(p + fee(p), 4), breakeven_centicent=round(p + fee_cc(p), 4),
                               ceil_share_of_upside=round(fee(p) / (1 - p), 4), centicent_share_of_upside=round(fee_cc(p) / (1 - p), 4)) for p in [0.70, 0.75, 0.78, 0.80, 0.85, 0.90, 0.92, 0.95, 0.97]]

with open(os.path.join(OUT, 'exp307_cos051_fav_alt_spread_cushions.json'), 'w') as fh:
    json.dump(RES, fh, indent=1, default=str)
allc = nhl_hist + nba_hist + nfl_hist + nc_hist + nc_real + matched + lead + nhl_real
pd.DataFrame(allc).to_csv(os.path.join(OUT, 'exp307_cos051_cells.csv'), index=False)
print('done', len(allc))
