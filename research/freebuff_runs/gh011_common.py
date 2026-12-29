#!/usr/bin/env python3
"""Shared helpers for GH-011 injury-report latency hazard study.

Read-only on all inputs. Writes only under research/freebuff_runs/.
"""
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo('America/New_York')
STATUS_RE = re.compile(r'^(Out|Doubtful|Questionable|Probable|Available)$')
HDR_RE = re.compile(r'Injury Report:\s*(\d{1,2})/(\d{1,2})/(\d{2})\s+(\d{1,2}):(\d{2})\s*(AM|PM)')
DATE_RE = re.compile(r'^(\d{1,2})/(\d{1,2})/(\d{4})$')
TIME_RE = re.compile(r'^(\d{1,2}):(\d{2})\s*(AM|PM)?\s*\(ET\)$')
MATCH_RE = re.compile(r'^([A-Z]{2,3})@([A-Z]{2,3})$')

TEAM_FULL_TO_ABBR = {
    'Atlanta Hawks': 'ATL', 'Brooklyn Nets': 'BKN', 'Boston Celtics': 'BOS',
    'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE',
    'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET',
    'Golden State Warriors': 'GS', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
    'LA Clippers': 'LAC', 'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL',
    'Memphis Grizzlies': 'MEM', 'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL',
    'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NO', 'New York Knicks': 'NY',
    'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI',
    'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR', 'San Antonio Spurs': 'SA',
    'Sacramento Kings': 'SAC', 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTAH',
    'Washington Wizards': 'WSH',
}

# Abbreviation variants used in ESPN/NBA box scores vs dataset team codes
ABBR_ALIAS = {'UTA': 'UTAH', 'GSW': 'GS', 'NYK': 'NY', 'NOP': 'NO', 'SAS': 'SA',
              'WAS': 'WSH', 'PHO': 'PHX', 'BRK': 'BKN'}


def norm_abbr(x):
    x = str(x).strip().upper()
    return ABBR_ALIAS.get(x, x)


def norm_name(x):
    """Normalize player names across 'Last, First' and 'First Last' forms."""
    if x is None:
        return ''
    s = str(x).lower()
    s = s.replace('.', '').replace("'", '').replace('-', ' ')
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    s = re.sub(r'[^a-z ]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    toks = s.split()
    if ',' in str(x):
        last, first = [p.strip() for p in str(x).split(',', 1)]
        s2 = norm_name_simple(first + ' ' + last)
        return s2
    return ' '.join(toks)


def norm_name_simple(s):
    s = str(s).lower().replace('.', '').replace("'", '').replace('-', ' ')
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    s = re.sub(r'[^a-z ]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def name_key(x):
    """Last-name + first-initial key, robust to first-name variants."""
    n = norm_name(x)
    toks = n.split()
    if not toks:
        return ''
    if len(toks) == 1:
        return toks[0]
    return toks[0][0] + ' ' + toks[-1]


def parse_report_text(text):
    """Parse one official NBA injury report text into (report_utc, rows)."""
    m = HDR_RE.search(text)
    if not m:
        return None, []
    mo, da, yr2, hh, mm, ap = m.groups()
    hh = int(hh) % 12 + (12 if ap == 'PM' else 0)
    report_dt = datetime(2000 + int(yr2), int(mo), int(da), hh, int(mm), tzinfo=ET)
    report_utc = report_dt.astimezone(timezone.utc)
    rows = []
    cur = {'game_date': None, 'tip_et': None, 'matchup': None, 'team': None}
    for raw in text.splitlines():
        line = raw.strip('\x0c').rstrip()
        if not line.strip():
            continue
        if 'Injury Report:' in line or 'Page ' in line or line.startswith('Game Date'):
            continue
        toks = [t.strip() for t in re.split(r'\s{2,}', line.strip()) if t.strip()]
        if not toks:
            continue
        for t in toks:
            if DATE_RE.match(t):
                cur['game_date'] = t
            tm = TIME_RE.match(t)
            if tm:
                cur['tip_et'] = tm.groups()
            if MATCH_RE.match(t):
                cur['matchup'] = t
        si = None
        for i, t in enumerate(toks):
            if STATUS_RE.match(t):
                si = i
                break
        if si is None or si == 0:
            continue
        player = toks[si - 1]
        if ',' not in player:
            continue
        team = None
        if si >= 2:
            cand = toks[si - 2]
            if (not DATE_RE.match(cand) and not TIME_RE.match(cand) and not MATCH_RE.match(cand)
                    and ',' not in cand and re.search(r'[A-Za-z]', cand) and not cand.startswith('(')):
                if len(cand.split()) >= 2 or cand.lower() in ('knicks', 'heat', 'jazz', 'nets'):
                    team = cand
        if team:
            cur['team'] = team
        if cur['game_date'] is None or cur['matchup'] is None or cur['tip_et'] is None:
            continue
        gd = datetime.strptime(cur['game_date'], '%m/%d/%Y').date().isoformat()
        hh2 = int(cur['tip_et'][0])
        ap2 = cur['tip_et'][2]
        if ap2:
            hh2 = hh2 % 12 + (12 if ap2 == 'PM' else 0)
        elif hh2 < 12:
            hh2 += 12
        mm2 = int(cur['tip_et'][1])
        tip_dt = datetime.strptime(cur['game_date'], '%m/%d/%Y').replace(hour=hh2, minute=mm2, tzinfo=ET)
        rows.append({
            'report_utc': report_utc.isoformat(),
            'game_date': gd,
            'tip_utc': tip_dt.astimezone(timezone.utc).isoformat(),
            'matchup': cur['matchup'],
            'team': cur['team'] or '',
            'player': player,
            'status': toks[si],
        })
    return report_utc, rows
