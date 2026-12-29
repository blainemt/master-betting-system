"""Nov 30 sets. NBA only, pregame, 3 clean games (WAS@CHA, OKC@BKN, LAL@HOU). UNCALIBRATED / NOT 90/90.
Excluded games: SAS@MIL, BOS@DAL, DEN@DET (key injury changes after the 6:11 PM PT Nov 29 model file); NO@SAC (NO Murphy/Jones/Missi OUT, SAC Mogbo OUT not in model file).
NFL CAR@TB: v4 research-paper, 30d NFL 80-90 band hit 67.1% vs 84.8% predicted -> excluded. NHL: no modeled leg >=0.80 except PTS NO; Goals/Assists unmodeled.
Dropped players: Anthony Davis, Walker Kessler (Day-To-Day in today's diagnostic feed), Quentin Grimes (finger splint; 16-pt model-ask gap)."""
import json,math
from collections import Counter
C=[c for c in json.load(open('pool.json')) if c['sport']=='NBA']
BAN={'Anthony Davis','Walker Kessler','Quentin Grimes'}
C=[c for c in C if c['player'] not in BAN and c['model_p']-c['ask']<=0.12]
def best(th,slack):
    b={}
    for c in C:
        if c['model_p']<th or c['ask']>c['model_p']+slack: continue
        k=(c['player'],c['ser'])
        if k not in b or c['model_p']>b[k]['model_p']: b[k]=c
    return sorted(b.values(),key=lambda c:(-c['model_p'],c['ask']))
def summ(L):
    mp=math.prod(c['model_p'] for c in L); ap=math.prod(c['ask'] for c in L)
    return dict(n=len(L),games=dict(Counter(c['game'] for c in L)),model_1inN=round(1/mp,1),posted=round(1/ap,1),exp_miss=round(sum(1-c['model_p'] for c in L),2),need_pct_for_EV1=round((1/mp)/(1/ap),3))
A=best(0.90,0.01); X=[c for c in best(0.90,0.05) if c not in A]
print('A pool',len(A),'extra90 (ask>model)',[(c['player'],c['ser'],c['ask'],c['model_p']) for c in X])
S={}
S['A10']=A[:10]; S['A12']=A[:12]; S['A14']=A[:14]; S['A14x']=A[:14]+X[:2]
Bp=best(0.80,0.03)
S['BIG40']=Bp[:40]; S['BIG42']=Bp[:42]; S['BIG44']=Bp[:44]; S['BIG46']=Bp[:46]
for k,L in S.items(): print(k,summ(L))
json.dump({k:[c['t'] for c in L] for k,L in S.items()},open('sets.json','w'),indent=1)
print('BIG46 weakest',[(c['player'],c['ser'][5:],c['line'],c['ask'],c['model_p']) for c in Bp[38:46]])
