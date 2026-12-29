"""One paper-only, preregistered retrospective scoring attempt."""
from collections import Counter, defaultdict
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
SAMPLE = 'NETHERLANDS-EREDIVISIE-2023-2025-OPENFOOTBALL'
FAMILY = 'soccer|second_half_goals_2plus|halftime_margin_shrink'
PARSER = ROOT/'research/codex_buckwild_2026-11-17/round_27891/study.py'

def forecast(rows):
    dates = defaultdict(list)
    for row in rows:
        dates[row[0]].append(row)
    n = w = 0
    gn, gw = [0, 0], [0, 0]
    output = []
    for day in sorted(dates):
        pending = []
        for _, season, home, away, hh, ha, fh, fa in dates[day]:
            group = int(abs(hh-ha) >= 2)
            y = int((fh-hh)+(fa-ha) >= 2)
            if season in ('2023-24', '2024-25') and n >= 400:
                baseline = (w+20)/(n+40)
                candidate = (gw[group]+50*baseline)/(gn[group]+50)
                output.append((season, day.isoformat(), group, y, baseline, candidate))
            pending.append((group, y))
        for group, y in pending:
            n += 1; w += y; gn[group] += 1; gw[group] += y
    return output

def score(rows):
    if len(rows) < 100:
        raise ValueError('too few matches')
    y = np.array([r[3] for r in rows], dtype=float)
    if len(set(y)) != 2:
        raise ValueError('one outcome class')
    a = np.array([r[4] for r in rows]); b = np.array([r[5] for r in rows])
    draws = np.random.default_rng(27899).integers(0, len(rows), size=(5000, len(rows)))
    metrics = []
    for name in ('brier', 'log_loss'):
        if name == 'brier':
            la, lb = (a-y)**2, (b-y)**2
        else:
            aa, bb = np.clip(a,.001,.999), np.clip(b,.001,.999)
            la = -(y*np.log(aa)+(1-y)*np.log1p(-aa))
            lb = -(y*np.log(bb)+(1-y)*np.log1p(-bb))
        delta = lb-la
        mean = float(delta.mean()); boot = delta[draws].mean(axis=1)
        p = (1+int(np.count_nonzero(np.abs(boot-mean) >= abs(mean))))/5001
        metrics.append({'metric':name,'baseline':float(la.mean()),'candidate':float(lb.mean()),
                        'difference':mean,'ci95':np.quantile(boot,[.025,.975]).tolist(),'raw':p})
    order = sorted(range(2), key=lambda i:metrics[i]['raw']); running = 0
    for rank,i in enumerate(order):
        running = max(running,min(1,(2-rank)*metrics[i].pop('raw')))
        metrics[i]['holm_p'] = running
    band = (b>=.7)&(b<=.9)
    return {'n':len(rows),'n_dates':len({r[1] for r in rows}),
            'season_counts':dict(Counter(r[0] for r in rows)), 'hits':int(y.sum()),
            'group_counts':{str(k):sum(r[2]==k for r in rows) for k in (0,1)},
            'mean_baseline':float(a.mean()),'mean_candidate':float(b.mean()),
            'band_70_90':{'n':int(band.sum()),'hits':int(y[band].sum()),
                          'mean_p':float(b[band].mean()) if band.any() else None},'metrics':metrics}

def main():
    deps = [HERE/'PREREG.md',HERE/'inputs.sha256',HERE/'parser.sha256',HERE/'study.py',HERE/'test_study.py',LEDGER/'SOCCER_R27899_HALFTIME_GAP_LOOK.jsonl']
    for path in deps:
        committed = subprocess.check_output(['git','show','HEAD:'+str(path.relative_to(ROOT))],cwd=ROOT)
        if committed != path.read_bytes(): raise ValueError('uncommitted study dependency')
    if (HERE/'results.json').exists() or (LEDGER/'SOCCER_R27899_HALFTIME_GAP_SCORED.jsonl').exists() or (LEDGER/'SOCCER_R27899_HALFTIME_GAP_ABORT.jsonl').exists():
        raise ValueError('look already attempted')
    sample_rounds, family_rounds = [], []
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: entry=json.loads(line)
            except (ValueError, TypeError): continue
            if entry.get('sample_id') == SAMPLE: sample_rounds.append(entry.get('round'))
            family=entry.get('family_id','')
            if family.startswith('soccer|second_half_goals_2plus|'):
                family_rounds.append(entry.get('round'))
    if sorted(sample_rounds)!=[27890,27891] or sorted(family_rounds)!=[27887]:
        raise ValueError('unexpected sample or broad family history: '+str((sample_rounds,family_rounds)))
    expected, filename = (HERE/'parser.sha256').read_text().split(maxsplit=1)
    if ROOT/filename.strip()!=PARSER or hashlib.sha256(PARSER.read_bytes()).hexdigest()!=expected:
        raise ValueError('parser hash mismatch')
    spec=spec_from_file_location('parser27891',PARSER); module=module_from_spec(spec); spec.loader.exec_module(module)
    parsed=[]; coverage={}; hashes={}
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        expected, filename=line.split(maxsplit=1); path=ROOT/filename.strip(); raw=path.read_bytes()
        actual=hashlib.sha256(raw).hexdigest()
        if expected!=actual: raise ValueError('input hash mismatch')
        season=path.stem[3:]
        if season not in ('2021-22','2022-23','2023-24','2024-25') or season in hashes: raise ValueError('wrong season')
        games,coverage[season]=module.parse(raw,season); hashes[season]=actual; parsed.extend(games)
    if len(hashes)!=4: raise ValueError('missing season')
    result={'source_sha256':hashes,'source_coverage':coverage,**score(forecast(parsed))}
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
