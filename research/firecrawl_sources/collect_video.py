"""NBA/NFL/NHL/CFB/CBB(/MLB) betting podcasts + YouTube shows: transcripts and the picks they make, with publish times.
Discovery: Firecrawl search (2 credits/10 results) with a time filter (qdr:d forward, cdr:<date> for backfill).
Read: Firecrawl scrape of the video/episode page (1 credit; YouTube pages return the full transcript + datePublished
with tz) + JSON picks extraction (+4 credits) so we can test FOLLOWING and FADING each show OOS.
Usage: python3 collect_video.py --sport nba [--date 2026-11-12 (backfill day)] [--max-videos 12]"""
import argparse, json, re, datetime as dt
import fc_common as f, mapper
SPORT_Q = {'nba': ['NBA player props best bets today', 'NBA picks predictions today podcast', 'NBA injury news rotation update today', 'NBA betting podcast best bets'],
           'nfl': ['NFL player props best bets this week', 'NFL picks predictions podcast this week', 'NFL injury news inactives update'],
           'nhl': ['NHL picks predictions today', 'NHL player props best bets today'],
           'cfb': ['college football picks predictions this week', 'college football best bets podcast'],
           'cbb': ['college basketball picks predictions today', 'college basketball best bets today'],
           'mlb': ['MLB picks predictions today', 'MLB player props best bets today']}
PICK_SCHEMA = {'type': 'object', 'properties': {'picks': {'type': 'array', 'items': {'type': 'object', 'properties': {
    'player_or_team': {'type': 'string'}, 'opponent_or_game': {'type': 'string'},
    'market': {'type': 'string', 'description': 'points, rebounds, assists, threes, pra, shots, goals, passing_yards, rushing_yards, receiving_yards, receptions, anytime_td, spread, moneyline, total, team_total, other'},
    'side': {'type': 'string', 'description': 'over, under, yes, no, or the team picked'}, 'line': {'type': 'number'},
    'confidence': {'type': 'string', 'description': 'best bet / lean / lock / fade etc. as stated'}}}},
    'injury_or_rotation_notes': {'type': 'array', 'items': {'type': 'object', 'properties': {'player': {'type': 'string'}, 'note': {'type': 'string'}}}}}}
PROMPT = 'Extract every betting pick the host(s) actually recommend (not ones they pass on), with player/team, market, over/under side and line, plus any injury, rest, minutes or rotation notes they mention. Ignore ads and promo codes.'
VIDEO_HOST = re.compile(r'(youtube\.com/watch|youtu\.be/|podscripts\.co/podcasts/.+/|sportsgamblingpodcast\.com/20\d\d/|podcasts\.apple\.com/.+\?i=|open\.spotify\.com/episode)', re.I)
def discover(sport, date=None, per_query=10):
    out = {}
    for q in SPORT_Q[sport]:
        tbs = 'qdr:d'
        if date:
            d = dt.date.fromisoformat(date); tbs = f'cdr:1,cd_min:{d.month}/{d.day}/{d.year},cd_max:{d.month}/{d.day}/{d.year}'
        r = f.search(q + ' youtube', f'video_{sport}', limit=per_query, tbs=tbs)
        for x in ((r or {}).get('data') or {}).get('web', []) or []:
            if VIDEO_HOST.search(x.get('url', '')): out.setdefault(x['url'].split('&')[0], x.get('title'))
    return out
def collect(sport, date=None, max_videos=12):
    c = f.db(); urls = discover(sport, date); n = 0; picks = 0
    for url, title in list(urls.items()):
        if n >= max_videos: break
        if c.execute('select 1 from docs where url=?', (url,)).fetchone(): continue
        try: r = f.scrape(url, f'video_{sport}', formats=('markdown',), only_main=False, json_schema=PICK_SCHEMA, prompt=PROMPT)
        except f.BudgetExceeded as e: print('budget stop', e); break
        if not r: continue
        d = r.get('data') or {}; m = d.get('metadata') or {}; md = d.get('markdown') or ''
        pt, q = f.meta_publish_time({k: m.get(k) for k in ('datePublished', 'uploadDate', 'article:published_time', 'publishedTime')})
        has_tr = '## Transcript' in md
        did = f.save_doc(c, sport, 'video' if 'youtu' in url else 'podcast', m.get('ogSiteName') or url.split('/')[2], url, m.get('title') or title, pt, q,
                         md, {'json': d.get('json'), 'has_transcript': has_tr, 'duration': m.get('duration'), 'channel': re.findall(r'\*\*Uploaded by\*\*: \[?([^\]\n(]+)', md)[:1]}, f'video_{sport}')
        channel = (re.findall(r'\*\*Uploaded by\*\*: \[?([^\]\n(]+)', md) or [m.get('ogSiteName') or url.split('/')[2]])[0]
        for p in ((d.get('json') or {}).get('picks') or []):
            sel = f"{p.get('player_or_team','')}|{p.get('side','')}"
            c.execute('insert or ignore into picks values(?,?,?,?,?,?,?,?,?,?,?,?,?)', (did, sport, None, url.split('/')[2], channel, p.get('market'), sel, p.get('line'),
                      pt, f.now_utc(), None, None, json.dumps(p)))
            picks += 1
        mapper.map_doc(c, did); c.commit(); n += 1
    link_picks(c)
    print(f'{sport} {date or "today"}: discovered {len(urls)}, scraped {n}, picks {picks}')
def link_picks(c):
    """Attach game_key/tip to picks via the pick's player/team and the doc's known time; flag published_before_tip.
    OR IGNORE (Bugs Dec 9): a row whose linked key duplicates an already-linked pick raised IntegrityError, which aborted
    every backfill/video run since Nov 25 before any link was committed (and before backfill_done was marked)."""
    for did, sel, pt, st, sport, rid in c.execute('select doc_id, selection, publish_time, scrape_time, sport, rowid from picks where game_key is null').fetchall():
        teams, players, trx, prx = mapper.index(c, sport); name = mapper.fold(sel.split('|')[0]).lower().strip()
        team = players.get(name) or teams.get(name)
        if not team and trx:
            mm = trx.search(name); team = teams.get(mm.group(1).lower()) if mm else None
        if not team: continue
        kt = pt or st; g = mapper.games_for(c, sport, team, mapper.to_dt(kt))
        if g:
            gk, tip = g[0]; c.execute('update or ignore picks set game_key=?, tip_time=?, published_before_tip=? where rowid=?', (gk, tip, int(kt < tip), rid))
    c.commit()
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--sport', default='nba'); ap.add_argument('--date'); ap.add_argument('--max-videos', type=int, default=12)
    a = ap.parse_args(); collect(a.sport, a.date, a.max_videos)
