"""Independently check the sealed panel's hashes, native joins and saved inputs.

Optionally grade from a fresh exact-ticker public GET, or an offline native
settlement cache. Unresolved/fractional outcomes are never binary successes.
"""
import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, digest, now, read, stamp, write
from research.megaparlay.compare_forward import evaluate
from research.megaparlay.forward import seal
from research.megaparlay.forward_panel import identity, replay, score_contract
from research.megaparlay.grade_forward import grade_rows, summarize, verify_ledger


def verify(base):
    from models.sport_priors.team_scores import panel
    from research.megaparlay.score import schedule, match_game
    base = Path(base)
    protocol, rows = read(base/'protocol.json'), read(base/'forecasts.json')
    lock = read(base/'lock.json')
    if rows:
        verify_ledger(base, lock)
    else:
        if protocol['forecasts'] != 0 or protocol['independent_games'] != 0:
            raise ValueError('Invalid empty panel counts')
        for name, expected in lock['sha256'].items():
            if digest(base/name) != expected:
                raise ValueError('Empty ledger changed')
    for p, expected in protocol['artifacts'].items():
        if digest(ROOT/p) != expected:
            raise ValueError('Panel artifact changed: '+p)
    for p, expected in protocol['implementation_sha256'].items():
        if digest(ROOT/p) != expected:
            raise ValueError('Panel implementation changed: '+p)
    if digest(ROOT/'research/overnight_nov3/megaparlay_round_5/PROTOCOL.md') != protocol['protocol_sha256']:
        raise ValueError('Predeclared analysis protocol changed')
    receipt = read(base/'input_receipt.json')
    for p, expected in receipt['inputs_sha256'].items():
        if digest(base/p) != expected:
            raise ValueError('Observed input snapshot changed: '+p)
    recipes = read(base/'recipes.json')
    if any(identity(r) != rid for rid, r in recipes.items()):
        raise ValueError('Recipe identity mismatch')
    scored = read(base/'scored.json.gz')
    replication = replay(scored, recipes)
    native_list = read(base/'capture/markets.json.gz')
    native = {r['ticker']: r for r in native_list}
    if len(native) != len(native_list):
        raise ValueError('Duplicate native contracts')
    rejected = read(base/'score_rejections.json')
    if (len({r['ticker'] for r in scored}) != len(scored)
            or len({r['ticker'] for r in rejected}) != len(rejected)
            or {r['ticker'] for r in scored} & {r['ticker'] for r in rejected}
            or {r['ticker'] for r in scored+rejected} != set(native)):
        raise ValueError('Scoring does not account for the complete scoped capture')
    histories = read(base/'history.json.gz')
    schedules = schedule(base/'capture', protocol['date'])
    features = {}
    for sport in ('nba', 'nhl'):
        for day in protocol['date']:
            targets = [dict(gid=g['event_id'], date=day, season=g['season'], home=g['home'], away=g['away'],
                           home_score=None, away_score=None) for g in schedules[sport] if g['day'] == day]
            if any(h['date'] >= min(protocol['date']) for h in histories[sport]):
                raise ValueError('History snapshot contains a forecast-day result')
            for f in panel(histories[sport]+targets, sport):
                if f['date'] == day:
                    features[sport, str(f['gid'])] = f
    for r in scored:
        m = native[r['ticker']]
        g = match_game(m, r['sport'], schedules)
        f = features[r['sport'], g['event_id']]
        if f != r['feature_snapshot']:
            raise ValueError('Feature vector does not match sealed history and schedule')
        if r['input_snapshot_sha256'] != digest(base/'history.json.gz') or r['input_observed_at'] != receipt['observed_at']:
            raise ValueError('Forecast input receipt mismatch')
        if not (stamp(receipt['observed_at']) <= stamp(r['model_generated']) <= stamp(protocol['decision_asof'])
                < stamp(r['start_utc'])):
            raise ValueError('Invalid observed input/forecast/game chronology')
        rec = recipes[r['recipe_id']]
        if max(rec['training_cutoff'], rec['calibration_cutoff']) >= f['date']:
            raise ValueError('Future fitted recipe')
        rebuilt = score_contract(m, g, f, rec['fitted_parameters'], r['recipe_id'], r['input_observed_at'],
                                 r['input_snapshot_sha256'], r['model_generated'])
        if rebuilt != r:
            raise ValueError('Scored row differs from its native contract or saved recipe')
    expected, rejected, n = seal(scored, stamp(protocol['decision_asof']), None)
    by_ticker = {r['ticker']: r for r in scored}
    for r in expected:
        r['score_selection'] = by_ticker[r['ticker']]['score_selection']
        r['kind'] = by_ticker[r['ticker']]['kind']
    if expected != rows or n != protocol['candidate_rows'] or dict(rejected) != protocol['rejections']:
        raise ValueError('Frozen policy choices do not replay')
    return rows, dict(verified=True, selected_records=len(rows),
        physical_games=len({r['game_id'] for r in rows}), scored_replay=replication,
        input_observation_time=receipt['observed_at'], original_publication_times=None,
        ledger_sha256=digest(base/'forecasts.json'), protocol_sha256=digest(base/'protocol.json'),
        note='Exact saved-input arithmetic and original choices only; no model or operational certification.')


def run(base, out, cache=None):
    out = Path(out)
    if out.exists():
        raise ValueError('Use a new review directory')
    rows, verification = verify(base)
    receipts, failures = [], []
    if cache:
        markets = read(cache)
    else:
        from research.megaparlay.capture import PublicClient
        client = PublicClient()
        markets = {}
        tickers = sorted({r['ticker'] for r in rows})
        for offset in range(0, len(tickers), 100):
            batch = tickers[offset:offset+100]
            payload, _ = client.get('/markets', tickers=','.join(batch), limit=1000)
            at = now()
            for m in payload['markets']:
                if m['ticker'] in markets or m['ticker'] not in batch:
                    raise ValueError('Duplicate or unrequested settlement ticker')
                markets[m['ticker']] = dict(m, _retrieved_at=at)
            if set(batch)-set(markets):
                failures.append(dict(missing=sorted(set(batch)-set(markets))))
        receipts = client.receipts
    grades = grade_rows(rows, markets)
    bindings = {r['forecast_id']: dict(raw_challenger_available=True, recovered_recipe_id=r['recipe_id'], raw_p=r['raw_p'])
                for r in rows}
    comparison = evaluate(rows, grades, bindings)
    result = dict(marker='megaparlay_round_5', evaluated_at=now(), verification=verification,
        source_panel=str(base), lock_sha256=digest(Path(base)/'lock.json'),
        review_code_sha256=digest(__file__), settlement_cache_sha256=digest(cache) if cache else None,
        public_get_failures=failures, **summarize(grades))
    write(out/'verification.json', verification)
    write(out/'settlements.json.gz', markets)
    write(out/'receipts.json', receipts)
    write(out/'grades.json', grades)
    write(out/'comparison.json', comparison)
    write(out/'summary.json', result)
    print(dict(verified=True, physical_games=result['physical_games'], states=result['states'],
        raw_calibration_cells=len(comparison['calibration_comparisons']), promoted=False), flush=True)
    return result


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--panel', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--settlement-cache')
    a = ap.parse_args()
    run(a.panel, a.out, a.settlement_cache)
