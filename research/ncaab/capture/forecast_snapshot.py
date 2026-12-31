#!/usr/bin/env python3
"""Forecast custody step (paper only): frozen CBB model -> timestamped pre-tip forecasts.

Runs research/cbb/model.build_features + the frozen production calibrator
(data/cbb/production_calibration.json) on COPIES of the price-free inputs, in a scratch dir,
so nothing under data/cbb is written. Keeps season-2027 games from today (PT) through --days ahead.
Output: research/ncaab/capture/forecasts/forecast_<UTC>.parquet + one manifest line
(created_at, input sha256s, output sha256, n games). Kalshi quotes are never read.
"""
import argparse, hashlib, json, os, shutil, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[3]
CBB = ROOT / 'research/cbb'; DATA = ROOT / 'data/cbb'
CAP = ROOT / 'research/ncaab/capture'; SCR = CAP / 'forecast_scratch'; OUT = CAP / 'forecasts'
INPUTS = ['games.parquet', 'participation.parquet', 'roster_continuity_snapshots.json', 'roster_continuity_2027.csv']
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

def copy_input(src, dst):
    """Make an independent scratch copy, even if dst was hard-linked or symlinked to src."""
    src, dst = Path(src), Path(dst)
    fd, tmp = tempfile.mkstemp(prefix='.' + dst.name + '.', suffix='.tmp', dir=str(dst.parent))
    os.close(fd)
    try:
        if src.resolve() == dst.resolve() and dst.is_symlink():
            shutil.copy2(src.resolve(), tmp)
        else:
            shutil.copy2(src.resolve() if src.is_symlink() else src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--days', type=int, default=2); a = ap.parse_args()
    SCR.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for f in INPUTS:
        copy_input(DATA / f, SCR / f); hashes[f] = sha(SCR / f)
    (SCR / 'raw').mkdir(exist_ok=True)
    link = SCR / 'raw/rosters_2027'
    if not link.exists(): link.symlink_to(DATA / 'raw/rosters_2027')  # read-only glob of receipts
    cal = json.loads((DATA / 'production_calibration.json').read_text()); hashes['production_calibration.json'] = sha(DATA / 'production_calibration.json')
    sys.path.insert(0, str(CBB))
    import storage; storage.DATA = SCR
    import model; model.DATA = SCR
    today = datetime.now(ZoneInfo('America/Los_Angeles')).date()
    asof = (today + timedelta(days=a.days)).isoformat()
    feats = model.build_features(asof=asof, quiet=True)
    f = feats[(feats.season == 2027) & (feats.game_day.astype(str) >= today.isoformat()) & ~feats.final.astype(bool)]
    pred = model.apply_calibrator(f, cal)
    created = datetime.now(timezone.utc)
    path = OUT / f"forecast_{created.strftime('%Y%m%dT%H%M%SZ')}.parquet"
    pred['forecast_created_at'] = created.isoformat()
    pred.to_parquet(path, index=False)
    rec = dict(created_at=created.isoformat(), asof=asof, file=path.name, n=len(pred),
               days=sorted(pred.game_day.astype(str).unique().tolist()), output_sha256=sha(path), inputs=hashes,
               model_sha256=sha(CBB / 'model.py'))
    with open(OUT / 'manifest.jsonl', 'a') as m: m.write(json.dumps(rec) + '\n')
    print(json.dumps({k: rec[k] for k in ('created_at', 'file', 'n', 'days')}))

if __name__ == '__main__':
    main()
