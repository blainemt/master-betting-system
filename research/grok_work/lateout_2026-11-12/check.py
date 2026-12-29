import json,urllib.request,unicodedata,re,datetime
def norm(s):s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower();return re.sub(r'[^a-z ]','',s).replace(' jr','').replace(' iii','').replace(' ii','').strip()
d=json.load(open('data/predictions/nba_2026-11-12.json'));P=list(d['players'].values())
teams={p['team'] for p in P}
fc={(norm(p['display'])):p for p in P}
inj=json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'))
espn={}
for t in inj.get('injuries',[]):
    for i in t.get('injuries',[]):
        a=i['athlete'];ab=(a.get('team') or {}).get('abbreviation')
        espn[norm(a['displayName'])]=(ab,i.get('status'),a['displayName'],i.get('date'))
out=[]
for n,(ab,st,disp,dt) in espn.items():
    p=fc.get(n)
    if p is None:
        continue
    old=p.get('injury_status') or 'Not listed'
    if (old or '').lower()!=(st or '').lower():
        out.append(dict(player=disp,team=p['team'],forecast=old,espn=st,proj_min=round(p.get('projected_minutes_adjusted') or 0,1)))
for n,p in fc.items():
    if (p.get('injury_status') or 'Not listed')!='Not listed' and n not in espn:
        out.append(dict(player=p['display'],team=p['team'],forecast=p['injury_status'],espn='(not listed=active?)',proj_min=round(p.get('projected_minutes_adjusted') or 0,1)))
res=dict(checked_at=datetime.datetime.now().isoformat(),teams=sorted(teams),changes=sorted(out,key=lambda r:-r['proj_min']))
json.dump(res,open('research/grok_work/lateout_2026-11-12/changes.json','w'),indent=1)
for r in res['changes']:print(r)
