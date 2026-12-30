#!/usr/bin/env python3
"""GB200-029 NFL E_live_state: build compact live-state panel and live-quote coverage.

Read-only on derived research files. Writes only inside this work dir.
Discovery = NFL live states from inputs/live_states_preholdout.jsonl (ET dates <= 2026-12-27).
Holdout   = NFL live states from research/live_game/capture/2026-12-28..29.jsonl (ET dates >= 2026-12-28).
ET slate date always converted from start_utc (never raw UTC [:10]).
Live quotes = data/snapshots.db kalshi_ladder_snapshot (read-only URI file:...?mode=ro),
  NFL series KXNFLSPREAD / KXNFLTOTAL (+ check for KXNFLGAME), post-start only.
"""
import json, glob, collections, os, sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd

ET = ZoneInfo('America/New_York')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
LIVE_IN = f'{ROOT}/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
CAP_DIR = f'{ROOT}/research/live_game/capture'
SNAP_DB = f'file:{ROOT}/data/snapshots.db?mode=ro'
HOLDOUT_START = '2026-12-28'


def parse_ts(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def et_date(start_utc):
    return parse_ts(start_utc).astimezone(ET).strftime('%Y-%m-%d')


def add_rows(rows, src, finals, states_raw):
    for d in rows:
        if d.get('league') != 'nfl':
            continue
        e = str(d['event_id'])
        hs, aw = d.get('home_score'), d.get('away_score')
        if d.get('is_final'):
            if hs is not None and aw is not None and hs != aw:
                finals[e] = (int(hs), int(aw))
            continue
        if d.get('status') != 'in' or d.get('period') is None:
            continue
        if hs is None or aw is None or d.get('sec_remaining') is None:
            continue
        r = dict(d)
        r['src'] = src
        states_raw.append(r)


def main():
    finals = {}
    states_raw = []
    with open(LIVE_IN) as f:
        add_rows((json.loads(l) for l in f if l.strip()), 'preholdout', finals, states_raw)
    for fn in sorted(glob.glob(f'{CAP_DIR}/2026-12-2[89].jsonl')):
        with open(fn) as f:
            add_rows((json.loads(l) for l in f if l.strip()), os.path.basename(fn), finals, states_raw)
    print('finals total', len(finals), 'raw state rows', len(states_raw))

    # dedupe exact repeated state snapshots within a game; keep earliest fetched_at
    seen = set()
    ded = []
    date_mismatch = 0
    missing_date = 0
    for r in sorted(states_raw, key=lambda x: (str(x['event_id']), x['fetched_at'])):
        e = str(r['event_id'])
        ed = et_date(r['start_utc'])
        if r.get('date') and r['date'] != ed:
            date_mismatch += 1
        if not r.get('start_utc'):
            missing_date += 1
        key = (e, int(r['period']), float(r['sec_remaining']), int(r['home_score']), int(r['away_score']))
        if key in seen:
            continue
        seen.add(key)
        r['event_id'] = e
        r['et_date'] = ed
        ded.append(r)
    print('dedup states', len(ded), 'events', len(set(r['event_id'] for r in ded)),
          'et date mismatches', date_mismatch, 'missing start_utc', missing_date)

    srows = []
    missing_final = set()
    for r in ded:
        e = r['event_id']
        ed = r['et_date']
        is_hold = 1 if ed >= HOLDOUT_START else 0
        mh = int(r['home_score']) - int(r['away_score'])
        if e not in finals:
            missing_final.add(e)
            y = None
            fml = None
            fin = None
        else:
            fh, fa = finals[e]
            winner = 'home' if fh > fa else 'away'
            lead = 'home' if mh > 0 else ('away' if mh < 0 else None)
            y = None if lead is None else (1 if winner == lead else 0)
            fin = 'home' if fh > fa else 'away'
            fml = None
            if lead is not None:
                fml = (fh - fa) if lead == 'home' else (fa - fh)
        per = int(r['period'])
        sec = float(r['sec_remaining'])
        # period clock: sec_remaining within current period
        if per <= 4:
            pclock = max(0.0, sec - 900.0 * (4 - per))
            reg_clock = sec
        else:
            pclock = max(0.0, sec)       # OT remaining
            reg_clock = 0.0
        rem_half = max(0.0, sec - 1800.0) if per <= 2 else 0.0
        srows.append(dict(
            event_id=e, et_date=ed, fetched_at=r['fetched_at'],
            period=per, sec_remaining=sec, period_clock=pclock, reg_clock=reg_clock,
            rem_half=rem_half,
            home_score=int(r['home_score']), away_score=int(r['away_score']),
            abs_margin=abs(mh), lead_side=('home' if mh > 0 else ('away' if mh < 0 else '')),
            y=(-1 if y is None else int(y)),
            final_margin_leader=(-999 if fml is None else int(fml)),
            final_winner=(fin or ''),
            is_holdout=is_hold,
            home_abbr=r.get('home_abbr') or '', away_abbr=r.get('away_abbr') or '',
            start_utc=r['start_utc'], src=r['src'],
            espn_wp_home=(None if r.get('espn_wp_home') is None else float(r['espn_wp_home'])),
        ))

    sdf = pd.DataFrame(srows)
    print('missing final events', len(missing_final), 'rows', int(sdf['y'].eq(-1).sum()))
    print('rows by holdout', sdf['is_holdout'].value_counts().to_dict())
    for h, g in sdf.groupby('is_holdout'):
        print('  holdout', h, 'dates', sorted(g['et_date'].unique()),
              'events', g['event_id'].nunique(), 'states', len(g))

    # ---------- live quote coverage (real Kalshi asks, read-only) ----------
    # events present in the state panel
    evs = sorted(sdf['event_id'].unique().tolist())
    con = sqlite3.connect(SNAP_DB, uri=True)
    cur = con.cursor()
    coverage = {}
    # Global series inventory was checked once separately (read-only): KXNFL series in
    # kalshi_ladder_snapshot are PASSYDS/REC/RECYDS/RSHYDS/SPREAD/TOTAL; KXNFLGAME = 0 rows.
    coverage['nfl_series_db_note'] = (
        'KXNFL series present in kalshi_ladder_snapshot (Dec 23-29 2026): PASSYDS, REC, '
        'RECYDS, RSHYDS, SPREAD, TOTAL; no KXNFLGAME moneyline series rows exist.')
    coverage['events_with_poststart_quote'] = []
    qrows = []
    for e in evs:
        rows = list(cur.execute(
            "select fetched_at, event_id, series, ticker, market, line, floor_strike, "
            "yes_bid, yes_ask, no_bid, no_ask, last_price, start_utc "
            "from kalshi_ladder_snapshot where event_id=? and series in "
            "('KXNFLSPREAD','KXNFLTOTAL') and fetched_at > start_utc", (e,)))
        if rows:
            coverage['events_with_poststart_quote'].append([e, len(rows)])
        for r in rows:
            qrows.append(dict(fetched_at=r[0], event_id=r[1], series=r[2], ticker=r[3],
                              market=r[4], line=r[5], floor_strike=r[6],
                              yb=r[7], ya=r[8], nb=r[9], na=r[10], last=r[11], start_utc=r[12]))
    # also count pregame quote coverage for context (same events, game lines)
    coverage['pregame_game_line_rows_for_panel_events'] = 0
    for e in evs:
        n = cur.execute(
            "select count(*) from kalshi_ladder_snapshot where event_id=? and series in "
            "('KXNFLSPREAD','KXNFLTOTAL') and fetched_at <= start_utc", (e,)).fetchone()[0]
        coverage['pregame_game_line_rows_for_panel_events'] += int(n)
    con.close()

    qdf = pd.DataFrame(qrows)
    print('post-start NFL game-line ladder rows for panel events:', len(qdf))
    if len(qdf):
        print('  by event/series:', qdf.groupby(['event_id', 'series']).size().to_dict())
        print('  distinct quote times:', qdf['fetched_at'].nunique(),
              'dates', sorted(set(et_date(x) for x in qdf['start_utc'])))

    # as-of match each quote to latest state snapshot within 180 s before quote
    snaps = collections.defaultdict(list)
    for r in srows:
        snaps[r['event_id']].append((parse_ts(r['fetched_at']), r))
    timelines = {}
    for e, rows in snaps.items():
        rows.sort(key=lambda x: x[0])
        timelines[e] = ([x[0] for x in rows], [x[1] for x in rows])

    if len(qdf):
        matched = []
        for _, q in qdf.iterrows():
            gid = q['event_id']
            if gid not in timelines:
                continue
            t = parse_ts(q['fetched_at'])
            ts, rows = timelines[gid]
            lo, hi = 0, len(ts)
            while lo < hi:
                mid = (lo + hi) // 2
                if ts[mid] <= t:
                    lo = mid + 1
                else:
                    hi = mid
            i = lo - 1
            if i < 0:
                continue
            age = (t - ts[i]).total_seconds()
            if age < 0 or age > 180:
                continue
            st = rows[i]
            # team code from ticker suffix (e.g. KXNFLSPREAD-26DEC26CININD-CIN10)
            suf = q['ticker'].rsplit('-', 1)[-1]
            team_code = ''.join(ch for ch in suf if ch.isalpha())
            team_side = ''
            if team_code == st['home_abbr']:
                team_side = 'home'
            elif team_code == st['away_abbr']:
                team_side = 'away'
            matched.append(dict(
                event_id=gid, quote_fetched_at=q['fetched_at'], series=q['series'],
                ticker=q['ticker'], floor_strike=q['floor_strike'], line=q['line'],
                ya=q['ya'], yb=q['yb'], team_code=team_code, team_side=team_side,
                state_fetched_at=st['fetched_at'], state_age_s=age,
                state_period=st['period'], state_period_clock=st['period_clock'],
                state_abs_margin=st['abs_margin'], state_lead_side=st['lead_side'],
                state_y=st['y'], state_final_margin_leader=st['final_margin_leader'],
                lead_match=(team_side != '' and team_side == st['lead_side']),
                et_date=st['et_date'], is_holdout=st['is_holdout'],
            ))
        mdf = pd.DataFrame(matched)
    else:
        mdf = pd.DataFrame()
    print('as-of matched quote rows:', len(mdf))
    if len(mdf):
        print('  leader-side matched quotes:', int(mdf['lead_match'].sum()))

    coverage['poststart_game_line_rows'] = int(len(qdf))
    coverage['asof_matched_quote_rows'] = int(len(mdf))
    coverage['leader_side_matched_quotes'] = int(mdf['lead_match'].sum()) if len(mdf) else 0
    coverage['holdout_leader_side_matched_quotes'] = (
        int(mdf[mdf['is_holdout'] == 1]['lead_match'].sum()) if len(mdf) else 0)

    sdf.to_parquet(f'{HERE}/panel_states.parquet', index=False)
    if len(mdf):
        mdf.to_parquet(f'{HERE}/panel_quotes_matched.parquet', index=False)
    else:
        pd.DataFrame().to_parquet(f'{HERE}/panel_quotes_matched.parquet', index=False)
    with open(f'{HERE}/results/quote_coverage.json', 'w') as fh:
        json.dump(coverage, fh, indent=1, default=str)
    print('saved panels + results/quote_coverage.json')


if __name__ == '__main__':
    main()
