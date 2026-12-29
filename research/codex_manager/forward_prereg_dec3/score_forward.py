#!/usr/bin/env python3
"""Paper-only Dec 3 forward scoring. Refuses pre-noon and unregistered outcome reads."""
import argparse
import json
import math
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from statistics import NormalDist
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
ALT = ROOT / 'research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_2/forward_legs.jsonl'
QUANT = ROOT / 'research/codex_buckwild_2026-11-17/lanes/quant_equations/round_1'
LEDGER = ROOT / 'research/model_continuous/LOOK_LEDGER.jsonl'
DB = ROOT / 'data/snapshots.db'
GATE = datetime(2026, 12, 4, 12, tzinfo=ZoneInfo('America/Los_Angeles'))
CUTOFF = datetime(2026, 12, 3, tzinfo=ZoneInfo('America/Los_Angeles'))
BETAS_SHA256 = '7a20d2d3b322ba27b09df1d133e6aa63c56a0c996391410942971df00a014747'
BETAS = {'yes': (-.08177360804542455, .010596786534047446, .31025353615985846),
         'no': (-.09386115050712553, .11084271703596078, .37188778528521627)}
TESTS = {'altcoef': [f'A{i}_{s}' for i in range(1, 5) for s in ('yes', 'no')],
         'quant': ['B1', 'B2', 'B3', 'B4', 'B5a', 'B5b', 'B6']}
NORMAL = NormalDist()


def dt(value):
    d = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('timezone required')
    return d.astimezone(timezone.utc)


def probability(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and 0 < x < 1


def candidates(family, paths):
    """Earliest valid quote per ticker/side. Never reads outcomes."""
    chosen = {}
    for path in paths:
        with path.open() as f:
            for line in f:
                r = json.loads(line)
                if family == 'altcoef' and r.get('record_type') != 'forward_leg':
                    continue
                if family == 'quant' and r.get('kind') != 'leg':
                    continue
                try:
                    when = dt(r['decision_at'] if family == 'altcoef' else r['observed_at'])
                    quote, tip = dt(r['quote_at']), dt(r['tip_utc'])
                    if tip < CUTOFF or tip - when < timedelta(minutes=30) or quote > when:
                        continue
                    if not r.get('event_id') or not r.get('ticker') or r.get('side') not in ('yes', 'no') or not probability(r.get('ask')):
                        continue
                    if family == 'altcoef' and (not .60 <= r['ask'] <= .95 or not 0 <= (when-quote).total_seconds() <= 120 or not r.get('ask_size', 0) > 0):
                        continue
                    if family == 'altcoef' and (r.get('betas_sha256') != BETAS_SHA256 or dt(r['schedule_event_at']) > when or (r.get('model_built_at') and dt(r['model_built_at']) > when)):
                        continue
                except (KeyError, TypeError, ValueError):
                    continue
                key = (r['ticker'], r['side'])
                if key not in chosen or when < chosen[key][0]:
                    chosen[key] = (when, r)
    grouped = {name: [] for name in TESTS[family]}
    for _, r in chosen.values():
        if family == 'altcoef':
            for i in range(1, 5):
                factor = 'A' + str(i)
                p = r.get('model_p_by_factor', {}).get(factor)
                feature = r.get('features', {}).get(factor)
                try:
                    if not feature or dt(feature['known_at']) > dt(r['decision_at']) or dt(feature['source_published_at']) > dt(r['decision_at']) or not probability(p):
                        continue
                except (KeyError, TypeError, ValueError):
                    continue
                if factor != 'A2' or not probability(r.get('base_p')):
                    continue
                try:
                    beta, mean, sd = BETAS[r['side']]
                    z = (float(feature['value'])-mean)/sd
                    base = r['base_p']
                    linear = math.log(base/(1-base))+beta*z
                    expected = 1/(1+math.exp(-max(-35,min(35,linear))))
                    if not math.isclose(p,expected,rel_tol=1e-12,abs_tol=1e-12):
                        continue
                except (KeyError, TypeError, ValueError, OverflowError):
                    continue
                grouped[factor + '_' + r['side']].append((r, p))
        else:
            # Only B2/B3 have certified inputs. The lane explicitly marked B1,
            # B4, B5 and B6 unavailable; do not invent the missing rules.
            for name in ('B2', 'B3'):
                p = r.get(name.lower())
                ask, bid = r['ask'], r.get('bid')
                gamma = 1.08 if ask >= .5 else .92
                expected = ask**gamma/(ask**gamma+(1-ask)**gamma) if name == 'B2' else (ask-.07*ask*(1-ask)-.5*(ask-bid) if probability(bid) and bid <= ask else None)
                if probability(p) and expected is not None and math.isclose(p, expected, rel_tol=1e-12, abs_tol=1e-12):
                    grouped[name].append((r, p))
    return grouped


def db_open(path):
    return sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)


