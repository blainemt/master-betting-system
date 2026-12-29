"""Exp 37 = scout-2026-11-30-82 (Hanyu et al. 2026, arXiv:2509.14645): late pregame price path on Kalshi game winners.
PAPER / RESEARCH ONLY. Read-only public GETs (cached in exp37_cache/). No orders, RFQs, auth, daemons or live DBs.

PREREG (frozen 2026-11-30 ~12:13 PT, written before any outcome was joined to a price path):
 Universe: settled KXNBAGAME / KXNHLGAME / KXNFLGAME events, ESPN regular season (season_type 2), matched 1:1 to an ESPN
   scoreboard event by date + both team codes (exp37_match.py). S = ESPN scheduled start. Keep only events where Kalshi
   occurrence_datetime - S is within 3h +- 6 min (two sources agree on the start). Game date = S in PT, Oct 1 - Nov 29 2026.
   One market per event: the HOME team's YES market (y = 1 if home wins per Kalshi result; 'scalar' results dropped).
 Quotes: Kalshi 1-minute candles over [S-150m, S]. Quote at T = last candle with end_ts <= T carrying both yes bid and ask,
   with T - end_ts <= 30 min, 0 < bid, ask < 1, ask - bid <= 0.05. mid = (bid+ask)/2.
   pc = mid at S-2m ("close"); p60 = mid at S-60m. d = pc - p60. Need both quotes valid.
 Classes: RISER d >= +0.02, FADER d <= -0.02, else FLAT. Hanyu claim => late movers under-adjust: outcome follows the move.
 M1 (primary): OLS slope beta of (y - pc) on d, all events. H82 predicts beta > 0.
 M2: aligned excess z = sign(d) * (y - pc) over |d| >= 0.02 (riser excess and -fader excess pooled, home/away symmetric).
 M3 (tradeable, ask-based): FOLLOW rule at S-2m: RISER -> buy home YES at ask_c; FADER -> buy home NO at 1 - bid_c.
   pnl per contract = win - price - 0.07*price*(1-price). Mean pnl in cents/contract.
 Split: TRAIN game dates Oct 1 - Nov 14; HOLDOUT Nov 15 - Nov 29 (15 days, meets IDEA-56 >= 14).
 CI: 95% percentile, game-date cluster bootstrap, B = 2000, seed 37.
 PASS (=> forward prereg only, never a bet): TRAIN M3 > 0 AND HOLDOUT M3 CI low > 0 AND HOLDOUT M1 CI low > 0.
 KILL if HOLDOUT M2 point estimate <= 0. Otherwise NOT CONFIRMED.
 Secondary (not verdict): per league; close at S-10m; early point S-30m; threshold 0.03; Brier(p60) - Brier(pc) (sharpening);
   FADE rule (opposite of FOLLOW) is reported for symmetry only.
FIX (~12:25 PT, after first run, disclosed in log): d is rounded to 4 dp. The first run compared raw float
   differences, so exact 2c/3c moves (e.g. 0.0199999) were misclassified FLAT (34+37 moved vs 49+40). Rule unchanged in intent.
"""
import json, os, sys, random, datetime as dt, collections
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import exp37_match as M, exp37_fetch as F
PT=dt.timezone(dt.timedelta(hours=-8)); iso=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
ev,_=M.load(); base=[]
for r in ev:
    if r['season_type']!=2: continue
    S=iso(r['start']); m=r['markets'][r['home_code']]
    if abs((iso(m['occurrence_datetime'])-S).total_seconds()-3*3600)>360: continue
    gd=S.astimezone(PT).date()
    if not (dt.date(2026,10,1)<=gd<=dt.date(2026,11,29)): continue
    if m.get('result') not in ('yes','no'): continue
    base.append(dict(lg=r['lg'],series=r['series'],t=m['ticker'],S=int(S.timestamp()),gd=str(gd),y=1 if m['result']=='yes' else 0))
print('universe',len(base),collections.Counter(b['lg'] for b in base),file=sys.stderr)
def q(cs,T):
    best=None
    for c in cs:
        if c['ts']<=T and c['bid'] is not None and c['ask'] is not None: best=c
    if not best: return None
    b,a=float(best['bid']),float(best['ask'])
    if T-best['ts']>1800 or b<=0 or a>=1 or a-b>0.05: return None
    return dict(b=b,a=a,m=(a+b)/2)
rows=[]
for b in base:
    cs=F.candles(b['series'],b['t'],b['S']-150*60,b['S'])
    def pt(off): return q(cs,b['S']-off*60)
    r=dict(b); r.update({f'q{o}':pt(o) for o in (2,10,30,60)}); rows.append(r)
