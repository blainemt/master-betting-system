"""Dec 1 high-payout forced attempts: fresh pool of unstarted-game legs (NBA+NHL props) with injury filter + our model p."""
import json,re,sys,math,urllib.request,subprocess,time
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from engine.alt_ladder import cal_prob, load_params
from research.live_snipe.preplacement_check import kalshi_taker_fee
P=load_params(); API='/trade-api/v2'
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
# unstarted games (ESPN state=pre) -- TOR@HOU excluded (scheduled tip already passed)
FX={'NY':'NYK','UTAH':'UTA','GS':'GSW','SJ':'SJS','NJ':'NJD','TB':'TBL'}
PRE={}
for sp,lg in [('basketball/nba','nba'),('hockey/nhl','nhl')]:
    for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261201')['events']:
        c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
        g=FX.get(t['away'],t['away'])+FX.get(t['home'],t['home'])
        from datetime import datetime,timezone
        if e['status']['type']['state']=='pre' and datetime.fromisoformat(e['date'].replace('Z','+00:00'))>datetime.now(timezone.utc): PRE[(lg,g)]=e['date']
print('pre',PRE)
# official NBA injury PDF (newest)
rep=None
for t in ('09_00PM','08_30PM','08_00PM','07_30PM','07_00PM','06_30PM'):
    try:
        d=urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-01_{t}.pdf',headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read(); open('rep.pdf','wb').write(d); rep=t; break
    except Exception: continue
subprocess.run(['pdftotext','-layout','rep.pdf','rep.txt']); print('official NBA PDF edition (ET)',rep)
REP={}
for ln in open('rep.txt'):
    for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
        last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
EN=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'); EHN=J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')
json.dump(EN,open('espn_nba_inj.json','w')); json.dump(EHN,open('espn_nhl_inj.json','w'))
EI={norm(x['athlete']['displayName']):x.get('status') for t in EN.get('injuries',[]) for x in t.get('injuries',[])}
EH={norm(x['athlete']['displayName']):x.get('status') for t in EHN.get('injuries',[]) for x in t.get('injuries',[])}
V=json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-01.json'))['players']; VN={norm(v['display']):v for v in V.values()}
H=json.load(open('/workspace/master-betting/data/predictions/nhl_2026-12-01.json'))['players']; HN={}
for v in H.values(): HN.setdefault(norm(v['display']),[]).append(v)
stale={}
for n,st in REP.items():
    v=VN.get(n)
    if v and st in('Out','Doubtful','Questionable') and v['injury_status']!='Out' and (v.get('projected_minutes') or 0)>=15: stale.setdefault(v['team'],[]).append(v['display'])
print('NBA stale-model teams',stale)
SER=[('KXNBAPTS','nba','player_points'),('KXNBAREB','nba','player_rebounds'),('KXNBAAST','nba','player_assists'),('KXNBA3PT','nba','player_threes'),
     ('KXNHLPTS','nhl','player_points'),('KXNHLSOG','nhl','player_shots'),('KXNHLAST','nhl','player_assists'),('KXNHLGOAL','nhl','player_goals')]
C=[];drop={}
def dr(r): drop[r]=drop.get(r,0)+1
for ser,lg,mk in SER:
    cur=''
    while True:
        s,j=kq.req('GET',API+f'/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else '')); ms=j.get('markets',[])
        for m in ms:
            if '-26DEC01' not in m['event_ticker']: continue
            g=m['event_ticker'].split('-')[1][7:]
            if (lg,g) not in PRE: dr('game not pre'); continue
            ya=float(m['yes_ask_dollars'])
            if not(0.50<=ya<=0.97): dr('ask band'); continue
            name=m['title'].split(':')[0].strip(); k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+')); n=norm(name)
            if lg=='nba':
                v=VN.get(n)
                if v is None or not v['markets'].get(mk,{}).get('pmf'): dr('unmodeled'); continue
                rs=REP.get(n,'not listed'); es=EI.get(n,'not listed')
                if v['team'] in stale: dr('stale team'); continue
                if not(rs in('not listed','Available') and es in('not listed','Active') and v.get('injury_status') in('Not listed','Available',None)): dr('injury'); continue
            else:
                vs=HN.get(n,[]); 
                if len(vs)!=1 or not vs[0]['markets'].get(mk,{}).get('pmf'): dr('unmodeled'); continue
                v=vs[0]; rs='n/a'; es=EH.get(n,'not listed')
                if es not in('not listed','Active'): dr('injury'); continue
            mp=sum(v['markets'][mk]['pmf'][k:]); cp=cal_prob(mp,ya,lg,'PROP_'+mk,P); fee=kalshi_taker_fee(ya,1)
            C.append(dict(t=m['ticker'],ev=m['event_ticker'],lg=lg,game=g,player=name,ser=ser,k=k,ask=ya,model_p=mp,cal_p=cp,fee=fee,off_status=rs,espn_status=es,status=m['status']))
        cur=j.get('cursor')
        if not cur or not ms: break
print(len(C),drop)
json.dump(dict(pre={f'{a}:{b}':c for (a,b),c in PRE.items()},rep=rep,legs=C),open('pool.json','w'))
import collections; print(collections.Counter((c['lg'],c['game']) for c in C))
