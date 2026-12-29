"""Single registered historical league-congestion comparison; paper only."""
from collections import defaultdict, deque
from datetime import timedelta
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
FAMILY = 'soccer|match_total_2p5|league_three_in_eight_congestion_shrink'
SAMPLE = 'SPAIN-LALIGA-2023-2025-OPENFOOTBALL'
PLAN = LEDGER / 'SOCCER_R27879_CONGESTION_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27879_CONGESTION_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27879_CONGESTION_ABORT.jsonl'
PRIOR = HERE.parent / 'round_27873/study.py'
spec = importlib.util.spec_from_file_location('round27873', PRIOR)
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def forecasts(rows, min_prior=400):
    days = defaultdict(list)
    for row in rows:
        days[row[0]].append(row)
    history = defaultdict(deque)
    n = wins = 0
    group_n = [0, 0]
    group_wins = [0, 0]
    out, excluded = [], {'no_prior_team': 0, 'warmup_count': 0}
    for day in sorted(days):
        batch = sorted(days[day], key=lambda r: (r[2], r[3]))
        pending = []
        for _, season, home, away, hg, ag in batch:
            if not history[home] or not history[away]:
                if season in ('2023-24', '2024-25'):
                    excluded['no_prior_team'] += 1
                continue
            since = day - timedelta(days=7)
            group = int(sum(since <= d < day for d in history[home]) >= 2 or
                        sum(since <= d < day for d in history[away]) >= 2)
            y = int(hg + ag >= 3)
            if season in ('2023-24', '2024-25'):
                if n < min_prior:
                    excluded['warmup_count'] += 1
                else:
                    baseline = (wins + 20) / (n + 40)
                    candidate = (group_wins[group] + 50 * baseline) / (group_n[group] + 50)
                    out.append((str(day), season, y, baseline, candidate, group))
            pending.append((group, y))
        for group, y in pending:
            n += 1
            wins += y
            group_n[group] += 1
            group_wins[group] += y
        for _, _, home, away, _, _ in batch:
            history[home].append(day)
            history[away].append(day)
    return out, excluded


def calculate(rows):
    if len(rows) < 2 or len({r[2] for r in rows}) < 2:
        raise ValueError('insufficient outcomes')
    data = np.array([r[2:] for r in rows], dtype=float)
    y, base, cand, groups = data.T
    if not np.isfinite(data).all() or np.any(base <= 0) or np.any(base >= 1) or np.any(cand <= 0) or np.any(cand >= 1):
        raise ValueError('invalid probability')
    n = len(rows)
    rng = np.random.default_rng(27879)
    weights = rng.multinomial(n, np.full(n, 1 / n), size=5000)
    metrics, raw_p = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            bl, cl = (base-y)**2, (cand-y)**2
        else:
            b, c = np.clip(base, .001, .999), np.clip(cand, .001, .999)
            bl = -y*np.log(b)-(1-y)*np.log1p(-b)
            cl = -y*np.log(c)-(1-y)*np.log1p(-c)
        delta = cl-bl
        estimate = float(delta.mean())
        boot = weights @ delta / n
        p = (1+int(np.count_nonzero(np.abs(boot-estimate) >= abs(estimate))))/5001
        raw_p.append(p)
        metrics.append({'metric':metric, 'baseline':float(bl.mean()), 'candidate':float(cl.mean()),
                        'difference':estimate, 'ci95':np.quantile(boot,[.025,.975]).tolist()})
    adjusted = 0.
    for rank, index in enumerate(np.argsort(raw_p)):
        adjusted = max(adjusted, min(1., (2-rank)*raw_p[index]))
        metrics[index]['holm_p'] = float(adjusted)
    band = (cand >= .7) & (cand <= .9)
    by_group = {}
    for g in (0,1):
        mask = groups == g
        by_group[str(g)] = {'n':int(mask.sum()), 'hits':int(y[mask].sum()),
                            'baseline_mean':float(base[mask].mean()) if mask.any() else None,
                            'candidate_mean':float(cand[mask].mean()) if mask.any() else None}
    return {'n':n, 'season_n':{s:sum(r[1] == s for r in rows) for s in ('2023-24','2024-25')},
            'first_date':min(r[0] for r in rows), 'last_date':max(r[0] for r in rows),
            'hits':int(y.sum()), 'baseline_mean':float(base.mean()), 'candidate_mean':float(cand.mean()),
            'groups':by_group, 'band_n':int(band.sum()),
            'band_mean':float(cand[band].mean()) if band.any() else None,
            'band_hits':int(y[band].sum()), 'metrics':metrics}


def verify():
    if any(p.exists() for p in (SCORED, ABORT, HERE/'results.json')):
        raise RuntimeError('already resolved')
    for path in (HERE/'PREREG.md', PLAN, HERE/'study.py', HERE/'test_study.py', PRIOR):
        actual = subprocess.check_output(['git', 'show', 'HEAD:'+str(path.relative_to(ROOT))], cwd=ROOT)
        if actual != path.read_bytes():
            raise RuntimeError('uncommitted or changed protocol, code or dependency: '+str(path))
    seen = []
    for path in LEDGER.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not str(rec.get('status','')).startswith('SCORED') and rec.get('record_type') != 'scored_look':
                continue
            if rec.get('family_id') == FAMILY or FAMILY in rec.get('family_ids',[]):
                raise RuntimeError('conflicting scored family '+str(path))
            if rec.get('sample_id') == SAMPLE:
                seen.append(rec.get('round'))
    if sorted(seen) != [27873, 27874]:
        raise RuntimeError('unexpected existing sample looks '+repr(seen))
    old = (ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old:
        raise RuntimeError('conflict with reconstructed ledger')


def main():
    verify()
    try:
        rows, coverage = [], []
        for season, digest in previous.HASHES.items():
            raw = (HERE.parent/'round_27872'/f'spain_{season}.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError('source hash mismatch')
            parsed, info = previous.parse(raw, season)
            rows.extend(parsed)
            coverage.append(info)
        predictions, excluded = forecasts(rows)
        result = calculate(predictions)
        result.update(coverage=coverage, excluded=excluded, source_sha256=previous.HASHES)
        verify()
        with (HERE/'results.json').open('x') as f:
            json.dump(result, f, indent=2)
            f.write('\n')
        with SCORED.open('x') as f:
            f.write(json.dumps({'record_type':'scored_look','status':'SCORED_EXPLORATORY',
                'round':27879,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,
                'sample_look_index':3,'max_scored_looks':3,'sample_status':'CLOSED',
                'n_matches':result['n'],'holm_p':[m['holm_p'] for m in result['metrics']],
                'results_path':str((HERE/'results.json').relative_to(ROOT)),
                'note':'Final broad match-sample look; exposed historical data; no market prices.'})+'\n')
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        with ABORT.open('x') as f:
            f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED',
                'round':27879,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc)})+'\n')
        raise


if __name__ == '__main__':
    main()
