"""Median-book decimal prices for NHL modal prop contracts (odds_hist.db, no API calls)."""
import sqlite3, numpy as np, pandas as pd
from odds_hist.eval import contracts, decimal
from models.nhl_situ.parse import ROOT, CACHE
from pathlib import Path

def build():
    root = Path(ROOT); db = sqlite3.connect(root / 'odds_hist.db')
    rows, modal, _ = contracts(db, root, 'icehockey_nhl', ['player_shots_on_goal', 'player_points'], include_quotes=True)
    out = []
    for r in rows:
        q = r['quotes']
        out.append(dict(event_id=r['event_id'], market=r['market'], pid=str(r['pid']), line=r['line'],
                        med_over=float(np.median([decimal(x['over_price']) for x in q])),
                        med_under=float(np.median([decimal(x['under_price']) for x in q])),
                        best_over=max(decimal(x['over_price']) for x in q), best_under=max(decimal(x['under_price']) for x in q),
                        first_snapshot=min(x['snapshot_ts'] for x in q), last_snapshot=max(x['snapshot_ts'] for x in q)))
    d = pd.DataFrame(out); d.to_pickle(f'{CACHE}/prop_prices.pkl'); return d

if __name__ == '__main__':
    d = build(); print(len(d)); print(d.describe())