def availability(conn, ticker):
    # No individual result is returned: this reveals only binary settled status.
    row = conn.execute("SELECT CASE WHEN json_extract(body,'$.status') IN ('settled','finalized') AND json_extract(body,'$.result') IN ('yes','no') THEN 1 ELSE 0 END FROM kalshi_alt_cache WHERE key=?", ('settlement:' + ticker,)).fetchone()
    return bool(row and row[0])


def binary_result(conn, ticker):
    row = conn.execute('SELECT body FROM kalshi_alt_cache WHERE key=?', ('settlement:' + ticker,)).fetchone()
    if not row:
        return None
    obj = json.loads(row[0])
    return obj.get('result') if obj.get('status') in ('settled', 'finalized') and obj.get('result') in ('yes', 'no') else None


def counts(groups, conn):
    cache = {}
    out = {}
    for name, records in groups.items():
        n = 0
        for r, _ in records:
            ticker = r['ticker']
            if ticker not in cache:
                cache[ticker] = availability(conn, ticker)
            n += cache[ticker]
        out[name] = n
    return out


def check_registration(family, round_id, ledger):
    sample = 'fwd_dec3_' + family
    rows = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    matching = [r for r in rows if r.get('sample_id') == sample]
    # More than three records signals closure or an audit violation; never score.
    if len(matching) > 3:
        raise ValueError('sample has exceeded the three-look cap')
    matches = [r for r in matching if str(r.get('round')) == round_id and r.get('variant') == 'frozen_family_look']
    if len(matches) != 1 or matching[-1] != matches[0] or matches[0].get('effect') is not None:
        raise ValueError('current family look must be registered last before opening results')


def brier(p, y):
    return (p-y)**2


def loss(p, y):
    return -(y*math.log(p)+(1-y)*math.log1p(-p))


def summarize(records):
    """Independent game-cluster sandwich estimates, raw internals only."""
    n = len(records)
    clusters = defaultdict(list)
    for r, p, y in records:
        ask = r['ask']
        fee = .07*ask*(1-ask)
        stress = ask+.01
        clusters[str(r['event_id'])].append((brier(ask,y)-brier(p,y), loss(ask,y)-loss(p,y),
                                             y-ask-fee, ask+fee,
                                             y-stress-.07*stress*(1-stress), stress+.07*stress*(1-stress)))
    g = len(clusters)
    if g < 2:
        return None
    values = [v for rows in clusters.values() for v in rows]
    def estimate(index, denominator=None):
        total = sum(v[index] for v in values)
        denom = n if denominator is None else sum(v[denominator] for v in values)
        if denom <= 0:
            return None
        est = total/denom
        residuals = [sum(v[index] - est*(1 if denominator is None else v[denominator]) for v in rows) for rows in clusters.values()]
        se = math.sqrt(g/(g-1)*sum(x*x for x in residuals))/denom
        return (est, se) if math.isfinite(se) and se > 1e-14 else None
    side_descriptive = {}
    for side in ('yes', 'no'):
        subset = [(r, p, y) for r, p, y in records if r['side'] == side]
        if subset:
            side_descriptive[side] = {'n':len(subset), 'hit_rate':sum(y for _, _, y in subset)/len(subset),
                                      'mean_probability':sum(p for _, p, _ in subset)/len(subset),
                                      'mean_ask':sum(r['ask'] for r, _, _ in subset)/len(subset)}
    return {'n':n, 'games':g, 'side_descriptive':side_descriptive, 'brier_improvement':estimate(0), 'logloss_improvement':estimate(1),
            'roi':estimate(2,3), 'roi_stress':estimate(4,5) if all(r['ask'] + .01 < 1 for r, _, _ in records) else None}


