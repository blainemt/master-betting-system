import sys,csv,json,math,re,collections
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'; H='/workspace/master-betting/research/live_snipe/dec16_nba90_max/'
NOW=datetime.now(PT)
R=list(csv.DictReader(open('/workspace/master-betting/research/slate_planner/2026-12-16_leg_pool_1500.csv')))
import subprocess
_sb=json.loads(subprocess.run(['curl','-s','https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261216'],capture_output=True,text=True).stdout)
OKG={'26DEC16UTACHI','26DEC16MIAMEM','26DEC16NYKNOP','26DEC16SACOKC','26DEC16MILHOU','26DEC16LALMIN'}
print([(e['shortName'],e['status']['type']['name']) for e in _sb['events'] if e['date']>='2026-12-17T01'])
assert all(e['status']['type']['name']=='STATUS_SCHEDULED' for e in _sb['events'] if e['date']>='2026-12-17T01')
C=[]
for r in R:
    t,sd=r['leg_id'].split('|')
    if r['sport']!='NBA' or r['cal_status']!='family_table_shrink': continue
    try: pc=float(r['model_p_cal']); p=float(r['model_p']); line=float(r['line'])
    except: continue
    if pc<0.80: continue
    if 'not listed' not in r['injury_status'].split(';')[0]: continue
    hh,mm=re.match(r'(\d+):(\d+)',r['tip_pt']).groups(); tip=NOW.replace(hour=int(hh)%12+12,minute=int(mm),second=0,microsecond=0)
    if r['game'] not in OKG: continue
    C.append(dict(t=t,ev='-'.join(t.split('-')[:2]),side=sd,player=r['player'],team=r['team'],game=r['game'],tip=tip.isoformat(),lg='nba',sport='nba',stat_type=r['market'],line=line,k=int(line+0.5),model_p=p,p_cal=pc,cal_status='family_table_shrink',inj=r['injury_status'],tier=r['tier'],ser=t.split('-')[0]))
import urllib.request,unicodedata
def _n(x): x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower(); return ' '.join(w for w in re.sub(r'[^a-z ]',' ',x).split() if w not in ('jr','sr','ii','iii','iv'))
INJ=set()
d=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
for t in d.get('injuries',[]):
    for i in t.get('injuries',[]): INJ.add(_n(i['athlete']['displayName']))
INJ|={_n(x) for x in ('Jerami Grant','Cedric Coward','Scotty Pippen Jr.','De\'Anthony Melton')}
C=[c for c in C if _n(c['player']) not in INJ]
EVS=sorted({c['ev'] for c in C}); M={}
def fe(ev):
    s,j=kq.req('GET',P+'/markets?event_ticker=%s&limit=200'%ev); return j.get('markets') or []
with ThreadPoolExecutor(8) as ex:
    for ms in ex.map(fe,EVS):
        for m in ms: M[m['ticker']]=m
qts=datetime.now(timezone.utc).isoformat(); G=[]
for c in C:
    m=M.get(c['t'])
    if not m or m.get('status') not in ('active','open'): continue
    a=float(m.get(c['side']+'_ask_dollars') or 0); b=float(m.get(c['side']+'_bid_dollars') or 0)
    if not (0.90<=a<1.0) or a-b>0.20: continue
    c.update(ask=a,bid=b,mid=round((a+b)/2,4),spread=round(a-b,3),quote_ts=qts,sub='%s: %d+'%(c['player'],c['k']),market=c['ser'],no_line_equality_risk=0.0,model_below_ask=c['p_cal']<a,alt_cal_p=a,cal_source='family_table_shrink')
    G.append(c)
G=[c for c in G if c['side']=='no']
json.dump(G,open(H+'pool_G.json','w'),indent=1)
print('cands',len(C),'live in band',len(G),collections.Counter(c['stat_type'] for c in G))
def pick(pool,target,threes_only):
    pool=[c for c in pool if (c['stat_type']=='threes')==threes_only or not threes_only]
    pool=sorted(pool,key=lambda c:(c['ask'],-c['p_cal']))
    sel=[];used=set();m=1
    for c in pool:
        key=c['player'] if threes_only else (c['player'],c['stat_type'])
        if key in used: continue
        sel.append(c); used.add(key); m/=c['ask']
        if m>=target: return sel,m,True
    return sel,m,False
T={}
for name,tgt,th in (('D16_NBA90_MAX',259,False),):
    s,m,ok=pick(G,tgt,th); T[name]=dict(kind='ladder',target=tgt,stake=5.0,ok=ok,posted=m,n=len(s),legs=s,model_floor=min(c['p_cal'] for c in s) if s else None,family_joint=math.prod(c['p_cal'] for c in s),games=len({c['game'] for c in s}))
    print(name,'ok',ok,'n',len(s),'posted %.1f'%m,'games',T[name]['games'],'pj %.5f'%T[name]['family_joint'],'below_ask',sum(c['model_below_ask'] for c in s))
json.dump(dict(built_pt=datetime.now(PT).isoformat(),tickets=T),open(H+'tickets.json','w'),indent=1)
for name in T:
    json.dump(dict(built_pt=datetime.now(PT).isoformat(),legs=[dict(c,cal_use=c['p_cal']) for c in T[name]['legs']]),open('/workspace/master-betting/research/preflight/staged_%s.json'%name,'w'),indent=1)
