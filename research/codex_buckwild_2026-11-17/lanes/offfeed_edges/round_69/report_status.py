"""Plain-English status of offfeed paper tests -> results/STATUS.md (refreshed every ~6 h by offfeed_loop.sh)."""
import pandas as pd, json
import sqlite3, datetime as dt, os
HERE = os.path.dirname(os.path.abspath(__file__))
def db():
    c = sqlite3.connect("file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro", uri=True, timeout=5)
    c.execute("pragma query_only=on")
    return c
c = db(); p = pd.read_sql('select * from paper', c); L = [f'# Off-feed paper status — {dt.datetime.now().strftime("%b %d %Y %I:%M %p")} PT (paper only)\n']
def clv(row):
    r = c.execute("select yes_bid, yes_ask from kalshi_ladder k join games g on g.game_id=? where k.ticker=? and k.captured_utc < replace(g.kickoff_utc,'Z',':00Z') order by k.captured_utc desc limit 1", (row.game_id, row.ticker)).fetchone()
    if not r or r[0] is None: return None
    m = (r[0] + r[1]) / 2; return ((1 - m) if row.side == 'no' else m) - row.price
for h, name in [('W1e', 'EARLY windy unders (~1 day before)'), ('W1e2', 'EARLY windy unders, stadium-adjusted wind'), ('W1a2', 'Windy unders, stadium-adjusted wind'), ('W1a', 'Windy-game unders (main line, NO at ask+fee)'), ('W1b', 'Calm-game unders (control)'), ('W1c', 'Windy-game overs (control)'), ('W1m', 'Wind shadow model rungs'),
                ('S1eP', 'EARLY scorekeeper picks (night before)'), ('S1P', 'Scorekeeper picks (beat ask+fee by 2c)'), ('N1b', 'Bet-before-the-move (teammate YES after OUT news)')]:
    d = p[p.hyp == h]; g = d[d.result.notna()]
    cl = [x for x in (clv(r) for r in d.itertuples()) if x is not None] if h[:2] in ('W1', 'S1') else []
    L.append(f'- {name}: {len(d)} tickets, {len(g)} graded' + (f', record {int((g.pnl > 0).sum())}-{int((g.pnl <= 0).sum())}, P&L {g.pnl.sum():+.2f} per contract (ROI {100 * g.pnl.sum() / (g.price.sum()):+.1f}%)' if len(g) else '') + (f'; avg price move after entry {100 * sum(cl) / len(cl):+.1f}c' if cl else ''))
s = p[p.hyp.isin(['S1L', 'S1eL']) & p.result.notna()]
if len(s):
    import numpy as np
    y = (s.result == 'yes').astype(float); ll = lambda q: -np.mean(y * np.log(q.clip(.005, .995)) + (1 - y) * np.log((1 - q).clip(.005, .995)))
    L.append(f'- Scorekeeper log-loss test: {len(s)} graded rungs, {s.game_id.nunique()} games; log-loss adjusted {ll(s.model_p):.4f} vs market mid {ll(s.mid_p):.4f} (lower is better; need >=150 legs)')
w = pd.read_sql('select count(distinct game_id) n, count(*) caps from wind_forecast', c).iloc[0]
L.append(f'- Wind captures: {int(w.caps)} forecasts across {int(w.n)} outdoor games')
open(os.path.join(HERE, 'results', 'STATUS.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
