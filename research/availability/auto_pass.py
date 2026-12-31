#!/usr/bin/env python3
"""Injury & lineup recheck. ESPN snapshots + official NBA injury-report editions.

State: research/availability/nba_edition_state.json
  {"date": "YYYY-MM-DD", "last": "08_00PM", "reported_hits": [...]}
If the stored date is missing or is not today, the edition cursor is reset so
every official edition posted for today is checked.
"""
import csv
import datetime
import glob
import hashlib
import json
import os
import re
import subprocess
import urllib.request
from zoneinfo import ZoneInfo

os.chdir('/workspace/master-betting/research/availability')
PT = ZoneInfo('America/Los_Angeles')
now = datetime.datetime.now(PT)
d = now.strftime('%Y-%m-%d')
T = now.strftime('%H%M') + 'PT'
D = 'snapshots/' + d
os.makedirs(D, exist_ok=True)
STATE_PATH = 'nba_edition_state.json'
UA = 'Mozilla/5.0 (compatible; injury-recheck/1.0)'

BAD = ('Out', 'Doubtful', 'Questionable', 'Day-To-Day', 'Injured Reserve', 'Suspension')
OFFICIAL_BAD = ('Out', 'Doubtful', 'Questionable')

# NBA official PDF stamps are Eastern Time.
EDITION_STAMPS = []
for hour in range(0, 24):
    for minute in (0, 30):
        h12 = hour % 12 or 12
        ap = 'AM' if hour < 12 else 'PM'
        EDITION_STAMPS.append(f'{h12:02d}_{minute:02d}{ap}')


def stamp_minutes(stamp):
    m = re.match(r'(\d+)_(\d+)(AM|PM)$', stamp or '')
    if not m:
        return -1
    h, mi, ap = int(m.group(1)), int(m.group(2)), m.group(3)
    if ap == 'AM' and h == 12:
        h = 0
    if ap == 'PM' and h != 12:
        h += 12
    return h * 60 + mi


def et_stamp_to_pt_label(stamp, day):
    """Official edition clock is ET. December is EST (UTC-5); PT is UTC-8."""
    mins = stamp_minutes(stamp)
    if mins < 0:
        return stamp
    # ET -> PT is minus 3 hours in standard time (Nov-Mar).
    pt_mins = mins - 3 * 60
    if pt_mins < 0:
        pt_mins += 24 * 60
    h, mi = divmod(pt_mins, 60)
    ap = 'AM' if h < 12 else 'PM'
    h12 = h % 12 or 12
    return f'{h12}:{mi:02d} {ap} PT'


def norm_name(s):
    s = (s or '').lower()
    s = re.sub(r'[^a-z0-9]+', '', s)
    for suf in ('jr', 'sr', 'iii', 'ii', 'iv'):
        if s.endswith(suf) and len(s) > len(suf) + 3:
            s = s[: -len(suf)]
    return s


ABBR = {
    'SA': 'SAS', 'SAS': 'SAS',
    'NY': 'NYK', 'NYK': 'NYK',
    'GS': 'GSW', 'GSW': 'GSW',
    'NO': 'NOP', 'NOP': 'NOP',
    'UTAH': 'UTA', 'UTA': 'UTA',
    'NJ': 'NJD', 'NJD': 'NJD',
    'TB': 'TBL', 'TBL': 'TBL',
    'SJ': 'SJS', 'SJS': 'SJS',
    'LA': 'LAL',
}


def norm_abbr(a):
    a = (a or '').upper().replace(' ', '')
    return ABBR.get(a, a)


def game_key_from_code(code):
    """26DEC08NSHCGY or NSHCGY -> normalized away+home token."""
    c = (code or '').upper().replace(' ', '').replace('@', '')
    c = re.sub(r'^\d{2}[A-Z]{3}\d{2}', '', c)
    return c


def load_espn_inj(f):
    try:
        j = json.load(open(f))
    except Exception:
        return {}
    s = {}
    for t in j.get('injuries', []):
        for i in t.get('injuries', []):
            name = (i.get('athlete') or {}).get('displayName')
            if not name:
                continue
            s[name] = (i.get('status'), t.get('displayName'), i.get('date'), i.get('shortComment') or '')
    return s


