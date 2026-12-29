#!/usr/bin/env python3
"""Dec 27 NBA candidate-leg audit (read-only inputs; writes only into this folder).
Candidates = (a) NBA legs on today's filled tickets in data/real_kalshi_combos.jsonl (read-only) and
(b) 'highly rated' ladder legs from the 12:45 PM PT forward-logger capture: cal_p >= 0.80 and 0.70 <= ask <= 0.95.
No slate-planner leg pool exists for Dec 27 (research-only override from 12:36 PM PT)."""
import json, csv, os, collections
ROOT='/workspace/master-betting'; HERE=os.path.dirname(os.path.abspath(__file__)); DATE='2026-12-27'
FLD=ROOT+f'/research/nba_specialist/forward_logger/logs/{DATE}/'
J=lambda f:[json.loads(x) for x in open(FLD+f)]
LAD=J('ladder.jsonl'); INJ=J('injuries.jsonl')
idx={(r['ticker'],r['side']):r for r in LAD}
norm=lambda s:(s or '').lower().replace('.','').replace("'",'').replace(' jr','').replace(' iii','').replace(' ii','').strip()
off={norm(r['player']):r['status'] for r in INJ if r['source']=='nba_official_pdf'}
oth=collections.defaultdict(set)
for r in INJ:
    if r['source']!='nba_official_pdf' and r.get('status') in ('OUT','DOUBTFUL','QUESTIONABLE','DTD'): oth[norm(r['player'])].add(r['status'])
filled={}
for r in (json.loads(l) for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()):
    if r.get('event')!='combo_fill' or r.get('slate_date')!=DATE: continue
    for lg in r.get('legs') or []:
        if not lg['ticker'].startswith('KXNBA'): continue
        e=filled.setdefault((lg['ticker'],lg.get('side')),dict(lg,tickets=[])); e['tickets'].append(r.get('tag') or r.get('order_id') or '?')
LBL={'player_points':'PTS','player_rebounds':'REB','player_assists':'AST','player_threes':'3PT'}
B2B={'WSH','CHA','BKN','ORL','UTAH','POR','DET','ATL','IND','LAC','MEM'}
CTX={'LAL':'Luka DOUBTFUL (official 12:45 PT): usage to Reaves/Grimes; LAL props very fragile',
 'PHI':'Embiid DOUBTFUL: Bona/LeBron/Maxey frontcourt+usage bump','LAC':'B2B; Beal OUT, Garland Q (expected starter) per RotoWire/ESPN; LAC not yet on official report; PHI -9.5 road fav = blowout risk',
 'MIN':'Edwards, DiVincenzo, Shannon, Hyland OUT; Kuminga Q: LaMelo/Dosunmu/McDaniels usage up','GS':'Butler + Porzingis + Moody + Melton OUT; Curry probable',
 'IND':'B2B (at altitude after UTAH); Siakam + Nesmith + Haliburton OUT; DEN -11.5 = blowout risk; McConnell/Furphy Q',
 'DEN':'DEN -11.5 home fav: starter-minute blowout risk; DeRozan OUT, Hachimura doubtful',
 'SA':'Wembanyama + Fox + Keldon OUT; Castle Q (expected starter)','ATL':'B2B; Jalen Johnson + McCollum + Kispert OUT',
 'DET':'B2B; Cade + Duren + Collins OUT','POR':'B2B; Lillard + Sharpe OUT','CLE':'CLE -10.5 vs B2B WSH: blowout risk',
 'WSH':'B2B, +10.5 dog: blowout risk; Kyshawn George OUT','MIA':'MIA -10.5 vs B2B CHA: blowout risk','CHA':'B2B +10.5 dog; Knueppel + Coby White + Reid OUT',
 'NY':'NY -10.5 vs B2B BKN: blowout risk','BKN':'B2B +10.5 dog','ORL':'B2B; Banchero + Franz OUT, KPJ Q','MIL':'Turner + Kuzma + Jaquez OUT',
 'UTAH':'B2B; Nurkic now OUT (was Q Dec 26); highest total 234.5','SAC':'Keegan Murray OUT','MEM':'B2B (stays in LA); Jerome/Post/GG Jackson out per ESPN/RotoWire'}
