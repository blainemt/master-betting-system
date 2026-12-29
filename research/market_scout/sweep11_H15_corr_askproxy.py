
import json,urllib.request,time,random,math,collections,re
L={}
for line in open('research/bankroll_scaling/safe_leg_requote_log.jsonl'):
    try: d=json.loads(line)
    except: continue
    for g in d.get('legs') or []:
        if not isinstance(g,dict): continue
        t,s,a,b=g.get('ticker'),g.get('side'),g.get('ask'),g.get('bid')
        if not t or s not in ('yes','no') or not isinstance(a,(int,float)): continue
        if not isinstance(b,(int,float)) or b<=0: b=a-0.02
        k=(t,s)
        if k in L: continue
        p=(a+b)/2
        if not (0.01<p<0.99): continue
        ev=t.rsplit('-',1)[0]
        game=str(g.get('game') or ev.split('-',1)[1])
        pk=json.dumps(g.get('pkey')) if g.get('pkey') else t.rsplit('-',1)[0]
        date=re.search(r'-(\d\d[A-Z]{3}\d\d)',t); date=date.group(1) if date else '?'
        L[k]=dict(t=t,s=s,p=p,game=game,pk=pk,date=date)
ts=sorted({k[0] for k in L}); R={}
for i in range(0,len(ts),100):
    url='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(ts[i:i+100])
    for a in range(3):
        try: dd=json.load(urllib.request.urlopen(url,timeout=40)); break
        except Exception: time.sleep(2); dd={'markets':[]}
    for m in dd.get('markets',[]): R[m['ticker']]=m.get('result')
legs=[];cnt=collections.Counter()
for k,v in L.items():
    r=R.get(v['t']); cnt[r]+=1
    if r in ('yes','no'):
        v['y']=1 if r==v['s'] else 0; v['r']=(v['y']-v['p'])/math.sqrt(v['p']*(1-v['p'])); legs.append(v)
print('unique legs',len(L),'results',dict(cnt))
print('calib: n',len(legs),'sum y',sum(x['y'] for x in legs),'sum p',round(sum(x['p'] for x in legs),1))
games=collections.defaultdict(list)
for x in legs: games[(x['date'],x['game'])].append(x)
dates=sorted({g[0] for g in games}, key=lambda s: time.strptime(s,'%y%b%d'))
print('games',len(games),'dates',len(dates))
def stats(gkeys):
    same=[0,0]; cross=[0,0]; sp=collections.defaultdict(lambda:[0,0]); samep=[0,0]
    bydate=collections.defaultdict(list)
    for gk in gkeys: bydate[gk[0]].append(gk)
    for d,gl in bydate.items():
        # same game
        S=[]
        for gk in gl:
            xs=games[gk]; s=0; n=0
            for i in range(len(xs)):
                for j in range(i+1,len(xs)):
                    a,b=xs[i],xs[j]
                    if a['t']==b['t']: continue
                    pr=a['r']*b['r']
                    if a['pk']==b['pk']: samep[0]+=pr; samep[1]+=1; continue
                    same[0]+=pr; same[1]+=1
                    c='NN' if a['s']==b['s']=='no' else ('YY' if a['s']==b['s']=='yes' else 'mix')
                    sp[c][0]+=pr; sp[c][1]+=1
            S.append((sum(x['r'] for x in xs), sum(x['r']**2 for x in xs), len(xs)))
        # cross game within date: (sum r)^2 - sum r^2 over all, minus within-game
        tot=sum(a for a,_,_ in S); tot2=sum(b for _,b,_ in S); N=sum(n for _,_,n in S)
        within=sum((a*a-b)/2 for a,b,_ in S); allp=(tot*tot-tot2)/2
        np_all=N*(N-1)/2; np_within=sum(n*(n-1)/2 for _,_,n in S)
        cross[0]+=allp-within; cross[1]+=np_all-np_within
    m=lambda z: z[0]/z[1] if z[1] else float('nan')
    return m(same),m(cross),same[1],cross[1],{k:(round(m(v),4),v[1]) for k,v in sp.items()},(round(m(samep),4),samep[1])
gk=list(games)
s,c,ns,nc,sp,spl=stats(gk)
print('PRIMARY same',round(s,4),'n_pairs',ns,'cross',round(c,4),'n_pairs',nc,'delta',round(s-c,4))
print('by side',sp,'same-player pairs (excluded)',spl)
random.seed(20261215); B=[]
for _ in range(2000):
    smp=[random.choice(gk) for _ in gk]
    # relabel duplicates so they count as distinct games on same date
    cnt2=collections.Counter(); keys=[]
    for k in smp:
        cnt2[k]+=1; nk=(k[0],k[1]+'#'+str(cnt2[k])); games[nk]=games[k]; keys.append(nk)
    a,b,*_=stats(keys); B.append(a-b)
    for nk in keys: del games[nk]
B=[x for x in B if x==x]; B.sort()
print('CI95',round(B[int(.025*len(B))],4),round(B[int(.975*len(B))-1],4),'reps',len(B))
h=max(1,len(dates)//2)
for nm,ds in (('H1',dates[:h]),('H2',dates[h:])):
    s,c,ns,nc,*_=stats([g for g in gk if g[0] in ds]); print(nm,ds[0],ds[-1],'delta',round(s-c,4),'same pairs',ns,'games',sum(1 for g in gk if g[0] in ds))

