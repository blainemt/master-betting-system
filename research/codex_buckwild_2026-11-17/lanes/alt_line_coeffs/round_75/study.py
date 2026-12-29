"""Preregistered historical QB sacks suffered study. No databases or network."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent


def prepare(d):
    a = pd.to_numeric(d.attempts, errors='coerce')
    s = pd.to_numeric(d.sacks_suffered, errors='coerce')
    season = pd.to_numeric(d.season, errors='coerce')
    week = pd.to_numeric(d.week, errors='coerce')
    valid = (d.season_type.eq('REG') & d.position.eq('QB') & d.player_id.notna() & d.game_id.notna()
             & np.isfinite(a) & (a >= 0) & (a == np.floor(a)) & np.isfinite(s) & (s >= 0)
             & (s == np.floor(s)) & np.isfinite(season) & np.isfinite(week))
    x = d.loc[valid, ['player_id', 'game_id']].copy()
    x['season'] = season[valid].astype(int)
    x['week'] = week[valid].astype(int)
    x['attempts'] = a[valid].astype(float)
    x['sacks'] = s[valid].astype(float)
    x['exposure'] = x.attempts + x.sacks
    n0 = len(x)
    x = x.loc[~x.duplicated(['player_id', 'game_id'], keep=False)].copy()
    duplicate_game = n0-len(x)
    n0 = len(x)
    x = x.loc[~x.duplicated(['player_id', 'season', 'week'], keep=False)].copy()
    duplicate_week = n0-len(x)
    # Every game in a week sees the same rate from earlier weeks only.
    league = x.groupby(['season', 'week'], as_index=False)[['sacks','exposure']].sum().sort_values(['season','week'])
    league['league_sacks'] = league.sacks.cumsum().shift(1)
    league['league_exposure'] = league.exposure.cumsum().shift(1)
    league['league_rate'] = league.league_sacks / league.league_exposure
    x = x.merge(league[['season','week','league_rate']], on=['season','week'], validate='many_to_one')
    x = x.sort_values(['player_id','season','week'], kind='stable')
    for col in ['sacks','attempts','exposure']:
        x['prior_'+col] = x.groupby('player_id',sort=False)[col].transform(
            lambda z: z.shift(1).rolling(8,min_periods=5).mean())
    x['prior_n'] = x.groupby('player_id',sort=False)['sacks'].transform(
        lambda z: z.shift(1).rolling(8,min_periods=5).count())
    eligible = (x.season.isin([2024,2025]) & (x.prior_attempts >= 15)
                & x.league_rate.notna() & (x.prior_exposure > 0))
    x=x.loc[eligible].copy()
    x['base_lambda']=x.prior_sacks
    S=x.prior_sacks*x.prior_n
    D=x.prior_exposure*x.prior_n
    x['candidate_lambda']=x.prior_exposure*(S+50*x.league_rate)/(D+50)
    counts = {'input_rows':len(d), 'invalid_or_other':int((~valid).sum()),
              'duplicate_game_rows_removed':duplicate_game, 'duplicate_player_week_rows_removed':duplicate_week,
              'eligible_player_games':len(x), 'games':int(x.game_id.nunique())}
    return x,counts


def holm(p):
    p=np.asarray(p); order=np.argsort(p); out=np.empty(len(p)); last=0.
    for rank,i in enumerate(order):
        last=max(last,min(1.,(len(p)-rank)*p[i])); out[i]=last
    return out


def calculate(x,draws=5000):
    idx,ids=pd.factorize(x.game_id,sort=True); n=len(ids)
    weights=np.random.default_rng(75075).multinomial(n,np.full(n,1/n),size=draws)
    denom=weights@np.bincount(idx,minlength=n)
    result=[]; ps=[]; calibration=[]
    for threshold in (1,3):
        y=(x.sacks.to_numpy()>=threshold).astype(float)
        a=poisson.sf(threshold-1,x.base_lambda.to_numpy())
        b=poisson.sf(threshold-1,x.candidate_lambda.to_numpy())
        for name in ('brier','log_loss'):
            if name=='brier': la=(a-y)**2; lb=(b-y)**2
            else:
                pa,pb=np.clip(a,.001,.999),np.clip(b,.001,.999)
                la=-(y*np.log(pa)+(1-y)*np.log1p(-pa))
                lb=-(y*np.log(pb)+(1-y)*np.log1p(-pb))
            diff=lb-la; avg=float(diff.mean())
            boot=(weights@np.bincount(idx,weights=diff,minlength=n))/denom
            ps.append((np.count_nonzero(np.abs(boot-avg)>=abs(avg))+1)/(draws+1))
            result.append({'threshold':threshold,'metric':name,'baseline':float(la.mean()),
                           'candidate':float(lb.mean()),'difference':avg,
                           'game_ci_95':[float(z) for z in np.quantile(boot,[.025,.975])]})
        mask=(b>=.70)&(b<=.90)
        calibration.append({'threshold':threshold,'n':len(y),'hit_rate':float(y.mean()),
                            'baseline_mean_p':float(a.mean()),'candidate_mean_p':float(b.mean()),
                            'band_70_90_n':int(mask.sum()),
                            'band_70_90_mean_p':float(b[mask].mean()) if mask.any() else None,
                            'band_70_90_hit_rate':float(y[mask].mean()) if mask.any() else None})
    for row,p in zip(result,holm(ps)): row['holm_p']=float(p)
    return {'metrics':result,'calibration':calibration}


def main():
    files=[ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    cols=['player_id','game_id','season','week','season_type','position','attempts','sacks_suffered']
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    d=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x,counts=prepare(d)
    if x.empty: raise ValueError('no eligible player-games')
    out={'prereg_commit':'21a120634','sources_sha256':hashes,'counts':counts,
         'by_test_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},**calculate(x)}
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__': main()
