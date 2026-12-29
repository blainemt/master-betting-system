import json, re, math, collections
import numpy as np, pandas as pd
ROOT='/workspace/master-betting'; R=ROOT+'/research/'
SEED=20261203; B=2000
FEE=lambda a: 0.07*a*(1-a)

def sport_of(series):
    s=series.upper()
    for p,n in (('KXNCAAMB','cbb'),('KXNCAAF','cfb'),('KXNBA','nba'),('KXNHL','nhl'),('KXNFL','nfl')):
        if s.startswith(p): return n
    return 'other'
def mgroup(series):
    s=series.upper()
    if 'TEAMTOTAL' in s: return 'team_total'
    if s.endswith('TOTAL') or '1HTOTAL' in s: return 'total'
    if 'SPREAD' in s: return 'spread'
    if s.endswith('GAME') or s.endswith('1H'): return 'moneyline'
    return 'prop'
def gametoken(t):
    p=t.split('-'); return p[1] if len(p)>1 else t
def gdate(t):
    m=re.match(r'[A-Z0-9]+-(\d\d[A-Z]{3}\d\d)',t); return m.group(1) if m else None
def band(a): return min(int(math.floor(round(a*100,6)/5)),19)

def load_P(first=False):
    latest={}
    for l in open(ROOT+'/data/real_kalshi_combos.jsonl'):
        r=json.loads(l)
        if r.get('row_type')=='leg_grades': latest[r['ticker']]=r
    u=collections.OrderedDict()
    for t,r in latest.items():
        for l in r['legs']: u.setdefault((l['market_ticker'],l['side']),[]).append(l)
    rows=[]
    for (tk,sd),ls in u.items():
        out=[x['outcome'] for x in ls if x['outcome'] in('hit','miss')]
        def agg(key):
            v=[x[key] for x in ls if x.get(key) is not None]
            if not v: return np.nan
            return v[0] if first else float(np.mean(v))
        srcs=sorted({str(x.get('model_source')) for x in ls if x.get('model_source')})
        rows.append(dict(ticker=tk,side=sd,series=ls[0]['series'],y=(np.nan if not out else float(out[0]=='hit')),
            model_p=agg('model_p'),p_cal=agg('p_cal'),ask=agg('side_ask'),src='P',model_source=' | '.join(srcs) or 'NONE',n_tickets=len(ls)))
    return pd.DataFrame(rows)
def load_T():
    res={}
    for f in (R+'forward_tracker/results.jsonl',R+'market_scout/sweep17_settlements.jsonl'):
        for l in open(f):
            try: x=json.loads(l); res[x['ticker']]=x.get('result')
            except: pass
    last={}
    for l in open(R+'forward_tracker/log.jsonl'):
        r=json.loads(l)
        k=(r['ticker'],r['side'])
        if r['logged_at']<r['tip'] and (k not in last or r['logged_at']>last[k]['logged_at']): last[k]=r
    rows=[]
    for (tk,sd),r in last.items():
        rs=res.get(tk)
        rows.append(dict(ticker=tk,side=sd,series=tk.split('-')[0],y=(float(rs==sd) if rs in('yes','no') else np.nan),
            model_p=r['model_p'],p_cal=r['cal_p'],ask=r['ask'],src='T',model_source='tracker:'+str(r.get('model_version'))[:30],n_tickets=1))
    return pd.DataFrame(rows)
def prep(df):
    df=df.copy()
    df['sport']=df.series.map(sport_of); df['mg']=df.series.map(mgroup)
    df['game']=df.sport+'|'+df.ticker.map(gametoken); df['gdate']=df.ticker.map(gdate)
    df['band']=[band(a) if a==a and 0<a<1 else -1 for a in df.ask]
    df['stratum']=df.sport+'|'+df.series+'|'+df.side+'|'+df.band.astype(str)
    df['ret']=df.y-df.ask-df.ask*(1-df.ask)*0.07
    return df
def pooled(first=False):
    P=prep(load_P(first)); T=prep(load_T())
    k=set(zip(P.ticker,P.side))
    T2=T[[ (a,b) not in k for a,b in zip(T.ticker,T.side)]]
    return P,T,pd.concat([P,T2],ignore_index=True)
def elig(df,score='model_p'):
    d=df[df[score].notna() & df.y.notna() & (df.ask>0)&(df.ask<1)].reset_index(drop=True)
    return d

