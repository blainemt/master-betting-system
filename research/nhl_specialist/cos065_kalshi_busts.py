#!/usr/bin/env python3
"""Autopsy of real-Kalshi NHL busted legs >=0.80 (side ask, else model_p)."""
import json, re, sys, collections
sys.path.insert(0, '/workspace/master-betting/research/nhl_specialist')
from cos065_pbp_autopsy import *
U = json.load(open(HERE + '/_unique_nhl_legs.json'))
B = [u for u in U if u['result'] in ('yes','no') and u['p_band'] is not None and u['p_band'] >= 0.8 and u['result'] != u['side']]
out = []
for u in sorted(B, key=lambda u: (u['date'], u['ticker'])):
    t = u['ticker']; parts = t.split('-')
    date, teams = parse_event(t)
    gid, a, b = find_game(date, teams)
    rec = dict(date=date, ticker=t, side=u['side'], fam=u['fam'], ask=u['ask'], model_p=u['model_p'], p=u['p_band'],
               n_inst=u['n'], name=(u['names'][:1] or [''])[0], gid=gid)
    if gid is None:
        rec['cause'] = 'game_not_found'; out.append(rec); continue
    G = load(gid)
    rec['final'] = f"{G['away']} {G['final'][0]} @ {G['home']} {G['final'][1]} ({G['last']})"
    if u['fam'] in ('PTS','GOAL','AST'):
        m = re.match(r'([A-Z]+?)([A-Z]+)(\d+)$', parts[2])
        team = m[1]; strike = int(parts[3]) if len(parts) > 3 else 1
        nm = re.sub(r'^NOT:\s*', '', rec['name'])
        nm = re.split(r':', nm)[0].strip()
        pid = resolve_pid(nm) if nm else None
        if pid is None:
            # fall back: sweater number + team from roster
            num = int(m[3]); tm = MAP.get(team, team)
            c = [k for k, r in G['ros'].items() if r.get('sweaterNumber') == num and (G['home'] if r.get('teamId') else None)]
            # roster teamId match
            hid_ids = [k for k, r in G['ros'].items() if r.get('sweaterNumber') == num]
            pid = hid_ids[0] if len(hid_ids) == 1 else None
            rec['pid_fallback'] = True
        rec.update(team=team, strike=strike, pid=pid, player=nm)
        if pid is None:
            rec['cause'] = 'player_not_found'; out.append(rec); continue
        ev = player_events(G, pid)
        cnt = {'PTS': len(ev), 'GOAL': sum(e['role']=='G' for e in ev), 'AST': sum(e['role'] in ('A1','A2') for e in ev)}[u['fam']]
        rec['pbp_count'] = cnt; rec['events'] = ev
        if u['side'] == 'no':
            # bust: count >= strike. decisive event = the strike-th event
            sel = [e for e in ev if (u['fam']=='PTS') or (u['fam']=='GOAL' and e['role']=='G') or (u['fam']=='AST' and e['role'] in ('A1','A2'))]
            dec = sel[strike-1] if len(sel) >= strike else None
            rec['decisive'] = dec
    else:
        rec['goals'] = [dict(team=x['team'], p=x['period'], pt=x['ptype'], t=x['t'], sit=x['sit'], eng=(x['goalie'] is None)) for x in G['goals']]
    out.append(rec)
json.dump(out, open(HERE + '/_kalshi_bust_autopsy.json', 'w'), indent=1, default=str)
for r in out:
    d = r.get('decisive')
    print(r['date'], r['ticker'], r['side'], round(r['p'],3), r['n_inst'], r.get('player',''), r.get('strike',''), 'cnt=',r.get('pbp_count'), '|', (f"{d['role']} {d['st']} {d['ptype']} P{d['period']} {d['t']} {d['sit']}" if d else ''), r.get('final'), r.get('cause',''), 'FB' if r.get('pid_fallback') else '')
