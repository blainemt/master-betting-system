import random,math
exec(open('build.py').read().split("s=[]\nfor r in P")[0])
def dist(ps):
    d=[1.0]
    for p in ps:
        n=[0.0]*(len(d)+1)
        for k,v in enumerate(d): n[k]+=v*(1-p); n[k+1]+=v*p
        d=n
    return d
LAD={10:.3,11:.7,12:2.1,13:5.6,14:14,15:175,16:7000}
def ev(s):
    d=dist([r['p'] for r in s]); return sum(d[k]*LAD.get(k,0) for k in range(17))*math.prod(r['mult'] for r in s)
Q=[r for r in P if r['mult']<=1.0]
random.seed(2); best=None
for it in range(60):
    s=[]
    for r in sorted(Q,key=lambda r:-(r['p']*r['mult']**.5)*random.uniform(.9,1.1)):
        if valid(s+[r]): s.append(r)
        if len(s)==16: break
    for _ in range(1500):
        i=random.randrange(16); t=s[:i]+[random.choice(Q)]+s[i+1:]
        if valid(t) and ev(t)>ev(s): s=t
    if not best or ev(s)>ev(best): best=s
d=dist([r['p'] for r in best]);M=math.prod(r['mult'] for r in best)
print('EVmax: EV/$ %.3f M %.3f pay16 %.0f p16 %.5f p15 %.4f p14 %.4f p12 %.3f'%(ev(best),M,7000*M,d[16],d[15]+d[16],sum(d[14:]),sum(d[12:])))
for r in sorted(best,key=lambda r:r['start']): print(r['start'].strftime('%-I:%M'),r['game'],r['player'],r['team'],r['side'],r['line'],r['stat'],'%.1f'%(r['p']*100),r['mult'],r['price'])
