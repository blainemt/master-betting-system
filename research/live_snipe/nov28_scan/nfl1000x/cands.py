import json,re,bisect
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
M=json.load(open('mkts.json')); V=json.load(open('/workspace/master-betting/data/predictions/nfl_2026-11-29_v4.json'))
inj=json.load(open('espn_injuries_nfl.json'))
I={}
for t in inj['data'].get('injuries',[]):
    for x in t.get('injuries',[]):
        I[x['athlete']['displayName'].lower()]=(x.get('status'),(x.get('shortComment') or '')[:90],t.get('displayName'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' ii','')).strip()
VP={norm(k):v for k,v in V['players'].items()}
INJ={norm(k):v for k,v in I.items()}
mk={'KXNFLRECYDS':'player_reception_yds','KXNFLRSHYDS':'player_rush_yds','KXNFLPASSYDS':'player_pass_yds'}
def pge(q,line):  # P(X>=line) from 99 quantiles
    n=sum(1 for v in q if v>=line); return n/len(q)
out=[]
for ser,ms in M.items():
    for m in ms:
        if m['status']!='active': continue
        name=m['title'].split(':')[0].strip(); g=m['event_ticker'].split('-')[1][7:]
        ya=float(m['yes_ask_dollars']); na=float(m['no_ask_dollars'])
        st=datetime.fromisoformat(m['occurrence_datetime'].replace('Z','+00:00')).astimezone(PT)
        line=m.get('floor_strike'); mp=None
        pl=VP.get(norm(name))
        if ser in mk and pl and mk[ser] in pl['markets'] and line is not None:
            mp=pge(pl['markets'][mk[ser]]['quantiles'],line)
        ij=INJ.get(norm(name))
        out.append(dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,game=g,start=st.strftime('%a %-I:%M %p PT'),player=name,line=m['yes_sub_title'].split(':')[-1].strip(),
            yes_ask=ya,no_ask=na,yes_bid=float(m['yes_bid_dollars']),model_yes=mp,inj=ij[0] if ij else 'not listed',injc=ij[1] if ij else '',vol=m.get('volume_fp') or m.get('volume'),oi=m.get('open_interest_fp')))
json.dump(out,open('cands.json','w'),indent=0)
print(len(out)); 
from collections import Counter; print(Counter(o['inj'] for o in out))
print(sorted(set(o['start'] for o in out)))
print([k for k in V['players']][:3], 'mapped model', sum(1 for o in out if o['model_yes'] is not None))