def fetch(url, dest=None, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
            code = getattr(resp, 'status', 200)
    except Exception as e:
        code = getattr(e, 'code', None)
        return code, b''
    if dest:
        os.makedirs(os.path.dirname(dest) or '.', exist_ok=True)
        with open(dest, 'wb') as fh:
            fh.write(data)
    return code, data


# ---------- ESPN injury snapshots (existing behavior) ----------
chg = []
allinj = {}
espn_files = {}
for sp, n in [
    ('basketball/nba', 'nba'),
    ('hockey/nhl', 'nhl'),
    ('basketball/mens-college-basketball', 'ncaab'),
]:
    prev = sorted(glob.glob(D + '/' + n + '_inj_*.json'))
    f = D + '/' + n + '_inj_' + T + '.json'
    code, data = fetch('https://site.api.espn.com/apis/site/v2/sports/' + sp + '/injuries', dest=None)
    if code != 200 or not data:
        continue
    with open(f, 'wb') as fh:
        fh.write(data)
    espn_files[n] = f
    new = load_espn_inj(f)
    old = load_espn_inj(prev[-1]) if prev else {}
    allinj.update(new)
    for k, v in new.items():
        if old.get(k) != v:
            chg.append((n, k, old.get(k), v))

# ---------- ESPN scoreboards for POST-TIP ----------
scoreboards = {}
for sp, n in [
    ('basketball/nba', 'nba'),
    ('hockey/nhl', 'nhl'),
    ('basketball/mens-college-basketball', 'ncaab'),
]:
    url = 'https://site.api.espn.com/apis/site/v2/sports/' + sp + '/scoreboard?dates=' + d.replace('-', '') + '&limit=300'
    if n == 'ncaab':
        url += '&groups=50'
    dest = D + '/' + n + '_sb_' + T + '.json'
    code, data = fetch(url, dest=dest)
    if code == 200 and data[:1] in (b'{', b'['):
        try:
            scoreboards[n] = json.loads(data)
        except Exception:
            scoreboards[n] = {}
    else:
        scoreboards[n] = {}


def scoreboard_games():
    """Return list of dicts with sport, key tokens, state, tip."""
    out = []
    for sport, payload in scoreboards.items():
        for e in payload.get('events') or []:
            comp = (e.get('competitions') or [{}])[0]
            st = (comp.get('status') or {}).get('type') or {}
            away = home = ''
            for c in comp.get('competitors') or []:
                ab = norm_abbr((c.get('team') or {}).get('abbreviation'))
                if c.get('homeAway') == 'away':
                    away = ab
                elif c.get('homeAway') == 'home':
                    home = ab
            state = st.get('state') or ''
            started = state in ('in', 'post')
            out.append({
                'sport': sport,
                'away': away,
                'home': home,
                'token': away + home,
                'short': e.get('shortName') or '',
                'state': state,
                'detail': st.get('detail') or st.get('description') or '',
                'started': started,
                'date': e.get('date'),
            })
    return out


GAMES = scoreboard_games()


def lookup_game(code, sport=None):
    token = game_key_from_code(code)
    cands = []
    for g in GAMES:
        if sport and g['sport'] != sport.lower() and not (
            sport.lower() in ('nba', 'nhl', 'ncaab', 'cbb') and g['sport'] == {'cbb': 'ncaab'}.get(sport.lower(), sport.lower())
        ):
            # sport filter soft
            pass
        gt = g['token']
        if not token or not gt:
            continue
        if token == gt or token.endswith(gt) or gt.endswith(token):
            cands.append(g)
            continue
        # abbreviation alias: SAS vs SA already normalized
        if g['away'] and g['home'] and g['away'] in token and g['home'] in token:
            # require both appear in order away then home if possible
            ia, ih = token.find(g['away']), token.find(g['home'])
            if ia != -1 and ih != -1 and ia < ih:
                cands.append(g)
    if sport:
        sp = {'cbb': 'ncaab'}.get((sport or '').lower(), (sport or '').lower())
        scoped = [g for g in cands if g['sport'] == sp]
        if scoped:
            cands = scoped
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        # prefer exact token
        exact = [g for g in cands if g['token'] == token]
        if len(exact) == 1:
            return exact[0]
        return cands[0]
    return None


# ---------- Official NBA editions + dated state ----------
def load_state():
    if not os.path.exists(STATE_PATH):
        return {'date': None, 'last': None, 'reported_hits': []}
    try:
        st = json.load(open(STATE_PATH))
    except Exception:
        return {'date': None, 'last': None, 'reported_hits': []}
    if not isinstance(st, dict):
        return {'date': None, 'last': None, 'reported_hits': []}
    st.setdefault('reported_hits', [])
    return st


state = load_state()
state_reset = False
if state.get('date') != d:
    state_reset = True
    state = {'date': d, 'last': None, 'reported_hits': []}

official_dir = os.path.join(D, 'nba_official')
os.makedirs(official_dir, exist_ok=True)

posted = []  # list of (stamp, path, sha)
unreachable_later = []
for stamp in EDITION_STAMPS:
    url = f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d}_{stamp}.pdf'
    dest = os.path.join(official_dir, f'Injury-Report_{d}_{stamp}.pdf')
    code, data = fetch(url, dest=None, timeout=15)
    if code == 200 and data[:4] == b'%PDF':
        with open(dest, 'wb') as fh:
            fh.write(data)
        posted.append((stamp, dest, hashlib.sha256(data).hexdigest()[:12]))
    elif code == 403:
        # not posted yet; record only if it is after the latest posted
        unreachable_later.append(stamp)

