#!/usr/bin/env python3
"""GB200-021-R2 NCAAB E_live_state refill pass 2: build state + quote panel.
Adds NEW features vs R1: first-half outcome (y_1h / fml_1h from halftime score),
halftime leader (for 2H states only), recent margin change (dm120/dm300),
scoring drought of trailing/leading side, 2H wire-to-wire, peak-lead retention,
and NEW markets KXNCAAMB1H / KXNCAAMB1HSPREAD matched to P1 states.
Read-only on derived research files. Writes only inside this new work dir.
"""
import json, glob, collections, os, bisect, unicodedata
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
SUST_M = [2, 3, 5, 7, 10, 15, 20]


def parse_ts(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def et_date(start_utc):
    return parse_ts(start_utc).astimezone(ET).strftime('%Y-%m-%d')


ALIASES = {
    'san jose st': 'san jose state',
    'appalachian st': 'app state',
    'fdu': 'fairleigh dickinson',
    'liu': 'long island university',
    'umass': 'massachusetts',
    'university at albany': 'ualbany',
}


def norm_name(s):
    s = unicodedata.normalize('NFKD', (s or '')).encode('ascii', 'ignore').decode('ascii')
    s = s.lower()
    for ch in "().,'&-.":
        s = s.replace(ch, ' ')
    s = ' '.join(s.split())
    return ALIASES.get(s, s)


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

seen = set()
ded = []
for r in states_raw:
    ed = et_date(r['start_utc'])
    key = (str(r['event_id']), r['period'], float(r['sec_remaining']),
           r['home_score'], r['away_score'])
    if key in seen:
        continue
    seen.add(key)
    r['event_id'] = str(r['event_id'])
    r['et_date'] = ed
    ded.append(r)

print('states dedup', len(ded), 'events', len(set(r['event_id'] for r in ded)),
      'dates', len(set(r['et_date'] for r in ded)))

by_ev = collections.defaultdict(list)
for r in ded:
    by_ev[r['event_id']].append(r)


def val_at(times, ams, target):
    """abs margin at latest state <= target (within 90s), else None."""
    i = bisect.bisect_right(times, target) - 1
    if i < 0:
        return None
    if target - times[i] > 90:
        return None
    return ams[i]


srows = []
missing_final = set()
for e, rows in by_ev.items():
    rows.sort(key=lambda r: parse_ts(r['fetched_at']))
    # halftime score: pick the snapshot closest to the half boundary (1200 s)
    # among the last P1 state and the first P2 state.
    last_p1 = None
    first_p2 = None
    for r in rows:
        p = int(r['period'])
        if p == 1:
            last_p1 = r
        elif p >= 2 and first_p2 is None:
            first_p2 = r
            break
    ht = None
    if first_p2 is not None:
        d2 = max(0.0, 1200.0 - float(first_p2['sec_remaining']))
        if last_p1 is not None:
            d1 = max(0.0, float(last_p1['sec_remaining']) - 1200.0)
            pick = last_p1 if d1 <= d2 else first_p2
        else:
            pick = first_p2
        ht = (int(pick['home_score']), int(pick['away_score']))
    if ht is not None:
        ht_home, ht_away = ht
        ht_winner = 'home' if ht_home > ht_away else ('away' if ht_away > ht_home else None)
    else:
        ht_home = ht_away = None
        ht_winner = None

    peak_lead = {'home': 0, 'away': 0}
    stint_start_ts = None
    stint_side = None
    last_ts = None
    lead_changes = 0
    prev_lead = None
    hist = []
    times = []
    ams = []
    last_below = {M: None for M in SUST_M}
    last_inc = {'home': None, 'away': None}
    prev_hs = prev_aw = None
    p2_ever_led = {'home': False, 'away': False}
    first_ts = parse_ts(rows[0]['fetched_at']) if rows else None

    for r in rows:
        ts = parse_ts(r['fetched_at'])
        tts = ts.timestamp()
        hs, aw = int(r['home_score']), int(r['away_score'])
        mh = hs - aw
        lead = 'home' if mh > 0 else ('away' if mh < 0 else None)
        am = abs(mh)
        period = int(r['period'])
        if period >= 2:
            if mh > 0:
                p2_ever_led['home'] = True
            elif mh < 0:
                p2_ever_led['away'] = True
        # scoring drought tracking (time since side last scored)
        if prev_hs is not None:
            if hs > prev_hs:
                last_inc['home'] = ts
            if aw > prev_aw:
                last_inc['away'] = ts
        if last_inc['home'] is None:
            last_inc['home'] = first_ts
        if last_inc['away'] is None:
            last_inc['away'] = first_ts
        prev_hs, prev_aw = hs, aw

        if lead is not None:
            if prev_lead is not None and lead != prev_lead:
                lead_changes += 1
            if lead != stint_side:
                stint_side = lead
                stint_start_ts = ts
            prev_lead = lead
            peak_lead[lead] = max(peak_lead[lead], am)
            leader_peak = peak_lead[lead]
            lead_age_s = (ts - stint_start_ts).total_seconds() if stint_start_ts else 0.0
            lead_shrank = am < leader_peak
            came_back = (peak_lead['away' if lead == 'home' else 'home'] > 0)
            wire_to_wire = not came_back
            trail = 'away' if lead == 'home' else 'home'
            trail_now = aw if trail == 'away' else hs
            tr120 = tr300 = ld120 = ld300 = 0
            for pts_ts, phs, paw in reversed(hist):
                age = (ts - pts_ts).total_seconds()
                if age <= 120:
                    tr120 = max(tr120, 1 if (trail_now > (paw if trail == 'away' else phs)) else 0)
                    ld120 = max(ld120, 1 if ((hs if lead == 'home' else aw) > (phs if lead == 'home' else paw)) else 0)
                if age <= 300:
                    tr300 = max(tr300, 1 if (trail_now > (paw if trail == 'away' else phs)) else 0)
                    ld300 = max(ld300, 1 if ((hs if lead == 'home' else aw) > (phs if lead == 'home' else paw)) else 0)
                if age > 300:
                    break
            trail_drought_s = (ts - last_inc[trail]).total_seconds()
            lead_drought_s = (ts - last_inc[lead]).total_seconds()
            lead_peak_ratio = round(am / max(1, leader_peak), 4)
            if period >= 2:
                opp = 'away' if lead == 'home' else 'home'
                p2_wire = 1 if not p2_ever_led[opp] else 0
            else:
                p2_wire = -1
            sust = {}
            for M in SUST_M:
                if am >= M:
                    if last_below[M] is None:
                        last_below[M] = ts if (last_ts is None) else last_ts
                    sust[M] = round((ts - last_below[M]).total_seconds(), 1)
                else:
                    last_below[M] = ts
                    sust[M] = 0.0
        else:
            prev_lead = None
            stint_side = None
            stint_start_ts = None
            leader_peak = 0
            lead_age_s = 0.0
            lead_shrank = False
            came_back = False
            wire_to_wire = False
            tr120 = tr300 = ld120 = ld300 = 0
            trail_drought_s = lead_drought_s = 0.0
            lead_peak_ratio = 0.0
            p2_wire = -1
            sust = {M: 0.0 for M in SUST_M}
            for M in SUST_M:
                last_below[M] = ts

        # recent margin change (abs margin minus abs margin ~120/300s ago)
        dm120 = dm300 = None
        m120 = val_at(times, ams, tts - 120)
        m300 = val_at(times, ams, tts - 300)
        if m120 is not None:
            dm120 = am - m120
        if m300 is not None:
            dm300 = am - m300

        hist.append((ts, hs, aw))
        times.append(tts)
        ams.append(am)
        last_ts = ts

        is_hold = 1 if r['et_date'] >= HOLDOUT_START else 0
        if e not in finals:
            missing_final.add(e)
            y = -1
            fml = -999
        else:
            fh, fa = finals[e]
            winner = 'home' if fh > fa else 'away'
            if lead is None:
                y = -1
                fml = -999
            else:
                y = 1 if winner == lead else 0
                fml = (fh - fa) if lead == 'home' else (fa - fh)

        # first-half outcome (for P1 states only, outcome data; not a P2 feature)
        if period == 1:
            if ht_winner is None and (ht_home is not None and ht_home == ht_away):
                y_1h = 0 if lead is not None else -1
                fml_1h = 0 if lead is not None else -999
            elif ht_winner is None:
                y_1h = -1
                fml_1h = -999
            else:
                if lead is None:
                    y_1h = -1
                    fml_1h = -999
                else:
                    y_1h = 1 if ht_winner == lead else 0
                    fml_1h = (ht_home - ht_away) if lead == 'home' else (ht_away - ht_home)
        else:
            y_1h = -1
            fml_1h = -999

        # half-time leader feature: only valid at P2/OT states (no lookahead at P1)
        if period >= 2 and ht_winner is not None and lead is not None:
            ht_leader_same = 1 if ht_winner == lead else 0
            ht_lead_signed = (ht_home - ht_away) if lead == 'home' else (ht_away - ht_home)
        else:
            ht_leader_same = -1
            ht_lead_signed = -999

        sec = float(r['sec_remaining'])
        rem_half = max(0.0, sec - 1200.0) if period == 1 else sec
        row = dict(
            event_id=e, et_date=r['et_date'], fetched_at=r['fetched_at'],
            period=period, sec_remaining=sec, rem_period=rem_half,
            home_score=hs, away_score=aw, abs_margin=am,
            lead_side=(lead or ''),
            y=int(y), final_margin_leader=int(fml),
            y_1h=int(y_1h), fml_1h=int(fml_1h),
            is_holdout=is_hold,
            home_abbr=r.get('home_abbr') or '', away_abbr=r.get('away_abbr') or '',
            home_leader=(1 if lead == 'home' else (0 if lead == 'away' else -1)),
            lead_age_s=float(round(lead_age_s, 1)),
            leader_peak=int(leader_peak),
            lead_shrank=(1 if lead_shrank else 0),
            came_back=(1 if came_back else 0),
            wire_to_wire=(1 if wire_to_wire else 0),
            p2_wire=int(p2_wire),
            lead_changes=int(lead_changes),
            trail_scored_120=int(tr120), trail_scored_300=int(tr300),
            lead_scored_120=int(ld120), lead_scored_300=int(ld300),
            trail_drought_s=float(round(trail_drought_s, 1)),
            lead_drought_s=float(round(lead_drought_s, 1)),
            lead_peak_ratio=float(lead_peak_ratio),
            dm120=(None if dm120 is None else float(dm120)),
            dm300=(None if dm300 is None else float(dm300)),
            ht_leader_same=int(ht_leader_same),
            ht_lead_signed=int(ht_lead_signed),
            total_points=hs + aw,
            margin_x_min=round(am / max(1.0, sec / 60.0), 3),
        )
        for M in SUST_M:
            row[f'sust_{M}'] = float(sust.get(M, 0.0))
        srows.append(row)

sdf = pd.DataFrame(srows)
print('missing final events', len(missing_final), 'rows y<0', int(sdf['y'].lt(0).sum()))
print('rows by holdout', sdf['is_holdout'].value_counts().to_dict())
print('1H outcome known P1 rows', int((sdf['y_1h'] >= 0).sum()),
      'games', sdf.loc[sdf['y_1h'] >= 0, 'event_id'].nunique())
print('dates:', len(sorted(sdf['et_date'].unique())))

os.makedirs(f'{HERE}/panel', exist_ok=True)
sdf.to_parquet(f'{HERE}/panel/live_states_panel_r2.parquet', index=False)
print('saved state panel', sdf.shape)

# ---------- live quote panel ----------
emap = json.load(open(f'{QC}/event_game_map.json'))
ev2map = {}
for k, v in emap.items():
    gid = str(v.get('game_id'))
    ev2map[gid] = dict(code=k, home=v.get('home'), away=v.get('away'),
                       start_utc=v.get('start_utc'), game_day=v.get('game_day'))
code2ev = {v['code']: gid for gid, v in ev2map.items()}

snaps = collections.defaultdict(list)
for r in srows:
    snaps[r['event_id']].append((parse_ts(r['fetched_at']).timestamp(), r['fetched_at'],
                                 r['period'], r['sec_remaining'], r['abs_margin']))
timelines = {}
for e, rows in snaps.items():
    rows.sort(key=lambda x: x[0])
    timelines[e] = ([x[0] for x in rows], rows)

SERIES = ('KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMB1H', 'KXNCAAMB1HSPREAD')
qrows = []
for line in open(f'{QC}/quotes.jsonl'):
    if 'KXNCAAMB' not in line:
        continue
    try:
        d = json.loads(line)
    except Exception:
        continue
    ser = d.get('series')
    if ser not in SERIES:
        continue
    et = d.get('event_ticker') or ''
    code = et.split('-', 1)[1] if '-' in et else ''
    gid = code2ev.get(code)
    if gid is None or gid not in timelines:
        continue
    t = parse_ts(d['observed_at'])
    tt = t.timestamp()
    ts_list, rows = timelines[gid]
    i = bisect.bisect_right(ts_list, tt) - 1
    if i < 0:
        continue
    age = tt - ts_list[i]
    if age < 0 or age > 180:
        continue
    st = rows[i]
    if ser in ('KXNCAAMB1H', 'KXNCAAMB1HSPREAD') and int(st[2]) != 1:
        continue
    yb, ya = d.get('yb'), d.get('ya')
    title = d.get('yes_sub_title') or ''
    line_val = d.get('floor_strike')
    qrows.append(dict(
        event_id=gid, observed_at=d['observed_at'], series=ser, ticker=d.get('ticker'),
        yb=yb, ya=ya, title=title, floor_strike=line_val,
        state_age_s=float(age), state_fetched_at=st[1],
        state_period=st[2], state_sec_remaining=st[3], state_abs_margin=st[4],
    ))

qdf = pd.DataFrame(qrows)
print('live-matched quote rows', len(qdf))
if len(qdf):
    print('series rows', qdf['series'].value_counts().to_dict())
    print('events', qdf['event_id'].nunique())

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
    for suf in (' wins by over', ' wins the 1st half by over', ' wins the 1st half',
                ' wins', ' in the 1st half'):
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
        th = set(t.split()); sh = set(hm.split()); sw = set(aw.split())
        if len(th & sh) > len(th & sw):
            side = 'home'
        elif len(th & sw) > len(th & sh):
            side = 'away'
    if not side:
        unmatched[row['series']] += 1
    qdf.iat[idx, qdf.columns.get_loc('team_side')] = side
    qdf.iat[idx, qdf.columns.get_loc('team_name')] = tn

print('team mapping unmatched', dict(unmatched),
      'matched share', round(1 - sum(unmatched.values()) / max(1, len(qdf)), 4))
qdf.to_parquet(f'{HERE}/panel/live_quotes_panel_r2.parquet', index=False)
print('saved quote panel')
