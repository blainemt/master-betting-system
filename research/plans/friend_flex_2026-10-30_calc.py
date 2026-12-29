import sys,sqlite3,collections,math,json
sys.path.insert(0,'.'); sys.path.insert(0,'scripts')
from models.v2 import runtime
from engine import cal_blend
import numpy as np
D='2026-10-30'
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True); c.row_factory=sqlite3.Row
import best20
tab=best20.cohort_table(best20.history(c))
def imp(a): return 100/(a+100) if a>0 else -a/(-a+100)
def book(player,stat):
    rows=c.execute("select book,selection,line,price,fetched_at from quotes where player like ? and fetched_at>'2026-10-30T15' and market=? and book not in ('Kalshi','Dabble','Underdog','PrizePicks')",('%'+player+'%','PROP:player_'+stat)).fetchall()
    L={}
    for r in rows:
        k=(r['book'],r['line'],r['selection'])
        if k not in L or r['fetched_at']>L[k][1]: L[k]=(r['price'],r['fetched_at'])
    by=collections.defaultdict(list)
    for (b,l,s),(p,f) in L.items():
        if s=='over' and (b,l,'under') in L:
            o,u=imp(p),imp(L[(b,l,'under')][0]); by[l].append((b,o/(o+u)))
    return by
def pmf(name,mk):
    pl=runtime.players('nba',D)
    for k,v in pl.items():
        if name.lower() in v['display'].lower(): return np.array(v['markets'][mk]['pmf']),v['display']
def over_from_pmf(p,line):
    k=math.floor(line)+1; return float(1-p[:k].sum())
legs=[('Dybantsa','points',15.5,[12.5,13.5,14.5,15.5,16.5,17.5]),
('Maxey','points',24.5,[19.5,20.5,21.5,22.5,23.5,24.5,25.5]),
('Flagg','points',24.5,[19.5,20.5,21.5,22.5,23.5,24.5,25.5]),
('VanVleet','assists',6.5,[3.5,4.5,5.5,6.5]),
('Durant','points',24.5,[19.5,20.5,21.5,22.5,23.5,24.5,25.5]),
('Lendeborg','points_rebounds',27.5,[22.5,23.5,24.5,25.5,26.5,27.5,28.5])]
out=[]
for n,st,posted,lines in legs:
    if st=='points_rebounds':
        a,disp=pmf(n,'player_points'); b,_=pmf(n,'player_rebounds'); p=np.convolve(a,b)
    else:
        p,disp=pmf(n,'player_'+st)
    mu=float((np.arange(len(p))*p).sum())
    by=book(n,st)
    # consensus at each line: mean of books; Bovada ladder fills alt lines; anchor shift from main line
    print(f'== {disp} {st} model mean {mu:.1f}; posted {posted}')
    for L in lines:
        po=over_from_pmf(p,L)
        bs=by.get(L,[])
        nv=sum(x for _,x in bs)/len(bs) if bs else None
        res=[]
        for side,pm,mn in (('over',po,nv),('under',1-po,None if nv is None else 1-nv)):
            cal=cal_blend.cal_prob(pm,mn,side,'nba')
            h,info=best20.honest(tab,'nba',st,side,'Dabble',pm,cal)
            res.append((side,pm,mn,cal,h,info.get('cohort'),info.get('n'),info.get('hit')))
        o,u=res
        print(f"  {L:5}: book_over={'—' if nv is None else f'{nv:.2f}'}({len(bs)}bk)  MORE model {o[1]:.2f} cal {o[3]:.2f} honest {o[4]:.2f} [{o[6]},{o[7]}] | LESS model {u[1]:.2f} cal {u[3]:.2f} honest {u[4]:.2f} [{u[6]},{u[7]}]")
        out.append(dict(player=disp,stat=st,line=L,book_over=nv,more=o[1:5],less=u[1:5]))
json.dump(out,open('/tmp/friend_calc.json','w'))
