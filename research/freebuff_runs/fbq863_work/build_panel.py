#!/usr/bin/env python3
"""FBQ-863 work step 1: build leg/ticket panel (read-only inputs, work outputs in fbq863_work/)."""
import json, os, math, sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd
import duckdb

ROOT = '/workspace/master-betting'
WORK = os.path.join(ROOT, 'research/freebuff_runs/fbq863_work')
os.makedirs(WORK, exist_ok=True)
SNAP = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet')
RESULTS = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
COMBOS = os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')

ET = timezone(timedelta(hours=-5))  # EST for Dec
DATE_MIN, DATE_MAX = '2026-12-03', '2026-12-26'

def parse_ts(s):
    if not s or not isinstance(s, str):
        return None
    s = s.strip()
    try:
        if s.endswith('Z'):
            s = s[:-1] + '+00:00'
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None

def et_date(dt):
    return dt.astimezone(timezone(timedelta(hours=-5))).strftime('%Y-%m-%d')

def main():
    rows = [json.loads(l) for l in open(COMBOS)]
    tickets = []
    for r in rows:
        legs = r.get('legs')
        if not legs:
            continue
        sd = r.get('slate_date') or (r.get('placed_at') or r.get('ts_pt') or '')[:10]
        if not (DATE_MIN <= sd <= DATE_MAX):
            continue
        tickets.append(r)
    print('dec tickets with legs:', len(tickets))

    # outcomes
    res = {}
    with open(RESULTS) as f:
        for line in f:
            try:
                x = json.loads(line)
            except Exception:
                continue
            t = x.get('ticker')
            if t:
                res[t] = x

    leg_rows = []
    tk_missing_ticker = 0
    for r in tickets:
        tid = r.get('ticket_id') or r.get('tag') or r.get('id')
        sd = r.get('slate_date') or (r.get('placed_at') or r.get('ts_pt') or '')[:10]
        ts = parse_ts(r.get('ts_pt') or r.get('placed_at'))
        allin = r.get('allin')
        if allin is None:
            allin = (r.get('cost') or 0) + (r.get('fee') if r.get('fee') is not None else r.get('fees') or 0)
        for i, l in enumerate(r['legs']):
            tk = l.get('ticker') or l.get('market_ticker')
            if not tk:
                tk_missing_ticker += 1
                continue
            a = l.get('side_ask')
            if a is None:
                a = l.get('ask')
            if a is None and l.get('side') == 'no':
                a = l.get('yes_bid')
            rr = res.get(tk)
            leg_rows.append({
                'ticket_id': tid, 'leg_idx': i, 'ticker': tk,
                'slate_date_ticket': sd, 'side': l.get('side'),
                'place_ask': float(a) if a is not None else np.nan,
                'cal_p': l.get('cal_p') if l.get('cal_p') is not None else l.get('p_cal'),
                'model_p': l.get('model_p'),
                'sport': l.get('sport'), 'market': l.get('market') or l.get('market_key'),
                'live': bool(l.get('live')),
                'tip_leg': l.get('tip'),
                'result': (rr or {}).get('result'),
                'settled': (rr or {}).get('settled'),
                'res_status': (rr or {}).get('status'),
                'ts_place': ts.isoformat() if ts else None,
                'contracts': r.get('contracts'), 'ticket_allin': allin,
                'ticket_cost': r.get('cost'), 'ticket_fee': r.get('fee') if r.get('fee') is not None else r.get('fees'),
                'n_legs_ticket': len(r['legs']),
            })
    legs = pd.DataFrame(leg_rows)
    print('legs:', len(legs), 'missing ticker:', tk_missing_ticker)
    print('result coverage:', legs['result'].notna().mean())
    print('sides:', legs['side'].value_counts().to_dict())
    print('place_ask na:', legs['place_ask'].isna().mean())

    # snapshots for these tickers (yes side); also keep 'no' side rows for no-legs
    con = duckdb.connect()
    con.execute('create table t(ticker varchar)')
    con.executemany('insert into t values (?)', [(x,) for x in sorted(set(legs['ticker']))])
    con.execute(f"""
        create table snap as
        select ticker, side, snapshot_id, game_start_utc, minutes_to_tip, bid, ask,
               strptime(left(snapshot_id,12), '%Y%m%dT%H%M') as ts
        from read_parquet('{SNAP}')
        where ticker in (select ticker from t)
    """)
    print('snap rows:', con.execute('select count(*) from snap').fetchall())
    print('tickers in snap:', con.execute('select count(distinct ticker) from snap').fetchall())
    gs = con.execute("select ticker, any_value(game_start_utc) g, count(distinct game_start_utc) n from snap group by 1").df()
    print('tickers with >1 game_start:', (gs['n'] > 1).sum())
    snap = con.execute('select * from snap').df()
    snap.to_parquet(os.path.join(WORK, 'snap_subset.parquet'), index=False)
    legs.to_parquet(os.path.join(WORK, 'legs_raw.parquet'), index=False)
    print('saved. snap MB:', round(os.path.getsize(os.path.join(WORK, 'snap_subset.parquet')) / 1e6, 1))

if __name__ == '__main__':
    main()
