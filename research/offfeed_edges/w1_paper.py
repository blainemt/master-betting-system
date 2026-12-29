"""W1 forecast-wind paper test + W1m shadow feature (PREREG v1/v1.1). Decision once per game, at the first run with 2 h <= lead <= 3.5 h
(fallback: any run with lead >= 1.5 h if earlier runs were missed). Wind = NWS (primary) else Open-Meteo, latest capture with receipt <= now and lead >= 2 h.
Tickets (1 contract, paper): W1a NO on main-line rung if windy (>=10 mph); W1b same on calm (<6 mph); W1c YES on main rung if windy.
W1m shadow: ladder-mid CDF shifted by DELTA when windy; every rung where model P(NO) > NO ask + fee + 1c is logged (never bet)."""
import json, re, datetime as dt
from zoneinfo import ZoneInfo
from common_oe import *
DELTA = 2.3; ET = ZoneInfo('America/New_York')
ATT = json.load(open(os.path.join(HERE, 'data', 'wind_attenuation.json')))
EXCL = set(json.load(open(os.path.join(HERE, 'data', 'roof_overrides.json')))['exclude_venue_names'])
ALIAS = {'JAX': 'JAC', 'WSH': 'WAS', 'LAR': 'LA'}
def ev_code(sport, ko, away, home):
    d = parse(ko).astimezone(ET).strftime('%y%b%d').upper()
    cands = {away + home, ALIAS.get(away, away) + ALIAS.get(home, home), ALIAS.get(away, away) + home, away + ALIAS.get(home, home)}
    return [('KXNFLTOTAL-' if sport == 'nfl' else 'KXNCAAFTOTAL-') + d + x for x in cands]
def norm(x): return re.sub(r'[^a-z]', '', (x or '').lower().replace('state', 'st').replace('st.', 'st'))
def match_event(c, gid, sport, ko, away, home):
    for e in ev_code(sport, ko, away, home):
        if c.execute('select 1 from kalshi_ladder where event_ticker=? limit 1', (e,)).fetchone(): return e
    d = parse(ko).astimezone(ET).strftime('%y%b%d').upper(); nm = c.execute('select away_names, home_names from team_names where game_id=?', (gid,)).fetchone()
    if not nm: return None
    ser = 'KXNFLTOTAL' if sport == 'nfl' else 'KXNCAAFTOTAL'
    for ev, title in c.execute('select event_ticker, title from kalshi_events where series=? and event_ticker like ?', (ser, f'{ser}-{d}%')).fetchall():
        parts = [norm(p) for p in (title or '').split(':')[0].split(' vs ')]
        if len(parts) != 2: continue
        ok = lambda names, p: any(norm(n) == p for n in names.split('|'))
        if ok(nm[0], parts[0]) and ok(nm[1], parts[1]) or ok(nm[0], parts[1]) and ok(nm[1], parts[0]): return ev
    return None
def ladder(c, ev):
    t = c.execute('select max(captured_utc) from kalshi_ladder where event_ticker=?', (ev,)).fetchone()[0]
    if not t: return None, []
    rows = c.execute('select ticker, strike, yes_bid, yes_ask, no_bid, no_ask, yes_ask_size from kalshi_ladder where event_ticker=? and captured_utc=? and strike is not null order by strike', (ev, t)).fetchall()
    out = []
    for tk, k, yb, ya, nb, na, sz in rows:
        if yb is None or ya is None or ya <= 0 or yb <= 0 and ya >= 1: continue
        out.append(dict(ticker=tk, k=k, mid=(yb + ya) / 2, yb=yb, ya=ya, nb=nb, na=na))
    m = 1.0  # monotone (P(over k) non-increasing in k)
    for r in out: r['pm'] = m = min(m, r['mid'])
    return t, out
def p_over(lad, x):
    if not lad: return None
    if x <= lad[0]['k']: return lad[0]['pm']
    if x >= lad[-1]['k']: return lad[-1]['pm']
    for a, b in zip(lad, lad[1:]):
        if a['k'] <= x <= b['k']: w = (x - a['k']) / (b['k'] - a['k']); return a['pm'] + w * (b['pm'] - a['pm'])
