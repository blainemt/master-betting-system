"""Nov 13 Dabble 2-slip FALLBACK pool. Strict rules (cal model>=.75, gap<8 vs Dabble no-vig) yield 0 legs on tonight's board
(checked in select.py). Fallback keeps every other rule: gap<8pt vs Dabble no-vig AND Kalshi mid, model>=mkt-5pt (model backs side),
no PRA, no NHL Less 0.5 points unless model&mkt>=.70, ESPN injury clean, NBA proj min>=20 & not cold start (More legs >=26),
two-sided Dabble price required. Rank by min(model, mkt). Read-only."""
import json,sys
sys.path.insert(0,'/workspace/master-betting')
import dabble_payouts as dp
C=json.load(open('cands.json'))['cands']
def amer(d): return None if not d else (round((d-1)*100) if d>=2 else round(-100/(d-1)))
P=[]
for c in C:
    m=c['model_p']; d=c['dabble_novig_p']; k=c['kalshi_mid_p']
    if m is None or d is None or not c['two_sided']: continue
    if c['stat']=='points_rebounds_assists' or c['injury_flag']: continue
    if c['league']=='nba':
        pm=c['proj_min'] or 0
        if pm<20 or pm<26 and c['side']=='More': continue
    mk=min(v for v in (d,k) if v is not None)
    if any(v is not None and m-v>=.08 for v in (d,k)) or m<mk-.05: continue
    if c['league']=='nhl' and c['stat']=='points' and c['line']==0.5 and c['side']=='Less' and min(m,mk)<.70: continue
    opp=[x for x in C if x['fixture_id']==c['fixture_id'] and x['player']==c['player'] and x['stat']==c['stat'] and x['line']==c['line'] and x['side']!=c['side']]
    a=amer(c['board_decimal']); b=amer(opp[0]['board_decimal']) if opp else None
    mult,status=dp.leg_multiplier(a,b)
    c.update(mkt_p=mk,floor_p=min(m,mk),american=a,opp_american=b,mult=mult,tier=status)
    P.append(c)
P.sort(key=lambda c:-c['floor_p'])
json.dump(P,open('pool.json','w'),indent=1)
for c in P[:70]: print(f"{c['floor_p']:.3f} {c['game'][:24]:24} {c['player'][:20]:20} {c['team']} {c['side']:4} {c['line']:>5} {c['stat'][:8]:8} m{c['model_p']:.3f} d{c['dabble_novig_p']} k{c['kalshi_mid_p']} {c['american']}/{c['opp_american']} x{c['mult']} min{round(c['proj_min'] or 0)}")
print(len(P))
