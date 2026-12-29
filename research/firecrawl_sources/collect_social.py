"""Reddit / forum sentiment, all sports.
Reddit pages are NOT supported by Firecrawl scrape (403 'we do not support this site', Nov 24 2026), so Reddit comes in as
search results (title + snippet, 2 credits/10) with relative/date stamps -> stored with scrape_time as the safe known time.
Covers.com forums (scrapeable, 1 credit/page) give full posts.
Usage: python3 collect_social.py --sport nba [--date YYYY-MM-DD]"""
import argparse, datetime as dt
import fc_common as f, mapper
Q = {'nba': ['NBA picks tonight site:reddit.com', 'NBA injury tonight site:reddit.com/r/nba', 'NBA player props site:reddit.com/r/sportsbook'],
     'nfl': ['NFL picks this week site:reddit.com', 'NFL injury inactive site:reddit.com/r/nfl'],
     'nhl': ['NHL picks tonight site:reddit.com', 'NHL starting goalie site:reddit.com'],
     'cfb': ['college football picks site:reddit.com'], 'cbb': ['college basketball picks site:reddit.com'], 'mlb': ['MLB picks site:reddit.com']}
FORUM = {'nba': 'https://www.covers.com/forum/nba-betting-6', 'nfl': 'https://www.covers.com/forum/nfl-betting-2', 'nhl': 'https://www.covers.com/forum/nhl-betting-7',
         'cfb': 'https://www.covers.com/forum/college-football-betting-3', 'cbb': 'https://www.covers.com/forum/college-basketball-betting-4', 'mlb': 'https://www.covers.com/forum/mlb-betting-5'}
def collect(sport, date=None, forum=True):
    c = f.db(); tbs = 'qdr:d'
    if date:
        d = dt.date.fromisoformat(date); tbs = f'cdr:1,cd_min:{d.month}/{d.day}/{d.year},cd_max:{d.month}/{d.day}/{d.year}'
    n = 0
    for q in Q[sport]:
        try: r = f.search(q, f'social_{sport}', limit=20, tbs=tbs)
        except f.BudgetExceeded as e: print('budget stop', e); return
        for x in ((r or {}).get('data') or {}).get('web', []) or []:
            u = x.get('url') or ''
            if c.execute('select 1 from docs where url=?', (u,)).fetchone(): continue
            txt = (x.get('title') or '') + '\n' + (x.get('description') or '')
            did = f.save_doc(c, sport, 'social', 'reddit' if 'reddit.com' in u else u.split('/')[2], u, x.get('title'), None, 'date_only:' + (date or ''), txt, {'q': q}, f'social_{sport}')
            mapper.map_doc(c, did); n += 1
    if forum and not date and FORUM.get(sport):
        try:
            r = f.scrape(FORUM[sport], f'social_{sport}')
            md = ((r or {}).get('data') or {}).get('markdown') or ''
            if md:
                did = f.save_doc(c, sport, 'forum', 'covers.com/forum', FORUM[sport] + '#' + f.now_utc(), 'covers forum snapshot', None, None, md[:100000], {}, f'social_{sport}')
                mapper.map_doc(c, did); n += 1
        except f.BudgetExceeded: pass
    c.commit(); print(f'{sport} {date or "today"}: social docs {n}')
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--sport', default='nba'); ap.add_argument('--date')
    a = ap.parse_args(); collect(a.sport, a.date)
