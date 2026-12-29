"""One-shot exploratory study on preselected historical boxes; not live code."""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr

HERE = Path(__file__).resolve().parent
SCHEDULE = Path('research/ideas/data_dig/clean/schedule_rest_flags_2026-27.parquet')
BOXES = Path('data/raw/nba_v2/box')
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
START = pd.Timestamp('2026-10-21', tz='UTC')
TRAIN_END = pd.Timestamp('2026-10-30', tz='UTC')
TEST_START = pd.Timestamp('2026-11-01', tz='UTC')
END = pd.Timestamp('2026-11-14', tz='UTC')
TERMS = ('b2b', 'form', 'matchup', 'coaching')


def prior_values(items, tip):
    return [v for day,v in items if (tip.date() - day).days >= 2]


def features(history):
    a = np.asarray(history[-10:], dtype=float)
    if len(a) < 3: return None
    mean, sd = a.mean(), max(float(a.std(ddof=1)), 5.)
    ewm, alpha = a[0], 1 - 2 ** (-1/3)
    for x in a[1:]: ewm = (1-alpha)*ewm+alpha*x
    form = float(np.clip(np.log((ewm+.5)/(mean+.5)), -1.5, 1.5))
    return np.clip(1-ndtr((np.array([9.5,19.5])-mean)/sd), .001,.999), form


def assemble(games):
    """Past-only features. Games contain teams with valid recorded points."""
    player_hist, allowed_hist, output = {}, {}, []
    for game in sorted(games, key=lambda x:(x['tip'],x['gid'])):
        tip, gid, teams = game['tip'], game['gid'], game['teams']
        if len(teams)!=2 or teams[0]['opp']!=teams[1]['team'] or teams[1]['opp']!=teams[0]['team']:
            raise ValueError('invalid opponents')
        byteam = {t['team']:t for t in teams}
        for team in teams:
            opp = team['opp']
            ap = prior_values(allowed_hist.get(opp, []),tip)[-5:]
            matchup = float(np.clip((np.mean(ap)-110)/20,-2,2)) if len(ap)>=3 else np.nan
            for player in team['players']:
                prior=prior_values(player_hist.get(player['pid'],[]),tip)
                feat=features(prior)
                if feat is None: continue
                p, form = feat
                for i,threshold in enumerate((10,20)):
                    output.append({'gid':gid,'tip':tip,'p':p[i],'y':int(player['points']>=threshold),
                                   'b2b':float(team['b2b']),'form':form,'matchup':matchup})
        for team in teams:
            allowed_hist.setdefault(team['team'],[]).append((tip.date(),sum(p['points'] for p in byteam[team['opp']]['players'])))
            for player in team['players']:
                player_hist.setdefault(player['pid'],[]).append((tip.date(),player['points']))
    return pd.DataFrame(output)


def fit(df, term, weights=None):
    x,y,offset=df[term].to_numpy(float),df.y.to_numpy(float),logit(df.p.to_numpy(float))
    w=np.ones(len(y)) if weights is None else np.asarray(weights,float)
    active=w>0
    if w.sum()<=0 or np.unique(y[active]).size<2 or np.std(x[active])<1e-12: raise ValueError('degenerate fit')
    def objective(beta):
        z=offset+x*beta[0]
        return (np.dot(w,np.logaddexp(0,z)-y*z)/w.sum()+.005*beta[0]**2,
                np.array([np.dot(w*x,expit(z)-y)/w.sum()+.01*beta[0]]))
    res=minimize(objective,np.zeros(1),jac=True,method='L-BFGS-B',options={'maxiter':1000,'ftol':1e-12,'gtol':1e-9})
    if not res.success or not np.isfinite(res.x).all(): raise ValueError('optimizer failed')
    return float(res.x[0])


def losses(y,p):
    p=np.clip(np.asarray(p),.001,.999); y=np.asarray(y)
    return {'log_loss':-y*np.log(p)-(1-y)*np.log1p(-p),'brier':(p-y)**2}


def holm(ps):
    p=np.asarray(ps,float); ix=np.argsort(p); out=np.empty(len(p)); v=0.
    for rank,i in enumerate(ix):
        v=max(v,(len(p)-rank)*p[i]);out[i]=min(v,1.)
    return out


def compare(df, pred, draws=5000, seed=110):
    y=df.y.to_numpy(); cand=losses(y,pred); base=losses(y,df.p.to_numpy())
    codes,games=pd.factorize(df.gid,sort=True); n=len(games)
    counts=np.bincount(codes,minlength=n); rng=np.random.default_rng(seed)
    select=rng.integers(0,n,size=(draws,n)); result=[]
    for metric in ('log_loss','brier'):
        d=cand[metric]-base[metric]; obs=float(d.mean()); sums=np.bincount(codes,weights=d,minlength=n)
        boot=sums[select].sum(axis=1)/counts[select].sum(axis=1)
        p=(1+np.count_nonzero(np.abs(boot-obs)>=abs(obs)))/(draws+1)
        result.append({'metric':metric,'base':float(base[metric].mean()),'candidate':float(cand[metric].mean()),'delta':obs,'ci95':np.quantile(boot,[.025,.975]).tolist(),'_p':p})
    return result


