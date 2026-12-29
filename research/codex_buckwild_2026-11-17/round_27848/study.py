"""One-shot, preregistered public historical college football study."""
import collections
import datetime as dt
import gzip
import hashlib
import json
import math
import urllib.request
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FINISHED = LEDGER / 'NCAAF_R27848_TOTAL_SCORED.jsonl'
ABORT = LEDGER / 'NCAAF_R27848_TOTAL_ABORT.jsonl'
YEARS = (2022, 2023, 2024, 2025)


def parse(doc, year):
    events = doc.get('events')
    if not isinstance(events, list):
        raise ValueError(f'{year}: no events array')
    # ESPN's scoreboard may paginate. No silent truncation.
    count = doc.get('count')
    if isinstance(count, int) and count > len(events):
        raise ValueError(f'{year}: truncated {len(events)}/{count}')
    if len(events) >= 2000:
        raise ValueError(f'{year}: at request limit')
    rows = []
    skipped = collections.Counter()
    for e in events:
        s = e.get('season') or {}
        if s.get('year') != year or s.get('type') != 2:
            skipped['other_season_or_type'] += 1
            continue
        comps = e.get('competitions') or []
        if len(comps) != 1:
            raise ValueError(f'{year}: expected one competition')
        c = comps[0]
        if not ((c.get('status') or e.get('status') or {}).get('type') or {}).get('completed'):
            skipped['not_final'] += 1
            continue
        teams = c.get('competitors') or []
        sides = {x.get('homeAway'): x for x in teams}
        if len(teams) != 2 or set(sides) != {'home', 'away'}:
            raise ValueError(f'{year}: invalid sides')
        h, a = sides['home'], sides['away']
        h_id, a_id = (h.get('team') or {}).get('id'), (a.get('team') or {}).get('id')
        if not e.get('id') or not h_id or not a_id or h_id == a_id:
            raise ValueError(f'{year}: invalid identity')
        try:
            hs, aw = int(h['score']), int(a['score'])
            date = dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(dt.timezone.utc).date().isoformat()
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f'{year}: invalid scores or date') from exc
        if min(hs, aw) < 0 or hs == aw:
            raise ValueError(f'{year}: invalid final score')
        rows.append({'id': str(e['id']), 'home': str(h_id), 'away': str(a_id), 'total': hs + aw,
                     'date': date, 'season': year, 'neutral': bool(c.get('neutralSite'))})
    if len(rows) < 600:
        raise ValueError(f'{year}: only {len(rows)} finals')
    return rows, dict(skipped)


def probs(anchor, residuals):
    arr = np.asarray(residuals)
    if len(arr) < 100 or arr.std() < .1:
        return None
    t = 49.5 - anchor
    normal = .5 * math.erfc((t-float(arr.mean())) / (float(arr.std()) * math.sqrt(2)))
    empirical = (1 + np.count_nonzero(arr > t)) / (2 + len(arr))
    return normal, float(empirical)


def predict(rows):
    histories = collections.defaultdict(lambda: collections.deque(maxlen=10))
    days = collections.defaultdict(list)
    for r in rows:
        days[r['date']].append(r)
    residuals, predictions = [], []
    for day in sorted(days):
        pending = []
        for r in days[day]:
            h, a = histories[r['home']], histories[r['away']]
            if len(h) < 5 or len(a) < 5:
                continue
            anchor = (sum(h)/len(h) + sum(a)/len(a))/2
            p = probs(anchor, residuals)
            if r['season'] in (2023, 2024, 2025) and p is not None:
                predictions.append((r['id'], r['season'], r['total'] >= 50, *p))
            pending.append(r['total'] - anchor)
        residuals.extend(pending)
        for r in days[day]:
            histories[r['home']].append(r['total'])
            histories[r['away']].append(r['total'])
    return predictions


def holm(p):
    order = np.argsort(p)
    out = np.zeros(len(p))
    running = 0.
    for rank, idx in enumerate(order):
        running = max(running, min(1., (len(p)-rank)*p[idx]))
        out[idx] = running
    return out


