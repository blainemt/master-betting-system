#!/usr/bin/env python3
"""Standalone near-tip NHL sidecar (NHL Specialist).

Free public sources only: NHL api-web schedule, DailyFaceoff starting goalies, ESPN NHL injuries.
Reads data/predictions/nhl_<date>.json read-only (plain JSON file, never a DB). Never writes it.
Writes research/nhl/near_tip/nhl_near_tip_<date>.{json,md} and latest.json atomically.
See research/nhl/near_tip/README.md for schema and verdict rules.
"""
import argparse, fcntl, html as htmlmod, json, os, re, sys, tempfile, time, unicodedata
import urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent            # research/nhl
REPO = HERE.parents[1]                           # repo root
OUT_DIR = HERE / 'near_tip'
PRED_DIR = REPO / 'data' / 'predictions'
PT = ZoneInfo('America/Los_Angeles')
SCHEMA = 'nhl_near_tip_sidecar/1'
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'

SCHED_URL = 'https://api-web.nhle.com/v1/schedule/{d}'
DFO_URL = 'https://www.dailyfaceoff.com/starting-goalies/{d}'
DFO_TODAY_URL = 'https://www.dailyfaceoff.com/starting-goalies'
ESPN_INJ_URL = 'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries'

UNSTARTED = {'FUT', 'PRE'}
STARTED = {'LIVE', 'CRIT', 'OFF', 'FINAL'}
T90 = (60.0, 105.0)
T30 = (10.0, 59.999)
UNCONF_DEMOTE_MIN = 45.0

NHL_TEAMS = {'ANA','BOS','BUF','CAR','CBJ','CGY','CHI','COL','DAL','DET','EDM','FLA','LAK','MIN','MTL','NJD',
             'NSH','NYI','NYR','OTT','PHI','PIT','SEA','SJS','STL','TBL','TOR','UTA','VAN','VGK','WPG','WSH'}
# ESPN / Kalshi / other aliases -> NHL api-web codes
ALIAS = {'NJ': 'NJD', 'SJ': 'SJS', 'LA': 'LAK', 'TB': 'TBL', 'UTAH': 'UTA', 'LV': 'VGK', 'VEG': 'VGK', 'WAS': 'WSH',
         'CAL': 'CGY', 'MON': 'MTL', 'CLB': 'CBJ', 'NAS': 'NSH', 'ANA': 'ANA', 'ARI': 'UTA', 'PHX': 'UTA'}
TEAM_NAMES = {
    'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Carolina Hurricanes': 'CAR',
    'Columbus Blue Jackets': 'CBJ', 'Calgary Flames': 'CGY', 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL',
    'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA',
    'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL', 'New Jersey Devils': 'NJD',
    'Nashville Predators': 'NSH', 'New York Islanders': 'NYI', 'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT',
    'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'Seattle Kraken': 'SEA', 'San Jose Sharks': 'SJS',
    'St. Louis Blues': 'STL', 'St Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR',
    'Utah Mammoth': 'UTA', 'Utah Hockey Club': 'UTA', 'Vancouver Canucks': 'VAN', 'Vegas Golden Knights': 'VGK',
    'Winnipeg Jets': 'WPG', 'Washington Capitals': 'WSH',
}


def norm_team(t):
    if not t:
        return None
    t = str(t).strip()
    if t in TEAM_NAMES:
        return TEAM_NAMES[t]
    u = t.upper()
    u = ALIAS.get(u, u)
    return u


