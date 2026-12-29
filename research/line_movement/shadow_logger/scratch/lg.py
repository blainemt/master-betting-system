import json,urllib.request
def g(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
P='https://guest.api.arcadia.pinnacle.com/0.1'
for l in g(P+'/sports/4/leagues'):
    if 'NCAA' in l['name'] or 'NBA' in l['name']: print(l['id'],l['name'],l.get('matchupCount'))
m=json.load(open('scratch/pin_nhl_m.json'))
sp=[x for x in m if x['type']=='special' and x.get('parentId')]
for x in sp[:6]: print(x['special'] if 'special' in x else '', json.dumps({k:x[k] for k in x if k in('special','units','participants')})[:300])
