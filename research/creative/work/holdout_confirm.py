#!/usr/bin/env python3
"""Holdout confirmation (Dec 28-29, 2026) of frozen selective main-line rules, plus NHL points aligned-alt holdout tracking.
Holdout is used once, for confirmation only. Results from ESPN box summaries in data/raw/grading (read-only)."""
import pandas as pd, numpy as np, duckdb, json, glob, os, re, unicodedata
W = 'research/creative/work'

def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return ''
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', '', s); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return ' '.join(s.split())

# ---------- ESPN boxes ----------
nba_rows, nhl_rows, games = [], [], {}
for f in glob.glob('data/raw/grading/espn_nba_*.json') + glob.glob('data/raw/grading/box_nba_*.json'):
    try: d = json.load(open(f))
    except Exception: continue
    eid = os.path.basename(f).split('_')[-1][:-5]
    try:
        comp = d['header']['competitions'][0]
        if comp['status']['type']['name'] != 'STATUS_FINAL': continue
        sc = {c['homeAway']: (c['team']['abbreviation'], float(c['score'])) for c in comp['competitors']}
        games[('nba', eid)] = dict(home=sc['home'][0], away=sc['away'][0], hs=sc['home'][1], as_=sc['away'][1], date=comp['date'])
    except Exception:
        continue
    for tb in d.get('boxscore', {}).get('players', []):
        st = tb['statistics'][0]; labels = st['labels']
        for a in st.get('athletes', []):
            s = dict(zip(labels, a.get('stats', [])))
            def num(x):
                try: return float(x)
                except: return np.nan
            mins = num(s.get('MIN'))
            dnp = bool(a.get('didNotPlay')) or not (mins > 0)
            pts, reb, ast = num(s.get('PTS')), num(s.get('REB')), num(s.get('AST'))
            th = s.get('3PT', '')
            threes = num(str(th).split('-')[0]) if th else np.nan
            nba_rows.append(dict(event_id=eid, pn=norm(a['athlete']['displayName']), minutes=mins, dnp=dnp, points=pts, rebounds=reb, assists=ast, threes=threes,
                                 pra=(pts + reb + ast) if pd.notna(pts) else np.nan))
for f in glob.glob('data/raw/grading/espn_nhl_*.json'):
    try: d = json.load(open(f))
    except Exception: continue
    eid = os.path.basename(f).split('_')[-1][:-5]
    try:
        comp = d['header']['competitions'][0]
        if comp['status']['type']['name'] not in ('STATUS_FINAL', 'STATUS_FINAL_OT', 'STATUS_FINAL_SO'): 
            if not comp['status']['type'].get('completed'): continue
        sc = {c['homeAway']: (c['team']['abbreviation'], float(c['score'])) for c in comp['competitors']}
        games[('nhl', eid)] = dict(home=sc['home'][0], away=sc['away'][0], hs=sc['home'][1], as_=sc['away'][1], date=comp['date'])
    except Exception:
        continue
    for tb in d.get('boxscore', {}).get('players', []):
        for grp in tb.get('statistics', []):
            labels = grp.get('labels') or grp.get('names')
            for a in grp.get('athletes', []):
                s = dict(zip(labels, a.get('stats', [])))
                try: g = float(s.get('G', 0)); aa = float(s.get('A', 0))
                except: continue
                toi = s.get('TOI', '0:00')
                nhl_rows.append(dict(event_id=eid, name=a['athlete']['displayName'], pn=norm(a['athlete']['displayName']), goals=g, points=g + aa, toi=toi))
NB = pd.DataFrame(nba_rows).drop_duplicates(['event_id', 'pn'])
HB = pd.DataFrame(nhl_rows).drop_duplicates(['event_id', 'pn'])
print('espn nba games', sum(1 for k in games if k[0] == 'nba'), 'nhl games', sum(1 for k in games if k[0] == 'nhl'), 'nba rows', len(NB), 'nhl rows', len(HB), flush=True)

