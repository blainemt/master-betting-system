# Oct 30 ~3:05 PM PT DRAFT ONLY: 3rd DK YES-only $5 slip (Blaine [pt448u]). No players / total games from Bet 1/Bet 2. Places nothing.
import sys,json,math
sys.argv=['yesonly.py','0.04']
_s=open('yesonly.py').read(); exec(_s[:_s.rfind('R={}')])
Y=json.load(open('yesonly_tol0.04.json'))['R']; B=[Y['b1_K4'],Y['b2_50_80_K4_banb1K4']]
ban={l['player'] for b in B for l in b['legs']} 
usedtot={l['game'] for b in B for l in b['legs'] if 'total' in l['player']}
C3={g:[c for c in v if c['player'] not in ban and not (c.get('stat')=='total' and g in usedtot)] for g,v in C2.items()}
C3={g:v for g,v in C3.items() if v}
print('cands',sum(map(len,C3.values())),'used totals',usedtot)
R={}
for lo,hi in [(150,300),(100,150)]:
  for K in (1,2,4,8):
    R[f'b3_{lo}_{hi}_K{K}']=summ(f'b3_{lo}_{hi}_K{K}',solve(C3,lo,hi,K))
json.dump(dict(R=R),open('bet3.json','w'),indent=1)
for k,o in R.items():
    if not o: continue
    print(k,round(o['mult'],1),round(o['joint_model']*100,2),o['overlap_placed'])
    for l in o['legs']: print('  ',l['start_pt'],l['game'],l['player'],l['leg'],l['model'],l['price'])
