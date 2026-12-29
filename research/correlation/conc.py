import csv,collections,itertools,math,json
T={x['ticket_id']:x for x in csv.DictReader(open('tickets.csv'))}
L=list(csv.DictReader(open('ticket_legs.csv')))
tl=collections.defaultdict(set); hit={}
for x in L:
    tl[x['ticket_id']].add(x['leg'])
    if x['hit']!='': hit[x['leg']]=int(x['hit'])
day=lambda t:T[t]['placed'][:10]
days=collections.defaultdict(list)
for t in tl: days[day(t)].append(t)
def neff(ts):
    n=len(ts); S=0.0
    for a in ts:
        for b in ts:
            S+=len(tl[a]&tl[b])/min(len(tl[a]),len(tl[b]))
    return n*n/S
rows=[]
print('day | tickets | distinct legs | mean legs/ticket | slots | max tickets/leg | n_eff | miss legs w>=2 tickets | max tickets killed by one miss')
for d,ts in sorted(days.items()):
    cnt=collections.Counter(l for t in ts for l in tl[t])
    miss=[(l,c) for l,c in cnt.items() if hit.get(l)==0]
    mx=max(cnt.values())
    sole=0
    for t in ts:
        ms=[l for l in tl[t] if hit.get(l)==0]
        if len(ms)==1: sole+=1
    r=dict(day=d,tickets=len(ts),distinct_legs=len(cnt),mean_legs=round(sum(len(tl[t]) for t in ts)/len(ts),1),slots=sum(cnt.values()),max_tickets_per_leg=mx,n_eff=round(neff(ts),2),
           missed_legs_in_2plus=sum(1 for l,c in miss if c>=2),max_killed_by_one_miss=max([c for l,c in miss],default=0),tickets_dead_with_exactly_one_miss=sole)
    rows.append(r); print(r)
json.dump(rows,open('concentration_by_day.json','w'),indent=1)
# Dec 3 deep dive
SIX=['EDMCMCDAVID97-3:no','NSHROREILLY90-2:no','PORSCISSOKO91-5:yes','CHIPWILLIAMS44-2:yes','CHIIOKORO35-2:yes','UTAKGEORGE3-4:yes']
def isSix(l): return any(l.endswith(s) for s in SIX)
d3=[t for t in days['2026-12-03']]
withsix=[t for t in d3 if any(isSix(l) for l in tl[t])]
dead=[t for t in d3 if T[t]['settled']=='True']
print('Dec3 tickets',len(d3),'settled',len(dead),'with>=1 of six',len(withsix),'with>=2',sum(1 for t in d3 if sum(isSix(l) for l in tl[t])>=2),'with>=4',sum(1 for t in d3 if sum(isSix(l) for l in tl[t])>=4))
print('six-leg count per ticket distribution',collections.Counter(sum(isSix(l) for l in tl[t]) for t in d3))
# tickets with a miss other than the six
oth=[t for t in dead if any(hit.get(l)==0 and not isSix(l) for l in tl[t])]
print('settled Dec3 tickets with a miss outside the six:',len(oth),'of',len(dead))
surv=[t for t in dead if not any(hit.get(l)==0 and not isSix(l) for l in tl[t])]
print('tickets whose ONLY graded misses were the six:',len(surv),[ (T[t]['tag'],len(tl[t]),sum(1 for l in tl[t] if hit.get(l) is None)) for t in surv])
cnt3=collections.Counter(l for t in d3 for l in tl[t])
print('Dec3 legs in >=6 tickets:',sum(1 for c in cnt3.values() if c>=6),'of',len(cnt3),'; misses among them:',[ (l,c) for l,c in cnt3.items() if c>=6 and hit.get(l)==0])
import statistics
re=[(l,c) for l,c in cnt3.items() if c>=6]
print('reused legs >=6 tickets: hits',sum(hit.get(l,0) for l,c in re if l in hit),'of',sum(1 for l,c in re if l in hit))
# greedy cap simulation (tickets in placement order)
print('cap | day | tickets kept of N | n_eff kept | slots dropped?')
res=[]
for cap in (2,3,4,6,8):
    for d,ts in sorted(days.items()):
        ts=sorted(ts,key=lambda t:T[t]['placed']); used=collections.Counter(); kept=[]
        for t in ts:
            if all(used[l]<cap for l in tl[t]): kept.append(t); used.update(tl[t])
        res.append(dict(cap=cap,day=d,N=len(ts),kept=len(kept),n_eff=round(neff(kept),1) if kept else 0))
for r in res:
    if r['day'] in('2026-12-02','2026-12-03','2026-12-04'): print(r)
json.dump(res,open('cap_sim.json','w'),indent=1)
