"""One preregistered team-touchdown distribution comparison; paper only."""
from collections import defaultdict, deque
from pathlib import Path
import hashlib
import json
import re
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
PLAN = LEDGER / 'NFL_R27875_TEAM_TD_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27875_TEAM_TD_SCORED.jsonl'
ABORT = LEDGER / 'NFL_R27875_TEAM_TD_ABORT.jsonl'
FAMILY = 'nfl|team_offensive_touchdowns_2plus|fixed_nb_dispersion_vs_poisson'
SAMPLE = 'NFL-TEAM-OFFENSIVE-TD-2024-2025-PRIOR8'


def probabilities(mu):
    mu = np.maximum(np.asarray(mu, dtype=float), .05)
    r = 1/.15
    q = r/(r+mu)
    return 1-np.exp(-mu)*(1+mu), 1-q**r*(1+r*(1-q))


def aggregate(df):
    df = df.loc[df.season_type.eq('REG')].copy()
    cols = ['player_id','game_id','team','season','week','passing_tds','rushing_tds']
    if df[cols].isna().any().any() or df.duplicated(['season','game_id','player_id']).any():
        raise ValueError('missing field or duplicate player-game')
    for c in ['season','week','passing_tds','rushing_tds']:
        df[c] = pd.to_numeric(df[c], errors='raise')
        if (df[c] < 0).any() or (df[c] % 1 != 0).any():
            raise ValueError('invalid integer '+c)
    parsed = df.game_id.str.extract(r'^(\d{4})_(\d{2})_([^_]+)_([^_]+)$')
    if parsed.isna().any().any() or not np.array_equal(parsed[0].astype(int).to_numpy(), df.season.to_numpy()) or not np.array_equal(parsed[1].astype(int).to_numpy(), df.week.to_numpy()):
        raise ValueError('game identifier mismatch')
    if not ((df.team.to_numpy() == parsed[2].to_numpy()) | (df.team.to_numpy() == parsed[3].to_numpy())).all() or (parsed[2] == parsed[3]).any():
        raise ValueError('team identity mismatch')
    counts = df.groupby('season').game_id.nunique().to_dict()
    if counts != {2020:256,2021:272,2022:272,2023:272,2024:272,2025:272}:
        raise ValueError('season game coverage '+str(counts))
    if not df.groupby('game_id').team.nunique().eq(2).all():
        raise ValueError('not two teams per game')
    df['td'] = df.passing_tds + df.rushing_tds
    return df.groupby(['season','week','game_id','team'], as_index=False).td.sum(), counts


def forecasts(teams):
    history = defaultdict(lambda: deque(maxlen=8))
    result = []
    excluded = 0
    for (season, week), batch in teams.sort_values(['season','week','game_id','team']).groupby(['season','week'], sort=True):
        if season in (2024, 2025):
            for row in batch.itertuples(index=False):
                h = history[row.team]
                if len(h) < 5:
                    excluded += 1
                    continue
                b, c = probabilities(sum(h)/len(h))
                result.append((season, week, row.game_id, row.team, int(row.td >= 2), float(b), float(c)))
        for row in batch.itertuples(index=False):
            history[row.team].append(int(row.td))
    return pd.DataFrame(result, columns=['season','week','game_id','team','y','base','candidate']), excluded


def scores(x):
    codes, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 2 or x.y.nunique() != 2:
        raise ValueError('insufficient outcomes')
    weights = np.random.default_rng(27875).multinomial(n, np.full(n,1/n), size=5000)
    den = weights @ np.bincount(codes, minlength=n)
    y, base, candidate = (x[c].to_numpy(dtype=float) for c in ['y','base','candidate'])
    metrics, ps = [], []
    for name in ['brier','log_loss']:
        if name == 'brier':
            lb, lc = (base-y)**2, (candidate-y)**2
        else:
            b, c = np.clip(base,.001,.999), np.clip(candidate,.001,.999)
            lb = -y*np.log(b)-(1-y)*np.log1p(-b)
            lc = -y*np.log(c)-(1-y)*np.log1p(-c)
        delta = lc-lb
        est = float(delta.mean())
        boot = (weights @ np.bincount(codes, weights=delta, minlength=n))/den
        ps.append((1+int(np.count_nonzero(np.abs(boot-est)>=abs(est))))/5001)
        metrics.append({'metric':name,'baseline':float(lb.mean()),'candidate':float(lc.mean()),'difference':est,'game_ci95':np.quantile(boot,[.025,.975]).tolist()})
    adj = 0.
    for rank, i in enumerate(np.argsort(ps)):
        adj = max(adj, min(1., (2-rank)*ps[i]))
        metrics[i]['holm_p'] = float(adj)
    band = (candidate>=.7)&(candidate<=.9)
    return {'n_team_games':len(x),'n_games':n,'season_n':{str(k):len(v) for k,v in x.groupby('season')},'events':int(y.sum()),'event_rate':float(y.mean()),'baseline_mean':float(base.mean()),'candidate_mean':float(candidate.mean()),'band_70_90':{'n':int(band.sum()),'mean':float(candidate[band].mean()) if band.any() else None,'hits':int(y[band].sum())},'metrics':metrics}


def verify():
    if any(p.exists() for p in [SCORED,ABORT,OUT/'results.json']):
        raise RuntimeError('already resolved')
    entry = json.loads(PLAN.read_text())
    if entry.get('status') != 'PLANNED' or entry.get('family_id') != FAMILY or entry.get('sample_id') != SAMPLE:
        raise RuntimeError('invalid registration')
    for p in [OUT/'PREREG.md',OUT/'inputs.sha256',PLAN,OUT/'study.py',OUT/'test_study.py']:
        expected = subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)
        if expected != p.read_bytes():
            raise RuntimeError('not committed or changed: '+str(p))
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            try: item=json.loads(line)
            except json.JSONDecodeError: continue
            if item.get('family_id') == FAMILY or item.get('sample_id') == SAMPLE:
                raise RuntimeError('conflicting prior score '+str(p))
    for line in (OUT/'inputs.sha256').read_text().splitlines():
        expected, name = line.split(None,1)
        if hashlib.sha256((ROOT/name.strip()).read_bytes()).hexdigest() != expected:
            raise RuntimeError('source hash mismatch '+name)


def main():
    verify()
    cols=['player_id','game_id','team','season','week','season_type','passing_tds','rushing_tds']
    try:
        data=pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_week_{year}.csv',usecols=cols,low_memory=False) for year in range(2020,2026)],ignore_index=True)
        teams, coverage=aggregate(data)
        predictions, exclusions=forecasts(teams)
        result={'coverage_games':coverage,'excluded_team_games_insufficient_history':exclusions, **scores(predictions)}
    except (ValueError, KeyError) as exc:
        ABORT.write_text(json.dumps({'round':27875,'status':'ABORTED_UNSCORED','family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc)})+'\n')
        print('ABORTED_UNSCORED:',exc)
        return
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    SCORED.write_text(json.dumps({'round':27875,'status':'SCORED','family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'result':'research/codex_buckwild_2026-11-17/round_27875/results.json','multiplicity':'Holm across two metrics','paper_only':True})+'\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()
