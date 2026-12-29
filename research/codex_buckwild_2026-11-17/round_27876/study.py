"""One registered, paper-only NHL regulation-to-final wedge comparison."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import tarfile
import urllib.request

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NHL_R27876_OT_WEDGE_LOOK.jsonl'
SCORED = LEDGER / 'NHL_R27876_OT_WEDGE_SCORED.jsonl'
ABORT = LEDGER / 'NHL_R27876_OT_WEDGE_ABORT.jsonl'
TEAMS = 'ANA ARI BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PIT SJS STL TBL TOR VAN VGK WPG WSH'.split()
EXPECTED = {2018: 1271, 2019: 1082, 2020: 868, 2021: 1312}
CUTOFF = datetime.fromisoformat('2026-12-09T09:52:00-08:00')


def fetch(task):
    year, team = task
    url = f'https://api-web.nhle.com/v1/club-schedule-season/{team}/{year}{year+1}'
    request = urllib.request.Request(url, headers={'User-Agent': 'paper-sports-research/1.0'})
    with urllib.request.urlopen(request, timeout=40) as response:
        return task, response.read()


def validate(raw, expected=EXPECTED):
    seen = defaultdict(list)
    for (year, team), payload in raw.items():
        data = json.loads(payload)
        if not isinstance(data.get('games'), list):
            raise ValueError('missing games list')
        for g in data['games']:
            if g.get('season') != int(f'{year}{year+1}') or g.get('gameType') != 2:
                continue
            if g.get('gameState') not in ('OFF', 'FINAL'):
                continue
            h, a = g['homeTeam'], g['awayTeam']
            period = g['gameOutcome']['lastPeriodType']
            date = g['gameDate']
            start = datetime.fromisoformat(g['startTimeUTC'].replace('Z', '+00:00'))
            if start >= CUTOFF or start.tzinfo is None or datetime.fromisoformat(date).year not in (year, year+1):
                raise ValueError('invalid season date or future game')
            if h['abbrev'] == a['abbrev'] or team not in (h['abbrev'], a['abbrev']):
                raise ValueError('team identity mismatch')
            if any(type(s) is not int or s < 0 for s in (h['score'], a['score'])) or h['score'] == a['score']:
                raise ValueError('invalid final score')
            if period not in ('REG', 'OT', 'SO'):
                raise ValueError('unknown game period')
            rec = (year, int(g['id']), date, g['startTimeUTC'], h['abbrev'], a['abbrev'], h['score'], a['score'], period)
            seen[int(g['id'])].append((team, rec))
    games = []
    for ident, copies in seen.items():
        if len(copies) != 2 or copies[0][1] != copies[1][1] or {x[0] for x in copies} != set(copies[0][1][4:6]):
            raise ValueError(f'non-identical or missing club copies: {ident}')
        games.append(copies[0][1])
    counts = Counter(g[0] for g in games)
    if dict(counts) != expected:
        raise ValueError(f'season count mismatch: {dict(counts)} expected {expected}')
    appearances = set()
    for g in games:
        for team in g[4:6]:
            key = (g[2], team)
            if key in appearances:
                raise ValueError('team twice on same date')
            appearances.add(key)
    return sorted(games, key=lambda g: (g[2], g[1]))


def predict(games):
    groups = defaultdict(list)
    for g in games:
        groups[g[2]].append(g)
    n = overtime = home_ot_wins = 0
    rows = []
    for date in sorted(groups):
        day = groups[date]
        for g in day:
            if g[0] >= 2020:
                if n < 400:
                    raise ValueError('insufficient earlier games')
                p_ot = (overtime + 10) / (n + 40)
                p_home = (home_ot_wins + 10) / (overtime + 20)
                rows.append((g[1], g[0], p_ot * .5, p_ot * p_home,
                             int(g[8] != 'REG' and g[6] > g[7]), int(g[8] != 'REG')))
        for g in day:
            n += 1
            if g[8] != 'REG':
                overtime += 1
                home_ot_wins += int(g[6] > g[7])
    return rows


def score(rows, draws=5000):
    x = np.array(rows, dtype=float)
    if len(x) < 2 or len(np.unique(x[:, 0])) != len(x) or len(np.unique(x[:, 4])) != 2:
        raise ValueError('score needs unique games and both event classes')
    base, cand, y = x[:, 2], x[:, 3], x[:, 4]
    rng = np.random.default_rng(27876)
    weights = rng.multinomial(len(x), np.full(len(x), 1/len(x)), size=draws)
    result = []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            a, b = (base-y)**2, (cand-y)**2
        else:
            p, q = np.clip(base, .001, .999), np.clip(cand, .001, .999)
            a = -y*np.log(p)-(1-y)*np.log1p(-p)
            b = -y*np.log(q)-(1-y)*np.log1p(-q)
        delta = b-a
        mean = float(delta.mean())
        boot = weights @ delta / len(x)
        p = (1 + np.sum(np.abs(boot-mean) >= abs(mean))) / (draws+1)
        result.append({'metric': metric, 'baseline': float(a.mean()), 'candidate': float(b.mean()), 'difference': mean, 'ci95': np.quantile(boot, [.025, .975]).tolist(), 'p_raw': float(p)})
    order = sorted(range(2), key=lambda i: result[i]['p_raw'])
    adjusted = 0.
    for rank, i in enumerate(order):
        adjusted = max(adjusted, min(1., (2-rank)*result[i]['p_raw']))
        result[i]['holm_p'] = adjusted
    band = (cand >= .7) & (cand <= .9)
    return {'n': len(x), 'seasons': dict(Counter(str(int(a)) for a in x[:, 1])), 'home_postreg_wins': int(y.sum()), 'event_rate': float(y.mean()), 'postreg_rate': float(x[:, 5].mean()), 'baseline_mean': float(base.mean()), 'candidate_mean': float(cand.mean()), 'band_70_90_n': int(band.sum()), 'metrics': result}


def main():
    if SCORED.exists() or ABORT.exists() or (OUT/'attempt.json').exists():
        raise RuntimeError('attempt already made; do not rerun')
    info = json.loads(LOOK.read_text())
    if info['status'] != 'PLANNED' or info['family_look_index'] != 1:
        raise RuntimeError('missing registration')
    for p in [OUT/'PREREG.md', LOOK]:
        subprocess.run(['git', 'cat-file', '-e', '49f3c561a:'+str(p.relative_to(ROOT))], check=True, cwd=ROOT)
    (OUT/'attempt.json').write_text(json.dumps({'status':'started'})+'\n')
    tasks = [(year, team) for year in EXPECTED for team in TEAMS + (['SEA'] if year == 2021 else [])]
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            raw = dict(pool.map(fetch, tasks))
        with tarfile.open(OUT/'source_responses.tar.gz', 'x:gz') as archive:
            for (year, team), payload in sorted(raw.items()):
                info = tarfile.TarInfo(f'{year}_{team}.json')
                info.size = len(payload)
                info.mtime = 0
                archive.addfile(info, BytesIO(payload))
        source_hash = hashlib.sha256((OUT/'source_responses.tar.gz').read_bytes()).hexdigest()
        games = validate(raw)
        rows = predict(games)
        results = score(rows)
        results.update({'source_archive_sha256':source_hash, 'source_requests':len(tasks), 'season_input_counts':{str(k):v for k,v in EXPECTED.items()}})
        (OUT/'results.json').write_text(json.dumps(results, indent=2, sort_keys=True)+'\n')
        record = {'record_type':'scored_look','status':'SCORED','round':27876,'family_id':'nhl|home_overtime_win_wedge|empirical_conditional_home_share','sample_id':'NHL-OT-WEDGE-2020-2022','family_look_index':1,'sample_look_index':1,'counts_toward_family_cap':True,'prereg_commit':'49f3c561a','n_games':results['n'],'holm_p':[x['holm_p'] for x in results['metrics']],'results_path':str((OUT/'results.json').relative_to(ROOT)),'note':'Historical exposed; no market, no promotion.'}
        SCORED.write_text(json.dumps(record, sort_keys=True)+'\n')
        print(json.dumps(results, indent=2, sort_keys=True))
    except Exception as exc:
        ABORT.write_text(json.dumps({'record_type':'look_disposition','status':'ABORTED_UNSCORED','round':27876,'family_id':'nhl|home_overtime_win_wedge|empirical_conditional_home_share','sample_id':'NHL-OT-WEDGE-2020-2022','counts_toward_family_cap':False,'reason':str(exc)}, sort_keys=True)+'\n')
        raise


if __name__ == '__main__':
    main()
