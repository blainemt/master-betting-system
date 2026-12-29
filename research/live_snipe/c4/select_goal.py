# C2 (Oct 29): NHL anytime-goal NO legs. Calibrated P(no goal) = avg(book no-vig P(no goal), Kalshi NO mid).
# Books: Pinnacle/DraftKings two-way no-vig; FanDuel one-way over / 1.07 hold. Need >=2 books (lineup proxy: books pull scratches) quoted today.
import sys,json,math,sqlite3,re,unicodedata; sys.path.insert(0,'/workspace/master-betting')
from datetime import datetime,timezone
from engine import injury_gate
CAL_MIN=float(sys.argv[1]) if len(sys.argv)>1 else .75
PER_GAME=int(sys.argv[2]) if len(sys.argv)>2 else 3
MINB=int(sys.argv[3]) if len(sys.argv)>3 else 2
M=[m for m in json.load(open('/tmp/c4_goal_mk.json')) if m['status']=='active' and m['sub'].endswith(': 1+')]
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True)
def nm(s): return re.sub(r'[^a-z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
def imp(a): return -a/(100-a) if a<0 else 100/(a+100)
Q={}
for pl,book,sel,price,ev,ft in c.execute("""SELECT player,book,selection,price,event_id,max(fetched_at) FROM quotes WHERE league='nhl' AND market='PROP:player_goals' AND line=0.5
        AND book IN ('Pinnacle','DraftKings','FanDuel') AND fetched_at>='2026-10-29T14:00' GROUP BY player,book,selection"""):
    Q.setdefault(nm(pl),{}).setdefault(book,{})[sel]=price; Q[nm(pl)]['_ev']=ev
EV={r[0]:r[1] for r in c.execute("SELECT event_id,start_utc FROM events WHERE league='nhl' AND start_utc>='2026-10-29T20:00' AND start_utc<'2026-10-30T08:00'")}
now=datetime.now(timezone.utc); gate=injury_gate.load(now)
rows=[]
for m in M:
    who=m['sub'].rsplit(':',1)[0]; q=Q.get(nm(who))
    if not q: continue
    ps=[]
    for b in ('Pinnacle','DraftKings'):
        if 'over' in q.get(b,{}) and 'under' in q.get(b,{}):
            o,u=imp(q[b]['over']),imp(q[b]['under']); ps.append(o/(o+u))
    if 'over' in q.get('FanDuel',{}): ps.append(imp(q['FanDuel']['over'])/1.07)
    if len(ps)<MINB: continue
    st=EV.get(q['_ev'])
    if not st or datetime.fromisoformat(st)<=now: continue
    if m['na']<=0 or m['nb']<=0 or m['na']-m['nb']>0.06: continue
    pno=1-sum(ps)/len(ps); mid=(m['na']+m['nb'])/2; cal=(pno+mid)/2
    rows.append(dict(ticker=m['ticker'],event=m['event'],game=m['game'],player=who,league='nhl',stat='goals',side='no',desc=f'{who}: NO 1+ goal',
                     ask=m['na'],bid=m['nb'],mid=mid,model=pno,book_n=len(ps),cal=cal,start_utc=st,event_id=q['_ev']))
kept={r['ticker'] for r in gate.filter([dict(r) for r in rows])}
rows=[r for r in rows if r['ticker'] in kept and r['cal']>=CAL_MIN and r['ask']<=0.97 and r['model']>=r['ask']-0.05]
rows.sort(key=lambda r:-r['cal'])
# correlation guard: max PER_GAME per game, and at most 2 per team (no-goals within a game co-move with a low-scoring game)
L=[];pg={};pt={}
for r in rows:
    team=r['ticker'].split('-')[2][:3]
    if pg.get(r['game'],0)>=PER_GAME or pt.get(team,0)>=2: continue
    L.append(r); pg[r['game']]=pg.get(r['game'],0)+1; pt[team]=pt.get(team,0)+1
p=math.prod(r['ask'] for r in L); j=math.prod(r['cal'] for r in L)
print('candidates',len(rows),'legs',len(L),'prod_ask',f'{p:.3e}','raw mult',round(1/p,1),'exp after 2.46',round(1/(p*2.46),1),'joint cal',f'{j:.2e}')
for r in L: print(r['game'],r['player'][:22],'NO ask',r['ask'],'bookP(no)',round(r['model'],3),'C',round(r['cal'],3),'books',r['book_n'])
json.dump(L,open('/tmp/c4_legs_goal.json','w'))
