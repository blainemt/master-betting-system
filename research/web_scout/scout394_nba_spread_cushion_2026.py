
import json,glob,math,numpy as np
rows=[]
for f in glob.glob('/workspace/master-betting/data/raw/nba_v2/summary/*.json'):
    try: d=json.load(open(f))
    except Exception: continue
    comp=d.get('header',{}).get('competitions',[{}])[0]
    if not comp.get('status',{}).get('type',{}).get('completed'): continue
    cs={c['homeAway']:c for c in comp.get('competitors',[])}
    pc=(d.get('pickcenter') or [{}])[0]
    if pc.get('spread') is None or 'home' not in cs: continue
    date=comp.get('date','')[:10]
    per=comp.get('status',{}).get('period') or 4
    hm=float(cs['home']['score'])-float(cs['away']['score'])
    sp=float(pc['spread'])  # home spread (negative = home favored)
    rows.append((hm+sp, sp, per>4, date))
print('n',len(rows),'dates',min(r[3] for r in rows),max(r[3] for r in rows))
res=np.array([r[0] for r in rows]); sp=np.array([r[1] for r in rows]); ot=np.array([r[2] for r in rows])
# favorite perspective: fav margin minus abs spread
fres=np.where(sp<0,res,-res)  # home fav: res = hm+sp ; away fav: -(hm+sp)
asp=np.abs(sp)
m=asp>0
fres,asp2,ot2=fres[m],asp[m],ot[m]
sd=fres.std()
print('fav resid (margin - |spread|) mean %+.2f median %+.1f sd %.2f skew %.2f n %d'%(fres.mean(),np.median(fres),sd,((fres-fres.mean())**3).mean()/sd**3,len(fres)))
print('fav cover rate %.3f (push excluded)'%np.mean(fres[fres!=0]>0))
def nc(x,s): return 0.5*(1+math.erf(x/s/2**0.5))
for c in [10.5,12.5,14.5]:
    print('cushion %.1f: fav covers (|spr|-c) %.3f | dog covers (+|spr|+c) %.3f | normal %.3f'%(c,np.mean(fres>-c),np.mean(fres<c),nc(c,sd)))
for lab,mm in [('|spr|<=4.5',asp2<=4.5),('5-8.5',(asp2>4.5)&(asp2<9)),('>=9',asp2>=9)]:
    f=fres[mm]; s=f.std()
    print(lab,'n',mm.sum(),'mean %+.2f sd %.2f fav cover %.3f | fav(-c=14.5) %.3f dog(+14.5) %.3f normal(own sd) %.3f'%(f.mean(),s,np.mean(f[f!=0]>0),np.mean(f>-14.5),np.mean(f<14.5),nc(14.5,s)))
# compare totals sd for ratio
