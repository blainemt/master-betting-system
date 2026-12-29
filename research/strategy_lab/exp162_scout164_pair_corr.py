"""Exp 162: scout-164 residual correlation of NBA YES model>=.80 leg pairs. Prereg exp162_PREREG_scout164_pair_corr.md."""
import json, sqlite3, itertools, numpy as np, pandas as pd
R = '/workspace/master-betting'
K = pd.read_parquet(f'{R}/research/mass_search/data/k_legs.parquet')
k = K[(K.league == 'nba') & (K.side == 'yes') & (K.model_p >= .80) & K.y.isin([0, 1])].copy().reset_index(drop=True)
def side(t):
    p = t.split('-'); teams = p[1][7:]; code = p[2]
    for a in (3, 2, 4):
        aw, hm = teams[:a], teams[a:]
        if len(hm) < 2: continue
        if code.startswith(aw) and not code.startswith(hm): return 'away'
        if code.startswith(hm) and not code.startswith(aw): return 'home'
    return None
k['ha'] = k.ticker.map(side); k['pl'] = k.ticker.str.split('-').str[2]
k['e'] = k.y - k.ask
con = sqlite3.connect(f'file:{R}/data/game_lines.db?mode=ro', uri=True)
ev = pd.read_sql("select event_key key, source_event_id eid from game_events where sport='NBA'", con)
ln = pd.read_sql("select event_key key,line,fetched_at,notes from game_lines where sport='NBA' and market='total' and closing_status='observed_pregame' and line is not null", con)
ln['start'] = ln.notes.map(lambda x: json.loads(x).get('start_utc'))
ln = ln[pd.to_datetime(ln.fetched_at, utc=True, format='ISO8601') < pd.to_datetime(ln.start, utc=True, format='ISO8601')]
ln = ln.sort_values('fetched_at').groupby('key').tail(1)[['key', 'line']]
tot = ev.merge(ln, on='key'); tot['eid'] = tot.eid.astype(str)
k['eid'] = k.event_id.astype(str).str.replace(r'\.0$', '', regex=True)
k = k.merge(tot[['eid', 'line']].rename(columns={'line': 'total'}), on='eid', how='left')
rows = []
for g, d in k.groupby('game'):
    d = d.to_dict('records')
    for a, b in itertools.combinations(d, 2):
        if a['pl'] == b['pl']: typ = 'same_player'
        elif a['ha'] is None or b['ha'] is None: typ = 'unknown'
        else: typ = 'same_team' if a['ha'] == b['ha'] else 'opp_team'
        rows.append(dict(game=g, day=a['day'], typ=typ, ea=a['e'], eb=b['e'], ya=a['y'], yb=b['y'], aa=a['ask'], ab=b['ask'], total=a['total']))
P = pd.DataFrame(rows)
crow = []
for day, d in k.groupby('day'):
    d = d.to_dict('records')
    for a, b in itertools.combinations(d, 2):
        if a['game'] != b['game']:
            crow.append(dict(game=day, day=day, typ='cross_game', ea=a['e'], eb=b['e'], ya=a['y'], yb=b['y'], aa=a['ask'], ab=b['ask'], total=np.nan))
C = pd.DataFrame(crow)
rng = np.random.default_rng(162)
def agg(d):
    g = d.assign(eab=d.ea * d.eb, es=d.ea + d.eb, yab=d.ya * d.yb, pab=d.aa * d.ab, one=1).groupby('game')[['eab', 'es', 'yab', 'pab', 'one']].sum()
    return g
def stat(s):
    N = s[..., 4]; return s[..., 0] / N - (s[..., 1] / (2 * N)) ** 2
def cov(d, B=4000):
    if len(d) == 0: return dict(n_pairs=0)
    g = agg(d); v = g.values; full = v.sum(0)
    i = rng.integers(0, len(g), (B, len(g))); bs = stat(v[i].sum(1))
    ys = np.r_[d.ya.values, d.yb.values]; ph_den = ys.var()
    return dict(n_pairs=len(d), games=len(g), days=int(d.day.nunique()), C=round(float(stat(full)), 5),
                ci=[round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5)],
                both=round(float(full[2] / full[4]), 4), prod_ask=round(float(full[3] / full[4]), 4),
                ratio_both_over_askprod=round(float(full[2] / full[3]), 4))
def diff(a, b, B=4000):
    ga, gb = agg(a), agg(b); games = sorted(set(ga.index) | set(gb.index))
    va = ga.reindex(games, fill_value=0).values; vb = gb.reindex(games, fill_value=0).values
    i = rng.integers(0, len(games), (B, len(games))); sa = va[i].sum(1); sb = vb[i].sum(1); ok = (sa[:, 4] > 0) & (sb[:, 4] > 0)
    d = (stat(np.where(sa[:, 4:5] > 0, sa, 1)) - stat(np.where(sb[:, 4:5] > 0, sb, 1)))[ok]
    return dict(na=len(a), nb=len(b), ga=int(a.game.nunique()), gb=int(b.game.nunique()), diff=round(float(stat(va.sum(0)) - stat(vb.sum(0))), 5),
                ci=[round(float(np.percentile(d, 2.5)), 5), round(float(np.percentile(d, 97.5)), 5)])
def win(d, s):
    if s == 'primary': return d[(d.day >= '2026-11-06') & (d.day <= '2026-11-27')]
    if s == 'early': return d[(d.day >= '2026-11-06') & (d.day <= '2026-11-16')]
    if s == 'late': return d[(d.day >= '2026-11-17') & (d.day <= '2026-11-27')]
    return d[d.day.isin(['2026-11-28', '2026-11-29'])]
W = ['primary', 'early', 'late', 'barred']
out = dict(n_legs=len(k), legs_with_side=int(k.ha.notna().sum()), legs_with_total=int(k.total.notna().sum()),
           pair_types=P.typ.value_counts().to_dict(), n_cross=len(C))
for typ in ['same_team', 'opp_team', 'same_player']:
    out[typ] = {s: cov(win(P[P.typ == typ], s)) for s in W}
out['control_cross_game'] = {s: cov(win(C, s)) for s in W}
st = P[(P.typ == 'same_team') & P.total.notna()]
med = float(win(st, 'primary').drop_duplicates('game').total.median()); out['total_median'] = med
out['H3_hiTot_minus_loTot_same_team'] = {s: diff(win(st[st.total >= med], s), win(st[st.total < med], s)) for s in W}
ot = P[(P.typ == 'opp_team') & P.total.notna()]
out['desc_hiTot_minus_loTot_opp_team'] = {s: diff(win(ot[ot.total >= med], s), win(ot[ot.total < med], s)) for s in W}
def verdict(c):
    lo, hi = c['ci']
    return 'CONFIRMED-ZERO' if lo >= -0.01 and hi <= 0.01 else 'POSITIVE' if lo > 0 else 'NEGATIVE' if hi < 0 else 'INCONCLUSIVE'
h3 = out['H3_hiTot_minus_loTot_same_team']
out['verdicts'] = dict(H1=verdict(out['same_team']['primary']), H2=verdict(out['opp_team']['primary']),
                       H3='PASS' if h3['primary']['ci'][0] > 0 and h3['early']['diff'] > 0 and h3['late']['diff'] > 0 else 'FAIL')
print(json.dumps(out, indent=1))
json.dump(out, open(f'{R}/research/strategy_lab/exp162_scout164_pair_corr_results.json', 'w'), indent=1)
