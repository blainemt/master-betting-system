"""Exploratory retro (secondary slice pre-registered for Nov 11): CLV in |x|>=0.10 rows. Signed move s = sign(x)*delta.
Tradability bar (stated before running): mean s must exceed half the frozen spread (over_ask+under_ask-1)/2, i.e. crossing cost to the mid."""
import json,random
exec(open('run.py').read().split("out={};allp=[]")[0])
res={}
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];T={g:tip(g) for g in {r['g'] for r in R}}
    nd=(datetime.fromisoformat(d)+timedelta(days=1)).strftime('%Y-%m-%d');Q={}
    for eid,mk,sel,line,price,fa,pl in c.execute("select event_id,market,selection,line,price,fetched_at,player from quotes where book='Kalshi' and league='nba' and market like 'PROP:%' and pregame=1 and fetched_at>=? and fetched_at<?",(d+'T12',nd+'T08')):
        if eid not in T or datetime.fromisoformat(fa)>T[eid]-timedelta(minutes=5):continue
        Q.setdefault((eid,mk,norm(pl or ''),line,fa[:16]),{})[sel]=price
    close={}
    for (eid,mk,pl,line,ts),s in Q.items():
        o,u=s.get('over'),s.get('under')
        if o and u and 0<o<1 and 0<u<1:
            k=(eid,mk,pl,line)
            if k not in close or ts>close[k][0]:close[k]=(ts,o/(o+u))
    for r in R:
        k=(r['g'],r['market'],norm(r['player']),r['line'])
        if k in close and close[k][0]>r['quote_at'][:16]:
            x=r['p']-r['m'];res.setdefault('all',[]).append((r['g'],x,close[k][1]-r['m'],(r['over_ask']+r['under_ask']-1)/2))
A=res['all'];out={}
for name,X in [('all',A),('gap>=0.10',[a for a in A if abs(a[1])>=0.10]),('gap>=0.15',[a for a in A if abs(a[1])>=0.15])]:
    s=[(1 if x>0 else -1)*dl for _,x,dl,_ in X];hs=[h for *_,h in X]
    G={};[G.setdefault(g,[]).append((1 if x>0 else -1)*dl) for g,x,dl,_ in X];gs=list(G);random.seed(7);bs=[]
    for _ in range(2000):
        ss=[random.choice(gs) for _ in gs];v=[y for g in ss for y in G[g]];bs.append(sum(v)/len(v))
    bs.sort()
    out[name]=dict(n=len(X),games=len(gs),mean_signed_move=round(sum(s)/len(s),4),ci=[round(bs[50],4),round(bs[1949],4)],frac_toward=round(sum(v>0 for v in s)/len(s),3),
      mean_half_spread=round(sum(hs)/len(hs),4),tradable=sum(s)/len(s)>sum(hs)/len(hs))
json.dump(out,open('largegap_result.json','w'),indent=1);print(json.dumps(out,indent=1))
