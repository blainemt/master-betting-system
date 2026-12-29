import json,math
P=json.load(open('pool.json')); P.sort(key=lambda r:-r['cal'])
s=[];pl=set();g={};pts=set();nonstd=0;sh=0
for r in P:
    early=r['start'].startswith('4:30')
    if r['player'] in pl or g.get(r['event'],0)>=(2 if early else 3): continue
    if r['stat'] in ('points','points_rebounds_assists') and r['team'] in pts: continue
    if r['mult']!=1.0:
        if len(s)<16 and nonstd>=3: continue
        if r['mult']<1 and len(s)<16: sh+=1
        if len(s)<16: nonstd+=1
    s.append(r);pl.add(r['player']);g[r['event']]=g.get(r['event'],0)+1
    if r['stat'] in ('points','points_rebounds_assists'): pts.add(r['team'])
    if len(s)==20: break
m=10000*math.prod(r['mult'] for r in s[:16]); p16=math.prod(r['cal'] for r in s[:16])
d=[1.0]
for r in s[:16]:
    n=[0.0]*(len(d)+1)
    for k,v in enumerate(d): n[k]+=v*(1-r['cal']); n[k+1]+=v*r['cal']
    d=n
json.dump(dict(picks=s,mult=m,p16=p16,p15=d[15],mean=sum(r['cal'] for r in s[:16])/16),open('slip7k.json','w'),indent=1)
print('mult %.0f p16 %.4f%% p15 %.3f%% mean %.1f'%(m,p16*100,d[15]*100,sum(r['cal'] for r in s[:16])/16*100))
for i,r in enumerate(s,1): print(i,r['game'],r['start'],r['player'],r['team'],r['side'],r['line'],r['stat'],'%.1f'%(r['cal']*100),r['price'],r['mult'])
