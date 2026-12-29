"""One-shot, paper-only registered halftime-state comparison."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.request import urlopen
import gzip
import hashlib
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'soccer|second_half_goals_2plus|halftime_tied_group_shrink'
SAMPLE = 'ITALY-SERIEA-2023-2025-OPENFOOTBALL'
PLAN = LEDGER / 'SOCCER_R27881_HALFTIME_STATE_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27881_HALFTIME_STATE_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27881_HALFTIME_STATE_ABORT.jsonl'
SEASONS = ('2021-22', '2022-23', '2023-24', '2024-25')


def parse(raw, season):
    matches = json.loads(raw)['matches']
    if not isinstance(matches, list) or len(matches) != 380:
        raise ValueError('invalid match count')
    year = int(season[:4]); teams = set(); pairs = Counter(); rows = []
    inferred = missing = 0
    for m in matches:
        home, away = m['team1'], m['team2']
        if not isinstance(home, str) or not home.strip() or not isinstance(away, str) or not away.strip() or home == away:
            raise ValueError('invalid team')
        day = date.fromisoformat(m['date'])
        if not date(year, 7, 1) <= day < date(year+1, 7, 1):
            raise ValueError('invalid date')
        valid = lambda x: isinstance(x, list) and len(x) == 2 and all(type(v) is int and v >= 0 for v in x)
        full = m['score']['ft']; half = m['score'].get('ht')
        if not valid(full): raise ValueError('invalid final')
        pairs[home, away] += 1; teams.update((home, away))
        if half is None and full == [0, 0]: half = [0, 0]; inferred += 1
        if half is None: missing += 1; continue
        if not valid(half) or any(a > b for a,b in zip(half, full)):
            raise ValueError('invalid halftime')
        rows.append((day, season, int(half[0] == half[1]), int(sum(full)-sum(half) >= 2)))
    if len(teams) != 20 or any(pairs[h,a] != 1 for h in teams for a in teams if h != a):
        raise ValueError('invalid schedule')
    if len(rows) < 361: raise ValueError('insufficient halftime coverage')
    return rows, {'season':season, 'fixtures':380, 'complete_or_inferred':len(rows), 'inferred_zero_zero':inferred, 'missing_half':missing}


def predict(rows, min_history=400):
    days = defaultdict(list)
    for row in rows: days[row[0]].append(row)
    n = wins = 0; group_n = [0,0]; group_wins = [0,0]; out = []; skipped = 0
    for day in sorted(days):
        batch = days[day]
        for _, season, group, y in batch:
            if season in SEASONS[2:]:
                if n < min_history: skipped += 1; continue
                p = (wins+20)/(n+40)
                q = (group_wins[group]+50*p)/(group_n[group]+50)
                out.append((str(day), season, group, y, p, q))
        for _, _, group, y in batch:
            n += 1; wins += y; group_n[group] += 1; group_wins[group] += y
    return out, skipped


def score(rows, draws=5000):
    if len(rows) < 100 or len({r[3] for r in rows}) != 2: raise ValueError('insufficient evaluation')
    group = np.array([r[2] for r in rows]); y, a, b = np.array([r[3:] for r in rows],dtype=float).T
    n = len(rows); weights = np.random.default_rng(27881).multinomial(n, np.full(n,1/n), size=draws)
    metrics=[]; pvals=[]
    for name in ('brier','log_loss'):
        if name == 'brier': sa, sb = (a-y)**2, (b-y)**2
        else:
            aa, bb = np.clip(a,.001,.999), np.clip(b,.001,.999)
            sa = -y*np.log(aa)-(1-y)*np.log1p(-aa); sb = -y*np.log(bb)-(1-y)*np.log1p(-bb)
        d=sb-sa; point=float(d.mean()); boot=weights@d/n
        pvals.append((1+int(np.count_nonzero(np.abs(boot-point)>=abs(point))))/(draws+1))
        metrics.append({'metric':name,'baseline':float(sa.mean()),'candidate':float(sb.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    prev=0.
    for rank,i in enumerate(np.argsort(pvals)):
        prev=max(prev,min(1.,pvals[i]*(len(pvals)-rank))); metrics[i]['holm_p']=float(prev)
    band=(b>=.7)&(b<=.9)
    return {'n':n,'by_season':{s:sum(r[1]==s for r in rows) for s in SEASONS[2:]},'hits':int(y.sum()),'baseline_mean':float(a.mean()),'candidate_mean':float(b.mean()),'groups':{str(v):{'n':int((group==v).sum()),'hits':int(y[group==v].sum())} for v in (0,1)},'band_n':int(band.sum()),'band_hits':int(y[band].sum()),'band_mean':float(b[band].mean()) if band.any() else None,'metrics':metrics}


def check():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'results.json',HERE/'attempt.json')): raise RuntimeError('attempt already resolved or started')
    for p in (HERE/'PREREG.md',PLAN,HERE/'study.py',HERE/'test_study.py'):
        if subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)!=p.read_bytes():
            raise RuntimeError('uncommitted or modified: '+str(p))
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            try: rec=json.loads(line)
            except json.JSONDecodeError: continue
            if rec.get('family_id')==FAMILY or rec.get('sample_id')==SAMPLE: raise RuntimeError('prior look: '+str(p))
    old=(ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old: raise RuntimeError('older ledger match')


def main():
    check()
    (HERE/'attempt.json').write_text('{"status":"started"}\n')
    rows=[]; coverage=[]; hashes={}
    try:
        for season in SEASONS:
            url=f'https://raw.githubusercontent.com/openfootball/football.json/master/{season}/it.1.json'
            with urlopen(url, timeout=25) as response: raw=response.read(2_000_001)
            if len(raw)>2_000_000: raise ValueError('response too large')
            hashes[season]=hashlib.sha256(raw).hexdigest()
            with (HERE/f'italy_{season}.json.gz').open('xb') as f: f.write(gzip.compress(raw,mtime=0))
            r,c=parse(raw,season); rows.extend(r); coverage.append(c)
        z,skipped=predict(rows); result=score(z); result.update({'coverage':coverage,'warmup_skipped':skipped,'source_sha256':hashes})
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
        rec={'record_type':'scored_look','status':'SCORED','round':27881,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'max_scored_looks':3,'counts_toward_family_cap':True,'results_path':str((HERE/'results.json').relative_to(ROOT)),'prereg_commit':'78d727386','n':result['n'],'holm_tests':2,'note':'Exposed historical halftime state; no price, executable edge or promotion.'}
        with SCORED.open('x') as f: f.write(json.dumps(rec)+'\n')
        print(json.dumps(result,indent=2))
    except Exception as e:
        rec={'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27881,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(e),'note':'One attempt; no rerun or gate relaxation.'}
        with ABORT.open('x') as f: f.write(json.dumps(rec)+'\n')
        raise

if __name__=='__main__': main()
