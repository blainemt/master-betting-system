#!/usr/bin/env python3
"""Read-only lineup / minutes / TOI snapshot logger (Correlation Analyst).

Usage: python3 lineup_toi_logger.py --date 2026-12-09 [--sports nhl,nba] [--nba-top 9] [--sleep 1.0]
Writes ONLY under /workspace/correlation_work/lineup_snapshots/<date>/<HHMMPT>/ .
Plain GETs against free public endpoints (see LINEUP_TOI_FEED_SPEC.md). It never opens a live DB;
it reads at most data/raw/nba_box/*.json and data/raw/nhl_box (files) for team rotation info.
Outputs per run: raw_* files, manifest.json (url/status/bytes), flags.json (one row per rotation player).
"""
import argparse, csv, glob, gzip, hashlib, json, os, re, subprocess, sys, time, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone

REPO = '/workspace/master-betting'
OUT_ROOT = '/workspace/correlation_work/lineup_snapshots'
UA = 'Mozilla/5.0 (X11; Linux x86_64) lineup-toi-logger/1.0'
PT = timezone(timedelta(hours=-8))   # December: PST
ET = timezone(timedelta(hours=-5))

ap = argparse.ArgumentParser()
ap.add_argument('--date', required=True, help='slate date, America/Los_Angeles, YYYY-MM-DD')
ap.add_argument('--sports', default='nhl,nba')
ap.add_argument('--nba-top', type=int, default=9, help='NBA: per team, fetch game logs for top-N by minutes in latest local box')
ap.add_argument('--nhl-max-per-team', type=int, default=14)
ap.add_argument('--sleep', type=float, default=1.0)
ap.add_argument('--out', default=OUT_ROOT)
ap.add_argument('--dry', action='store_true', help='do not fetch per-player game logs')
A = ap.parse_args()

now = datetime.now(PT)
RUN = os.path.join(A.out, A.date, now.strftime('%H%M') + 'PT')
os.makedirs(RUN, exist_ok=True)
MAN = []
_last = [0.0]


def fetch(url, name=None, binary=False, tries=1):
    wait = A.sleep - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    code, data = 0, b''
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'})
        with urllib.request.urlopen(req, timeout=30) as r:
            code, data = r.status, r.read()
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:
        code = -1
    _last[0] = time.time()
    MAN.append({'url': url, 'status': code, 'bytes': len(data), 'sha12': hashlib.sha256(data).hexdigest()[:12], 'file': name, 'at': datetime.now(PT).isoformat(timespec='seconds')})
    if name and code == 200:
        with open(os.path.join(RUN, name), 'wb') as fh:
            fh.write(data)
    return code, data


def jget(url, name=None):
    code, data = fetch(url, name)
    if code == 200:
        try:
            return json.loads(data)
        except Exception:
            return None
    return None


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z ]', '', s.replace('-', ' ')).strip()


def mmss(t):
    try:
        m, s = str(t).split(':'); return int(m) + int(s) / 60
    except Exception:
        return None


def trend(vals):
    """vals: chronological list of minutes (None dropped). Returns recent5, season, drop%, n."""
    v = [x for x in vals if x is not None]
    if len(v) < 6:
        return {'n_games': len(v), 'recent5': None, 'season': None, 'drop_pct': None}
    r5 = sum(v[-5:]) / 5
    seas = sum(v) / len(v)           # includes the recent 5 (conservative)
    return {'n_games': len(v), 'recent5': round(r5, 2), 'season': round(seas, 2), 'drop_pct': round(100 * (seas - r5) / seas, 1) if seas else None}


flags = []
summary = {'run': RUN, 'date': A.date, 'at': now.isoformat(timespec='seconds'), 'games': {}}

