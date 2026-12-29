"""W32 offline audit; no runtime imports that fetch or write databases.
Earliest unique pregame Dabble contracts; saved quote/forecast evidence only.
"""
import sys,json,sqlite3,math
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import defaultdict,Counter
import numpy as np
from scipy.stats import nbinom,poisson
from scipy.optimize import minimize_scalar
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from scripts import fit_cal_blend as fc
OUT=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def imp(x):return 100/(x+100) if x>0 else -x/(100-x)
def lg(p):return fc._lg(p)
def sg(z):return fc._sg(z)
def ci(rows,values):
    if not rows:return None
    groups=defaultdict(list)
    for r,v in zip(rows,values):groups[r['event']].append(v)
    a=np.array([[sum(v),len(v)] for v in groups.values()]);rng=np.random.default_rng(32029)
    idx=rng.integers(len(a),size=(3000,len(a)));v=a[idx].sum(axis=1);bs=v[:,0]/v[:,1]
    return [float(x) for x in np.quantile(bs,[.025,.975])]
def summary(rows):
    o=dict(n=len(rows),events=len({r['event'] for r in rows}))
    if not rows:return o
    o.update(hit=float(np.mean([r['y'] for r in rows])),hit_ci=ci(rows,[r['y'] for r in rows]))
    for name in ['p','cal','book','edge']:
        rr=[r for r in rows if r.get(name) is not None]
        o[name]=dict(n=len(rr),mean=float(np.mean([r[name] for r in rr])) if rr else None)
        if name!='edge' and rr:
            o[name].update(matched_hit=float(np.mean([r['y'] for r in rr])),hit_minus_probability=float(np.mean([r['y']-r[name] for r in rr])),difference_ci=ci(rr,[r['y']-r[name] for r in rr]))
    return o

def evidence(r):
    pairs=defaultdict(dict);lines=defaultdict(set);first={}
    for q in json.loads(r['book_prices_json'] or '[]'):
        if q.get('book') in ('Dabble','PrizePicks','Underdog','DK Pick6','Kalshi') or q.get('selection') not in ('over','under') or q.get('line') is None:continue
        if q.get('captured_at') and dt(q['captured_at'])>dt(r['shown_at']):continue
        b=q['book'];l=float(q['line']);lines[b].add(l);first.setdefault(b,l)
        if q.get('price'):pairs[(b,l)][q['selection']]=imp(q['price'])
    consensus=float(np.median([np.median(sorted(v)) for v in lines.values()])) if lines else None
    sensitivity=float(np.median(list(first.values()))) if first else None
    nv=defaultdict(list)
    for (b,l),s in pairs.items():
        if len(s)==2:nv[l].append(s[r['side']]/sum(s.values()))
    return consensus,sensitivity,{k:float(np.mean(v)) for k,v in nv.items()},sum(len(v)>1 for v in lines.values())
def feature(r,cons,nv):
    if cons is None:return None,None,None
    if r['p'] is None:return None,nv.get(r['line']),None
    if cons==r['line']:return 0.,nv.get(r['line']),None
    if r['league']=='nfl' and r['market']!='PROP:player_receptions':return None,nv.get(r['line']),None
    mu=r['projected_stat'];z=r['projection_margin_sd'];margin=r['projection_margin']
    if mu is None or z is None or margin is None or abs(z)<1e-9:return None,nv.get(r['line']),None
    sd=abs(margin/z)
    if mu<=0 or sd*sd<mu:return None,nv.get(r['line']),None
    shape=mu*mu/max(1e-9,sd*sd-mu)
    def prob(l):
        d=nbinom(shape,shape/(shape+mu))
        return float(d.cdf(math.ceil(l)-1) if r['side']=='under' else d.sf(math.floor(l)))
    err=abs(prob(r['line'])-r['p'])
    if err>.02:return None,nv.get(r['line']),err
    edge=prob(r['line'])-prob(cons)
    if r['line'] in nv:return edge,nv[r['line']],err
    if not nv:return edge,None,err
    # Distribution CDF log-odds transport from nearest paired book strike.
    ref=min(nv,key=lambda x:abs(x-r['line']))
    return edge,sg(lg(nv[ref])+lg(prob(r['line']))-lg(prob(ref))),err

