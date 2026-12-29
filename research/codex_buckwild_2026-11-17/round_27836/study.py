"""Registered historical team-sacks/lagged line-continuity study."""
from pathlib import Path
import hashlib, json, subprocess, warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27836_OL_DISRUPTION_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27836_OL_DISRUPTION_SCORED.jsonl'
FAMILY = 'nfl|team_qb_sacks_ge2|prior_ol_top5_disruption'
SAMPLE = 'NFL-TEAM-QB-SACK2-OL-PRIOR2-2024-2025'
REG_COMMIT = '6d7200218'


def custody():
    if SCORED.exists() or (HERE/'results.json').exists():
        raise RuntimeError('Already scored: one-shot study')
    for p in [HERE/'PREREG.md', HERE/'inputs.sha256', LOOK]:
        if subprocess.check_output(['git','show',f'{REG_COMMIT}:{p.relative_to(ROOT)}'], cwd=ROOT) != p.read_bytes():
            raise RuntimeError(f'Registration changed: {p}')
    for p in LEDGER.glob('*SCORED.jsonl'):
        for line in p.read_text().splitlines():
            x = json.loads(line)
            if x.get('family_id') == FAMILY or x.get('sample_id') == SAMPLE:
                raise RuntimeError(f'Prior family or sample score: {p}')
    verify_hashes()


def verify_hashes():
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        expected, rel = line.split(None, 1)
        if hashlib.sha256((ROOT/rel.strip()).read_bytes()).hexdigest() != expected:
            raise RuntimeError('Source changed: '+rel)


def norm(s):
    return s.replace({'WSH':'WAS', 'JAC':'JAX', 'LAR':'LA'})


def schedule(g):
    g=g.copy()
    for c in ['season','week','home_score','away_score']:
        g[c]=pd.to_numeric(g[c],errors='coerce')
    ok=(g.game_type.eq('REG') & g.season.between(2020,2025) & g.week.between(1,18) & g.game_id.notna())
    for c in ['season','week','home_score','away_score']:
        ok &= np.isfinite(g[c]) & g[c].ge(0) & g[c].eq(np.floor(g[c]))
    g=g.loc[ok].copy()
    if g.game_id.duplicated().any(): raise ValueError('Duplicate game ID')
    out=[]
    for home,opp in [('home_team','away_team'),('away_team','home_team')]:
        x=g[['game_id','season','week',home,opp]].copy()
        x.columns=['game_id','season','week','team','opponent']
        out.append(x)
    s=pd.concat(out,ignore_index=True)
    s['team']=norm(s.team); s['opponent']=norm(s.opponent)
    if s[['team','opponent']].isna().any().any() or s.team.eq(s.opponent).any() or s.duplicated(['team','season','week']).any():
        raise ValueError('Invalid or duplicate team schedule')
    return s.sort_values(['team','season','week'],kind='stable').reset_index(drop=True)


def prepare(g, q, ol):
    s=schedule(g)
    q=q.copy(); q['team']=norm(q.team)
    for c in ['season','week','sacks_suffered']: q[c]=pd.to_numeric(q[c],errors='coerce')
    q=q.loc[q.position.eq('QB') & q.season_type.eq('REG') & q.season.between(2020,2025) & q.week.between(1,18)].copy()
    # Any QB duplicate or invalid sack value makes the entire team-game unavailable.
    bad=(q.player_id.isna() | q.game_id.isna() | q.team.isna() | ~np.isfinite(q.sacks_suffered) | q.sacks_suffered.lt(0) | q.sacks_suffered.ne(np.floor(q.sacks_suffered)) |
         q.duplicated(['player_id','game_id'],keep=False) | q.duplicated(['player_id','season','week'],keep=False))
    q['bad']=bad
    q=q.merge(s[['game_id','team','season','week']],on=['game_id','team','season','week'],how='inner',validate='many_to_one')
    group=q.groupby(['game_id','team'],as_index=False).agg(sacks=('sacks_suffered','sum'),bad=('bad','max'))
    group=group.loc[~group.bad,['game_id','team','sacks']]
    s=s.merge(group,on=['game_id','team'],how='left',validate='one_to_one')
    s['hit']=np.where(s.sacks.notna(),(s.sacks>=2).astype(float),np.nan)

    ol=ol.copy(); ol['team']=norm(ol.team); ol['opponent']=norm(ol.opponent)
    for c in ['season','week','offense_snaps']: ol[c]=pd.to_numeric(ol[c],errors='coerce')
    ok=(ol.game_type.eq('REG') & ol.position.isin(['C','G','T','OL']) & ol.season.between(2020,2025) & ol.week.between(1,18) & ol.pfr_player_id.notna() & ol.game_id.notna() & ol.team.notna() & ol.opponent.notna() & np.isfinite(ol.offense_snaps) & ol.offense_snaps.gt(0) & ol.offense_snaps.eq(np.floor(ol.offense_snaps)))
    ol=ol.loc[ok].copy()
    dup=ol.duplicated(['pfr_player_id','game_id'],keep=False) | ol.duplicated(['pfr_player_id','season','week'],keep=False)
    ol=ol.loc[~dup]
    ol=ol.merge(s[['game_id','team','opponent','season','week']],on=['game_id','team','opponent','season','week'],how='inner',validate='many_to_one')
    ol=ol.sort_values(['game_id','team','offense_snaps','pfr_player_id'],ascending=[True,True,False,True],kind='stable')
    ol['rank']=ol.groupby(['game_id','team']).cumcount()
    top=ol.loc[ol['rank']<5].groupby(['game_id','team']).pfr_player_id.agg(tuple).reset_index(name='top5')
    top=top.loc[top.top5.map(len).eq(5)]
    s=s.merge(top,on=['game_id','team'],how='left',validate='one_to_one').sort_values(['team','season','week'],kind='stable')
    gp=s.groupby('team',sort=False)
    a=gp.top5.shift(1); b=gp.top5.shift(2)
    s['disruption']=[5-len(set(x)&set(y)) if isinstance(x,tuple) and isinstance(y,tuple) else np.nan for x,y in zip(a,b)]
    s['prior_sacks']=gp.hit.transform(lambda x:x.shift().rolling(8,min_periods=8).mean())
    eligible=s.hit.notna() & s.prior_sacks.notna() & s.disruption.notna()
    counts={'scheduled_team_games':len(s),'qb_sack_available':int(s.hit.notna().sum()),'lineups_available':int(s.top5.notna().sum()),'eligible_all_seasons':int(eligible.sum()),'ol_duplicate_rows_excluded':int(dup.sum()),'qb_invalid_rows':int(bad.sum())}
    return s.loc[eligible].copy(), counts