# ---------------------------------------------------------------- NHL
if 'nhl' in A.sports:
    sched = jget(f'https://api-web.nhle.com/v1/schedule/{A.date}', 'raw_nhl_schedule.json')
    games = []
    if sched:
        for w in sched.get('gameWeek', []):
            if w.get('date') == A.date:
                games = w.get('games', [])
    summary['games']['nhl'] = [{'id': g['id'], 'away': g['awayTeam']['abbrev'], 'home': g['homeTeam']['abbrev'], 'start_utc': g['startTimeUTC'], 'state': g['gameState']} for g in games]
    teams = sorted({g['awayTeam']['abbrev'] for g in games} | {g['homeTeam']['abbrev'] for g in games})
    for g in games:
        jget(f"https://api-web.nhle.com/v1/gamecenter/{g['id']}/landing", f"raw_nhl_{g['id']}_landing.json")
        jget(f"https://api-web.nhle.com/v1/gamecenter/{g['id']}/right-rail", f"raw_nhl_{g['id']}_rightrail.json")
    # starting goalies (one page)
    sg = {}
    code, data = fetch('https://www.dailyfaceoff.com/starting-goalies', 'raw_dfo_starting_goalies.html')
    if code == 200:
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', data.decode('utf8', 'ignore'), re.S)
        if m:
            for x in json.loads(m.group(1))['props']['pageProps'].get('data', []):
                sg[x['homeTeamAbbreviation']] = {'goalie': x.get('homeGoalieName'), 'strength': x.get('homeNewsStrengthName')}
                sg[x['awayTeamAbbreviation']] = {'goalie': x.get('awayGoalieName'), 'strength': x.get('awayNewsStrengthName')}
    # local boxes (read-only files) for TOI history per playerId
    toi_hist = {}
    for f in sorted(glob.glob(f'{REPO}/data/raw/nhl_box/*.json')):
        try:
            b = json.load(open(f))
        except Exception:
            continue
        gd = b.get('gameDate')
        pb = b.get('playerByGameStats') or {}
        for side in ('awayTeam', 'homeTeam'):
            t = pb.get(side) or {}
            for pos in ('forwards', 'defense'):
                for p in t.get(pos, []):
                    toi_hist.setdefault(p['playerId'], []).append((gd, mmss(p.get('toi'))))
    for t in teams:
        slug = None
        d = None
        opp = [g for g in games if t in (g['awayTeam']['abbrev'], g['homeTeam']['abbrev'])][0]
        ros = jget(f'https://api-web.nhle.com/v1/roster/{t}/20262027', f'raw_nhl_roster_{t}.json') or {}
        rmap = {}
        for grp in ('forwards', 'defensemen'):
            for p in ros.get(grp, []):
                full = f"{p['firstName']['default']} {p['lastName']['default']}"
                rmap[norm(full)] = {'id': p['id'], 'jersey': p.get('sweaterNumber'), 'pos': p.get('positionCode')}
        # DFO team slug from the page list (slug = lowercase hyphen team name)
        names = {'ANA': 'anaheim-ducks', 'BOS': 'boston-bruins', 'BUF': 'buffalo-sabres', 'CGY': 'calgary-flames', 'CAR': 'carolina-hurricanes', 'CHI': 'chicago-blackhawks', 'COL': 'colorado-avalanche', 'CBJ': 'columbus-blue-jackets', 'DAL': 'dallas-stars', 'DET': 'detroit-red-wings', 'EDM': 'edmonton-oilers', 'FLA': 'florida-panthers', 'LAK': 'los-angeles-kings', 'MIN': 'minnesota-wild', 'MTL': 'montreal-canadiens', 'NSH': 'nashville-predators', 'NJD': 'new-jersey-devils', 'NYI': 'new-york-islanders', 'NYR': 'new-york-rangers', 'OTT': 'ottawa-senators', 'PHI': 'philadelphia-flyers', 'PIT': 'pittsburgh-penguins', 'SJS': 'san-jose-sharks', 'SEA': 'seattle-kraken', 'STL': 'st-louis-blues', 'TBL': 'tampa-bay-lightning', 'TOR': 'toronto-maple-leafs', 'UTA': 'utah-mammoth', 'VAN': 'vancouver-canucks', 'VGK': 'vegas-golden-knights', 'WSH': 'washington-capitals', 'WPG': 'winnipeg-jets'}
        slug = names.get(t)
        code, data = fetch(f'https://www.dailyfaceoff.com/teams/{slug}/line-combinations', f'raw_dfo_{t}.html') if slug else (0, b'')
        players = []
        if code == 200:
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', data.decode('utf8', 'ignore'), re.S)
            if m:
                comb = json.loads(m.group(1))['props']['pageProps']['combinations']
                players = comb.get('players', [])
                upd = comb.get('updatedAt')
        by = {}
        for p in players:
            by.setdefault(norm(p['name']), []).append(p)
        outs = [p['name'] for p in players if p.get('injuryStatus') in ('out', 'ir')]
        rot = [p for p in players if p['groupIdentifier'] in ('f1', 'f2', 'f3', 'd1', 'd2', 'd3', 'pp1', 'pp2')]
        seen = set()
        n_taken = 0
        for p in rot:
            nm = norm(p['name'])
            if nm in seen:
                continue
            seen.add(nm)
            if n_taken >= A.nhl_max_per_team:
                break
            n_taken += 1
            groups = sorted({q['groupIdentifier'] for q in by.get(nm, [])})
            r = rmap.get(nm)
            pid = r['id'] if r else None
            hist = None
            src = None
            if pid:
                local = sorted((x for x in toi_hist.get(pid, []) if x[0] and x[0] < A.date), key=lambda x: x[0])
                hist = [x[1] for x in local]
                src = 'local_nhl_box'
                if not A.dry and len(hist) < 20:  # fetch the season game log when local history is thin
                    gl = jget(f'https://api-web.nhle.com/v1/player/{pid}/game-log/20262027/2')
                    if gl and gl.get('gameLog'):
                        rows = sorted(gl['gameLog'], key=lambda x: x['gameDate'])
                        hist = [mmss(x.get('toi')) for x in rows if x['gameDate'] < A.date]
                        src = 'api_game_log'
            tr = trend(hist or [])
            flags.append({'sport': 'nhl', 'date': A.date, 'team': t, 'opp': (opp['homeTeam']['abbrev'] if opp['awayTeam']['abbrev'] == t else opp['awayTeam']['abbrev']),
                          'game_id': opp['id'], 'player': p['name'], 'player_id': pid, 'jersey': r['jersey'] if r else None, 'pos': r['pos'] if r else p.get('positionIdentifier'),
                          'lines': groups, 'injury_status': p.get('injuryStatus'), 'toi_source': src, 'goalie': sg.get(t), 'teammates_out': outs, 'dfo_updated': upd if code == 200 else None, **{('toi_' + k if k != 'n_games' else k): v for k, v in tr.items()}})
        if not players:
            flags.append({'sport': 'nhl', 'date': A.date, 'team': t, 'error': f'no DFO lines (status {code})'})

