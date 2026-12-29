# Oct 30 ~2:20 PM PT final 'what to place' sheet (Blaine [pt428u]). READ-ONLY: Kalshi GET quotes, Dabble latest capture, fresh injury gate.
# Places nothing. Does not touch combo_*_draft.json, real_bets, frozen lists.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,math,sys,sqlite3
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT)
from engine import injury_gate as ig
from models.harness import norm_name
now=datetime.now(timezone.utc); E=ig.load(now)
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=30); c.row_factory=sqlite3.Row
lat={r[0]:r[1] for r in c.execute("SELECT event_id,max(fetched_at) FROM quotes WHERE book='Dabble' AND fetched_at>'2026-10-30T12' GROUP BY event_id")}
cur={}
for r in c.execute("SELECT event_id,market,player,selection,line,fetched_at FROM quotes WHERE book='Dabble' AND fetched_at>'2026-10-30T12'"):
    if r['fetched_at']!=lat[r['event_id']] or not r['player']: continue
    cur.setdefault((norm_name(r['player']),r['market']),set()).add((r['line'],r['selection']))
def dab(r):
    s=cur.get((norm_name(r['player']),'PROP:player_'+r['stat']))
    if not s: return 'GONE'
    if (r['line'],r['selection']) in s or r['line'] in {l for l,_ in s}: return 'same'
    return 'MOVED:'+','.join(str(l) for l in sorted({l for l,_ in s}))
a=json.load(open(ROOT+'/research/loop_runs/moreless_2026-10-30/preview_contracts_handoff.json'))
def pre(r,mins=5): return datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))>now+timedelta(minutes=mins)
inj={}
def injok(r):
    f=E.fields(r); inj[(r['player'])]=f.get('injury_status')
    return f.get('injury_soft_ok') and not f.get('injury_blocked') and f.get('injury_feed_fresh')
def ok(r):
    if not (r.get('rankable') and r.get('calibrated') is not None) or not pre(r): return False
    if r['league']=='nhl' and r['stat']=='shots_on_goal' and r['side']=='under': return False
    if r.get('gap') is not None and r['gap']>=.15: return False
    if r['league']=='nba' and r['side']=='under' and r['stat']=='rebounds': return False
    if r['league']=='nba' and r['side']=='over' and r['stat'] in ('points','points_rebounds_assists'): return False
    return True
base=[r for r in a if ok(r)]
drop=[]
pool=[]
for r in base:
    st=dab(r)
    if st!='same': drop.append((r['player'],r['side'],r['line'],r['stat'],st)); continue
    if not injok(r): drop.append((r['player'],r['side'],r['line'],r['stat'],'INJ:'+str(inj.get(r['player'])))); continue
    pool.append(r)
pool.sort(key=lambda r:-r['calibrated'])
def pb(ps):
    d=[1.0]
    for p in ps:
        n=[0.0]*(len(d)+1)
        for k,v in enumerate(d): n[k]+=v*(1-p); n[k+1]+=v*p
        d=n
    return d
def fm(r,i=None): return dict(rank=i,player=r['player'],game=r['game'],start_pt=r['start_pt'],pick='More' if r['side']=='over' else 'Less',line=r['line'],stat=r['stat'],cal=round(r['calibrated'],4),inj=inj.get(r['player']))
# Flex: keep morning picks if still valid, else next best one-per-game
morning=json.load(open('../dabble_slips.json'))
P={(r['player'],r['stat'],r['line'],'More' if r['side']=='over' else 'Less'):r for r in pool}
flex=[P[k] for k in [(p['player'],p['stat'],p['line'],p['pick']) for p in morning['prizepicks_flex']['picks']] if k in P]
gs={r['event_id'] for r in flex}; pl={r['player'] for r in flex}
for r in pool:
    if len(flex)>=6: break
    if r['event_id'] in gs or r['player'] in pl: continue
    flex.append(r); gs.add(r['event_id']); pl.add(r['player'])
d=pb([r['calibrated'] for r in flex])
res=dict(built_at=now.isoformat(),dabble_capture=max(lat.values()),injury_fetched=E.fields(pool[0]).get('injury_fetched_at'),dropped=drop)
res['flex']=dict(picks=[fm(r,i+1) for i,r in enumerate(flex)],p6=d[6],p5=d[5],p4=d[4],stake=22,pay6=22*25,pay5=44,pay4=8.8)
def slip(ex):
    out=[];pl=set();g={}
    for r in pool:
        if r['player'] in pl or r['player'] in ex or g.get(r['event_id'],0)>=2: continue
        out.append(r);pl.add(r['player']);g[r['event_id']]=g.get(r['event_id'],0)+1
        if len(out)==20: break
    return out
