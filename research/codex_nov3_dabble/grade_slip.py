#!/usr/bin/env python3
"""Grade only this slip into a NEW research directory; never touch real_bets."""
import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    # Imports have no grading side effects; __main__ is never executed.
    spec = importlib.util.spec_from_file_location('nov3_tracker', ROOT / 'research/dabble_tracking/grade_dabble_exec.py')
    tracker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tracker)
    tracker._g.SPECS['reception_yds']['cfb'] = [('receiving', 'YDS')]
    dest = args.output_dir.resolve()
    if not dest.is_relative_to(HERE) or dest.exists():
        raise ValueError('Output must be a new directory inside this research run')
    dest.mkdir()
    tracker.BOXES = dest / 'boxes'
    slip = json.loads((ROOT / 'research/dabble_tracking/slips/2026-11-03_dabble.json').read_text())
    results = [dict(leg=leg, grade=tracker.grade_leg(leg, slip['date'])) for leg in slip['legs']]
    (dest / 'grades.json').write_text(json.dumps(dict(generated_at=datetime.now(timezone.utc).isoformat(),
        slip_id=slip['slip_id'], legs=results), indent=2) + '\n')
    print(json.dumps([r['grade'] for r in results], indent=2))


if __name__ == '__main__':
    main()
