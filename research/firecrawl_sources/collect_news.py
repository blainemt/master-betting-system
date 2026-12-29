"""Beat reporters, team injury/lineup news, coach pressers, rest / minutes-restriction news, all sports.
Discovery: Firecrawl news search (2 credits/10) with qdr:d (forward) or cdr:<date> (backfill).
Read: scrape each new article (1 credit) for exact tz-aware publish meta; if none, fall back to the search's relative
age ('3 hours ago' -> relative) or date-only; mapper only treats tz-aware meta times as exact (else scrape_time).
Also league-wide team injury pages (CBS/ESPN/Rotowire style) when listed in TEAM_PAGES (forward, scrape_time stamped).
Usage: python3 collect_news.py --sport nba [--date YYYY-MM-DD] [--max-articles 40] [--team-pages]"""
import argparse, re, datetime as dt
import fc_common as f, mapper
Q = {'nba': ['NBA injury report questionable tonight', 'NBA ruled out tonight', 'NBA minutes restriction', 'NBA rest tonight load management',
             'NBA starting lineup change tonight', 'NBA coach said pregame availability', 'NBA beat reporter rotation change', 'NBA return from injury tonight'],
     'nfl': ['NFL injury report questionable', 'NFL ruled out Sunday', 'NFL inactives', 'NFL snap count limited return', 'NFL coach press conference injury update'],
     'nhl': ['NHL starting goalie tonight', 'NHL lineup changes tonight injury', 'NHL day-to-day ruled out'],
     'cfb': ['college football injury report questionable starter', 'college football quarterback status update'],
     'cbb': ['college basketball injury out tonight', 'college basketball star status game-time decision'],
     'mlb': ['MLB starting pitcher scratched', 'MLB lineup injury out today']}
TEAM_PAGES = {'nba': ['https://www.cbssports.com/nba/injuries/', 'https://www.espn.com/nba/injuries'],
              'nfl': ['https://www.cbssports.com/nfl/injuries/', 'https://www.espn.com/nfl/injuries'],
              'nhl': ['https://www.cbssports.com/nhl/injuries/', 'https://www.dailyfaceoff.com/starting-goalies/'],
              'cbb': [], 'cfb': [], 'mlb': []}
def rel_age(s, now):
    m = re.match(r'(\d+)\s+(minute|hour|day|week)s?\s+ago', s or '', re.I)
    if not m: return None
    n, u = int(m.group(1)), m.group(2).lower(); d = {'minute': dt.timedelta(minutes=n), 'hour': dt.timedelta(hours=n), 'day': dt.timedelta(days=n), 'week': dt.timedelta(weeks=n)}[u]
    return (now - d).strftime('%Y-%m-%dT%H:%M:%SZ')
def collect(sport, date=None, max_articles=40, team_pages=False):
    c = f.db(); now = dt.datetime.now(f.UTC); found = {}
    tbs = 'qdr:d'
    if date:
        d = dt.date.fromisoformat(date); tbs = f'cdr:1,cd_min:{d.month}/{d.day}/{d.year},cd_max:{d.month}/{d.day}/{d.year}'
    for q in Q[sport]:
        try: r = f.search(q, f'news_{sport}', limit=10, sources=('news',), tbs=tbs)
        except f.BudgetExceeded as e: print('budget stop', e); break
        for x in ((r or {}).get('data') or {}).get('news', []) or []:
            if x.get('url'): found.setdefault(x['url'], x)
    n = 0
    for url, x in found.items():
        if n >= max_articles: break
        if c.execute('select 1 from docs where url=?', (url,)).fetchone(): continue
        try: r = f.scrape(url, f'news_{sport}', max_age=6 * 3600 * 1000)
        except f.BudgetExceeded as e: print('budget stop', e); break
        d = (r or {}).get('data') or {}; m = d.get('metadata') or {}; md = d.get('markdown') or x.get('snippet') or ''
        pt, q = f.meta_publish_time(m)
        if not pt and not date:
            pt = rel_age(x.get('date'), now); q = 'relative' if pt else None
        if not pt: q = 'date_only:' + str(x.get('date'))
        did = f.save_doc(c, sport, 'news', url.split('/')[2], url, x.get('title') or m.get('title'), pt, q, md[:60000], {'search_date': x.get('date')}, f'news_{sport}')
        mapper.map_doc(c, did); c.commit(); n += 1
    if team_pages:
        for u in TEAM_PAGES.get(sport, []):
            try: r = f.scrape(u, f'teampage_{sport}')
            except f.BudgetExceeded: break
            md = ((r or {}).get('data') or {}).get('markdown') or ''
            if md:
                did = f.save_doc(c, sport, 'injury_page', u.split('/')[2], u + '#' + f.now_utc(), 'injury page snapshot', None, None, md[:120000], {}, f'teampage_{sport}')
                mapper.map_doc(c, did); c.commit()
    print(f'{sport} {date or "today"}: found {len(found)} news urls, scraped {n}')
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--sport', default='nba'); ap.add_argument('--date'); ap.add_argument('--max-articles', type=int, default=40); ap.add_argument('--team-pages', action='store_true')
    a = ap.parse_args(); collect(a.sport, a.date, a.max_articles, a.team_pages)
