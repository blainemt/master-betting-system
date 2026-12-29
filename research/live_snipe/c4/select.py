# C4 (Oct 29 ~6:05 PM PT, Blaine [pt353u]): one more $1.50 Kalshi combo that "will hit", bigger if possible.
# Remaining pregame games only (7:00 PM PT: MEMPOR, BUFANA, OTTLA, VANSJ). Every leg Model % >= 80% (85%+ first, descending).
# Pool = C1-style alt props/game lines (select_alt.py) + NHL no-goal NO legs (select_goal.py, book P(no goal), >=1 book quoted today,
# <=4/game, <=2/team). NBA floors NB-cross-checked (>= 80%). No same player twice. Drop NHL Over-total YES legs in games with no-goal legs.
import sys,json,math,subprocess
ROOT='/workspace/master-betting'; D=ROOT+'/research/live_snipe/c4'
exec(open(ROOT+'/research/live_snipe/c3/select.py').read().split('drop=[]')[0].split("A=json.load")[0].split('subprocess.run')[0])
subprocess.run(['python3',D+'/select_alt.py','1e12'],check=True,capture_output=True)
subprocess.run(['python3',D+'/select_goal.py','.80','4','1'],check=True,capture_output=True)
A=json.load(open('/tmp/c4_legs_alt.json')); G=json.load(open('/tmp/c4_legs_goal.json'))
for r in G: r.update(kind='prop',fam='goal:'+r['ticker'],honest=r['cal'])
src=open(ROOT+'/research/live_snipe/c3/select.py').read()
exec(src[src.index('c=sqlite3.connect'):src.index('drop=[]')])
drop=[]
for r in A:
    if r['kind']=='prop' and r['league']=='nba' and r.get('stat') in R:
        bm=book_main(r['player'],r['stat'])
        if bm:
            r['nb']=nb_floor(int(r['k']),bm[0],bm[1],R[r['stat']])
            if r['nb']<.80: drop.append((r['player'],r['desc'],round(r['nb'],3)))
A=[r for r in A if r.get('nb',1)>=.80]; print('NB dropped',drop)
gg={r['game'] for r in G}
A=[r for r in A if not (r['league']=='nhl' and 'TOTAL' in r.get('series','') and r['side']=='yes' and r['game'] in gg)]
pool=sorted([r for r in A+G if r['model']>=.80],key=lambda r:-r['model'])
L=[];seen=set()
for r in pool:
    pl=r.get('player')
    if pl and pl in seen: continue
    if pl: seen.add(pl)
    L.append(r)
p=math.prod(r['ask'] for r in L)
print('legs',len(L),'prod',f'{p:.3e}','raw',round(1/p,1),'min model',round(min(r['model'] for r in L),3),'joint model',f"{math.prod(r['model'] for r in L):.3f}")
from collections import Counter; print(Counter(r['game'] for r in L))
for r in L: print(r['league'],r['game'],r['side'],r['desc'][:42],'ask',r['ask'],'M',round(r['model'],3),'NB',round(r.get('nb',0),3) or '')
json.dump(L,open(D+'/legs_C4.json','w'),default=str)
