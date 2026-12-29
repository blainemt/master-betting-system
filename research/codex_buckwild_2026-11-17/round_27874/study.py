"""One registered, unpriced, historical home-team goals comparison."""
from collections import defaultdict, deque
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'soccer|home_team_goals_2plus|fixed_nb_dispersion_vs_poisson'
SAMPLE = 'SPAIN-LALIGA-2023-2025-OPENFOOTBALL'
PLAN = LEDGER / 'SOCCER_R27874_HOME_COUNT_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27874_HOME_COUNT_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27874_HOME_COUNT_ABORT.jsonl'
spec = importlib.util.spec_from_file_location('previous', HERE.parent / 'round_27873/study.py')
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def probabilities(mean):
    mu = max(.05, mean)
    r = 1/.15
    q = r/(r+mu)
    return 1-math.exp(-mu)*(1+mu), 1-q**r*(1+r*(1-q))


def forecasts(rows):
    days = defaultdict(list)
    for row in rows:
        days[row[0]].append(row)
    hist = defaultdict(lambda: deque(maxlen=10))
    out, excluded = [], 0
    for day in sorted(days):
        batch = sorted(days[day], key=lambda x:(x[2], x[3]))
        for _, season, home, away, hg, ag in batch:
            if season not in ('2023-24', '2024-25'):
                continue
            if len(hist[home]) < 5:
                excluded += 1
                continue
            base, cand = probabilities(sum(hist[home])/len(hist[home]))
            out.append((str(day), season, int(hg >= 2), base, cand))
        for _, _, home, away, hg, ag in batch:
            hist[home].append(hg)
            hist[away].append(ag)
    return out, excluded


def calculate(rows):
    if len(rows) < 2 or len({r[2] for r in rows}) < 2:
        raise ValueError('insufficient outcomes')
    y, base, cand = np.array([r[2:] for r in rows], dtype=float).T
    if not np.isfinite([base, cand]).all() or np.any(base < 0) or np.any(base > 1) or np.any(cand < 0) or np.any(cand > 1):
        raise ValueError('invalid probability')
    n = len(y)
    rng = np.random.default_rng(27874)
    weights = rng.multinomial(n, np.full(n, 1/n), size=5000)
    results, pvalues = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            bl, cl = (base-y)**2, (cand-y)**2
        else:
            b, c = np.clip(base,.001,.999), np.clip(cand,.001,.999)
            bl = -y*np.log(b)-(1-y)*np.log1p(-b)
            cl = -y*np.log(c)-(1-y)*np.log1p(-c)
        delta = cl-bl
        estimate = float(delta.mean())
        boot = weights@delta/n
        pvalues.append((1+int(np.count_nonzero(np.abs(boot-estimate) >= abs(estimate))))/5001)
        results.append({'metric':metric,'baseline':float(bl.mean()),'candidate':float(cl.mean()),'difference':estimate,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    adjusted = 0.
    for rank, idx in enumerate(np.argsort(pvalues)):
        adjusted = max(adjusted, min(1., (2-rank)*pvalues[idx]))
        results[idx]['holm_p'] = float(adjusted)
    band = (cand >= .7) & (cand <= .9)
    return {'n':n, 'season_n':{s:sum(r[1]==s for r in rows) for s in ('2023-24','2024-25')}, 'first_date':min(r[0] for r in rows), 'last_date':max(r[0] for r in rows), 'hits':int(y.sum()), 'baseline_mean':float(base.mean()), 'candidate_mean':float(cand.mean()), 'band_n':int(band.sum()), 'band_mean':float(cand[band].mean()) if band.any() else None, 'band_hits':int(y[band].sum()), 'metrics':results}


def verify():
    if any(p.exists() for p in (SCORED, ABORT, HERE/'results.json')):
        raise RuntimeError('already resolved')
    for p in (HERE/'PREREG.md', PLAN, HERE/'study.py', HERE/'test_study.py', HERE.parent/'round_27873/study.py'):
        if subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT) != p.read_bytes():
            raise RuntimeError('not committed or changed: '+str(p))
    sample = []
    for path in LEDGER.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not str(rec.get('status','')).startswith('SCORED') and rec.get('record_type') != 'scored_look':
                continue
            if rec.get('family_id') == FAMILY or FAMILY in rec.get('family_ids',[]):
                raise RuntimeError('conflicting family score '+str(path))
            if rec.get('sample_id') == SAMPLE:
                sample.append((path.name, rec.get('round')))
    if sample != [('SOCCER_R27873_TEAM_TOTAL_SCORED.jsonl',27873)]:
        raise RuntimeError('unexpected sample looks '+repr(sample))
    if FAMILY in (ROOT/'research/model_continuous/look_ledger/ledger.json').read_text():
        raise RuntimeError('family conflict in reconstructed ledger')


def main():
    verify()
    rows, coverage = [], []
    try:
        for season, digest in previous.HASHES.items():
            raw = (HERE.parent/'round_27872'/f'spain_{season}.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError('source hash mismatch')
            parsed, info = previous.parse(raw, season)
            rows.extend(parsed)
            coverage.append(info)
        predictions, excluded = forecasts(rows)
        result = calculate(predictions)
        result.update(coverage=coverage, history_excluded=excluded, source_sha256=previous.HASHES)
        verify()
        with (HERE/'results.json').open('x') as f:
            json.dump(result,f,indent=2)
            f.write('\n')
        with SCORED.open('x') as f:
            f.write(json.dumps({'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27874,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':2,'max_scored_looks':3,'n_matches':result['n'],'holm_p':[x['holm_p'] for x in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed historical Spanish games, unpriced; missing finals excluded.'})+'\n')
        print(json.dumps(result,indent=2))
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        with ABORT.open('x') as f:
            f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27874,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc),'coverage':coverage,'counts_as_scored_look':False})+'\n')
        print('ABORT:',exc)

if __name__ == '__main__':
    main()
