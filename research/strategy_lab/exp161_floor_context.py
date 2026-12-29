"""Exp 161: scout-162 (pregame blowout/spread side) + scout-170 (B2B) on NBA YES model>=.80 legs. Prereg exp161_PREREG_scout162_170_floor_context.md."""
import json, sqlite3, numpy as np, pandas as pd
R = '/workspace/master-betting'
K = pd.read_parquet(f'{R}/research/mass_search/data/k_legs.parquet')
k = K[(K.league == 'nba') & (K.side == 'yes') & (K.model_p >= .80)].copy()
n0 = len(k); k = k[k.y.isin([0, 1])].copy(); n_bin = len(k)
con = sqlite3.connect(f'file:{R}/data/game_lines.db?mode=ro', uri=True)
ev = pd.read_sql("select event_key key, source_event_id eid, home, away from game_events where sport='NBA'", con)
ln = pd.read_sql("select event_key key,line,fetched_at,notes from game_lines where sport='NBA' and market='spread' and closing_status='observed_pregame' and line is not null", con)
ln['start'] = ln.notes.map(lambda x: json.loads(x).get('start_utc'))
ln = ln[pd.to_datetime(ln.fetched_at, utc=True, format='ISO8601') < pd.to_datetime(ln.start, utc=True, format='ISO8601')]
ln = ln.sort_values('fetched_at').groupby('key').tail(1)[['key', 'line']]
sp = ev.merge(ln, on='key'); sp['eid'] = sp.eid.astype(str)
k['eid'] = k.event_id.astype(str).str.replace(r'\.0$', '', regex=True)
k = k.merge(sp[['eid', 'line', 'home', 'away']], on='eid', how='left')
def side(t):
    p = t.split('-'); teams = p[1][7:]; code = p[2]
    for a in (3, 2, 4):
        aw, hm = teams[:a], teams[a:]
        if len(hm) < 2: continue
        if code.startswith(aw) and not code.startswith(hm): return 'away'
        if code.startswith(hm) and not code.startswith(aw): return 'home'
    return None
k['ha'] = k.ticker.map(side)
n_spread = k.line.notna().sum(); n_side = k.ha.notna().sum()
k['ts'] = np.where(k.ha == 'home', k.line, -k.line)
k.loc[k.ha.isna() | k.line.isna(), 'ts'] = np.nan
k['bucket'] = np.select([k.ts <= -8, k.ts >= 8, k.ts.abs() < 8], ['BIG_FAV', 'BIG_DOG', 'REST'], None)
k['fee'] = 0.07 * k.ask * (1 - k.ask); k['r'] = k.y - k.ask - k.fee; k['cal'] = k.y - k.model_p
# sanity: favorite side should hit spread sign with home name check on a sample
chk = k[k.ha.notna() & k.home.notna()].drop_duplicates('eid').head(8)[['ticker', 'ha', 'home', 'away', 'line', 'ts']]
print(chk.to_string())
rng = np.random.default_rng(161)
def bootdiff(a, b, col, B=4000):
    if len(a) == 0 or len(b) == 0: return dict(na=len(a), nb=len(b))
    ga = a.groupby('game')[col].agg(['sum', 'size']); gb = b.groupby('game')[col].agg(['sum', 'size'])
    games = sorted(set(ga.index) | set(gb.index)); ga = ga.reindex(games, fill_value=0); gb = gb.reindex(games, fill_value=0)
    i = rng.integers(0, len(games), (B, len(games)))
    na_ = ga['size'].values[i].sum(1); nb_ = gb['size'].values[i].sum(1); ok = (na_ > 0) & (nb_ > 0)
    d = (ga['sum'].values[i].sum(1) / np.maximum(na_, 1) - gb['sum'].values[i].sum(1) / np.maximum(nb_, 1))[ok]
    return dict(na=len(a), ga=int(a.game.nunique()), da=int(a.day.nunique()), nb=len(b), gb=int(b.game.nunique()),
                mean_a=round(float(a[col].mean()), 4), mean_b=round(float(b[col].mean()), 4),
                hit_a=round(float(a.y.mean()), 3), ask_a=round(float(a.ask.mean()), 3), model_a=round(float(a.model_p.mean()), 3),
                diff=round(float(a[col].mean() - b[col].mean()), 4),
                ci=[round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)],
                p_le0=round(float((d <= 0).mean()), 4), p_ge0=round(float((d >= 0).mean()), 4))
prim = k[(k.day >= '2026-11-06') & (k.day <= '2026-11-27')]; bar = k[k.day.isin(['2026-11-28', '2026-11-29'])]
S = {'primary': prim, 'early': prim[prim.day <= '2026-11-16'], 'late': prim[prim.day >= '2026-11-17'], 'barred': bar}
out = dict(counts=dict(n_yes_m80=n0, binary=n_bin, with_spread=int(n_spread), with_side=int(n_side),
                       bucket=prim.bucket.value_counts(dropna=False).to_dict(), rest=prim.rest.value_counts(dropna=False).to_dict()))
print(out['counts'])
tests = {'BIG_DOG-REST': (lambda d: d[d.bucket == 'BIG_DOG'], lambda d: d[d.bucket == 'REST']),
         'BIG_FAV-REST': (lambda d: d[d.bucket == 'BIG_FAV'], lambda d: d[d.bucket == 'REST']),
         'B2B-NOT': (lambda d: d[d.rest == 0], lambda d: d[d.rest >= 1])}
for col in ('r', 'cal'):
    for name, (fa, fb) in tests.items():
        key = f'{col}:{name}'; out[key] = {s: bootdiff(fa(d), fb(d), col) for s, d in S.items()}
        print(key, json.dumps(out[key]))
# descriptive by bucket (primary)
out['desc'] = prim.groupby('bucket').agg(n=('y', 'size'), games=('game', 'nunique'), hit=('y', 'mean'), ask=('ask', 'mean'), model=('model_p', 'mean'), r=('r', 'mean')).round(4).reset_index().to_dict('records')
print(out['desc'])
json.dump(out, open(f'{R}/research/strategy_lab/exp161_floor_context_results.json', 'w'), indent=1, default=str)
