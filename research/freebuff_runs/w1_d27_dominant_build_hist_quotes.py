#!/usr/bin/env python3
"""W1-D27: extract strictly-pregame real Kalshi game-market quotes from local
public candlestick caches for dates <= 2026-12-02 (panel_legs covers 2026-12-03..26).
Read-only inputs; outputs compact parquet inside research/freebuff_runs/w1_d27_dominant_work/.
"""
import os, re, json, gzip, math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting/'
WORK = ROOT + 'research/freebuff_runs/w1_d27_dominant_work/'
MRW = ROOT + 'research/freebuff_runs/matchup_rating_work/'
ET = ZoneInfo('America/New_York')
CUTOFF = '2026-12-02'  # panel_legs starts 2026-12-03

MON = {m: i + 1 for i, m in enumerate(
    ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}

pat = re.compile(
    r'^(?:ig_|cd1_)?(KX(?:NHL|NBA|NFL)(?:GAME|SPREAD))-(\d{2})([A-Z]{3})(\d{2})'
    r'([A-Z0-9]+?)(?:-([A-Z0-9]+))?(?:_(\d+))?\.json(?:\.gz)?$')

def et_date_from_utc(s):
    x = str(s).strip().replace('Z','+00:00')
    dt = datetime.fromisoformat(x)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ET).date().isoformat()

def parse_candles(path):
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt') as fh:
        data = json.load(fh)
    out = []
    if isinstance(data, dict) and 'candlesticks' in data:
        ticker = data.get('ticker')
        rows = []
        for c in data['candlesticks']:
            try:
                ts = int(c.get('end_period_ts'))
                bid = float(c['yes_bid']['close_dollars'])
                ask = float(c['yes_ask']['close_dollars'])
                rows.append((ts, bid, ask))
            except Exception:
                continue
        return ticker, rows
    if isinstance(data, dict):
        # ticker -> list format (rare)
        tk = next(iter(data.keys())) if data else None
        rows = []
        for c in (data.get(tk) or []):
            try:
                if isinstance(c, dict):
                    if 'yes_bid' in c:
                        ts = int(c.get('end_period_ts') or c.get('ts'))
                        bid = float(c['yes_bid'].get('close_dollars'))
                        ask = float(c['yes_ask'].get('close_dollars'))
                    else:
                        ts = int(c.get('ts')); bid = float(c.get('bid')); ask = float(c.get('ask'))
                else:
                    ts, bid, ask = int(c[0]), float(c[1]), float(c[2])
                rows.append((ts, bid, ask))
            except Exception:
                continue
        return tk, rows
    if isinstance(data, list):
        rows = []
        for c in data:
            try:
                if isinstance(c, dict):
                    ts = int(c.get('ts') if c.get('ts') is not None else c.get('end_period_ts'))
                    if 'bid' in c:
                        bid = float(c.get('bid')); ask = float(c.get('ask'))
                    else:
                        bid = float(c['yes_bid']['close_dollars']); ask = float(c['yes_ask']['close_dollars'])
                else:
                    ts, bid, ask = int(c[0]), float(c[1]), float(c[2])
                rows.append((ts, bid, ask))
            except Exception:
                continue
        return None, rows
    return None, []

