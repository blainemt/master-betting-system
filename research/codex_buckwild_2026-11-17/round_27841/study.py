"""One-shot, prequential WNBA historical totals study; no market or live inputs."""
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
import bisect
import gzip
import hashlib
import json
import math
import subprocess
import urllib.request

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'WNBA_R27841_TOTAL_RESIDUAL_LOOK.jsonl'
SCORED = LEDGER / 'WNBA_R27841_TOTAL_RESIDUAL_SCORED.jsonl'
FAMILY = 'wnba|game_total_161|empirical_residual_cdf_vs_normal'
SAMPLE = 'WNBA-GAME-TOTAL-2024-2025-ESPN'
COMMIT = 'a5c71b772'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('A result already exists; one-shot study')
    for path in (HERE / 'PREREG.md', LOOK):
        saved = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if path.read_bytes() != saved:
            raise RuntimeError('Committed registration does not match')
    entry = json.loads(LOOK.read_text())
    if (entry['family_id'], entry['sample_id'], entry['status']) != (FAMILY, SAMPLE, 'PLANNED'):
        raise RuntimeError('Wrong registration')
    for ident in (FAMILY, SAMPLE):
        found = subprocess.run(['rg', '-l', '-F', ident, str(LEDGER), '-g', '*SCORED.jsonl'], capture_output=True, text=True)
        if found.returncode not in (0, 1) or found.stdout.strip():
            raise RuntimeError('Prior scored look or failed ledger search')


def acquire():
    custody()
    for year in range(2022, 2026):
        dest = HERE / f'espn_{year}.json.gz'
        if dest.exists():
            raise RuntimeError('Source exists; do not replace captured bytes')
        url = f'https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard?dates={year}&limit=1000'
        req = urllib.request.Request(url, headers={'User-Agent':'research-historical-score-study/1.0'})
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read(12_000_001)
        if len(raw) > 12_000_000:
            raise ValueError('Response too large')
        # Persist source before validating/constructing outcomes.
        with dest.open('xb') as f:
            with gzip.GzipFile(fileobj=f, mode='wb', mtime=0) as z:
                z.write(raw)
    print('Archived four ESPN historical responses; no scores calculated.')


def parse_sources(payloads, min_games=100):
    games, seen, counts = [], {}, {}
    for year in range(2022, 2026):
        payload = payloads[year]
        if not isinstance(payload, dict) or not isinstance(payload.get('events'), list):
            raise ValueError('Malformed event array')
        events = payload['events']
        if len(events) >= 1000:
            raise ValueError('Provider limit reached')
        eligible = 0
        for event in events:
            season = event.get('season', {})
            if season.get('year') != year or season.get('type') != 2:
                continue
            cs = event.get('competitions')
            if not isinstance(cs, list) or len(cs) != 1:
                raise ValueError('Ambiguous competition')
            c = cs[0]
            if c.get('status', {}).get('type', {}).get('completed') is not True:
                continue
            game_id = str(event.get('id', ''))
            try:
                dt = datetime.fromisoformat(event['date'].replace('Z', '+00:00'))
                if dt.tzinfo is None:
                    raise ValueError('Naive date')
                dt = dt.astimezone(timezone.utc)
                competitors = c['competitors']
                if len(competitors) != 2:
                    raise ValueError('wrong count')
                sides = {x['homeAway']: x for x in competitors}
                if set(sides) != {'home','away'} or not game_id:
                    raise ValueError('invalid sides or id')
                ids = [str(sides[s]['team']['id']) for s in ('home','away')]
                values = [sides[s]['score'] for s in ('home','away')]
                if any(not v.isdigit() for v in values) or not all(ids) or ids[0] == ids[1]:
                    raise ValueError('bad score or teams')
                scores = [int(v) for v in values]
                if dt.year != year:
                    raise ValueError('wrong season year')
            except (KeyError, TypeError, AttributeError) as e:
                raise ValueError('Malformed eligible event') from e
            record = (game_id, year, dt.date().isoformat(), ids[0], ids[1], sum(scores))
            if game_id in seen:
                if seen[game_id] != record:
                    raise ValueError('Inconsistent duplicate game ID')
                continue
            seen[game_id] = record
            games.append(record)
            eligible += 1
        if eligible < min_games:
            raise ValueError(f'Incomplete or insufficient source {year}: {eligible}')
        counts[str(year)] = {'source_events':len(events),'final_regular_games':eligible}
    return games, counts


