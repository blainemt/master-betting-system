import json,math,collections,itertools,random
H='/workspace/master-betting/research/live_snipe/dec16_reg/'
K=json.load(open(H+'usable.json'))
# one rung per player: keep best ratio
best={}
for l in K:
    if l['player'] not in best or l['ratio']>best[l['player']]['ratio']: best[l['player']]=l
C=sorted(best.values(),key=lambda l:-l['ratio'])
def scoring_no(l): return l['side']=='no' and l['stat_type'] in ('points','threes')
def valid(sel):
    gsc=collections.Counter(l['game'] for l in sel if scoring_no(l))
    return max(gsc.values() or [0])<=3
def stats(sel):
    post=math.prod(1/l['ask'] for l in sel); ev=math.prod(l['ratio'] for l in sel); return post,ev
# search: randomized greedy with restarts; objective: number of disjoint tickets with posted in [8,20] and EV_posted*0.93>=1.05
FILL=float(__import__('os').environ.get('FILL','0.90'))
def build_one(pool,rng,target,noise):
    order=sorted(pool,key=lambda l:-(math.log(l['ratio'])/max(1e-6,-math.log(l['ask']))+rng.gauss(0,noise)))
    sel=[]
    for l in order:
        if math.prod(1/x['ask'] for x in sel)>=target: break
        if valid(sel+[l]): sel.append(l)
    # trim: try removing legs that hurt EV if posted stays >=8
    improved=True
    while improved:
        improved=False
        for l in list(sel):
            t=sel[:]; t.remove(l); p,e=stats(t)
            if p>=8 and e>stats(sel)[1]: sel=t; improved=True
    # add if posted<8
    return sel
bestsol=None
rng=random.Random(1)
for it in range(4000):
    pool=list(C); tickets=[]
    for k in range(6):
        sel=build_one(pool,rng,rng.choice([8,9,10,11,12,14]),rng.choice([0,0.01,0.02,0.05,0.1]))
        p,e=stats(sel)
        if 8<=p<=20 and e*FILL>=1.05:
            tickets.append(sel); ids={id(x) for x in sel}; pool=[x for x in pool if id(x) not in ids]
        else:
            # try other targets
            got=False
            for tg in (8,10,12,15,18):
                sel=build_one(pool,rng,tg,0.0); p,e=stats(sel)
                if 8<=p<=20 and e*FILL>=1.05:
                    tickets.append(sel); ids={id(x) for x in sel}; pool=[x for x in pool if id(x) not in ids]; got=True; break
            if not got: break
    score=(len(tickets), sum(stats(t)[1] for t in tickets))
    if bestsol is None or score>bestsol[0]: bestsol=(score,tickets)
print('best',bestsol[0])
T={}
for i,sel in enumerate(bestsol[1]):
    p,e=stats(sel); name='R%d'%(i+2)
    T[name]=dict(kind='regular',target=12,stake=2.50,ok=True,posted=p,n=len(sel),legs=sel,family_joint=math.prod(l['p_cal'] for l in sel),ev_at_posted=e,model_floor=min(l['p_cal'] for l in sel),games=len({l['game'] for l in sel}))
    print(name,len(sel),'posted %.2f'%p,'EV@posted %.3f'%e,'EV@90%% %.3f'%(e*0.9),'games',T[name]['games'])
    for l in sel: print('   ',l['t'],l['side'],l['ask'],l['p_cal'],round(l['ratio'],3),l['player'],l['tip'][11:16])
json.dump(dict(tickets=T),open(H+'tickets_fill%s.json'%FILL,'w'),indent=0,default=str)
