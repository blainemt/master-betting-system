#!/usr/bin/env python3
"""CoS-034 sidecar for the nightly Dabble grader (Bugs, Dec 16 2026).

Runs the unchanged nightly grader (scripts/daily_dabble_20261115.py, the copy that
scripts/nightly_dabble_grade.py calls) in-process, with two differences:

1. research.dabble_tracking.common.norm_market also knows the Dec 11 Dabble feed stat
   keys 'shots' (NHL shots on goal), 'three-made' (NBA threes), 'assists_points' and
   'assists_rebounds'. Without this, 'shots'/'three-made' raise ValueError and abort the
   run, and the assists_* combos fall through to the single-stat regexes. The same change
   is in research/bugs/dabble_shots_market_cos034.patch; the wrapper is a no-op for names
   the patched common.py already maps, and still maps them if that patch is reverted.
2. The grader's evidence cache (data/iteration/dabble_2026-11-15/evidence, whose
   manifest.json other bots have uncommitted edits in) is redirected to a scratch copy,
   so newly fetched/slimmed final boxes never touch the shared cache. Extra final ESPN
   summaries can be supplied read-only with --extra-evidence DIR (files <league>_<event>.json).

Outputs go only to --output-dir, which must be new and outside data/ and
research/dabble_tracking/. Nothing in research/dabble_tracking is written.

  python3 research/bugs/cos034_dabble/nightly_dabble_grade_cos034.py \
      --snapshot-dir research/daily_grading_2026-12-16/dabble_snapshot \
      --output-dir /workspace/bugs_cos034/regrade --extra-evidence DIR [--allow-network]
"""
import argparse
import importlib.util
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import research.dabble_tracking.common as common  # noqa: E402

FEED_ALIAS = {'shots': 'shots_on_goal', 'three_made': 'threes', 'three-made': 'threes',
              'assists_points': 'points_assists', 'assists_rebounds': 'rebounds_assists'}
_orig_norm_market = common.norm_market


def norm_market(s):
    key = s.strip().lower().removeprefix('prop:').removeprefix('player_')
    if key in FEED_ALIAS:
        return FEED_ALIAS[key]
    return _orig_norm_market(s)


def load_grader():
    spec = importlib.util.spec_from_file_location(
        'daily_dabble_nightly', ROOT / 'scripts/daily_dabble_20261115.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.norm_market = norm_market
    return mod


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--since', default='2026-10-21')
    ap.add_argument('--through', default='2026-12-15')
    ap.add_argument('--snapshot-dir', type=Path, required=True)
    ap.add_argument('--output-dir', type=Path, required=True)
    ap.add_argument('--cache-dir', type=Path, help='scratch evidence cache (default: <output-dir>_evidence_cache)')
    ap.add_argument('--extra-evidence', type=Path, action='append', default=[])
    ap.add_argument('--allow-network', action='store_true')
    a = ap.parse_args()
    out = a.output_dir.resolve()
    for bad in (ROOT / 'data', ROOT / 'research/dabble_tracking'):
        if out == bad or bad in out.parents:
            sys.exit(f'refusing output dir inside {bad}')
    if out.exists():
        sys.exit(f'refusing to overwrite existing {out}')
    cache = (a.cache_dir or out.parent / (out.name + '_evidence_cache')).resolve()
    shared = ROOT / 'data/iteration/dabble_2026-11-15/evidence'
    if cache == shared or shared in cache.parents:
        sys.exit('refusing to use the shared evidence cache')
    if ROOT not in cache.parents:
        sys.exit(f'--cache-dir must be inside {ROOT} (the grader records cache paths relative to it)')
    if not cache.exists():
        shutil.copytree(shared, cache)

    g = load_grader()
    base_init = g.Evidence.__init__
    extra = [p.resolve() for p in a.extra_evidence]

    def init(self, allow_network=False):
        base_init(self, allow_network)
        self.cache = cache
        self.manifest = cache / 'manifest.json'
        self.participation_path = cache / 'participation.json'

    base_get = g.Evidence.get

    def get(self, league, event, period='full_game'):
        box = base_get(self, league, event, period)
        if box is None and event and period == 'full_game':
            for d in extra:
                p = d / f'{league}_{event}.json'
                if p.exists():
                    import json
                    obj = json.loads(p.read_text())
                    if g.final(obj):
                        box = g.slim_box(obj)
                        key = f'{league}_{event}'
                        if not (cache / f'{key}.json').exists():
                            g.save_new(cache / f'{key}.json', box)
                        self.boxes[key] = box
                        break
        return box

    g.Evidence.__init__ = init
    g.Evidence.get = get
    argv = [sys.argv[0], '--since', a.since, '--through', a.through,
            '--output-dir', str(out), '--snapshot-dir', str(a.snapshot_dir.resolve())]
    if a.allow_network:
        argv.append('--allow-network')
    sys.argv = argv
    g.main()


if __name__ == '__main__':
    main()
