"""Shared Kalshi 2026 helpers: market -> player-game matching, candle loading (candles2 parquet with OHLC, or legacy jsonl closes)."""
import os, json, glob, unicodedata, math, numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
MON = {m: i + 1 for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'])}
def nrm(s): return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c)).lower().replace('.', '').replace("'", '').replace('-', ' ').replace(' jr', '').replace(' sr', '').replace(' ii', '').strip()
def taker_fee(p): return math.ceil(round(0.07 * p * (1 - p) * 100, 6)) / 100            # engine/venue.py kalshi_cost formula
def maker_fee(p, coef): return 0.0 if coef == 0 else math.ceil(round(coef * p * (1 - p) * 100, 6)) / 100
def people(who):
    g = pd.read_parquet(f'{D}/games/2026.parquet')[['game_pk', 'official_date', 'game_utc']]
    if who == 'pit':
        x = pd.read_parquet(f'{D}/box_pit/2026.parquet'); x = x[x.is_starter == 1]
    else:
        x = pd.read_parquet(f'{D}/box_bat/2026.parquet')
        if who == 'bat': x = x[x.starter == 1]          # 'bat_all' = every batter who appeared (DNP markets settle 'scalar' and are excluded)
    x = x[['game_pk', 'player_id', 'name']].merge(g, on='game_pk'); x['nn'] = x.name.map(nrm)
    x['ts'] = (pd.to_datetime(x.game_utc, utc=True) - pd.Timestamp('1970-01-01', tz='UTC')).dt.total_seconds().astype('int64')
    return x.reset_index(drop=True)
def match(series, who):
    """Settled yes/no markets of a series joined to (game_pk, player_id, start ts, rung k)."""
    pp = people(who); idx = pp.groupby(['official_date', 'nn']).indices
    m = pd.read_parquet(f'{D}/kalshi/{series}_settled.parquet', columns=['ticker', 'event_ticker', 'title', 'result']); m = m[m.result.isin(['yes', 'no'])]
    out = []
    for r in m.itertuples():
        ev = r.event_ticker.split('-')[1]; d = f"20{ev[:2]}-{MON[ev[2:5]]:02d}-{ev[5:7]}"
        ii = idx.get((d, nrm(r.title.split(':')[0])))
        if ii is None: continue
        s = pp.iloc[ii]
        if len(s) > 1:
            et = pd.Timestamp(f'{d} {ev[7:9]}:{ev[9:11]}', tz='America/New_York').timestamp(); s = s.iloc[[int(np.argmin(abs(s.ts - et)))]]
        s = s.iloc[0]; out.append((r.ticker, s.game_pk, s.player_id, int(s.ts), d, int(r.ticker.rsplit('-', 1)[1]), int(r.result == 'yes')))
    return pd.DataFrame(out, columns=['ticker', 'game_pk', 'player_id', 'start', 'date', 'k', 'yes'])
def candles(series):
    fs = glob.glob(f'{D}/kalshi/candles2/{series}/*.parquet')
    if fs: return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True).dropna(subset=['ts'])
    rows = []
    for ln in open(f'{D}/kalshi/candles_{series}.jsonl'):
        o = json.loads(ln)
        for c in o['c']: rows.append(dict(ticker=o['t'], ts=c['ts'], bid=None if c['bid'] is None else float(c['bid']), ask=None if c['ask'] is None else float(c['ask'])))
    return pd.DataFrame(rows)
