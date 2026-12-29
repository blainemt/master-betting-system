#!/usr/bin/env python3
"""BUG-030 check: is the NHL split-TOI kill-switch rollback (model_incumbent) still usable?

NHL_SPLIT_TOI_FALLBACK=0 makes models/nhl_split_toi.prediction_view swap every repaired
NHL market for its stored model_incumbent. The incumbent is the pre-Wave-E model with no
split-TOI fallback; as the season goes on more skaters lack split TOI and its means
collapse toward 0 (SOG mean ratio 0.68 on Nov 3, 0.10 on Dec 10). This check reads one
predictions file (no recursion) and exits 2 when incumbent/v3 mean ratio is outside
[0.5, 2] for any market, or when the kill switch is set in this environment.
Usage: python3 research/bugs/check_nhl_incumbent_rollback.py [--date YYYY-MM-DD | --file PATH]
"""
import argparse, json, os, statistics, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LO, HI = 0.5, 2.0


def ratios(data):
    out = {}
    for p in data.get('players', {}).values():
        for key, m in p.get('markets', {}).items():
            inc = m.get('model_incumbent')
            if not inc or m.get('mean') is None or inc.get('mean') is None:
                continue
            a, b = out.setdefault(key, ([], []))
            a.append(float(m['mean'])); b.append(float(inc['mean']))
    return {k: (len(a), statistics.mean(a), statistics.mean(b),
                statistics.mean(b) / statistics.mean(a) if statistics.mean(a) else float('inf'))
            for k, (a, b) in out.items()}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=os.environ.get('SLATE_DATE') or date.today().isoformat())
    ap.add_argument('--file')
    a = ap.parse_args(argv)
    path = Path(a.file) if a.file else ROOT / f'data/predictions/nhl_{a.date}.json'
    if not path.exists():
        print(f'NO FILE {path}'); return 1
    bad = False
    for k, (n, mv, mi, r) in sorted(ratios(json.load(open(path))).items()):
        ok = LO <= r <= HI
        bad |= not ok
        print(f'{"OK " if ok else "DEGENERATE"} {k}: n={n} v3_mean={mv:.3f} incumbent_mean={mi:.3f} ratio={r:.3f}')
    ks = os.environ.get('NHL_SPLIT_TOI_FALLBACK') == '0'
    if ks:
        print('KILL SWITCH SET: NHL_SPLIT_TOI_FALLBACK=0 in this environment')
    if bad:
        print('Rollback target unusable: do NOT set NHL_SPLIT_TOI_FALLBACK=0; '
              'and do not compare v3 against model_incumbent from this file.')
    return 2 if (bad or ks) else 0


if __name__ == '__main__':
    sys.exit(main())
