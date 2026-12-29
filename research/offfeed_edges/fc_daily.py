"""Off-feed daily Firecrawl pulls (guarded by fc_common: DAILY_BUDGET + live 15,000 CREDIT_FLOOR; collector 'offfeed_edges').
Stores each page with OUR receipt time (data/offfeed.db fc_pages) so later tests never use lookahead. Hidden AI instructions logged, never followed.
Schedule (PT, called every loop; each source fires at most once per slot):
  NBA referee assignments  - once after 6:15 AM PT (posted ~9 AM ET)                        ~1 credit/day
  NHL starting goalies     - hourly 7 AM-4 PM PT on days with NHL games (DailyFaceoff)       ~10 credits/day
  NFL practice reports     - Wed/Thu/Fri/Sat once after 2 PM PT (RotoWire)                   ~1 credit/day
  Bills/CFB stadium wind news & NFL weather columns - weekly search (Thu 8 AM PT)          ~10 credits/week"""
import sys, json, sqlite3, datetime as dt
sys.path.insert(0, '/workspace/master-betting/research/firecrawl_sources')
import fc_common as f
from common_oe import db, iso, log, HERE
PAGES = {'nba_refs': 'https://official.nba.com/referee-assignments/', 'nhl_goalies': 'https://www.dailyfaceoff.com/starting-goalies',
         'nfl_practice': 'https://www.rotowire.com/football/practice-report.php'}
def slot(now):
    h = now.hour + now.minute / 60; out = []
    if h >= 6.25: out.append(('nba_refs', now.strftime('%F')))
    if 7 <= h <= 16: out.append(('nhl_goalies', now.strftime('%F %H')))
    if now.weekday() in (2, 3, 4, 5) and h >= 14: out.append(('nfl_practice', now.strftime('%F')))
    return out
def main():
    c = db(); c.execute('create table if not exists fc_pages(source text, slot text, url text, received_utc text, markdown text, meta text, hidden int, primary key(source, slot))')
    now = dt.datetime.now()  # box clock is PT
    for src, sl in slot(now):
        if c.execute('select 1 from fc_pages where source=? and slot=?', (src, sl)).fetchone(): continue
        try: out = f.scrape(PAGES[src], 'offfeed_edges', max_age=0)
        except Exception as e: log('fc_daily', f'{src} blocked: {e}'); continue
        md = ((out or {}).get('data') or {}).get('markdown', '') or ''; meta = ((out or {}).get('data') or {}).get('metadata', {})
        hid = 1 if f.check_hidden(md, PAGES[src], 'offfeed_edges') else 0
        c.execute('insert or ignore into fc_pages values(?,?,?,?,?,?,?)', (src, sl, PAGES[src], iso(), md, json.dumps(meta)[:4000], hid)); c.commit()
        log('fc_daily', f'{src} {sl} {len(md)} chars hidden={hid}')
if __name__ == '__main__':
    main()
