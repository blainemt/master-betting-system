"""Exp 25 = scout-2026-11-29-46: pregame Kalshi game-winner moves reverse? PAPER/RESEARCH ONLY. Read-only public Kalshi API.
PREREG (written before any outcome was looked at):
 Universe: settled KXNBAGAME / KXNHLGAME / KXNFLGAME markets, game date Nov 1-28 2026, one market per event (first ticker by sort).
 tip = occurrence_datetime - 3h (checked on LACGSW Nov 29: 5:30 PM PT tip, occurrence 04:30Z).
 Hourly candles; mid = (yes_bid.close + yes_ask.close)/2 for the last candle ending <= T. Need spread <= 0.06 at each point.
 p0 = mid @ tip-24h, p1 = mid @ tip-6h, pc = mid @ tip-0.5h. m = p1-p0 (early move), r = pc-p1 (late move).
 H46 primary: slope of r on m < 0 (reversal), and slope of (y - p1) on m < 0 (outcome says fade). Fade rule F: if |m| >= 0.05, at tip-6h buy the side opposite the move at its ask; pnl = y_side - ask - 0.07*a*(1-a).
 Sharpening: Brier(p1) - Brier(pc) > 0 means close better; compare weekend (Fri-Sun PT game date) vs weekday for NBA.
 Split: train game date <= Nov 17, test Nov 18-28. 95% CI = game-date cluster bootstrap, 2000 draws, seed 1.
 Verdict rule: PROMOTE-to-forward-prereg only if test F pnl CI > 0 AND train F pnl > 0 AND test slope (y-p1 on m) CI < 0. Else KILL/NOT CONFIRMED.
"""
import json, os, sys, time, urllib.request, datetime as dt, random
B='https://api.elections.kalshi.com/trade-api/v2'
C=os.path.join(os.path.dirname(__file__),'exp25_cache'); os.makedirs(C,exist_ok=True)
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=30))
        except Exception as e:
            time.sleep(1.5*(i+1)); err=e
    raise err
