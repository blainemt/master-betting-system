"""Nov 29 ~3 PM PT Blaine: two $1 tickets (500x, 250x), today games still live or unstarted. Pregame NBA only. UNCALIBRATED / NOT 90/90."""
import json,re,glob
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
M=json.load(open('mkts.json')); V=json.load(open('/workspace/master-betting/data/predictions/nba_2026-11-29.json'))['players']
E=json.load(open('espn_nba_inj.json'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
REP={}
for ln in open('rep.txt'):
    for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
        last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
VN={norm(v['display']):v for v in V.values()}
EXIST=set()
for f in glob.glob('/workspace/master-betting/data/real_bets/*nov29*'):
    EXIST|=set(re.findall(r'KX[A-Z0-9]+-26NOV29[A-Z0-9\-\.]+',open(f).read()))
for ln in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
    if 'JWY7KIOGN' in ln or 'HAK3LIMOW' in ln or '26NOV29' in ln: EXIST|=set(re.findall(r'KX[A-Z0-9]+-26NOV29[A-Z0-9\-\.]+',ln))
TIP={'ATLNYK':'3:00 PM','DENTOR':'3:00 PM','NOPPOR':'3:00 PM','ORLDET':'3:00 PM','LACGSW':'5:30 PM','MINSAC':'6:00 PM'}
MK={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes'}
REPT='NBA official injury report 5:45 PM ET (2:45 PM PT) Nov 29'; ESPNT='ESPN NBA injuries fetched '+datetime.now(PT).strftime('%I:%M %p PT')
BAN={'zion williamson','rudy gobert','gui santos'}
C=[]
for m in M:
    if m['status']!='active': continue
    ser=m['event_ticker'].split('-')[0]; g=m['event_ticker'].split('-')[1][7:]
    if g not in TIP or ser not in MK: continue
    ya=float(m['yes_ask_dollars']); yb=float(m['yes_bid_dollars'])
    name=m['title'].split(':')[0].strip(); k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
    if norm(name) in BAN: continue
    v=VN.get(norm(name)); rs=REP.get(norm(name),'not listed'); es=EI.get(norm(name),'not listed')
    if v is None or MK[ser] not in v['markets']: continue
    pmf=v['markets'][MK[ser]].get('pmf')
    if not pmf: continue
    mp=sum(pmf[k:])
    if not(rs in('not listed','Available') and es in('not listed','Active') and v.get('injury_status') in ('Not listed','Available',None)): continue
    if not(0.50<=ya<=0.99) or ya>mp+0.08: continue
    C.append(dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,game=g,tip=f'Sun Nov 29 {TIP[g]} PT (ESPN)',player=name,side='yes',line=f'{k}+',k=k,ask=ya,bid=yb,model_p=round(mp,3),exist=m['ticker'] in EXIST,
        injury=f'{REPT}: {rs}; {ESPNT}: {es}; model file: {v.get("injury_status")}'))
json.dump(C,open('pool.json','w'),indent=0)
from collections import Counter
print(len(C),'exist',sum(c['exist'] for c in C),'report names',len(REP),'zion',REP.get('zion williamson'),'gobert',REP.get('rudy gobert'),'robw',REP.get('robert williams'))
for th in (0.75,0.8,0.9): print(th,Counter(c['game'] for c in C if c['model_p']>=th and not c['exist']))