# ---------------------------------------------------------------- NBA
if 'nba' in A.sports:
    ymd = A.date.replace('-', '')
    sb = jget(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ymd}', 'raw_espn_nba_scoreboard.json')
    ev = []
    for e in (sb or {}).get('events', []):
        st = datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(PT)
        if st.strftime('%Y-%m-%d') == A.date:
            comp = e['competitions'][0]['competitors']
            ev.append({'id': e['id'], 'short': e['shortName'], 'start_pt': st.isoformat(timespec='minutes'), 'teams': {c['homeAway']: c['team']['abbreviation'] for c in comp}, 'team_ids': {c['homeAway']: c['team']['id'] for c in comp}})
    summary['games']['nba'] = ev
    if ev:
        inj = jget('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries', 'raw_espn_nba_injuries.json') or {}
        inj_by_team = {}
        for t in inj.get('injuries', []):
            for i in t.get('injuries', []):
                inj_by_team.setdefault(t['displayName'], []).append({'name': i['athlete']['displayName'], 'status': i.get('status'), 'date': i.get('date'), 'comment': (i.get('shortComment') or '')[:160]})
        # official PDF: newest posted edition for the ET date (stamps on :00/:30)
        et = datetime.now(ET)
        pdf_text = None
        for back in range(0, 8 * 2):
            tt = et - timedelta(minutes=30 * back)
            tt = tt.replace(minute=0 if tt.minute < 30 else 30, second=0, microsecond=0)
            stamp = f"{(tt.hour % 12) or 12:02d}_{tt.minute:02d}{'AM' if tt.hour < 12 else 'PM'}"
            code, data = fetch(f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{tt.strftime('%Y-%m-%d')}_{stamp}.pdf", f'raw_nba_injury_{tt.strftime("%Y-%m-%d")}_{stamp}.pdf')
            if code == 200 and data[:4] == b'%PDF':
                p = os.path.join(RUN, f'raw_nba_injury_{tt.strftime("%Y-%m-%d")}_{stamp}.pdf')
                pdf_text = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True).stdout
                open(p.replace('.pdf', '.txt'), 'w').write(pdf_text)
                break
        # local ESPN box history for rotation and minutes
        hist = {}
        last_team_box = {}
        for f in glob.glob(f'{REPO}/data/raw/nba_box/*.json'):
            try:
                b = json.load(open(f))
            except Exception:
                continue
            gd = b['date'][:10]
            for tm in b.get('players', []):
                ab = tm['team']['abbreviation']
                for s in tm.get('statistics', []):
                    for a in s.get('athletes', []):
                        st_ = a.get('stats') or [None]; mn = st_[0]
                        try:
                            mn = float(mn)
                        except Exception:
                            mn = None
                        hist.setdefault((ab, a['athlete']['id']), []).append((gd, mn, a['athlete']['displayName'], a['athlete'].get('jersey')))
        for e in ev:
            for side in ('home', 'away'):
                ab = e['teams'][side]
                cand = {k: v for k, v in hist.items() if k[0] == ab}
                tot = {k: sum(m for _, m, _, _ in v if m) / max(1, len([m for _, m, _, _ in v if m])) for k, v in cand.items()}
                top = sorted(tot, key=lambda k: -tot[k])[:A.nba_top]
                for k in top:
                    pid = k[1]
                    name, jersey = cand[k][-1][2], cand[k][-1][3]
                    mins = None
                    src = 'local_nba_box'
                    series = [m for gd, m, _, _ in sorted(cand[k]) if gd < A.date]
                    if not A.dry:
                        gl = jget(f'https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/gamelog')
                        if gl:
                            evs = gl.get('events', {})
                            rows = []
                            for st in gl.get('seasonTypes', []):
                                for cat in st.get('categories', []):
                                    for x in cat.get('events', []):
                                        meta = evs.get(x['eventId'], {})
                                        rows.append((meta.get('gameDate', '')[:10], x['stats'][0]))
                            rows = sorted(set(rows))
                            series = []
                            for gd, m in rows:
                                try:
                                    if gd < A.date: series.append(float(m))
                                except Exception:
                                    pass
                            src = 'espn_gamelog'
                    tr = trend(series)
                    outs = [i for i in inj_by_team.get(next((n for n in inj_by_team if n.endswith(ab) or ab in n), ''), []) if i['status'] in ('Out',)]
                    flags.append({'sport': 'nba', 'date': A.date, 'team': ab, 'game_id': e['id'], 'player': name, 'player_id': pid, 'jersey': jersey, 'min_source': src,
                                  'espn_status': next((i['status'] for t in inj_by_team.values() for i in t if norm(i['name']) == norm(name)), None), 'teammates_out_espn': [i['name'] for i in outs], **{('min_' + k if k != 'n_games' else k): v for k, v in tr.items()}})
        summary['nba_official_pdf_rows'] = len((pdf_text or '').splitlines())
        json.dump(inj_by_team, open(os.path.join(RUN, 'espn_nba_injuries_by_team.json'), 'w'))

json.dump(flags, open(os.path.join(RUN, 'flags.json'), 'w'), indent=1)
json.dump(MAN, open(os.path.join(RUN, 'manifest.json'), 'w'), indent=1)
summary['n_flag_rows'] = len(flags)
summary['requests'] = len(MAN)
summary['non200'] = [m['url'] for m in MAN if m['status'] != 200]
json.dump(summary, open(os.path.join(RUN, 'summary.json'), 'w'), indent=1)
print(json.dumps({k: summary[k] for k in ('run', 'n_flag_rows', 'requests', 'non200')}, indent=1))
