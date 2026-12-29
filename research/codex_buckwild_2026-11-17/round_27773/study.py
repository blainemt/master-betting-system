"""Registered, historical-only defensive-line joint sack comparison."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def prepare(d):
    s = pd.to_numeric(d.def_sacks, errors='coerce')
    season = pd.to_numeric(d.season, errors='coerce')
    week = pd.to_numeric(d.week, errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.isin(['DL', 'DE', 'DT', 'NT'])
          & d.player_id.notna() & d.game_id.notna() & d.team.notna()
          & np.isfinite(s) & (s >= 0) & np.isclose(s * 2, np.round(s * 2))
          & np.isfinite(season) & np.isfinite(week))
    x = d.loc[ok, ['player_id', 'game_id', 'team', 'season', 'week']].copy()
    x['half_credits'] = 2 * s[ok].astype(float)
    x['season'] = season[ok].astype(int)
    x['week'] = week[ok].astype(int)
    counts = {'input_rows':len(d), 'invalid_or_other_rows':int((~ok).sum())}
    for key, name in [(['player_id','game_id'],'duplicate_player_game_rows_removed'),
                      (['player_id','season','week'],'duplicate_player_week_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(key, keep=False)].copy()
        counts[name] = n - len(x)
    x = x.sort_values(['player_id','season','week'], kind='stable')
    x['mu'] = x.groupby('player_id', sort=False).half_credits.transform(
        lambda z: z.shift(1).rolling(8, min_periods=5).mean())
    x = x.loc[x.season.isin([2024,2025]) & x.mu.notna()].copy()
    # Refuse inconsistent team-game metadata instead of silently assigning a week.
    g = x.groupby(['game_id','team'])
    bad = (g.season.transform('nunique') != 1) | (g.week.transform('nunique') != 1)
    counts['inconsistent_game_team_rows_removed'] = int(bad.sum())
    x = x.loc[~bad].sort_values(['game_id','team','mu','player_id'], ascending=[True,True,False,True], kind='stable')
    x['rank'] = x.groupby(['game_id','team']).cumcount()
    x = x[x['rank'] < 2]
    a = x[x['rank']==0].set_index(['game_id','team'])
    b = x[x['rank']==1].set_index(['game_id','team'])
    pair = a[['season','week','player_id','mu','half_credits']].join(
        b[['player_id','mu','half_credits']], how='inner', lsuffix='_1', rsuffix='_2').reset_index()
    counts.update({'pairs':len(pair), 'games':int(pair.game_id.nunique()),
                   'candidate_player_rows':len(x)})
    return pair, counts


def probabilities(m1,m2):
    m1, m2 = np.asarray(m1,float), np.asarray(m2,float)
    if not (np.isfinite(m1).all() and np.isfinite(m2).all()) or (m1<0).any() or (m2<0).any():
        raise ValueError('invalid prior means')
    z1, z2 = (1+m1/4)**-4, (1+m2/4)**-4
    marginal1, marginal2 = 1-z1, 1-z2
    return marginal1, marginal2, marginal1*marginal2, 1-z1-z2+(1+(m1+m2)/4)**-4


def calculate(x):
    m1,m2,base,cand = probabilities(x.mu_1, x.mu_2)
    y1 = (x.half_credits_1.to_numpy() >= 1).astype(float)
    y2 = (x.half_credits_2.to_numpy() >= 1).astype(float)
    y = y1*y2
    ids, unique = pd.factorize(x.game_id, sort=True)
    n = len(unique)
    weights = np.random.default_rng(27773).multinomial(n,np.full(n,1/n),size=5000)
    denom = weights @ np.bincount(ids,minlength=n)
    rows=[]
    for metric in ['brier','log_loss']:
        if metric == 'brier':
            a,b = (base-y)**2,(cand-y)**2
        else:
            p,q = np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a = -(y*np.log(p)+(1-y)*np.log1p(-p))
            b = -(y*np.log(q)+(1-y)*np.log1p(-q))
        diff=b-a
        point=float(diff.mean())
        boot = (weights @ np.bincount(ids,weights=diff,minlength=n))/denom
        pval=float((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/5001)
        rows.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),
                     'difference':point,'game_ci_95':[float(z) for z in np.quantile(boot,[.025,.975])], 'raw_p':pval})
    order=np.argsort([r['raw_p'] for r in rows]); previous=0.
    for rank,i in enumerate(order):
        previous=max(previous,min(1.,(len(rows)-rank)*rows[i]['raw_p']))
        rows[i]['holm_p']=previous
    return {'metrics':rows,'baseline_mean_p':float(base.mean()),'candidate_mean_p':float(cand.mean()),
            'joint_hit_rate':float(y.mean()),'joint_hits':int(y.sum()),
            'first_marginal_mean_p':float(m1.mean()),'first_marginal_hit_rate':float(y1.mean()),
            'second_marginal_mean_p':float(m2.mean()),'second_marginal_hit_rate':float(y2.mean())}


def main():
    record=json.loads((ROOT/'research/codex_manager/look_ledger/NFL_R27773_DEFENSIVE_SACK_JOINT_LOOK.jsonl').read_text())
    if record.get('status')!='PLANNED' or record.get('round')!=27773:
        raise RuntimeError('valid planned look required')
    files=[ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    cols=['player_id','game_id','team','season','week','season_type','position','def_sacks']
    d=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x,counts=prepare(d)
    if x.empty or counts['games']<2:
        raise RuntimeError('insufficient eligible teams or games')
    out={'prereg_commit':'c830edd60','sources_sha256':hashes,'counts':counts,
         'pairs_by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()}, **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':
    main()