posted.sort(key=lambda x: stamp_minutes(x[0]))

NAME_STATUS = re.compile(
    r"([A-Za-z][A-Za-z'\.\-]+(?:\s+(?:Jr\.|Sr\.|III|II|IV))?,\s+[A-Za-z][A-Za-z'\.\-]+(?:\s+(?:Jr\.|Sr\.|III|II|IV))?)\s+"
    r"(Out|Doubtful|Questionable|Probable|Available)\b\s*(.*)$"
)
MATCHUP = re.compile(r'\b([A-Z]{2,4}@[A-Z]{2,4})\b')


def pdf_to_text(pdf_path):
    txt_path = pdf_path + '.txt'
    try:
        subprocess.run(['pdftotext', '-layout', pdf_path, txt_path], check=True, capture_output=True)
        return open(txt_path, errors='replace').read()
    except Exception:
        return ''


def flip_name(lf):
    if ',' not in lf:
        return lf.strip()
    last, first = lf.split(',', 1)
    return (first.strip() + ' ' + last.strip()).strip()


def parse_official(text):
    rows = []
    game = None
    team = None
    teams = [
        'Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls',
        'Cleveland Cavaliers', 'Dallas Mavericks', 'Denver Nuggets', 'Detroit Pistons',
        'Golden State Warriors', 'Houston Rockets', 'Indiana Pacers', 'LA Clippers',
        'Los Angeles Lakers', 'Memphis Grizzlies', 'Miami Heat', 'Milwaukee Bucks',
        'Minnesota Timberwolves', 'New Orleans Pelicans', 'New York Knicks', 'Oklahoma City Thunder',
        'Orlando Magic', 'Philadelphia 76ers', 'Phoenix Suns', 'Portland Trail Blazers',
        'Sacramento Kings', 'San Antonio Spurs', 'Toronto Raptors', 'Utah Jazz', 'Washington Wizards',
    ]
    for line in text.splitlines():
        if re.search(r'Page \d+ of|Injury Report:|Game Date', line):
            continue
        mm = MATCHUP.search(line)
        if mm:
            game = mm.group(1)
        for tname in teams:
            if tname in line:
                team = tname
                break
        nm = NAME_STATUS.search(line)
        if nm:
            rows.append({
                'game': game,
                'team': team,
                'player': flip_name(nm.group(1).strip()),
                'status': nm.group(2),
                'reason': ' '.join((nm.group(3) or '').split()),
            })
    return rows


