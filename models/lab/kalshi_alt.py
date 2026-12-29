"""Frozen Addendum A probability and selection functions; paper only."""
import hashlib
import json
import math
import statistics
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from models.harness import norm_name

ARTIFACT=Path(__file__).parent/'artifacts/kalshi_alt_dispersion.json'

def fee(p):
    p=Decimal(str(p))
    if not 0<p<1:raise ValueError('executable ask required')
    return float((Decimal('0.07')*p*(1-p)*100).to_integral_value(rounding=ROUND_CEILING)/100)

def fit_dispersion(actual,lines,probs):
    """Conditional NB MLE: solve each mean from its closing-line no-vig anchor.
    Vary only dispersion, preserving heterogeneity between players and main lines.
    """
    import numpy as np
    from scipy.optimize import minimize_scalar
    from scipy.special import betainc, gammaln
    y=np.asarray(actual,dtype=float);k=np.floor(lines).astype(int)+1;p=np.asarray(probs,dtype=float)
    if len(y)<2 or np.any(y<0) or np.any(y!=np.floor(y)) or np.any(k<1) or np.any((p<=0)|(p>=1)):
        raise ValueError('invalid counting outcomes/anchors')
    def loss(log_r):
        r=np.exp(log_r)
        # SF(k-1)=I_(mu/(r+mu))(k,r); solve vectorized in success-probability space.
        lo=np.zeros(len(y));hi=np.ones(len(y))
        for _ in range(44):
            q=(lo+hi)/2;below=betainc(k,r,q)<p
            lo=np.where(below,q,lo);hi=np.where(below,hi,q)
        q=(lo+hi)/2
        ll=gammaln(y+r)-gammaln(r)-gammaln(y+1)+r*np.log1p(-q)+y*np.log(q)
        return -float(np.sum(ll))
    fit=minimize_scalar(loss,bounds=(math.log(.02),math.log(1e6)),method='bounded',options={'xatol':1e-7})
    if not fit.success:raise ValueError('dispersion optimizer failed')
    return float(math.exp(fit.x))

def fit_artifact(db,root=None):
    """Read-only cached box joins through odds_hist.eval; no return/price-edge analysis."""
    import os
    from collections import defaultdict
    from odds_hist.eval import contracts,STATS,devig
    root=Path(root or os.environ.get('MB_DATA_DIR','/workspace/master-betting/data'))
    params={};coverage={};digest=hashlib.sha256()
    for sport,lg in (('basketball_nba','nba'),('icehockey_nhl','nhl')):
        _,rows,_=contracts(db,root,sport,list(STATS[lg]),'2023-07-01','2025-06-30',include_quotes=True,include_pushes=True)
        groups=defaultdict(list)
        for row in rows:
            year=int(row['date'][:4])-(int(row['date'][5:7])<7)
            if year not in (2023,2024):continue
            quotes=row['quotes'];pin=[q for q in quotes if q['book'].lower()=='pinnacle']
            prob=statistics.median(devig(q['over_price'],q['under_price']) for q in (pin or quotes))
            item=dict(actual=row['actual'],line=row['line'],p=prob,date=row['date'],gid=row['gid'],pid=row['pid'])
            groups[lg+'|PROP:'+row['market']+'|'+bucket(row['line'])].append(item)
        for key,rs in sorted(groups.items()):
            rs.sort(key=lambda r:(r['date'],r['gid'],r['pid']))
            digest.update(json.dumps([key,rs],sort_keys=True).encode())
            if len(rs)<2:continue
            params[key]=dict(dispersion=fit_dispersion([r['actual'] for r in rs],[r['line'] for r in rs],[r['p'] for r in rs]),n=len(rs),games=len({r['gid'] for r in rs}),seasons=[2023,2024],season_end='2025-06-30',first_date=min(r['date'] for r in rs),last_date=max(r['date'] for r in rs))
        coverage[lg]=dict(joined_main_contracts=sum(len(v) for v in groups.values()),markets=sorted({r['market'] for r in rows}))
    payload=dict(version=2,source='odds_hist.eval.contracts/outcomes: cached box scores + closing main lines',training_seasons=[2023,2024],valid_from='2026-07-01',fit_rule='conditional NB maximum likelihood; mean solved to closing main-line anchor; fixed 10-unit main-line buckets',source_sha256=digest.hexdigest(),coverage=coverage,parameters=params,unavailable_markets=['nba PRA/PA','nhl goals/saves: no historical main-line contracts in odds_hist.db'])
    payload['sha256']=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    ARTIFACT.parent.mkdir(parents=True,exist_ok=True);ARTIFACT.write_text(json.dumps(payload,indent=2)+'\n')
    return payload