def legname(r): return f"{r['player']} {LBL.get(r['market'],r['market'])} {r['threshold']}+ {r['side'].upper()}"
def alt_rung(r):
    best=None
    for x in LAD:
        if x['player']!=r['player'] or x['market']!=r['market'] or x['side']!='no' or x['ask'] is None: continue
        if x['threshold']<=(r['threshold'] or 0) or not (0.85<=x['ask']<=0.95): continue
        if x['raw_model_p'] is None or abs(x['raw_model_p']-x['ask'])>0.10: continue
        if x['hist_miss_rate'] is None or x['hist_miss_rate']>0.10: continue
        if best is None or x['threshold']<best['threshold']: best=x
    if not best: return None
    return f"{LBL.get(best['market'])} {best['threshold']}+ NO @ {best['ask']:.2f} (raw {best['raw_model_p']:.2f}, hist miss {best['hist_miss_rate']:.0%})"
keys=set(filled)
PMAP={k:(k[0].replace('PROT-','-',1),k[1]) for k in filled}
for k,r in idx.items():
    if r.get('cal_p') is not None and r.get('ask') is not None and r['cal_p']>=0.80 and 0.70<=r['ask']<=0.95: keys.add(k)
out=[]
for k in keys:
    fl=filled.get(k); lad=idx.get(PMAP.get(k,k)); b=lad or fl
    reasons=[]
    r={'ticker':k[0],'side':k[1],'player':b.get('player'),'team':b.get('team'),'game':b.get('game'),'market':b.get('market'),
       'threshold':b.get('threshold'),'filled':','.join(sorted(set(fl['tickets']))) if fl else '','n_tickets':len(fl['tickets']) if fl else 0,
       'on_ladder':bool(lad),'prot':'PROT' in k[0],'fill_ask':(fl or {}).get('side_ask'),'fill_inj':(fl or {}).get('injury_status')}
    ask=lad['ask'] if lad else fl.get('side_ask')
    if fl and 'PROT' in k[0]: reasons.append('PROTECTED leg: DNP/1st-half-only resolves to pregame fair price')
    raw=(lad or {}).get('raw_model_p'); cl=(lad or {}).get('cal_p'); cf=(fl or {}).get('cal_p') or (fl or {}).get('model_p')
    verdict='KEEP'; swap=''
    gaps={'raw':(raw-ask) if raw is not None and ask is not None else None,'cal':(cl-ask) if cl is not None and ask is not None else None}
    big=[g for g,v in gaps.items() if v is not None and abs(v)>0.10]
    ost=off.get(norm(r['player'])); os2=oth.get(norm(r['player']))
    if not lad: reasons.append('not on player-prop ladder (spread/game/PRA leg or no quote); fill-time values only')
    if ost in ('OUT','DOUBTFUL'): verdict='DROP'; reasons.append(f'player {ost} on official 12:45 PM PT report')
    elif ost=='QUESTIONABLE': reasons.append('player QUESTIONABLE (official): recheck 1:30/3:45 PM PT reports')
    elif ost is None and os2 and ({'OUT','DOUBTFUL'}&os2): verdict='DROP'; reasons.append(f'not on official yet but ESPN/RotoWire say {sorted(os2)}')
    elif ost is None and os2: reasons.append(f'ESPN/RotoWire {sorted(os2)} (team not on official yet)')
    if big:
        verdict='DROP'; reasons.append('>10-pt model-vs-market gap ('+', '.join(f"{g} {gaps[g]*100:+.0f}" for g in big)+' pts)')
        if r['side']=='no' and r['market'] in LBL:
            s=alt_rung(r)
            if s: verdict='SWAP'; swap=s
    if lad:
        if lad.get('flag_drop_lowalt_yes_miss15'): verdict='DROP'; reasons.append(f"low-alt-YES drop flag (hist miss {lad['hist_miss_rate']:.0%}, n={lad['hist_n']})")
        if lad.get('bid') is not None and ask is not None and ask-lad['bid']>=0.10: verdict='DROP'; reasons.append(f"wide quote ({lad['bid']:.2f}/{ask:.2f})")
    cur=cl if cl is not None else cf
    if cur is not None and cur<0.80 and verdict=='KEEP': verdict='DROP'; reasons.append(f'current cal {cur:.3f} < 0.80 floor')
    if r['team'] in B2B and 'B2B' not in CTX.get(r['team'],''): reasons.append('B2B')
    if r['team'] in CTX: reasons.append(CTX[r['team']])
    pim=(lad or {}).get('p_if_mate_out')
    if (lad or {}).get('has_qdtd_teammate') and pim:
        vals={a:v for a,v in (pim.items() if isinstance(pim,dict) else [('mate',pim)]) if isinstance(v,(int,float))}
        if vals:
            mk,mv=min(vals.items(),key=lambda kv:kv[1]); reasons.append(f'if {mk} sits: p {mv:.2f}')
            if verdict=='KEEP' and ask is not None and mv<ask-0.05: verdict_w=True; reasons.append('WATCH: loses edge if mate out'); r['watch']=True
    if (lad or {}).get('flag_trap_miss_gt15'): reasons.append(f"trap flag hist miss {lad['hist_miss_rate']:.0%} (n={lad['hist_n']})")
    r.update({'leg':legname(r),'ask':ask,'raw':raw,'cal':cl,'cal_fill':cf,'hist_miss':(lad or {}).get('hist_miss_rate'),'hist_n':(lad or {}).get('hist_n'),
      'proj_min':(lad or {}).get('proj_min'),'is_starter':(lad or {}).get('is_starter'),'official':ost,'gaps':gaps,'big_gap':bool(big),'verdict':verdict,'swap_to':swap,'reasons':'; '.join(reasons)})
    out.append(r)