editions = []
for stamp, path, sha in posted:
    text = pdf_to_text(path)
    rows = parse_official(text)
    editions.append({'stamp': stamp, 'path': path, 'sha': sha, 'rows': rows})

# Which editions are new relative to dated cursor
last_stamp = state.get('last')
if state_reset or not last_stamp:
    new_editions = list(editions)
    baseline = None
else:
    last_m = stamp_minutes(last_stamp)
    new_editions = [e for e in editions if stamp_minutes(e['stamp']) > last_m]
    baseline = None
    for e in editions:
        if stamp_minutes(e['stamp']) <= last_m:
            baseline = e

official_changes = []  # (from_stamp, to_stamp, player, game, old, new)


def index_rows(rows):
    idx = {}
    for r in rows:
        idx[norm_name(r['player'])] = r
    return idx


seq = []
if baseline is not None:
    seq.append(baseline)
seq.extend(new_editions)
for a, b in zip(seq, seq[1:]):
    ia, ib = index_rows(a['rows']), index_rows(b['rows'])
    for k in sorted(set(ia) | set(ib)):
        ra, rb = ia.get(k), ib.get(k)
        sa = ra['status'] if ra else None
        sb = rb['status'] if rb else None
        if sa == sb:
            continue
        player = (rb or ra)['player']
        game = (rb or ra).get('game')
        team = (rb or ra).get('team')
        official_changes.append({
            'from': a['stamp'],
            'to': b['stamp'],
            'player': player,
            'game': game,
            'team': team,
            'old': sa,
            'new': sb,
            'reason': (rb or ra).get('reason') or '',
        })

latest_official = editions[-1] if editions else None
official_latest_map = {}
if latest_official:
    for r in latest_official['rows']:
        official_latest_map[norm_name(r['player'])] = r

# advance cursor to latest posted edition of today
if editions:
    state['last'] = editions[-1]['stamp']
state['date'] = d

# ---------- planned legs ----------
pool_path = '../slate_planner/' + d + '_leg_pool.csv'
pool = []
if os.path.exists(pool_path):
    with open(pool_path, newline='') as fh:
        pool = list(csv.DictReader(fh))

espn_by_norm = {}
for name, val in allinj.items():
    espn_by_norm[norm_name(name)] = (name, val)


def espn_status_for(player):
    hit = espn_by_norm.get(norm_name(player))
    if not hit:
        return None
    name, val = hit
    return {'player': name, 'status': val[0], 'team': val[1], 'date': val[2], 'short': val[3]}


def official_status_for(player):
    r = official_latest_map.get(norm_name(player))
    return r


input_warnings = []
today_token = now.strftime('%y%b%d').upper()

NBA_TEAM_CODES = {
    'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN',
    'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE',
    'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET',
    'Golden State Warriors': 'GSW', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
    'LA Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM',
    'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN',
    'New Orleans Pelicans': 'NOP', 'New York Knicks': 'NYK', 'Oklahoma City Thunder': 'OKC',
    'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX',
    'Portland Trail Blazers': 'POR', 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SAS',
    'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTA', 'Washington Wizards': 'WAS',
}


def leg_ticker(L):
    return str(L.get('ticker') or L.get('market_ticker') or '')


def ticker_day(tick):
    parts = str(tick or '').upper().split('-')
    if len(parts) < 2:
        return None
    try:
        return datetime.datetime.strptime(parts[1][:7], '%y%b%d').strftime('%Y-%m-%d')
    except ValueError:
        return None


def match_name(value):
    if not isinstance(value, str):
        return ''
    value = re.sub(r'^(?:YES|NO):\s*', '', value.strip(), flags=re.I)
    value = value.split(':', 1)[0].strip() if re.search(r':\s*\d', value) else value
    if ',' in value:
        value = flip_name(value)
    return norm_name(value)


# players of interest: official bad + espn bad
interest = {}
for r in (latest_official['rows'] if latest_official else []):
    if r['status'] in OFFICIAL_BAD:
        interest[norm_name(r['player'])] = {
            'player': r['player'],
            'status': r['status'],
            'source': 'official NBA injury report ' + latest_official['stamp'] + ' ET (' + et_stamp_to_pt_label(latest_official['stamp'], d) + ')',
            'game': r.get('game'),
            'team': r.get('team'),
            'reason': r.get('reason'),
        }
