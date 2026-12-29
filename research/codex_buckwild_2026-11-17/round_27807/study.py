"""One registered historical MLB team-run comparison; local files only."""
from pathlib import Path
from collections import Counter, defaultdict, deque
import hashlib, json, subprocess
import numpy as np
import pandas as pd
from scipy.stats import poisson, nbinom

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT/'research/codex_manager/look_ledger'
LOOK = LEDGER/'MLB_R27807_TEAM_RUNS_LOOK.jsonl'
SCORED = LEDGER/'MLB_R27807_TEAM_RUNS_SCORED.jsonl'
FAMILY = 'mlb|team_runs|negative_binomial_vs_poisson_fixed_dispersion'
SAMPLE = 'MLB-TEAM-RUNS-2024-2025-PRIOR20'
COMMIT = '6797c6358'
COLS = ['game_pk','season','official_date','game_type','status','sched_innings','away_id','home_id','away_score','home_score']


def custody():
    if SCORED.exists() or (OUT/'results.json').exists():
        raise RuntimeError('Already scored')
    for path in (OUT/'PREREG.md', LOOK):
        saved = subprocess.check_output(['git','show',f'{COMMIT}:{path.relative_to(ROOT)}'],cwd=ROOT)
        if saved != path.read_bytes(): raise RuntimeError('Uncommitted or changed protocol')
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            rec = json.loads(line)
            if rec.get('status') == 'SCORED' and (rec.get('family_id') == FAMILY or rec.get('sample_id') == SAMPLE):
                raise RuntimeError(f'Prior look exists: {path}')


def prepare(data):
    d = data[COLS].copy()
    for c in ['game_pk','season','sched_innings','away_id','home_id','away_score','home_score']:
        d[c] = pd.to_numeric(d[c],errors='coerce')
    d['date'] = pd.to_datetime(d.official_date, errors='coerce', utc=True).dt.normalize()
    good = d.season.isin([2022,2023,2024,2025]) & d.game_type.eq('R') & d.status.str.lower().eq('final') & d.sched_innings.eq(9) & d.date.notna() & d.date.dt.year.eq(d.season)
    for c in ['game_pk','away_id','home_id','away_score','home_score']:
        good &= np.isfinite(d[c]) & d[c].ge(0) & d[c].eq(np.floor(d[c]))
    good &= d.game_pk.gt(0) & d.away_id.gt(0) & d.home_id.gt(0) & d.away_id.ne(d.home_id)
    counts = {'input_games':len(d),'invalid_or_outside_scope_games':int((~good).sum())}
    d = d.loc[good].copy()
    duplicate = d.duplicated('game_pk',keep=False)
    counts['duplicate_game_rows_removed'] = int(duplicate.sum())
    d = d.loc[~duplicate]
    rows = []
    for g in d.itertuples(index=False):
        rows.extend([{'game':int(g.game_pk),'season':int(g.season),'date':g.date,'team':int(g.home_id),'opponent':int(g.away_id),'runs':int(g.home_score),'allowed':int(g.away_score)},
                     {'game':int(g.game_pk),'season':int(g.season),'date':g.date,'team':int(g.away_id),'opponent':int(g.home_id),'runs':int(g.away_score),'allowed':int(g.home_score)}])
    x = pd.DataFrame(rows)
    if x.empty: raise ValueError('No eligible games; verify source status and scope without changing protocol')
    duplicate = x.duplicated(['team','date'],keep=False)
    counts['doubleheader_team_rows_removed'] = int(duplicate.sum())
    # Remove both sides of any affected game, so each evaluation game remains intact.
    bad_games = set(x.loc[duplicate,'game'])
    x = x.loc[~x.game.isin(bad_games)].sort_values(['date','game','team'],kind='stable')
    counts['games_removed_for_team_date_conflict'] = len(bad_games)
    hist = defaultdict(lambda: deque(maxlen=20)); out = []
    for _, group in x.groupby('date',sort=True):
        for r in group.itertuples(index=False):
            h, opp = hist[r.team], hist[r.opponent]
            if r.season in (2024,2025) and len(h)>=10 and len(opp)>=10:
                mu = (np.mean([v[0] for v in h])+np.mean([v[1] for v in opp]))/2
                out.append({'game':r.game,'date':str(r.date.date()),'season':r.season,'team':r.team,'runs':r.runs,'mu':float(mu)})
        for r in group.itertuples(index=False): hist[r.team].append((r.runs,r.allowed))
    z = pd.DataFrame(out)
    counts['valid_game_rows_after_conflicts'] = len(x)
    counts['evaluation_team_games'] = len(z)
    return z,counts


def calculate(z, draws=5000):
    if z.empty: raise ValueError('No eligible evaluation rows')
    codes, games = pd.factorize(z.game,sort=True); n=len(games)
    if n < 2: raise ValueError('Too few games')
    mu=z.mu.to_numpy(); y0=z.runs.to_numpy(); weights=np.random.default_rng(27807).multinomial(n,np.full(n,1/n),size=draws)
    denominator=weights @ np.bincount(codes,minlength=n)
    scores=[]; ps=[]; descriptions=[]
    for threshold in (3,5):
        y=(y0>=threshold).astype(float)
        p=poisson.sf(threshold-1,mu); q=nbinom.sf(threshold-1,1/.15,(1/.15)/(1/.15+mu))
        band=(q>=.70)&(q<=.90)
        descriptions.append({'threshold':threshold,'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'hit_rate':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(q[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None})
        for metric in ('brier','log_loss'):
            if metric=='brier': a,b=(p-y)**2,(q-y)**2
            else:
                p1,q1=np.clip(p,.001,.999),np.clip(q,.001,.999)
                a=-(y*np.log(p1)+(1-y)*np.log1p(-p1)); b=-(y*np.log(q1)+(1-y)*np.log1p(-q1))
            delta=b-a; point=float(delta.mean())
            boot=(weights @ np.bincount(codes,weights=delta,minlength=n))/denominator
            ps.append((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
            scores.append({'threshold':threshold,'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    last=0
    for rank,i in enumerate(np.argsort(ps)):
        last=max(last,min(1.,(len(ps)-rank)*ps[i])); scores[i]['holm_p']=float(last)
    return {'n_team_games':len(z),'n_games':n,'n_teams':int(z.team.nunique()),'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},'descriptive':descriptions,'scores':scores}


def main():
    custody()
    files=[ROOT/f'research/mlb_specialist/data/games/{year}.parquet' for year in range(2022,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    data=pd.concat([pd.read_parquet(p,columns=COLS) for p in files],ignore_index=True)
    z,counts=prepare(data); result=calculate(z)
    result.update({'counts':counts,'sources_sha256':hashes,'prereg_commit':COMMIT})
    with (OUT/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
