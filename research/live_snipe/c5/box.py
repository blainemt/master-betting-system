# C5: ESPN live box scores (free, read-only)
import json,urllib.request
IDS={'MEMPOR':('basketball/nba','401909895'),'BUFANA':('hockey/nhl','401892608'),'OTTLA':('hockey/nhl','401892609'),'VANSJ':('hockey/nhl','401892610')}
out={}
for g,(lg,i) in IDS.items():
    j=json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/{lg}/summary?event={i}'))
    st=j['header']['competitions'][0]['status']; comp=j['header']['competitions'][0]['competitors']
    P=[]
    for tm in j['boxscore'].get('players',[]):
        ab=tm['team']['abbreviation']
        for sg in tm['statistics']:
            keys=sg.get('keys') or sg.get('names') or sg.get('labels')
            for a in sg['athletes']:
                P.append(dict(team=ab,name=a['athlete']['displayName'],pos=a['athlete'].get('position',{}).get('abbreviation'),group=sg.get('name') or sg.get('type'),starter=a.get('starter'),active=a.get('active',True),didNotPlay=a.get('didNotPlay'),reason=a.get('reason'),ejected=a.get('ejected'),stats=dict(zip(keys,a.get('stats',[])))))
    out[g]=dict(period=st.get('period'),clock=st.get('displayClock'),state=st['type']['state'],score={c['team']['abbreviation']:c.get('score') for c in comp},players=P)
    print(g,out[g]['period'],out[g]['clock'],out[g]['score'],len(P))
json.dump(out,open('/tmp/c5_box.json','w'))
