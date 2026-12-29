#!/usr/bin/env python3
"""Offline, fail-closed grader for R139's four-game pilot; no network access.

Manifest: {"records": [{"ticker":..., "market_file":..., "market_sha256":...,
"market_url":..., "market_retrieved_utc":..., "game_file":..., "game_sha256":...,
"game_url":..., "game_retrieved_utc":...}, ...]}. Files are raw JSON responses,
relative to manifest directory. Market must be exact official Kalshi market response;
game must be exact official ESPN summary response. Missing fields block all scoring.
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / 'round_139'
GATE = dt.datetime(2026, 12, 2, 12, tzinfo=ZoneInfo('America/Los_Angeles'))


def fail(message):
    raise ValueError(message)


def parse_time(value):
    if not isinstance(value, str):
        fail('timestamp missing')
    v = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if v.tzinfo is None:
        fail('timestamp lacks timezone')
    return v.astimezone(dt.timezone.utc)


def guard_time(now):
    if now.tzinfo is None or now < GATE:
        fail('pilot settlement gate has not opened')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fee(p):
    return .07 * p * (1 - p)


def shift(q, delta):
    return 1 / (1 + math.exp(-(math.log(q / (1-q)) + delta)))


def verify_cohort(base):
    d = json.loads((base / 'capture_summary.json').read_bytes())
    if not d.get('capture_complete') or sha((base / 'PREREG.md').read_bytes()) != d['prereg_sha256']:
        fail('capture/prereg integrity')
    bodies = {}
    for r in d['receipts']:
        name = r['file']
        if Path(name).name != name or r.get('http_status') != 200:
            fail('receipt path/status')
        raw = gzip.decompress((base / name).read_bytes())
        if len(raw) != r['bytes'] or sha(raw) != r['sha256']:
            fail('receipt hash/length')
        bodies[name] = json.loads(raw)
    xs = d['selected']
    if len(xs) != 4 or len({x['ticker'] for x in xs}) != 4 or len({x['game_id'] for x in xs}) != 4:
        fail('unexpected pilot cohort')
    for x in xs:
        if (parse_time(x['start_utc'])-parse_time(x['book_end_utc'])).total_seconds() < 95*60:
            fail('late quote')
        b = bodies[x['book_receipt_file']]['orderbook_fp']
        nb, ns = max((float(p), float(n)) for p, n in b['no_dollars'])
        yb, ys = max((float(p), float(n)) for p, n in b['yes_dollars'])
        a, n = 1-nb, 1-yb
        if ns < 1 or ys < 1 or not (0 < a < 1 and 0 < n < 1 and a+n >= 1-1e-9):
            fail('invalid book')
        for observed, expected in ((a, x['yes_ask']), (n, x['no_ask']), (ns, x['yes_ask_size']), (ys, x['no_ask_size'])):
            if abs(observed-expected) > 1e-9:
                fail('book differs from frozen cohort')
        q = a/(a+n)
        for value, expected in ((q, x['market_q']), (shift(q,.1), x['scenario_plus']), (shift(q,-.1), x['scenario_minus'])):
            if abs(value-expected)>1e-12:
                fail('forecast differs from frozen cohort')
        screens = (shift(q,.1)>a+fee(a), 1-shift(q,-.1)>n+fee(n),
                   shift(q,.1)>a+.01+fee(a+.01), 1-shift(q,-.1)>n+.01+fee(n+.01))
        if screens != tuple(x[k] for k in ('yes_screen','no_screen','yes_stress','no_stress')):
            fail('screen mismatch')
    return xs


def validate_record(x, meta, market_json, game_json):
    """Validate source structure; the caller has checked hashes, URLs, and timing."""
    m = market_json.get('market')
    if not isinstance(m, dict) or m.get('ticker') != x['ticker'] or m.get('status') != 'finalized':
        fail('market identity/finality')
    if any(m.get(k) != x.get(k) for k in ('rules_primary','rules_secondary')):
        fail('market rule mismatch')
    result = m.get('result')
    if result not in ('yes','no','void'):
        fail('unsupported scalar/ambiguous result')
    settled = parse_time(m.get('settlement_time'))
    if settled <= parse_time(x['book_end_utc']) or parse_time(meta['market_retrieved_utc']) < settled:
        fail('market settlement chronology')
    header = game_json.get('header') or {}
    comps = header.get('competitions') or []
    if str(header.get('id')) != str(x['game_id']) or len(comps) != 1:
        fail('game identity')
    comp = comps[0]
    if not ((comp.get('status') or {}).get('type') or {}).get('completed'):
        fail('game not final')
    if parse_time(comp.get('date')) != parse_time(x['start_utc']):
        fail('scheduled game time changed or unavailable')
    if parse_time(meta['game_retrieved_utc']) < parse_time(x['start_utc']):
        fail('game retrieval chronology')
    return result


def checked_json(base, name, digest):
    p = (base / name).resolve()
    if base.resolve() not in p.parents or not p.is_file():
        fail('source file path')
    raw = p.read_bytes()
    if len(raw) > 4_000_000 or sha(raw) != digest:
        fail('source hash/size')
    return json.loads(raw)


def validate_url(url, kind, identity):
    p = urlparse(url)
    if p.scheme != 'https' or p.username or p.password or p.fragment:
        fail('source URL')
    if kind == 'market':
        ok = p.hostname in ('api.elections.kalshi.com','api.kalshi.com') and p.path in (
            '/trade-api/v2/markets/'+identity, '/trade-api/v2/historical/markets/'+identity)
    else:
        from urllib.parse import parse_qs
        ok = (p.hostname == 'site.api.espn.com' and p.path == '/apis/site/v2/sports/basketball/mens-college-basketball/summary'
              and parse_qs(p.query).get('event') == [identity])
    if not ok:
        fail('source URL identity')


def validate_manifest(xs, manifest):
    rows = manifest.get('records')
    if not isinstance(rows, list) or len(rows) != len(xs) or len({r.get('ticker') for r in rows}) != len(xs):
        fail('manifest count/duplicates')
    by = {r['ticker']: r for r in rows}
    if set(by) != {x['ticker'] for x in xs}:
        fail('manifest ticker set')
    return by


def load_outcomes(xs, manifest_path, now):
    base = manifest_path.resolve().parent
    manifest = json.loads(manifest_path.read_bytes())
    by = validate_manifest(xs, manifest)
    out = {}
    for x in xs:
        meta = by[x['ticker']]
        validate_url(meta['market_url'], 'market', x['ticker'])
        validate_url(meta['game_url'], 'game', str(x['game_id']))
        for key in ('market_retrieved_utc','game_retrieved_utc'):
            if parse_time(meta[key]) > now:
                fail('future source receipt')
        m = checked_json(base, meta['market_file'], meta['market_sha256'])
        g = checked_json(base, meta['game_file'], meta['game_sha256'])
        out[x['ticker']] = validate_record(x, meta, m, g)
    return out


def proper(rows, key, predictor):
    if not rows:
        return None
    pairs = [(x[key], predictor(x)) for x in rows]
    return {'n':len(pairs), 'mean_probability':sum(p for _,p in pairs)/len(pairs),
            'hit_rate':sum(y for y,_ in pairs)/len(pairs),
            'calibration_hit_minus_forecast':sum(y-p for y,p in pairs)/len(pairs),
            'brier':sum((p-y)**2 for y,p in pairs)/len(pairs),
            'log_loss':sum(-y*math.log(p)-(1-y)*math.log1p(-p) for y,p in pairs)/len(pairs)}


def economics(rows, side, stress=0):
    ask_key = side+'_ask'
    flag = side+'_screen'
    candidates = [x for x in rows if x[flag]]
    usable = [x for x in candidates if x[ask_key]+stress < 1]
    if not usable:
        return {'n':0, 'original_screen_n':len(candidates), 'stress_invalid_n':len(candidates), 'roi':None}
    costs = [x[ask_key]+stress+fee(x[ask_key]+stress) for x in usable]
    hits = [x['y'] if side=='yes' else 1-x['y'] for x in usable]
    pnl = sum(hits)-sum(costs)
    return {'n':len(usable), 'original_screen_n':len(candidates), 'stress_invalid_n':len(candidates)-len(usable),
            'hits':sum(hits), 'cost':sum(costs), 'profit':pnl, 'profit_per_contract':pnl/len(usable), 'roi':pnl/sum(costs)}


def score(xs, outcomes):
    rows=[]; voids=[]
    for x in xs:
        v=outcomes[x['ticker']]
        if v=='void':
            voids.append(x['ticker']);continue
        if v not in ('yes','no'):
            fail('invalid outcome')
        rows.append(dict(x, y=int(v=='yes')))
    scores={k:proper(rows, 'y', f) for k,f in (
        ('scenario_plus',lambda x:x['scenario_plus']), ('scenario_minus',lambda x:x['scenario_minus']),
        ('yes_ask',lambda x:x['yes_ask']), ('one_minus_no_ask',lambda x:1-x['no_ask']))}
    return {'pilot_only':True, 'n_frozen':len(xs), 'n_binary':len(rows), 'n_void':len(voids),
            'void_tickers':voids, 'scores':scores,
            'economics':{s:{'at_ask':economics(rows,s),'plus_one_cent':economics(rows,s,.01)} for s in ('yes','no')},
            'planned_tests':4, 'inferential_tests_run':0, 'bh_by':'not estimable; bookkeeping p=1 for all four',
            'confidence_intervals':None, 'verdict':'NEEDS_FORWARD_DATA',
            'limitations':'One-date pilot; conditional binary economics omit void cashflows; display is not fill; scenarios are market-derived; custody and identity require independent audit.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    args=parser.parse_args()
    now=dt.datetime.now(dt.timezone.utc)
    guard_time(now)  # No manifest or outcome reads before this gate.
    xs=verify_cohort(PREVIOUS)
    out=load_outcomes(xs,args.manifest,now)
    print(json.dumps(score(xs,out),indent=2,allow_nan=False))


if __name__=='__main__':
    try:main()
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError) as e:
        raise SystemExit('BLOCKED: '+str(e))
