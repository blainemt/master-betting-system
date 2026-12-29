"""Nov 14 (copy of Nov 13 script, dates only) grade: H_role (prereg overnight 2026-11-14), H-CEIL (PREREG_NEXT, k=ln(hit)/ln(ask), seed 4), gap>=8 panel check. No refits; paper only."""
import sys,json,math,random
DP='/workspace/master-betting/research/grok_work/daily_panel'
src=open(f'{DP}/grade_day.py').read().split("out={'date'")[0];sys.argv=['x','2026-11-14',f'{DP}/panel_2026-11-14_frozen.jsonl.gz'];ns={};exec(src,ns)
rows=ns['rows'];boot=ns['boot']
legs=[]
for r in rows:
    for side,ps,ms,ys,a in (('over',r['p'],r['m'],r['y'],r['over_ask']),('under',1-r['p'],1-r['m'],1-r['y'],r['under_ask'])):
        if a is None:continue
        legs.append(dict(g=r['g'],side=side,p=ps,m=ms,y=ys,a=a,pmin=r.get('projected_minutes') or 0))
def summ(X):
    n=len(X);return dict(n=n,hit=round(sum(x['y'] for x in X)/n,3),ask=round(sum(x['a'] for x in X)/n,3),model=round(sum(x['p'] for x in X)/n,3)) if n else dict(n=0)
def bootdiff(A,B,f,seed):
    gs=sorted({x['g'] for x in A+B});GA={};GB={}
    [GA.setdefault(x['g'],[]).append(x) for x in A];[GB.setdefault(x['g'],[]).append(x) for x in B]
    random.seed(seed);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];a=[x for g in s for x in GA.get(g,[])];b=[x for g in s for x in GB.get(g,[])]
        if a and b:
            try:bs.append(f(a)-f(b))
            except (ValueError,ZeroDivisionError):pass
    bs.sort();m=len(bs);return round(f(A)-f(B),4),[round(bs[int(.025*m)],4),round(bs[int(.975*m)-1],4)]
out={}
sel=[x for x in legs if x['p']>=0.75 and x['m']>=0.75 and x['p']-x['m']<0.08]
role=[x for x in sel if x['pmin']<24];st=[x for x in sel if x['pmin']>=24]
hm=lambda X:sum(x['y']-x['a'] for x in X)/len(X)
out['H_role_nov14']=dict(selected=summ(sel),role=summ(role),starter=summ(st),role_hit_minus_ask=boot(role,lambda x:x['y']-x['a']),
  starter_hit_minus_ask=boot(st,lambda x:x['y']-x['a']),role_minus_starter=bootdiff(role,st,hm,32),note='pooled Nov13-16 needs >=150 role legs; single-day only here')
k=lambda X:math.log(sum(x['y'] for x in X)/len(X))/math.log(sum(x['a'] for x in X)/len(X))
base=[x for x in legs if x['p']>=0.70 and x['a']>=0.70]
hi=[x for x in base if min(x['p'],x['a'])>=0.85];mid=[x for x in base if 0.70<=min(x['p'],x['a'])<0.85]
out['H_CEIL']=dict(hi=summ(hi),mid=summ(mid),k_hi=round(k(hi),3),k_mid=round(k(mid),3),k_hi_minus_mid=bootdiff(hi,mid,k,4))
out['H_CEIL']['confirm']=bool(out['H_CEIL']['k_hi_minus_mid'][1][0]>0)
g75=[x for x in legs if x['p']>=0.75 and x['m']>=0.75]
gap=[x for x in g75 if x['p']-x['a']>=0.08];ng=[x for x in g75 if x['p']-x['a']<0.08]
out['GAP8']=dict(gap=summ(gap),nogap=summ(ng),gap_hit_minus_model=boot(gap,lambda x:x['y']-x['p']) if gap else None,
  gap_hit_minus_ask=boot(gap,lambda x:x['y']-x['a']) if gap else None,nogap_hit_minus_ask=boot(ng,lambda x:x['y']-x['a']))
json.dump(out,open(f'{DP}/grade_2026-11-14/extra_tests.json','w'),indent=1);print(json.dumps(out,indent=1))