def main():
    os.makedirs(WORK, exist_ok=True)
    tg = pd.read_parquet(MRW + 'team_games.parquet')
    tg = tg[tg['et_date'] <= '2026-12-26'].copy()
    codes = {s: set(tg[tg.sport == s]['team'].unique()) for s in ['NBA','NFL','NHL']}

    cg = pd.read_parquet(MRW + 'consensus_games.parquet')
    cg = cg[cg['et_date'] <= '2026-12-26'].copy()
    cg = cg.sort_values('n_books', ascending=False)
    cg_key = {}
    for r in cg.itertuples():
        if pd.isna(r.home_code) or pd.isna(r.away_code):
            continue
        key = (r.sport, r.et_date, frozenset([r.home_code, r.away_code]))
        if key not in cg_key:
            cg_key[key] = r

    # game score lookup (sport, et_date, frozenset) -> {team: score}
    score_by_key = defaultdict(list)
    game_rows = tg.groupby(['sport','game_id'], sort=False)
    for (sport, gid), g in game_rows:
        if len(g) < 2:
            continue
        d = {r.team: float(r.team_score) for r in g.itertuples() if pd.notna(r.team_score)}
        if len(d) != 2:
            continue
        et = g['et_date'].iloc[0]
        score_by_key[(sport, et, frozenset(d.keys()))].append(d)

    def get_scores(sport, et, pair):
        cands = score_by_key.get((sport, et, pair))
        if cands:
            return cands[0]
        for delta in (-1, 1):
            dt = (pd.Timestamp(et) + pd.Timedelta(days=delta)).date().isoformat()
            cands = score_by_key.get((sport, dt, pair))
            if cands:
                return cands[0]
        return None

    dirs = [
        (ROOT + 'research/strategy_lab/exp37_cache', 'exp37'),
        (ROOT + 'research/strategy_lab/exp40_cache', 'exp40'),
        (ROOT + 'research/nhl/cos050_cos051_2026-12-22/candles', 'cos050'),
    ]
    stats = Counter()
    # ticker -> best candidate quote dict (latest valid pregame ts within 120 min)
    best = {}

    for d, src in dirs:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            m = pat.match(fn)
            if not m:
                continue
            series, yy, mon, dd, teams, side_part, ep = m.groups()
            sport = 'NHL' if 'NHL' in series else ('NBA' if 'NBA' in series else 'NFL')
            et = f'20{yy}-{MON[mon]:02d}-{int(dd):02d}'
            if et > CUTOFF:
                continue
            # split team tokens using team_games Kalshi code pool
            pool = codes[sport]
            splits = [(teams[:i], teams[i:]) for i in range(2, len(teams)-1)
                      if teams[:i] in pool and teams[i:] in pool]
            if not splits:
                stats['no_split'] += 1
                continue
            a, b = splits[0]
            pair = frozenset([a, b])
            r = cg_key.get((sport, et, pair))
            if r is None:
                # +-1 day fallback
                for delta in (-1, 1):
                    et2 = (pd.Timestamp(et) + pd.Timedelta(days=delta)).date().isoformat()
                    if et2 > '2026-12-26':
                        continue
                    r = cg_key.get((sport, et2, frozenset([a, b])))
                    if r is not None:
                        et = et2
                        break
            if r is None:
                stats['no_consensus'] += 1
                continue
            comm = pd.Timestamp(r.commence_time)
            if comm.tzinfo is None:
                comm = comm.tz_localize('UTC')
            comm_ts = int(comm.value // 10**9)
            ticker, rows = parse_candles(os.path.join(d, fn))
            if not rows:
                stats['no_rows'] += 1
                continue
            if ticker is None:
                ticker = series + '-' + f'26{mon}{dd}' + teams + (('-' + side_part) if side_part else '')
            # last valid pregame quote within 120 min
            cand = None
            for ts, bid, ask in sorted(rows, key=lambda x: -x[0]):
                if ts >= comm_ts:
                    continue
                if ts < comm_ts - 7200:
                    break
                if not (0 < bid < 1 and 0 < ask < 1 and ask >= bid - 1e-12 and (ask - bid) <= 0.05 + 1e-9):
                    continue
                cand = (ts, bid, ask)
                break
            if cand is None:
                stats['no_valid_pregame'] += 1
                continue
            ts, bid, ask = cand
            prev = best.get(ticker)
            if prev is None or ts > prev['ts']:
                best[ticker] = dict(ts=ts, bid=bid, ask=ask, src=src, sport=sport, et_date=et,
                                    teams=teams, a=a, b=b, series=series, side_part=side_part,
                                    ticker=ticker, home_code=r.home_code, away_code=r.away_code,
                                    commence_time=str(r.commence_time),
                                    close_home_spread=r.close_home_spread,
                                    open_home_spread=r.open_home_spread,
                                    spread_move=r.spread_move,
                                    close_total=r.close_total, open_total=r.open_total,
                                    close_p_home=r.close_p_home, p_move_home=r.p_move_home)
            stats['candidate_files'] += 1

    print('candidate tickers', len(best), 'stats', dict(stats))
    # expand to legs (yes/no), canonicalize, settle
    leg_rows = []
    for tk, v in best.items():
        sport = v['sport']; et = v['et_date']; ts = v['ts']
        comm_ts = int(pd.Timestamp(v['commence_time']).value // 10**9)
        mtt = (comm_ts - ts) / 60.0
        snap = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
        a, b = v['a'], v['b']
        pair = frozenset([a, b])
        if v['series'].endswith('GAME'):
            side_k = v['side_part']
            if side_k not in (a, b):
                # infer ticker suffix
                suf = tk.rsplit('-', 1)[-1]
                if suf in (a, b):
                    side_k = suf
            if side_k not in (a, b):
                stats['bad_game_side'] += 1
                continue
            opp = b if side_k == a else a
            # YES leg side_k wins; NO leg opp wins
            for leg_team, opp_team, side, ask_l, bid_l in [
                (side_k, opp, 'yes', v['ask'], v['bid']),
                (opp, side_k, 'no', 1.0 - v['bid'], 1.0 - v['ask'])]:
                if not (0 < ask_l < 1 and 0 <= bid_l < 1):
                    continue
                leg_rows.append(dict(sport=sport, et_date=et, game_key=f"{sport}|26{MON and ''}{''}",
                                     ticker=tk, source=v['src'], series=v['series'], market='GAME',
                                     side=side, ask=ask_l, bid=bid_l, leg_team=leg_team,
                                     opp_leg_team=opp_team, handicap=np.nan, line=np.nan,
                                     home_code=v['home_code'], away_code=v['away_code'],
                                     teams=v['teams'], commence_time=v['commence_time'],
                                     snapshot_ts_utc=snap, minutes_to_tip=mtt,
                                     close_home_spread=v['close_home_spread'],
                                     open_home_spread=v['open_home_spread'],
                                     spread_move=v['spread_move'], close_total=v['close_total'],
                                     open_total=v['open_total'], close_p_home=v['close_p_home'],
                                     p_move_home=v['p_move_home']))
        elif v['series'].endswith('SPREAD'):
            mm = re.fullmatch(r'([A-Z]+)(\d+)', v['side_part'] or '')
            if not mm:
                stats['bad_spread_side'] += 1
                continue
            side_k = mm.group(1)
            floor = int(mm.group(2)) - 0.5
            if side_k not in (a, b):
                stats['bad_spread_team'] += 1
                continue
            opp = b if side_k == a else a
            # YES: side_k wins by over floor -> handicap -floor
            for leg_team, opp_team, side, ask_l, bid_l, hcap in [
                (side_k, opp, 'yes', v['ask'], v['bid'], -floor),
                (opp, side_k, 'no', 1.0 - v['bid'], 1.0 - v['ask'], floor)]:
                if not (0 < ask_l < 1 and 0 <= bid_l < 1):
                    continue
                leg_rows.append(dict(sport=sport, et_date=et, game_key='', ticker=tk,
                                     source=v['src'], series=v['series'], market='SPREAD',
                                     side=side, ask=ask_l, bid=bid_l, leg_team=leg_team,
                                     opp_leg_team=opp_team, handicap=hcap, line=floor,
                                     home_code=v['home_code'], away_code=v['away_code'],
                                     teams=v['teams'], commence_time=v['commence_time'],
                                     snapshot_ts_utc=snap, minutes_to_tip=mtt,
                                     close_home_spread=v['close_home_spread'],
                                     open_home_spread=v['open_home_spread'],
                                     spread_move=v['spread_move'], close_total=v['close_total'],
                                     open_total=v['open_total'], close_p_home=v['close_p_home'],
                                     p_move_home=v['p_move_home']))
    df = pd.DataFrame(leg_rows)
    if len(df) == 0:
        print('no legs'); return
    # game_key
    df['game_key'] = df['sport'] + '|' + df['et_date'].str.replace('-','').str[2:] + df['teams']
    # canonical dedupe: one leg per (game, market, leg_team, handicap canonical)
    df['canon_outcome'] = np.where(df['market'] == 'GAME', df['leg_team'],
                                   df['leg_team'] + ':' + df['handicap'].astype(str))
    df = df.sort_values('ask')
    n0 = len(df)
    df = df.drop_duplicates(['game_key','market','canon_outcome'], keep='first').copy()
    print('legs before canon dedupe', n0, 'after', len(df))
    # fav/dog from close_home_spread; home_code fav if spread < 0
    fav = np.where(df['close_home_spread'] < 0, df['home_code'], df['away_code'])
    dog = np.where(df['close_home_spread'] < 0, df['away_code'], df['home_code'])
    df['fav_team'] = fav; df['dog_team'] = dog
    df['fav_spread_abs'] = df['close_home_spread'].abs()
    # settle
    score_cache = {}
    hits = []; margins = []; miss = 0
    for r in df.itertuples():
        pair = frozenset([r.home_code, r.away_code])
        if (r.sport, r.et_date, pair) not in score_cache:
            score_cache[(r.sport, r.et_date, pair)] = get_scores(r.sport, r.et_date, pair)
        sc = score_cache[(r.sport, r.et_date, pair)]
        if sc is None or r.leg_team not in sc or r.opp_leg_team not in sc:
            hits.append(np.nan); margins.append(np.nan); miss += 1
            continue
        ml = sc[r.leg_team] - sc[r.opp_leg_team]
        margins.append(ml)
        if r.market == 'GAME':
            hits.append(1.0 if ml > 0 else 0.0)
        else:
            hits.append(1.0 if (ml + float(r.handicap)) > 0 else 0.0)
    df['margin_leg'] = margins; df['hit'] = hits
    df = df[df['hit'].notna()].copy()
    print('settled legs', len(df), 'missing scores dropped', miss)
    print('by sport/market/side, ask>=0.80:')
    x = df[df['ask'] >= 0.80]
    print(x.groupby(['sport','market','side']).agg(n=('ask','size'), hit=('hit','mean'), ask=('ask','mean')).to_string())
    for lo, hi in [(0.85, 0.90), (0.90, 0.95)]:
        y = df[(df['ask'] > lo) & (df['ask'] <= hi)]
        print(f'band {lo}-{hi}: n={len(y)}')
        if len(y):
            print(y.groupby(['sport','market','side']).agg(n=('ask','size'), hit=('hit','mean'), ask=('ask','mean')).to_string())
    df.to_parquet(WORK + 'w1_d27_dominant_hist_quotes.parquet', index=False)
    print('saved', WORK + 'w1_d27_dominant_hist_quotes.parquet', df.shape)

if __name__ == '__main__':
    main()