s1=slip(set()); s2=slip({r['player'] for r in s1[:16]})
for k,s in (('slip1',s1),('slip2',s2)):
    res[k]=dict(picks=[fm(r,i+1) for i,r in enumerate(s)],p16=math.prod(r['calibrated'] for r in s[:16]))
# DK regular: same rule as dk_regular.py on refreshed pool (NBA threes/assists unders, cal>=nv+4, gap<15, one per game, 4 legs)
cand=[r for r in pool if r['league']=='nba' and r['side']=='under' and r['stat'] in ('threes','assists') and r.get('book_no_vig') and r['calibrated']>=r['book_no_vig']+.04]
legs=[];g=set()
for r in cand:
    if r['event_id'] in g: continue
    legs.append(r);g.add(r['event_id'])
    if len(legs)==4: break
# Kalshi-equivalent price for each regular leg (Less L.5 = NO on (L+0.5)+)
K=json.load(open(ROOT+'/research/loop_runs/preview_2026-10-30/preview_refresh_1145.json'))['all_list_a_rows']
KI={(r['player'],r['stat'],r['k']):r for r in K}
def kq(tks):
    Q={}
    for i in range(0,len(tks),100):
        s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tks[i:i+100])+'&limit=200')
        for m in j.get('markets',[]): Q[m['ticker']]=m
    return Q
reg=[]
for r in legs:
    k=int(r['line']+.5); kr=KI.get((r['player'],r['stat'],k))
    reg.append(dict(fm(r),book_nv=r['book_no_vig'],k=k,ticker=kr['ticker'] if kr else None,kalshi_model_no=round(1-kr['model'],4) if kr else None))
Q=kq([x['ticker'] for x in reg if x['ticker']])
for x in reg:
    m=Q.get(x['ticker']) if x['ticker'] else None
    x['no_ask']=float(m['no_ask_dollars']) if m and m.get('status')=='active' else None
jm=math.prod(x['cal'] for x in reg); jn=math.prod(x['book_nv'] for x in reg)
pr=[x['no_ask'] for x in reg if x['no_ask']]
res['dk_regular']=dict(legs=reg,joint_model=jm,fair_mult_nv=1/jn,kalshi_mult=(1/math.prod(pr)) if len(pr)==len(reg) else None,pay_fair=2.5/jn)
# DK alt: options_v2 ~10x, re-quoted live + injury
o=json.load(open('../options_v2.json'))
opt=[o['options']['10x']]

L=opt[0]['legs']; Q=kq([l['ticker'] for l in L]); KT={r['ticker']:r for r in K}
alt=[]
for l in L:
    m=Q[l['ticker']]; kr=KT[l['ticker']]
    ask=float(m['yes_ask_dollars'] if l['side']=='yes' else m['no_ask_dollars'])
    alt.append(dict(player=l['player'],game=l['game'],start_pt=l['start_pt'],side=l['side'],leg=l['leg'],k=kr['k'],stat=kr['stat'],model=(kr['model'] if l['side']=='yes' else 1-kr['model']),model_am=l['model'],price_am=l['ask'],price_now=ask,status=m['status'],injury=E.fields(kr).get('injury_status'),inj_ok=bool(E.fields(kr).get('injury_soft_ok') and not E.fields(kr).get('injury_blocked')),pregame=pre(kr)))
pa=math.prod(x['price_now'] for x in alt)
res['dk_alt']=dict(legs=alt,mult=1/pa,joint_model=math.prod(x['model'] for x in alt),pay=2.5/pa)
json.dump(res,open('final.json','w'),indent=1,default=str)
print(json.dumps({k:res[k] for k in ('built_at','dabble_capture','injury_fetched')},indent=0))
print('DROPPED (morning-pool rows no longer valid):',len(drop))
for x in drop:
    if x[4]!='GONE' or True: pass
f=res['flex'];print('FLEX p6 %.1f p5 %.1f p4 %.1f'%(f['p6']*100,f['p5']*100,f['p4']*100))
for p in f['picks']: print('  ',p)
for k in ('slip1','slip2'):
    print(k,'P16 %.3f%%'%(res[k]['p16']*100))
    for p in res[k]['picks']: print('  %2d %-22s %-8s %s %s %s %s %.1f %s'%(p['rank'],p['player'],p['game'],p['start_pt'],p['pick'],p['line'],p['stat'],p['cal']*100,p['inj']))
r=res['dk_regular'];print('DKREG model %.1f fair %.1fx kalshi %s'%(r['joint_model']*100,r['fair_mult_nv'],r['kalshi_mult']))
for x in r['legs']: print('  ',x)
r=res['dk_alt'];print('DKALT mult %.2fx model %.1f pay %.2f'%(r['mult'],r['joint_model']*100,r['pay']))
for x in r['legs']: print('  ',x)
