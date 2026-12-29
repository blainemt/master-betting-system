#!/usr/bin/env python3
"""Apply research/ncaab/calibration/ncaab_calibrator_v1.json to NCAAB Kalshi legs (paper only, read-only on inputs).

Library:
    from apply_calibrator import calibrate
    p_cal, cal_source, certified, status = calibrate(p_raw_side, family, side)
      family in GAME|SPREAD|TOTAL|1H|1HSPREAD|1HTOTAL|TEAMTOTAL (or quote-log market_type moneyline|spread|total), side YES|NO,
      p_raw_side = model p that the bought side wins (quote-time-log model_p_raw for that row).
    Returns p_cal=None and cal_source='raw' unless the group is CERTIFIED and p_raw_side >= 0.50.
    A non-certified group never yields a calibrated p (this is the CoS-037 rule: blank, not raw).

CLI (shadow preview, writes only into this folder):
    python3 research/ncaab/calibration/apply_calibrator.py --date 2026-12-16
"""
import argparse, glob, json, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CAL = HERE / 'ncaab_calibrator_v1.json'
MT = {'moneyline': 'GAME', 'spread': 'SPREAD', 'total': 'TOTAL'}
_C = None


def _load():
    global _C
    if _C is None:
        _C = json.load(open(CAL))
    return _C


def platt(p, a, b):
    p = min(1 - 1e-4, max(1e-4, float(p)))
    z = a + b * math.log(p / (1 - p))
    return 1 / (1 + math.exp(-max(-35, min(35, z))))


def calibrate(p_raw_side, family, side, shadow=False):
    """(p_cal, cal_source, certified, status). shadow=True also returns the uncertified Platt value (for research display only)."""
    fam = MT.get(str(family).lower(), str(family).upper()); g = f'{fam}_{str(side).upper()}'
    G = _load()['groups'].get(g)
    if G is None: return None, 'raw', False, 'UNKNOWN_GROUP'
    if 'a' not in G or p_raw_side is None or not (p_raw_side == p_raw_side) or p_raw_side < 0.5:
        return None, 'raw', False, G['status'] if 'a' in G else G['status']
    pc = platt(p_raw_side, G['a'], G['b'])
    if G.get('certified'):
        if G.get('max_certified_p') is not None and pc > G['max_certified_p']:
            pc = G['max_certified_p']
        return pc, 'ncaab_calibrator_v1', True, G['status']
    return (pc if shadow else None), 'raw', False, G['status']


def preview(date):
    import pandas as pd
    snaps = sorted(glob.glob(str(ROOT / 'research/model_continuous/quote_time_log/log/snap_*.parquet')))
    s = pd.read_parquet(snaps[-1])
    s = s[(s.sport == 'NCAAB') & (s.game_date_pt == date)].copy()
    n_all = len(s)
    s = s[s.pregame.fillna(False) & (s.minutes_to_tip > 0) & s.ask_valid.fillna(False) & s.model_p_raw.notna()]
    rows = []
    for _, r in s.iterrows():
        p = float(r.model_p_raw)
        pc, src, cert, st = calibrate(p, r.market_type, r.side, shadow=True)
        rows.append(dict(game=str(r.game_key).split('|')[1], tip_pt=r.game_start_pt, ticker=r.ticker, market=MT.get(r.market_type, r.market_type), side=str(r.side).upper(),
                         line=r.line, yes_sub_title=r.yes_sub_title, model_p_raw=round(p, 4), shadow_platt_p=None if pc is None else round(pc, 4),
                         model_p_cal=(round(pc, 4) if cert else ''), cal_status=st, certified=cert, kalshi_ask=r.ask, minutes_to_tip=round(float(r.minutes_to_tip), 1),
                         served=bool(0.05 < p < 0.95 and float(r.ask) < 0.95)))
    df = pd.DataFrame(rows)
    out = HERE / f'calibrated_slate_preview_{date}.csv'
    df.to_csv(out, index=False)
    summ = dict(snapshot=Path(snaps[-1]).name, date=date, ncaab_rows_in_snapshot_for_date=int(n_all), unplayed_priced_modelled_rows=int(len(df)))
    if len(df):
        summ.update(games=int(df.game.nunique()), certified_rows=int(df.certified.sum()),
                    certified_cal_ge_090=int(((df.model_p_cal != '') & (pd.to_numeric(df.model_p_cal, errors='coerce') >= 0.90)).sum()),
                    certified_cal_ge_080=int(((df.model_p_cal != '') & (pd.to_numeric(df.model_p_cal, errors='coerce') >= 0.80)).sum()),
                    raw_ge_080_served=int(((df.model_p_raw >= 0.80) & df.served).sum()), raw_ge_090_served=int(((df.model_p_raw >= 0.90) & df.served).sum()),
                    shadow_platt_ge_090_uncertified=int((df.shadow_platt_p.fillna(0) >= 0.90).sum()),
                    by_status=df.groupby(['market', 'side', 'cal_status']).size().astype(int).to_dict())
        summ['by_status'] = {'|'.join(k): v for k, v in summ['by_status'].items()}
    json.dump(summ, open(HERE / f'calibrated_slate_preview_{date}.json', 'w'), indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True)
    preview(ap.parse_args().date)
