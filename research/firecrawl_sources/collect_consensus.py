"""Public betting % (tickets / money) and consensus picks, all sports.
 - Action Network public JSON (free, no Firecrawl credits): per game ML/spread/total ticket% and money% (book 15 = consensus).
   Forward runs store a timestamped snapshot (scrape_time < tip => usable pregame). Backfill for past dates returns the
   FINAL pregame snapshot -> stored with source 'actionnetwork_close' (only valid for decisions made at/near tip).
 - Covers.com consensus page via Firecrawl scrape (1 credit) forward snapshots (raw markdown kept in docs for parsing).
Usage: python3 collect_consensus.py --sports nba,nfl,nhl,cfb,cbb [--date YYYY-MM-DD] [--covers]"""
import argparse, json, urllib.request, datetime as dt, time
import fc_common as f
AN = {'nba': 'nba', 'nfl': 'nfl', 'nhl': 'nhl', 'cfb': 'ncaaf', 'cbb': 'ncaab', 'mlb': 'mlb'}
COVERS = {'nba': 'nba', 'nfl': 'nfl', 'nhl': 'nhl', 'cfb': 'ncaaf', 'cbb': 'ncaab', 'mlb': 'mlb'}
def an_get(sport, ymd):
    u = f'https://api.actionnetwork.com/web/v2/scoreboard/publicbetting/{AN[sport]}?bookIds=15&date={ymd}&periods=event'
    if sport in ('cbb', 'cfb'): u += '&division=D1'
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r: return json.loads(r.read())
        except Exception: time.sleep(3)
    return {}
def map_game(c, sport, tip, away, home):
    r = c.execute('select game_key, tip_time from schedule where sport=? and away=? and home=? and abs(julianday(tip_time)-julianday(?))<0.5', (sport, away, home, tip)).fetchone()
    if r: return r
    r = c.execute('select game_key, tip_time from schedule where sport=? and (home=? or away=? or home=? or away=?) and abs(julianday(tip_time)-julianday(?))<0.05', (sport, home, home, away, away, tip)).fetchone()
    return r or (f'{sport}:an:{away}@{home}:{tip[:10]}'.lower(), tip)
def an_collect(c, sport, date, backfill):
    d = an_get(sport, date.replace('-', '')); n = 0; st = f.now_utc()
    for g in d.get('games', []):
        teams = {t['id']: t.get('abbr') for t in g.get('teams', [])}
        home, away = teams.get(g.get('home_team_id')), teams.get(g.get('away_team_id'))
        tip = f.parse_time(g.get('start_time'))
        if not (tip and home and away): continue
        gk, tip2 = map_game(c, sport, tip, away, home)
        live = (not backfill) or st < tip2  # a 'backfill' date that returns future games (e.g. NFL weekly feed) is a live snapshot
        src = 'actionnetwork' if live else 'actionnetwork_close'
        for mk, rows in ((g.get('markets') or {}).get('15', {}).get('event', {}) or {}).items():
            for o in rows:
                bi = o.get('bet_info') or {}
                side = o.get('side') + (f":{o.get('value')}" if o.get('value') else '')
                c.execute('insert or ignore into consensus values(?,?,?,?,?,?,?,?,?,?,?)', (sport, gk, src, mk, side, (bi.get('tickets') or {}).get('percent'),
                          (bi.get('money') or {}).get('percent'), st, tip2, int(live and st < tip2), json.dumps({'odds': o.get('odds'), 'status': g.get('status')})))
                n += 1
    c.commit(); return n
def covers(c, sport):
    u = f'https://contests.covers.com/consensus/topconsensus/{COVERS[sport]}/overall'
    r = f.scrape(u, f'covers_{sport}')
    md = ((r or {}).get('data') or {}).get('markdown') or ''
    if md: f.save_doc(c, sport, 'consensus_page', 'covers.com', u + '#' + f.now_utc(), 'covers consensus snapshot', None, None, md[:100000], {}, f'covers_{sport}'); c.commit()
    return len(md)
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--sports', default='nba,nfl,nhl,cfb,cbb'); ap.add_argument('--date'); ap.add_argument('--covers', action='store_true')
    ap.add_argument('--start'); ap.add_argument('--end')
    a = ap.parse_args(); c = f.db(); today = f.day_pt()
    for sp in a.sports.split(','):
        if a.start:
            d = dt.date.fromisoformat(a.start); tot = 0
            while d <= dt.date.fromisoformat(a.end): tot += an_collect(c, sp, d.isoformat(), True); d += dt.timedelta(days=1); time.sleep(1)
            print(sp, 'backfill rows', tot)
        else:
            ds = a.date or today
            print(sp, ds, 'AN rows', an_collect(c, sp, ds, ds < today))
            if a.covers:
                try: print(sp, 'covers md', covers(c, sp))
                except f.BudgetExceeded as e: print('budget stop', e)
