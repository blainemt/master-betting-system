import json,math
c=json.load(open('cands.json'))
c=[x for x in c if x['player']!='Paul George']
c=[x for x in c if (x.get('status') or 'active').lower() in ('active','','not listed','probable')]
q=lambda x:min(x['ask'],x['p'])
best={};low={}
for x in c:
    pl=x['player']
    if pl not in best or q(x)>q(best[pl]): best[pl]=x
    if pl not in low or x['ask']<low[pl]['ask'] or (x['ask']==low[pl]['ask'] and q(x)>q(low[pl])): low[pl]=x
def dump(t,L):
    json.dump([dict(ticker=x['ticker'],event=x['event'],sport=x['sport'],game=x['game'],start_utc=x['start_utc'],tip_pt=x['tip_pt'],leg=x['leg'],side=x['side'],price=x['ask'],ask_now=x['ask'],p=x['p'],raw_p=x['raw_p'],kind='PROP',player=x['player'],market=x['market'],line=x['line'],blowout_high=x.get('blowout_high'),game_short=x['game_short'],projected_minutes=x.get('projected_minutes')) for x in L],open(f'legs_{t}.json','w'),indent=1,default=str)
for t,d in (('T9',best),('T10',low)):
    L=sorted(d.values(),key=lambda x:x['tip_pt'])
    print(t,len(L),'posted %.1fx model %.3f%%'%(1/math.prod(x['ask'] for x in L),100*math.prod(x['p'] for x in L)))
    for x in L: print('  ',x['game_short'],x['leg'],x['ask'],round(x['p'],3))
    dump(t,L)
