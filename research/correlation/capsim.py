import csv,collections,json,math
T={x['ticket_id']:x for x in csv.DictReader(open('tickets.csv'))}
L=list(csv.DictReader(open('ticket_legs.csv')))
tl=collections.defaultdict(set); P={}
for x in L:
    tl[x['ticket_id']].add(x['leg'])
    for k in('cal_p','model_p','price'):
        try:
            v=float(x[k])
            if v: P[x['leg']]=v; break
        except: pass
days=collections.defaultdict(list)
for t in tl: days[T[t]['placed'][:10]].append(t)
def neff(ts):
    S=0.0
    for a in ts:
        for b in ts: S+=len(tl[a]&tl[b])/min(len(tl[a]),len(tl[b]))
    return len(ts)**2/S if ts else 0
def capf(rule):
    def c(leg):
        p=P.get(leg,0.75)
        if rule=='flat3': return 3
        if rule=='flat4': return 4
        if rule=='tiered': return 3 if p<0.85 else (5 if p<0.95 else 8)
    return c
print('rule day N kept n_eff_kept n_eff_actual max_tickets_per_leg_kept')
out=[]
for rule in ('flat3','flat4','tiered'):
    c=capf(rule)
    for d,ts in sorted(days.items()):
        ts=sorted(ts,key=lambda t:T[t]['placed']); used=collections.Counter(); kept=[]
        for t in ts:
            if all(used[l]<c(l) for l in tl[t]): kept.append(t); used.update(tl[t])
        r=dict(rule=rule,day=d,N=len(ts),kept=len(kept),n_eff_kept=round(neff(kept),1),n_eff_actual=round(neff(ts),1),max_per_leg_kept=max(used.values()) if used else 0)
        out.append(r); print(r)
json.dump(out,open('cap_sim_rules.json','w'),indent=1)
for t in ('PBa','QAa','RDa','RHa'):
    for tid,x in T.items():
        if x['tag']==t and x['placed'][:10]=='2026-12-03': print(t,'legs',x['n_legs'],'posted_mult',x['posted_mult'],'stake',x['stake'],'cal_joint',x['cal_joint'])
