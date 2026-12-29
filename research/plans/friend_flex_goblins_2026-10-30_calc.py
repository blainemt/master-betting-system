import sys,sqlite3,collections,math,json
sys.path.insert(0,'.'); sys.path.insert(0,'scripts')
from models.v2 import runtime
from engine import cal_blend, line_shift as ls
import numpy as np, best20
D='2026-10-30'
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True); c.row_factory=sqlite3.Row
tab=best20.cohort_table(best20.history(c))
def pmf(name,mk):
    for k,v in runtime.players('nba',D).items():
        if name.lower() in v['display'].lower(): return np.array(v['markets'][mk]['pmf']),v['display']
# main-line book consensus (no-vig over) from earlier pull
anchors={'Dybantsa':('points',14.5,0.538,8,{9.5:.81}),'Maxey':('points',23.5,0.505,8,{14.5:.885,19.5:.71}),
'Flagg':('points',23.5,0.49,8,{14.5:.865,19.5:.69}),'VanVleet':('assists',5.5,0.51,12,{3.5:.82,1.5:.905}),
'Durant':('points',23.5,0.488,8,{14.5:.88,19.5:.69}),'Lendeborg':('points_rebounds',26.5,0.52,10,{})}
ladders={'Dybantsa':[8.5,9.5,10.5,11.5,12.5,13.5],'Maxey':[14.5,15.5,16.5,17.5,18.5,19.5,20.5,21.5],'Flagg':[14.5,15.5,16.5,17.5,18.5,19.5,20.5,21.5],
'VanVleet':[2.5,3.5,4.5],'Durant':[14.5,15.5,16.5,17.5,18.5,19.5,20.5,21.5],'Lendeborg':[17.5,18.5,19.5,20.5,21.5,22.5,23.5,24.5]}
out=[]
for n,(st,ml,nv,size,kal) in anchors.items():
    if st=='points_rebounds':
        a,disp=pmf(n,'player_points'); b,_=pmf(n,'player_rebounds'); p=np.convolve(a,b)
    else: p,disp=pmf(n,'player_'+st)
    bm=ls.implied_mean(ml,nv,size)
    print(f'== {disp} {st}: model mean {np.arange(len(p))@p:.1f} | book-implied mean {bm:.1f} (main {ml} @ {nv:.2f})')
    for L in ladders[n]:
        pm=float(1-p[:math.floor(L)+1].sum())
        mk=kal.get(L, ls.probabilities(L,bm,size)['over'])
        cal=cal_blend.cal_prob(pm,mk,'over','nba')
        h,info=best20.honest(tab,'nba',st,'over','Dabble',pm,cal)
        chk=f" kalshi_mid {kal[L]:.2f}" if L in kal else ''
        print(f"  More {L:5}: model {pm:.2f} book {mk:.2f}{chk} -> cal {cal:.2f} hist {h:.2f} [{info.get('cohort')} n={info.get('n')} hit={info.get('hit')}]")
        out.append(dict(player=disp,stat=st,line=L,model=pm,book=mk,cal=cal,hist=h,cohort=info))
    for L,k in kal.items():
        if L not in ladders[n]: print(f'  check {L}: book-NB {ls.probabilities(L,bm,size)["over"]:.2f} vs kalshi mid {k:.2f}')
json.dump(out,open('/tmp/gob2.json','w'),default=str)