class Pairs:
    """pair structure for weighted stratified AUC on a fixed leg set"""
    def __init__(self,d,scores):
        self.d=d; self.n=len(d); self.scores=scores
        I=[];J=[]
        for s,g in d.groupby('stratum'):
            h=g.index[g.y==1].values; m=g.index[g.y==0].values
            if len(h)==0 or len(m)==0: continue
            I.append(np.repeat(h,len(m))); J.append(np.tile(m,len(h)))
        self.I=np.concatenate(I) if I else np.array([],int); self.J=np.concatenate(J) if J else np.array([],int)
        self.C={}
        for sc in scores:
            v=d[sc].values; a=v[self.I]; b=v[self.J]
            self.C[sc]=(a>b)+0.5*(a==b)
        codes,uniq=pd.factorize(d.game); self.gcode=codes; self.ng=len(uniq)
    def auc(self,sc,W=None):
        if W is None: w=np.ones(self.n)
        else: w=W[self.gcode]
        ww=w[self.I]*w[self.J]; den=ww.sum()
        return float((ww*self.C[sc]).sum()/den) if den>0 else np.nan
def boot_W(ng,rng):
    return np.bincount(rng.integers(0,ng,ng),minlength=ng).astype(float)

def auc_boot(d,scores,diffs=()):
    """returns dict of point/CI per score, and for diffs [(a,b)] -> auc_a-auc_b"""
    P=Pairs(d,scores); rng=np.random.default_rng(SEED)
    out={'n':int(P.n),'games':int(P.ng),'pairs':int(len(P.I)),'hits':int(d.y.sum())}
    pt={s:P.auc(s) for s in scores}; bs={s:[] for s in scores}; bd={x:[] for x in diffs}
    if len(P.I)==0: return out
    for _ in range(B):
        W=boot_W(P.ng,rng)
        v={s:P.auc(s,W) for s in scores}
        for s in scores: bs[s].append(v[s])
        for a,b in diffs: bd[(a,b)].append(v[a]-v[b])
    for s in scores:
        x=np.array(bs[s]); out[s]=dict(auc=round(pt[s],4),lo=round(float(np.nanpercentile(x,2.5)),4),hi=round(float(np.nanpercentile(x,97.5)),4),
            p_le_half=float((1+np.sum(x<=0.5))/(B+1)))
    for a,b in diffs:
        x=np.array(bd[(a,b)]); out[f'{a}-{b}']=dict(diff=round(pt[a]-pt[b],4),lo=round(float(np.nanpercentile(x,2.5)),4),hi=round(float(np.nanpercentile(x,97.5)),4),
            p_le_0=float((1+np.sum(x<=0))/(B+1)))
    return out

def topbottom(d):
    d=d.copy(); d['diff']=d.model_p-d.ask; d['half']=''
    for s,g in d.groupby('stratum'):
        if len(g)<4: continue
        g=g.sort_values(['diff','ticker'],kind='stable'); n=len(g); h=n//2
        d.loc[g.index[:h],'half']='bot'; d.loc[g.index[n-h:],'half']='top'
    e=d[d.half!=''].reset_index(drop=True)
    codes,uniq=pd.factorize(e.game); rng=np.random.default_rng(SEED)
    def stat(w):
        ww=w[codes]; t=(e.half=='top').values; b=~t
        mt=(ww[t]*e.ret.values[t]).sum()/ww[t].sum(); mb=(ww[b]*e.ret.values[b]).sum()/ww[b].sum()
        return mt,mb,mt-mb
    pt=stat(np.ones(len(uniq))); bs=np.array([stat(boot_W(len(uniq),rng)) for _ in range(B)])
    ci=lambda i:[round(float(np.percentile(bs[:,i],2.5)),4),round(float(np.percentile(bs[:,i],97.5)),4)]
    return dict(n=len(e),games=len(uniq),top_ret=round(pt[0],4),top_ci=ci(0),bot_ret=round(pt[1],4),bot_ci=ci(1),diff=round(pt[2],4),diff_ci=ci(2),
        top_hit=round(float(e[e.half=='top'].y.mean()),4),bot_hit=round(float(e[e.half=='bot'].y.mean()),4),
        top_ask=round(float(e[e.half=='top'].ask.mean()),4),bot_ask=round(float(e[e.half=='bot'].ask.mean()),4))
