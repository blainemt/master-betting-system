"""One-shot preregistered historical nonstarter-goalie prior comparison."""
import collections
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'research/codex_manager/builds/2026-12-03_nhl_pricefree/games.json.gz'
EXPECTED = '8cf17df23f0e1a0f8e19f5be857d8ebe9adddde2dde0bb37a644688384de695e'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def historical_games(path):
    """Consume compact ordered JSON objects and stop at the first later-season ID."""
    with gzip.open(path, 'rt', encoding='utf8') as f:
        if f.read(1) != '[':
            raise ValueError('Unexpected archive format')
        last_date = ''
        while True:
            c = f.read(1)
            if c == ']':
                return
            if c == ',':
                c = f.read(1)
            if c != '{' or f.read(5) != '"id":':
                raise ValueError('Expected compact object starting with ID')
            id_chars = ''
            while (c := f.read(1)).isdigit():
                id_chars += c
            if c != ',' or len(id_chars) != 10:
                raise ValueError('Malformed game ID')
            if int(id_chars[:4]) > 2024:
                return
            body = '{"id":' + id_chars + ','
            depth, in_string, escaped = 1, False, False
            while depth:
                c = f.read(1)
                if not c:
                    raise ValueError('Truncated object')
                body += c
                if in_string:
                    if escaped:
                        escaped = False
                    elif c == '\\':
                        escaped = True
                    elif c == '"':
                        in_string = False
                elif c == '"':
                    in_string = True
                elif c in '{[':
                    depth += 1
                elif c in '}]':
                    depth -= 1
            game = json.loads(body)
            if game['date'] < last_date:
                raise ValueError('Archive is not date ordered')
            last_date = game['date']
            yield game


def prepare(games):
    counts = collections.Counter()
    seen = set()
    rows = []
    valid_int = lambda x: isinstance(x, int) and not isinstance(x, bool)
    for g in games:
        gid = str(g.get('id', ''))
        if gid[:6] not in {'202202', '202302', '202402'}:
            continue
        if gid in seen:
            raise ValueError('Duplicate eligible game ID')
        seen.add(gid)
        day = dt.date.fromisoformat(g['date'])
        year = int(gid[:4])
        if not dt.date(year, 7, 1) <= day < dt.date(year + 1, 7, 1):
            raise ValueError('Game ID/date mismatch')
        for side in ('homeTeam', 'awayTeam'):
            goalies = g.get(side, {}).get('goalies')
            if not isinstance(goalies, list) or sum(q.get('starter') is True for q in goalies) != 1:
                counts['ambiguous_team'] += 1
                continue
            for q in goalies:
                if q.get('starter') is not False:
                    continue
                if not (valid_int(q.get('id')) and q['id'] > 0 and valid_int(q.get('sa')) and valid_int(q.get('saves')) and 0 <= q['saves'] <= q['sa']):
                    counts['invalid_relief'] += 1
                    continue
                rows.append({'game': gid, 'date': day.isoformat(), 'goalie': q['id'], 'season': year, 'y': int(q['saves'] >= 10)})
    duplicates = collections.Counter((r['goalie'], r['date']) for r in rows)
    counts['duplicate_goalie_date_removed'] = sum(duplicates[(r['goalie'], r['date'])] > 1 for r in rows)
    rows = [r for r in rows if duplicates[(r['goalie'], r['date'])] == 1]
    rows.sort(key=lambda r: (r['date'], r['game'], r['goalie']))
    history = collections.defaultdict(lambda: collections.deque(maxlen=10))
    scored = []
    for r in rows:
        hist = history[r['goalie']]
        if r['season'] in (2023, 2024) and hist:
            n, k = len(hist), sum(hist)
            scored.append({**r, 'prior_n': n, 'baseline': (k + .5) / (n + 1), 'candidate': (k + 2) / (n + 4)})
        hist.append(r['y'])
    counts['valid_relief_appearances'] = len(rows)
    return scored, dict(counts)


def analyze(rows):
    games = sorted({r['game'] for r in rows})
    if len(rows) < 100 or len(games) < 50:
        raise ValueError('Fixed minimum sample requirement not met')
    y = np.array([r['y'] for r in rows], dtype=float)
    p0 = np.array([r['baseline'] for r in rows])
    p1 = np.array([r['candidate'] for r in rows])
    def losses(p):
        q = np.clip(p, .001, .999)
        return np.column_stack(((p-y)**2, -y*np.log(q)-(1-y)*np.log(1-q)))
    l0, l1 = losses(p0), losses(p1)
    diff = l1-l0
    idx = {g:i for i,g in enumerate(games)}
    group = np.array([idx[r['game']] for r in rows])
    counts = np.bincount(group, minlength=len(games))
    sums = np.column_stack([np.bincount(group, weights=diff[:,j], minlength=len(games)) for j in range(2)])
    weights = np.random.default_rng(27838).multinomial(len(games), np.full(len(games), 1/len(games)), size=5000)
    boot = (weights @ sums) / (weights @ counts)[:,None]
    estimates = diff.mean(axis=0)
    centered = boot-estimates
    raw = (1+(np.abs(centered) >= np.abs(estimates)).sum(axis=0)) / 5001
    order = np.argsort(raw)
    adj = np.empty(2)
    adj[order] = np.maximum.accumulate(np.minimum(1,raw[order]*np.array([2,1])))
    band = (p1 >= .7) & (p1 <= .9)
    return {'n':len(rows),'games':len(games),'seasons':dict(collections.Counter(str(r['season']) for r in rows)),
            'mean_prior_n':float(np.mean([r['prior_n'] for r in rows])), 'hit_rate':float(y.mean()),
            'baseline_probability':float(p0.mean()),'candidate_probability':float(p1.mean()),
            'candidate_band':{'n':int(band.sum()),'mean_p':float(p1[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},
            'metrics':{name:{'baseline':float(l0[:,i].mean()),'candidate':float(l1[:,i].mean()),'difference':float(estimates[i]),
                             'ci95':np.quantile(boot[:,i],[.025,.975]).tolist(),'holm_p':float(adj[i])} for i,name in enumerate(('brier','logloss'))}}


def main():
    if (OUT/'results.json').exists():
        raise SystemExit('Refusing a second score')
    if digest(SOURCE) != EXPECTED:
        raise SystemExit('Source hash mismatch')
    import subprocess
    for path in (OUT/'PREREG.md', ROOT/'research/codex_manager/look_ledger/NHL_R27838_RELIEF_PRIOR_LOOK.jsonl'):
        subprocess.run(['git','cat-file','-e','HEAD:'+str(path.relative_to(ROOT))],cwd=ROOT,check=True)
    rows, exclusions = prepare(historical_games(SOURCE))
    result = analyze(rows)
    result.update({'source_sha256':digest(SOURCE),'exclusions':exclusions})
    if result['source_sha256'] != EXPECTED:
        raise SystemExit('Source changed during study')
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()