for name, val in allinj.items():
    if val[0] in BAD:
        k = norm_name(name)
        if k not in interest:
            interest[k] = {
                'player': name,
                'status': val[0],
                'source': 'ESPN injuries (UNCONFIRMED vs official)',
                'source_time': val[2],
                'game': None,
                'team': val[1],
                'reason': val[3],
            }

injury_index = {}
for iv in interest.values():
    injury_index[match_name(iv['player'])] = iv

ticker_index = {}
for iv in interest.values():
    team = NBA_TEAM_CODES.get(iv.get('team'))
    words = re.sub(r"\b(?:Jr|Sr|III|II|IV)\.?$", '', iv['player'].strip(), flags=re.I).split()
    if team and len(words) >= 2:
        initials = re.sub(r'[^A-Z0-9]', '', words[0][0].upper())
        last = re.sub(r'[^A-Z0-9]', '', words[1].upper())
        full_last = re.sub(r'[^A-Z0-9]', '', ''.join(words[1:]).upper())
        for suffix in {last, full_last}:
            key = team + initials + suffix
            if key in ticker_index and ticker_index[key] is not iv:
                ticker_index[key] = None  # ambiguous player code
            else:
                ticker_index[key] = iv


def injury_for_leg(L):
    direct = [L.get(f) for f in ('leg', 'player', 'player_name')]
    direct = [v for v in direct if isinstance(v, str) and v.strip()]
    for v in direct:
        hit = injury_index.get(match_name(v))
        if hit:
            return hit
    for v in direct:
        k = match_name(v)
        for ik, iv in injury_index.items():
            if ik and len(ik) >= 8 and ik in k:
                return iv
    # Use market text or the Kalshi player code only when no player is recorded.
    if not any(isinstance(L.get(f), str) and L.get(f).strip() for f in ('player', 'player_name')):
        for f in ('yes_sub_title', 'title', 'market_title'):
            v = L.get(f)
            if isinstance(v, str) and v.strip():
                hit = injury_index.get(match_name(v))
                if hit:
                    return hit
        parts = leg_ticker(L).upper().split('-')
        if len(parts) >= 3 and parts[0].startswith('KXNBA'):
            series = parts[0][5:]
            if series.endswith('PROT') or series in ('PTS', 'REB', 'AST', '3PT', 'STL', 'BLK', 'PRA', 'STOCK', '2D', '3D'):
                m = re.fullmatch(r'([A-Z]+?)(\d*)', parts[2])
                if m:
                    hit = ticker_index.get(m.group(1))
                    if hit:
                        return hit
    return None


def load_prewarm_planned(existing):
    base = '../../data/prewarm_pool/'
    paths = [base + 'latest_pool.json', base + 'placer_compat_pool.json']
    paths += sorted(glob.glob(base + 'rung_*.json'))

    def identity(L):
        lid = str(L.get('leg_id') or '')
        tick = leg_ticker(L)
        if not tick and '|' in lid:
            tick = lid.rsplit('|', 1)[0]
        return (tick, str(L.get('side') or '').lower())

    seen = {identity(L) for L in existing if identity(L)[0] and injury_for_leg(L)}
    out = []
    for path in paths:
        if not os.path.exists(path):
            continue
        try:
            with open(path) as fh:
                payload = json.load(fh)
            legs = payload.get('legs') if isinstance(payload, dict) else payload
            if not isinstance(legs, list):
                raise ValueError('missing legs list')
        except (OSError, ValueError) as e:
            input_warnings.append(f'Could not read planned legs from {path}: {e}')
            continue
        for L in legs:
            if not isinstance(L, dict):
                continue
            tick = leg_ticker(L)
            day = ticker_day(tick)
            if day and day < d:
                continue
            key = identity(L)
            if key[0] and key in seen:
                continue
            if key[0]:
                seen.add(key)
            info = injury_for_leg(L)
            if not info:
                continue
            parts = tick.split('-')
            out.append({
                'player': info['player'],
                'game': L.get('game') or L.get('game_key') or (parts[1] if len(parts) > 1 else ''),
                'sport': L.get('sport'),
                'market': L.get('market') or L.get('model_market') or (parts[0] if tick else L.get('kind')),
                'side': str(L.get('side') or '').upper(),
                'line': L.get('line') if L.get('line') is not None else L.get('floor_strike'),
                'tip_pt': L.get('tip_pt'),
                '_injury': info,
            })
    return out


