"""Frozen team defense joint test; historical weekly files only."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.special import ndtri

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LOOK = ROOT / 'research/codex_manager/look_ledger/NFL_R27774_TEAM_SACK_INT_LOOK.jsonl'


def prepare(d):
    d = d.copy()
    for col in ('season', 'week'):
        d[col] = pd.to_numeric(d[col], errors='coerce')
    valid = (d.season_type.eq('REG') & d.player_id.notna() & d.game_id.notna()
             & d.team.notna() & d.opponent_team.notna()
             & np.isfinite(d.season) & np.isfinite(d.week)
             & (d.season % 1 == 0) & (d.week % 1 == 0)
             & (d.team != d.opponent_team))
    x = d.loc[valid].copy()
    counts = {'input_rows': len(d), 'invalid_identity_rows': int((~valid).sum())}
    for keys, label in [(['player_id','game_id'],'duplicate_player_game_rows_removed'),
                        (['player_id','season','week'],'duplicate_player_week_rows_removed')]:
        old = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[label] = old - len(x)
    # Missing weekly fields are zero recorded statistics; invalid nonmissing data invalidate the team-game.
    x['bad_stat'] = False
    for col in ('sacks_suffered','passing_interceptions'):
        original = x[col]
        val = pd.to_numeric(original, errors='coerce')
        x['bad_stat'] |= (original.notna() & (~np.isfinite(val) | (val < 0) | (val % 1 != 0)))
        x[col] = val.fillna(0)
    g = x.groupby(['game_id','team'], sort=False)
    bad = (g.opponent_team.transform('nunique').ne(1) | g.season.transform('nunique').ne(1)
           | g.week.transform('nunique').ne(1) | g.bad_stat.transform('any'))
    counts['invalid_team_game_rows_removed'] = int(bad.sum())
    x = x.loc[~bad]
    agg = x.groupby(['game_id','team','opponent_team','season','week'], as_index=False).agg(
        sacks=('sacks_suffered','sum'), interceptions=('passing_interceptions','sum'))
    # A defense must have exactly one opposing offense in a game and at most one game per week.
    bad = (agg.duplicated(['game_id','opponent_team'], keep=False)
           | agg.duplicated(['opponent_team','season','week'], keep=False))
    counts['ambiguous_defense_team_games_removed'] = int(bad.sum())
    agg = agg.loc[~bad].sort_values(['opponent_team','season','week'],kind='stable').copy()
    agg['sack_event'] = (agg.sacks >= 3).astype(int)
    agg['int_event'] = (agg.interceptions >= 1).astype(int)
    for target, col in [('sack_event','p_sack'),('int_event','p_int')]:
        prior = agg.groupby('opponent_team',sort=False)[target].transform(
            lambda s: s.shift(1).rolling(16,min_periods=8).sum())
        n = agg.groupby('opponent_team',sort=False)[target].transform(
            lambda s: s.shift(1).rolling(16,min_periods=8).count())
        agg[col] = (prior+1)/(n+2)
    test = agg.loc[agg.season.isin([2024,2025]) & agg.p_sack.notna() & agg.p_int.notna()].copy()
    counts.update({'eligible_team_games':len(test),'games':int(test.game_id.nunique())})
    return test, counts


def joint(p1, p2):
    p1,p2 = np.asarray(p1,float),np.asarray(p2,float)
    if np.any((p1<=0)|(p1>=1)|(p2<=0)|(p2>=1)):
        raise ValueError('marginals must be strictly between zero and one')
    a,b = ndtri(p1),ndtri(p2)
    nodes,weights = np.polynomial.legendre.leggauss(32)
    t = ((nodes+1)*0.15/2)[:,None]
    density = np.exp(-(a*a-2*t*a*b+b*b)/(2*(1-t*t)))/(2*np.pi*np.sqrt(1-t*t))
    base = p1*p2
    return base, base+(0.15/2)*(weights[:,None]*density).sum(axis=0)


def calculate(x):
    base, cand = joint(x.p_sack,x.p_int)
    y = (x.sack_event*x.int_event).to_numpy(float)
    ids, unique = pd.factorize(x.game_id,sort=True)
    n = len(unique)
    w = np.random.default_rng(27774).multinomial(n,np.full(n,1/n),size=5000)
    denom = w @ np.bincount(ids,minlength=n)
    rows=[]
    for metric in ('brier','log_loss'):
        if metric == 'brier':
            a,b=(base-y)**2,(cand-y)**2
        else:
            p,q=np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a=-(y*np.log(p)+(1-y)*np.log1p(-p))
            b=-(y*np.log(q)+(1-y)*np.log1p(-q))
        delta=b-a
        point=float(delta.mean())
        boot=(w @ np.bincount(ids,weights=delta,minlength=n))/denom
        pv=float((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/5001)
        rows.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),
                     'difference':point,'game_ci_95':np.quantile(boot,[.025,.975]).tolist(),'raw_p':pv})
    order=np.argsort([r['raw_p'] for r in rows]); previous=0.
    for rank,i in enumerate(order):
        previous=max(previous,min(1.,(len(rows)-rank)*rows[i]['raw_p']))
        rows[i]['holm_p']=previous
    return {'metrics':rows,'baseline_mean_p':float(base.mean()),'candidate_mean_p':float(cand.mean()),
            'joint_hit_rate':float(y.mean()),'joint_hits':int(y.sum()),
            'sack_mean_p':float(x.p_sack.mean()),'sack_hit_rate':float(x.sack_event.mean()),
            'interception_mean_p':float(x.p_int.mean()),'interception_hit_rate':float(x.int_event.mean())}


def main():
    rec=json.loads(LOOK.read_text())
    if rec.get('status')!='PLANNED' or rec.get('round')!=27774:
        raise RuntimeError('planned shared look required')
    prereg='research/codex_buckwild_2026-11-17/round_27774/PREREG.md'
    subprocess.run(['git','cat-file','-e','HEAD:'+prereg],cwd=ROOT,check=True)
    subprocess.run(['git','diff','--quiet','HEAD','--',prereg,str(LOOK.relative_to(ROOT))],cwd=ROOT,check=True)
    files=[ROOT/'data/raw'/f'nfl_week_{y}.csv' for y in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    cols=['player_id','game_id','team','opponent_team','season','week','season_type','sacks_suffered','passing_interceptions']
    data=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x,counts=prepare(data)
    if counts['games']<2: raise RuntimeError('insufficient games')
    out={'sources_sha256':hashes,'counts':counts,'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},**calculate(x)}
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__': main()
