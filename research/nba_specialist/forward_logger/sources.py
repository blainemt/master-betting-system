"""Public pregame data sources for the NBA forward logger. Every function is a read-only public GET + parse.

  games_for_date      ESPN scoreboard (tip times, event ids, team abbreviations, ESPN odds if present)
  espn_injuries       ESPN injuries endpoint (Out / Day-To-Day ...)
  official_injuries   official NBA injury report PDF (latest report at or before now; parsed with pdftotext -layout)
  nba_lineups         NBA.com daily lineups JSON (starters with lineupStatus Confirmed/Expected; rosterStatus Inactive)
  rotowire_lineups    RotoWire NBA lineups page (confirmed/expected starting five + MAY NOT PLAY injury tags)
  kalshi_markets      Kalshi public market listings (player-prop ladders, game spread/total ladders, settlements)
"""
import json, re, subprocess, html as _html
from datetime import datetime, timedelta, timezone
from pathlib import Path
import fl_common as C

STATUS_NORM = {
    'out': 'OUT', 'o': 'OUT', 'ofs': 'OUT', 'out for season': 'OUT', 'suspension': 'OUT', 'suspended': 'OUT', 'susp': 'OUT', 'inactive': 'OUT',
    'not with team': 'OUT',
    'doubtful': 'DOUBTFUL', 'doubt': 'DOUBTFUL', 'd': 'DOUBTFUL',
    'questionable': 'QUESTIONABLE', 'ques': 'QUESTIONABLE', 'q': 'QUESTIONABLE',
    'day-to-day': 'DTD', 'day to day': 'DTD', 'dtd': 'DTD', 'gtd': 'DTD', 'game time decision': 'DTD', 'game-time decision': 'DTD',
    'probable': 'PROBABLE', 'prob': 'PROBABLE', 'p': 'PROBABLE',
    'available': 'AVAILABLE', 'active': 'AVAILABLE',
}


def norm_status(s):
    return STATUS_NORM.get(str(s or '').strip().lower())

# ---------------------------------------------------------------- ESPN
def games_for_date(date):
    """{event_id: game} for an ET slate date (YYYY-MM-DD)."""
    j = C.http_json(f'{C.ESPN}/scoreboard?dates={date.replace("-", "")}&limit=100')
    out = {}
    for e in j.get('events', []):
        c = e['competitions'][0]
        side = {x['homeAway']: x for x in c['competitors']}
        odds = (c.get('odds') or [{}])[0] if c.get('odds') else {}
        out[str(e['id'])] = dict(
            event_id=str(e['id']), date=date, tip=C.parse_ts(e['date']),
            away=C.canon(side['away']['team']['abbreviation']), home=C.canon(side['home']['team']['abbreviation']),
            away_name=side['away']['team'].get('displayName'), home_name=side['home']['team'].get('displayName'),
            state=e['status']['type']['state'], status_name=e['status']['type'].get('name'),
            espn_odds=dict(details=odds.get('details'), spread=odds.get('spread'), over_under=odds.get('overUnder'),
                           provider=(odds.get('provider') or {}).get('name')) if odds else None)
    return out


def espn_summary(event_id):
    return C.http_json(f'{C.ESPN}/summary?event={event_id}')


def espn_injuries():
    j = C.http_json(f'{C.ESPN}/injuries')
    rows = []
    for t in j.get('injuries', []):
        for it in t.get('injuries', []):
            a = it.get('athlete') or {}
            team = (a.get('team') or {}).get('abbreviation') or t.get('displayName')
            rows.append(dict(player=a.get('displayName'), team_name=t.get('displayName'), team_abbr=C.canon((a.get('team') or {}).get('abbreviation')) if (a.get('team') or {}).get('abbreviation') else None,
                             status_raw=it.get('status'), status=norm_status(it.get('status')), source_updated=it.get('date'),
                             detail=(it.get('shortComment') or '')[:200]))
    return rows


def box_from_summary(s):
    """Compact final box: status name + {athlete_id: row} (min, PTS, REB, AST, 3PT, starter, dnp)."""
    st = s.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {}).get('name')
    out = {}
    for team in s.get('boxscore', {}).get('players', []):
        ab = C.canon(team['team']['abbreviation'])
        for blk in team.get('statistics', [])[:1]:
            names = blk.get('names') or blk.get('labels') or []
            for a in blk.get('athletes', []):
                row = dict(team=ab, name=a['athlete']['displayName'], pid=str(a['athlete']['id']), starter=bool(a.get('starter')),
                           dnp=bool(a.get('didNotPlay')) or not a.get('stats'), min=0.0, PTS=0, REB=0, AST=0, **{'3PT': 0})
                if a.get('stats'):
                    v = dict(zip(names, a['stats']))
                    try: row['min'] = float(v.get('MIN') or 0)
                    except ValueError: row['min'] = 0.0
                    for k in ('PTS', 'REB', 'AST'):
                        try: row[k] = int(v.get(k) or 0)
                        except ValueError: row[k] = 0
                    try: row['3PT'] = int(str(v.get('3PT', '0-0')).split('-')[0] or 0)
                    except ValueError: row['3PT'] = 0
                out[row['pid']] = row
    return st, out

