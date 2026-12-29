import csv,collections,json
T={x['ticket_id']:x for x in csv.DictReader(open('tickets.csv'))}
L=list(csv.DictReader(open('ticket_legs.csv')))
CUT='2026-12-08T15:42'
late={t for t,x in T.items() if x['placed'][:16]>CUT}
print('post-cut tickets',[(t,T[t]['placed'][:16],T[t]['n_legs'],T[t]['won'],T[t]['n_hit'],T[t]['n_miss'],T[t]['live_ingame']) for t in late])
def fl(x):
    try: return float(x)
    except: return None
# per-slate leg ticket count over ALL tickets that day (placed Dec 8) and over post-cut tickets only
day8={t for t,x in T.items() if x['placed'][:10]=='2026-12-08'}
cnt_all=collections.Counter(); cnt_late=collections.Counter()
for r in L:
    if r['ticket_id'] in day8: cnt_all[r['leg']]+=1
    if r['ticket_id'] in late: cnt_late[r['leg']]+=1
print('Dec8-placed tickets',len(day8))
for name,grp in (('post-cut',late),('pre-cut Dec8',day8-late)):
    legs=[r for r in L if r['ticket_id'] in grp]
    priced=[r for r in legs if fl(r['price']) is not None and fl(r['cal_p']) is not None]
    beats=[r for r in priced if fl(r['cal_p'])>fl(r['price'])]
    print(name,'tickets',len(grp),'legs',len(legs),'priced',len(priced),'cal>ask',len(beats),'cal<=ask',len(priced)-len(beats),
      'hit rate',round(sum(int(r['hit']) for r in legs)/len(legs),3) if legs else None,
      'mean cal',round(sum(fl(r['cal_p']) for r in priced)/len(priced),3) if priced else None,'mean ask',round(sum(fl(r['price']) for r in priced)/len(priced),3) if priced else None)
    # hit rate beats vs not
    for lab,s in (('cal>ask',beats),('cal<=ask',[r for r in priced if fl(r['cal_p'])<=fl(r['price'])])):
        if s: print('   ',lab,'n',len(s),'hit',round(sum(int(r['hit']) for r in s)/len(s),3),'mean cal',round(sum(fl(r['cal_p']) for r in s)/len(s),3),'mean ask',round(sum(fl(r['price']) for r in s)/len(s),3))
    # tickets per leg within this group
    c=collections.Counter(r['leg'] for r in legs)
    print('   distinct legs',len(c),'max tickets/leg',max(c.values()) if c else 0,'legs with >3 tickets',sum(v>3 for v in c.values()),'legs >3 among Dec8-all',sum(cnt_all[k]>3 for k in c))
print('Dec8-all distinct legs',len(cnt_all),'max',max(cnt_all.values()),'legs>3',sum(v>3 for v in cnt_all.values()), 'dist',collections.Counter(cnt_all.values()).most_common(10))
# by ticket
for t in sorted(late):
    legs=[r for r in L if r['ticket_id']==t]
    pr=[r for r in legs if fl(r['price']) is not None and fl(r['cal_p']) is not None]
    miss=[r['leg'] for r in legs if r['hit']=='0']
    print(t,T[t]['placed'][11:16],'legs',len(legs),'priced',len(pr),'cal>ask',sum(fl(r['cal_p'])>fl(r['price']) for r in pr),'max tix/leg(late)',max(cnt_late[r['leg']] for r in legs),'max tix/leg(day8)',max(cnt_all[r['leg']] for r in legs),'miss',len(miss),miss[:6])
