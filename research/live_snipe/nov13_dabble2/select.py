"""Nov 13 Dabble 2-slip eligibility (rules t1022u): calibrated model>=.75; market ref = Dabble two-sided no-vig (Kalshi mid as
secondary); drop if model - dabble_novig >= .08 or model - kalshi_mid >= .08; market ref >= .70; no PRA; no injury/minutes flags."""
import json,sys
C=json.load(open('cands.json'))['cands']
def mk(c):
    ms=[v for v in (c['kalshi_mid_p'],c['dabble_novig_p']) if v is not None]; return min(ms) if ms else None
E=[]
for c in C:
    m=c['model_p']; r=mk(c)
    if m is None or r is None or c['injury_flag'] or c['minutes_flag'] or c['stat']=='points_rebounds_assists': continue
    if m<.75 or r<.70: continue
    if any(v is not None and m-v>=.08 for v in (c['dabble_novig_p'],c['kalshi_mid_p'])): continue
    c['mkt_ref']=r; c['score']=round(.5*m+.5*r,4); E.append(c)
E.sort(key=lambda c:-c['score'])
json.dump(E,open('eligible.json','w'),indent=1)
for c in E: print(f"{c['score']:.3f} {c['game'][:28]:28} {c['player'][:22]:22} {c['team']} {c['side']:4} {c['line']:>5} {c['stat'][:14]:14} m{c['model_p']} dnv{c['dabble_novig_p']} k{c['kalshi_mid_p']} dec{c['board_decimal']} min{c['proj_min']} inj'{c['injury']}' {c['start_pt']}")
print(len(E))
