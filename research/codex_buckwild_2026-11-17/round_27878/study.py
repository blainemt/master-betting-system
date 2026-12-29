"""R27878 fixed NHL previous-night overtime, paper-only historical comparison."""
from collections import Counter, defaultdict
from datetime import date, timedelta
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
LOOK = LEDGER / 'NHL_R27878_PRIOR_OT_LOOK.jsonl'
SCORED = LEDGER / 'NHL_R27878_PRIOR_OT_SCORED.jsonl'
ABORT = LEDGER / 'NHL_R27878_PRIOR_OT_ABORT.jsonl'
ARCHIVE = ROOT / 'research/codex_buckwild_2026-11-17/round_27876/source_responses.tar.gz'
HASH = 'ce4eebcb7b7bbdcf2796df1ff1c1dc5cf7da03a4e12e6821255b7c2a85944ce2'
spec = importlib.util.spec_from_file_location('round_27876', ROOT / 'research/codex_buckwild_2026-11-17/round_27876/study.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def predict(games, min_prior=400):
    groups = defaultdict(list)
    for g in games:
        groups[g[2]].append(g)
    previous = {}
    n = wins = 0
    gn = [0, 0]
    gw = [0, 0]
    rows = []
    for day in sorted(groups):
        date_obj = date.fromisoformat(day)
        pending = []
        for g in groups[day]:
            home, away = g[4], g[5]
            if home not in previous or away not in previous:
                continue
            group = int(any(previous[t][0] == date_obj-timedelta(days=1) and previous[t][1] for t in (home, away)))
            y = int(g[6] + g[7] >= 7)
            if g[0] >= 2020:
                if n < min_prior:
                    raise ValueError('insufficient prior eligible games')
                base = (wins + 20)/(n + 40)
                candidate = (gw[group] + 50*base)/(gn[group] + 50)
                rows.append((g[1], g[0], base, candidate, y, group))
            pending.append((group, y))
        for group, y in pending:
            n += 1
            wins += y
            gn[group] += 1
            gw[group] += y
        for g in groups[day]:
            for team in g[4:6]:
                previous[team] = (date_obj, g[8] in ('OT','SO'))
    return rows


def score(rows):
    x = np.asarray(rows, dtype=float)
    if len(x) < 2 or len(np.unique(x[:,0])) != len(x) or len(np.unique(x[:,4])) != 2:
        raise ValueError('invalid evaluation rows')
    base, cand, y = x[:,2], x[:,3], x[:,4]
    rng = np.random.default_rng(27878)
    weights = rng.multinomial(len(x), np.full(len(x), 1/len(x)), size=5000)
    metrics = []
    for name in ('brier','log_loss'):
        if name == 'brier':
            a,b = (base-y)**2,(cand-y)**2
        else:
            p,q = np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a = -y*np.log(p)-(1-y)*np.log1p(-p)
            b = -y*np.log(q)-(1-y)*np.log1p(-q)
        d = b-a
        avg = float(d.mean())
        boot = weights @ d / len(x)
        pv = float((1+np.sum(np.abs(boot-avg)>=abs(avg)))/5001)
        metrics.append({'metric':name,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':avg,'ci95':np.quantile(boot,[.025,.975]).tolist(),'p_raw':pv})
    adj = 0.
    for rank, i in enumerate(sorted(range(2), key=lambda i:metrics[i]['p_raw'])):
        adj = max(adj, min(1., (2-rank)*metrics[i]['p_raw']))
        metrics[i]['holm_p'] = adj
    segments = {}
    for k in (0,1):
        s = x[x[:,5] == k]
        segments[str(k)] = {'n':len(s),'events':int(s[:,4].sum()),'event_rate':float(s[:,4].mean()) if len(s) else None,'baseline_mean':float(s[:,2].mean()) if len(s) else None,'candidate_mean':float(s[:,3].mean()) if len(s) else None}
    band = (cand>=.7)&(cand<=.9)
    return {'n':len(x),'seasons':dict(Counter(str(int(v)) for v in x[:,1])),'groups':segments,'events':int(y.sum()),'event_rate':float(y.mean()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'band_70_90_n':int(band.sum()),'metrics':metrics}


def main():
    if any(p.exists() for p in (SCORED, ABORT, OUT/'attempt.json')):
        raise RuntimeError('attempt already made; do not rerun')
    rec = json.loads(LOOK.read_text())
    if rec['status'] != 'PLANNED' or rec['sample_look_index'] != 3:
        raise ValueError('registration mismatch')
    for path in (OUT/'PREREG.md', LOOK, OUT/'study.py', OUT/'test_study.py'):
        subprocess.run(['git','cat-file','-e','HEAD:'+str(path.relative_to(ROOT))],cwd=ROOT,check=True)
    (OUT/'attempt.json').write_text('{"status":"started"}\n')
    try:
        if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != HASH:
            raise ValueError('source hash mismatch')
        raw = {}
        with tarfile.open(ARCHIVE,'r:gz') as tar:
            for m in tar.getmembers():
                if not m.isfile() or '/' in m.name or not m.name.endswith('.json'):
                    raise ValueError('unexpected archive member')
                year, team = m.name[:-5].split('_')
                key = (int(year),team)
                if key in raw:
                    raise ValueError('duplicate source')
                raw[key] = tar.extractfile(m).read()
        expected = {(year,team) for year in prior.EXPECTED for team in prior.TEAMS + (['SEA'] if year == 2021 else [])}
        if set(raw) != expected:
            raise ValueError('missing or extra team-season')
        games = prior.validate(raw)
        result = score(predict(games))
        result.update({'archive_sha256':HASH,'source_count':len(raw),'input_games':len(games)})
        (OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
        rec.update({'record_type':'scored_look','status':'SCORED','counts_toward_family_cap':True,'n_games':result['n'],'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((OUT/'results.json').relative_to(ROOT)),'sample_status':'CLOSED'})
        SCORED.write_text(json.dumps(rec,sort_keys=True)+'\n')
        (OUT/'attempt.json').write_text('{"status":"completed"}\n')
        print(json.dumps(result,indent=2,sort_keys=True))
    except Exception as exc:
        ABORT.write_text(json.dumps({'record_type':'look_disposition','status':'ABORTED_UNSCORED','round':27878,'family_id':rec['family_id'],'sample_id':rec['sample_id'],'counts_toward_family_cap':False,'reason':str(exc)},sort_keys=True)+'\n')
        raise


if __name__ == '__main__':
    main()
