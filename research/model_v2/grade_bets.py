"""Leg-by-leg grading of the real Kalshi combos + Dabble entries for a date (default 2026-10-21 PT).
python3 research/model_v2/grade_bets.py  -> research/model_v2/bets_<date>.json + printed table
"""
import json, math, os, sys, glob, re, unicodedata, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATE = sys.argv[sys.argv.index('--date')+1] if '--date' in sys.argv else '2026-10-21'
FIX = {'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'PHO': 'PHX'}
CACHE = os.path.join(ROOT, f'data/live_snipe/boxes_{DATE}.json')
SER = {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm'}
DAB = {'PROP:player_points': ['pts'], 'PROP:player_rebounds': ['reb'], 'PROP:player_assists': ['ast'], 'PROP:player_threes': ['tpm'],
       'PROP:player_points_rebounds': ['pts', 'reb'], 'PROP:player_points_rebounds_assists': ['pts', 'reb', 'ast'],
       'PROP:player_points_assists': ['pts', 'ast'], 'PROP:player_rebounds_assists': ['reb', 'ast']}

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', '', s); return re.sub(r'[^a-z]', '', s)

def get(u): return json.load(urllib.request.urlopen(u, timeout=20))

def boxes():
    if os.path.exists(CACHE):
        B = json.load(open(CACHE))
        if all(g['final'] for g in B.values()): return B
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={DATE.replace('-', '')}")
    B = {}
    for ev in sb['events']:
        j = get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={ev['id']}")
        c = j['header']['competitions'][0]; cs = c['competitors']
        home = FIX.get(next(x for x in cs if x['homeAway'] == 'home')['team']['abbreviation'], next(x for x in cs if x['homeAway'] == 'home')['team']['abbreviation'])
        away = FIX.get(next(x for x in cs if x['homeAway'] == 'away')['team']['abbreviation'], next(x for x in cs if x['homeAway'] == 'away')['team']['abbreviation'])
        g = dict(id=ev['id'], final=bool(c['status']['type'].get('completed')), home=home, away=away,
                 score={FIX.get(x['team']['abbreviation'], x['team']['abbreviation']): int(x.get('score') or 0) for x in cs}, players={})
        for t in j.get('boxscore', {}).get('players', []):
            s = t['statistics'][0]; keys = s['keys']; tm = FIX.get(t['team']['abbreviation'], t['team']['abbreviation'])
            for a in s['athletes']:
                d = dict(zip(keys, a.get('stats') or []))
                def iv(k):
                    x = str(d.get(k, '0') or '0').split('-')[0]; return int(x) if x.isdigit() else 0
                try: mn = float(d.get('minutes') or 0)
                except Exception: mn = 0.0
                g['players'][norm(a['athlete']['displayName'])] = dict(name=a['athlete']['displayName'], team=tm, starter=bool(a.get('starter')), dnp=bool(a.get('didNotPlay')),
                    min=mn, pts=iv('points'), reb=iv('rebounds'), ast=iv('assists'), tpm=iv('threePointFieldGoalsMade-threePointFieldGoalsAttempted'), fouls=iv('fouls'))
        B[f'{away}@{home}'] = g
    json.dump(B, open(CACHE, 'w'), indent=1); return B

def find_game(B, code=None, label=None):
    for k, g in B.items():
        if code and code.endswith(g['away']+g['home']): return g
        if label:
            a, h = [FIX.get(x, x) for x in label.split('@')]
            if (g['away'], g['home']) == (a, h): return g
    return None

def kalshi_leg(B, lg):
    t = lg.get('kalshi_ticker') or lg.get('ticker'); parts = t.split('-'); ser = parts[0]; g = find_game(B, code=parts[1])
    if not g: return dict(ticker=t, result='no_game')
    final = g['final']; sc = g['score']; margin = abs(sc[g['home']]-sc[g['away']])
    base = dict(ticker=t, who=lg.get('who') or lg.get('leg'), game=f"{g['away']}@{g['home']}", final_margin=margin, game_final=final,
                p=lg.get('live_est') or lg.get('est') or lg.get('est_yes') or lg.get('hit_prob'), p_shrunk=lg.get('shrunk') or lg.get('blend'), ask=(lambda a: a/100 if a and a > 1 else a)(lg.get('yes_ask') or lg.get('entry_ask') or lg.get('ask') or lg.get('ask_at_build')),
                in_game=bool(lg.get('in_game') or lg.get('placed_in_game')), state_at_entry=dict(period=lg.get('period') or (lg.get('live_state') or {}).get('period'), clock=lg.get('clock') or (lg.get('live_state') or {}).get('clock'), margin=lg.get('margin') or (lg.get('live_state') or {}).get('score_margin'), cur=lg.get('cur', lg.get('cur_at_placement', (lg.get('live_state') or {}).get('total_pts')))))
    if ser in SER:
        p = g['players'].get(norm(lg.get('who') or lg.get('player')))
        k = int(parts[-1]); st = SER[ser]
        if not p: return dict(base, result='player_not_found')
        v = p[st]; hit = v >= k
        base.update(stat=st, line=f'{k}+', final=v, minutes=p['min'], starter=p['starter'], fouls=p['fouls'], typical_min=lg.get('typical_min'), dnp=p['dnp'])
    else:
        side = parts[-1]; tm = ''.join(c for c in side if c.isalpha()); num = ''.join(c for c in side if c.isdigit())
        if ser == 'KXNBATOTAL': v = sum(sc.values()); k = float(num)-0.5; hit = v > k; base.update(stat='total', line=f'over {k}', final=v)
        else:
            opp = [x for x in sc if x != tm][0]; v = sc[tm]-sc[opp]; k = (float(num)-0.5) if ser == 'KXNBASPREAD' else 0
            hit = v > k; base.update(stat='spread' if ser == 'KXNBASPREAD' else 'ml', line=f'{tm} by {k}+' if k else f'{tm} win', final=v)
    if lg.get('side') == 'no':  # NO leg: wins when the YES condition fails; est_yes is the YES-side estimate
        hit = not hit; base['side'] = 'no'; base['line'] = 'NOT ' + str(base.get('line'))
        if lg.get('est_yes') is not None and base.get('p') == lg.get('est_yes'): base['p'] = 1 - lg['est_yes']
    base['result'] = ('hit' if hit else 'miss') if final else ('hit_locked' if hit and ser != 'KXNBASPREAD' and ser != 'KXNBAGAME' else 'pending')
    return base

def dabble_leg(B, lg):
    g = find_game(B, label=lg['game'])
    base = dict(who=lg['player'], market=lg['market'], line=lg['line'], sel=lg['selection'], game=lg['game'], p=lg.get('model_prob'), moved_line=lg.get('moved_line'))
    if not g: return dict(base, result='no_game')
    p = g['players'].get(norm(lg['player']))
    if not p: return dict(base, result='player_not_found')
    v = sum(p[s] for s in DAB[lg['market']]); sc = g['score']
    base.update(final=v, minutes=p['min'], starter=p['starter'], fouls=p['fouls'], final_margin=abs(sc[g['home']]-sc[g['away']]), dnp=p['dnp'] or p['min'] == 0)
    if base['dnp']: base['result'] = 'void_dnp'; return base
    over = v > lg['line']
    if not g['final']: base['result'] = 'miss' if (lg['selection'] == 'under' and over) else 'pending'; return base
    base['result'] = 'hit' if (over == (lg['selection'] == 'over')) else 'miss'
    return base

def main():
    B = boxes(); out = dict(date=DATE, games={k: dict(score=g['score'], final=g['final']) for k, g in B.items()}, kalshi=[], dabble=[])
    recs = {}
    for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')):
        c = json.loads(l); recs[c.get('market_ticker')] = c
    for lfp in sorted(glob.glob(os.path.join(ROOT, f'data/real_bets/kalshi_*_{DATE}_legs.json'))):
        lf = json.load(open(lfp)); legs = lf['legs'] if isinstance(lf, dict) else lf; meta = {k: v for k, v in lf.items() if k != 'legs'} if isinstance(lf, dict) else {}
        mt = meta.get('market_ticker') or meta.get('ticker') or meta.get('market')
        c = (recs.get(mt) if mt else None) or next((r for r in recs.values() if r.get('legs_file') and r['legs_file'].endswith(os.path.basename(lfp))), {})
        c = dict(meta, **c)
        G = [kalshi_leg(B, l) for l in legs]; res = [x['result'] for x in G]
        js = [x['p'] for x in G if x.get('p')]; ja = [x['ask'] for x in G if x.get('ask')]
        out['kalshi'].append(dict(name=os.path.basename(lfp).replace(f'_{DATE}_legs.json', '').replace('kalshi_', ''),
            placed_at=c.get('placed_at') or c.get('placed_pt') or c.get('fill_pt'), ticker=mt, stake=c.get('stake') or c.get('total_cost'), max_payout=c.get('max_payout'),
            yes_price=c.get('yes_price'), n_legs=len(G), joint_est=(math.prod(js) if len(js) == len(G) else None), prod_ask=(math.prod(ja) if len(ja) == len(G) else None),
            hits=sum(r.startswith('hit') for r in res), misses=res.count('miss'), pending=res.count('pending'),
            outcome='WIN' if all(r.startswith('hit') for r in res) and 'pending' not in res else ('LOSS' if 'miss' in res else 'PENDING'), legs=G))
    tbl = json.load(open(os.path.join(ROOT, 'data/dabble_payouts.json')))['hedge']
    for l in open(os.path.join(ROOT, 'data/real_entries.jsonl')):
        e = json.loads(l)
        if not e.get('placed_at', '').startswith(DATE): continue
        G = [dabble_leg(B, x) for x in e['legs']]; res = [x['result'] for x in G]
        n = len([r for r in res if r != 'void_dnp']); m = res.count('miss')
        mult = tbl.get(str(n), {}).get(str(m)) if 'pending' not in res else None
        if mult is not None and m == 0: mult = e.get('multiplier', mult)
        out['dabble'].append(dict(placed_at=e['placed_at'], stake=e['stake'], potential=e.get('potential'), n_legs=len(G), misses=m, voids=res.count('void_dnp'), pending=res.count('pending'),
            payout_table_mult=mult, est_payout=None if mult is None else round(mult*e['stake'], 2), legs=G))
    json.dump(out, open(os.path.join(ROOT, f'research/model_v2/bets_{DATE}.json'), 'w'), indent=1)
    for b in out['kalshi']:
        print(f"\nKALSHI {b['name']} {b['placed_at']} price {b['yes_price']} joint_est {b['joint_est']} prod_ask {b['prod_ask']} stake ${float(b['stake'] or 0):.2f} max ${b['max_payout']:.0f} legs {b['n_legs']} hit {b['hits']} miss {b['misses']} pend {b['pending']} -> {b['outcome']}")
        for x in b['legs']: print(f"   {x['result']:10} {x.get('who') or '':24} {x.get('stat','')}:{x.get('line','')} final={x.get('final')} min={x.get('minutes')} p={x.get('p')} ask={x.get('ask')} margin={x.get('final_margin')} entry={x.get('state_at_entry')}")
    for b in out['dabble']:
        print(f"\nDABBLE {b['placed_at']} stake ${b['stake']} pot ${b['potential']} legs {b['n_legs']} miss {b['misses']} void {b['voids']} pend {b['pending']} table_mult={b['payout_table_mult']} est_payout={b['est_payout']}")
        for x in b['legs']: print(f"   {x['result']:10} {x['who']:24} {x['market'].replace('PROP:player_','')} {x['sel']} {x['line']} final={x.get('final')} min={x.get('minutes')} p={x.get('p')} margin={x.get('final_margin')}")

if __name__ == '__main__':
    main()
