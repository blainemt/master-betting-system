"""Point-in-time quote store for historical evaluation.

Flattens odds_hist.eval.contracts(include_quotes=True) into one row per (contract, book) with the
book's latest quote <= start-5min, joined to the realized outcome. Cached to data/engine/quotes_<lg>.pkl.
Outcomes are attached only for grading; nothing here is a feature."""
import sqlite3
from pathlib import Path
import pandas as pd
from odds_hist import eval as oh

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
CACHE = DATA / 'engine'
SPORT = {'nba': 'basketball_nba', 'nhl': 'icehockey_nhl', 'nfl': 'americanfootball_nfl'}
MARKETS = {lg: list(oh.STATS[lg]) for lg in SPORT}


def season(date, lg, gid=None):
    if lg == 'nfl' and gid:
        return int(str(gid)[:4])
    y, m = int(date[:4]), int(date[5:7])
    return y - (m < 7)


def quotes(lg, refresh=False):
    fp = CACHE / f'quotes_{lg}.pkl'
    if fp.exists() and not refresh:
        return pd.read_pickle(fp)
    CACHE.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / 'odds_hist.db')
    mk = [m for m in MARKETS[lg] if m != 'player_points_rebounds_assists']
    matched, modal, _ = oh.contracts(db, DATA, SPORT[lg], mk, include_quotes=True)
    modal_keys = {(r['event_id'], r['market'], r['pid'], r['line']) for r in modal}
    rows = []
    for r in matched:
        key = (r['event_id'], r['market'], r['pid'], r['line'])
        for q in r['quotes']:
            if q['over_price'] is None or q['under_price'] is None:
                continue
            rows.append(dict(event_id=r['event_id'], market=r['market'], pid=r['pid'], player=r['player'], gid=r['gid'],
                             date=r['date'], season=season(r['date'], lg, r['gid']), line=r['line'], actual=r['actual'],
                             y=r['y'], modal=key in modal_keys, book=q['book'], snapshot_ts=q['snapshot_ts'],
                             commence=q['commence_time'], over_dec=oh.decimal(q['over_price']),
                             under_dec=oh.decimal(q['under_price'])))
    d = pd.DataFrame(rows)
    d['p_over_nv'] = (1 / d.over_dec) / (1 / d.over_dec + 1 / d.under_dec)
    d.to_pickle(fp)
    return d
