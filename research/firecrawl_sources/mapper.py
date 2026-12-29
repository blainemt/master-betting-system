"""Map docs -> games/players/signals with strict no-lookahead flags (free, local).
A mention counts as pregame only if the info was demonstrably available before tip:
  known_time = publish_time if its quality is exact (tz-aware meta/upload time); for 'relative' quality we use the
  LATER bound (scrape_time); for 'date_only' we require publish date < game date (PT); otherwise scrape_time.
  published_before_tip = known_time < tip_time.  Tests must filter published_before_tip=1 AND minutes_before_tip >= decision lead.
"""
import re, json, datetime as dt, unicodedata
def fold(s): return ''.join(ch for ch in unicodedata.normalize('NFKD', s) if not unicodedata.combining(ch))
import fc_common as f
STATUS = [('out', r'\b(ruled out|will (not|n\'t) play|won\'t play|is out|out for|sidelined|will miss|DNP|inactive)\b'),
          ('doubtful', r'\bdoubtful\b'), ('questionable', r'\b(questionable|game[- ]time decision|GTD|day[- ]to[- ]day)\b'),
          ('probable', r'\b(probable|expected to play|will play|available|cleared|upgraded)\b'),
          ('return', r'\b(return(s|ing)?|back in (the )?lineup|activated)\b'),
          ('min_restriction', r'\b(minutes? (restriction|limit|cap)|limited minutes|pitch count|snap count)\b'),
          ('rest', r'\b(rest(ed|ing)?|load management|maintenance)\b'),
          ('starting', r'\b(start(s|ing)?|in the starting lineup|first line|starter)\b'),
          ('bench', r'\b(come off the bench|bench role|moved to the bench|reserve)\b'),
          ('pick_over', r'\b(over|more|take the over|hammer the over)\b'), ('pick_under', r'\b(under|less|take the under)\b'),
          ('goalie', r'\b(starting goalie|in net|between the pipes|confirmed starter)\b')]
SRX = [(k, re.compile(p, re.I)) for k, p in STATUS]
def to_dt(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
_cache = {}
def index(c, sport):
    if sport in _cache: return _cache[sport]
    teams = {}
    for team, disp, short, loc, nick in c.execute('select team, display, short, location, nickname from teams where sport=?', (sport,)):
        for alias in {disp, nick if sport in ('nba', 'nfl', 'nhl', 'mlb') else None, short if sport in ('nba', 'nfl', 'nhl', 'mlb') else None}:
            if alias and len(alias) > 3: teams[alias.lower()] = team
    players = {}
    for team, p in c.execute('select team, player from players where sport=?', (sport,)):
        if p and len(p) > 5: players[fold(p).lower()] = team
    trx = re.compile(r'\b(' + '|'.join(re.escape(x) for x in sorted(teams, key=len, reverse=True)) + r')\b', re.I) if teams else None
    prx = re.compile(r'\b(' + '|'.join(re.escape(x) for x in sorted(players, key=len, reverse=True)) + r')\b', re.I) if players else None
    _cache[sport] = (teams, players, trx, prx); return _cache[sport]
def _date_only(q):
    txt = q.split(':', 1)[1].strip() if q and ':' in q else ''
    for fmt in ('%Y-%m-%d', '%b %d, %Y', '%B %d, %Y', '%m/%d/%Y'):
        try: return dt.datetime.strptime(txt, fmt).date()
        except Exception: pass
    return None
def known_time(publish_time, quality, scrape_time):
    if publish_time and quality and (quality.startswith('meta:') or quality in ('exact', 'upload')): return publish_time, 'exact'
    if quality and quality.startswith('date_only:'):
        d = _date_only(quality)
        if d:  # conservative: end of that day in PT (UTC-8) -> only counts for games tipping after midnight PT
            bound = (dt.datetime(d.year, d.month, d.day, 23, 59, 59) + dt.timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M:%SZ')
            return min(bound, scrape_time), 'date_eod_bound'
    return scrape_time, 'scrape'
def games_for(c, sport, team, t0):
    # games whose tip is within [t0 - 6h, t0 + 72h]; mentions after tip are kept but flagged published_before_tip=0
    lo = (t0 - dt.timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M:%SZ'); hi = (t0 + dt.timedelta(hours=72)).strftime('%Y-%m-%dT%H:%M:%SZ')
    return c.execute('select game_key, tip_time from schedule where sport=? and (home=? or away=?) and tip_time between ? and ? order by tip_time',
                     (sport, team, team, lo, hi)).fetchall()
def map_doc(c, did):
    row = c.execute('select sport, text, publish_time, publish_time_quality, scrape_time, title from docs where doc_id=?', (did,)).fetchone()
    if not row: return 0
    sport, text, pt, q, st, title = row
    sports = [sport] if sport and sport != 'multi' else ['nba', 'nfl', 'nhl', 'cfb', 'cbb']
    kt, kq = known_time(pt, q, st); t0 = to_dt(kt); text = fold((title or '') + '\n' + (text or '')); n = 0
    for sp in sports:
        teams, players, trx, prx = index(c, sp)
        hits = []
        if prx:
            for m in prx.finditer(text): hits.append((players[fold(m.group(1)).lower()], m.group(1), m.start(), m.end()))
        if trx:
            for m in trx.finditer(text): hits.append((teams[m.group(1).lower()], '', m.start(), m.end()))
        seen = set()
        for team, player, s, e in hits:
            win = text[max(0, s - 160): e + 220]
            sig = [k for k, rx in SRX if rx.search(win)] or ['mention']
            for gk, tip in games_for(c, sp, team, t0)[:1]:
                mbt = (to_dt(tip) - t0).total_seconds() / 60
                for sg in sig:
                    key = (gk, player, sg, win[:200])
                    if key in seen: continue
                    seen.add(key)
                    c.execute('insert or ignore into mentions values(?,?,?,?,?,?,?,?,?,?,?)', (did, sp, gk, team, player, tip, int(mbt > 0), round(mbt, 1), sg, kq, win.replace('\n', ' ')[:400]))
                    n += 1
    return n
def map_all(c, only_new=True):
    q = 'select doc_id from docs' + (' where doc_id not in (select distinct doc_id from mentions)' if only_new else '')
    n = sum(map_doc(c, d) for (d,) in c.execute(q).fetchall()); c.commit(); return n
if __name__ == '__main__':
    import sys; c = f.db(); print('mentions added', map_all(c, '--all' not in sys.argv))
