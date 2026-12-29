"""Paper-only season-boundary experiment. No network, DB writes or live parameter writes."""
import sys,json,glob,math,sqlite3
from pathlib import Path
from collections import defaultdict
from unittest.mock import patch
import numpy as np
from scipy.stats import nbinom
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT))
from models import nba
from models.harness import norm_name
from scripts import fit_cal_blend as fc
OUT=Path(__file__).resolve().parent
KS=[0,50,150,450,1000]; ST=list(nba.STATS.values()); VAR=['baseline','weighted','role','shrink','combined']
def season(d): return int(d[:4])-(d[5:7]<'08')
def features(h,d,league,kind,K):
    h10=h[-10:]; h25=h[-25:]
    if len(h10)<3:return None
    cur=[x for x in h10 if season(x['date'])==season(d)]
    emin=np.mean([x['minutes'] for x in h10]); changed=False
    if kind in ('weighted','combined'):
        w=np.array([2**(-(len(h10)-1-i)/3)* (1 if season(x['date'])==season(d) else .25) for i,x in enumerate(h10)])
        emin=np.average([x['minutes'] for x in h10],weights=w)
    if kind in ('role','combined') and cur:
        old=[x for x in h10 if season(x['date'])!=season(d)]
        changed=bool(old and (cur[-1]['team']!=old[-1]['team'] or abs(np.mean([x['minutes'] for x in cur])/max(1,np.mean([x['minutes'] for x in old]))-1)>=.20))
        if changed:
            emin=np.mean([x['minutes'] for x in cur]); same=[x for x in h25 if season(x['date'])==season(d) and x['team']==cur[-1]['team']]
            h25=same or h25
    mins=sum(x['minutes'] for x in h25)
    return [float(emin*(sum(x[k] for x in h25)+K*league[k])/(mins+K)) for k in ST]+[float(emin),int(changed),len(cur)]
def build(rows):
    by=defaultdict(list); tot=dict.fromkeys(ST+['minutes'],0.); rec=[]
    for d in sorted({r['date'] for r in rows}):
        daily=GROUP[d] if rows is ALL else [r for r in rows if r['date']==d]
        league={k:tot[k]/tot['minutes'] if tot['minutes'] else v for k,v in zip(ST,[.46,.18,.11,.05])}
        for r in daily:
            h=by[r['pid']]
            if len(h)>=3:
                fs={v:{K:features(h,d,league,v,K) for K in (KS if v in ('shrink','combined') else [150])} for v in VAR}
                rec.append(dict(row=r,f=fs,line=[math.floor(np.mean([x[k] for x in h[-10:]]))+.5 for k in ST]))
        for r in daily:
            by[r['pid']].append(r)
            for k in tot:tot[k]+=r[k]
    return rec

def probs(recs,v,ks,rs):
    mu=np.array([[x['f'][v][ks[j]][j] for j in range(4)] for x in recs]); lines=np.array([x['line'] for x in recs])
    rr=np.array(rs); return nbinom.sf(np.floor(lines),rr,rr/(rr+np.maximum(.05,mu)))
def compare(y,a,b,events):
    y=np.array(y); a=np.clip(a,1e-8,1-1e-8);b=np.clip(b,1e-8,1-1e-8)
    br=(a-y)**2-(b-y)**2; ll=-(y*np.log(a)+(1-y)*np.log(1-a))+(y*np.log(b)+(1-y)*np.log(1-b))
    ev=np.asarray(events); unique=sorted(set(events)); sums=np.array([[br[ev==e].sum(),ll[ev==e].sum(),(ev==e).sum()] for e in unique]); rng=np.random.default_rng(30)
    draws=sums[rng.integers(len(unique),size=(3000,len(unique)))].sum(axis=1); ci=np.quantile(draws[:,:2]/draws[:,2,None],[.025,.975],axis=0)
    return dict(n=len(y),events=len(unique),baseline_brier=float(np.mean((a-y)**2)),candidate_brier=float(np.mean((b-y)**2)),brier_gain=float(br.mean()),brier_ci=ci[:,0].tolist(),logloss_gain=float(ll.mean()),logloss_ci=ci[:,1].tolist())

