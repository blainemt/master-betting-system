import json,glob,re
from collections import defaultdict,Counter
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
PER=('first-','second-','third-','fourth-','1st','2nd','3rd','period','quarter','half','inning')
def isper(t): t=t.lower(); return any(p in t for p in PER)
rows=[]
for f in sorted(glob.glob('raw_*.json')):
  lg=f[4:-5]
  for e in json.load(open(f)).get('data',[]):
    st=e.get('advertisedStart'); sdt=datetime.fromisoformat(st.replace('Z','+00:00'))
    prices={p['selectionId']:p for p in e.get('prices',[])}
    sb=defaultdict(list)
    for s in e.get('selections',[]):
      p=prices.get(s['id'])
      if p: sb[p['marketId']].append((s,p))
    for m in e.get('markets',[]):
      raw=m.get('resultingType') or ''
      if str(m.get('status','open')).lower()!='open' or m.get('isDisplayed') is False or m.get('isDfsAllowed') is False: continue
      suffix=r'\s*\+\s*'.join(re.escape(x) for x in raw.split('_'))
      bl={}
      for s,p in sb.get(m['id'],[]):
        if s.get('isScratched') or s.get('isDisplayed') is False: continue
        if str(s.get('status','open')).lower() not in ('open','active','available'): continue
        if str(p.get('status','open')).lower() not in ('open','active','available') or not isinstance(p.get('price'), (int,float)) or p['price'] <= 1: continue
        sm=re.match(r'(.+)\s+([\d.]+)\s+(over|under)$',s.get('name') or '',re.I)
        if not sm: continue
        player=re.sub(r'\s+'+suffix+r'$','',sm[1],flags=re.I).strip()
        if '&' in player or re.search(r'\btotal\b',player,re.I): continue
        r=bl.setdefault((player,float(sm[2])),dict(league=lg,game=e['name'],fixture_id=e['id'],start_utc=st,start_pt=sdt.astimezone(PT).strftime('%-I:%M %p PT'),start_ts=sdt.timestamp(),player=player,line=float(sm[2]),raw_type=raw,market_name=m.get('name'),market_id=m['id'],period=isper(raw) or isper(m.get('name') or '')))
        side=sm[3].lower(); r[side+'_price']=p.get('price'); r[side+'_sel']=s['id']; r[side+'_pid']=p.get('id'); r[side+'_upd']=p.get('updated')
      rows+=list(bl.values())
json.dump(rows,open('rows.json','w'))
print(len(rows),Counter(r['league'] for r in rows))
print(Counter((r['league'],r['raw_type'],r['period']) for r in rows).most_common(200))
