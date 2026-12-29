"""One preregistered exploratory spread/total scoring-environment study."""
from collections import defaultdict, deque
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'soccer|home_margin_2plus_and_total_3plus_joint'
SAMPLE = 'GERMANY-BUNDESLIGA-2023-2025-OPENFOOTBALL'
LOOK = LEDGER / 'SOCCER_R27871_ENVIRONMENT_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27871_ENVIRONMENT_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27871_ENVIRONMENT_ABORT.jsonl'
HASHES = {'2021-22':'f1b9901cffb6b073f389e730213b5f8efe6a9a73b2f86058794f2d0f1dcc54dc','2022-23':'b0c052dc75836dfc6b0d3781d35b828851db7377c9f6ccb39643dbbe1964f3bd','2023-24':'d104edde48a5e254545eac3d3ed379a09801e1ebcef5c6480e28bc36fcfa202d','2024-25':'f473d6595e6c29ebedc08b09177aed6a6b2ff0fa8378b82f51dea469139f44c3'}


def forecasts(games):
    days = defaultdict(list)
    for g in games: days[g[0]].append(g)
    team = defaultdict(lambda: deque(maxlen=10))
    prior = deque(maxlen=300)
    rows = []
    excluded = defaultdict(int)
    for day in sorted(days):
        batch = sorted(days[day], key=lambda g: (g[2], g[3]))
        additions = []
        for _, season, home, away, hg, ag in batch:
            eligible = len(team[home]) >= 5 and len(team[away]) >= 5
            if not eligible:
                if season in ('2324','2425'): excluded['team_history'] += 1
                additions.append(None)
                continue
            high = (np.mean(team[home]) + np.mean(team[away])) / 2 >= 3
            joint = int(hg - ag >= 2 and hg + ag >= 3)
            group = [outcome for old_high, outcome in prior if old_high == high]
            if season in ('2324','2425'):
                if len(prior) < 100: excluded['pooled_history'] += 1
                elif len(group) < 30: excluded['group_history'] += 1
                else:
                    base = (1 + sum(y for _, y in prior)) / (2 + len(prior))
                    candidate = (1 + sum(group)) / (2 + len(group))
                    rows.append((str(day), season, joint, base, candidate, int(high)))
            additions.append((high, joint))
        for game, addition in zip(batch, additions):
            _, _, home, away, hg, ag = game
            if addition is not None: prior.append(addition)
            team[home].append(hg + ag)
            team[away].append(hg + ag)
    return rows, dict(excluded)


def score(rows):
    if len(rows) < 2: raise ValueError('insufficient rows')
    y, base, cand = np.array([r[2:5] for r in rows], float).T
    if len(set(y)) < 2: raise ValueError('insufficient outcomes')
    n = len(y)
    rng = np.random.default_rng(27871)
    weights = rng.multinomial(n, np.full(n, 1/n), size=5000)
    metrics, ps = [], []
    for name in ('brier', 'log_loss'):
        if name == 'brier': a, b = (base-y)**2, (cand-y)**2
        else:
            pa, pb = np.clip(base,.001,.999), np.clip(cand,.001,.999)
            a = -y*np.log(pa) - (1-y)*np.log1p(-pa)
            b = -y*np.log(pb) - (1-y)*np.log1p(-pb)
        d = b-a
        delta = float(d.mean())
        boot = weights @ d / n
        ps.append((1+int(np.count_nonzero(np.abs(boot-delta)>=abs(delta))))/5001)
        metrics.append({'metric':name,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':delta,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    adjusted = 0.
    for rank, idx in enumerate(np.argsort(ps)):
        adjusted=max(adjusted,min(1.,(2-rank)*ps[idx]))
        metrics[idx]['holm_p']=float(adjusted)
    band = (cand>=.7)&(cand<=.9)
    return {'n':n,'date_min':min(r[0] for r in rows),'date_max':max(r[0] for r in rows), 'by_season':{s:sum(r[1]==s for r in rows) for s in ('2324','2425')},'high_group_n':sum(r[5] for r in rows),'hits':int(y.sum()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'band_n':int(band.sum()),'band_mean':float(cand[band].mean()) if band.any() else None,'band_hits':int(y[band].sum()),'metrics':metrics}


def verify_committed(path):
    if subprocess.check_output(['git','show','HEAD:'+str(path.relative_to(ROOT))], cwd=ROOT) != path.read_bytes():
        raise RuntimeError('uncommitted or modified: '+str(path))


def check():
    if any(p.exists() for p in (SCORED, ABORT, HERE/'results.json')): raise RuntimeError('look already resolved')
    for p in (HERE/'PREREG.md',LOOK,HERE/'study.py',HERE/'test_study.py',HERE.parent/'round_27860/study.py',HERE.parent/'round_27856/study.py'):
        verify_committed(p)
    matches, family = set(), set()
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: record=json.loads(line)
            except json.JSONDecodeError: continue
            if record.get('sample_id') == SAMPLE: matches.add(path.name)
            if str(record.get('family_id','')).startswith(FAMILY+'|') or record.get('broad_family') == FAMILY: family.add(path.name)
    if matches != {'SOCCER_R27869_MARGIN_SCORED.jsonl','SOCCER_R27870_SPREAD_TOTAL_SCORED.jsonl'}: raise RuntimeError('sample records changed: '+str(matches))
    if family != {'SOCCER_R27870_SPREAD_TOTAL_SCORED.jsonl'}: raise RuntimeError('family records changed: '+str(family))
    old=(ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old: raise RuntimeError('older ledger family/sample match')


def main():
    check()
    try:
        spec=importlib.util.spec_from_file_location('parser',HERE.parent/'round_27860/study.py')
        parser=importlib.util.module_from_spec(spec); spec.loader.exec_module(parser)
        games=[]
        for season, digest in HASHES.items():
            raw=(HERE.parent/'round_27869'/f'germany_{season}.json').read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('source hash mismatch')
            games.extend(parser.parse(raw, season, 306))
        rows, excluded = forecasts(games)
        result=score(rows); result['excluded']=excluded; result['source_sha256']=HASHES
        check()
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
        record={'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27871,'family_id':FAMILY+'|scoring_environment_conditioned_rate','broad_family':FAMILY,'broad_family_look_index':2,'sample_id':SAMPLE,'sample_look_index':3,'sample_status':'CLOSED','n_games':result['n'],'holm_p':[x['holm_p'] for x in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed historical unpriced analysis, no promotion.'}
        with SCORED.open('x') as f: f.write(json.dumps(record)+'\n')
        print(json.dumps(result,indent=2))
    except Exception as exc:
        with ABORT.open('x') as f: f.write(json.dumps({'status':'ABORTED_UNSCORED','round':27871,'family_id':FAMILY+'|scoring_environment_conditioned_rate','sample_id':SAMPLE,'reason':str(exc)})+'\n')
        raise

if __name__ == '__main__': main()
