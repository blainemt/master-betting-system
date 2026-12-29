# C4 (6 PM PT, DK lines 5:22 PM PT; MEMPOR total 232.5): Score every live Kalshi rung: Model % and Calibrated % (props: cal_blend vs Kalshi mid; game lines: avg(model, mid))
import sys,json,math; sys.path.insert(0,'/workspace/master-betting')
from statistics import NormalDist; N=NormalDist()
from engine import cal_blend
A={r['ticker']:r for r in json.load(open('/tmp/b29_A.json'))}
M=json.load(open('/tmp/c4_mk.json'))
def nv(a,b):
    ia=-a/(100-a) if a<0 else 100/(a+100); ib=-b/(100-b) if b<0 else 100/(b+100); return ia/(ia+ib)
# book main lines (DraftKings, 10:43 AM PT)
NBA={'CLEATL':dict(home='ATL',away='CLE',spread_home=-1.5,total=237.5,ml_home=nv(-115,-105)),
     'SACNOP':dict(home='NOP',away='SAC',spread_home=-5.5,total=235.5,ml_home=nv(-238,195)),
     'MEMPOR':dict(home='POR',away='MEM',spread_home=-7.5,total=232.5,ml_home=nv(-290,235))}
NFL={'CARGB':dict(home='GB',away='CAR',spread_home=-3.5,total=47.0,ml_home=nv(-192,160))}
def poi_sf(k,lam):  # P(X>=k)
    return 1-sum(math.exp(-lam)*lam**i/math.factorial(i) for i in range(k))
def lam_from(line,pover):
    lo,hi=2.0,10.0
    for _ in range(60):
        m=(lo+hi)/2
        if poi_sf(int(line+.5),m)<pover: lo=m
        else: hi=m
    return (lo+hi)/2
import sqlite3
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True); c.row_factory=sqlite3.Row
NHLEV={}
for r in c.execute("SELECT event_id,away_abbr,home_abbr FROM events WHERE league='nhl' AND start_utc>='2026-10-29T20:00' AND start_utc<'2026-10-30T08:00'"): NHLEV[r['away_abbr']+r['home_abbr']]=r['event_id']
def nhl_lines(g):
    e=NHLEV.get(g)
    if not e: return None
    q=lambda m,s: c.execute("SELECT line,price FROM quotes WHERE event_id=? AND market=? AND selection=? AND book!='Kalshi' ORDER BY fetched_at DESC LIMIT 1",(e,m,s)).fetchone()
    o,u,mh,ma=q('TOTAL','over'),q('TOTAL','under'),q('ML','home'),q('ML','away')
    if not (o and u and mh and ma): return None
    return dict(lam=lam_from(o['line'],nv(o['price'],u['price'])),ml_home=nv(mh['price'],ma['price']))
out=[]
for m in M:
    if m['status']!='active' or m['ya']<=0: continue
    mid=(m['ya']+m['yb'])/2 if m['yb']>0 else m['ya']; s=m['series']; g=m['game']; p=None; kind='game'; who=m['sub']
    if m['ticker'] in A:
        r=A[m['ticker']]; p=r['model']; kind='prop'; who=r['player']
        cal=cal_blend.cal_prob(p,mid,'over',r['league'])
        extra=dict(player=r['player'],stat=r['stat'],k=r['k'],emin=r['emin'],flags=r['flags'],injury_status=r.get('injury_status'),injury_blocked=r.get('injury_blocked'),start_utc=r['start_utc'],floor_eligible=r.get('floor_eligible'),spread=r.get('spread'),mu=r['mu'])
    elif s in ('KXNBATOTAL','KXNFLTOTAL'):
        L=(NBA if s=='KXNBATOTAL' else NFL)[g]; sd=17.0 if s=='KXNBATOTAL' else 13.5
        p=1-N.cdf((m['floor_strike']-L['total'])/sd)
    elif s in ('KXNBASPREAD','KXNFLSPREAD'):
        L=(NBA if s=='KXNBASPREAD' else NFL)[g]; sd=13.0 if s=='KXNBASPREAD' else 13.5
        team=m['ticker'].split('-')[-1].rstrip('0123456789'); mu=-L['spread_home'] if team==L['home'] or team in L['home'] else L['spread_home']
        p=1-N.cdf((m['floor_strike']-mu)/sd)
    elif s in ('KXNBAGAME','KXNFLGAME'):
        L=(NBA if s=='KXNBAGAME' else NFL)[g]; team=m['ticker'].split('-')[-1]
        p=L['ml_home'] if team in L['home'] or L['home'] in team else 1-L['ml_home']
    elif s=='KXNHLTOTAL':
        L=nhl_lines(g)
        if L: p=poi_sf(int(m['floor_strike']+.5),L['lam'])
    elif s=='KXNHLGAME':
        L=nhl_lines(g)
        if L: team=m['ticker'].split('-')[-1]; p=L['ml_home'] if g.endswith(team) else 1-L['ml_home']
    if p is None: continue
    if kind=='game': cal=(p+mid)/2; extra={}
    out.append(dict(ticker=m['ticker'],event=m['event'],series=s,league=m['league'],game=g,kind=kind,who=who,desc=m['sub'],ask=m['ya'],bid=m['yb'],mid=mid,model=p,cal=cal,**extra))
json.dump(out,open('/tmp/c4_scored.json','w'),default=str)
print(len(out))