fee=lambda p:0.07*p*(1-p)
def build(rows,cl=2,ea=60,th=0.02):
    out=[]
    for r in rows:
        c,e=r[f'q{cl}'],r[f'q{ea}']
        if not(c and e): continue
        d=round(c['m']-e['m'],4); cls='R' if d>=th else ('F' if d<=-th else 'N')
        pnl=None
        if cls=='R': p=c['a']; pnl=r['y']-p-fee(p)
        if cls=='F': p=1-c['b']; pnl=(1-r['y'])-p-fee(p)
        out.append(dict(lg=r['lg'],gd=r['gd'],y=r['y'],pc=c['m'],pe=e['m'],d=d,cls=cls,pnl=pnl))
    return out
def stats(xs):
    n=len(xs)
    if n<5: return None
    d=[x['d'] for x in xs]; e=[x['y']-x['pc'] for x in xs]; md=sum(d)/n; me=sum(e)/n; vx=sum((a-md)**2 for a in d)
    z=[(1 if x['d']>0 else -1)*(x['y']-x['pc']) for x in xs if x['cls']!='N']; p=[x['pnl'] for x in xs if x['pnl'] is not None]
    return dict(n=n,beta=sum((a-md)*(b-me) for a,b in zip(d,e))/vx if vx>0 else float('nan'),
                M2=sum(z)/len(z) if z else float('nan'),n_moved=len(z),M3=sum(p)/len(p) if p else float('nan'),
                sharpen=sum((x['y']-x['pe'])**2-(x['y']-x['pc'])**2 for x in xs)/n,
                n_R=sum(x['cls']=='R' for x in xs),n_F=sum(x['cls']=='F' for x in xs),
                mean_abs_d=sum(abs(a) for a in d)/n)
def boot(xs,key,B=2000):
    random.seed(37); ds=sorted({x['gd'] for x in xs}); by={k:[x for x in xs if x['gd']==k] for k in ds}; v=[]
    for _ in range(B):
        s=[x for k in random.choices(ds,k=len(ds)) for x in by[k]]; st=stats(s)
        if st and st[key]==st[key]: v.append(st[key])
    v.sort(); return [round(v[int(.025*len(v))],5),round(v[min(len(v)-1,int(.975*len(v)))],5)] if v else None
def report(xs):
    st=stats(xs)
    if not st: return dict(n=len(xs))
    out={k:(round(v,5) if isinstance(v,float) else v) for k,v in st.items()}
    for k in ('beta','M2','M3','sharpen'): out[k+'_ci']=boot(xs,k)
    out['n_days']=len({x['gd'] for x in xs}); return out
TR=lambda x:x['gd']<='2026-11-14'; HO=lambda x:x['gd']>='2026-11-15'
res={}
def cell(name,xs):
    res[name]={'TRAIN':report([x for x in xs if TR(x)]),'HOLDOUT':report([x for x in xs if HO(x)]),'ALL':report(xs)}
P=build(rows); cell('primary',P)
for lg in ('NBA','NHL','NFL'): cell('lg_'+lg,[x for x in P if x['lg']==lg])
cell('close_S-10',build(rows,cl=10)); cell('early_S-30',build(rows,ea=30)); cell('th_0.03',build(rows,th=0.03))
# FADE rule for symmetry: buy the side the move went against at its S-2 price
def fade_pnl(rows):
    out=[]
    for r in rows:
        c,e=r['q2'],r['q60']
        if not(c and e): continue
        d=round(c['m']-e['m'],4)
        if d>=0.02: p=1-c['b']; out.append(dict(gd=r['gd'],v=(1-r['y'])-p-fee(p)))
        elif d<=-0.02: p=c['a']; out.append(dict(gd=r['gd'],v=r['y']-p-fee(p)))
    return out
fp=fade_pnl(rows)
for lab,f in (('TRAIN',TR),('HOLDOUT',HO)):
    v=[x['v'] for x in fp if f(x)]; res.setdefault('fade_rule',{})[lab]=dict(n=len(v),mean=round(sum(v)/len(v),5) if v else None)
cov=collections.Counter((r['lg'],bool(r['q2']),bool(r['q60'])) for r in rows)
res['coverage']={str(k):v for k,v in cov.items()}
h=res['primary']['HOLDOUT']; t=res['primary']['TRAIN']
PASS=bool(t.get('M3',-1)>0 and h['M3_ci'][0]>0 and h['beta_ci'][0]>0)
KILL=bool(h['M2']<=0)
res['verdict']=dict(PASS=PASS,KILL=KILL,label='PASS->forward prereg' if PASS else ('KILL' if KILL else 'NOT CONFIRMED'))
json.dump(res,open(os.path.join(H,'exp37_scout82_results.json'),'w'),indent=1)
print(json.dumps(res['primary'],indent=1)); print(res['verdict'])
for k in res:
    if k not in('primary','coverage','verdict'): print(k,json.dumps(res[k])[:900])
print(res['coverage'])
