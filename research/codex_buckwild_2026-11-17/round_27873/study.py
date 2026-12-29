"""One pre-registered historical soccer joint-probability comparison."""
from collections import Counter, defaultdict, deque
from datetime import date
from pathlib import Path
import hashlib
import json
import math
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'soccer|home_team_2plus_and_match_total_3plus|poisson_overlap_vs_independence'
SAMPLE = 'SPAIN-LALIGA-2023-2025-OPENFOOTBALL'
PLAN = LEDGER / 'SOCCER_R27873_TEAM_TOTAL_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27873_TEAM_TOTAL_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27873_TEAM_TOTAL_ABORT.jsonl'
HASHES = {'2021-22':'7beb67dd49d7132bf9f7baea540342439b97ed4a7b21ffb90d3231a402c54d02', '2022-23':'0204c66c919c2cd5cc3d1ba26be4f68592e4e173843162a9e6755182ccf83778', '2023-24':'e4c1e1a958f224ba3c815c898982ab495b9577315cc58ee7a5e7b532960f738b', '2024-25':'da5bfa1b3634e1039d9e71aec50bdc847f8761189e3de235a4e730e0dc64ca38'}


def parse(raw, season):
    matches = json.loads(raw)['matches']
    if not isinstance(matches, list) or len(matches) != 380: raise ValueError('fixture count')
    year = int(season[:4]); teams = set(); pairs = Counter(); rows = []; missing = 0
    for m in matches:
        h, a = m['team1'], m['team2']
        if not isinstance(h, str) or not h.strip() or not isinstance(a, str) or not a.strip() or h == a: raise ValueError('invalid teams')
        d = date.fromisoformat(m['date'])
        if not date(year, 7, 1) <= d < date(year+1, 7, 1): raise ValueError('invalid date')
        teams.update((h, a)); pairs[h, a] += 1
        score = m.get('score')
        if score is None or (isinstance(score, dict) and 'ft' not in score):
            missing += 1
            continue
        if not isinstance(score, dict): raise ValueError('invalid score object')
        ft = score['ft']
        if not isinstance(ft, list) or len(ft) != 2 or any(type(x) is not int or x < 0 for x in ft): raise ValueError('invalid final')
        rows.append((d, season, h, a, ft[0], ft[1]))
    if len(teams) != 20 or any(pairs[h, a] != 1 for h in teams for a in teams if h != a): raise ValueError('incomplete double round robin')
    if missing > 10: raise ValueError('missing final gate')
    return rows, {'season':season, 'fixtures':len(matches), 'valid_finals':len(rows), 'missing_finals':missing}


def probabilities(x, z):
    x = max(.05, x); z = max(.05, z); t = x+z
    pa = 1-math.exp(-x)*(1+x)
    pb = 1-math.exp(-t)*(1+t+t*t/2)
    return pa*pb, pa-math.exp(-t)*x*x/2


def forecasts(rows):
    days = defaultdict(list)
    for row in rows: days[row[0]].append(row)
    hist = defaultdict(lambda: deque(maxlen=10)); out = []; excluded = 0
    for d in sorted(days):
        batch = sorted(days[d], key=lambda r: (r[2], r[3]))
        for _, season, h, a, hg, ag in batch:
            if season not in ('2023-24','2024-25'): continue
            if len(hist[h]) < 5 or len(hist[a]) < 5:
                excluded += 1
                continue
            b, c = probabilities(sum(hist[h])/len(hist[h]), sum(hist[a])/len(hist[a]))
            out.append((str(d),season,int(hg>=2 and hg+ag>=3),b,c))
        for _, _, h, a, hg, ag in batch:
            hist[h].append(hg); hist[a].append(ag)
    return out, excluded


def calculate(rows):
    if len(rows) < 2 or len({r[2] for r in rows}) < 2: raise ValueError('insufficient outcomes')
    y, base, cand = np.array([r[2:] for r in rows], dtype=float).T
    if not np.all(np.isfinite([base,cand])) or np.any(base<0) or np.any(cand>1): raise ValueError('invalid probability')
    n = len(y); rng = np.random.default_rng(27873)
    weights = rng.multinomial(n,np.full(n,1/n),size=5000)
    metrics=[]; raw=[]
    for metric in ('brier','log_loss'):
        if metric == 'brier': bl=(base-y)**2; cl=(cand-y)**2
        else:
            b=np.clip(base,.001,.999); c=np.clip(cand,.001,.999)
            bl=-y*np.log(b)-(1-y)*np.log1p(-b); cl=-y*np.log(c)-(1-y)*np.log1p(-c)
        delta=cl-bl; estimate=float(delta.mean()); boot=weights@delta/n
        raw.append((1+int(np.count_nonzero(np.abs(boot-estimate)>=abs(estimate))))/5001)
        metrics.append({'metric':metric,'baseline':float(bl.mean()),'candidate':float(cl.mean()),'difference':estimate,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    adjusted=0.
    for rank, idx in enumerate(np.argsort(raw)):
        adjusted=max(adjusted,min(1.,(2-rank)*raw[idx])); metrics[idx]['holm_p']=float(adjusted)
    band=(cand>=.7)&(cand<=.9)
    return {'n':n,'season_n':{s:sum(r[1]==s for r in rows) for s in ('2023-24','2024-25')}, 'first_date':min(r[0] for r in rows),'last_date':max(r[0] for r in rows),'hits':int(y.sum()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'band_n':int(band.sum()),'band_mean':float(cand[band].mean()) if band.any() else None,'band_hits':int(y[band].sum()),'metrics':metrics}


def verify():
    if any(p.exists() for p in (SCORED, ABORT, HERE/'results.json')): raise RuntimeError('already resolved')
    for p in (HERE/'PREREG.md',PLAN,HERE/'study.py',HERE/'test_study.py'):
        if subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT) != p.read_bytes(): raise RuntimeError('not committed or changed: '+str(p))
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: rec=json.loads(line)
            except json.JSONDecodeError: continue
            if rec.get('family_id') == FAMILY or rec.get('sample_id') == SAMPLE: raise RuntimeError('conflicting scored family or sample: '+str(path))
    old=(ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old: raise RuntimeError('conflict in older ledger')


def main():
    verify(); rows=[]; coverage=[]
    try:
        for season, digest in HASHES.items():
            raw=(HERE.parent/'round_27872'/f'spain_{season}.json').read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('source hash mismatch')
            parsed, info=parse(raw,season); rows.extend(parsed); coverage.append(info)
        predictions, excluded=forecasts(rows); result=calculate(predictions)
        result.update(coverage=coverage,history_excluded=excluded,source_sha256=HASHES)
        verify()
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
        with SCORED.open('x') as f: f.write(json.dumps({'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27873,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'max_scored_looks':3,'n_matches':result['n'],'holm_p':[x['holm_p'] for x in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Retrospective exposed, unpriced. Missing finals excluded.'})+'\n')
        print(json.dumps(result,indent=2))
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        with ABORT.open('x') as f: f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27873,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc),'coverage':coverage,'counts_as_scored_look':False})+'\n')
        print('ABORT:',exc)

if __name__ == '__main__': main()
