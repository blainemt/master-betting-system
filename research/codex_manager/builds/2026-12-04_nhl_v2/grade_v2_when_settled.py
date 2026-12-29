"""One-shot, paper-only NHL v2 Dec 4 assessment, gated by its frozen prereg."""
import datetime as dt
import fcntl
import hashlib
import json
import math
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
PLANNED = LEDGER / 'NHL_V2_20261204_LOOKS.jsonl'
SCORED = LEDGER / 'NHL_V2_DEC04_INITIAL_SCORED.jsonl'
FORECAST = HERE / 'predictions_2026-12-04.jsonl'
V1_FORECAST = HERE.parent / '2026-12-03_nhl_pricefree/predictions_2026-12-03.jsonl'
PREREG = HERE / 'PREREG_NOTE.md'
OUTPUT = HERE / 'v2_initial_assessment.json'
GATE = dt.datetime(2026, 12, 6, 12, tzinfo=ZoneInfo('America/Los_Angeles'))
SAMPLE = 'nhl_v2_dec04_forward'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp(s):
    value = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if value.utcoffset() is None:
        raise ValueError('Timestamp must have a timezone')
    return value


def gate(now):
    if now.utcoffset() is None or now < GATE:
        raise RuntimeError('Assessment is sealed until Dec 6, 2026 noon Pacific')


def validate_registration(ledger, forecast, prereg):
    rows = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    matches = [r for r in rows if r.get('sample_id') == SAMPLE]
    if len(matches) != 1 or matches[0].get('status') != 'PLANNED':
        raise RuntimeError('Expected exactly one planned registration and no scored look')
    row = matches[0]
    if (row.get('look_index') != 1 or row.get('n_frozen') != 4
            or timestamp(row['eligible_not_before_pt']) != GATE
            or row['forecast_sha256'] != sha(forecast)
            or row['prereg_sha256'] != sha(prereg)):
        raise RuntimeError('Registration or frozen artifact mismatch')


def read_forecasts(path, expected_count=None):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if expected_count is not None and len(rows) != expected_count:
        raise ValueError('Unexpected frozen cohort size')
    if not rows or len({r['game_id'] for r in rows}) != len(rows):
        raise ValueError('Empty or duplicate forecast IDs')
    for r in rows:
        p = r['home_win_prob']
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 < p < 1:
            raise ValueError('Invalid probability')
        if timestamp(r['known_at']) >= timestamp(r['start_utc']):
            raise ValueError('Forecast is not pre-tip')
    return rows


def get_score(day):
    url = 'https://api-web.nhle.com/v1/score/' + day
    req = urllib.request.Request(url, headers={'User-Agent': 'nhl-price-free-research/2.0'})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)['games']


def pair_results(forecasts, v1, games):
    by_id = {}
    for game in games:
        if game['id'] in by_id:
            raise ValueError('Duplicate game in score response')
        by_id[game['id']] = game
    old = {r['game_id']: r for r in v1}
    results = []
    for f in forecasts:
        g = by_id.get(f['game_id'])
        prior = old.get(f['game_id'])
        if (not g or g.get('gameState') not in ('OFF', 'FINAL')
                or g.get('gameDate') != f['game_date']
                or g.get('homeTeam', {}).get('abbrev') != f['home']
                or g.get('awayTeam', {}).get('abbrev') != f['away']):
            raise RuntimeError('Unsettled, postponed, cancelled or unmatched game: manual seven-day/void review required')
        if not prior or any(prior[k] != f[k] for k in ('home', 'away', 'game_date')):
            raise RuntimeError('Frozen v1 overlap mismatch')
        h, a = g['homeTeam'].get('score'), g['awayTeam'].get('score')
        if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in (h, a)) or h == a:
            raise ValueError('Invalid final score')
        results.append({'game_id': f['game_id'], 'home': f['home'], 'away': f['away'],
                        'home_score': h, 'away_score': a, 'home_win': int(h > a),
                        'v2': f['home_win_prob'], 'v1': prior['home_win_prob']})
    return results


def metrics(rows, key):
    return {'log_loss': sum(-r['home_win'] * math.log(r[key]) - (1-r['home_win']) * math.log1p(-r[key]) for r in rows) / len(rows),
            'brier': sum((r[key]-r['home_win'])**2 for r in rows) / len(rows)}


def summarize(rows):
    if not rows:
        raise ValueError('No settled games')
    bins = []
    for lo, hi in ((0.7, 0.8), (0.8, 0.9)):
        sides = [(p, y) for r in rows for p, y in ((r['v2'], r['home_win']), (1-r['v2'], 1-r['home_win'])) if lo <= p < hi]
        bins.append({'range': [lo, hi], 'n': len(sides),
                     'mean_probability': sum(p for p, _ in sides)/len(sides) if sides else None,
                     'hit_rate': sum(y for _, y in sides)/len(sides) if sides else None})
    return {'n': len(rows), 'home_wins': sum(r['home_win'] for r in rows),
            'away_wins': sum(1-r['home_win'] for r in rows), 'voids': 0, 'exclusions': 0,
            'v2_metrics': metrics(rows, 'v2'), 'v1_overlap_metrics_descriptive': metrics(rows, 'v1'),
            'calibration_both_sides': bins, 'games': rows,
            'market': 'unavailable: no independently verified timestamp-matched same-settlement quotes supplied',
            'paper_roi': 'unavailable: no executable asks, predeclared selection and fee schedule',
            'interpretation': 'Descriptive only; four games cannot support promotion or an edge claim.'}


def main():
    now = dt.datetime.now(dt.timezone.utc)
    gate(now)  # Before opening forecasts, ledger, outcomes, or network.
    # Advisory lock remains on disk; no cleanup or scheduled run is performed.
    with (HERE / '.grade_v2.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if OUTPUT.exists() or SCORED.exists():
            raise RuntimeError('Assessment or scored ledger record exists; do not repeat; reconcile manually if incomplete')
        validate_registration(PLANNED, FORECAST, PREREG)
        forecasts = read_forecasts(FORECAST, 4)
        if any(r['game_date'] != '2026-12-04' for r in forecasts):
            raise ValueError('Unexpected slate')
        v1 = read_forecasts(V1_FORECAST, 16)
        games = get_score('2026-12-04')
        result = summarize(pair_results(forecasts, v1, games))
        result.update({'scored_at': now.isoformat(), 'sample_id': SAMPLE,
                       'forecast_sha256': sha(FORECAST), 'v1_forecast_sha256': sha(V1_FORECAST),
                       'prereg_sha256': sha(PREREG), 'source': 'https://api-web.nhle.com/v1/score/2026-12-04'})
        with OUTPUT.open('x') as f:
            json.dump(result, f, indent=2, allow_nan=False)
            f.write('\n')
        entry = {'sample_id': SAMPLE, 'look_index': 1, 'status': 'scored', 'n': result['n'],
                 'scored_at': now.isoformat(), 'result_path': str(OUTPUT.relative_to(ROOT)),
                 'result_sha256': sha(OUTPUT), 'note': 'Overlaps four games in v1 initial cohort; descriptive comparison only.'}
        with SCORED.open('x') as f:
            f.write(json.dumps(entry, sort_keys=True) + '\n')
        print('Saved initial assessment and scored ledger entry:', OUTPUT)


if __name__ == '__main__':
    main()
