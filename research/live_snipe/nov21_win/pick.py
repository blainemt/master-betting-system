import json,math
c=json.load(open('cands.json'))
c=[x for x in c if x['player']!='Paul George']
def q(x): return min(x['ask'],x['p'])
# best leg per player
best={}
for x in c:
    if x['player'] not in best or q(x)>q(best[x['player']]): best[x['player']]=x
alt={}  # second leg per player (different market)
for x in c:
    b=best[x['player']]
    if x is b: continue
    if x['player'] not in alt or q(x)>q(alt[x['player']]): alt[x['player']]=x
pool=sorted(best.values(),key=lambda x:-q(x))
def build(cands,target):
    out,post=[],1.0
    for x in cands:
        if post>=target: break
        out.append(x); post/=x['ask']
    return out,post
def show(t,L,post):
    pj=math.prod(x['p'] for x in L)
    print(t,len(L),'legs posted %.1fx mkt %.1f%% model %.1f%%'%(post,100/post,100*pj),sorted({x['game_short'] for x in L}))
    for x in L: print('   ',x['game_short'],x['leg'],x['ask'],round(x['p'],3))
T6,p6=build(pool,8.0)
used={x['player'] for x in T6}
rest=[x for x in pool if x['player'] not in used]
# T7: alternate legs for T6 players where decent + rest, ~13x
alts=sorted([alt[pl] for pl in used if pl in alt and q(alt[pl])>=0.84],key=lambda x:-q(x))
T7,p7=build(sorted(rest+alts,key=lambda x:-q(x)),13.0)
T8,p8=build(sorted(rest,key=lambda x:-q(x))+pool,20.0)
# dedupe T8 players
seen=set();T8b=[];post=1
for x in sorted(rest,key=lambda x:-q(x))+pool:
    if x['player'] in seen: continue
    if post>=20: break
    T8b.append(x);seen.add(x['player']);post/=x['ask']
for t,L,p in (('T6',T6,p6),('T7',T7,p7),('T8',T8b,post)): show(t,L,p)
def dump(t,L):
    json.dump([dict(ticker=x['ticker'],event=x['event'],sport=x['sport'],game=x['game'],start_utc=x['start_utc'],tip_pt=x['tip_pt'],leg=x['leg'],side=x['side'],price=x['ask'],ask_now=x['ask'],p=x['p'],raw_p=x['raw_p'],kind='PROP',player=x['player'],market=x['market'],line=x['line'],blowout_high=x.get('blowout_high'),game_short=x['game_short'],projected_minutes=x.get('projected_minutes')) for x in L],open(f'legs_{t}.json','w'),indent=1,default=str)
dump('T6',T6);dump('T7',T7);dump('T8',T8b)
print('---- v2')
def nested(target,swap=()):
    L,post,seen=[],1.0,set()
    for x in pool:
        if post>=target: break
        y=alt[x['player']] if x['player'] in swap and x['player'] in alt else x
        L.append(y);post/=y['ask']
    return L,post
T7,p7=nested(13.0,swap={'Keegan Murray','Domantas Sabonis'})
T8,p8=nested(20.0,swap={'Zach LaVine','Darius Acuff Jr.'})
show('T7',T7,p7);show('T8',T8,p8)
dump('T7',T7);dump('T8',T8)
print('---- v3')
print('all-pool posted', round(1/math.prod(x['ask'] for x in pool),1), len(pool))
T7,p7=nested(18.0,swap={'Keegan Murray','Domantas Sabonis'})
T8,p8=nested(32.0,swap={'Zach LaVine','Darius Acuff Jr.'})
show('T7',T7,p7);show('T8',T8,p8)
dump('T7',T7);dump('T8',T8)
print('---- v4 T7b')
byp={x['player']:x for x in pool}
names=['Dmitry Orlov','Keegan Murray','Kaapo Kakko','Michael Misa','Blake Coleman','Mackie Samoskevich','Filip Hronek','Chandler Stephenson','Bobby McMann','Vince Dunn','Zach LaVine','Berkly Catton','Darius Acuff Jr.','Domantas Sabonis','Matt Boldy','Brock Boeser','Brock Faber']
L=[byp[n] for n in names]
L=[alt[x['player']] if x['player'] in ('Keegan Murray','Domantas Sabonis') else x for x in L]
show('T7',L,1/math.prod(x['ask'] for x in L)); dump('T7',L)
print('---- v5 T8b')
names8=names+['Jordan Eberle','Mason Marchment','Brandon Montour','Matty Beniers']
L=[byp[n] for n in names8]
L=[alt[x['player']] if x['player'] in ('Zach LaVine','Darius Acuff Jr.') else x for x in L]
show('T8',L,1/math.prod(x['ask'] for x in L)); dump('T8',L)
print('---- v6 T8c')
names8=names+['Jordan Eberle','Mason Marchment']
L=[byp[n] for n in names8]
show('T8',L,1/math.prod(x['ask'] for x in L)); dump('T8',L)
