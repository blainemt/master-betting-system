"""Registered paper-only joint event study; historical files only."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
SOURCE = ROOT / 'data/nba_factors/player_features.pkl'
FAMILY = 'nba|team_missed_threes_opponent_center_defensive_rebounds_joint|fixed_fgm'
SAMPLE = 'NBA-OPPOSING-CENTER-REBOUND-UNDER10-2024-2025'
COMMIT = 'fa894ee78'
PLANNED = LEDGER / 'NBA_R27810_MISSED_THREES_REBOUND_LOOK.jsonl'
SCORED = LEDGER / 'NBA_R27810_MISSED_THREES_REBOUND_SCORED.jsonl'


def custody():
    if SCORED.exists() or (OUT / 'results.json').exists():
        raise RuntimeError('This look has already been scored')
    for path in (OUT / 'PREREG.md', PLANNED):
        old = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if old != path.read_bytes():
            raise RuntimeError('Protocol does not match committed preregistration')
    previous = []
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            rec = json.loads(line)
            if rec.get('status') == 'SCORED' and (rec.get('family_id') == FAMILY or rec.get('sample_id') == SAMPLE):
                previous.append(path.name)
    if previous != ['NBA_R27781_CENTER_JOINT_SCORED.jsonl']:
        raise RuntimeError(f'Unexpected family/sample history: {previous}')


def prepare(data):
    cols = ['gid', 'pid', 'team', 'opp', 'date', 'season', 'posg', 'dnp', 'min', 'dreb', 'tpa', 'tpm']
    x = data[cols].copy()
    x['date'] = pd.to_datetime(x.date, errors='coerce', utc=True).dt.normalize()
    for c in ['season', 'dnp', 'min', 'dreb', 'tpa', 'tpm']:
        x[c] = pd.to_numeric(x[c], errors='coerce')
    counts = {'input_rows': len(x)}
    x = x.loc[x.season.isin([2023, 2024, 2025])].copy()
    # Null/ambiguous identities and duplicate player records cannot define an as-of history.
    identity = x[['gid','pid','team','opp','date']].notna().all(axis=1) & x.team.ne(x.opp)
    counts['invalid_identity_rows'] = int((~identity).sum())
    bad_games = set(x.loc[~identity & x.gid.notna(), 'gid'])
    dup = x.duplicated(['pid','gid'],keep=False) | x.duplicated(['pid','date'],keep=False)
    counts['duplicate_identity_rows'] = int(dup.sum())
    bad_games.update(x.loc[dup & x.gid.notna(), 'gid'])
    x = x.loc[identity & ~dup & ~x.gid.isin(bad_games)].copy()
    # Unknown participation or invalid minutes means a team's aggregate may be incomplete.
    participation_ok = x.dnp.isin([0,1]) & (x.dnp.eq(1) | (np.isfinite(x['min']) & x['min'].gt(0)))
    shot_ok = (np.isfinite(x.tpa) & np.isfinite(x.tpm) & x.tpa.ge(0) & x.tpm.ge(0)
               & x.tpa.eq(np.floor(x.tpa)) & x.tpm.eq(np.floor(x.tpm)) & x.tpm.le(x.tpa))
    invalid_game = set(x.loc[~participation_ok | (x.dnp.eq(0) & ~shot_ok), 'gid'])
    counts['games_invalid_participation_or_shots'] = len(invalid_game)
    x = x.loc[~x.gid.isin(invalid_game)].copy()
    mapping = x[['gid','team','opp','date','season']].drop_duplicates()
    conflicts = mapping.duplicated(['gid','team'],keep=False)
    bad_games = set(mapping.loc[conflicts, 'gid'])
    counts['games_with_conflicting_mappings'] = len(bad_games)
    mapping = mapping.loc[~mapping.gid.isin(bad_games)].copy()
    valid_pair = mapping.merge(mapping, left_on=['gid','team','opp','date','season'],
                               right_on=['gid','opp','team','date','season'], how='inner')
    valid_ids = valid_pair.groupby('gid').size()
    valid_ids = set(valid_ids.loc[valid_ids.eq(2)].index)
    mapping = mapping.loc[mapping.gid.isin(valid_ids)].copy()
    collision = mapping.duplicated(['team','date'],keep=False)
    collision_games = set(mapping.loc[collision,'gid'])
    counts['games_removed_team_date_collision'] = len(collision_games)
    valid_ids -= collision_games
    x = x.loc[x.gid.isin(valid_ids) & x.dnp.eq(0)].copy()
    counts['valid_games'] = x.gid.nunique()
    x['missed'] = x.tpa - x.tpm
    team = x.groupby(['gid','team','opp','date','season'], as_index=False).agg(missed=('missed','sum'))
    team = team.sort_values(['team','date','gid'],kind='stable')
    team['y_miss'] = team.missed.ge(25).astype(int)
    g = team.groupby('team',sort=False)['y_miss']
    team['n_miss'] = g.transform(lambda s: s.shift().rolling(10,min_periods=5).count())
    team['p'] = (1 + g.transform(lambda s: s.shift().rolling(10,min_periods=5).sum())) / (2+team.n_miss)
    center = x.loc[x.posg.eq('C') & np.isfinite(x.dreb) & x.dreb.ge(0) & x.dreb.eq(np.floor(x.dreb))].copy()
    center = center.sort_values(['pid','date','gid'],kind='stable')
    center['y_reb'] = center.dreb.ge(5).astype(int)
    cg = center.groupby('pid',sort=False)
    center['prior_minutes'] = cg['min'].transform(lambda s:s.shift().rolling(10,min_periods=5).mean())
    center['n_reb'] = cg['y_reb'].transform(lambda s:s.shift().rolling(10,min_periods=5).count())
    center['q'] = (1+cg['y_reb'].transform(lambda s:s.shift().rolling(10,min_periods=5).sum()))/(2+center.n_reb)
    center = center.loc[center.prior_minutes.notna() & center.q.notna()]
    center = center.sort_values(['gid','team','prior_minutes','pid'],ascending=[True,True,False,True],kind='stable').drop_duplicates(['gid','team'])
    team = team.loc[team.season.isin([2024,2025]) & team.p.notna() & (team.team < team.opp)]
    pairs = team.merge(center, left_on=['gid','team','opp','date','season'],
                       right_on=['gid','opp','team','date','season'],suffixes=('_team','_center'),validate='one_to_one')
    counts['evaluation_games'] = len(pairs)
    return pairs, counts


def calculate(z, draws=5000):
    if len(z) < 2 or z.gid.nunique() != len(z): raise ValueError('Too few or duplicate games')
    p,q = z.p.to_numpy(float),z.q.to_numpy(float)
    y1,y2 = z.y_miss.to_numpy(int),z.y_reb.to_numpy(int)
    if np.any((p<=0)|(p>=1)|(q<=0)|(q>=1)): raise ValueError('Invalid marginal')
    y = y1*y2
    a=p*q; b=a*(1+.5*(1-p)*(1-q))
    n=len(z); rng=np.random.default_rng(27810)
    weights=rng.multinomial(n,np.full(n,1/n),size=draws)
    rows=[]
    for metric in ['brier','log_loss']:
        if metric == 'brier':
            sa,sb=(a-y)**2,(b-y)**2
        else:
            aa,bb=np.clip(a,.001,.999),np.clip(b,.001,.999)
            sa=-(y*np.log(aa)+(1-y)*np.log1p(-aa)); sb=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        d=sb-sa; estimate=float(d.mean()); boot=weights@d/n
        pv=(1+np.count_nonzero(np.abs(boot-estimate)>=abs(estimate)))/(draws+1)
        rows.append({'metric':metric,'baseline':float(sa.mean()),'candidate':float(sb.mean()),'difference':estimate,
                     'ci95':np.quantile(boot,[.025,.975]).tolist(),'p':float(pv)})
    order=sorted(range(2),key=lambda i:rows[i]['p']); running=0
    for rank,i in enumerate(order):
        running=max(running,min(1.,(2-rank)*rows[i]['p'])); rows[i]['holm_p']=running
    band=(b>=.70)&(b<=.90)
    return {'games':n,'season_counts':{str(k):int(v) for k,v in z.season.value_counts().sort_index().items()},
            'miss_pred':float(p.mean()),'miss_hit':float(y1.mean()),'rebound_pred':float(q.mean()),'rebound_hit':float(y2.mean()),
            'joint_baseline':float(a.mean()),'joint_candidate':float(b.mean()),'joint_hit':float(y.mean()),
            'band_n':int(band.sum()),'band_mean':float(b[band].mean()) if band.any() else None,
            'band_hit':float(y[band].mean()) if band.any() else None,'metrics':rows}


def main():
    custody()
    src_hash=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    data=pd.read_pickle(SOURCE)
    z,counts=prepare(data); result=calculate(z)
    result['counts']=counts; result['source_sha256']=src_hash
    result['study_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with (OUT/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
    record={'family_id':FAMILY,'sample_id':SAMPLE,'look_index':2,'round':27810,'status':'SCORED',
            'record_type':'scored_look','prereg_commit':COMMIT,'report_path':str((OUT/'REPORT.md').relative_to(ROOT)),
            'results_path':str((OUT/'results.json').relative_to(ROOT)),
            'note':'Conservative second sample look; exposed historical joint, no matched prices, no promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(record)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
