#!/usr/bin/env python3
"""GB-221: leg-level table. Grades from leg_grades rows (latest complete per combo ticker),
enriched with placement-leg fields (prob_source, side_first, model_source, sharp_p). Read-only inputs."""
import json, re, collections
from pathlib import Path
ROOT = Path('/workspace/master-betting'); OUT = ROOT/'research/accel'
T = json.load(open(OUT/'tickets_raw.json'))
rows = [json.loads(l) for l in open(ROOT/'data/real_kalshi_combos.jsonl') if l.strip()]
place_legs = collections.defaultdict(dict)   # combo ticker -> (market,side) -> leg
for r in rows:
    if r.get('row_type') == 'leg_grades' or not isinstance(r.get('legs'), list): continue
    t = r.get('ticker') or r.get('market_ticker')
    for l in r['legs']:
        if not isinstance(l, dict): continue
        k = (l.get('market_ticker') or l.get('ticker'), str(l.get('side')).lower())
        cur = place_legs[t].get(k, {})
        merged = dict(cur)
        for kk, vv in l.items():
            if vv is not None and (kk not in merged or merged[kk] is None): merged[kk] = vv
        place_legs[t][k] = merged

def fnum(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None

def sport_of(l, tk):
    s = str(l.get('sport') or l.get('sport_from_series') or '').upper()
    s = {'CBB':'NCAAB','CFB':'NCAAF','NCAAMB':'NCAAB','NCAAFB':'NCAAF'}.get(s, s)
    if s in ('NBA','NFL','NHL','NCAAB','NCAAF','MLB'): return s
    p = (tk or '').split('-')[0].upper()
    for key, sp in (('NCAAMB','NCAAB'),('NCAAF','NCAAF'),('KXNCAAF','NCAAF'),('NBA','NBA'),('NFL','NFL'),('NHL','NHL'),('MLB','MLB')):
        if key in p: return sp
    return 'OTHER'

def market_of(tk, series):
    p = (series or (tk or '').split('-')[0]).upper()
    prot = p.endswith('PROT')
    b = p[:-4] if prot else p
    per = ''
    m = re.search(r'(1H|2H|1Q|2Q|3Q|4Q)', b)
    if m: per = m.group(1) + '_'
    if 'TEAMTOTAL' in b: cat = 'team_total'
    elif 'SPREAD' in b: cat = 'spread'
    elif 'TOTAL' in b: cat = 'total'
    elif b.endswith('GAME') or b.endswith('MATCH') or 'WINNER' in b or b in ('KXNBA','KXNFL','KXNHL','KXNCAAMB','KXNCAAF'): cat = 'moneyline'
    elif prot: cat = 'prop_prot'
    else: cat = 'prop'
    return per + cat

FAKE = ('kalshi_mid', 'market_implied', 'side_ask', 'no_admitted', 'ask_fallback')
legs = []
for t in T:
    pl = place_legs.get(t['ticker'], {})
    for g in t['legs']:
        mt = g.get('market_ticker'); side = str(g.get('side')).lower()
        p = pl.get((mt, side), {})
        m = dict(p); m.update({k: v for k, v in g.items() if v is not None})
        src = m.get('model_source'); ps = p.get('prob_source') or g.get('prob_source')
        mp = fnum(m.get('model_p')); pc = fnum(m.get('p_cal'))
        if pc is None: pc = fnum(m.get('cal_p'))
        if src and any(f in str(src).lower() for f in FAKE): cls = 'market_derived'
        elif ps == 'sharp': cls = 'market_derived'
        elif src or ps in ('model', 'model+sharp'): cls = 'real_model'
        elif mp is not None or pc is not None: cls = 'model_p_unlabeled'
        else: cls = 'none'
        sf = p.get('side_first') if isinstance(p.get('side_first'), dict) else None
        legs.append(dict(combo=t['ticker'], tag=t['tag'], slate=t['slate'], placed_at=t['placed_at'],
            market_ticker=mt, side=side, outcome=g.get('outcome'), sport=sport_of(m, mt),
            market=market_of(mt, m.get('series')), model_p=mp, p_cal=pc, p_adj=fnum(m.get('p_adj')),
            side_ask=fnum(m.get('side_ask')) if fnum(m.get('side_ask')) is not None else fnum(m.get('ask')),
            sharp_p=fnum(p.get('sharp_p')), prob_source=ps, model_source=src, src_class=cls,
            side_first_status=(sf or {}).get('status'), protected=bool(m.get('protected')) or 'PROT' in (mt or ''),
            phase=p.get('phase'), in_game_ticket=t['in_game'], placer=t['placer'], ticket_result=t['ticket_result']))
json.dump(legs, open(OUT/'legs.json','w'), default=str)
print(len(legs))
c = collections.Counter((l['slate'], l['src_class']) for l in legs if str(l['slate']) >= '2026-12-20')
for k in sorted(c): print(k, c[k])
