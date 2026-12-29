# C1 v2 (Blaine 12:31-12:36 PM PT): every leg Model % >= 75% (prefer >= 80%, add 75-80% only as needed), alt props AND alt game lines
# (YES or NO side: dog +spread = NO on "fav wins by over k", under a high total = NO on "over k"). Honest % = avg(Model %, Kalshi mid of that side).
# Game-line Model % from score.py consensus models (NBA/NFL normal on DK spread/total; NHL Poisson on book total + ML, Skellam for puck lines).
import sys,json,math; sys.path.insert(0,'/workspace/master-betting')
from datetime import datetime,timezone
from engine import injury_gate
TARGET_MULT=float(sys.argv[1]) if len(sys.argv)>1 else 500
HAIRCUT=2.46
S=json.load(open('/tmp/c4_scored.json')); M={m['ticker']:m for m in json.load(open('/tmp/c4_mk.json'))}
now=datetime.now(timezone.utc)
BAD=('questionable','doubtful','out','day-to-day','gtd','game-time','ir','suspended','not designated')
gate=injury_gate.load(now)
props=[r for r in S if r['kind']=='prop']; keep={r['ticker'] for r in gate.filter([dict(r) for r in props])}
# --- NHL puck lines via Poisson split matching book ML ---
exec(open('/workspace/master-betting/research/live_snipe/c4/score.py').read().split('out=[]')[0].replace("A={r['ticker']","A={} or {r['ticker']"))
M={m['ticker']:m for m in json.load(open('/tmp/c4_mk.json'))}
def pois(k,l): return math.exp(-l)*l**k/math.factorial(k)
def split(lam,mlh):
    lo,hi=.3,.7
    for _ in range(50):
        s=(lo+hi)/2; h,a=lam*s,lam*(1-s)
        pw=sum(pois(i,h)*pois(j,a) for i in range(15) for j in range(15) if i>j); pt=sum(pois(i,h)*pois(i,a) for i in range(15))
        if pw+pt/2<mlh: lo=s
        else: hi=s
    return lam*s,lam*(1-s)
extra=[]
for m in M.values():
    if m['series']!='KXNHLSPREAD' or m['status']!='active': continue
    L=nhl_lines(m['game'])
    if not L: continue
    h,a=split(L['lam'],L['ml_home']); team=m['ticker'].split('-')[-1].rstrip('0123456789'); home=m['game'].endswith(team)
    k=m['floor_strike']; mu1,mu2=(h,a) if home else (a,h)
    p=sum(pois(i,mu1)*pois(j,mu2) for i in range(15) for j in range(15) if i-j>k)
    mid=(m['ya']+m['yb'])/2 if m['yb']>0 else m['ya']
    extra.append(dict(ticker=m['ticker'],event=m['event'],series=m['series'],league='nhl',game=m['game'],kind='game',who=m['sub'],desc=m['sub'],ask=m['ya'],bid=m['yb'],mid=mid,model=p))
games=[r for r in S if r['kind']=='game']+extra
def start_ok(r):
    return r['kind']!='prop' or datetime.fromisoformat(r['start_utc'])>now
C=[]
for r in props:
    if r['ticker'] not in keep or r.get('injury_blocked') or (r.get('injury_status') or '').lower() in BAD: continue
    if any(str(f).startswith('injury') for f in r.get('flags') or []) or (r['league']=='nba' and (r.get('emin') or 0)<28) or not start_ok(r): continue
    C.append(dict(r,side='yes',fam='prop:'+r['event']+'|'+r['player']))
for r in games:
    fam=('total' if 'TOTAL' in r['series'] else 'side')+':'+r['game']
    C.append(dict(r,side='yes',fam=fam))
    if r['bid']>0:   # NO side: ask_no = 1 - yes_bid
        C.append(dict(r,side='no',ask=round(1-r['bid'],4),bid=round(1-r['ask'],4),mid=1-r['mid'],model=1-r['model'],desc='NOT: '+r['desc'],fam=fam))
for r in C: r['honest']=(r['model']+r['mid'])/2
ok=lambda r,lo: r['model']>=lo and 0<r['bid'] and r['ask']<=0.97 and r['ask']-r['bid']<=0.06 and r['model']>=r['ask']-0.05
def best_per_fam(lo,hi=1.01):
    b={}
    for r in C:
        if not (ok(r,lo) and r['model']<hi): continue
        if r['fam'] not in b or r['ask']<b[r['fam']]['ask']: b[r['fam']]=r
    return b
tier1=best_per_fam(.80); legs=dict(tier1)
p=math.prod(r['ask'] for r in legs.values()); target=1/(TARGET_MULT*HAIRCUT)
print('tier1 (Model>=80%):',len(legs),'raw',round(1/p),'exp',round(1/(p*HAIRCUT)))
if p>target:
    t2=sorted(best_per_fam(.75,.80).values(),key=lambda r:-r['model'])
    for r in t2:
        if p<=target: break
        if r['fam'] in legs: continue     # family already has an 80%+ leg
        legs[r['fam']]=r; p*=r['ask']
L=sorted(legs.values(),key=lambda r:-r['model'])
print('final legs',len(L),'prod',f'{p:.3e}','raw mult',round(1/p,1),'exp after haircut',round(1/(p*HAIRCUT),1),'joint honest',f"{math.prod(r['honest'] for r in L):.2e}")
from collections import Counter; print(Counter(r['game'] for r in L))
for r in L: print(r['league'],r['game'],r['side'],(r.get('player') or '')[:18],r['desc'][:40],'ask',r['ask'],'M',round(r['model'],3),'H',round(r['honest'],3))
json.dump(L,open('/tmp/c4_legs_alt.json','w'),default=str)
# Trim: highest Model % first, stop once expected (post-haircut) multiplier reaches TARGET (don't overshoot with extra legs).
T=[];pp=1
for r in L:
    T.append(r); pp*=r['ask']
    if 1/(pp*HAIRCUT)>=TARGET_MULT: break
print('TRIMMED legs',len(T),'prod',f'{pp:.3e}','raw',round(1/pp,1),'exp',round(1/(pp*HAIRCUT),1),'min model',round(min(r['model'] for r in T),3),'joint honest',f"{math.prod(r['honest'] for r in T):.2e}")
print(Counter(r['game'] for r in T))
json.dump(T,open('/tmp/c4_legs_alt.json','w'),default=str)
