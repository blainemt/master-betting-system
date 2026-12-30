import json,glob,collections,re,os
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
for sp in ['nba','nhl']:
 f=sorted(glob.glob(D+f'details/summary_{sp}_*.json'))[0]
 s=json.load(open(f))
 print(sp,'summary keys',list(s.keys()))
 r=json.load(open(sorted(glob.glob(D+f'details/roster_{sp}_*.json'))[0]))
 print('roster keys',list(r.keys()))
 a=r['athletes'][0]
 if 'items' in a:a=a['items'][0]
 print('athlete keys',list(a.keys()))
 print({k:a.get(k) for k in ['displayName','status','injuries','position']})
 for e in json.load(open(D+'espn_'+sp+'.json'))['events']:
  ss=json.load(open(D+f'details/summary_{sp}_{e["id"]}.json'))
  print('===',sp,e['date'],e['shortName'])
  for c in e['competitions'][0]['competitors']:
   t=c['team']
   inj=json.load(open(D+'inj_'+sp+'.json'))
   items=[]
   for it in inj['injuries']:
    if it.get('displayName')==t['displayName'] or str(it.get('id'))==str(t['id']):
     items=it['injuries']
   ros=json.load(open(D+f'details/roster_{sp}_{t["id"]}.json'))
   ath=[]
   for a in ros.get('athletes',[]):
    ath += a.get('items',[a]) if 'items' in a else [a]
   stats={}
   for a in ath:
    st=a.get('statistics') or {}
    vals={}
    for cat in (st.get('splits') or {}).get('categories',[]) if isinstance(st,dict) else []:
     for z in cat.get('stats',[]):
      if z.get('abbreviation') in ['PTS','MIN','GP'] or z.get('name') in ['avgPoints','avgMinutes','goals','assists','points','gamesPlayed']:
       vals[z.get('abbreviation') or z.get('name')]=z.get('displayValue')
    stats[a.get('displayName')]=vals
   lines=[]
   for i in items:
    n=(i.get('athlete') or {}).get('displayName')
    lines.append(f"{n} [{i.get('status')}; {str(i.get('date'))[:10]}; {stats.get(n,{})}] " + (i.get('shortComment') or '')[:180])
   extra=[]
   for a in ath:
    for i in a.get('injuries') or []:
     if not any((x.get('athlete') or {}).get('displayName')==a.get('displayName') for x in items):
      extra.append(a.get('displayName','')+' roster:'+str(i.get('status')))
   print(t['abbreviation'],'; '.join(lines+extra))
 print('news',sp)
 for n in json.load(open(D+'news_'+sp+'.json')).get('articles',[])[:25]:
  print(n.get('published'),n.get('headline'),'|',(n.get('description') or '')[:180])
