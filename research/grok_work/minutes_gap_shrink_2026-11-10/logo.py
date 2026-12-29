import gzip,json,math
exec(open('run.py').read().split("print('n'")[0])
def stats(sub):
    d=[ll(r['p'],r['y'])-ll(r['m'],r['y']) for r in sub]
    return sum(d)/len(d)
games=sorted({r['g'] for r in rows})
out={}
for g in games:
    s=[r for r in rows if r['g']==g];hi=[r for r in s if abs(r['gap'])>=3];lo=[r for r in s if abs(r['gap'])<3]
    # rule: defer to market when |gap|>=3
    inc=sum(ll(r['p'],r['y']) for r in s)/len(s);rule=sum(ll(r['m'] if abs(r['gap'])>=3 else r['p'],r['y']) for r in s)/len(s)
    out[g]=dict(n=len(s),n_hi=len(hi),diff=(stats(hi)-stats(lo)) if hi and lo else None,rule_minus_inc=rule-inc)
for g,v in out.items():print(g,v)
d=[v['diff'] for v in out.values() if v['diff'] is not None];w=[v['rule_minus_inc'] for v in out.values()]
print('diff>0 games',sum(x>0 for x in d),'/',len(d),'rule better games',sum(x<0 for x in w),'/',len(w))
for g in games:
    s=[r for r in rows if r['g']!=g];print('drop',g,round(stats([r for r in s if abs(r['gap'])>=3])-stats([r for r in s if abs(r['gap'])<3]),4))
allinc=sum(ll(r['p'],r['y']) for r in rows)/len(rows);allrule=sum(ll(r['m'] if abs(r['gap'])>=3 else r['p'],r['y']) for r in rows)/len(rows);allm=sum(ll(r['m'],r['y']) for r in rows)/len(rows)
print('pooled LL inc',round(allinc,4),'rule',round(allrule,4),'market',round(allm,4))
json.dump(dict(per_game=out,pooled=dict(inc=allinc,rule=allrule,market=allm)),open('logo.json','w'),indent=1)
