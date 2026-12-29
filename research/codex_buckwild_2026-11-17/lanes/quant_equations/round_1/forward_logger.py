#!/usr/bin/env python3
"""Paper-only append logger for new recorder ladder rows. No network or orders.

Start before the slate. The database is read-only. This captures available
recorder rows, not the universe of listings; unavailable inputs remain null.
"""
import argparse
import json
import math
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import equations

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
CUTOFF = datetime(2026, 12, 3, tzinfo=ZoneInfo('America/Los_Angeles')).astimezone(timezone.utc)
END = datetime(2026, 12, 5, 8, tzinfo=timezone.utc)
COLUMNS = ('id,league,event_id,start_utc,series,ticker,market,player,line,threshold,floor_strike,'
           'yes_bid,yes_ask,no_bid,no_ask,yes_bid_size,yes_ask_size,no_bid_size,no_ask_size,fetched_at')


def dt(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('timezone required')
    return d.astimezone(timezone.utc)


def valid_price(x):
    return isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x) and 0 < x < 1


def make_rows(row, now, candidate_lookup):
    try:
        tip, quoted = dt(row['start_utc']), dt(row['fetched_at'])
    except (ValueError, TypeError, AttributeError):
        return []
    if tip < CUTOFF or quoted > now or (tip - now).total_seconds() < 1800:
        return []
    result = []
    for side in ('yes', 'no'):
        ask, bid = row[side+'_ask'], row[side+'_bid']
        if not valid_price(ask):
            continue
        valid_book = valid_price(bid) and bid <= ask
        usable_bid = bid if valid_book else None
        candidate = candidate_lookup(row, side, now)
        out = dict(kind='leg', observed_at=now.isoformat(), quote_at=quoted.isoformat(),
                   quote_age_seconds=(now-quoted).total_seconds(), tip_utc=tip.isoformat(),
                   time_to_tip_seconds=(tip-now).total_seconds(), side=side,
                   ask=ask, bid=usable_bid, raw_bid=bid, mid=(ask+bid)/2 if valid_book else None, model_p=None, model_source=None,
                   b1=None, b2=equations.b2(ask), b3=equations.b3(ask, bid) if valid_book else None,
                   b5a=None, b5b=None, b6=None,
                   missing=['two_hour_mid_not_selected', 'verified_B6_mean_and_strike', 'verified_calibrated_model_and_feature_time'])
        if not valid_book:
            out['missing'].append('valid_uncrossed_bid')
        out.update({k: row[k] for k in ('id','league','event_id','series','ticker','market','player','line','threshold','floor_strike')})
        out['bid_size'] = row[side+'_bid_size']
        out['ask_size'] = row[side+'_ask_size']
        if candidate is not None:
            # Candidate p is retained for provenance, but not called calibrated:
            # this cache does not establish its source feature timestamps.
            out['model_p'] = candidate['p']
            out['model_source'] = candidate
        result.append(out)
    return result


def candidate_for(conn, row, side, now):
    key = 'candidate:kalshi-alt:' + row['ticker'] + ':' + side
    got = conn.execute('SELECT body,fetched_at FROM kalshi_alt_cache WHERE key=?', (key,)).fetchone()
    if not got:
        return None
    try:
        data = json.loads(got[0]); stamp = dt(got[1]); p = data['p_model']
        if stamp > now or dt(data['start_utc']) != dt(row['start_utc']) or str(data['event_id']) != str(row['event_id']) or not valid_price(p):
            return None
        return {'p':p, 'cache_at':stamp.isoformat(), 'key':key,
                'ranking_source':data.get('ranking_source'), 'book_prices':data.get('book_prices'),
                'feature_timestamp_verified':False, 'calibration_verified':False}
    except (ValueError, TypeError, KeyError, AttributeError, json.JSONDecodeError):
        return None


def append(out, value):
    out.write(json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))+'\n')


def resume_cursor(path):
    cursor = None
    if path.exists():
        with path.open() as f:
            for line in f:
                obj = json.loads(line)
                if obj.get('kind') == 'checkpoint':
                    cursor = obj['id']
    return cursor


def run(db, path, poll, once=False, limit_bytes=150_000_000):
    if poll <= 0:
        raise ValueError('poll must be positive')
    # No immutable=1: SQLite must see the recorder's WAL. No database writes.
    conn = sqlite3.connect('file:' + str(db.resolve()) + '?mode=ro', uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    cursor = resume_cursor(path)
    with path.open('a', buffering=1) as out:
        if cursor is None:
            cursor = conn.execute('SELECT coalesce(max(id),0) FROM kalshi_ladder_snapshot').fetchone()[0]
            append(out, {'kind':'start', 'at':datetime.now(timezone.utc).isoformat(), 'start_id':cursor,
                         'cutoff_tip_utc':CUTOFF.isoformat(), 'end_utc':END.isoformat(),
                         'source':'recorder kalshi_ladder_snapshot; not full listing coverage'})
            append(out, {'kind':'checkpoint','id':cursor})
            out.flush(); os.fsync(out.fileno())
        while datetime.now(timezone.utc) < END:
            if path.stat().st_size >= limit_bytes:
                append(out, {'kind':'stop','reason':'size_limit','at':datetime.now(timezone.utc).isoformat()})
                break
            rows = conn.execute('SELECT '+COLUMNS+' FROM kalshi_ladder_snapshot WHERE id>? ORDER BY id LIMIT 2000', (cursor,)).fetchall()
            if rows:
                now = datetime.now(timezone.utc)
                for row in rows:
                    for leg in make_rows(row, now, lambda r,s,t:candidate_for(conn,r,s,t)):
                        append(out, leg)
                cursor = rows[-1]['id']
                append(out, {'kind':'checkpoint','id':cursor,'at':now.isoformat()})
                out.flush(); os.fsync(out.fileno())
                if once:
                    break
                continue
            if once:
                break
            time.sleep(poll)
    conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=ROOT/'data/snapshots.db')
    parser.add_argument('--out', type=Path, default=HERE/'forward.jsonl')
    parser.add_argument('--poll-seconds', type=float, default=30)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    run(args.db, args.out, args.poll_seconds, args.once)


if __name__ == '__main__':
    main()