# ---------------------------------------------------------------- official NBA injury report
INDEX = 'https://official.nba.com/nba-injury-report-2026-27-season/'
PDF_RE = re.compile(r'https://ak-static\.cms\.nba\.com/referee/injury/Injury-Report_(\d{4}-\d{2}-\d{2})_(\d{2})_(\d{2})(AM|PM)\.pdf')


def latest_official_report(now):
    page = C.http_get(INDEX, accept='text/html').decode('utf8', 'ignore')
    best = None
    for m in PDF_RE.finditer(page):
        d, hh, mm, ap = m.groups(); h = int(hh) % 12 + (12 if ap == 'PM' else 0)
        stamp = datetime.fromisoformat(d).replace(hour=h, minute=int(mm), tzinfo=C.ET)
        if stamp <= now and (best is None or stamp > best[0]): best = (stamp, m.group(0))
    return best


PLAYER_STATUS_RE = re.compile(r"([A-Z][A-Za-z'.\-]*(?: [A-Za-z'.\-]+)*, [A-Za-z'.\-]+(?: [A-Za-z'.\-]+)*)\s{2,}(Out|Questionable|Doubtful|Probable|Available)\b")
MATCHUP_RE = re.compile(r'\b([A-Z]{2,4})@([A-Z]{2,4})\b')
DATE_RE = re.compile(r'\b(\d{2})/(\d{2})/(\d{4})\b')


def parse_official_text(text, team_names):
    """Parse pdftotext -layout output. team_names: {full display name: canonical abbr}. Carries date/matchup/team forward."""
    rows = []; cur = dict(date=None, matchup=None, team=None)
    names = sorted(team_names, key=len, reverse=True)
    for ln in text.splitlines():
        m = DATE_RE.search(ln)
        if m and 'Injury Report' not in ln:
            cur['date'] = f'{m.group(3)}-{m.group(1)}-{m.group(2)}'
        m = MATCHUP_RE.search(ln)
        if m: cur['matchup'] = f'{C.canon(m.group(1))}@{C.canon(m.group(2))}'
        for n in names:
            if n in ln:
                cur['team'] = team_names[n]; break
        for pm in PLAYER_STATUS_RE.finditer(ln):
            last, first = pm.group(1).split(', ', 1)
            rows.append(dict(player=f'{first} {last}'.strip(), team_abbr=cur['team'], game_date=cur['date'], matchup=cur['matchup'],
                             status_raw=pm.group(2), status=norm_status(pm.group(2))))
    return rows


def official_injuries(now, team_names, cache_dir):
    rep = latest_official_report(now)
    if not rep: return None, []
    stamp, url = rep
    cache_dir = Path(cache_dir); cache_dir.mkdir(parents=True, exist_ok=True)
    pdf = cache_dir / url.rsplit('/', 1)[1]
    if not pdf.exists():
        data = C.http_get(url, accept='application/pdf')
        with open(pdf, 'wb') as fh: fh.write(data)
    txt = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, text=True, timeout=60).stdout
    return dict(url=url, report_stamp_et=stamp.isoformat()), parse_official_text(txt, team_names)

# ---------------------------------------------------------------- NBA.com daily lineups
def nba_lineups(date):
    j = C.http_json(f'https://stats.nba.com/js/data/leaders/00_daily_lineups_{date.replace("-", "")}.json', referer='https://www.nba.com/')
    rows = []
    for g in j.get('games', []):
        for side in ('awayTeam', 'homeTeam'):
            t = g.get(side) or {}
            for p in t.get('players', []):
                rows.append(dict(team_abbr=C.canon(t.get('teamAbbreviation')), player=p.get('playerName'), nba_person_id=p.get('personId'),
                                 position=p.get('position') or '', is_starter=bool(p.get('position')),
                                 lineup_status=(p.get('lineupStatus') or '').lower() or None, roster_status=p.get('rosterStatus'),
                                 source_ts=p.get('timestamp'), nba_game_id=g.get('gameId')))
    return rows