# ---------- holdout ladder snapshots ----------
L = pd.read_parquet(f'{W}/ladder_snapshots.parquet')
L['start'] = pd.to_datetime(L.start_utc, utc=True, format='ISO8601')
L['fetch'] = pd.to_datetime(L.fetched_at, utc=True, format='ISO8601')
L['slate'] = (L.start - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
L = L[L.slate.isin(['2026-12-28', '2026-12-29']) & (L.fetch <= L.start - pd.Timedelta(minutes=5))].copy()
L = L.sort_values('fetch').groupby('ticker').tail(1)
parts = L.ticker.str.split('-')
L['game_code'] = parts.str[1]; L['subj'] = parts.str[2]
L['pn'] = L.player.map(norm)
STAT = {'PTS': 'pts', 'REB': 'reb', 'AST': 'ast', '3PT': '3pt', 'PRA': 'pra', 'GOAL': 'goal', 'PASSYDS': 'passyds', 'RECYDS': 'recyds', 'RSHYDS': 'rshyds', 'REC': 'rec'}
def mtype(series):
    s = series.replace('PROT', '')
    for k in ['TEAMTOTAL', 'SPREAD', 'TOTAL', 'GAME']:
        if s.endswith(k): return k.lower()
    for k, v in STAT.items():
        if s.endswith(k): return 'prop_' + v
    return s
L['mtype'] = L.series.map(mtype)
L['k'] = np.where(L.mtype.str.startswith('prop'), pd.to_numeric(parts.str[-1], errors='coerce'), L.floor_strike)
L['yes_mid'] = (L.yes_bid + L.yes_ask) / 2
L['team'] = np.where(L.mtype.isin(['spread', 'teamtotal']), L.subj.str.extract(r'^([A-Z]+)')[0], '')
L['event_id'] = L.event_id.astype(str)
L['grp'] = np.where(L.mtype.str.startswith('prop'), L.series + '|' + L.event_id + '|' + L.pn,
            np.where(L.mtype.isin(['spread', 'teamtotal']), L.series + '|' + L.event_id + '|' + L.team, L.series + '|' + L.event_id))
print('holdout tickers', len(L), L.groupby(['league', 'slate']).size().to_dict(), flush=True)

NBA_STAT = {'prop_pts': 'points', 'prop_reb': 'rebounds', 'prop_ast': 'assists', 'prop_3pt': 'threes', 'prop_pra': 'pra'}
nb_idx = {(e, p): i for i, (e, p) in enumerate(zip(NB.event_id, NB.pn))}
HB['last'] = HB.name.map(lambda s: norm(str(s).split(' ')[-1])); HB['fi'] = HB.name.str[0].str.lower()
ALIAS = {'TB': 'TBL', 'NJ': 'NJD', 'LA': 'LAK', 'SJ': 'SJS', 'UTAH': 'UTA', 'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP', 'WSH': 'WAS'}
def grade(r):
    g = games.get((r.league, r.event_id))
    if g is None: return np.nan, None
    if r.league == 'nba' and r.mtype.startswith('prop'):
        i = nb_idx.get((r.event_id, r.pn))
        if i is None: return 0.0, False
        b = NB.iloc[i]
        if b.dnp: return 0.0, False
        return float(b[NBA_STAT[r.mtype]]), True
    if r.league == 'nhl' and r.mtype.startswith('prop'):
        bg = HB[HB.event_id == r.event_id]
        last = r.pn.split(' ')[-1]
        c = bg[(bg.fi == r.pn[:1]) & (bg['last'] == last)]
        if len(c) == 0:
            c = bg[(bg.fi == r.pn[:1]) & bg['last'].map(lambda s: s in r.pn)]
        if len(c) == 0: return 0.0, False
        return float(c.iloc[0]['points' if r.mtype == 'prop_pts' else 'goals']), True
    if r.mtype == 'total':
        return g['hs'] + g['as_'], None
    if r.mtype == 'spread':
        t = ALIAS.get(r.team, r.team)
        h, a = ALIAS.get(g['home'], g['home']), ALIAS.get(g['away'], g['away'])
        if t == h: return g['hs'] - g['as_'], None
        if t == a: return g['as_'] - g['hs'], None
    return np.nan, None

act = [grade(r) for r in L.itertuples()]
L['actual'] = [a for a, _ in act]; L['played'] = [p for _, p in act]
L = L[L.actual.notna() & L.k.notna()].copy()
L['yes_win'] = np.where(L.mtype.str.startswith('prop'), L.actual >= L.k, L.actual > L.k)
print('graded holdout tickers', len(L), L.groupby(['league', 'slate']).size().to_dict(), flush=True)

L['d50'] = (L.yes_mid - 0.5).abs()
M = L.sort_values('d50').groupby('grp').head(1).copy()
M['mkt_dir'] = np.sign(M.yes_mid - 0.5)
M['out'] = np.where(M.yes_win, 1, -1)
M = M[M.mkt_dir != 0]
M['fav_ok'] = (M.mkt_dir == M.out).astype(int)
M['fav_strength'] = M.d50
M['sport'] = M.league; M['market'] = M.mtype
M.to_parquet(f'{W}/holdout_mainline_groups.parquet')
print(M.groupby(['sport', 'market']).fav_ok.agg(['size', 'mean']).round(3).to_string(), flush=True)

# ---------- frozen rules ----------
rules = json.load(open(f'{W}/selective_rules_frozen.json'))
def cluster_ci(d, col='fav_ok', cluster='event_id'):
    n = len(d)
    if n == 0: return (np.nan, np.nan, np.nan)
    p = d[col].mean()
    gs = (d[col] - p).groupby(d[cluster]).sum(); Gc = len(gs)
    se = np.sqrt((gs ** 2).sum() * Gc / (Gc - 1)) / n if Gc > 1 else np.nan
    return (p, p - 1.96 * se, p + 1.96 * se)
res = []
for ru in rules:
    d = M[(M.sport == ru['sport']) & (M.market == ru['market'])]
    if ru.get('thr') is not None:
        d = d[d.fav_strength >= ru['thr']]
    p, lo, hi = cluster_ci(d)
    res.append(dict(**ru, holdout_n=len(d), holdout_games=int(d.event_id.nunique()), holdout_acc=p, holdout_lo=lo, holdout_hi=hi,
                    per_slate=len(d) / max(d.slate.nunique(), 1)))
HR = pd.DataFrame(res)
HR.to_csv(f'{W}/selective_holdout_results.csv', index=False)
print(HR.round(3).to_string(), flush=True)

# ---------- NHL points aligned-alt signal on holdout ----------
# model lean: nhl_points_v2 mean vs main line; aligned alt = leg direction equals lean; band ask 0.85-0.95
f = pd.read_parquet(f'{W}/forecasts.parquet')
f = f[(f.model == 'nhl_points_v2') & f['mean'].notna()].copy()
f['lock'] = pd.to_datetime(f.locked_at, utc=True, format='ISO8601')
f['start_'] = pd.to_datetime(f.start_utc, utc=True, format='ISO8601')
f = f[f.lock < f.start_]
f['pn'] = f.player.map(norm); f['event_id'] = f.event_id.astype(str)
f = f.sort_values('lock').groupby(['event_id', 'pn']).tail(1).set_index(['event_id', 'pn'])
P = L[(L.league == 'nhl') & (L.mtype == 'prop_pts')].copy()
gm = M[(M.league == 'nhl') & (M.mtype == 'prop_pts')][['grp', 'k', 'yes_mid']].rename(columns={'k': 'k_main', 'yes_mid': 'main_mid'})
P = P.merge(gm, on='grp', how='inner')
P['model_mean'] = [f.loc[(e, p), 'mean'] if (e, p) in f.index else np.nan for e, p in zip(P.event_id, P.pn)]
P['lean'] = P.model_mean - (P.k_main - 0.5)
sides = []
for side in ['yes', 'no']:
    s = P.copy(); s['side'] = side
    s['price'] = s.yes_ask if side == 'yes' else s.no_ask
    s['win'] = s.yes_win if side == 'yes' else ~s.yes_win
    s['dir'] = 1 if side == 'yes' else -1
    sides.append(s)
Sd = pd.concat(sides)
Sd = Sd[(Sd.price >= 0.85) & (Sd.price <= 0.95) & Sd.lean.notna() & (Sd.lean != 0) & (Sd.k != Sd.k_main)]
Sd['aligned'] = np.sign(Sd.lean) == Sd.dir
out = {}
for name, d in [('aligned', Sd[Sd.aligned]), ('opposed', Sd[~Sd.aligned])]:
    if len(d) == 0: out[name] = dict(n=0); continue
    gap = d.win.astype(float) - d.price
    gs = gap.groupby(d.event_id).sum() - gap.mean() * gap.groupby(d.event_id).count()
    Gc = len(gs); se = np.sqrt((gs ** 2).sum() * Gc / (Gc - 1)) / len(d) if Gc > 1 else np.nan
    out[name] = dict(n=len(d), games=Gc, hit=float(d.win.mean()), price=float(d.price.mean()), gap=float(gap.mean()), lo=float(gap.mean() - 1.96 * se), hi=float(gap.mean() + 1.96 * se))
json.dump(out, open(f'{W}/nhl_points_aligned_holdout.json', 'w'), indent=1)
print('NHL points aligned holdout', json.dumps(out), flush=True)
Sd.to_parquet(f'{W}/nhl_points_holdout_sides.parquet')
print('done', flush=True)
