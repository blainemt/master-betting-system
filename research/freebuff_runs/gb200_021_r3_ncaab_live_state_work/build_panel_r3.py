#!/usr/bin/env python3
"""GB200-021-R3 NCAAB E_live_state refill pass 3: build state + quote panel.
Adds NEW features vs R1/R2: pregame market context from settled_last_pretip
(pregame win prob, spread, total, 1H lines), pace vs pregame total,
points scored by trailing/leading side in last 120/300 s, leader max deficit,
lead-time share, plus OT-only family support.
Read-only on derived research files. Writes only inside this new work dir.
"""
import json, glob, collections, os, bisect, unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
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

# ---------------- pregame market context ----------------
pre = pd.read_parquet(f'{QC}/settled_last_pretip.parquet')


def pick_main_line(grp, line_col='strike'):
    if len(grp) == 0:
        return None
    g = grp.dropna(subset=[line_col, 'ya']).copy()
    if len(g) == 0:
        return None
    g['mm'] = g['ya']
    if 'yb' in g.columns and g['yb'].notna().any():
        g['mm'] = np.where(g['yb'].notna(), (g['ya'] + g['yb']) / 2.0, g['ya'])
    g['dist'] = (g['mm'] - 0.5).abs()
    g = g.sort_values(['dist', 'strike'])
    return float(g.iloc[0][line_col])


preg = {}
for gid, grp in pre.groupby('game_id'):
    eid = str(int(gid))
    rec = dict(preg_home_prob=np.nan, preg_home_margin=np.nan, preg_total=np.nan,
               preg_1h_home_prob=np.nan, preg_1h_home_margin=np.nan,
               preg_1h_total=np.nan)
    ml = grp[grp['series'] == 'KXNCAAMBGAME']
    h = ml[ml['side'] == 1.0]
    a = ml[ml['side'] == -1.0]
    if len(h) and len(a):
        hm = pick_main_line(h, 'strike') if False else None
        hya, hyb = float(h.iloc[0]['ya']), float(h.iloc[0]['yb'])
        aya, ayb = float(a.iloc[0]['ya']), float(a.iloc[0]['yb'])
        hmid = (hya + hyb) / 2.0 if not np.isnan(hyb) else hya
        amid = (aya + ayb) / 2.0 if not np.isnan(ayb) else aya
        if hmid + amid > 0:
            rec['preg_home_prob'] = hmid / (hmid + amid)
    tot = grp[grp['series'] == 'KXNCAAMBTOTAL']
    if len(tot):
        v = pick_main_line(tot, 'strike')
        if v is not None:
            rec['preg_total'] = v
    spr = grp[grp['series'] == 'KXNCAAMBSPREAD']
    if len(spr) and not np.isnan(rec['preg_home_prob']):
        fav_side = 1.0 if rec['preg_home_prob'] >= 0.5 else -1.0
        f = spr[spr['side'] == fav_side]
        v = pick_main_line(f, 'strike')
        if v is not None:
            rec['preg_home_margin'] = v if fav_side == 1.0 else -v
    ml1 = grp[grp['series'] == 'KXNCAAMB1H']
    h1 = ml1[ml1['side'] == 1.0]
    a1 = ml1[ml1['side'] == -1.0]
    if len(h1) and len(a1):
        hya, hyb = float(h1.iloc[0]['ya']), float(h1.iloc[0]['yb'])
        aya, ayb = float(a1.iloc[0]['ya']), float(a1.iloc[0]['yb'])
        hmid = (hya + hyb) / 2.0 if not np.isnan(hyb) else hya
        amid = (aya + ayb) / 2.0 if not np.isnan(ayb) else aya
        if hmid + amid > 0:
            rec['preg_1h_home_prob'] = hmid / (hmid + amid)
    tot1 = grp[grp['series'] == 'KXNCAAMB1HTOTAL']
    if len(tot1):
        v = pick_main_line(tot1, 'strike')
        if v is not None:
            rec['preg_1h_total'] = v
    spr1 = grp[grp['series'] == 'KXNCAAMB1HSPREAD']
    if len(spr1):
        p1h = rec['preg_1h_home_prob'] if not np.isnan(rec['preg_1h_home_prob']) else rec['preg_home_prob']
        if not np.isnan(p1h):
            fav_side = 1.0 if p1h >= 0.5 else -1.0
            v = pick_main_line(spr1[spr1['side'] == fav_side], 'strike')
            if v is not None:
                rec['preg_1h_home_margin'] = v if fav_side == 1.0 else -v
    preg[eid] = rec

