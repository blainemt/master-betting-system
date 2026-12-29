"""One registered, paper-only historical punter joint-probability comparison."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PREREG = 'research/codex_buckwild_2026-11-17/round_27791/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NFL_R27791_PUNT_JOINT_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NFL_R27791_PUNT_JOINT_SCORED.jsonl'


def prepare(d):
    d = d.copy()
    for col in ('season', 'week', 'pt_att'):
        d[col] = pd.to_numeric(d[col], errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.eq('P') & d.player_id.notna() &
          d.game_id.notna() & d.team.notna() & d.opponent_team.notna() &
          d.team.ne(d.opponent_team) & d.season.isin(range(2020, 2026)) &
          d.week.between(1, 18))
    for col in ('season', 'week', 'pt_att'):
        ok &= np.isfinite(d[col]) & d[col].ge(0) & (d[col] == np.floor(d[col]))
    x = d.loc[ok, ['player_id','game_id','team','opponent_team','season','week','pt_att']].copy()
    counts = {'input_rows': len(d), 'invalid_or_other_rows': int((~ok).sum())}
    for cols, label in [(['player_id','game_id'], 'duplicate_game_rows_removed'),
                        (['player_id','season','week'], 'duplicate_week_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(cols, keep=False)].copy()
        counts[label] = n - len(x)
    x = x.sort_values(['player_id','season','week'], kind='stable')
    x['under'] = (x.pt_att <= 4).astype(float)
    grouped = x.groupby('player_id', sort=False)
    x['prior_mean'] = grouped.pt_att.transform(lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    x['prior_p'] = grouped.under.transform(lambda s: (s.shift(1).rolling(8, min_periods=5).sum()+1) /
                                          (s.shift(1).rolling(8, min_periods=5).count()+2))
    x = x.loc[x.season.isin([2024, 2025]) & x.prior_p.notna()].copy()
    counts['eligible_player_rows'] = len(x)
    maps = x[['game_id','team','opponent_team','season','week']].drop_duplicates()
    maps = maps.loc[~maps.duplicated(['game_id','team'], keep=False)]
    reciprocal = maps.merge(maps, left_on=['game_id','team','opponent_team','season','week'],
                            right_on=['game_id','opponent_team','team','season','week'], suffixes=('', '_other'))
    valid = reciprocal[['game_id','team']].drop_duplicates()
    before = len(x)
    x = x.merge(valid, on=['game_id','team'], validate='many_to_one')
    counts['invalid_mapping_rows_removed'] = before - len(x)
    x = x.sort_values(['game_id','team','prior_mean','player_id'],
                      ascending=[True,True,False,True], kind='stable').drop_duplicates(['game_id','team'])
    pairs = x.merge(x, left_on=['game_id','team','opponent_team','season','week'],
                    right_on=['game_id','opponent_team','team','season','week'],
                    suffixes=('_a','_b'), validate='one_to_one')
    pairs = pairs.loc[pairs.team_a < pairs.team_b].copy()
    if pairs.game_id.duplicated().any():
        raise ValueError('ambiguous game pair')
    counts['games'] = len(pairs)
    counts['players'] = int(pd.unique(pd.concat([pairs.player_id_a,pairs.player_id_b])).size)
    return pairs, counts


def probabilities(p, q):
    p, q = np.asarray(p, float), np.asarray(q, float)
    if not np.isfinite(p).all() or not np.isfinite(q).all() or ((p < 0) | (p > 1)).any() or ((q < 0) | (q > 1)).any():
        raise ValueError('invalid marginal probabilities')
    return p*q, p*q*(1+.5*(1-p)*(1-q))


def calculate(x, draws=5000):
    p, q = x.prior_p_a.to_numpy(), x.prior_p_b.to_numpy()
    y1, y2 = x.under_a.to_numpy(), x.under_b.to_numpy()
    y = y1*y2
    base, candidate = probabilities(p, q)
    n = len(y)
    w = np.random.default_rng(27791).multinomial(n, np.full(n, 1/n), size=draws)
    result = []
    for metric in ('brier','log_loss'):
        if metric == 'brier':
            a, b = (base-y)**2, (candidate-y)**2
        else:
            u, v = np.clip(base,.001,.999), np.clip(candidate,.001,.999)
            a = -(y*np.log(u)+(1-y)*np.log1p(-u))
            b = -(y*np.log(v)+(1-y)*np.log1p(-v))
        delta = b-a
        point = float(delta.mean())
        boot = w @ delta / n
        pv = float((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
        result.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),
                       'difference':point,'game_ci_95':np.quantile(boot,[.025,.975]).tolist(),'raw_p':pv})
    order = np.argsort([r['raw_p'] for r in result])
    previous = 0.
    for rank, idx in enumerate(order):
        previous = max(previous, min(1., (len(result)-rank)*result[idx]['raw_p']))
        result[idx]['holm_p'] = previous
    for row in result:
        del row['raw_p']
    band = (candidate >= .70) & (candidate <= .90)
    return {'metrics':result,'joint_hit_rate':float(y.mean()),'baseline_mean_p':float(base.mean()),
            'candidate_mean_p':float(candidate.mean()),'marginal_a_mean':float(p.mean()),
            'marginal_a_hit':float(y1.mean()),'marginal_b_mean':float(q.mean()),
            'marginal_b_hit':float(y2.mean()),'candidate_70_90':{'n':int(band.sum()),
            'mean_p':float(candidate[band].mean()) if band.any() else None,
            'hit_rate':float(y[band].mean()) if band.any() else None}}


def main():
    if SCORED.exists() or (OUT/'results.json').exists():
        raise RuntimeError('already scored: do not rerun')
    for path in (PREREG,LOOK):
        committed = subprocess.check_output(['git','show','c514856c9:'+path], cwd=ROOT)
        if committed != (ROOT/path).read_bytes():
            raise RuntimeError('planned registration differs from committed protocol')
    record = json.loads((ROOT/LOOK).read_text())
    if record['status'] != 'PLANNED' or record['round'] != 27791:
        raise RuntimeError('valid registered look required')
    files = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    cols = ['player_id','game_id','team','opponent_team','season','week','season_type','position','pt_att']
    x, counts = prepare(pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True))
    if counts['games'] < 2:
        raise RuntimeError('insufficient eligible games')
    result = {'prereg_commit':'c514856c9','sources_sha256':hashes,'counts':counts,
              'games_by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},**calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()
