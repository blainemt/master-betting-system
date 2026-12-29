import sys,csv,json,math,re,collections,subprocess,urllib.request,unicodedata
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'; H='/workspace/master-betting/research/live_snipe/dec16_nbanhl90/'
NOW=datetime.now(PT)
R=list(csv.DictReader(open('/workspace/master-betting/research/slate_planner/2026-12-16_leg_pool_1500.csv')))
def sb(sp): return json.loads(subprocess.run(['curl','-s','https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=20261216'%sp],capture_output=True,text=True).stdout)
AB={'UTAH':'UTA','NY':'NYK','NO':'NOP','SA':'SAS','GS':'GSW','WSH':'WAS','LA':'LAK','SJ':'SJS','TB':'TBL','NJ':'NJD'}
OKG=set(); GAMES=[]
for sp,lg in (('basketball/nba','NBA'),('hockey/nhl','NHL')):
    for e in sb(sp)['events']:
        st=e['status']['type']['name']; dt=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(PT)
        GAMES.append((lg,e['shortName'],dt.strftime('%H:%M'),st))
        if st=='STATUS_SCHEDULED':
            a,h=[x.strip() for x in e['shortName'].split('@')]
            for aa in {a,AB.get(a,a)}:
                for hh in {h,AB.get(h,h)}: OKG.add('26DEC16'+aa+hh)
for g in GAMES: print(g)
def _n(x): x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower(); return ' '.join(w for w in re.sub(r'[^a-z ]',' ',x).split() if w not in ('jr','sr','ii','iii','iv'))
INJ=set()
for sp in ('basketball/nba','hockey/nhl'):
    d=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/%s/injuries'%sp,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
    for t in d.get('injuries',[]):
        for i in t.get('injuries',[]): INJ.add(_n(i['athlete']['displayName']))
INJ|={_n(x) for x in ('Jerami Grant','Cedric Coward','Scotty Pippen Jr.','De\'Anthony Melton')}
C=[]
for r in R:
    t,sd=r['leg_id'].split('|')
    if r['sport'] not in ('NBA','NHL') or r['cal_status']!='family_table_shrink': continue
    if r['game'] not in OKG: continue
    try: pc=float(r['model_p_cal']); p=float(r['model_p']); line=float(r['line'])
    except: continue
    if pc<0.80: continue
    if 'not listed' not in r['injury_status'].split(';')[0]: continue
    if _n(r['player']) in INJ: continue
    if 'pettersson' in _n(r['player']): continue
    C.append(dict(t=t,ev='-'.join(t.split('-')[:2]),side=sd.lower(),player=r['player'],team=r['team'],game=r['game'],tip_pt=r['tip_pt'],lg=r['sport'].lower(),sport=r['sport'].lower(),stat_type=r['market'],line=line,k=int(line+0.5),model_p=p,p_cal=pc,cal_status='family_table_shrink',inj=r['injury_status'],tier=r['tier'],ser=t.split('-')[0]))
print('OKG',sorted(OKG)); print('cands',len(C),collections.Counter((c['lg'],c['game'],c['side']) for c in C))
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
    if not (0.90<=a<0.95) or a-b>0.20: continue
    if c['p_cal']<a-0.05: continue  # gap veto 5 pts
    c.update(ask=a,bid=b,mid=round((a+b)/2,4),spread=round(a-b,3),quote_ts=qts,sub='%s: %d+'%(c['player'],c['k']),market=c['ser'],no_line_equality_risk=0.0,model_below_ask=c['p_cal']<a,alt_cal_p=a,cal_source='family_table_shrink')
    G.append(c)
print('live in band',len(G),collections.Counter((c['lg'],c['side'],c['stat_type']) for c in G))
def pick(pool,target):
    pool=sorted(pool,key=lambda c:(c['ask'],-c['p_cal']))
    sel=[];used=set();m=1;nhlpts=0
    for c in pool:
        key=(c['player'],c['stat_type'])
        if key in used: continue
        if c['lg']=='nhl' and c['stat_type']=='points' and c['side']=='no':
            if nhlpts>=1: continue
            nhlpts+=1
        sel.append(c); used.add(key); m/=c['ask']
        if m>=target: return sel,m,True
    return sel,m,False
T={}
for name,tgt in (('D16_NBANHL90_1000',1000),('D16_NBANHL90_500',500)):
    s,m,ok=pick(G,tgt); T[name]=dict(kind='ladder',target=tgt,stake=5.0,ok=ok,posted=m,n=len(s),legs=s,model_floor=min(c['p_cal'] for c in s) if s else None,family_joint=math.prod(c['p_cal'] for c in s),games=len({c['game'] for c in s}))
    print(name,'ok',ok,'n',len(s),'posted %.1f'%m,'games',T[name]['games'],'pj %.5f'%T[name]['family_joint'],'yes',sum(c['side']=='yes' for c in s),collections.Counter(c['lg'] for c in s))
json.dump(dict(built_pt=datetime.now(PT).isoformat(),games=GAMES,tickets=T),open(H+'tickets.json','w'),indent=1)
for name in T:
    json.dump(dict(built_pt=datetime.now(PT).isoformat(),legs=[dict(c,cal_use=c['p_cal']) for c in T[name]['legs']]),open('/workspace/master-betting/research/preflight/staged_%s.json'%name,'w'),indent=1)