def iso(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
PT=dt.timezone(dt.timedelta(hours=-8))
def markets(series):
    f=os.path.join(C,f'mk_{series}.json')
    if os.path.exists(f): return json.load(open(f))
    out=[];cur=''
    while True:
        d=get(f'{B}/markets?series_ticker={series}&status=settled&limit=1000'+(f'&cursor={cur}' if cur else ''))
        out+=d['markets'];cur=d.get('cursor')
        if not cur or not d['markets']: break
    json.dump(out,open(f,'w'));return out
def cval(x):
    if x is None: return None
    if isinstance(x,dict):
        v=x.get('close_dollars', x.get('close'))
        if v is None: return None
        v=float(v); return v/100 if v>1.0001 and 'close_dollars' not in x else v
    return None
def candles(series,t,a,b):
    f=os.path.join(C,f'cd_{t}.json')
    if os.path.exists(f): return json.load(open(f))
    d=get(f'{B}/series/{series}/markets/{t}/candlesticks?start_ts={a}&end_ts={b}&period_interval=60')
    cs=[{'ts':c['end_period_ts'],'bid':cval(c.get('yes_bid')),'ask':cval(c.get('yes_ask')),'vol':c.get('volume')} for c in d.get('candlesticks',[])]
    json.dump(cs,open(f,'w')); time.sleep(0.08); return cs
def at(cs,T):
    best=None
    for c in cs:
        if c['ts']<=T and c['bid'] is not None and c['ask'] is not None and c['ask']>0: best=c
    if not best or best['ask']-best['bid']>0.06 or best['bid']<=0: return None
    if T-best['ts']>3*3600: return None
    return best
rows=[]
for S,sp in (('KXNBAGAME','NBA'),('KXNHLGAME','NHL'),('KXNFLGAME','NFL')):
    ms=markets(S); ev={}
    for m in sorted(ms,key=lambda m:m['ticker']):
        if m.get('result') not in ('yes','no'): continue
        ev.setdefault(m['event_ticker'],m)
    for e,m in ev.items():
        occ=iso(m['occurrence_datetime']); tip=occ-dt.timedelta(hours=3)
        gd=tip.astimezone(PT).date()
        if not (dt.date(2026,11,1)<=gd<=dt.date(2026,11,28)): continue
        T=int(tip.timestamp())
        cs=candles(S,m['ticker'],T-26*3600,T)
        c0,c1,cc=at(cs,T-24*3600),at(cs,T-6*3600),at(cs,T-1800)
        if not(c0 and c1 and cc): continue
        y=1 if m['result']=='yes' else 0
        mid=lambda c:(c['bid']+c['ask'])/2
        rows.append(dict(sp=sp,t=m['ticker'],gd=str(gd),wd=gd.weekday(),y=y,p0=mid(c0),p1=mid(c1),pc=mid(cc),a1=c1['ask'],b1=c1['bid'],ac=cc['ask'],bc=cc['bid']))
print('rows',len(rows),{s:sum(r['sp']==s for r in rows) for s in ('NBA','NHL','NFL')},file=sys.stderr)
fee=lambda a:0.07*a*(1-a)
def slope(xs,ys):
    n=len(xs)
    if n<5: return float('nan')
    mx=sum(xs)/n;my=sum(ys)/n;vx=sum((x-mx)**2 for x in xs)
    return sum((x-mx)*(y-my) for x,y in zip(xs,ys))/vx if vx>0 else float('nan')
def stats(rs):
    m=[r['p1']-r['p0'] for r in rs]; rr=[r['pc']-r['p1'] for r in rs]; ex=[r['y']-r['p1'] for r in rs]
    fp=[]
    for r in rs:
        mv=r['p1']-r['p0']
        if abs(mv)<0.05: continue
        if mv>0: a=1-r['b1']; ys=1-r['y']   # fade an up-move: buy NO at 1-bid
        else: a=r['a1']; ys=r['y']
        fp.append(ys-a-fee(a))
    br1=sum((r['y']-r['p1'])**2 for r in rs)/max(1,len(rs)); brc=sum((r['y']-r['pc'])**2 for r in rs)/max(1,len(rs))
    return dict(n=len(rs),slope_r_on_m=slope(m,rr),slope_ex_on_m=slope(m,ex),fade_n=len(fp),fade_pnl=(sum(fp)/len(fp) if fp else float('nan')),brier_gain_close=br1-brc)
def boot(rs,key,B=2000):
    random.seed(1); ds=sorted(set(r['gd'] for r in rs)); by={d:[r for r in rs if r['gd']==d] for d in ds}; v=[]
    for _ in range(B):
        s=[x for d in random.choices(ds,k=len(ds)) for x in by[d]]
        q=stats(s)[key]
        if q==q: v.append(q)
    v.sort(); return [round(v[int(.025*len(v))],4),round(v[int(.975*len(v))-1],4)] if v else None
res={}
for name,f in (('ALL',lambda r:True),('NBA',lambda r:r['sp']=='NBA'),('NHL',lambda r:r['sp']=='NHL'),('NFL',lambda r:r['sp']=='NFL')):
    for sp,g in (('train',lambda r:r['gd']<='2026-11-17'),('test',lambda r:r['gd']>'2026-11-17'),('all',lambda r:True)):
        rs=[r for r in rows if f(r) and g(r)]
        if len(rs)<10: continue
        st=stats(rs); st={k:(round(v,4) if isinstance(v,float) else v) for k,v in st.items()}
        for k in ('slope_r_on_m','slope_ex_on_m','fade_pnl','brier_gain_close'): st[k+'_ci']=boot(rs,k)
        res[f'{name}_{sp}']=st
nba=[r for r in rows if r['sp']=='NBA']
for lab,f in (('weekend',lambda r:r['wd']>=4),('weekday',lambda r:r['wd']<4)):
    rs=[r for r in nba if f(r)]; res['NBA_sharpen_'+lab]=dict(n=len(rs),brier_gain_close=round(stats(rs)['brier_gain_close'],5),ci=boot(rs,'brier_gain_close'))
json.dump(dict(rows=rows,res=res),open(os.path.join(os.path.dirname(__file__),'exp25_scout46_results.json'),'w'),indent=1)
for k,v in res.items(): print(k,v)
