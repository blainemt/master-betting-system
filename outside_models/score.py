"""Independent grading, normal-margin CLV, clustered inference, holdout tests."""
import math
import random
import statistics
from collections import defaultdict

SD={'nfl':13.5,'cfb':16.,'nba':12.5}

def grade(margin,line):
    v=margin+line
    return 'win' if v>0 else 'loss' if v<0 else 'push'

def implied(price):return 100/(price+100) if price>0 else -price/(100-price)
def profit(result,price=-110,prob=None):
    return (1/prob-1 if prob is not None else price/100 if price>0 else 100/-price) if result=='win' else -1 if result=='loss' else 0

def clv_prob(posted,close,league='nfl',no_vig=.5):
    if posted==close:return no_vig
    sd=SD[league];cdf=lambda x:.5*(1+math.erf((x+close)/(sd*math.sqrt(2))))
    threshold=-posted
    if float(posted).is_integer():
        lose=cdf(threshold-.5);win=1-cdf(threshold+.5)
    else:
        # Integer score margins: half-line tickets have no push.
        lose=cdf(math.floor(threshold)+.5);win=1-lose
    return win/(win+lose)

def bootstrap(rows,metric,reps=5000):
    groups=defaultdict(list)
    for r in rows:groups[r['event_id']].append(r)
    if not groups:return None
    clusters=list(groups.values());rng=random.Random(20261021);values=[]
    for _ in range(reps):
        v=metric([r for g in rng.choices(clusters,k=len(clusters)) for r in g])
        if v is not None and math.isfinite(v):values.append(v)
    if not values:return None
    values.sort();return [values[int(.025*(len(values)-1))],values[int(.975*(len(values)-1))]]

def mean(values):
    values=[v for v in values if v is not None];return sum(values)/len(values) if values else None

def value_add(rows,allow_announced_model=True):
    rows=sorted([r for r in rows if r.get('model_line') is not None and (r.get('model_proof_tier','').startswith('A_') or allow_announced_model and r.get('model_proof_tier')=='B_week_announced') and r.get('close_line') is not None and r.get('result') in ('win','loss')],key=lambda r:r['start_utc'])
    dates=sorted({r['start_utc'][:10] for r in rows})
    if len(dates)<2:return {'n':len(rows),'status':'underpowered; no chronological holdout'}
    boundary=dates[len(dates)//2];train=[r for r in rows if r['start_utc'][:10]<boundary];test=[r for r in rows if r['start_utc'][:10]>=boundary]
    def pm(r):return clv_prob(r['line'],r['close_line'],r['league'],r.get('close_nv',.5))
    def logit(p):return math.log(max(1e-9,p)/max(1e-9,1-p))
    def logistic(x):return 1/(1+math.exp(-max(-35,min(35,x))))
    def signal(r):return r['close_line']-r['model_line']
    beta=0.
    for _ in range(50):
        gradient=sum(signal(r)*(logistic(logit(pm(r))+beta*signal(r))-(r['result']=='win')) for r in train)
        curvature=sum(signal(r)**2*(p:=logistic(logit(pm(r))+beta*signal(r)))*(1-p) for r in train)
        if curvature<1e-8:break
        step=gradient/curvature;beta=max(-10,min(10,beta-step))
        if abs(step)<1e-8:break
    def loss(p,y):return -math.log(max(1e-12,p if y else 1-p))
    out={'n_train':len(train),'n_test':len(test),'boundary':boundary,'beta':beta,'status':'underpowered' if len(test)<200 else 'exploratory historical test','methods':{}}
    signed=[signal(r)*(1 if r['result']=='win' else -1) for r in train]
    separated=not signed or all(s>=0 for s in signed) or all(s<=0 for s in signed)
    out['fit_status']='no finite beta estimate (separated training sample)' if separated or abs(beta)>=9.999 else 'fitted'
    for name,w in [('recalibrated',None),('shrink_0.1',.1),('shrink_0.25',.25),('shrink_0.5',.5)]:
        if w is None and out['fit_status']!='fitted':continue
        observations=[]
        for r in test:
            market=pm(r);capper=clv_prob(r['line'],r['model_line'],r['league']);p=logistic(logit(market)+beta*signal(r)) if w is None else market+w*(capper-market);y=r['result']=='win'
            observations.append(dict(event_id=r['event_id'],delta=loss(p,y)-loss(market,y),brier=(p-y)**2-(market-y)**2,market_ll=loss(market,y),blend_ll=loss(p,y)))
        metric=lambda rs:mean([r['delta'] for r in rs])
        out['methods'][name]={'delta_logloss':metric(observations),'ci':bootstrap(observations,metric),'delta_brier':mean([r['brier'] for r in observations]),'market_logloss':mean([r['market_ll'] for r in observations]),'blend_logloss':mean([r['blend_ll'] for r in observations])}
    return out

def summarize(rows,allow_announced_model=True):
    graded=[r for r in rows if r.get('result') in ('win','loss','push')]
    metrics={
      'hit_rate':lambda rs:mean([float(r['result']=='win') for r in rs if r['result']!='push']),
      'break_even':lambda rs:mean([r.get('posted_price_prob') or implied(-110) for r in rs if r['result']!='push']),
      'roi_real':lambda rs:mean([profit(r['priced_result'],prob=r['entry_prob']) for r in rs if r.get('entry_prob') is not None]),
      'roi_minus110':lambda rs:mean([profit(r['result']) for r in rs]),
      'roi_close':lambda rs:mean([r['close_profit'] for r in rs if r.get('close_profit') is not None]),
      'clv_points':lambda rs:mean([r['line']-r['close_line'] for r in rs if r.get('close_line') is not None]),
      'clv_prob':lambda rs:mean([r['clv_prob'] for r in rs if r.get('clv_prob') is not None]),
      'clv_beat_rate':lambda rs:mean([float(r['clv_prob']>.5+1e-12) for r in rs if r.get('clv_prob') is not None]),
      'juke_clv':lambda rs:mean([r['kickoff_prob']-r['entry_prob'] for r in rs if r.get('kickoff_prob') is not None])}
    out={'n':len(graded),'w':sum(r['result']=='win' for r in graded),'l':sum(r['result']=='loss' for r in graded),'p':sum(r['result']=='push' for r in graded),'n_closing':sum(r.get('close_line') is not None for r in graded),'n_real_price':sum(r.get('entry_prob') is not None for r in graded),'assumed_price':sum(r.get('assumed_price',True) for r in graded),'publisher_mismatches':sum(r.get('publisher_mismatch',False) for r in graded)}
    # One resampling pass per metric uses the same fixed event draws.
    for name,fn in metrics.items():out[name]=fn(graded);out[name+'_ci']=bootstrap(graded,fn) if out[name] is not None else None
    out['value_add']=value_add(graded,allow_announced_model);return out