pool.extend(load_prewarm_planned(pool))

hits = []  # planned
for r in pool:
    player = r.get('player') or ''
    off = official_status_for(player)
    esp = espn_status_for(player)
    status = None
    source = None
    source_time = None
    if off and off.get('status') in OFFICIAL_BAD:
        status = off['status']
        source = 'official NBA injury report'
        if latest_official:
            source += ' ' + latest_official['stamp'] + ' ET (' + et_stamp_to_pt_label(latest_official['stamp'], d) + ')'
    elif esp and esp.get('status') in BAD:
        status = esp['status']
        source = 'ESPN injuries (UNCONFIRMED vs official)'
        source_time = esp.get('date')
    if not status:
        fallback = r.get('_injury') or injury_for_leg(r)
        if fallback:
            player = fallback['player']
            status = fallback['status']
            source = fallback['source']
            source_time = fallback.get('source_time')
    if not status:
        continue
    g = lookup_game(r.get('game'), r.get('sport'))
    post = bool(g and g['started'])
    hits.append({
        'kind': 'planned',
        'player': player,
        'status': status,
        'source': source,
        'source_time': source_time,
        'game': r.get('game'),
        'sport': r.get('sport'),
        'market': r.get('market'),
        'side': r.get('side'),
        'line': r.get('line'),
        'tip_pt': r.get('tip_pt'),
        'post_tip': post,
        'espn_state': (g or {}).get('state'),
        'espn_detail': (g or {}).get('detail'),
    })

# ---------- placed tickets ----------
def load_placed():
    path = '../../data/real_kalshi_combos.jsonl'
    out = []
    if not os.path.exists(path):
        input_warnings.append(f'Placed-ticket ledger missing: {path}')
        return out
    with open(path, errors='replace') as fh:
        for line in fh:
            if not line.strip():
                continue
            if d not in line and today_token not in line:
                # still might be slate; cheap skip
                if now.strftime('%y') + 'DEC' + now.strftime('%d') not in line:
                    continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict):
                continue
            event = r.get('event')
            if event not in ('accept_fill', 'combo_fill', 'accept_fill_reconstructed', 'combo_placed') and not (
                event is None and r.get('placed') is True
            ):
                continue
            if r.get('placed') is False or r.get('paper') is True or r.get('dry_run') is True:
                continue
            slate = str(r.get('slate_date') or '')
            ts = str(r.get('ts_pt') or '')
            legs = r.get('legs') or []
            leg_today = any(
                isinstance(L, dict) and today_token in leg_ticker(L)
                for L in legs
            )
            if slate == d or ts.startswith(d) or leg_today:
                out.append(r)
    return out


placed = load_placed()
for t in placed:
    if not t.get('legs'):
        input_warnings.append(
            f"Placed ticket {t.get('tag') or t.get('ticket_id') or t.get('ticket')} has no recorded legs; injury check could not inspect it."
        )


placed_hits = []
for t in placed:
    for L in t.get('legs') or []:
        if not isinstance(L, dict):
            continue
        day = ticker_day(leg_ticker(L))
        if day and day < d:
            continue  # multi-day ticket: this leg's game is already past
        info = injury_for_leg(L)
        if not info:
            continue
        tick_parts = leg_ticker(L).split('-')
        gcode = L.get('game') or L.get('game_key') or (tick_parts[1] if len(tick_parts) > 1 else '')
        sport = L.get('sport')
        g = lookup_game(gcode, sport)
        # if leg ticker has game code
        if not g:
            tick = leg_ticker(L)
            m = re.search(r'\d{2}[A-Z]{3}\d{2}([A-Z]+)', tick)
            if m:
                g = lookup_game(m.group(1), sport)
        post = bool(g and g['started'])
        placed_hits.append({
            'kind': 'placed',
            'player': info['player'],
            'status': info['status'],
            'source': info['source'],
            'source_time': info.get('source_time'),
            'game': gcode,
            'sport': sport,
            'tag': t.get('tag') or t.get('ticket_id') or t.get('ticket'),
            'order_id': t.get('order_id'),
            'leg_ticker': leg_ticker(L) or None,
            'side': L.get('side'),
            'line': L.get('line'),
            'market': L.get('market'),
            'post_tip': post,
            'espn_state': (g or {}).get('state'),
            'espn_detail': (g or {}).get('detail'),
        })