def predict(x):
    out=[]; folds=[]
    for year in (2024,2025):
        train=x.loc[x.season.lt(year)]; test=x.loc[x.season.eq(year)].copy()
        if len(test)==0 or train.hit.nunique()!=2: raise ValueError('Insufficient fold')
        features=['prior_sacks','disruption']; mu=train[features].mean(); sd=train[features].std(ddof=0)
        if (sd<=0).any() or not np.isfinite(sd).all(): raise ValueError('Invalid feature variance')
        for name,cols in [('baseline',['prior_sacks']),('candidate',features)]:
            model=LogisticRegression(C=1,solver='lbfgs',max_iter=1000)
            with warnings.catch_warnings():
                warnings.simplefilter('error',ConvergenceWarning)
                model.fit((train[cols]-mu[cols])/sd[cols],train.hit.astype(int))
            test[name]=model.predict_proba((test[cols]-mu[cols])/sd[cols])[:,1]
            if name=='candidate': coef=float(model.coef_[0][1]/sd['disruption'])
        folds.append({'season':year,'training_rows':len(train),'test_rows':len(test),'games':int(test.game_id.nunique()),'disruption_log_odds_per_changed_lineman':coef})
        out.append(test)
    return pd.concat(out,ignore_index=True),folds


def score(x,draws=5000):
    y=x.hit.to_numpy(float); p=x.baseline.to_numpy(float); q=x.candidate.to_numpy(float)
    if len(x)<2 or len(np.unique(y))!=2 or not np.isfinite(p).all() or not np.isfinite(q).all(): raise ValueError('Invalid evaluation')
    codes,ids=pd.factorize(x.game_id,sort=True); n=len(ids)
    if n<2: raise ValueError('Too few games')
    w=np.random.default_rng(27836).multinomial(n,np.full(n,1/n),size=draws)
    denom=w@np.bincount(codes,minlength=n); metrics=[]; raw=[]
    for name in ('brier','log_loss'):
        if name=='brier': a=(p-y)**2; b=(q-y)**2
        else:
            p1=np.clip(p,.001,.999); q1=np.clip(q,.001,.999)
            a=-(y*np.log(p1)+(1-y)*np.log1p(-p1)); b=-(y*np.log(q1)+(1-y)*np.log1p(-q1))
        d=b-a; point=float(d.mean()); boot=(w@np.bincount(codes,weights=d,minlength=n))/denom
        raw.append((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
        metrics.append({'metric':name,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    last=0
    for rank,i in enumerate(np.argsort(raw)):
        last=max(last,min(1,(len(raw)-rank)*raw[i])); metrics[i]['holm_p']=float(last)
    band=(q>=.7)&(q<=.9)
    return {'rows':len(x),'games':n,'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'event_rate':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(q[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None,'metrics':metrics}


def main():
    custody()
    g=pd.read_csv(ROOT/'data/raw/nfl_games.csv',usecols=['game_id','season','game_type','week','home_team','away_team','home_score','away_score'],low_memory=False)
    qcols=['player_id','game_id','season','week','season_type','position','team','sacks_suffered']
    ocols=['game_id','season','game_type','week','pfr_player_id','position','team','opponent','offense_snaps']
    q=pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_week_{y}.csv',usecols=qcols,low_memory=False) for y in range(2020,2026)],ignore_index=True)
    ol=pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_v2/snap_counts_{y}.csv',usecols=ocols,low_memory=False) for y in range(2020,2026)],ignore_index=True)
    x,counts=prepare(g,q,ol); test,folds=predict(x); result=score(test); result.update({'counts':counts,'folds':folds,'prereg_commit':REG_COMMIT})
    verify_hashes()
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    rec={'record_type':'scored_look','status':'SCORED','round':27836,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':REG_COMMIT,'holm_tests':2,'n_games':result['games'],'n_team_games':result['rows'],'results_path':str((HERE/'results.json').relative_to(ROOT)),'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'note':'Exposed historical team sacks; historical availability unverified; no prices or promotion.'}
    SCORED.write_text(json.dumps(rec,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
