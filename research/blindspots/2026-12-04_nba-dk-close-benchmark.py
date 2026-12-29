
import sqlite3,math,json
c=sqlite3.connect('file:/workspace/master-betting/data/game_lines.db?mode=ro',uri=True,timeout=5)
rows=c.execute("select g.event_key,g.home_price,g.away_price,g.notes,g.fetched_at,r.home_score,r.away_score from game_lines g join game_results r using(event_key) where g.sport='NBA' and g.market='moneyline' and g.home_price is not null and g.away_price is not null and r.home_score is not null").fetchall()
def imp(a): return 100/(a+100) if a>0 else -a/(-a+100)
best={}
for ek,hp,ap,notes,fa,hs,as_ in rows:
  try: f=json.loads(notes).get('espn_field')
  except: f=None
  pri=1 if f=='close' else 0
  cur=best.get(ek)
  if cur is None or (pri,fa)>(cur[0],cur[1]): best[ek]=(pri,fa,hp,ap,hs,as_)
ll=br=0;n=0;nc=0;bins={}
for ek,(pri,fa,hp,ap,hs,as_) in best.items():
  if hs==as_: continue
  ph=imp(hp)/(imp(hp)+imp(ap)); y=1 if hs>as_ else 0
  ll+=-(y*math.log(ph)+(1-y)*math.log(1-ph)); br+=(ph-y)**2; n+=1; nc+=pri
  for p,yy in ((ph,y),(1-ph,1-y)):
    b=int(p*10)
    if b in(7,8): s=bins.setdefault(b,[0,0,0]); s[0]+=1; s[1]+=p; s[2]+=yy
print('games',n,'with espn close field',nc,'LL',round(ll/n,5),'Brier',round(br/n,5))
for b,s in sorted(bins.items()): print(f'{b/10:.1f}-{(b+1)/10:.1f}: n {s[0]} mean p {s[1]/s[0]:.4f} hit {s[2]/s[0]:.4f}')
