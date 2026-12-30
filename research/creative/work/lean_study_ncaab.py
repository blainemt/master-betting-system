#!/usr/bin/env python3
"""NCAAB (men's) main-line lean study, pre-holdout (Dec 1-23, 2026 settled last pre-tip quotes).
Metric: lean accuracy on the Kalshi main-line side vs market favorite accuracy, paired, cluster by game.
Leans: model forecast (mean_total / mean_margin), book close consensus (alternate totals/spreads), book sharp-weighted, combos.
Appends LEAN-ncaab rows to the ledger."""
import pandas as pd, numpy as np, duckdb, json, glob
from scipy import stats
W = 'research/creative/work'
LEDGER = 'research/creative/multiple_testing_ledger_gb202.csv'
P = pd.read_parquet('research/ncaab/capture/settled_last_pretip.parquet')
P = P[P.series.isin(['KXNCAAMBTOTAL', 'KXNCAAMBSPREAD', 'KXNCAAMB1HTOTAL', 'KXNCAAMB1HSPREAD'])].copy()
P['obs'] = pd.to_datetime(P.observed_at, utc=True, format='ISO8601')
P['slate'] = (P.obs - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
P = P[P.slate < '2026-12-28']
parts = P.ticker.str.split('-')
P['game_code'] = parts.str[1]; P['subj'] = parts.str[2]
P['fam'] = np.where(P.series.str.contains('TOTAL'), 'total', 'spread')
P['half'] = P.series.str.contains('1H')
P['team'] = np.where(P.fam == 'spread', P.subj.str.extract(r'^([A-Z]+)')[0], '')
P['k'] = P.strike
P['yes_mid'] = (P.ya + P.yb) / 2
P['yes_win'] = P.outcome.astype(float)  # outcome is the YES result for both side labels
P['grp'] = P.series + '|' + P.game_code + '|' + P.team
P['d50'] = (P.yes_mid - 0.5).abs()
M = P.sort_values('d50').groupby('grp').head(1).copy()
M['mkt_dir'] = np.sign(M.yes_mid - 0.5)
M['over_win'] = M.yes_win
print('groups', len(M), M.groupby(['series']).size().to_dict(), 'yes rate', round(M.yes_win.mean(), 3), flush=True)

em = json.load(open('research/ncaab/capture/event_game_map.json'))
M['game_id'] = M.game_code.map(lambda g: str(em[g]['game_id']) if g in em else None)
# forecasts: earliest? use latest forecast created before observed time
fs = sorted(glob.glob('research/ncaab/capture/forecasts/*.parquet'))
F = pd.concat([pd.read_parquet(f, columns=['game_id', 'start_utc', 'mean_margin', 'mean_total', 'mean_h1_margin', 'mean_h1_total', 'forecast_created_at', 'home_abbr', 'away_abbr']) for f in fs])
F['game_id'] = F.game_id.astype(str)
F['fc'] = pd.to_datetime(F.forecast_created_at, utc=True, format='ISO8601')
F = F.sort_values('fc')
M = M.sort_values('obs')
rows = []
Fg = {g: d for g, d in F.groupby('game_id')}
for r in M.itertuples():
    d = Fg.get(r.game_id)
    out = dict(grp=r.grp, model_total=np.nan, model_margin_home=np.nan)
    if d is not None:
        dd = d[d.fc <= r.obs]
        if len(dd) == 0: dd = d.iloc[:0]
        if len(dd):
            x = dd.iloc[-1]
            out['model_total'] = x.mean_h1_total if r.half else x.mean_total
            out['model_margin_home'] = x.mean_h1_margin if r.half else x.mean_margin
    rows.append(out)
M = M.merge(pd.DataFrame(rows), on='grp', how='left')

# book close consensus
def amer(p):
    p = np.asarray(p, dtype=float)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(p > 0, 100 / (p + 100), -p / (-p + 100))
c = duckdb.connect()
b = c.sql("select event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price from 'data/odds_api_historical/event_odds/sport=ncaab/kind=close/*.parquet' where market in ('alternate_totals','alternate_spreads')").df()
b['imp'] = amer(b.price)
print('book events', b.event_id.nunique(), flush=True)
# map odds event -> espn game via event map names? odds has team names; event map has names. Build (date, home, away)->game
name2gid = {}
for code, v in em.items():
    name2gid[(v.get('game_day'), v.get('home'))] = str(v['game_id'])
b['gd'] = (pd.to_datetime(b.commence_time, utc=True, format='ISO8601') - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
# fuzzy: match home team name by normalized containment
def nn(s): return ''.join(ch for ch in str(s).lower() if ch.isalnum())
idx = {}
for code, v in em.items():
    idx.setdefault(v.get('game_day') or '', []).append((nn(v.get('home')), nn(v.get('away')), str(v.get('game_id'))))
ev2gid = {}
for (eid, gd, h, a) in b[['event_id', 'gd', 'home_team', 'away_team']].drop_duplicates().itertuples(index=False):
    for hn, an, gid in idx.get(gd, []):
        if (hn in nn(h) or nn(h).startswith(hn)) and (an in nn(a) or nn(a).startswith(an)):
            ev2gid[eid] = gid; break
b['game_id'] = b.event_id.map(ev2gid)
print('book events mapped', b.dropna(subset=['game_id']).event_id.nunique(), flush=True)
t = b[(b.market == 'alternate_totals') & b.game_id.notna()]
piv = t.pivot_table(index=['game_id', 'bookmaker', 'point'], columns='outcome', values='imp', aggfunc='last').reset_index()
piv = piv.dropna(subset=['Over', 'Under']); piv['bal'] = (piv.Over / (piv.Over + piv.Under) - 0.5).abs()
tm = piv.sort_values('bal').groupby(['game_id', 'bookmaker']).head(1)
tot_line = tm.groupby('game_id').point.median()
s = b[(b.market == 'alternate_spreads') & b.game_id.notna()].copy()
a = s.rename(columns={'imp': 'imp_t'})
o = s[['game_id', 'bookmaker', 'outcome', 'point', 'imp']].rename(columns={'outcome': 'opp', 'point': 'opoint', 'imp': 'imp_o'})
m = a.merge(o, on=['game_id', 'bookmaker'])
m = m[(m.outcome != m.opp) & np.isclose(m.point, -m.opoint)]
m['bal'] = (m.imp_t / (m.imp_t + m.imp_o) - 0.5).abs()
sm = m.sort_values('bal').groupby(['game_id', 'bookmaker', 'outcome']).head(1)
sm['mline'] = -sm.point
home_name = b.drop_duplicates('game_id').set_index('game_id').home_team
sm['is_home'] = [nn(o_) == nn(home_name.get(g, '')) for g, o_ in zip(sm.game_id, sm.outcome)]
home_spread = sm[sm.is_home].groupby('game_id').mline.median()

M['book_line'] = np.nan
for i in M.index:
    g = M.at[i, 'game_id']
    if g is None: continue
    if M.at[i, 'fam'] == 'total' and not M.at[i, 'half'] and g in tot_line.index:
        M.at[i, 'book_line'] = tot_line[g]
    if M.at[i, 'fam'] == 'spread' and not M.at[i, 'half'] and g in home_spread.index:
        code = M.at[i, 'game_code'][7:]; tcode = M.at[i, 'team']
        is_home = code.endswith(tcode) and not code.startswith(tcode)
        M.at[i, 'book_line'] = home_spread[g] if is_home else -home_spread[g]
M['model_line'] = np.nan
for i in M.index:
    if M.at[i, 'fam'] == 'total':
        M.at[i, 'model_line'] = M.at[i, 'model_total']
    else:
        code = M.at[i, 'game_code'][7:]; tcode = M.at[i, 'team']
        is_home = code.endswith(tcode) and not code.startswith(tcode)
        mm = M.at[i, 'model_margin_home']
        M.at[i, 'model_line'] = mm if is_home else -mm
M['L_mkt'] = M.yes_mid - 0.5
M['L_model'] = M.model_line - M.k
M['L_book'] = M.book_line - M.k
def z(s):
    return s / s.groupby(M.series).transform('std')
M['C_mkt_model'] = z(M.L_mkt) + 0.5 * z(M.L_model).fillna(0)
M['C_mkt_book'] = z(M.L_mkt) + 0.5 * z(M.L_book).fillna(0)
M['C_model_book'] = z(M.L_model).fillna(0) + z(M.L_book).fillna(0)
M.loc[M.L_model.isna() & M.L_book.isna(), 'C_model_book'] = np.nan
print('coverage model', M.L_model.notna().mean().round(3), 'book', M.L_book.notna().mean().round(3), flush=True)

def paired(d, lean):
    x = d[d[lean].notna() & (d[lean] != 0) & (d.mkt_dir != 0)].copy()
    if len(x) < 10: return None
    out = np.where(x.over_win == 1, 1, -1)
    la = (np.sign(x[lean]) == out).astype(float); ma = (x.mkt_dir == out).astype(float)
    diff = la - ma; n = len(x)
    gs = diff.groupby(x.game_code).sum(); gc = diff.groupby(x.game_code).count(); Gc = len(gs)
    infl = gs - diff.mean() * gc
    se = np.sqrt((infl ** 2).sum() * Gc / (Gc - 1)) / n if Gc > 1 else np.nan
    dd = diff.mean(); p = 2 * (1 - stats.norm.cdf(abs(dd / se))) if se and se > 0 else np.nan
    return dict(n=n, clusters=Gc, lean_acc=la.mean(), mkt_acc=ma.mean(), diff=dd, se=se, lo=dd - 1.96 * se, hi=dd + 1.96 * se, p=p)

res = []
for ser, d in list(M.groupby('series')) + [('ALL', M)]:
    for lean in ['L_model', 'L_book', 'C_mkt_model', 'C_mkt_book', 'C_model_book']:
        r = paired(d, lean)
        if r: res.append(dict(league='ncaab', market=ser, lean=lean, **r))
R = pd.DataFrame(res)
R.to_json(f'{W}/lean_study_ncaab_results.json', orient='records', indent=1)
print(R.round(3).to_string(), flush=True)
M.to_parquet(f'{W}/lean_groups_ncaab.parquet')
led = pd.read_csv(LEDGER)
led = led[~led.id.astype(str).str.startswith('LEAN-ncaab')]
new = [dict(id=f"LEAN-ncaab-{r.market}-{r.lean}", family='lean_accuracy', sport='ncaab', market=r.market,
            hypothesis=f'main-line side accuracy of {r.lean} beats Kalshi market favorite', note=f'n={r.n} lean_acc={r.lean_acc:.3f} mkt_acc={r.mkt_acc:.3f}',
            cmp_diff=r._asdict()['diff'], cmp_se=r.se, cmp_lo=r.lo, cmp_hi=r.hi, cmp_p=r.p, cmp_clusters=r.clusters) for r in R.itertuples()]
pd.concat([led, pd.DataFrame(new)], ignore_index=True).to_csv(LEDGER, index=False)
print('done', flush=True)