def load_history():
    cols=['league','game_id','tip_utc','team','opp','b2b']
    table=pq.read_table(SCHEDULE,columns=cols).to_pandas()
    s=table[(table.league=='nba')&(table.tip_utc>=START)&(table.tip_utc<END)].copy()
    if s.duplicated(['game_id','team']).any() or s.groupby('game_id').size().ne(2).any(): raise ValueError('schedule identities')
    s=s.sort_values(['tip_utc','game_id','team']); games=[]; hashes=[]; excluded={'missing_boxes':0,'dnp_or_invalid':0}
    for gid,g in s.groupby('game_id',sort=False):
        if g.tip_utc.nunique()!=1: raise ValueError('inconsistent tip')
        path=BOXES/(str(gid)+'.json')
        if not path.exists(): excluded['missing_boxes']+=1;continue
        raw=path.read_bytes(); hashes.append((str(gid),hashlib.sha256(raw).hexdigest())); obj=json.loads(raw)
        teams={str(x.team):x for x in g.itertuples()}; boxes=obj['players']
        if len(boxes)!=2 or {x['team']['abbreviation'] for x in boxes}!=set(teams): raise ValueError('team mismatch')
        seen=set(); out=[]
        for tb in boxes:
            name=tb['team']['abbreviation']; spec=teams[name]; st=tb['statistics'][0]; players=[]
            for a in st['athletes']:
                if a.get('didNotPlay') or not a.get('stats'): excluded['dnp_or_invalid']+=1;continue
                pid=str(a['athlete']['id'])
                if pid in seen: raise ValueError('duplicate player')
                seen.add(pid); d=dict(zip(st['keys'],a['stats']))
                try: minutes=float(d['minutes']); points=float(d['points'])
                except (KeyError,ValueError,TypeError): excluded['dnp_or_invalid']+=1;continue
                if not np.isfinite(minutes) or minutes<=0 or not np.isfinite(points) or points<0 or points!=int(points):
                    excluded['dnp_or_invalid']+=1;continue
                players.append({'pid':pid,'points':int(points)})
            out.append({'team':name,'opp':str(spec.opp),'b2b':bool(spec.b2b),'players':players})
        games.append({'gid':str(gid),'tip':g.tip_utc.iloc[0],'teams':out})
    meta={'scheduled_games':int(s.game_id.nunique()),'boxes_read':len(hashes),'exclusions':excluded,
          'schedule_projection_sha256':hashlib.sha256(s.to_csv(index=False).encode()).hexdigest(),
          'box_manifest_sha256':hashlib.sha256(json.dumps(hashes,separators=(',',':')).encode()).hexdigest()}
    return games,meta


def run():
    out=HERE/'results.json'
    if out.exists(): raise RuntimeError('one-shot result exists')
    entries=[json.loads(x) for x in LEDGER.read_text().splitlines() if x]
    if not any(x.get('round')==110 and x.get('record_type')=='planned_look' for x in entries): raise RuntimeError('missing advance registration')
    games,meta=load_history(); df=assemble(games); results={}; rawps=[]
    for term in TERMS:
        if term=='coaching':
            results[term]={'status':'unavailable','reason':'No timestamped coaching data in the preselected source','comparisons':[]};rawps.extend([1.,1.]);continue
        train=df[(df.tip<TRAIN_END)&df[term].notna()].copy(); test=df[(df.tip>=TEST_START)&(df.tip<END)&df[term].notna()].copy()
        info={'train_events':len(train),'train_games':int(train.gid.nunique()),'test_events':len(test),'test_games':int(test.gid.nunique()),'test_dates':int(test.tip.dt.date.nunique())}
        if len(train)<100 or train.gid.nunique()<20 or len(test)<100 or test.gid.nunique()<20:
            results[term]={'status':'unavailable','reason':'prespecified sample gate','counts':info,'comparisons':[]};rawps.extend([1.,1.]);continue
        try: beta=fit(train,term)
        except ValueError as exc:
            results[term]={'status':'unavailable','reason':str(exc),'counts':info,'comparisons':[]};rawps.extend([1.,1.]);continue
        codes,gs=pd.factorize(train.gid,sort=True); rng=np.random.default_rng(111); coefs=[]
        for _ in range(500):
            weights=np.bincount(rng.integers(0,len(gs),size=len(gs)),minlength=len(gs))[codes]
            try: coefs.append(fit(train,term,weights))
            except ValueError: pass
        pred=np.clip(expit(logit(test.p.to_numpy())+beta*test[term].to_numpy()),.001,.999)
        comps=compare(test,pred);rawps.extend(c['_p'] for c in comps)
        results[term]={'status':'scored','counts':info,'coefficient':beta,'coefficient_ci95':np.quantile(coefs,[.025,.975]).tolist() if len(coefs)>=450 else None,
                       'bootstrap_success':len(coefs),'comparisons':comps,'mean_base_p':float(test.p.mean()),'mean_candidate_p':float(pred.mean()),'observed_yes_rate':float(test.y.mean())}
    adj=holm(rawps); k=0
    for term in TERMS:
        for item in results[term]['comparisons']:
            item.pop('_p');item['holm_p']=float(adj[k]);k+=1
        if not results[term]['comparisons']: k+=2
    payload={'status':'scored_exploratory','metadata':meta,'terms':results,'note':'Unpriced exposed sample. YES and NO complement each other, not independent tests.'}
    with out.open('x') as f: json.dump(payload,f,indent=2); f.write('\n')
    print(json.dumps(payload,indent=2))

if __name__=='__main__': run()
