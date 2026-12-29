import json,pickle,re,unicodedata,datetime as dt,math
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
nba,nbh=pickle.load(open('hist_logs.pkl','rb'))
def norm(s):
    s=unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z]','',s)
C=json.load(open('candles_1m.json')); D=json.load(open('now_2126.json'))
def price_prob(yb,ya,last,side):
    ymid=None
    if yb is not None and ya is not None:
        if yb>0 and ya>0 and ya<1: ymid=(yb+ya)/2
        elif yb<=0 and 0<ya<=0.20:
            ymid = last if (last and 0<last<=ya) else ya/2
        elif ya>=1 and yb>=0.95: ymid=(yb+1)/2
    if ymid is None and last and last>0: ymid=last
    if ymid is None: return None
    return ymid if side=='yes' else 1-ymid
def state(lt,T):
    best=None
    for c in C[lt]['body'].get('candlesticks',[]):
        if c['end_period_ts']<=T: best=c
        else: break
    if best is None:
        cs=C[lt]['body'].get('candlesticks',[]); best=cs[0] if cs else None
    return best
f=lambda v: float(v) if v not in (None,'') else None
T=int(dt.datetime(2026,12,15,17,27,tzinfo=PT).timestamp())
def hist_nba(player,thr):
    g=nba.get(norm(player),{})
    vals=[v[1] for v in g.values() if v[0] and v[0][:10] < '2026-12-15' or (v[0] and v[0][:10]=='2026-12-15' and v[0][11:13]<'20')]
    # exclude games starting Dec 15 evening: date is UTC; Dec 15 games start >= 2026-12-15T23:00Z? use date < 2026-12-15T20:00Z
    vals=[v[1] for v in g.values() if v[0] and v[0] < '2026-12-15T20']
    n=len(vals)
    if n==0: return None
    k=sum(1 for x in vals if x<thr)
    return n,k,sum(vals)/n
def hist_nhl(player,team,thr):
    parts=player.split()
    fi=norm(parts[0])[0]; last=norm(''.join(parts[1:]))
    cands=[]
    for (nm,ab),g in nbh.items():
        # nm like 'dstrome' : first initial + last
        if ab==team and nm[:1]==fi and nm[1:]==last:
            cands.append(g)
    if len(cands)!=1:
        # fallback last name only
        cands=[g for (nm,ab),g in nbh.items() if ab==team and nm.endswith(last)]
    if len(cands)!=1: return None
    vals=[v[1] for v in cands[0].values() if v[0] and v[0] < '2026-12-15' and v[1] is not None]
    n=len(vals)
    if n==0: return None
    k=sum(1 for x in vals if x<thr)
    return n,k,sum(vals)/n
out={}
for tk,c in D['combos'].items():
    name=tk[-6:]
    print('\n###',name)
    pm=1; ph=1; ph_s=1; nmiss=0
    rows=[]
    for s in c['mve_selected_legs']:
        lt=s['market_ticker']; m=D['legs'].get(lt) or {}
        title=m.get('yes_sub_title') or ''
        mm=re.match(r'(.+): (\d+)\+',title)
        b=state(lt,T)
        yb=f(b['yes_bid'].get('close_dollars')); ya=f(b['yes_ask'].get('close_dollars')); pr=b.get('price',{}); last=f(pr.get('close_dollars',pr.get('previous_dollars')))
        pmk=price_prob(yb,ya,last,s['side'])
        h=None
        if mm and s['side']=='no':
            player=mm.group(1); thr=int(mm.group(2))
            game=lt.split('-')[1][7:]
            team=lt.split('-')[2][:3]
            if lt.startswith('KXNBA'):
                h=hist_nba(player,thr)
            elif lt.startswith('KXNHL'):
                h=hist_nhl(player,team,thr)
        if pmk: pm*=pmk
        if h:
            n,k,avg=h
            raw=k/n; sm=(k+ 10*(pmk or 0.9))/(n+10)  # shrink toward market with 10 games prior
            ph*=raw; ph_s*=sm
        else:
            nmiss+=1
            if pmk: ph*=pmk; ph_s*=pmk
        rows.append((lt,s['side'],title,pmk,h))
        print(f"  {lt[16:]:36s} {s['side']:3s} {title:28s} mkt {pmk if pmk is None else round(pmk,3)} hist {None if not h else (h[0],h[1],round(h[1]/h[0],3),round(h[2],2))}")
    print(f'  market mid product {pm*100:.3f}% | hist raw product {ph*100:.3f}% | hist shrunk-to-market product {ph_s*100:.3f}% | legs without hist {nmiss}')
    out[name]=rows
json.dump(out,open('hist_rates.json','w'),indent=1)