def norm_name(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace('\u2019', "'").replace('.', '').replace("'", '')
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    s = re.sub(r'[^a-z ]+', ' ', s.replace('-', ' '))
    return ' '.join(s.split())


def now_utc():
    return datetime.now(timezone.utc)


def iso_pt(dt):
    return dt.astimezone(PT).isoformat(timespec='seconds')


def parse_utc(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def fetch(url, timeout=25, tries=2):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode('utf-8', 'replace'), r.geturl()
        except Exception as e:  # noqa
            last = e
            time.sleep(1.0 + i)
    raise RuntimeError(f'{type(last).__name__}: {last}')


# ---------------------------------------------------------------- schedule
def schedule_day(date_str, cache=None):
    """Return list of games on date_str (NHL schedule dates are ET dates)."""
    if cache is not None and date_str in cache:
        return cache[date_str]
    body, _ = fetch(SCHED_URL.format(d=date_str))
    s = json.loads(body)
    games = []
    for wk in s.get('gameWeek', []):
        if wk.get('date') == date_str:
            games = wk.get('games', [])
            break
    if cache is not None:
        cache[date_str] = games
    return games


def slate_games(date_str, cache=None):
    out = []
    for g in schedule_day(date_str, cache):
        if g.get('gameType') not in (2, 3, None):
            continue
        st = parse_utc(g['startTimeUTC'])
        out.append({
            'game_id': str(g['id']),
            'away': norm_team(g['awayTeam']['abbrev']),
            'home': norm_team(g['homeTeam']['abbrev']),
            'start_time_utc': g['startTimeUTC'],
            'start_time_pt': iso_pt(st),
            'game_state': g.get('gameState'),
            'schedule_state': g.get('gameScheduleState'),
            '_start': st,
        })
    out.sort(key=lambda x: (x['_start'], x['game_id']))
    return out


def teams_playing(date_str, cache=None):
    ts = set()
    for g in schedule_day(date_str, cache):
        if g.get('gameScheduleState') in ('PPD', 'CNCL', 'SUSP'):
            continue
        ts.add(norm_team(g['awayTeam']['abbrev']))
        ts.add(norm_team(g['homeTeam']['abbrev']))
    return ts


# ---------------------------------------------------------------- DailyFaceoff
def dfo_status(strength_name, goalie_name):
    if not goalie_name:
        return 'UNKNOWN'
    s = (strength_name or '').strip().lower()
    if s == 'confirmed':
        return 'CONFIRMED'
    if s == 'likely':
        return 'LIKELY'
    if s in ('', 'unconfirmed', 'projected', 'none'):
        return 'UNCONFIRMED'
    if 'confirm' in s and 'un' not in s:
        return 'CONFIRMED'
    if 'likely' in s or 'probable' in s:
        return 'LIKELY'
    return 'UNCONFIRMED'


def parse_dfo_next_data(page):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        return None, None
    pp = json.loads(m.group(1)).get('props', {}).get('pageProps', {})
    page_date = pp.get('date')
    rows = []
    for g in pp.get('data') or []:
        row = {'away': norm_team(g.get('awayTeamAbbreviation') or g.get('awayTeamName')),
               'home': norm_team(g.get('homeTeamAbbreviation') or g.get('homeTeamName')),
               'date': g.get('date'), 'date_gmt': g.get('dateGmt')}
        for side in ('away', 'home'):
            nm = g.get(f'{side}GoalieName')
            row[side + '_goalie'] = {
                'name': nm,
                'status': dfo_status(g.get(f'{side}NewsStrengthName'), nm),
                'dfo_strength': g.get(f'{side}NewsStrengthName'),
                'dfo_goalie_id': g.get(f'{side}GoalieId'),
                'status_updated_utc': g.get(f'{side}NewsCreatedAt'),
                'note': (g.get(f'{side}NewsDetails') or '').strip()[:240] or None,
                'source_name': g.get(f'{side}NewsSourceName'),
            }
        rows.append(row)
    return page_date, rows


def parse_dfo_html(page):
    """Fallback: rendered text. Pattern per game: <Away team> 'at' <Home team> <ISO time> <away goalie> <status> ... <home goalie> <status>."""
    h = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', page, flags=re.S)
    txt = htmlmod.unescape(re.sub(r'<[^>]+>', '\n', h))
    lines = [x.strip() for x in txt.split('\n') if x.strip()]
    rows, page_date = [], None
    m = re.search(r'NHL Starting Goalies - ([A-Z][a-z]+ \d{1,2}, \d{4})', ' '.join(lines))
    if m:
        try:
            page_date = datetime.strptime(m.group(1), '%B %d, %Y').strftime('%Y-%m-%d')
        except ValueError:
            pass
    stat = {'Confirmed', 'Likely', 'Unconfirmed'}
    i = 0
    while i < len(lines) - 3:
        if lines[i] in TEAM_NAMES and lines[i + 1] == 'at' and lines[i + 2] in TEAM_NAMES:
            j = i + 3
            dg = lines[j] if j < len(lines) and re.match(r'\d{4}-\d{2}-\d{2}T', lines[j]) else None
            if dg:
                j += 1
            found = []
            k = j
            while k < len(lines) and len(found) < 2:
                if lines[k] in TEAM_NAMES and k + 1 < len(lines) and lines[k + 1] == 'at':
                    break
                if k + 1 < len(lines) and lines[k + 1] in stat:
                    found.append((lines[k], lines[k + 1]))
                    k += 2
                    continue
                k += 1
            row = {'away': TEAM_NAMES[lines[i]], 'home': TEAM_NAMES[lines[i + 2]], 'date': page_date, 'date_gmt': dg}
            for idx, side in enumerate(('away', 'home')):
                if idx < len(found):
                    nm, st = found[idx]
                    row[side + '_goalie'] = {'name': nm, 'status': dfo_status(st, nm), 'dfo_strength': st,
                                             'dfo_goalie_id': None, 'status_updated_utc': None, 'note': None,
                                             'source_name': None}
                else:
                    row[side + '_goalie'] = {'name': None, 'status': 'UNKNOWN', 'dfo_strength': None,
                                             'dfo_goalie_id': None, 'status_updated_utc': None, 'note': None,
                                             'source_name': None}
            rows.append(row)
            i = k
        else:
            i += 1
    return page_date, rows


def fetch_dfo(date_str, today_pt):
    info = {'ok': False, 'url': None, 'parser': None, 'page_date': None, 'games': 0, 'error': None}
    urls = [DFO_URL.format(d=date_str)]
    if date_str == today_pt:
        urls.append(DFO_TODAY_URL)
    for url in urls:
        try:
            page, final = fetch(url)
        except Exception as e:
            info['error'] = f'{url}: {e}'
            continue
        rows, page_date, parser = None, None, None
        try:
            page_date, rows = parse_dfo_next_data(page)
            parser = '__NEXT_DATA__'
        except Exception as e:
            info['error'] = f'next_data parse: {e}'
            rows = None
        if not rows:
            try:
                page_date, rows = parse_dfo_html(page)
                parser = 'html_fallback'
            except Exception as e:
                info['error'] = f'html parse: {e}'
                rows = None
        if not rows:
            info['error'] = info['error'] or f'{url}: no games parsed'
            continue
        rows = [r for r in rows if (r.get('date') in (None, date_str))]
        if page_date and page_date != date_str:
            info['error'] = f'{url}: page date {page_date} != {date_str}'
            continue
        info.update(ok=True, url=final, parser=parser, page_date=page_date, games=len(rows), error=None)
        return info, {(r['away'], r['home']): r for r in rows}
    return info, {}


# ---------------------------------------------------------------- ESPN injuries
def injury_status(i):
    st = (i.get('status') or '').strip()
    # LTIR / scratch wording only from status + short comment; long comments speculate
    # (e.g. 'figures to serve as a healthy scratch from time to time').
    txt = ' '.join([st, i.get('shortComment') or '',
                    ((i.get('type') or {}).get('description') or '')]).lower()
    if 'long-term injured reserve' in txt or 'ltir' in txt:
        return 'LTIR'
    if re.search(r'(scratched|healthy scratch)', st.lower() + ' ' + (i.get('shortComment') or '').strip().lower())             and not re.search(r'(from time to time|could|may|might|likely)', (i.get('shortComment') or '').lower()):
        return 'SCRATCHED'
    s = st.lower()
    if 'injured reserve' in s or s == 'ir':
        return 'IR'
    if s == 'out' or s.startswith('out'):
        return 'OUT'
    if 'day' in s:
        return 'DAY-TO-DAY'
    if 'questionable' in s:
        return 'QUESTIONABLE'
    if 'doubtful' in s:
        return 'DOUBTFUL'
    if 'suspen' in s:
        return 'OUT'
    return st.upper() or 'UNKNOWN'


def fetch_espn():
    info = {'ok': False, 'url': ESPN_INJ_URL, 'timestamp': None, 'players': 0, 'error': None}
    try:
        body, _ = fetch(ESPN_INJ_URL)
        d = json.loads(body)
    except Exception as e:
        info['error'] = str(e)
        return info, []
    rows = []
    for t in d.get('injuries', []):
        for i in t.get('injuries', []):
            a = i.get('athlete') or {}
            team = norm_team((a.get('team') or {}).get('abbreviation')) or norm_team(t.get('displayName'))
            note = (i.get('shortComment') or '').strip()
            rows.append({
                'player': a.get('displayName'),
                'team': team,
                'status': injury_status(i),
                'espn_status': i.get('status'),
                'injury_type': (i.get('details') or {}).get('type'),
                'note': note[:220],
                'updated_utc': i.get('date'),
                'return_date': (i.get('details') or {}).get('returnDate'),
            })
    info.update(ok=True, timestamp=d.get('timestamp'), players=len(rows))
    return info, rows


# ---------------------------------------------------------------- predictions (read-only)
def load_predictions(date_str):
    p = PRED_DIR / f'nhl_{date_str}.json'
    info = {'path': str(p.relative_to(REPO)), 'exists': p.exists(), 'generated': None, 'players': 0}
    if not p.exists():
        return info, {}
    with open(p) as f:
        d = json.load(f)
    pl = d.get('players') or {}
    if isinstance(pl, list):
        pl = {(x.get('display') or '').lower(): x for x in pl}
    info.update(generated=d.get('generated'), players=len(pl), model_version=d.get('model_version'))
    return info, pl


# ---------------------------------------------------------------- IO
def atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = tempfile.NamedTemporaryFile('w', dir=str(path.parent), prefix='.' + path.name + '.', suffix='.tmp',
                                     delete=False, encoding='utf-8')
    try:
        fd.write(text)
        fd.flush()
        os.fsync(fd.fileno())
        fd.close()
        os.chmod(fd.name, 0o644)
        os.replace(fd.name, path)
    except BaseException:
        try:
            os.unlink(fd.name)
        except OSError:
            pass
        raise


def load_prev(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except Exception as e:
        sys.stderr.write(f'warning: previous sidecar unreadable ({e}); treating as none\n')
        return None


def window_of(mins):
    if T90[0] <= mins <= T90[1]:
        return 'T-90'
    if T30[0] <= mins <= T30[1]:
        return 'T-30'
    return None


def is_started(g, now, sim_now=False):
    # Puck drops at the scheduled start (or later if delayed): before start the game is always pregame,
    # whatever state the schedule reports (lets --now replay a past pregame moment).
    if now < g['_start']:
        return False
    if g['game_state'] in UNSTARTED:
        return False  # delayed start: still pregame
    return True


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description='NHL near-tip scratch/goalie sidecar (standalone, zero DB).')
    ap.add_argument('--date', help='slate date YYYY-MM-DD (default: today PT)')
    ap.add_argument('--window-only', action='store_true', help='only refresh unstarted games in T-90/T-30 not yet refreshed in that window')
    ap.add_argument('--force', action='store_true', help='refresh all unstarted games regardless of window')
    ap.add_argument('--allow-started', action='store_true', help='TESTING ONLY: also refresh games already started')
    ap.add_argument('--dry-run', action='store_true', help='preview; write nothing')
    ap.add_argument('--now', help='TESTING ONLY: override current time (ISO, e.g. 2026-12-17T14:30:00-08:00)')
    ap.add_argument('--out-dir', default=str(OUT_DIR), help='output directory (default research/nhl/near_tip)')
    ap.add_argument('--quiet', action='store_true')
    ap.add_argument('--update-latest', action='store_true', help='also update latest.json when --out-dir is not the default')
    a = ap.parse_args(argv)

    if a.now:
        now = datetime.fromisoformat(a.now)
        if now.tzinfo is None:
            now = now.replace(tzinfo=PT)
        now = now.astimezone(timezone.utc)
    else:
        now = now_utc()
    today_pt = now.astimezone(PT).strftime('%Y-%m-%d')
    date_str = a.date or today_pt
    datetime.strptime(date_str, '%Y-%m-%d')
    out_dir = Path(a.out_dir)
    out_json = out_dir / f'nhl_near_tip_{date_str}.json'
    out_md = out_dir / f'nhl_near_tip_{date_str}.md'
    latest = out_dir / 'latest.json'

    out_dir.mkdir(parents=True, exist_ok=True)
    lockf = open(out_dir / '.sidecar.lock', 'w')
    fcntl.flock(lockf, fcntl.LOCK_EX)

    cache = {}
    try:
        games = slate_games(date_str, cache)
    except Exception as e:
        print(f'error: NHL schedule fetch failed for {date_str}: {e}', file=sys.stderr)
        return 2
    prev = load_prev(out_json)
    prev_games = (prev or {}).get('games', {})
    prev_pf = (prev or {}).get('player_flags', {})

    for g in games:
        g['minutes_to_puck_drop'] = round((g['_start'] - now).total_seconds() / 60.0, 1)
        g['started'] = is_started(g, now)

    # decide which games to refresh
    refresh, windows = set(), {}
    for g in games:
        gid = g['game_id']
        if g['started'] and not a.allow_started:
            continue
        if a.window_only and not a.force:
            w = window_of(g['minutes_to_puck_drop'])
            if not w:
                continue
            done = set((prev_games.get(gid) or {}).get('windows_refreshed') or [])
            if w in done and not (prev_games.get(gid) or {}).get('pregame_missing'):
                continue
            refresh.add(gid)
            windows[gid] = w
        else:
            refresh.add(gid)
            w = window_of(g['minutes_to_puck_drop'])
            if w:
                windows[gid] = w

    # started games whose live state changed -> need a write to record live_game_state (pregame content untouched)
    live_updates = {}
    for g in games:
        if g['started']:
            pg = prev_games.get(g['game_id'])
            if pg is not None and (pg.get('live_game_state') != g['game_state']
                                   or (pg.get('snapshot_pt') and not pg.get('pregame_locked'))):
                live_updates[g['game_id']] = g['game_state']

    missing_started = prev is None and any(g['started'] for g in games)
    if not refresh and not live_updates and not (missing_started and not (a.window_only and not a.force)):
        if a.window_only and not a.force:
            inwin = [g for g in games if not g['started'] and window_of(g['minutes_to_puck_drop'])]
            msg = 'no games in T-90/T-30 window' if not inwin else 'no games need refresh (T-90/T-30 already refreshed)'
        else:
            msg = 'no unstarted games to refresh'
        print(f'{date_str}: {msg} ({len(games)} games on slate); nothing written')
        return 0
    if a.window_only and not a.force and not refresh and live_updates and prev is None:
        print(f'{date_str}: no games in T-90/T-30 window ({len(games)} games on slate); nothing written')
        return 0

    # ---------------- sources
    yday = (datetime.strptime(date_str, '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')
    src = {}
    try:
        b2b_teams = teams_playing(yday, cache)
        src['schedule_yesterday'] = {'ok': True, 'date': yday, 'teams': sorted(b2b_teams)}
    except Exception as e:
        b2b_teams = None
        src['schedule_yesterday'] = {'ok': False, 'date': yday, 'error': str(e)}
    src['schedule'] = {'ok': True, 'url': SCHED_URL.format(d=date_str), 'games': len(games)}

    if refresh:
        dfo_info, dfo = fetch_dfo(date_str, today_pt)
        espn_info, injuries = fetch_espn()
    else:
        dfo_info, dfo, espn_info, injuries = {'ok': None, 'skipped': 'no refresh'}, {}, {'ok': None, 'skipped': 'no refresh'}, []
    src['dailyfaceoff'] = dfo_info
    src['espn_injuries'] = espn_info
    pred_info, preds = load_predictions(date_str)
    src['predictions'] = pred_info

    inj_by = {}
    for r in injuries:
        inj_by.setdefault((norm_name(r['player']), r['team']), []).append(r)
    inj_by_name = {}
    for r in injuries:
        inj_by_name.setdefault(norm_name(r['player']), []).append(r)

    slate_teams = {g['away'] for g in games} | {g['home'] for g in games}
    ts_pt = iso_pt(now)
    new_games = {}
    game_of_team = {}

    for g in games:
        gid = g['game_id']
        game_of_team[g['away']] = (gid, 'away')
        game_of_team[g['home']] = (gid, 'home')
        pg = prev_games.get(gid)
        base_live = {'live_game_state': g['game_state'] if g['started'] else ('PRE' if g['game_state'] == 'PRE' else 'FUT'),
                     'live_state_checked_pt': ts_pt}

        if gid not in refresh:
            if pg is not None:
                rec = dict(pg)
                if g['started']:
                    rec['pregame_locked'] = True if not rec.get('pregame_missing') else rec.get('pregame_locked', False)
                    rec.update(base_live)
                else:
                    rec.update(base_live)
                    rec['minutes_to_puck_drop_at_last_check'] = g['minutes_to_puck_drop']
                new_games[gid] = rec
                continue
            if g['started']:
                # never captured pregame: record a clearly-marked non-pregame placeholder
                rec = {k: g[k] for k in ('game_id', 'away', 'home', 'start_time_utc', 'start_time_pt', 'schedule_state')}
                rec.update(base_live)
                rec.update(pregame_locked=False, pregame_missing=True, snapshot_pt=None,
                           note='game had started before any sidecar snapshot; not a pregame snapshot')
                for side in ('away', 'home'):
                    t = g[side]
                    rec[side + '_b2b'] = (t in b2b_teams) if b2b_teams is not None else None
                new_games[gid] = rec
                continue
            # unstarted but not selected (window-only): carry minimal schedule info if never snapshotted
            rec = {k: g[k] for k in ('game_id', 'away', 'home', 'start_time_utc', 'start_time_pt', 'schedule_state')}
            rec.update(base_live)
            rec.update(pregame_locked=False, snapshot_pt=None, pending_first_snapshot=True,
                       minutes_to_puck_drop=g['minutes_to_puck_drop'])
            new_games[gid] = rec
            continue

        # refresh this game
        rec = {k: g[k] for k in ('game_id', 'away', 'home', 'start_time_utc', 'start_time_pt', 'schedule_state')}
        rec.update(base_live)
        rec['game_state_at_snapshot'] = g['game_state']
        rec['minutes_to_puck_drop'] = g['minutes_to_puck_drop']
        rec['snapshot_pt'] = ts_pt
        rec['pregame_locked'] = False
        rec['captured_after_start'] = bool(g['started'])
        d = dfo.get((g['away'], g['home']))
        flips = list((pg or {}).get('goalie_flips') or [])
        changes = list((pg or {}).get('goalie_status_changes') or [])
        for side in ('away', 'home'):
            t = g[side]
            rec[side + '_b2b'] = (t in b2b_teams) if b2b_teams is not None else None
            if d:
                gl = dict(d[side + '_goalie'])
            elif pg and (pg.get(side + '_goalie') or {}).get('name'):
                gl = dict(pg[side + '_goalie'])
                gl['stale_carried_from_pt'] = pg.get('snapshot_pt')
            else:
                gl = {'name': None, 'status': 'UNKNOWN', 'dfo_strength': None}
            prevg = (pg or {}).get(side + '_goalie') or {}
            # compare only against a real previous pregame snapshot
            if pg and pg.get('snapshot_pt') and prevg.get('name') and gl.get('name') and not gl.get('stale_carried_from_pt'):
                if norm_name(prevg['name']) != norm_name(gl['name']):
                    late = g['minutes_to_puck_drop'] <= 120
                    flips.append({'team': t, 'side': side, 'from': prevg['name'], 'to': gl['name'],
                                  'from_status': prevg.get('status'), 'to_status': gl.get('status'),
                                  'detected_pt': ts_pt, 'minutes_to_puck_drop': g['minutes_to_puck_drop'],
                                  'late': late})
                elif prevg.get('status') != gl.get('status'):
                    changes.append({'team': t, 'side': side, 'goalie': gl['name'], 'from': prevg.get('status'),
                                    'to': gl.get('status'), 'detected_pt': ts_pt})
            gl['flip_from_previous'] = bool(flips and flips[-1].get('team') == t and flips[-1].get('detected_pt') == ts_pt)
            rec[side + '_goalie'] = gl
        rec['goalie_flips'] = flips
        rec['goalie_status_changes'] = changes
        rec['late_goalie_flip'] = any(f.get('late') for f in flips)
        done = set((pg or {}).get('windows_refreshed') or [])
        if gid in windows:
            done.add(windows[gid])
        rec['windows_refreshed'] = sorted(done)
        rec['last_window_refreshed'] = windows.get(gid) or (pg or {}).get('last_window_refreshed')
        rec['refresh_count'] = int((pg or {}).get('refresh_count') or 0) + 1
        new_games[gid] = rec

    # ---------------- player flags
    pf = {}
    refreshed_games = set(refresh)

    def side_of(team, rec):
        return 'away' if rec.get('away') == team else 'home' if rec.get('home') == team else None

    for key, v in preds.items():
        team = norm_team(v.get('team'))
        gid = str(v.get('event_id')) if v.get('event_id') else None
        if gid not in new_games:
            gid = game_of_team.get(team, (None, None))[0]
        name = v.get('display') or key
        nkey = norm_name(key)
        if gid is None or gid not in new_games:
            pf[nkey] = {'player': name, 'team': team, 'game_id': gid, 'verdict': 'KEEP',
                        'reasons': ['no NHL game found for player on this date'], 'matched_game': False}
            continue
        rec = new_games[gid]
        # preserve flags of locked / unrefreshed games
        if rec.get('pregame_missing'):
            pf[nkey] = {'player': name, 'team': team, 'game_id': gid, 'verdict': 'KEEP', 'evaluated': False,
                        'reasons': ['not evaluated: game started before any sidecar snapshot (no pregame data)'],
                        'live_game_state': rec.get('live_game_state'), 'pregame_locked': False}
            continue
        if gid not in refreshed_games and nkey in prev_pf and rec.get('snapshot_pt'):
            c = dict(prev_pf[nkey])
            c['pregame_locked'] = rec.get('pregame_locked', False)
            c['live_game_state'] = rec.get('live_game_state')
            pf[nkey] = c
            continue
        side = side_of(team, rec)
        if side is None:
            pf[nkey] = {'player': name, 'team': team, 'game_id': gid, 'verdict': 'KEEP',
                        'reasons': ['player team not in matched game'], 'matched_game': False}
            continue
        oside = 'home' if side == 'away' else 'away'
        opp = rec.get(oside)
        own_g = rec.get(side + '_goalie') or {}
        opp_g = rec.get(oside + '_goalie') or {}
        mins = round((parse_utc(rec['start_time_utc']) - now).total_seconds() / 60.0, 1)
        started = rec.get('live_game_state') in STARTED or mins <= 0
        inj = inj_by.get((nkey, team)) or [r for r in inj_by_name.get(nkey, []) if r['team'] == team]
        if not inj and nkey in inj_by_name and len({r['team'] for r in inj_by_name[nkey]}) == 1 and inj_by_name[nkey][0]['team'] is None:
            inj = inj_by_name[nkey]
        ist = inj[0]['status'] if inj else None
        reasons, verdict = [], 'KEEP'
        if ist in ('OUT', 'IR', 'LTIR', 'SCRATCHED'):
            verdict = 'DROP'
            reasons.append(f'ESPN injury status {ist}')
        else:
            if ist in ('DAY-TO-DAY', 'QUESTIONABLE', 'DOUBTFUL'):
                reasons.append(f'ESPN injury status {ist}')
            if not started and mins <= UNCONF_DEMOTE_MIN:
                for lab, gg in (('own', own_g), ('opposing', opp_g)):
                    if gg.get('status') in ('UNCONFIRMED', 'UNKNOWN', None):
                        reasons.append(f'{lab} starting goalie {gg.get("status") or "UNKNOWN"} at <= T-45')
            team_flips = [f for f in rec.get('goalie_flips') or [] if f.get('late')]
            if team_flips:
                for f in team_flips:
                    reasons.append(f"late goalie flip {f['team']}: {f['from']} -> {f['to']}")
            b2b = rec.get(side + '_b2b')
            if b2b:
                reasons.append('team on back-to-back (B2B over caution)')
            if reasons:
                verdict = 'DEMOTE'
        pf[nkey] = {
            'player': name, 'team': team, 'opponent': opp, 'home_away': side, 'game_id': gid,
            'verdict': verdict, 'reasons': reasons,
            'injury_status': ist, 'injury_note': inj[0]['note'] if inj else None,
            'b2b': rec.get(side + '_b2b'), 'opp_b2b': rec.get(oside + '_b2b'),
            'own_goalie': own_g.get('name'), 'own_goalie_status': own_g.get('status'),
            'opp_goalie': opp_g.get('name'), 'opp_goalie_status': opp_g.get('status'),
            'minutes_to_puck_drop': mins, 'live_game_state': rec.get('live_game_state'),
            'pregame_locked': rec.get('pregame_locked', False),
        }
    # carry flags for locked games whose players vanished from predictions
    for nkey, old in prev_pf.items():
        if nkey not in pf and old.get('game_id') in new_games and old.get('game_id') not in refreshed_games:
            pf[nkey] = old

    counts = {'DROP': 0, 'DEMOTE': 0, 'KEEP': 0, 'NOT_EVALUATED': 0}
    for x in pf.values():
        k = x['verdict'] if x.get('evaluated', True) else 'NOT_EVALUATED'
        counts[k] = counts.get(k, 0) + 1

    mode = 'window-only' if (a.window_only and not a.force) else ('force' if a.force else 'all-unstarted')
    doc = {
        'schema': SCHEMA,
        'date': date_str,
        'generated_pt': ts_pt,
        'generated_utc': now.isoformat(timespec='seconds'),
        'mode': mode,
        'dry_run': bool(a.dry_run),
        'refreshed_games': sorted(refresh),
        'refreshed_windows': windows,
        'sources': src,
        'games': new_games,
        'injuries_slate': sorted([r for r in injuries if r['team'] in slate_teams],
                                 key=lambda r: (r['team'] or '', r['player'] or '')) if refresh else (prev or {}).get('injuries_slate', []),
        'player_flags': dict(sorted(pf.items())),
        'summary': {
            'games': len(games),
            'games_started': sum(1 for g in games if g['started']),
            'games_refreshed': len(refresh),
            'players': len(pf),
            'verdicts': counts,
            'b2b_teams': sorted(t for t in slate_teams if b2b_teams and t in b2b_teams),
        },
        'runs': list((prev or {}).get('runs') or [])[-49:] + [{
            'at_pt': ts_pt, 'mode': mode, 'refreshed': sorted(refresh), 'windows': windows,
            'dfo_ok': dfo_info.get('ok'), 'espn_ok': espn_info.get('ok')}],
    }

    md = render_md(doc)
    line = (f"{date_str}: refreshed {len(refresh)}/{len(games)} games ({mode}); players "
            f"DROP {counts['DROP']} / DEMOTE {counts['DEMOTE']} / KEEP {counts['KEEP']}"
            + (f" / NOT_EVALUATED {counts['NOT_EVALUATED']}" if counts.get('NOT_EVALUATED') else '') + "; "
            f"DFO {'ok ' + str(dfo_info.get('parser')) if dfo_info.get('ok') else dfo_info.get('ok')}; "
            f"ESPN {'ok ' + str(espn_info.get('players')) if espn_info.get('ok') else espn_info.get('ok')}")
    if a.dry_run:
        print('[dry-run] ' + line + '; nothing written')
        if not a.quiet:
            print(md)
        return 0
    atomic_write(out_json, json.dumps(doc, indent=1, sort_keys=False) + '\n')
    atomic_write(out_md, md)
    latest_doc = dict(doc)
    latest_doc['latest_source'] = out_json.name
    if out_dir.resolve() == OUT_DIR.resolve() or a.update_latest:
        atomic_write(latest, json.dumps(latest_doc, indent=1) + '\n')
    print(line + f'; wrote {out_json.relative_to(REPO) if out_json.is_relative_to(REPO) else out_json}')
    return 0


def render_md(doc):
    L = [f"# NHL near-tip sidecar — {doc['date']}", '',
         f"Generated {doc['generated_pt']} (PT), mode `{doc['mode']}`. Source: `research/nhl/near_tip_sidecar.py`.", '']
    s = doc['sources']
    dfo, espn = s.get('dailyfaceoff', {}), s.get('espn_injuries', {})
    L.append(f"Sources: DFO {'ok' if dfo.get('ok') else dfo.get('ok')} ({dfo.get('parser')}), "
             f"ESPN injuries {'ok' if espn.get('ok') else espn.get('ok')} ({espn.get('players')} players), "
             f"predictions {s['predictions']['path']} ({'found' if s['predictions']['exists'] else 'missing'}).")
    L.append(f"B2B teams on slate: {', '.join(doc['summary']['b2b_teams']) or 'none'}.")
    v = doc['summary']['verdicts']
    L += ['', f"Player verdicts: DROP {v['DROP']} / DEMOTE {v['DEMOTE']} / KEEP {v['KEEP']}"
          + (f" / not evaluated {v['NOT_EVALUATED']}" if v.get('NOT_EVALUATED') else '')
          + f" (of {doc['summary']['players']}).", '']
    L += ['| Game | Start (PT) | Live state | Pregame locked | Away goalie | Home goalie | B2B | Flips |', '|---|---|---|---|---|---|---|---|']
    for gid, g in sorted(doc['games'].items(), key=lambda kv: kv[1].get('start_time_utc') or ''):
        def gl(side):
            x = g.get(side + '_goalie') or {}
            return f"{x.get('name') or '-'} ({x.get('status') or '-'})" if x else '-'
        b2 = ', '.join(t for t, sd in ((g['away'], 'away'), (g['home'], 'home')) if g.get(sd + '_b2b')) or '-'
        fl = '; '.join(f"{f['team']} {f['from']}->{f['to']}" for f in g.get('goalie_flips') or []) or '-'
        st = datetime.fromisoformat(g['start_time_pt']).strftime('%H:%M') if g.get('start_time_pt') else '-'
        L.append(f"| {g['away']}@{g['home']} | {st} | {g.get('live_game_state')} | {g.get('pregame_locked')} | {gl('away')} | {gl('home')} | {b2} | {fl} |")
    for verdict in ('DROP', 'DEMOTE'):
        rows = [x for x in doc['player_flags'].values() if x['verdict'] == verdict]
        L += ['', f'## {verdict} ({len(rows)})', '']
        for x in sorted(rows, key=lambda r: (r.get('team') or '', r['player'])):
            L.append(f"- {x['player']} ({x.get('team')}): {'; '.join(x['reasons'])}")
        if not rows:
            L.append('- none')
    L.append('')
    return '\n'.join(L)


if __name__ == '__main__':
    sys.exit(main())
