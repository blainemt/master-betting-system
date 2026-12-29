"""One-shot preregistered, historical no-huddle volume comparison."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
LEDGER=ROOT/'research/codex_manager/look_ledger'
STEM='NFL_R27904_NO_HUDDLE'
FAMILY='nfl|offensive_play_volume_deviation_ge10|prior_no_huddle_rate'
SAMPLE='NFL-2024-2025-TEAM-PLAY-VOLUME-DEVIATION'
HASHES={2022:'4c5cb1a1659ee858fcef2fbe33f5cbf5de6c9a3e4d2cd9ed89209092ff0b4d63',2023:'110cff7521eb00d6c93b9b9fce34676687158b069e917b93943518fd8b0db053',2024:'01c6467c21672ef192dcd1cff42604be378dcda4fa7476f3d0f7c0e509775a3f',2025:'79e2e57c5fab184a45b4040287a0b624b02b058be3a829550ff76d48f7c5d633'}
COLS=['game_id','season','season_type','week','game_date','home_team','away_team','posteam','defteam','play_type','down','no_huddle']

def custody():
    for p in [HERE/'PREREG.md',HERE/'study.py',HERE/'test_study.py',LEDGER/(STEM+'_LOOK.jsonl')]:
        if subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)!=p.read_bytes(): raise ValueError('uncommitted dependency '+str(p))
    reg=json.loads((LEDGER/(STEM+'_LOOK.jsonl')).read_text())
    if (reg['family_id'],reg['sample_id'])!=(FAMILY,SAMPLE): raise ValueError('registration mismatch')
    if (HERE/'results.json').exists() or (HERE/'abort.json').exists(): raise ValueError('already disposed')
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: e=json.loads(line)
            except (ValueError,TypeError): continue
            if e.get('family_id')==FAMILY or e.get('sample_id')==SAMPLE: raise ValueError('prior score '+str(path))

def parse(frame,year,min_games=240):
    if not set(COLS)<=set(frame.columns): raise ValueError('missing columns')
    f=frame[(frame.season==year)&(frame.season_type=='REG')]
    if f.game_id.isna().any(): raise ValueError('missing game id')
    groups=f.groupby('game_id',sort=True)
    if len(groups)<min_games: raise ValueError(f'only {len(groups)} games in {year}')
    out=[]
    for gid,g in groups:
        v={}
        for col in ('week','game_date','home_team','away_team'):
            vals=g[col].dropna().unique()
            if len(vals)!=1: raise ValueError(f'{gid}: inconsistent {col}')
            v[col]=vals[0]
        h,a=v['home_team'],v['away_team']; week=int(v['week'])
        if not isinstance(h,str) or not isinstance(a,str) or h==a or not 1<=week<=18: raise ValueError('bad identity')
        p=g[g.play_type.isin(['run','pass']) & g.down.notna()]
        if (~p.no_huddle.isin([0,1])).any(): raise ValueError(f'{gid}: invalid no_huddle')
        if (~(((p.posteam==h)&(p.defteam==a))|((p.posteam==a)&(p.defteam==h)))).any(): raise ValueError(f'{gid}: inconsistent possession')
        plays={}; hurry={}
        for t in (h,a):
            tplays=p[p.posteam==t]; plays[t]=len(tplays); hurry[t]=int(tplays.no_huddle.sum())
            if plays[t]<20: raise ValueError(f'{gid}: fewer than 20 plays {t}')
        out.append({'id':str(gid),'season':year,'week':week,'date':str(v['game_date']),'home':h,'away':a,'plays':plays,'hurry':hurry})
    return out

def features(games):
    history=defaultdict(list); blocks=defaultdict(list); out=[]
    for g in games: blocks[(g['season'],g['week'])].append(g)
    for (season,week),block in sorted(blocks.items()):
        seen=set()
        for g in block:
            for team,opp in ((g['home'],g['away']),(g['away'],g['home'])):
                if team in seen: raise ValueError('team twice in week')
                seen.add(team); oh=history[(season,team)][-5:]; dh=history[(season,opp)][-5:]
                if len(oh)<3 or len(dh)<3: continue
                if any(x['week']>=week or x['date']>=g['date'] for x in oh+dh): raise ValueError('chronology')
                o=float(np.mean([x['off'] for x in oh])); d=float(np.mean([x['allowed'] for x in dh])); m=(o+d)/2
                hurry=(1+sum(x['hurry'] for x in oh))/(2+sum(x['off'] for x in oh))
                out.append({'id':g['id'],'season':season,'week':week,'x':[int(team==g['home']),o/65,d/65],'hurry':hurry,'y':int(abs(g['plays'][team]-m)>=10)})
        for g in block:
            for team,opp in ((g['home'],g['away']),(g['away'],g['home'])):
                history[(season,team)].append({'week':week,'date':g['date'],'off':g['plays'][team],'allowed':g['plays'][opp],'hurry':g['hurry'][team]})
    return out

def predict(rows):
    result=[]; coefs=[]
    for s,w in sorted({(r['season'],r['week']) for r in rows if r['season']>=2024}):
        tr=[r for r in rows if (r['season'],r['week'])<(s,w)]; te=[r for r in rows if (r['season'],r['week'])==(s,w)]
        if len({r['y'] for r in tr})<2: raise ValueError('training class gate')
        x=np.array([r['x'] for r in tr]); xt=np.array([r['x'] for r in te]); y=[r['y'] for r in tr]
        b=LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(x,y)
        c=LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(np.column_stack((x,[r['hurry'] for r in tr])),y)
        pb=b.predict_proba(xt)[:,1]; pc=c.predict_proba(np.column_stack((xt,[r['hurry'] for r in te])))[:,1]
        coefs.append(float(c.coef_[0,-1]))
        for i,r in enumerate(te): result.append({**r,'base':float(pb[i]),'candidate':float(pc[i])})
    return result,coefs

def holm(ps):
    order=np.argsort(ps); a=np.empty(len(ps)); prior=0.
    for rank,i in enumerate(order):
        prior=max(prior,min(1.,(len(ps)-rank)*ps[i])); a[i]=prior
    return a.tolist()

def score(rows,draws=5000,seed=27904):
    ids=np.array([r['id'] for r in rows]); games,inv=np.unique(ids,return_inverse=True)
    if len(rows)<300 or len(games)<150: raise ValueError('evaluation coverage gate')
    y=np.array([r['y'] for r in rows]); b=np.clip([r['base'] for r in rows],1e-12,1-1e-12); c=np.clip([r['candidate'] for r in rows],1e-12,1-1e-12)
    pairs=[((b-y)**2,(c-y)**2),(-(y*np.log(b)+(1-y)*np.log(1-b)),-(y*np.log(c)+(1-y)*np.log(1-c)))]
    rng=np.random.default_rng(seed); sample=rng.integers(0,len(games),size=(draws,len(games))); sizes=np.bincount(inv); results=[]; ps=[]
    for base,cand in pairs:
        delta=float(np.mean(cand-base)); sums=np.bincount(inv,weights=cand-base); boot=sums[sample].sum(axis=1)/sizes[sample].sum(axis=1)
        ps.append((1+int(np.sum(np.abs(boot-delta)>=abs(delta))))/(draws+1))
        results.append({'baseline':float(np.mean(base)),'candidate':float(np.mean(cand)),'difference':delta,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    for v,p in zip(results,holm(ps)): v['holm_p']=p
    return dict(zip(['brier','log_loss'],results)),len(games)

def main():
    custody(); games=[]; sources={}
    for year in range(2022,2026):
        if year==2025: raw=(ROOT/'research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet').read_bytes()
        else:
            with urlopen(f'https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{year}.parquet',timeout=120) as response: raw=response.read()
        digest=hashlib.sha256(raw).hexdigest()
        if digest!=HASHES[year]: raise ValueError('source hash mismatch '+str(year))
        p=parse(pd.read_parquet(BytesIO(raw),columns=COLS),year); games.extend(p); sources[str(year)]={'sha256':digest,'games':len(p)}
    rows,coefs=predict(features(games)); metrics,ngames=score(rows)
    seasons={}
    for s in (2024,2025):
        r=[x for x in rows if x['season']==s]
        seasons[str(s)]={'team_games':len(r),'games':len({x['id'] for x in r}),'hit_rate':float(np.mean([x['y'] for x in r])),'mean_baseline':float(np.mean([x['base'] for x in r])),'mean_candidate':float(np.mean([x['candidate'] for x in r]))}
    out={'family_id':FAMILY,'sample_id':SAMPLE,'sources':sources,'team_games':len(rows),'games':ngames,'seasons':seasons,'coefficient_range':[min(coefs),max(coefs)],'metrics':metrics,'market':'unavailable'}
    (HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
if __name__=='__main__': main()