def forecasts(games, min_history=5, min_residuals=100):
    history = defaultdict(lambda: deque(maxlen=5))
    residuals, predictions = [], []
    ordered = sorted(games, key=lambda row: (row[2], row[0]))
    for day in sorted({row[2] for row in ordered}):
        today = [row for row in ordered if row[2] == day]
        pending = []
        for game_id, year, _, home, away, total in today:
            h, a = history[(year, home)], history[(year, away)]
            if len(h) < min_history or len(a) < min_history:
                continue
            mu = (sum(h)/len(h) + sum(a)/len(a))/2
            residual = total - mu
            if year in (2024, 2025) and len(residuals) >= min_residuals:
                arr = np.asarray(residuals, dtype=float)
                sd, mean = float(arr.std()), float(arr.mean())
                if not math.isfinite(sd) or sd < 1:
                    raise ValueError('Degenerate residual scale')
                t = 160.5 - mu
                normal = .5 * math.erfc((t - mean) / (sd * math.sqrt(2)))
                empirical = (1 + len(arr) - bisect.bisect_right(residuals, t))/(len(arr)+2)
                predictions.append((game_id, year, day, int(total >= 161), normal, empirical))
            pending.append(residual)
        # Same-day scores never enter same-day features or residual fits.
        for residual in pending:
            bisect.insort(residuals, residual)
        for _, year, _, home, away, total in today:
            history[(year, home)].append(total)
            history[(year, away)].append(total)
    return predictions


def score(predictions, draws=5000, seed=27841):
    if len(predictions) < 100 or len({r[0] for r in predictions}) != len(predictions):
        raise ValueError('Insufficient or duplicate test games')
    rows = np.array([[r[3],r[4],r[5]] for r in predictions], dtype=float)
    y, baseline, candidate = rows.T
    if len(set(y)) != 2 or not np.isfinite(rows).all() or ((rows < 0) | (rows > 1)).any():
        raise ValueError('Invalid outcomes or probabilities')
    rng = np.random.default_rng(seed)
    n = len(y)
    weights = rng.multinomial(n, np.full(n,1/n), size=draws)
    metrics, ps = [], []
    for name in ('brier', 'log_loss'):
        if name == 'brier':
            old, new = (baseline-y)**2, (candidate-y)**2
        else:
            oldp, newp = np.clip(baseline,.001,.999), np.clip(candidate,.001,.999)
            old = -(y*np.log(oldp)+(1-y)*np.log1p(-oldp))
            new = -(y*np.log(newp)+(1-y)*np.log1p(-newp))
        delta = new-old
        point = float(delta.mean())
        boot = weights @ delta / n
        ps.append((1 + int((np.abs(boot-point) >= abs(point)).sum()))/(draws+1))
        metrics.append({'metric':name,'baseline':float(old.mean()),'candidate':float(new.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    last = 0.
    for rank, i in enumerate(np.argsort(ps)):
        last = max(last, min(1., (len(ps)-rank)*ps[i]))
        metrics[i]['holm_p'] = float(last)
    band = (candidate >= .7) & (candidate <= .9)
    return {'n_games':n,'by_season':{str(y):sum(r[1]==y for r in predictions) for y in (2024,2025)},'baseline_mean':float(baseline.mean()),'candidate_mean':float(candidate.mean()),'observed_rate':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(candidate[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None,'metrics':metrics}


def main():
    import sys
    if sys.argv[1:] == ['acquire']:
        acquire()
        return
    if sys.argv[1:] != ['score']:
        raise ValueError('Use acquire or score')
    custody()
    files = [HERE / f'espn_{year}.json.gz' for year in range(2022,2026)]
    before = {p.name:sha(p) for p in files}
    payloads = {year:json.loads(gzip.decompress(p.read_bytes())) for year,p in zip(range(2022,2026),files)}
    games, counts = parse_sources(payloads)
    predictions = forecasts(games)
    results = score(predictions)
    if before != {p.name:sha(p) for p in files}:
        raise RuntimeError('Source changed during score')
    results.update({'source_sha256':before,'source_counts':counts,'prereg_commit':COMMIT})
    with (HERE/'results.json').open('x') as f:
        json.dump(results,f,indent=2,allow_nan=False); f.write('\n')
    entry = {'record_type':'scored_look','status':'SCORED','round':27841,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':1,'max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':COMMIT,'n_games':results['n_games'],'holm_p':[m['holm_p'] for m in results['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'note':'Historical retrospective scoreboard; synthetic total; no matched ask or promotion.'}
    with SCORED.open('x') as f:
        f.write(json.dumps(entry,sort_keys=True)+'\n')
    print(json.dumps(results,indent=2))

if __name__ == '__main__':
    main()
