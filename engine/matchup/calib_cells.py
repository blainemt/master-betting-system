"""Research-only chronological calibration candidates. No serving hook is installed."""
import math
import os
from datetime import date, datetime, timezone
from statistics import median
import numpy as np

FLAGS = ('CALIB_CELL_SHRINK', 'CONSENSUS_RESIDUAL', 'SHARP_SOFT_FEATURE', 'OOS_STACK')
LIVE_FROM = '2026-10-31'


def enabled(flag):
    if flag not in FLAGS:
        raise ValueError(flag)
    return os.getenv(flag, '0').lower() in {'1', 'true', 'on', 'yes'}


def stamp(value):
    d = datetime.fromisoformat(value.replace('Z', '+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def earlier(rows, day, cutoff):
    return [r for r in rows if r['date'] < day and r.get('graded_at')
            and stamp(r['graded_at']) < stamp(cutoff)]


def tier(p):
    return '85+' if p >= .85 else '70-85' if p >= .70 else '60-70' if p >= .60 else '<60'


def decay(r, day, half_life=30):
    return 2 ** (-(date.fromisoformat(day)-date.fromisoformat(r['date'])).days/half_life)


def pooled_residual(train, row, half_life=30):
    residual = 0.
    subset = train
    for fields, prior in [((), 200), (('market',), 100),
                          (('market', 'side'), 75), (('market', 'side', 'tier'), 50)]:
        subset = [r for r in train if all((tier(r['p']) == tier(row['p']) if f == 'tier'
                                         else r[f] == row[f]) for f in fields)]
        weights = [decay(r, row['date'], half_life) for r in subset]
        residual = (prior*residual + sum(w*(r['y']-r['p']) for r,w in zip(subset,weights)))/(prior+sum(weights))
    return max(-.15, min(.15, residual))


def cell_predict(train, row, mode='cell'):
    p = row['p']
    d = pooled_residual(train,row,3 if mode == 'recency' else 30)
    if mode == 'tail' and p < .70:
        return p
    if mode == 'cap':
        if p < .85:
            return p
        rs = [r for r in train if r['market']==row['market'] and r['side']==row['side'] and r['p']>=.85]
        ws = [decay(r,row['date']) for r in rs]
        mu = sum(w*r['p'] for w,r in zip(ws,rs))/sum(ws) if sum(ws) else p
        return min(p,mu+d)
    return max(.000001,min(.999999,p+d))


def beta_fit(train, day):
    p=np.clip([r['p'] for r in train],1e-6,1-1e-6)
    X=np.column_stack((np.log(p),-np.log1p(-p),np.ones(len(p))))
    y=np.array([r['y'] for r in train]);w=np.array([decay(r,day) for r in train])
    prior=np.array([1.,1.,0.]);b=prior.copy()
    for _ in range(25):
        q=1/(1+np.exp(-np.clip(X@b,-30,30)))
        g=X.T@(w*(q-y))+50*(b-prior)
        H=X.T@((w*q*(1-q))[:,None]*X)+50*np.eye(3)
        step=np.linalg.solve(H,g);b-=step;b[:2]=np.maximum(0,b[:2])
        if max(abs(step))<1e-8:break
    return b


def beta_predict(train, rows):
    parent=beta_fit(train,rows[0]['date']);cache={};out=[]
    for r in rows:
        key=(r['market'],r['side'])
        if key not in cache:
            sub=[x for x in train if (x['market'],x['side'])==key]
            n=sum(decay(x,r['date']) for x in sub)
            cache[key]=(100*parent+n*beta_fit(sub,r['date']))/(100+n) if sub else parent
        p=min(.999999,max(.000001,r['p']));b=cache[key]
        z=b@[math.log(p),-math.log1p(-p),1]
        out.append(float(1/(1+math.exp(-max(-30,min(30,z))))))
    return out


def american(price):
    if isinstance(price,bool):return None
    try:price=float(price)
    except (TypeError,ValueError):return None
    if not math.isfinite(price) or abs(price)<100:return None
    return -price/(100-price) if price<0 else 100/(price+100)


def consensus(quotes, row):
    """Exact-strike two-sided pairs only; reject future/stale or mismatched pair times."""
    pairs={}
    if not isinstance(row.get('line'),(int,float)) or row['line'] % 1 != .5:
        return dict(consensus=None,n_books=0,books={},sharp=None,soft=None)
    for q in quotes or []:
        if q.get('line') != row['line'] or q.get('selection') not in ('over','under'):continue
        ts=q.get('captured_at')
        if not ts:continue
        age=(stamp(row['capture'])-stamp(ts)).total_seconds()
        if not 0<=age<=21600:continue
        p=american(q.get('price'))
        if p is None:continue
        key=(str(q.get('book','')).lower(),ts)
        pairs.setdefault(key,{})[q['selection']]=p
    books={}
    for (book,ts),sides in sorted(pairs.items(),key=lambda kv:stamp(kv[0][1])):
        if book and len(sides)==2:
            books[book]=sides[row['side']]/sum(sides.values())
    sharp=[p for b,p in books.items() if b in ('pinnacle','fanduel')]
    soft=[p for b,p in books.items() if b not in ('pinnacle','fanduel')]
    return dict(consensus=median(books.values()) if len(books)>=2 else None,
                n_books=len(books),books=books,
                sharp=median(sharp) if sharp else None,
                soft=median(soft) if len(soft)>=2 else None)


def loss(y,p):
    p=max(1e-6,min(1-1e-6,p))
    return -y*math.log(p)-(1-y)*math.log1p(-p)


def blend_predict(train, rows, mode):
    keys=('p','consensus') if mode=='consensus' else ('p','raw_p','m')
    valid=lambda r:all(isinstance(r.get(k),(int,float)) and 0<=r[k]<=1 for k in keys)
    train=[r for r in train if valid(r)];rows=[r for r in rows if valid(r)]
    if len(train)<100 or len({r['event_id'] for r in train})<10:return [],None
    weights=[(a/4,1-a/4) for a in range(5)] if mode=='consensus' else [(a/4,b/4,(4-a-b)/4) for a in range(5) for b in range(5-a)]
    # Tie-break toward the incumbent; fixed convex grid, no test-outcome access.
    best=min(weights,key=lambda w:(sum(decay(r,rows[0]['date'])*loss(r['y'],sum(v*r[k] for v,k in zip(w,keys))) for r in train),-w[0])) if rows else weights[-1]
    n=sum(decay(r,rows[0]['date']) for r in train) if rows else 0
    best=tuple((n*w+(100 if j==0 else 0))/(n+100) for j,w in enumerate(best))
    return [dict(r,q=sum(v*r[k] for v,k in zip(best,keys))) for r in rows],best


def stat_blend_predict(train, rows):
    base, parent = blend_predict(train, rows, 'stack')
    if parent is None:return [],None
    keys=('p','raw_p','m');out=[];params={}
    for market in sorted({r['market'] for r in base}):
        sub=[r for r in train if r['market']==market and all(isinstance(r.get(k),(int,float)) and 0<=r[k]<=1 for k in keys)]
        tests=[r for r in base if r['market']==market]
        if sub:
            weights=[(a/4,b/4,(4-a-b)/4) for a in range(5) for b in range(5-a)]
            best=min(weights,key=lambda w:(sum(decay(r,tests[0]['date'])*loss(r['y'],sum(v*r[k] for v,k in zip(w,keys))) for r in sub),-w[0]))
            n=sum(decay(r,tests[0]['date']) for r in sub)
            w=tuple((n*v+100*u)/(n+100) for v,u in zip(best,parent))
        else:w=parent
        params[market]=w
        out.extend(dict(r,q=sum(v*r[k] for v,k in zip(w,keys))) for r in tests)
    return out,params
