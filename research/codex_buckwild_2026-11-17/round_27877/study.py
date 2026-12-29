"""Single registered historical paper-only synthetic total-wedge test."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import tarfile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NHL_R27877_TOTAL_WEDGE_LOOK.jsonl'
SCORED = LEDGER / 'NHL_R27877_TOTAL_WEDGE_SCORED.jsonl'
ABORT = LEDGER / 'NHL_R27877_TOTAL_WEDGE_ABORT.jsonl'
ARCHIVE = ROOT / 'research/codex_buckwild_2026-11-17/round_27876/source_responses.tar.gz'
EXPECTED_HASH = 'ce4eebcb7b7bbdcf2796df1ff1c1dc5cf7da03a4e12e6821255b7c2a85944ce2'
PREREG_COMMIT = '1e5724371'
spec = importlib.util.spec_from_file_location('prior_study', ROOT / 'research/codex_buckwild_2026-11-17/round_27876/study.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def outcomes(g):
    total = g[6] + g[7]
    ot = g[8] in ('OT', 'SO')
    if ot and (abs(g[6] - g[7]) != 1 or total % 2 != 1):
        raise ValueError('post-regulation final cannot reconstruct regulation tie')
    wedge = int(total >= 7) - int(total - int(ot) >= 7)
    assert wedge == int(ot and total == 7)
    return int(ot), int(total == 7), wedge


def predict(games, min_prior=400):
    groups = defaultdict(list)
    for g in games:
        groups[g[2]].append(g)
    n = n_ot = n_seven = n_joint = 0
    rows = []
    for date in sorted(groups):
        day = groups[date]
        for g in day:
            if g[0] >= 2020:
                if n < min_prior:
                    raise ValueError('insufficient previous games')
                baseline = (n_ot + 10)/(n + 40) * (n_seven + 10)/(n + 40)
                candidate = (n_joint + 2.5)/(n + 40)
                ot, seven, y = outcomes(g)
                rows.append((g[1], g[0], baseline, candidate, y, ot, seven))
        for g in day:
            ot, seven, y = outcomes(g)
            n += 1
            n_ot += ot
            n_seven += seven
            n_joint += y
    return rows


def score(rows):
    x = np.array(rows, dtype=float)
    if len(x) < 2 or len(np.unique(x[:, 0])) != len(x) or len(np.unique(x[:, 4])) != 2:
        raise ValueError('need unique games and both event classes')
    base, cand, y = x[:, 2], x[:, 3], x[:, 4]
    rng = np.random.default_rng(27877)
    weights = rng.multinomial(len(x), np.full(len(x), 1/len(x)), size=5000)
    metrics = []
    for name in ('brier', 'log_loss'):
        if name == 'brier':
            a, b = (base-y)**2, (cand-y)**2
        else:
            p, q = np.clip(base, .001, .999), np.clip(cand, .001, .999)
            a = -y*np.log(p)-(1-y)*np.log1p(-p)
            b = -y*np.log(q)-(1-y)*np.log1p(-q)
        d = b-a
        avg = float(d.mean())
        boot = weights @ d / len(x)
        pval = float((1 + np.sum(np.abs(boot-avg) >= abs(avg))) / 5001)
        metrics.append({'metric':name, 'baseline':float(a.mean()), 'candidate':float(b.mean()), 'difference':avg, 'ci95':np.quantile(boot,[.025,.975]).tolist(), 'p_raw':pval})
    adj = 0.
    for rank, i in enumerate(sorted(range(2), key=lambda i:metrics[i]['p_raw'])):
        adj = max(adj, min(1., (2-rank)*metrics[i]['p_raw']))
        metrics[i]['holm_p'] = adj
    band = (cand >= .7) & (cand <= .9)
    return {'n':len(x), 'seasons':dict(Counter(str(int(v)) for v in x[:,1])), 'events':int(y.sum()), 'event_rate':float(y.mean()), 'postreg_rate':float(x[:,5].mean()), 'final_seven_rate':float(x[:,6].mean()), 'baseline_mean':float(base.mean()), 'candidate_mean':float(cand.mean()), 'band_70_90_n':int(band.sum()), 'metrics':metrics}


def main():
    if any(p.exists() for p in (SCORED, ABORT, OUT/'attempt.json')):
        raise RuntimeError('attempt already made; do not rerun')
    rec = json.loads(LOOK.read_text())
    if rec['status'] != 'PLANNED' or rec['sample_look_index'] != 2:
        raise RuntimeError('registration mismatch')
    for path in (OUT/'PREREG.md', LOOK):
        subprocess.run(['git','cat-file','-e',PREREG_COMMIT+':'+str(path.relative_to(ROOT))],cwd=ROOT,check=True)
    (OUT/'attempt.json').write_text('{"status":"started"}\n')
    try:
        if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != EXPECTED_HASH:
            raise ValueError('archive hash mismatch')
        raw = {}
        with tarfile.open(ARCHIVE, 'r:gz') as tar:
            for member in tar.getmembers():
                if not member.isfile() or '/' in member.name or not member.name.endswith('.json'):
                    raise ValueError('unexpected archive member')
                year, team = member.name[:-5].split('_')
                key = (int(year), team)
                if key in raw:
                    raise ValueError('duplicate source')
                raw[key] = tar.extractfile(member).read()
        expected = {(year, team) for year in prior.EXPECTED for team in prior.TEAMS + (['SEA'] if year == 2021 else [])}
        if set(raw) != expected:
            raise ValueError('missing or unexpected team-season')
        games = prior.validate(raw)
        result = score(predict(games))
        result.update({'archive_sha256':EXPECTED_HASH,'source_count':len(raw),'input_games':len(games)})
        (OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
        rec.update({'record_type':'scored_look','status':'SCORED','counts_toward_family_cap':True,'prereg_commit':PREREG_COMMIT,'n_games':result['n'],'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((OUT/'results.json').relative_to(ROOT))})
        SCORED.write_text(json.dumps(rec,sort_keys=True)+'\n')
        (OUT/'attempt.json').write_text('{"status":"completed"}\n')
        print(json.dumps(result,indent=2,sort_keys=True))
    except Exception as exc:
        ABORT.write_text(json.dumps({'record_type':'look_disposition','status':'ABORTED_UNSCORED','round':27877,'family_id':rec['family_id'],'sample_id':rec['sample_id'],'counts_toward_family_cap':False,'reason':str(exc)},sort_keys=True)+'\n')
        raise


if __name__ == '__main__':
    main()