if __name__=='__main__':
    primary=nba.load(); paths=glob.glob(str(ROOT/'data/raw/nba_v2/box/*.json'))+glob.glob(str(ROOT/'data/raw/nba_box/*.json'))
    with patch.object(nba.glob,'glob',return_value=paths): merged=nba.load()
    dedup={(r['gid'],r['pid']):r for r in merged}; ALL=sorted(dedup.values(),key=lambda r:(r['date'],r['gid'],r['pid'])); GROUP=defaultdict(list)
    for r in ALL:GROUP[r['date']].append(r)
    print('build',len(ALL),flush=True); recs=build(ALL); print('features',len(recs),flush=True)
    params={}; result=dict(protocol='Fixed half-life 3 player games, previous-season discount .25; role trigger team change or >=20% current-v-prior minutes; K selected per stat using earlier October pseudo Brier only. Same-date games excluded. 3000 paired event bootstrap draws, 95% CI. All candidates prespecified; no selection on holdouts.',pseudo=[],market=[],coverage={})
    for year in (2025,2026):
        cutoff=f'{year}-10-01'; train=[x for x in recs if x['row']['date']<cutoff]; tune=[x for x in train if x['row']['date'][5:7]=='10']; test=[x for x in recs if x['row']['date'].startswith(f'{year}-10')]
        # Historical comparator dispersion fitted only before 2025 holdout; 2026 matches shipped v1.
        if year==2026: rs=[2,4,2,4]
        else:
            fit=train[::5]; yy=np.array([[x['row'][k]>x['line'][j] for j,k in enumerate(ST)] for x in fit]); losses=[]
            for r in [2,4,8,15,30,60,1000]:
                p=np.clip(probs(fit,'baseline',[150]*4,[r]*4),1e-8,1-1e-8); losses.append(np.mean(-yy.astype(float)*np.log(p)-(1-yy)*np.log(1-p),axis=0))
            rs=np.array([2,4,8,15,30,60,1000])[np.argmin(losses,axis=0)].tolist()
        yy=np.array([[x['row'][k]>x['line'][j] for j,k in enumerate(ST)] for x in tune]); cfg={}
        for v in VAR:
            ks=[150]*4
            if v in ('shrink','combined'):
                losses=[np.mean((probs(tune,v,[K]*4,rs)-yy)**2,axis=0) for K in KS]; ks=np.array(KS)[np.argmin(losses,axis=0)].tolist()
            cfg[v]=ks
        params[str(year)]=dict(K=cfg,r=rs,train_n=len(train),tune_n=len(tune),max_train=max(x['row']['date'] for x in train))
        y=np.array([[x['row'][k]>x['line'][j] for j,k in enumerate(ST)] for x in test]).ravel(); a=probs(test,'baseline',cfg['baseline'],rs).ravel(); ev=[x['row']['gid'] for x in test for _ in ST]
        for v in VAR[1:]:result['pseudo'].append(dict(year=year,variant=v,**compare(y,a,probs(test,v,cfg[v],rs).ravel(),ev)))
    print('pseudo done',flush=True)
    # Market replay uses primary runtime history, prior-only league rates; saved outcomes/no-vig unchanged.
    pre=build(primary); lookup={(x['row']['gid'],norm_name(x['row']['name'])):x for x in pre}
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True); c.row_factory=sqlite3.Row
    seen={}; unmatched=defaultdict(int)
    for r in c.execute("SELECT p.*,e.start_utc est FROM pick_log p JOIN events e USING(event_id) WHERE p.league='nba' AND p.result IN ('win','loss') AND p.model_prob IS NOT NULL AND p.shown_at<e.start_utc AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' AND p.selection IN ('over','under') ORDER BY p.shown_at,p.id"):
        key=(r['event_id'],r['player'],r['market'],r['selection'],r['line'])
        if key in seen:continue
        seen[key]=dict(r)
    data=[]
    for r in seen.values():
        mk=r['market'].removeprefix('PROP:'); k=nba.STATS.get(mk); x=lookup.get((r['event_id'],norm_name(r['player'] or '')))
        if k is None or x is None:unmatched['unsupported_market' if k is None else 'missing_box_or_history']+=1;continue
        slate=fc.datetime.fromisoformat(r['est']).astimezone(fc.PT).date().isoformat()
        j=ST.index(k); m=r['market_nv'] if r['market_nv'] is not None else r['fair_prob']; predictions={}
        for v in VAR:
            mu=x['f'][v][params['2026']['K'][v][j]][j]; rr=params['2026']['r'][j]; p=float(nbinom.sf(math.floor(r['line']),rr,rr/(rr+max(.05,mu))));predictions[v]=p if r['selection']=='over' else 1-p
        data.append(dict(side=r['selection'],league='nba',p=r['model_prob'],m=m if m and 0<m<1 else None,y=int(r['result']=='win'),slate=slate,event=r['event_id'],predictions=predictions,market=mk))
    result['coverage']=dict(primary_rows=len(primary),union_rows=len(ALL),matched_contracts=len(data),exclusions=dict(unmatched),slates={s:sum(r['slate']==s for r in data) for s in ('2026-10-21','2026-10-22','2026-10-28','2026-10-29')})
    # Refit official functions without calling main (which writes live params).
    all_saved=fc.load(); result['existing_cal_gate']=fc.walk_forward(all_saved); result['refit_gate']={}
    result['full_refit_gate']={}
    for v in VAR:
        replacements={(r['event'],r['side'],r['p'],r['m']):r['predictions'][v] for r in data}
        full=[dict(r,p=replacements.get((r['event'],r['side'],r['p'],r['m']),r['p'])) for r in all_saved]
        fw=fc.walk_forward(full)
        result['full_refit_gate'][v]=dict(pass_gate=bool(fw) and all(w['brier_cal']<w['brier_raw'] and w['ll_cal']<w['ll_raw'] for w in fw),folds=fw)
        replay=[dict(r,p=r['predictions'][v]) for r in data]; wf=fc.walk_forward(replay)
        result['refit_gate'][v]=dict(pass_gate=bool(wf) and all(w['brier_cal']<w['brier_raw'] and w['ll_cal']<w['ll_raw'] for w in wf),folds=wf)
    for slate in sorted({r['slate'] for r in data} & {'2026-10-21','2026-10-22','2026-10-28','2026-10-29'}):
        te=[r for r in data if r['slate']==slate]; tr=[r for r in data if r['slate']<slate]; ys=[r['y'] for r in te]; events=[r['event'] for r in te]
        for v in VAR[1:]:
            for subset in ('both','under'):
                ix=[i for i,r in enumerate(te) if subset=='both' or r['side']=='under']
                a=[te[i]['predictions']['baseline'] for i in ix]; b=[te[i]['predictions'][v] for i in ix]
                result['market'].append(dict(slate=slate,variant=v,stage='raw_replay',side=subset,**compare([ys[i] for i in ix],a,b,[events[i] for i in ix])))
                if tr:
                    pa=fc.fit([dict(r,p=r['predictions']['baseline']) for r in tr]); pb=fc.fit([dict(r,p=r['predictions'][v]) for r in tr])
                    a=[fc.apply(pa,dict(te[i],p=te[i]['predictions']['baseline'])) for i in ix]; b=[fc.apply(pb,dict(te[i],p=te[i]['predictions'][v])) for i in ix]
                    result['market'].append(dict(slate=slate,variant=v,stage='refit_cal',side=subset,**compare([ys[i] for i in ix],a,b,[events[i] for i in ix])))
    json.dump(params,open(OUT/'W30_params.json','w'),indent=2);json.dump(result,open(OUT/'W30_results.json','w'),indent=2)
    json.dump(data,open(OUT/'W30_market_replay.json','w'),indent=2)
    print(json.dumps(result['coverage']),flush=True)