# ---------------------------------------------------------------- RotoWire
def parse_rotowire(h):
    """[(away, home, {'away': {...}, 'home': {...}})] where each side has status, starters[(pos,name)], injuries[(name,tag)]."""
    games = []
    for blk in re.split(r'<div class="lineup is-nba', h)[1:]:
        abbrs = re.findall(r'class="lineup__abbr"[^>]*>\s*([^<\s]+)\s*<', blk)
        if len(abbrs) < 2: continue
        sides = {}
        for side, cls in (('away', 'is-visit'), ('home', 'is-home')):
            i = blk.find(f'lineup__list {cls}')
            if i < 0: continue
            j = blk.find('</ul>', i); seg = blk[i:j if j > 0 else None]
            status = 'confirmed' if 'lineup__status is-confirmed' in seg else ('expected' if 'lineup__status is-expected' in seg else None)
            k = seg.find('MAY NOT PLAY'); top = seg[:k] if k >= 0 else seg; bot = seg[k:] if k >= 0 else ''
            starters = re.findall(r'class="lineup__pos"[^>]*>([^<]*)</div>\s*<a title="([^"]+)"', top)
            inj = re.findall(r'<a title="([^"]+)"[^>]*>[^<]*</a>\s*<span class="lineup__inj">([^<]+)</span>', bot)
            sides[side] = dict(status=status, starters=[(p.strip(), _html.unescape(n)) for p, n in starters[:5]],
                               injuries=[(_html.unescape(n), t.strip()) for n, t in inj])
        games.append((C.canon(abbrs[0]), C.canon(abbrs[1]), sides))
    return games


def rotowire_lineups(date, today_pt):
    url = 'https://www.rotowire.com/basketball/nba-lineups.php'
    if date != today_pt:
        return []   # server-rendered lineups exist only for today's slate (?date=tomorrow is client-rendered); never attach another day's lineup
    return parse_rotowire(C.http_get(url, accept='text/html').decode('utf8', 'ignore'))

# ---------------------------------------------------------------- Kalshi (public, read-only)
PROP_SERIES = {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes'}
LINE_SERIES = ('KXNBASPREAD', 'KXNBATOTAL')


def kalshi_markets(series=None, event=None, status='open'):
    out, cur = [], ''
    while True:
        q = f'series_ticker={series}' if series else f'event_ticker={event}'
        if status: q += f'&status={status}'
        j = C.http_json(f'{C.KALSHI}/markets?{q}&limit=1000' + (f'&cursor={cur}' if cur else ''))
        ms = j.get('markets', []); out += ms; cur = j.get('cursor')
        if not cur or not ms: break
    return out


def f2(x):
    try: return None if x in (None, '') else float(x)
    except (TypeError, ValueError): return None


def game_key_map(games):
    """(dcode, away+home Kalshi code variants) -> event_id."""
    m = {}
    for g in games.values():
        for a in [g['away']] + C.ALT.get(g['away'], []):
            for h in [g['home']] + C.ALT.get(g['home'], []):
                m[(C.dcode(g['date']), a + h)] = g['event_id']
    return m


def interp_half(points):
    """points: [(strike, yes_mid)] sorted by strike (mid decreasing in strike). Strike where P(YES)=0.5 by linear interpolation."""
    pts = sorted((s, p) for s, p in points if p is not None)
    for (s1, p1), (s2, p2) in zip(pts, pts[1:]):
        if (p1 - 0.5) * (p2 - 0.5) <= 0 and p1 != p2:
            return s1 + (p1 - 0.5) * (s2 - s1) / (p1 - p2)
    return None


def kalshi_main_lines(markets, game):
    """Market-implied main home spread and total from Kalshi spread/total ladders for one game (mid of bid/ask)."""
    sp = {'home': [], 'away': []}; tot = []
    names = {'home': (game.get('home_name') or '').split()[-1:] , 'away': (game.get('away_name') or '').split()[-1:]}
    for m in markets:
        b, a = f2(m.get('yes_bid_dollars')), f2(m.get('yes_ask_dollars'))
        mid = (a + b) / 2 if a is not None and b is not None and a > 0 else None
        s = m.get('floor_strike')
        if s is None or mid is None: continue
        if m['event_ticker'].startswith('KXNBATOTAL'):
            tot.append((float(s), mid)); continue
        code = m['ticker'].rsplit('-', 1)[1]; team = re.sub(r'\d+$', '', code)
        side = 'home' if C.canon(team) == game['home'] else ('away' if C.canon(team) == game['away'] else None)
        if side: sp[side].append((float(s), mid))
    hs, as_ = interp_half(sp['home']), interp_half(sp['away'])
    home_spread = -hs if hs is not None else (as_ if as_ is not None else None)
    return dict(home_spread=None if home_spread is None else round(home_spread, 2), total=None if not tot else (round(interp_half(tot), 2) if interp_half(tot) is not None else None),
                n_spread_strikes=len(sp['home']) + len(sp['away']), n_total_strikes=len(tot))
