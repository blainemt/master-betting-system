#!/usr/bin/env python3
"""Exp 290: NHL referee first-seen probe. Spec exp290_SPEC_nhl_ref_probe.md (hash exp290_SHA256.txt). Public plain GETs only.
  python3 research/strategy_lab/exp290_nhl_ref_probe.py capture   (every cycle; repo root) -> exp290_forward/captures.jsonl, first_seen.json; prints a summary"""
import os, sys, json, time, datetime, subprocess
H = os.path.dirname(os.path.abspath(__file__)); FW = os.path.join(H, 'exp290_forward'); os.makedirs(FW, exist_ok=True)
PT = datetime.timezone(datetime.timedelta(hours=-8)); ET = datetime.timezone(datetime.timedelta(hours=-5)); UTC = datetime.timezone.utc
def get(u):
    p = subprocess.run(['curl', '-s', '-m', '30', '-A', 'Mozilla/5.0', '-w', '\n%{http_code}', u], capture_output=True, text=True); b, _, c = p.stdout.rpartition('\n')
    try: return c, json.loads(b)
    except Exception: return c, None
def main():
    t = datetime.datetime.now(UTC); et = t.astimezone(ET).date(); fs_p = os.path.join(FW, 'first_seen.json'); fs = json.load(open(fs_p)) if os.path.exists(fs_p) else {}; n = 0; seen_now = 0; games = {}
    for d in (et, et + datetime.timedelta(days=1)):
        c, j = get(f'https://api-web.nhle.com/v1/schedule/{d}')
        if c != '200' or not j: print('schedule fail', d, c); continue
        for day in j.get('gameWeek', []):
            if day.get('date') != str(d): continue
            for g in day['games']: games[g['id']] = g
    for gid, g in sorted(games.items()):
        if g.get('gameState') in ('OFF', 'FINAL'): continue
        c, j = get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail'); time.sleep(0.4)
        gi = (j or {}).get('gameInfo') or {}; nr = len(gi.get('referees') or []); nl = len(gi.get('linesmen') or []); st = datetime.datetime.fromisoformat(g['startTimeUTC'].replace('Z', '+00:00')); lead = (st - t).total_seconds() / 3600
        row = dict(capture_pt=t.astimezone(PT).isoformat(timespec='seconds'), capture_utc=t.isoformat(timespec='seconds'), game_id=gid, away=g['awayTeam']['abbrev'], home=g['homeTeam']['abbrev'], start_utc=g['startTimeUTC'], state=g.get('gameState'), http=c, n_refs=nr, n_linesmen=nl, lead_h=round(lead, 2), refs=[x['fullName']['default'] for x in gi.get('referees') or []])
        open(os.path.join(FW, 'captures.jsonl'), 'a').write(json.dumps(row) + '\n'); n += 1
        if nr >= 2: seen_now += 1
        if nr >= 2 and str(gid) not in fs: fs[str(gid)] = dict(first_seen_pt=row['capture_pt'], lead_h=row['lead_h'], state=row['state'], away=row['away'], home=row['home'], start_utc=row['start_utc'], refs=row['refs'])
    json.dump(fs, open(fs_p, 'w'), indent=1); print(json.dumps(dict(captured_games=n, with_refs_now=seen_now, first_seen_total=len(fs), at_pt=t.astimezone(PT).isoformat(timespec='seconds'))))
if __name__ == '__main__': main()