def holm(ps):
    order = sorted(range(len(ps)), key=ps.__getitem__)
    ans = [1.]*len(ps)
    prev = 0.
    for rank, i in enumerate(order):
        prev = max(prev, min(1., (len(ps)-rank)*ps[i]))
        ans[i] = prev
    return ans


def adjusted(stats, names, metric):
    """Two-sided Holm p and inversion of Holm tests, unavailable tests count p=1."""
    pairs = [stats.get(k, {}).get(metric) if stats.get(k) else None for k in names]
    ps = [math.erfc(abs(v[0]/v[1])/math.sqrt(2)) if v else 1. for v in pairs]
    qs = holm(ps)
    output = {}
    for i, name in enumerate(names):
        v = pairs[i]
        if v is None:
            output[name] = None
            continue
        est, se = v
        def accepted(x):
            trial = list(ps)
            trial[i] = math.erfc(abs((est-x)/se)/math.sqrt(2))
            return holm(trial)[i] > .05
        def boundary(sign):
            inner, outer = est, est + sign*se
            while accepted(outer):
                outer = est + 2*(outer-est)
            for _ in range(60):
                mid = (inner+outer)/2
                if accepted(mid): inner = mid
                else: outer = mid
            return (inner+outer)/2
        output[name] = {'estimate':est, 'holm_p':qs[i], 'holm_ci':[boundary(-1), boundary(1)]}
    return output


def score(groups, conn, family, gate_counts):
    stats = {}
    for name, rows in groups.items():
        if gate_counts[name] < 150:
            stats[name] = None
            continue
        records = []
        for r, p in rows:
            result = binary_result(conn, r['ticker'])
            if result:
                records.append((r,p,int(result == r['side'])))
        stats[name] = summarize(records) if len(records) >= 150 else None
    names = TESTS[family]
    metrics = {m:adjusted(stats, names, m) for m in ('brier_improvement','logloss_improvement','roi','roi_stress')}
    out = {}
    for name in names:
        if not stats[name]:
            out[name] = {'status':'NEEDS_FORWARD_DATA_OR_UNAVAILABLE', 'candidate_rows':len(groups[name]), 'eligible_binary_settled':gate_counts[name], 'pending_void_or_missing':len(groups[name])-gate_counts[name]}
            continue
        out[name] = {'status':'SCORED', 'n':stats[name]['n'], 'games':stats[name]['games'], 'candidate_rows':len(groups[name]), 'pending_void_or_missing':len(groups[name])-stats[name]['n'], 'side_descriptive':stats[name]['side_descriptive'],
                     **{m:metrics[m][name] for m in metrics}}
        if family == 'quant':
            # ROI selection was not defined, even though descriptive all-leg ROI is shown.
            out[name]['go'] = 'UNRESOLVED_ROI_SELECTION'
        else:
            b, r = out[name]['brier_improvement'], out[name]['roi']
            out[name]['go'] = bool(b and r and b['holm_ci'][0] > 0 and r['holm_ci'][0] > 0)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('family', choices=TESTS)
    p.add_argument('--gate-only', action='store_true', help='after noon, output counts of binary-settled rows only')
    p.add_argument('--round', help='round ID with pre-registered frozen_family_look')
    a = p.parse_args()
    if datetime.now(timezone.utc) < GATE:
        p.error('sealed until Dec 4 noon PT')
    paths = [ALT] if a.family == 'altcoef' else [QUANT/'forward.jsonl', QUANT/'forward_part2.jsonl']
    groups = candidates(a.family, [path for path in paths if path.exists()])
    with db_open(DB) as conn:
        gate_counts = counts(groups, conn)
        if a.gate_only:
            print(json.dumps(gate_counts, sort_keys=True))
            return
        if not a.round:
            p.error('--round is required after registering the family look')
        if not any(n >= 150 for n in gate_counts.values()):
            p.error('no test meets the 150 binary-settled minimum')
        check_registration(a.family, a.round, LEDGER)
        print(json.dumps(score(groups, conn, a.family, gate_counts), indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