print('pregame recs', len(preg),
      'with home prob', sum(1 for v in preg.values() if not np.isnan(v['preg_home_prob'])),
      'with spread', sum(1 for v in preg.values() if not np.isnan(v['preg_home_margin'])),
      'with total', sum(1 for v in preg.values() if not np.isnan(v['preg_total'])),
      'with 1h prob', sum(1 for v in preg.values() if not np.isnan(v['preg_1h_home_prob'])))

by_ev = collections.defaultdict(list)
for r in ded:
    by_ev[r['event_id']].append(r)


def val_at(times, ams, target, tol=90):
    i = bisect.bisect_right(times, target) - 1
    if i < 0:
        return None
    if target - times[i] > tol:
        return None
    return ams[i]


def pts_window(times, hss, aws, tts, window, tol=120):
    target = tts - window
    i = bisect.bisect_right(times, target) - 1
    if i < 0:
        return None
    if target - times[i] > tol:
        return None
    return hss[i], aws[i]


srows = []
missing_final = set()
for e, rows in by_ev.items():
    rows.sort(key=lambda r: parse_ts(r['fetched_at']))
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
    max_def = {'home': 0, 'away': 0}
    lead_time = {'home': 0.0, 'away': 0.0, 'tie': 0.0}
    stint_start_ts = None
    stint_side = None
    last_ts = None
    lead_changes = 0
    prev_lead = None
    hist = []
    times = []
    ams = []
    hss = []
    aws = []
    last_below = {M: None for M in SUST_M}
    last_inc = {'home': None, 'away': None}
    prev_hs = prev_aw = None
    p2_ever_led = {'home': False, 'away': False}
    first_ts = parse_ts(rows[0]['fetched_at']) if rows else None
    pg = preg.get(e, {})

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

        # accumulate lead time using interval since previous snapshot
        if last_ts is not None:
            dt = (ts - last_ts).total_seconds()
            dt = max(0.0, min(dt, 120.0))
            key = prev_lead if prev_lead is not None else 'tie'
            lead_time[key] += dt

        # max deficit faced by each side so far (include current state)
        if mh < 0:
            max_def['home'] = max(max_def['home'], -mh)
        elif mh > 0:
            max_def['away'] = max(max_def['away'], mh)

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
            maxdef_leader = max_def[lead]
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
            maxdef_leader = None
            sust = {M: 0.0 for M in SUST_M}
            for M in SUST_M:
                last_below[M] = ts

        dm120 = dm300 = None
        m120 = val_at(times, ams, tts - 120)
        m300 = val_at(times, ams, tts - 300)
        if m120 is not None:
            dm120 = am - m120
        if m300 is not None:
            dm300 = am - m300

        # points in last 120/300 s by side
        trail_pts_120 = trail_pts_300 = lead_pts_120 = lead_pts_300 = both_pts_300 = None
        if lead is not None:
            w120 = pts_window(times, hss, aws, tts, 120)
            w300 = pts_window(times, hss, aws, tts, 300)
            if w120 is not None:
                old_h, old_a = w120
                if lead == 'home':
                    lead_pts_120 = hs - old_h
                    trail_pts_120 = aw - old_a
                else:
                    lead_pts_120 = aw - old_a
                    trail_pts_120 = hs - old_h
            if w300 is not None:
                old_h, old_a = w300
                both_pts_300 = (hs + aw) - (old_h + old_a)
                if lead == 'home':
                    lead_pts_300 = hs - old_h
                    trail_pts_300 = aw - old_a
                else:
                    lead_pts_300 = aw - old_a
                    trail_pts_300 = hs - old_h

        tracked_s = (ts - first_ts).total_seconds() if first_ts is not None else 0.0
        if lead is not None and tracked_s > 0:
            lead_time_share = lead_time[lead] / tracked_s
        else:
            lead_time_share = None

        # pace / projected total (regulation only)
        sec = float(r['sec_remaining'])
        rem_half = max(0.0, sec - 1200.0) if period == 1 else sec
        proj_total = None
        if period <= 2:
            elapsed = max(0.0, 2400.0 - sec)
            if elapsed >= 300.0:
                proj_total = round((hs + aw) * 2400.0 / elapsed, 2)

        hist.append((ts, hs, aw))
        times.append(tts)
        ams.append(am)
        hss.append(hs)
        aws.append(aw)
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

        if period >= 2 and ht_winner is not None and lead is not None:
            ht_leader_same = 1 if ht_winner == lead else 0
            ht_lead_signed = (ht_home - ht_away) if lead == 'home' else (ht_away - ht_home)
        else:
            ht_leader_same = -1
            ht_lead_signed = -999

        # pregame context relative to current leader
        ph = pg.get('preg_home_prob', np.nan)
        pg_m = pg.get('preg_home_margin', np.nan)
        pg_t = pg.get('preg_total', np.nan)
        if lead is not None and not np.isnan(ph):
            preg_leader_prob = ph if lead == 'home' else 1.0 - ph
            preg_leader_fav = 1 if preg_leader_prob >= 0.5 else 0
        else:
            preg_leader_prob = np.nan
            preg_leader_fav = -1
        if lead is not None and not np.isnan(pg_m):
            preg_leader_margin = pg_m if lead == 'home' else -pg_m
            margin_vs_preg = am - preg_leader_margin
        else:
            preg_leader_margin = np.nan
            margin_vs_preg = np.nan
        pace_delta = (proj_total - pg_t) if (proj_total is not None and not np.isnan(pg_t)) else None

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
            trail_pts_120=(None if trail_pts_120 is None else float(trail_pts_120)),
            trail_pts_300=(None if trail_pts_300 is None else float(trail_pts_300)),
            lead_pts_120=(None if lead_pts_120 is None else float(lead_pts_120)),
            lead_pts_300=(None if lead_pts_300 is None else float(lead_pts_300)),
            both_pts_300=(None if both_pts_300 is None else float(both_pts_300)),
            maxdef_leader=(None if maxdef_leader is None else int(maxdef_leader)),
            lead_time_share=(None if lead_time_share is None else round(float(lead_time_share), 4)),
            proj_total=proj_total,
            pace_delta=(None if pace_delta is None else round(float(pace_delta), 3)),
            preg_home_prob=(None if np.isnan(ph) else round(float(ph), 5)),
            preg_home_margin=(None if np.isnan(pg_m) else float(pg_m)),
            preg_total=(None if np.isnan(pg_t) else float(pg_t)),
            preg_1h_home_prob=(None if np.isnan(pg.get('preg_1h_home_prob', np.nan))
                               else round(float(pg['preg_1h_home_prob']), 5)),
            preg_1h_home_margin=(None if np.isnan(pg.get('preg_1h_home_margin', np.nan))
                                 else float(pg['preg_1h_home_margin'])),
            preg_1h_total=(None if np.isnan(pg.get('preg_1h_total', np.nan))
                           else float(pg['preg_1h_total'])),
            preg_leader_prob=(None if np.isnan(preg_leader_prob) else round(float(preg_leader_prob), 5)),
            preg_leader_fav=int(preg_leader_fav),
            preg_leader_margin=(None if np.isnan(preg_leader_margin) else float(preg_leader_margin)),
            margin_vs_preg=(None if np.isnan(margin_vs_preg) else round(float(margin_vs_preg), 3)),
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
print('pregame coverage events with prob',
      int(sdf.groupby('event_id')['preg_home_prob'].first().notna().sum()),
      'with spread', int(sdf.groupby('event_id')['preg_home_margin'].first().notna().sum()),
      'with total', int(sdf.groupby('event_id')['preg_total'].first().notna().sum()))

os.makedirs(f'{HERE}/panel', exist_ok=True)
sdf.to_parquet(f'{HERE}/panel/live_states_panel_r3.parquet', index=False)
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
qdf.to_parquet(f'{HERE}/panel/live_quotes_panel_r3.parquet', index=False)
print('saved quote panel')