json.dump(out,open(HERE+'/audit_legs_verdicts.json','w'),indent=1)
with open(HERE+'/audit_legs.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=[c for c in out[0] if c!='gaps'],extrasaction='ignore'); w.writeheader(); w.writerows(out)
f2=lambda x:'—' if x is None else f'{x:.2f}'
L=['| Game | Leg | Filled | Ask | Raw | Cal | Hist miss (n) | Verdict | Swap / reasons |','|---|---|---|---|---|---|---|---|---|']
order={'DROP':0,'SWAP':1,'KEEP':2}
for r in sorted(out,key=lambda r:(order[r['verdict']],str(r['game']),str(r['player']),r['leg'])):
    h=f"{r['hist_miss']:.0%} ({r['hist_n']})" if r['hist_miss'] is not None else '—'
    L.append(f"| {r['game']} | {r['leg']} | {r['n_tickets'] or ''} | {f2(r['ask'])} | {f2(r['raw'])} | {f2(r['cal'])} | {h} | **{r['verdict']}** | {((('→ '+r['swap_to']+'; ') if r['swap_to'] else '')+r['reasons']).replace('|','/')} |")
open(HERE+'/appendix_legs.md','w').write('\n'.join(L)+'\n')
C=collections.Counter
print('N',len(out),C(r['verdict'] for r in out)); print('filled',len(filled),C(r['verdict'] for r in out if r['filled']))
print('watch',sum(1 for r in out if r.get('watch')),'big',sum(r['big_gap'] for r in out))
print('drop reasons',C(x.split(' (')[0].split(' on ')[0][:40] for r in out if r['verdict']=='DROP' for x in r['reasons'].split('; ') if any(t in x for t in ('gap','flag (','floor','OUT','DOUBTFUL','wide','ESPN/RotoWire say'))))
for r in sorted(out,key=lambda r:-r['n_tickets']):
    if r['big_gap'] or (r['filled'] and r['verdict']!='KEEP') or r['verdict']=='SWAP' or (r['official'] in ('OUT','DOUBTFUL')):
        print('|',r['verdict'],r['game'],r['leg'],'t',r['n_tickets'],'ask',r['ask'],'raw',r['raw'],'cal',r['cal'],'cf',r['cal_fill'],'h',r['hist_miss'],r['hist_n'],'min',r['proj_min'],'|',r['swap_to'],'|',r['reasons'][:200])
