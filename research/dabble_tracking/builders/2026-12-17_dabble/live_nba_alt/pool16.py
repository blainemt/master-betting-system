import json, re, unicodedata, math, collections
from datetime import datetime
from zoneinfo import ZoneInfo
import sys
sys.path.insert(0, '/workspace/master-betting/research/dabble_tracking/board')
import slip_estimator as se
PT = ZoneInfo('America/Los_Angeles')
def norm(s):
    s = ''.join(ch for ch in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(ch))
    s = re.sub(r"[.'’]", "", s.lower()); s = re.sub(r"-", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s); return ' '.join(s.split())

# parse raw fresh board -> rows
rows=[]
for e in json.load(open('live_nba_alt/raw_nba.json'))['data']:
    st=e.get('advertisedStart')
    if not st.startswith('2026-12-18T0'): continue
    sdt=datetime.fromisoformat(st.replace('Z','+00:00'))
    prices={p['selectionId']:p for p in e.get('prices',[])}
    sb=collections.defaultdict(list)
    for s in e.get('selections',[]):
        p=prices.get(s['id'])
        if p: sb[p['marketId']].append((s,p))
    for m in e.get('markets',[]):
        raw=m.get('resultingType') or ''
        if str(m.get('status','open')).lower()!='open' or m.get('isDisplayed') is False or m.get('isDfsAllowed') is False: continue
        if any(k in (raw+' '+(m.get('name') or '')).lower() for k in ('first-','second-','third-','fourth-','1st','2nd','3rd','quarter','half')): continue
        suffix=r'\s*\+\s*'.join(re.escape(w) for w in raw.split('_'))
        bl={}
        for s,p in sb.get(m['id'],[]):
            if s.get('isScratched') or s.get('isDisplayed') is False: continue
            if str(s.get('status','open')).lower() not in ('open','active','available'): continue
            if str(p.get('status','open')).lower() not in ('open','active','available') or not isinstance(p.get('price'),(int,float)) or p['price']<=1: continue
            sm=re.match(r'(.+)\s+([\d.]+)\s+(over|under)$', s.get('name') or '', re.I)
            if not sm: continue
            pl=re.sub(r'\s+'+suffix+r'$','',sm[1],flags=re.I).strip()
            if '&' in pl: continue
            ln=float(sm[2])
            r=bl.setdefault((pl,ln),dict(game=e['name'],fixture_id=e['id'],start_utc=st,start_pt=sdt.astimezone(PT).strftime('%-I:%M %p PT'),start_ts=sdt.timestamp(),player=pl,line=ln,raw_type=raw))
            r[sm[3].lower()+'_price']=p['price']
        rows+=list(bl.values())
json.dump(rows,open('live_nba_alt/nba_rows.json','w'))

# injuries
txt=open('live_nba_alt/nba_inj_0500.txt').read()
pdf={}; in_1217=False
for ln in txt.splitlines():
    if '12/17/2026' in ln: in_1217=True
    elif '12/18/2026' in ln: in_1217=False
    if not in_1217: continue
    m=re.search(r'([A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*,\s*[A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*)\s+(Out|Doubtful|Questionable|Probable)\b',ln)
    if m:
        rn=m.group(1).strip()
        for tw in ('Mavericks','76ers','Blazers','Pacers','Hawks','Nuggets'):
            if tw in rn: rn=rn.split(tw,1)[1].strip()
        parts=[p.strip() for p in rn.split(',',1)]
        if len(parts)==2: pdf[norm(f"{parts[1]} {parts[0]}")]=m.group(2)
INJ={}
for t in json.load(open('live_nba_alt/inj_nba.json')).get('injuries',[]):
    for i in t.get('injuries',[]):
        nm=norm((i.get('athlete') or {}).get('displayName')); st=i.get('status')
        if nm and st and st!='Active': INJ[nm]=st
RT={};RB={}
for a in json.load(open('live_nba_alt/rosters.json'))['nba']:
    nm=norm(a['name']); RT[nm]=a['team']
    if a.get('status')!='Active' or any(st!='Active' for st,_ in a.get('inj',[])): RB[nm]=(a.get('status'),a.get('inj'))

P={norm(k):v for k,v in json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-17.json'))['players'].items()}
players=collections.defaultdict(dict)
for r in rows: players[r['player']][r['raw_type']]=r
print("distinct NBA players on tonight's board:", len(players))
ok=[];bad=[]
for pl in sorted(players):
    nm=norm(pl); reasons=[]
    if nm in pdf: reasons.append('PDF '+pdf[nm])
    if nm in INJ: reasons.append('ESPN '+INJ[nm])
    if nm in RB: reasons.append('roster '+str(RB[nm]))
    po=P.get(nm)
    if not po: reasons.append('no model')
    else:
        if po.get('injury_effective_status') not in ('Not listed','Available',None): reasons.append('model inj '+str(po.get('injury_effective_status')))
        if po.get('cold_start'): reasons.append('cold_start')
    team=po.get('team') if po else RT.get(nm)
    if RT.get(nm) and team and RT[nm]!=team: reasons.append(f"team mismatch {RT[nm]} vs {team}")
    mains={k:(v['line'],v.get('over_price')) for k,v in players[pl].items() if k in ('points','rebounds','assists','three-made')}
    (bad if reasons else ok).append((pl,team,mains,reasons))
print("\nHEALTHY:",len(ok))
for x in ok: print("  ",x[0],x[1],x[2])
print("\nEXCLUDED:",len(bad))
for x in bad: print("  ",x[0],x[1],x[3])