def calculate(preds):
    y = np.array([r[2] for r in preds], dtype=float)
    base = np.array([r[3] for r in preds]); cand = np.array([r[4] for r in preds])
    n = len(y)
    if not n: raise ValueError('no eligible predictions')
    rng = np.random.default_rng(27848)
    tests = []
    for label in ('brier', 'log_loss'):
        def loss(p):
            if label == 'brier': return (p-y)**2
            p = np.clip(p, .001, .999)
            return -(y*np.log(p)+(1-y)*np.log1p(-p))
        a, b = loss(base), loss(cand)
        delta = b-a
        # Each game occurs once. Bootstrap whole game indices, retaining paired losses.
        boot = np.empty(5000)
        for k in range(5000): boot[k] = delta[rng.integers(0,n,n)].mean()
        center = boot - delta.mean()
        p = min(1., (1 + np.count_nonzero(np.abs(center) >= abs(delta.mean()))) / 5001)
        tests.append({'metric':label,'baseline':float(a.mean()),'candidate':float(b.mean()),
                      'difference':float(delta.mean()),'ci95':np.quantile(boot,[.025,.975]).tolist(),'p':p})
    for row,p in zip(tests,holm([x.pop('p') for x in tests])): row['holm_p'] = float(p)
    season_counts = dict(collections.Counter(str(r[1]) for r in preds))
    return {'n_games':n,'season_counts':season_counts,'baseline_mean':float(base.mean()),
            'candidate_mean':float(cand.mean()),'hit_rate':float(y.mean()),'comparisons':tests}


def main():
    if FINISHED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise SystemExit('already scored or aborted; refusing rerun')
    rows, hashes, summaries = [], {}, {}
    try:
        for year in YEARS:
            path = HERE / f'espn_{year}.json.gz'
            if path.exists(): raise ValueError(f'archive already exists: {path.name}')
            url = f'https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?groups=80&limit=2000&dates={year}0801-{year+1}0131'
            req = urllib.request.Request(url, headers={'User-Agent':'paper-research/1.0'})
            with urllib.request.urlopen(req, timeout=60) as response:
                raw = response.read(12_000_001)
            if len(raw) > 12_000_000: raise ValueError(f'{year}: response exceeds limit')
            with path.open('xb') as f:
                with gzip.GzipFile(fileobj=f, mode='wb', mtime=0) as z: z.write(raw)
            hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            batch, skip = parse(json.loads(raw),year)
            rows.extend(batch); summaries[str(year)]={'finals':len(batch),'excluded':skip,'neutral':sum(x['neutral'] for x in batch)}
        if len({x['id'] for x in rows}) != len(rows): raise ValueError('duplicate game IDs')
        preds = predict(rows)
        result = calculate(preds)
        result.update({'source_sha256':hashes,'source_summaries':summaries,'n_prior_only':len(rows)-len(preds),'limitations':'retrospective archived outcomes; no authenticated market ask or receipt time'})
        (HERE/'results.json').write_text(json.dumps(result, indent=2)+'\n')
        FINISHED.write_text(json.dumps({'status':'SCORED','round':27848,'family_id':'ncaaf|game_total_50|empirical_residual_cdf_vs_normal','sample_id':'NCAAF-REGULAR-TOTAL-2023-2025-ESPN','family_look_index':1,'sample_look_index':1,'n_games':len(preds),'holm_p':[x['holm_p'] for x in result['comparisons']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'prereg_commit':'1034979b1','note':'Exposed historical retrospective; no market or promotion.'})+'\n')
        print(json.dumps(result,indent=2))
    except Exception as e:
        ABORT.write_text(json.dumps({'status':'ABORTED','round':27848,'family_id':'ncaaf|game_total_50|empirical_residual_cdf_vs_normal','sample_id':'NCAAF-REGULAR-TOTAL-2023-2025-ESPN','reason':str(e),'scored_looks':0,'source_sha256':hashes})+'\n')
        raise

if __name__ == '__main__': main()
