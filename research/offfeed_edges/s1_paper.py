"""S1 forward paper test: arena scorekeeper factor applied to Kalshi NBA AST/BLK (REB control) ladders (PREREG v1 S1f).
Decision once per game at the first run with 0.4 h <= time to tip <= 2.0 h, using a ladder captured <= 45 min ago.
Per player-stat: Poisson mean fit to the ladder mids; adjusted prob = mid + [Pois(>=N; lam*(1+f)) - Pois(>=N; lam)] (market stays the anchor,
only the arena shift is added). Logs EVERY rung (hyp S1L, for the log-loss test) and the best rung/side per player-stat if edge >= 2c after fee (hyp S1P)."""
import json, math, re, pandas as pd
from common_oe import *
STAT = {'KXNBAAST': 'ast', 'KXNBABLK': 'blk', 'KXNBAREB': 'reb'}
NBA = {'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'PHO': 'PHX', 'BRK': 'BKN', 'CHO': 'CHA', 'NOR': 'NOP'}
IDX = pd.read_csv(os.path.join(HERE, 'data', 'arena_index.csv')).set_index(['stat', 'side', 'arena']).factor.to_dict()
def tri(x): return NBA.get(x, x)
def nba_sched(c):
    for k in (0, 1):
        d = (now() - dt.timedelta(hours=8) + dt.timedelta(days=k)).strftime('%Y%m%d')
        try: js = get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d}')
        except Exception as e: log('s1', f'sched fail {e}'); continue
        for e in js.get('events', []):
            comp = e['competitions'][0]; tm = {t['homeAway']: tri(t['team']['abbreviation']) for t in comp['competitors']}
            c.execute('insert or replace into games(game_id, sport, kickoff_utc, away, home, venue, indoor, neutral, updated_utc) values(?,?,?,?,?,?,?,?,?)',
                      (e['id'], 'nba', e['date'], tm['away'], tm['home'], comp.get('venue', {}).get('fullName'), 1, 1 if comp.get('neutralSite') else 0, iso()))
    c.commit()
def pge(n, lam): return 1 - sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(int(n)))
def fit(rungs):
    best = None
    for i in range(1, 400):
        lam = i * 0.05; err = sum((pge(n, lam) - m) ** 2 for n, m in rungs)
        if best is None or err < best[0]: best = (err, lam)
    return best[1]
def split(ev_suffix, away, home):
    return ev_suffix == (away + home) or tri(ev_suffix[:len(ev_suffix) // 2]) == away
def run(c):
    nba_sched(c); t0 = now(); made = 0
    for gid, ko, away, home, neutral in c.execute("select game_id, kickoff_utc, away, home, neutral from games where sport='nba'").fetchall():
        lead = (parse(ko) - t0).total_seconds() / 3600
        early = 8 <= lead <= 24
        if not (0.4 <= lead <= 2.0 or early or os.environ.get('S1_FORCE')) or neutral: continue
        HL, HP = ('S1eL', 'S1eP') if early else ('S1L', 'S1P')
        if c.execute("select 1 from paper where game_id=? and hyp=?", (gid, HL)).fetchone(): continue
        dcode = parse(ko).astimezone(dt.timezone(dt.timedelta(hours=-5))).strftime('%y%b%d').upper()
        for series, st in STAT.items():
            evs = [e for (e,) in c.execute('select distinct event_ticker from kalshi_ladder where series=? and event_ticker like ?', (series, f'{series}-{dcode}%')).fetchall()]
            combos = {a + b for a in [away] + [k for k, v in NBA.items() if v == away] for b in [home] + [k for k, v in NBA.items() if v == home]}
            ev = next((e for e in evs if e.split('-')[1][7:] in combos), None)
            if not ev: continue
            cap = c.execute('select max(captured_utc) from kalshi_ladder where event_ticker=?', (ev,)).fetchone()[0]
            if (t0 - parse(cap)).total_seconds() > 45 * 60: log('s1', f'{ev} stale {cap}'); continue
            rows = c.execute('select ticker, sub_title, yes_bid, yes_ask, no_ask from kalshi_ladder where event_ticker=? and captured_utc=?', (ev, cap)).fetchall()
            players = {}
            for tk, sub, yb, ya, na in rows:
                m = re.match(r'(.+): (\d+)\+', sub or '')
                if not m or yb is None or ya is None or ya <= 0: continue
                pseg = tk.split('-')[2]; side = 'home' if any(pseg.startswith(x) for x in [home] + [k for k, v in NBA.items() if v == home]) else 'vis'
                players.setdefault((m.group(1), side), []).append(dict(tk=tk, n=int(m.group(2)), mid=(yb + ya) / 2, ya=ya, na=na))
            for (pl, side), rs in players.items():
                f = IDX.get((st, side, home), 0.0); rs.sort(key=lambda r: r['n'])
                fitr = [(r['n'], r['mid']) for r in rs if 0.03 < r['mid'] < 0.97]
                if not fitr: continue
                lam = fit(fitr); best = None
                for r in rs:
                    adj = min(max(r['mid'] + pge(r['n'], lam * (1 + f)) - pge(r['n'], lam), 0.005), 0.995)
                    det = json.dumps(dict(player=pl, stat=st, side=side, arena=home, factor=f, lam=round(lam, 2), n=r['n'], cap=cap, lead_h=round(lead, 2)))
                    c.execute('insert or ignore into paper values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (f'{HL}|{r["tk"]}', HL, iso(t0), gid, ev, r['tk'], 'yes', r['mid'], 0.0, adj, r['mid'], det, None, None, None)); made += 1
                    for sd, px, p in (('yes', r['ya'], adj), ('no', r['na'], 1 - adj)):
                        if px and 0 < px < 1:
                            e = p - px - fee(px)
                            if e >= 0.02 and (best is None or e > best[0]): best = (e, sd, px, p, r, det)
                if best:
                    e, sd, px, p, r, det = best
                    c.execute('insert or ignore into paper values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (f'{HP}|{r["tk"]}', HP, iso(t0), gid, ev, r['tk'], sd, px, fee(px), p, r['mid'] if sd == 'yes' else 1 - r['mid'], det, None, None, None)); made += 1
        log('s1', f'{gid} {away}@{home} lead={lead:.2f}h rows_so_far={made}')
    c.commit(); return made
if __name__ == '__main__':
    print(run(db()))