def artifact():
    value=json.loads(ARTIFACT.read_text());digest=value.pop('sha256')
    if hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()!=digest:raise ValueError('dispersion artifact corrupted')
    value['sha256']=digest
    return value

def bucket(line):return str(int(float(line)//10)*10)+':'+str(int(float(line)//10)*10+10)

def fair_probability(league,market,line,main,p,dispersion=None,total_mean=None):
    """Returns P(over) or P(team covers), fitted sd. NB uses > half-line = >= integer threshold."""
    from scipy.optimize import brentq
    from scipy.stats import nbinom, norm, poisson, skellam
    if not 0<p<1:raise ValueError('anchor probability')
    if market.startswith('PROP:'):
        if dispersion is None or dispersion<=0:raise ValueError('unavailable earlier-season dispersion')
        r=dispersion
        def sf(x,mu):return float(nbinom.sf(math.floor(x),r,r/(r+mu)))
        hi=max(100,main*4)
        while sf(main,hi)<p:hi*=2
        mu=brentq(lambda mu:sf(main,mu)-p,1e-9,hi)
        return sf(line,mu),math.sqrt(mu+mu*mu/r)
    if league=='nhl':
        if market=='TOTAL':
            mu=brentq(lambda mu:poisson.sf(math.floor(main),mu)-p,1e-8,100)
            return float(poisson.sf(math.floor(line),mu)),math.sqrt(mu)
        if total_mean is None:raise ValueError('NHL Skellam requires moneyline and total anchors')
        # main and line are signed handicaps. P(margin > -handicap).
        home=brentq(lambda mu:skellam.sf(math.floor(-main),mu,total_mean-mu)-p,1e-6,total_mean-1e-6)
        return float(skellam.sf(math.floor(-line),home,total_mean-home)),math.sqrt(total_mean)
    sd={'nba':{'SPREAD':12.5,'TOTAL':18},'nfl':{'SPREAD':13.5,'TOTAL':10}}[league][market]
    threshold=-main if market=='SPREAD' else main
    mu=threshold+sd*norm.ppf(p)
    return float(norm.sf(((-line if market=='SPREAD' else line)-mu)/sd)),sd

def probability(price):return 100/(price+100) if price>0 else -price/(100-price)

def anchor(quotes,market,player,selection,decision):
    """Latest paired same-capture two-sided quote per book. Pinnacle else median >=2 books."""
    from recorder.schedule import utc
    chosen={}
    for q in sorted(quotes,key=lambda q:(q['fetched_at'],q.get('id',0)),reverse=True):
        if q['market']!=market or norm_name(q.get('player') or '')!=norm_name(player):continue
        book=q.get('book',q.get('source'))
        if book in ('Kalshi','DraftKings','Dabble','Underdog','PrizePicks','DK Pick6'):continue
        age=(utc(decision)-utc(q['fetched_at'])).total_seconds()
        if not 0<=age<=120 or q.get('price') is None:continue
        chosen.setdefault(book,q['fetched_at'])
    pairs=[]
    for book,stamp in chosen.items():
        rows=[q for q in quotes if q.get('book',q.get('source'))==book and q['fetched_at']==stamp and q['market']==market and norm_name(q.get('player') or '')==norm_name(player)]
        paired=[]
        for q in rows:
            if q['selection']!=selection or q.get('line') is None or q.get('price') is None:continue
            opposite=next((v for v in rows if v['selection']!=selection and v.get('line')==(-q['line'] if market=='SPREAD' else q['line']) and v.get('price') is not None),None)
            if opposite:
                a,b=probability(q['price']),probability(opposite['price']);paired.append((q['line'],a/(a+b)))
        # Main-line identity must be unambiguous, never pick an arbitrary alt from a book.
        if len(set(x[0] for x in paired))==1:pairs.append((book,*paired[0]))
    pin=next((v for v in pairs if v[0]=='Pinnacle'),None)
    if pin:return pin[1],pin[2],'Pinnacle'
    if len(pairs)<2:return None
    main=statistics.median(v[1] for v in pairs)
    same=[v[2] for v in pairs if v[1]==main]
    if len(same)<2:return None
    return main,statistics.median(same),'multi-book median consensus'

def distance_bucket(distance):
    for lo,hi in ((0,.5),(.5,1),(1,1.5),(1.5,2.5)):
        if lo<=distance<hi:return f'd:[{lo},{hi})'
    return 'd:outside-registered-buckets'

def eligible(fair,ask,minimum=.03,size=None):
    return ask is not None and 0<ask<1 and (size is None or size>=1) and fair-ask-fee(ask)>=minimum-1e-12

def greedy(legs,n):
    out=[];games={};players=set();directions=set()
    for l in sorted(legs,key=lambda l:(-l['abs_edge'],l['leg_key'])):
        if l['abs_edge']<0:continue
        event=l['event_id'];player=norm_name(l.get('player') or '')
        direction=(event,player,l['market'])  # also blocks opposing representations
        if games.get(event,0)>=2 or player and player in players or direction in directions:continue
        out.append(l);games[event]=games.get(event,0)+1;directions.add(direction)
        if player:players.add(player)
        if len(out)==n:return out
    return []


CORR=Path(__file__).resolve().parents[2]/'data/parlay_corr_v1.json'

def pair_rho(a,b,table):
    """Same-game dependence for AL4 legs from the parlay lab's fitted rho (parlay_corr_v1),
    shrunk 50% toward 0 as in Addendum A AL3. Team membership of a player is not known
    here, so prop pairs use the mean of the same-team/opponent rho for the market relation."""
    if a['event_id']!=b['event_id']:return 0.
    t=table.get(a['league'],{})
    game={'SPREAD','TOTAL','ML'}
    if a['market'] in game and b['market'] in game:
        r=t.get('GT',{}).get('rho',0.)
    elif a['market'] in game or b['market'] in game:
        r=0.
    else:
        k=('TM-S','OP-S') if a['market']==b['market'] else ('TM-D','OP-D')
        r=sum(t.get(x,{}).get('rho',0.) for x in k)/2
    up=lambda l:l['selection'] in ('over','home')
    return .5*r*(1 if up(a)==up(b) else -1)

def copula_joint(legs,sims=40000,seed=20261021):
    """Gaussian-copula joint hit probability of the legs' fair probabilities."""
    import numpy as np
    from scipy.special import ndtri
    try:table=json.loads(CORR.read_text())['leagues']
    except (OSError,ValueError,KeyError):table={}
    n=len(legs);R=np.eye(n)
    for i in range(n):
        for j in range(i):R[i,j]=R[j,i]=pair_rho(legs[i],legs[j],table)
    p=np.array([l['p'] for l in legs],dtype=float)
    if np.allclose(R,np.eye(n)):return float(p.prod())
    vals,vec=np.linalg.eigh(R);R=(vec*np.maximum(vals,1e-8))@vec.T;d=np.sqrt(np.diag(R));R=R/d[:,None]/d[None,:]
    z=np.random.default_rng(seed).standard_normal((sims,n))@np.linalg.cholesky(R).T
    return float(np.mean((z<=ndtri(p)).all(1)))