def hit_key(h):
    if h['kind'] == 'placed':
        return '|'.join([
            'placed',
            norm_name(h.get('player')),
            str(h.get('status')),
            str(h.get('tag')),
            str(h.get('order_id')),
            str(h.get('leg_ticker')),
            str(h.get('side')),
        ])
    return '|'.join([
        'planned',
        norm_name(h.get('player')),
        str(h.get('status')),
        str(h.get('game')),
        str(h.get('market')),
        str(h.get('side')),
        str(h.get('line')),
    ])


reported = set(state.get('reported_hits') or [])
new_planned = []
new_placed = []
skipped_reported = 0
for h in hits:
    k = hit_key(h)
    h['key'] = k
    if k in reported:
        skipped_reported += 1
        h['already_reported'] = True
    else:
        h['already_reported'] = False
        new_planned.append(h)
for h in placed_hits:
    k = hit_key(h)
    h['key'] = k
    if k in reported:
        skipped_reported += 1
        h['already_reported'] = True
    else:
        h['already_reported'] = False
        new_placed.append(h)

# record newly reported keys
for h in new_planned + new_placed:
    reported.add(h['key'])
state['reported_hits'] = sorted(reported)

tmp_state = STATE_PATH + '.tmp'
with open(tmp_state, 'w') as fh:
    json.dump(state, fh, indent=2)
    fh.write('\n')
os.replace(tmp_state, STATE_PATH)


def pt_from_iso(ts):
    if not ts:
        return ''
    try:
        t = datetime.datetime.fromisoformat(str(ts).replace('Z', '+00:00'))
        return t.astimezone(PT).strftime('%-I:%M %p PT')
    except Exception:
        return str(ts)


def tip_label(h):
    if h.get('post_tip'):
        detail = h.get('espn_detail') or h.get('espn_state') or 'started'
        return f' POST-TIP (ESPN {detail})'
    if h.get('espn_state') == 'pre':
        return ' pregame (ESPN pre)'
    return ''


# ---------- LATEST block ----------
ts = now.strftime('%-I:%M %p')
lines = []
lines.append(f'## LATEST (as of {ts} PT, {d}) — auto pass')
snap_bits = ', '.join(f'snapshots/{d}/{n}_inj_{T}.json' for n in ('nba', 'nhl', 'ncaab') if n in espn_files)
lines.append(f'- ESPN snapshots: {snap_bits or "none fetched"} (UNCONFIRMED vs official).')
if editions:
    newest = editions[-1]['stamp']
    checked = [e['stamp'] for e in new_editions]
    reset_note = ' State date was missing or not today, so the edition cursor was reset and all of today\'s posted official editions were checked.' if state_reset else ''
    lines.append(
        f'- Official NBA injury report: newest posted edition **{newest} ET** ({et_stamp_to_pt_label(newest, d)}). '
        f'Editions checked this pass: {", ".join(checked) if checked else "none new since cursor " + str(last_stamp)}. '
        f'State `{STATE_PATH}` date={state.get("date")} last={state.get("last")}.{reset_note}'
    )
    lines.append(f'- Official NBA URL: https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d}_{newest}.pdf')
else:
    lines.append('- Official NBA injury report: no PDF edition for today was reachable.')

if official_changes:
    bits = []
    for c in official_changes:
        bits.append(
            f"{c['player']} ({c.get('game') or '?'}) {c['old'] or 'not listed'} -> {c['new'] or 'removed'} "
            f"[{c['from']} ET -> {c['to']} ET]"
        )
    lines.append('- Official NBA edition diffs: ' + '; '.join(bits))
