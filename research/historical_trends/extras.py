"""Extra preregistered checks: NFL18 key numbers (descriptive) and contrarian fade-the-public on 2026-27 Action Network splits (LIVE only)."""
import os, json, sqlite3, numpy as np, pandas as pd
from scipy.stats import chi2_contingency
import trends as T
H = os.path.dirname(os.path.abspath(__file__)); out = {}
g = pd.read_parquet(os.path.join(H, 'data', 'games_nfl.parquet')); g = g[g.season <= 2025]
g['m'] = (g.hs - g.as_).abs(); g['era'] = g.season.map(lambda s: T.era(s, 'nfl'))
kn = {}
for e in ('OLD', 'MODERN', 'HOLDOUT'):
    x = g[g.era == e]; kn[e] = dict(n=len(x), m3=float((x.m == 3).mean()), m7=float((x.m == 7).mean()), m6=float((x.m == 6).mean()), m4=float((x.m == 4).mean()), m1=float((x.m == 1).mean()))
x = g[g.era.isin(['OLD', 'MODERN'])]
for k in (3, 7):
    ct = pd.crosstab(x.era, x.m == k); kn[f'chi2_p_margin{k}'] = float(chi2_contingency(ct)[1])
out['NFL18_key_numbers'] = kn
# fade the public (LIVE 2026-27), moneyline, side with >= 65% of tickets
c = sqlite3.connect('file:/workspace/master-betting/research/firecrawl_sources/fc_signals.db?mode=ro', uri=True)
q = pd.read_sql("select sport, game_key, side, pct_bets, pct_money, raw, tip_time from consensus where source='actionnetwork_close' and market='moneyline' and sport in ('nba','nhl')", c)
q = q.drop_duplicates(['game_key', 'side']); q['odds'] = q.raw.map(lambda r: json.loads(r).get('odds'))
AL = {'gs': 'gsw', 'ny': 'nyk', 'sa': 'sas', 'no': 'nop', 'utah': 'uta', 'wsh': 'was', 'nj': 'njd', 'tb': 'tbl', 'la': 'lak', 'sj': 'sjs', 'lv': 'vgk', 'vgs': 'vgk'}
res = {}
for sp in ('nba', 'nhl'):
    e = pd.read_parquet(os.path.join(H, 'data', f'games_{sp}.parquet')); e = e[e.season == 2026]
    e['k'] = sp + ':' + e.date.dt.strftime('%Y-%m-%d') + ':' + e.away.str.lower().map(lambda a: AL.get(a, a)) + '@' + e.home.str.lower().map(lambda a: AL.get(a, a))
    rows = []
    for gk, gg in q[q.sport == sp].groupby('game_key'):
        if len(gg) != 2: continue
        h = gg[gg.side == 'home'].iloc[0]; a = gg[gg.side == 'away'].iloc[0]
        kk = gk.split(':'); key = f"{sp}:{kk[1]}:{AL.get(kk[2].split('@')[0], kk[2].split('@')[0])}@{AL.get(kk[2].split('@')[1], kk[2].split('@')[1])}"
        m = e[e.k == key]
        if not len(m): continue
        m = m.iloc[0]; hw = float(m.hs > m.as_)
        pub = 'home' if h.pct_bets >= 65 else ('away' if a.pct_bets >= 65 else None)
        if pub is None or h.odds is None or a.odds is None: continue
        fade = a if pub == 'home' else h; other = h if pub == 'home' else a
        won = (1 - hw) if pub == 'home' else hw
        p1, p2 = T.amer_p(fade.odds), T.amer_p(other.odds); fair = p1 / (p1 + p2)
        rows.append(dict(won=won, profit=float(T.payout(fade.odds)) if won else -1.0, edge=won - fair))
    r = pd.DataFrame(rows)
    res[sp] = dict(matched_games=len(r), win_rate=float(r.won.mean()) if len(r) else None, roi=float(r.profit.mean()) if len(r) else None,
                   edge=float(r.edge.mean()) if len(r) else None, p=float(T.pval(r.edge.mean() / (r.edge.std() / np.sqrt(len(r))))) if len(r) > 20 else None)
out['FADE_PUBLIC_live_2026_27_ml_65pct'] = res
json.dump(out, open(os.path.join(H, 'results', 'extras.json'), 'w'), indent=1); print(json.dumps(out, indent=1))
