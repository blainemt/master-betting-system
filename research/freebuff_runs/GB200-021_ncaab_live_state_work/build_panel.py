#!/usr/bin/env python3
"""GB200-021 NCAAB E_live_state: build compact live-state panel and live-quote panel.
Read-only on derived research files. Writes only inside this work dir.
Discovery = live states ET dated 2026-12-09..2026-12-27 (inputs/live_states_preholdout.jsonl).
Holdout   = live states ET dated >= 2026-12-28 (research/live_game/capture/2026-12-28..29.jsonl).
Live quotes = research/ncaab/capture/quotes.jsonl (KXNCAAMBGAME, KXNCAAMBSPREAD), matched
to game state as-of quote time (state snapshot within 180 s before quote).
"""
import json, glob, collections, os
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd

ET = ZoneInfo('America/New_York')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
LIVE_IN = f'{ROOT}/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
CAP_DIR = f'{ROOT}/research/live_game/capture'
QC = f'{ROOT}/research/ncaab/capture'
HOLDOUT_START = '2026-12-28'


def parse_ts(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def et_date(start_utc):
    return parse_ts(start_utc).astimezone(ET).strftime('%Y-%m-%d')


def norm_name(s):
    s = (s or '').lower()
    for ch in "().,'&-.":
        s = s.replace(ch, ' ')
    return ' '.join(s.split())


# ---------- 1) states + finals ----------
finals = {}
states_raw = []


def add_rows(rows, src):
    for d in rows:
        if d.get('league') != 'ncaab':
            continue
        if d.get('is_final'):
            hs, aw = d.get('home_score'), d.get('away_score')
            if hs is not None and aw is not None and hs != aw:
                finals[str(d['event_id'])] = (int(hs), int(aw))
            continue
        if d.get('status') != 'in' or d.get('period') is None:
            continue
        if d.get('home_score') is None or d.get('away_score') is None:
            continue
        if d.get('sec_remaining') is None:
            continue
        d = dict(d)
        d['src'] = src
        states_raw.append(d)


with open(LIVE_IN) as f:
    for line in f:
        add_rows([json.loads(line)], 'preholdout')
for fn in sorted(glob.glob(f'{CAP_DIR}/2026-12-2[89].jsonl')):
    with open(fn) as f:
        add_rows((json.loads(l) for l in f if l.strip()), os.path.basename(fn))

print('finals total', len(finals), 'state rows raw', len(states_raw))

# dedupe exact repeated state snapshots within a game
seen = set()
ded = []
for r in states_raw:
    ed = et_date(r['start_utc'])
    key = (str(r['event_id']), r['period'], float(r['sec_remaining']), r['home_score'], r['away_score'])
    if key in seen:
        continue
    seen.add(key)
    r['event_id'] = str(r['event_id'])
    r['et_date'] = ed
    r['fetched_at'] = r['fetched_at']
    ded.append(r)

print('states dedup', len(ded), 'events', len(set(r['event_id'] for r in ded)),
      'dates', len(set(r['et_date'] for r in ded)))

srows = []
missing_final = set()
for r in ded:
    e = r['event_id']
    ed = r['et_date']
    is_hold = 1 if ed >= HOLDOUT_START else 0
    mh = r['home_score'] - r['away_score']
    if e not in finals:
        missing_final.add(e)
        y = None
        fml = None
    else:
        fh, fa = finals[e]
        winner = 'home' if fh > fa else 'away'
        lead = 'home' if mh > 0 else ('away' if mh < 0 else None)
        y = None if lead is None else (1 if winner == lead else 0)
        fml = None
        if lead is not None:
            fml = (fh - fa) if lead == 'home' else (fa - fh)
    srows.append(dict(
        event_id=e, et_date=ed, fetched_at=r['fetched_at'],
        period=int(r['period']), sec_remaining=float(r['sec_remaining']),
        home_score=int(r['home_score']), away_score=int(r['away_score']),
        abs_margin=abs(int(mh)),
        lead_side=('home' if mh > 0 else ('away' if mh < 0 else '')),
        y=(-1 if y is None else int(y)),
        final_margin_leader=(-999 if fml is None else int(fml)),
        is_holdout=is_hold,
        home_abbr=r.get('home_abbr') or '', away_abbr=r.get('away_abbr') or '',
    ))

sdf = pd.DataFrame(srows)
print('missing final events', len(missing_final), 'rows', int(sdf['y'].eq(-1).sum()))
print('rows by holdout', sdf['is_holdout'].value_counts().to_dict())
print('dates:', sorted(sdf['et_date'].unique()))

# ---------- 2) live quote panel ----------
emap = json.load(open(f'{QC}/event_game_map.json'))
ev2map = {}
for k, v in emap.items():
    gid = str(v.get('game_id'))
    ev2map[gid] = dict(code=k, home=v.get('home'), away=v.get('away'),
                       start_utc=v.get('start_utc'), game_day=v.get('game_day'))
code2ev = {v['code']: gid for gid, v in ev2map.items()}

# state timeline per event for as-of matching
snaps = collections.defaultdict(list)
for r in srows:
    snaps[r['event_id']].append((r['fetched_at'], r['period'], r['sec_remaining'], r['abs_margin']))
timelines = {}
for e, rows in snaps.items():
    rows.sort()
    timelines[e] = ([parse_ts(x[0]) for x in rows], rows)

# stream quotes, keep only events in state panel and live-ish window
qrows = []
n_scan = 0
obs_seen = 0
for line in open(f'{QC}/quotes.jsonl'):
    if 'KXNCAAMB' not in line:
        continue
    try:
        d = json.loads(line)
    except Exception:
        continue
    et = d.get('event_ticker') or ''
    code = et.split('-', 1)[1] if '-' in et else ''
    gid = code2ev.get(code)
    if gid is None or gid not in timelines:
        continue
    ser = d.get('series')
    if ser not in ('KXNCAAMBGAME', 'KXNCAAMBSPREAD'):
        continue
    t = parse_ts(d['observed_at'])
    ts, rows = timelines[gid]
    # binary search last state <= t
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
    n_scan += 1
    yb, ya = d.get('yb'), d.get('ya')
    title = d.get('yes_sub_title') or ''
    line_val = d.get('floor_strike')
    qrows.append(dict(
        event_id=gid, observed_at=d['observed_at'], series=ser, ticker=d.get('ticker'),
        yb=yb, ya=ya, title=title, floor_strike=line_val,
        state_age_s=age,
        state_period=st[1], state_sec_remaining=st[2], state_abs_margin=st[3],
        state_fetched_at=st[0],
    ))

qdf = pd.DataFrame(qrows)
print('live-matched quote rows', len(qdf), 'distinct obs', qdf.groupby(['event_id', 'observed_at']).ngroups if len(qdf) else 0)
if len(qdf):
    print('series rows', qdf['series'].value_counts().to_dict())
    print('events', qdf['event_id'].nunique())
    print('state_age median/max', float(qdf['state_age_s'].median()), float(qdf['state_age_s'].max()))

# map quote team -> home/away using title and event_map names
qdf['team_side'] = ''
qdf['team_name'] = ''
unmatched = collections.Counter()
for idx, row in qdf.iterrows():
    gid = row['event_id']
    info = ev2map.get(gid, {})
    hm = norm_name(info.get('home') or '')
    aw = norm_name(info.get('away') or '')
    title = row['title'] or ''
    tn = title
    for suf in (' wins by over', ' wins'):
        if suf in tn:
            tn = tn.split(suf)[0]
            break
    t = norm_name(tn)
    side = ''
    if t and (t == hm or (hm and (hm in t or t in hm))):
        side = 'home'
    elif t and (t == aw or (aw and (aw in t or t in aw))):
        side = 'away'
    if not side and hm and aw and t:
        # token overlap fallback
        th = set(t.split()); sh = set(hm.split())
        sw = set(aw.split())
        if len(th & sh) > len(th & sw):
            side = 'home'
        elif len(th & sw) > len(th & sh):
            side = 'away'
    if not side:
        unmatched[row['series']] += 1
    qdf.iat[idx, qdf.columns.get_loc('team_side')] = side
    qdf.iat[idx, qdf.columns.get_loc('team_name')] = tn

print('team mapping unmatched', dict(unmatched), 'matched share', 1 - sum(unmatched.values()) / max(1, len(qdf)))

os.makedirs(f'{HERE}/panel', exist_ok=True)
sdf.to_parquet(f'{HERE}/panel/live_states_panel.parquet', index=False)
qdf.to_parquet(f'{HERE}/panel/live_quotes_panel.parquet', index=False)
print('saved panels')