def wind_now(c, gid):
    for src in ('nws', 'open-meteo'):
        r = c.execute('select wind_mph, gust_mph, lead_h, captured_utc from wind_forecast where game_id=? and source=? and lead_h>=2 and wind_mph is not null order by captured_utc desc limit 1', (gid, src)).fetchone()
        if r: return src, r
    return None, None
def run(c):
    t0 = now(); made = 0
    for gid, sport, ko, away, home, venue in c.execute('select game_id, sport, kickoff_utc, away, home, venue from games where indoor=0').fetchall():
        if venue in EXCL: continue
        lead = (parse(ko) - t0).total_seconds() / 3600
        early = 18 <= lead <= 30
        if not (1.5 <= lead <= 3.5 or early): continue
        pre = 'W1e' if early else 'W1'
        if early and c.execute("select 1 from paper where game_id=? and hyp like 'W1e%'", (gid,)).fetchone(): continue
        if not early and c.execute("select 1 from paper where game_id=? and hyp like 'W1%' and hyp not like 'W1e%'", (gid,)).fetchone(): continue
        if True:
            src, w = wind_now(c, gid)
            if not w: log('w1', f'{gid} no forecast'); continue
            ev = match_event(c, gid, sport, ko, away, home)
            if not ev: log('w1', f'{gid} {away}@{home} no Kalshi event'); continue
            cap, lad = ladder(c, ev)
            if not lad or (t0 - parse(cap)).total_seconds() > 45 * 60: log('w1', f'{gid} stale/empty ladder {cap}'); continue
            wind, gust, wlead, wcap = w; windy = wind >= 10; calm = wind < 6; weff = wind * float(ATT.get(venue, 1.0))
            main = min(lad, key=lambda r: abs(r['mid'] - 0.5))
            det = dict(wind_src=src, wind=wind, gust=gust, wind_lead_h=wlead, wind_cap=wcap, ladder_cap=cap, k=main['k'], lead_h=round(lead, 2), venue=venue, sport=sport, wind_eff=round(weff, 1))
            c.execute('insert or replace into shadow_features values(?,?,?,?,?)', (iso(t0), 'w1_wind_mph', gid, wind, json.dumps(det)))
            tickets = []
            if early:
                if windy: tickets += [('W1e', 'no', main)]
                if weff >= 10: tickets += [('W1e2', 'no', main)]
                c.execute('insert or ignore into paper values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (f'W1elog|{gid}', 'W1elog', iso(t0), gid, ev, main['ticker'], 'none', 0, 0, None, None, json.dumps(det), 'n/a', 0, iso(t0)))
            else:
                if windy: tickets += [('W1a', 'no', main), ('W1c', 'yes', main)]
                if calm: tickets += [('W1b', 'no', main)]
                if weff >= 10: tickets += [('W1a2', 'no', main)]
            for hyp, side, r in tickets:
                price = r['na'] if side == 'no' else r['ya']
                if price is None or price <= 0 or price >= 1: continue
                c.execute('insert or ignore into paper values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (f'{hyp}|{gid}', hyp, iso(t0), gid, ev, r['ticker'], side, price, fee(price),
                          None, (1 - r['pm']) if side == 'no' else r['pm'], json.dumps(det), None, None, None)); made += 1
            if windy and not early:  # W1m shadow rungs
                for r in lad:
                    pno = 1 - p_over(lad, r['k'] + DELTA)
                    if r['na'] and 0 < r['na'] < 1 and pno > r['na'] + fee(r['na']) + 0.01:
                        c.execute('insert or ignore into paper values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (f'W1m|{gid}|{r["k"]}', 'W1m', iso(t0), gid, ev, r['ticker'], 'no', r['na'], fee(r['na']),
                                  pno, 1 - r['pm'], json.dumps(det), None, None, None)); made += 1
            log('w1', f'{gid} {away}@{home} wind={wind:.1f}({src}) main={main["k"]} tickets={len(tickets)}')
    c.commit(); return made
if __name__ == '__main__':
    print(run(db()))
