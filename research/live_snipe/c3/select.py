# C3 (Oct 29 12:51 PM PT, Blaine [pt330u]): "massive win" $1.50 combo. Pool = C1-style alt props + alt game lines (Model >= 75%, 80%+ first)
# + NHL no-goal NO legs (book no-vig Model >= 75%, <=4/game, <=2/team). NBA prop floors cross-checked with the NB book-anchored pricer
# (research/loop_runs/ideas_2026-10-29 T1: r pts 8, reb 12, ast 12, 3PM 8); drop if NB < 75%.
import sys,json,math,sqlite3,re,unicodedata,subprocess
from scipy.stats import nbinom
TARGET=float(sys.argv[1]) if len(sys.argv)>1 else 2000
HAIR=2.46; ROOT='/workspace/master-betting'
subprocess.run(['python3',ROOT+'/research/live_snipe/c1/select2.py','1e12'],check=True,capture_output=True)
subprocess.run(['python3',ROOT+'/research/live_snipe/c2/select.py','.75','4','2'],check=True,capture_output=True)
A=json.load(open('/tmp/c1_legs2.json')); G=json.load(open('/tmp/c2_legs.json'))
for r in G: r.update(kind='prop',fam='goal:'+r['ticker'],honest=r['cal'])
C1={l['ticker'] for l in json.load(open(ROOT+'/data/real_bets/kalshi_C1_alt_500x_2026-10-29_legs.json'))['legs']}
# --- NB cross-check ---
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
def nm(s): return re.sub(r'[^a-z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
def imp(a): return -a/(100-a) if a<0 else 100/(a+100)
R={'points':8,'rebounds':12,'assists':12,'threes':8}
MK={'points':'PROP:player_points','rebounds':'PROP:player_rebounds','assists':'PROP:player_assists','threes':'PROP:player_threes'}
def book_main(player,stat):
    rows=c.execute("""SELECT book,line,selection,price,max(fetched_at) FROM quotes WHERE league='nba' AND market=? AND book IN ('DraftKings','FanDuel','Pinnacle','Bovada')
                      AND fetched_at>='2026-10-29T12:00' AND player=? GROUP BY book,line,selection""",(MK[stat],player)).fetchall()
    by={}
    for b,l,s,p,_ in rows: by.setdefault((b,l),{})[s]=p
    ps=[(l,imp(v['over'])/(imp(v['over'])+imp(v['under']))) for (b,l),v in by.items() if 'over' in v and 'under' in v]
    if not ps: return None
    l=sorted(ps,key=lambda x:abs(x[1]-.5))[0][0]; pv=[p for ll,p in ps if ll==l]; return l,sum(pv)/len(pv)
def nb_floor(k,line,pover,r):
    lo,hi=.05,80
    for _ in range(80):
        mu=(lo+hi)/2
        if nbinom.sf(int(line+.5)-1,r,r/(r+mu))<pover: lo=mu
        else: hi=mu
    return float(nbinom.sf(k-1,r,r/(r+mu)))
drop=[]
for r in A:
    if r['kind']=='prop' and r['league']=='nba' and r.get('stat') in R:
        bm=book_main(r['player'],r['stat'])
        if bm:
            r['nb']=nb_floor(int(r['k']),bm[0],bm[1],R[r['stat']])
            if r['nb']<.75: drop.append((r['player'],r['desc'],round(r['nb'],3)))
A=[r for r in A if r.get('nb',1)>=.75]
print('NB dropped',drop)
# correlation guard: a "no goal" leg and an NHL Over-total YES leg in the same game pull opposite ways -> drop such Over legs
gg={r['game'] for r in G}
A=[r for r in A if not (r['league']=='nhl' and 'TOTAL' in r.get('series','') and r['side']=='yes' and r['game'] in gg)]
pool=sorted(A+G,key=lambda r:(-(r['model']>=.80),r['ticker'] in C1,-r['model']))   # 80%+ first, prefer non-C1, then by Model
L=[];p=1
for r in pool:
    L.append(r); p*=r['ask']
    if 1/(p*HAIR)>=TARGET: break
from collections import Counter
print('pool',len(pool),'legs',len(L),'overlap C1',sum(r['ticker'] in C1 for r in L),'prod',f'{p:.3e}','raw',round(1/p),'exp',round(1/(p*HAIR)),'min model',round(min(r['model'] for r in L),3))
print('full-pool raw',round(1/math.prod(r['ask'] for r in pool)))
print(Counter(r['game'] for r in L))
json.dump(L,open(ROOT+'/research/live_snipe/c3/legs_C3.json','w'),default=str)
