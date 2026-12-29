"""Contract panel: R2 modal NBA contracts (latest valid >=5-min-pregame quote per book/strike,
one modal strike per player/event/market) + projection v4 mean/dispersion + situational features.
Copies the needed fields from the edge-lab R2 cache into data/nba_factors (read-only on the source)."""
import glob, pickle
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats as st
from odds_hist.eval import decimal

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'data/nba_factors'
STAT = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}


def contracts():
    p = OUT/'contracts.pkl'
    if p.exists(): return pd.read_pickle(p)
    f = sorted(glob.glob(str(ROOT/'research/edge_lab/cache/r2-sport-nba-*.pickle')), key=lambda x: Path(x).stat().st_mtime)[-1]
    rows, _, _ = pickle.loads(Path(f).read_bytes())
    out = []
    for r in rows:
        if not r.get('graded', True) or r['market'] not in STAT: continue
        q = r['quotes']
        od = sorted(decimal(x['over_price']) for x in q); ud = sorted(decimal(x['under_price']) for x in q)
        out.append(dict(event_id=r['event_id'], market=r['market'], gid=str(r['gid']), pid=str(r['pid']), player=r['player'], line=r['line'],
                        actual=r['actual'], y=r['y'], season=r['season'], date=r['date'], books=len(q), market_p=r['market_p'],
                        over_med=od[(len(od)-1)//2], under_med=ud[(len(ud)-1)//2], over_best=od[-1], under_best=ud[-1],
                        quote_books=[x['book'] for x in q], source=Path(f).name))
    d = pd.DataFrame(out); d.to_pickle(p); return d


def nb_over(mu, alpha, line):
    """P(X > line) for NB with var = mu + alpha mu^2 (Poisson when alpha<=1e-6)."""
    k = np.floor(line)
    mu = np.maximum(mu, 1e-6)
    out = np.empty(len(mu))
    po = alpha <= 1e-6
    out[po] = st.poisson.sf(k[po], mu[po])
    r = 1/np.maximum(alpha[~po], 1e-6); pp = r/(r + mu[~po])
    out[~po] = st.nbinom.sf(k[~po], r, pp)
    return out


def v4():
    parts = []
    for mk, stat in STAT.items():
        s = pd.read_pickle(ROOT/f'data/projection_cache/nba_{stat}_scored.pkl')
        s = s[['gid', 'pid', 'mu', 'alpha', 'sigma', 'block']].drop_duplicates(['gid', 'pid'])
        s['market'] = mk; parts.append(s)
    v = pd.concat(parts); v['gid'] = v.gid.astype(str); v['pid'] = v.pid.astype(str)
    return v


def build():
    c = contracts()
    c = c.merge(v4(), on=['gid', 'pid', 'market'], how='left')
    m = c.mu.notna()
    c['p_v4'] = np.nan
    c.loc[m, 'p_v4'] = nb_over(c.loc[m, 'mu'].values, c.loc[m, 'alpha'].values, c.loc[m, 'line'].values)
    # conditional on non-push for integer lines
    integer = (c.line % 1 == 0)
    if integer.any():
        k = c.loc[m & integer, 'line'].values
        pe = nb_over(c.loc[m & integer, 'mu'].values, c.loc[m & integer, 'alpha'].values, k - 1) - c.loc[m & integer, 'p_v4'].values
        c.loc[m & integer, 'p_v4'] = c.loc[m & integer, 'p_v4'].values/np.maximum(1 - pe, 1e-6)
    f = pd.read_pickle(OUT/'player_features.pkl')
    f = f.drop(columns=[x for x in ('date', 'season') if x in f.columns])
    c = c.merge(f, on=['gid', 'pid'], how='left', suffixes=('', '_f'))
    return c


if __name__ == '__main__':
    c = build()
    print(c.shape)
    print(c.groupby(['market', 'season']).agg(n=('y', 'size'), v4=('mu', lambda x: x.notna().mean()), feat=('min_ewm10', lambda x: x.notna().mean()), pbp=('t_comeback', lambda x: x.notna().mean())))