else:
    lines.append('- Official NBA edition diffs: none among editions checked this pass.')

lines.append('- Changes vs prior ESPN snapshot: ' + ('; '.join('%s %s %s->%s' % c for c in chg) or 'none'))

def fmt_planned(h):
    src_t = pt_from_iso(h.get('source_time')) if h.get('source_time') else ''
    src = h.get('source') or ''
    if src_t:
        src = f'{src}, {src_t}'
    return (
        f"{h['player']} {h['status']} — {src} — planned {h.get('game')} {h.get('market')} {h.get('side')} {h.get('line')}"
        + tip_label(h)
    )

def fmt_placed(h):
    src_t = pt_from_iso(h.get('source_time')) if h.get('source_time') else ''
    src = h.get('source') or ''
    if src_t:
        src = f'{src}, {src_t}'
    return (
        f"tag={h.get('tag')} order_id={h.get('order_id')} leg_ticker={h.get('leg_ticker')} side={h.get('side')} "
        f"| {h['player']} {h['status']} — {src}"
        + tip_label(h)
    )

if new_planned:
    lines.append('- New planned-leg hits:')
    for h in new_planned:
        lines.append('  - ' + fmt_planned(h))
else:
    lines.append('- New planned-leg hits: none')

if new_placed:
    lines.append('- New placed-ticket hits:')
    for h in new_placed:
        lines.append('  - ' + fmt_placed(h))
else:
    lines.append('- New placed-ticket hits: none')

coverage = (
    f"Injury check: {sum(1 for t in placed for L in (t.get('legs') or []) if isinstance(L, dict))} placed legs "
    f"on {len(placed)} tickets; {len(hits)} planned-leg hits; {len(placed_hits)} placed-leg hits on this pass."
)
lines.append('- ' + coverage)
for warning in input_warnings:
    lines.append('- WARNING: ' + warning)

if skipped_reported:
    lines.append(f'- Already reported earlier today (not reprinted): {skipped_reported}')

blk = '\n'.join(lines) + '\n\n'
p = d + '.md'
s = open(p).read() if os.path.exists(p) else '# Availability ' + d + ' (PT)\n\n'
i = s.find('## LATEST')
i = len(s) if i < 0 else i
# Insert at top of LATEST stack, after title if title precedes first LATEST
open(p, 'w').write(s[:i] + blk + s[i:])

# ---------- stdout: compact, no raw JSON ----------
print(f'AUTO PASS {ts} PT {d}')
if editions:
    print(f'OFFICIAL NBA newest edition: {editions[-1]["stamp"]} ET ({et_stamp_to_pt_label(editions[-1]["stamp"], d)})')
    print('OFFICIAL NBA editions checked this pass: ' + (', '.join(e['stamp'] for e in new_editions) or 'none new'))
    print(f'STATE {STATE_PATH}: date={state.get("date")} last={state.get("last")} reset={state_reset}')
else:
    print('OFFICIAL NBA: no edition downloaded')

if official_changes:
    print('OFFICIAL NBA EDITION DIFFS:')
    for c in official_changes:
        print(
            f"  {c['player']} ({c.get('game') or '?'}, {c.get('team') or '?'}) "
            f"{c['old'] or 'not listed'} -> {c['new'] or 'removed'} "
            f"| {c['from']} ET -> {c['to']} ET | {c.get('reason') or ''}".rstrip()
        )
else:
    print('OFFICIAL NBA EDITION DIFFS: none')

if new_planned:
    print('NEW PLANNED-LEG HITS:')
    for h in new_planned:
        print('  ' + fmt_planned(h))
else:
    print('NEW PLANNED-LEG HITS: none')

if new_placed:
    print('NEW PLACED-TICKET HITS:')
    for h in new_placed:
        print('  ' + fmt_placed(h))
else:
    print('NEW PLACED-TICKET HITS: none')

for warning in input_warnings:
    print('WARNING: ' + warning)

if skipped_reported:
    print(f'ALREADY REPORTED TODAY (not reprinted): {skipped_reported}')
