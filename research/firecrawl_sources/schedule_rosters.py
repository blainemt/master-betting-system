"""Free (no Firecrawl credits): ESPN public scoreboard + rosters -> schedule/players tables used for game/player mapping and tip times.
Usage: python3 schedule_rosters.py [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--sports nba,nfl,...] [--rosters]"""
import json, sys, urllib.request, datetime as dt, argparse, time
import fc_common as f
ESPN = {'nba': 'basketball/nba', 'nfl': 'football/nfl', 'nhl': 'hockey/nhl', 'cfb': 'football/college-football',
        'cbb': 'basketball/mens-college-basketball', 'mlb': 'baseball/mlb'}
def get(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r: return json.loads(r.read())
        except Exception: time.sleep(2)
    return {}
def ensure(c):
    c.execute('create table if not exists players(sport text, team text, team_name text, player text, espn_id text, updated text, primary key(sport, team, player))')
    c.execute('create table if not exists teams(sport text, team text, display text, short text, location text, nickname text, espn_id text, primary key(sport, team))')
def sched(c, sport, day):
    extra = '&groups=50&limit=400' if sport == 'cbb' else ('&groups=80&limit=400' if sport == 'cfb' else '')
    d = get(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/scoreboard?dates={day.strftime("%Y%m%d")}{extra}')
    n = 0
    for e in d.get('events', []):
        comp = e['competitions'][0]; tm = {t['homeAway']: t['team'] for t in comp['competitors']}
        if 'home' not in tm: continue
        tip = f.parse_time(e['date'].replace('Z', ':00Z') if e['date'].count(':') == 1 else e['date'])
        h, a = tm['home'].get('abbreviation'), tm['away'].get('abbreviation')
        gk = f'{sport}:{day.isoformat()}:{a}@{h}'.lower()
        c.execute('insert or replace into schedule values(?,?,?,?,?,?,?,?,?,?,?)', (gk, sport, day.isoformat(), tip, h, a,
                  tm['home'].get('displayName'), tm['away'].get('displayName'), e['id'], e['status']['type']['name'], f.now_utc()))
        for t in tm.values():
            c.execute('insert or replace into teams values(?,?,?,?,?,?,?)', (sport, t.get('abbreviation'), t.get('displayName'), t.get('shortDisplayName'),
                      t.get('location'), t.get('name'), t.get('id')))
        n += 1
    return n
def rosters(c, sport):
    for (team, tid, disp) in c.execute('select team, espn_id, display from teams where sport=?', (sport,)).fetchall():
        d = get(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/teams/{tid}/roster')
        ath = d.get('athletes', [])
        if ath and isinstance(ath[0], dict) and 'items' in ath[0]: ath = [x for g in ath for x in g['items']]
        for p in ath:
            c.execute('insert or replace into players values(?,?,?,?,?,?)', (sport, team, disp, p.get('fullName'), p.get('id'), f.now_utc()))
    c.commit()
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); today = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(hours=8)).date()
    ap.add_argument('--start', default=(today - dt.timedelta(days=1)).isoformat()); ap.add_argument('--end', default=(today + dt.timedelta(days=7)).isoformat())
    ap.add_argument('--sports', default='nba,nfl,nhl,cfb,cbb,mlb'); ap.add_argument('--rosters', action='store_true')
    a = ap.parse_args(); c = f.db(); ensure(c)
    s, e = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    for sp in a.sports.split(','):
        tot = 0; d = s
        while d <= e: tot += sched(c, sp, d); d += dt.timedelta(days=1)
        c.commit(); print(sp, 'games', tot)
        if a.rosters and sp in ('nba', 'nfl', 'nhl', 'mlb'): rosters(c, sp); print(sp, 'players', c.execute('select count(*) from players where sport=?', (sp,)).fetchone()[0])
