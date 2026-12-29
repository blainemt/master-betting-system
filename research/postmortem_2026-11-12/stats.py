import json,math
D=json.load(open('legs_graded.json')); L=D['legs']
P=json.load(open('../grok_work/kalshi_oneoff_2026-11-12/placed.json'))
# ESPN-locked as of 6:56 PM PT (overs already exceeded / margin already exceeded in final games)
locked={('T100','NOT: Full Game: Over 232.5 points scored'):0,('T250','NOT: Washington over 110.5 points scored'):0,
        ('T500','NOT: Detroit over 120.5 points scored'):0,('T250','NOT: Full Game: Over 7.5 goals scored|WPG @ DAL'):0}
for l in L:
    if l['date']!='11-12' or l['hit'] is not None: continue
    k=(l['ticket'],l['leg']); k2=(l['ticket'],l['leg']+'|'+l['game'])
    if k in locked: l['hit_locked']=locked[k]
    elif k2 in locked: l['hit_locked']=locked[k2]
n12=[l for l in L if l['date']=='11-12']
s=[l for l in n12 if l['hit'] is not None]; lk=[l for l in n12 if l['hit'] is None and 'hit_locked' in l]
allg=s+lk; h=sum(l['hit'] if l['hit'] is not None else l['hit_locked'] for l in allg)
print('Nov12 settled',len(s),sum(l['hit'] for l in s),'| +locked',len(allg),h,'model',sum(l['p'] for l in allg)/len(allg),'ask',sum(l['ask'] for l in allg)/len(allg))
final={'TOR @ PHI','MTL @ BOS','MIN @ TOR','COL @ OTT','WSH @ NJD','TBL @ CBJ'}
f=[l for l in n12 if l['game'] in final]
print('final-games-only legs',len(f),sum(l['hit'] for l in f),'model',round(sum(l['p'] for l in f)/len(f),3),'ask',round(sum(l['ask'] for l in f)/len(f),3))
for g in sorted(final): 
    gg=[l for l in f if l['game']==g]; print(' ',g,[ (l['ticket'],l['hit']) for l in gg])
# tickets
tk=[]
fx=json.load(open('../grok_work/nov10_ticket_forensics_2026-11-11/results.json'))
nov10=[('A50',.0324,71.95),('A62',.0222,55.04),('B100',.0156,99.48),('T1_100a',.0111,15.38),('T100b',.0093,20.83),('T150',.0119,14.66)]
for n,p,m in nov10: tk.append(('11-10',n,p,None,m))
import glob
for fn in sorted(glob.glob('../../data/real_bets/kalshi_nov11_*receipt_2026-11-11.json')):
    d=json.load(open(fn)); tk.append(('11-11',d['tag'],d['model_joint'],d['market_joint'],d['mult_all_in']))
for t in ['T100','T250','T500']:
    d=P[t]; tk.append(('11-12',t,d['model_joint'],d['market_joint'],d['mult_all_in']))
pm=1;pk=1;E=0;Ek=0;ev=0;evk=0;nk=0
for dt,n,p,q,m in tk:
    pm*=1-p;E+=p; ev+=p*m
    if q is not None: pk*=1-q;Ek+=q;evk+=q*m;nk+=1
    print(dt,n,'model',round(p*100,2),'mkt',None if q is None else round(q*100,2),'mult',m,'EVmodel/$',round(p*m,2),'EVmkt/$',None if q is None else round(q*m,2))
print('N',len(tk),'model E wins',round(E,3),'P0',round(pm,3),'model EV per $ avg',round(ev/len(tk),2))
print('market (n=%d) E wins'%nk,round(Ek,3),'P0',round(pk,3),'mkt EV per $ avg',round(evk/nk,2))
