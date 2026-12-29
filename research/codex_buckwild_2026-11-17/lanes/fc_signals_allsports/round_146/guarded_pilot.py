#!/usr/bin/env python3
"""Opt-in R139 pilot wrapper. Passing checks does not authenticate evidence or fill.

The manifest follows R140's format and adds expected_team_ids to each row. Those
IDs must be independently authenticated; this script cannot authenticate them.
No network access. No source or manifest is opened before the wall-clock gate.
"""
import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


old = module('r140_grader', HERE.parent / 'round_140' / 'grade_pilot.py')
strict = module('r143_preflight', HERE.parent / 'round_143' / 'preflight.py')


def validated_result(x, meta, market, game):
    """Both old and advisory checks must pass; IDs remain external assertions."""
    result = old.validate_record(x, meta, market, game)
    strict.preflight(x, market, game, meta.get('expected_team_ids'))
    return result


def collect(xs, manifest_path, now):
    base = manifest_path.resolve().parent
    manifest = json.loads(manifest_path.read_bytes())
    by = old.validate_manifest(xs, manifest)
    out = {}
    for x in xs:
        meta = by[x['ticker']]
        old.validate_url(meta['market_url'], 'market', x['ticker'])
        old.validate_url(meta['game_url'], 'game', str(x['game_id']))
        for key in ('market_retrieved_utc', 'game_retrieved_utc'):
            if old.parse_time(meta[key]) > now:
                raise ValueError('future source receipt')
        market = old.checked_json(base, meta['market_file'], meta['market_sha256'])
        game = old.checked_json(base, meta['game_file'], meta['game_sha256'])
        out[x['ticker']] = validated_result(x, meta, market, game)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    old.guard_time(now)  # Must be first before reading cohort, manifest, or outcomes.
    xs = old.verify_cohort(old.PREVIOUS)
    outcomes = collect(xs, args.manifest, now)  # All rows must pass before scoring.
    result = old.score(xs, outcomes)
    result['additional_guard'] = ('R143 advisory preflight passed with externally supplied '
                                  'team IDs; independent authentication still required')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError) as exc:
        raise SystemExit('BLOCKED: ' + str(exc))