def main():
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    raw=[dict(r) for r in c.execute("SELECT p.*,e.start_utc est FROM pick_log p JOIN events e USING(event_id) WHERE p.result IN ('win','loss') AND p.selection IN ('over','under') ORDER BY p.shown_at,p.id")];c.close()
    seen=set();allrows=[];dab=[];count=Counter()
    for r in raw:
        if dt(r['shown_at'])>=dt(r['est']) or 'placed_in_game' in (r['flags'] or ''):continue
        r.update(side=r['selection'],p=r['model_prob'],m=r['market_nv'] if r['market_nv'] is not None else r['fair_prob'],y=int(r['result']=='win'),slate=dt(r['est']).astimezone(PT).date().isoformat(),event=r['event_id'])
        if r['m'] is not None and not 0<r['m']<1:r['m']=None
        key=(r['event'],r['player'] or '',r['market'],r['side'],r['line'])
        if r['p'] is not None and ('all',*key) not in seen:seen.add(('all',*key));allrows.append(r)
        if r['venue']!='Dabble':continue
        count['pregame_graded_rows']+=1
        if ('dab',*key) in seen:continue
        seen.add(('dab',*key));r=dict(r);r['line']=r['dabble_line'] if r['dabble_line'] is not None else r['line']
        con,sens,nv,amb=evidence(r);r.update(consensus=con,consensus_first=sens,ambiguous_books=amb)
        r['advantage']=(r['line']-con)*(1 if r['side']=='under' else -1) if con is not None else None
        r['edge'],r['book'],r['reconstruction_error']=feature(r,con,nv)
        r['book_method']='direct' if r['line'] in nv else 'NB-logit-transport' if r['book'] is not None else 'missing'
        dab.append(r)
    folds=[]
    for day in sorted({r['slate'] for r in dab}):
        te=[r for r in dab if r['slate']==day];cut=min(dt(r['shown_at']) for r in te)
        tr=[r for r in allrows if r['slate']<day and r['graded_at'] and dt(r['graded_at'])<cut]
        params=fc.fit(tr) if tr else dict(blend={},platt={})
        for r in te:r['cal']=fc.apply(params,r) if r['p'] is not None else None;r['cal_train_n']=len(tr)
        eligible=[r for r in te if r['edge'] is not None]
        prior=[r for r in dab if r['slate']<day and r['edge'] is not None and r['graded_at'] and dt(r['graded_at'])<cut]
        # Offset augmentation; fixed ridge 10, one extra coefficient; no test tuning.
        if len(prior)<60 or not eligible:continue
        offsets=np.array([lg(fc.apply(params,r)) for r in prior]);x=np.array([r['edge'] for r in prior]);y=np.array([r['y'] for r in prior])
        def obj(b):
            z=offsets+b*x
            return float(np.logaddexp(0,z).sum()-y@z+5*b*b)
        fit=minimize_scalar(obj,bounds=(-20,20),method='bounded');b=float(fit.x)
        for r in eligible:r['candidate']=sg(lg(r['cal'])+b*r['edge'])
        # Less-specific slope is the primary target; pooled-side slope is diagnostic.
        under_prior=[r for r in prior if r['side']=='under']
        ub=None
        if len(under_prior)>=60:
            uo=np.array([lg(fc.apply(params,r)) for r in under_prior]);ux=np.array([r['edge'] for r in under_prior]);uy=np.array([r['y'] for r in under_prior])
            ub=float(minimize_scalar(lambda v:float(np.logaddexp(0,uo+v*ux).sum()-uy@(uo+v*ux)+5*v*v),bounds=(-20,20),method='bounded').x)
            for r in eligible:
                if r['side']=='under':r['candidate_under']=sg(lg(r['cal'])+ub*r['edge'])
        f=dict(holdout=day,train_cal=len(tr),train_edge=len(prior),coefficient=b,under_coefficient=ub,under_train_n=len(under_prior),n=len(eligible),events=len({r['event'] for r in eligible}))
        for label,rr in [('all',eligible),('under',[r for r in eligible if r['side']=='under']),('under_specific',[r for r in eligible if 'candidate_under' in r])]:
            if not rr:continue
            base=[(r['cal']-r['y'])**2 for r in rr];new=[(r['candidate_under' if label=='under_specific' else 'candidate']-r['y'])**2 for r in rr];gain=[a-b for a,b in zip(base,new)]
            ll=lambda p,y: -math.log(max(1e-9,p if y else 1-p))
            gl=[ll(r['cal'],r['y'])-ll(r['candidate_under' if label=='under_specific' else 'candidate'],r['y']) for r in rr]
            f[label]=dict(n=len(rr),events=len({r['event'] for r in rr}),brier_base=float(np.mean(base)),brier_candidate=float(np.mean(new)),brier_gain=float(np.mean(gain)),brier_ci=ci(rr,gain),ll_gain=float(np.mean(gl)),ll_ci=ci(rr,gl))
        folds.append(f)
    groups={}
    for side in ['all','under','over']:
        rr=[r for r in dab if side=='all' or r['side']==side]
        for kind,pred in [('all',lambda r:True),('missing_consensus',lambda r:r['advantage'] is None),('favorable_ge1',lambda r:r['advantage'] is not None and r['advantage']>=1),('favorable_ge1_OOS',lambda r:r['advantage'] is not None and r['advantage']>=1 and r['cal_train_n']>0),('other',lambda r:r['advantage'] is not None and r['advantage']<1)]:groups[side+'_'+kind]=summary([r for r in rr if pred(r)])
    for side in ['all','under','over']:
        for suffix in ['favorable_ge1','favorable_ge1_OOS']:
            rr=[r for r in dab if (side=='all' or r['side']==side) and r['advantage'] is not None and r['advantage']>=1 and (not suffix.endswith('_OOS') or r['cal_train_n']>0)]
            groups[side+'_'+suffix+'_book_matched']=summary([r for r in rr if r['book'] is not None])
            groups[side+'_'+suffix+'_model_matched']=summary([r for r in rr if r['p'] is not None])
    for league in sorted({r['league'] for r in dab}):
        groups['under_ge1_'+league]=summary([r for r in dab if r['league']==league and r['side']=='under' and r['advantage'] is not None and r['advantage']>=1])
    result=dict(book_methods=dict(Counter(r['book_method'] for r in dab)),slates=dict(Counter(r['slate'] for r in dab)),counts=dict(count),unique=len(dab),with_consensus=sum(r['consensus'] is not None for r in dab),feature_n=sum(r['edge'] is not None for r in dab),nonzero_edge_n=sum(r['edge'] is not None and abs(r['edge'])>1e-9 for r in dab),ambiguous_contracts=sum(r['ambiguous_books']>0 for r in dab),sensitivity_ge1=sum(r['consensus_first'] is not None and (r['line']-r['consensus_first'])*(1 if r['side']=='under' else -1)>=1 for r in dab),groups=groups,folds=folds,live=False,reason='Paper only: Less-specific augmentation worsens both losses on the available eligible holdout; exact historical served distributions are also unavailable for some contracts. No live display or tiebreak.')
    (OUT/'W32_results.json').write_text(json.dumps(result,indent=2));(OUT/'W32_contracts.json').write_text(json.dumps(dab,indent=1));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
