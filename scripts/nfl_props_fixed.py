#!/usr/bin/env python3
"""Calibrated NFL player-prop probabilities (Issues Bot, Dec 9 2026). NEW file; edits nothing existing.

Why: the 176 Dabble NFL props served at >=80% hit 56.8% (model said 86.7%). Root cause and evidence:
research/issues_bot/nfl_prop_calib_fix/README.md. Two layers:
  1. inputs: the raw model p must come from a forecast built AFTER the snap-count refresh
     (scripts/nfl_predict_gated.py). This script fails closed (exit 3) unless
     data/raw/nfl_v2/INPUTS_CHECK.json says coverage ok and was checked within --max-age-h hours.
  2. calibration: p = m + w[stat] * (p_model - m), m = the venue's no-vig price for that exact line,
     w fit walk-forward by log loss (calib.json), then capped (0.75; 0.70 on Dabble main lines) and
     never more than 0.10 above m. No market price => no probability (excluded, never 0.5).

Input  --legs CSV with columns: player, stat (receptions|reception_yds|rush_yds|pass_yds), side (over|under),
       line, model_prob, market_p [, venue]
Output a NEW csv (exclusive create) next to --out-dir, columns + p_fixed, status.
Usage: python3 scripts/nfl_props_fixed.py --legs legs.csv [--out-dir research/issues_bot/nfl_prop_calib_fix/out]
"""
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CALIB = ROOT / 'research/issues_bot/nfl_prop_calib_fix/calib.json'
CHECK = ROOT / 'data/raw/nfl_v2/INPUTS_CHECK.json'


def gate(max_age_h):
    try:
        j = json.loads(CHECK.read_text())
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(j['checked_at'])).total_seconds() / 3600
        ok = bool(j.get('coverage', {}).get('ok')) and j['coverage'].get('pbp_teams_present', False)
    except Exception as e:  # missing or unreadable check file
        return False, f'INPUTS_CHECK unreadable: {e}'
    if not ok:
        return False, 'INPUTS_CHECK coverage not ok'
    if age > max_age_h:
        return False, f'INPUTS_CHECK is {age:.1f} h old (> {max_age_h})'
    return True, f'inputs ok, checked {age:.1f} h ago'


def fix(df, cal):
    w = cal['w']
    out = df.copy()
    out['p_fixed'] = pd.NA
    out['status'] = 'ok'
    for i, r in out.iterrows():
        m, p = r.get('market_p'), r.get('model_prob')
        if pd.isna(p) or not (0 < float(p) < 1):
            out.at[i, 'status'] = 'excluded_no_model_prob'; continue
        if pd.isna(m) or not (0 < float(m) < 1):
            out.at[i, 'status'] = 'excluded_no_market_price'; continue
        if r['stat'] not in w:
            out.at[i, 'status'] = 'excluded_unknown_stat'; continue
        m, p = float(m), float(p)
        q = m + w[r['stat']] * (p - m)
        cap = cal['dabble_main_line_cap'] if str(r.get('venue', '')).lower() == 'dabble' else cal['cap']
        q = min(q, cap, m + cal['never_above_market_plus'])
        out.at[i, 'p_fixed'] = round(q, 4)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--legs', required=True)
    ap.add_argument('--out-dir', default=str(ROOT / 'research/issues_bot/nfl_prop_calib_fix/out'))
    ap.add_argument('--max-age-h', type=float, default=48)
    ap.add_argument('--skip-gate', action='store_true', help='research/backtests only; never for live tickets')
    a = ap.parse_args()
    if not a.skip_gate:
        ok, msg = gate(a.max_age_h)
        print(msg, file=sys.stderr)
        if not ok:
            sys.exit(3)
    cal = json.loads(CALIB.read_text())
    out = fix(pd.read_csv(a.legs), cal)
    d = Path(a.out_dir); d.mkdir(parents=True, exist_ok=True)
    p = d / f"nfl_props_fixed_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}.csv"
    with p.open('x') as f:
        out.to_csv(f, index=False)
    print(p)
    print(out.status.value_counts().to_string(), file=sys.stderr)


if __name__ == '__main__':
    main()
