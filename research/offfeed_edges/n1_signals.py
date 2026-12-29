"""N1b "bet before the move" paper signals (PREREG v1 N1b). Reads the recorder's news_event table READ-ONLY (never writes it).
When an NBA player flips to OUT (first_seen within the last 20 min), the player was a real rotation player (his Kalshi PTS ladder had 10+ mid >= 0.5
in our last capture before the news), and a TEAMMATE's Kalshi PTS/REB/AST rung nearest 50c has NOT moved (|mid now - mid before news| <= 1c),
paper-buy YES at the current ask (+fee). Follow-up: mid at +30 min and last pregame mid (CLV), then Kalshi settlement via kalshi_capture.settle."""
import json, re, sqlite3
from common_oe import *
SNAP = '/workspace/master-betting/data/snapshots.db'; SER = ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST']; API = 'https://api.elections.kalshi.com/trade-api/v2'
TEAMS = os.path.join(HERE, 'data', 'nba_teams.json')
def teams():
    if not os.path.exists(TEAMS):
        js = get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams')
        m = {t['team']['displayName']: t['team']['abbreviation'] for t in js['sports'][0]['leagues'][0]['teams']}; json.dump(m, open(TEAMS, 'w'))
    return json.load(open(TEAMS))
ALIAS = {'NY': ['NYK', 'NY'], 'GS': ['GSW', 'GS'], 'SA': ['SAS', 'SA'], 'NO': ['NOP', 'NO'], 'UTAH': ['UTA'], 'WSH': ['WAS']}
def mids_at(c, ev, before):
    t = c.execute('select max(captured_utc) from kalshi_ladder where event_ticker=? and captured_utc<=?', (ev, before)).fetchone()[0]
    if not t: return None, {}
    return t, {tk: (sub, (yb + ya) / 2, ya) for tk, sub, yb, ya in c.execute('select ticker, sub_title, yes_bid, yes_ask from kalshi_ladder where event_ticker=? and captured_utc=? and yes_ask>0', (ev, t))}
def live(tk):
    m = get(f'{API}/markets/{tk}')['market']; yb, ya = float(m['yes_bid_dollars']), float(m['yes_ask_dollars']); return (yb + ya) / 2, ya, m.get('status')
def detect(c):
    tm = teams(); t0 = now(); made = 0
    s = sqlite3.connect(f'file:{SNAP}?mode=ro', uri=True, timeout=30)
    since = (t0 - dt.timedelta(minutes=20)).isoformat()
    for team, player, old, new, seen in s.execute("select team, player, old_status, new_status, first_seen_at from news_event where sport='nba' and kind='injury_status' and first_seen_at>=? and lower(new_status)='out' and lower(coalesce(old_status,''))<>'out'", (since,)):
        ab = tm.get(team); codes = ALIAS.get(ab, [ab])
        g = c.execute("select game_id, kickoff_utc, away, home from games where sport='nba' and (away in (%s) or home in (%s)) and kickoff_utc>?" % (','.join('?' * len(codes)), ','.join('?' * len(codes))), (*codes, *codes, iso(t0))).fetchone()
        if not g or (parse(g[1]) - t0).total_seconds() > 12 * 3600: continue
        seen_z = parse(seen).strftime('%Y-%m-%dT%H:%M:%SZ')
        for ser in SER:
            ev = next((e for (e,) in c.execute('select distinct event_ticker from kalshi_ladder where series=? and event_ticker like ? and captured_utc>?', (ser, f'{ser}-%', iso(t0 - dt.timedelta(hours=14)))) if any(e.endswith(a + h) for a in ALIAS.get(g[2], [g[2]]) for h in ALIAS.get(g[3], [g[3]]))), None)
            if not ev: continue
            tpre, pre = mids_at(c, ev, seen_z)
            if not pre: continue
            last = player.split()[-1].upper()
            if ser == 'KXNBAPTS' and not any(last in tk.split('-')[2] and (sub or '').endswith(' 10+') and m >= 0.5 for tk, (sub, m, a) in pre.items()):
                break  # not a rotation scorer -> no signal for this news item
            byp = {}
            for tk, (sub, m, a) in pre.items():
                seg = tk.split('-')[2]
                if last in seg or not any(seg.startswith(x) for x in codes): continue
                byp.setdefault(seg, []).append((abs(m - 0.5), tk, m))
            for seg, lst in byp.items():
                _, tk, m0 = min(lst)
                try: m1, ya, st = live(tk)
                except Exception: continue
                if st != 'active' or abs(m1 - m0) > 0.01 or not (0 < ya < 1): continue
                pid = f'N1b|{tk}|{seen_z}'
                c.execute('insert or ignore into paper values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (pid, 'N1b', iso(t0), g[0], ev, tk, 'yes', ya, fee(ya), None, m1,
                          json.dumps(dict(out_player=player, team=team, news_seen=seen, pre_cap=tpre, pre_mid=m0)), None, None, None))
                c.execute('insert or ignore into n1_follow values(?,?,?,?,?,?,?,?)', (pid, tk, m1, iso(t0), None, None, None, None)); made += 1
    c.commit(); return made
def follow(c):
    t0 = now(); k = 0
    for pid, tk, eu, m30 in c.execute('select n.paper_id, n.ticker, n.entry_utc, n.mid_30 from n1_follow n join paper p on p.id=n.paper_id join games g on g.game_id=p.game_id where p.result is null and g.kickoff_utc>?', (iso(t0),)).fetchall():
        try: m, ya, st = live(tk)
        except Exception: continue
        if st != 'active': continue
        if m30 is None and (t0 - parse(eu)).total_seconds() >= 30 * 60: c.execute('update n1_follow set mid_30=?, mid_30_utc=? where paper_id=?', (m, iso(t0), pid))
        c.execute('update n1_follow set mid_last=?, mid_last_utc=? where paper_id=?', (m, iso(t0), pid)); k += 1
    c.commit(); return k
if __name__ == '__main__':
    c = db(); a = detect(c); b = follow(c); log('n1', f'signals={a} followed={b}'); print(a, b)
