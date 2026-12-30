#!/usr/bin/env python3
import json
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path('/workspace/master-betting')
W = BASE / 'research/freebuff_runs/gb200_005_opencode_work'
DISC = BASE / 'research/freebuff_runs/gb200_005_work'


def assign(df):
    d = df.copy()
    d['sec_game'] = np.where(d.period <= 4, d.sec + 720.0 * (4 - d.period), -d.sec)
    c = np.full(len(d), '', dtype=object)
    c[d.period >= 5] = 'OT'
    for lo, hi, lab in [(0, 120, 'R0_120'), (120, 180, 'R120_180'), (180, 300, 'R180_300'),
                        (300, 420, 'R300_420'), (420, 600, 'R420_600'), (600, 720, 'R600_720'),
                        (720, 1080, 'R720_1080'), (1080, 1440, 'R1080_1440'),
                        (1440, 2160, 'R1440_2160'), (2160, 2880, 'R2160_2880')]:
        c[(d.period <= 4) & (d.sec_game > lo) & (d.sec_game <= hi)] = lab
    m = np.full(len(d), '', dtype=object)
    mb = d.margin.to_numpy()
    for lo, hi, lab in [(1, 2, '1_2'), (3, 4, '3_4'), (5, 7, '5_7'), (8, 9, '8_9'),
                        (10, 11, '10_11'), (12, 14, '12_14'), (15, 19, '15_19')]:
        m[(mb >= lo) & (mb <= hi)] = lab
    m[mb >= 20] = '20p'
    d['cell'] = c + '|' + m
    return d


def main():
    st = assign(pd.read_parquet(DISC / 'states_discovery.parquet'))
    ho = assign(pd.read_parquet(W / 'holdout_states.parquet'))
    qd = assign(pd.read_parquet(DISC / 'quotes_discovery.parquet'))
    qh = assign(pd.read_parquet(W / 'holdout_quotes.parquet'))
    h = pd.read_csv(W / 'agent37_holdout/000/output/holdout_cells.csv')

    def first_entry(d):
        return d.sort_values(['event_id', 'ts']).groupby(['cell', 'event_id'], as_index=False).first()

    fd, fh = first_entry(st), first_entry(ho)
    gd = fd.groupby('cell').leader_won.agg(['size', 'mean']).rename(columns={'size': 'first_games', 'mean': 'first_hit'})
    gh = fh.groupby('cell').leader_won.agg(['size', 'mean']).rename(columns={'size': 'holdout_first_games', 'mean': 'holdout_first_hit'})
    out = h.merge(gd, on='cell', how='left').merge(gh, on='cell', how='left')
    out['snap_game_gap'] = out.discovery_hit - out.discovery_game_hit
    out.to_csv(W / 'holdout_cells_with_diag.csv', index=False)

    def band_summary(q, tag):
        b = q[(q.ask_yes >= 0.80) & (q.ask_yes <= 0.95)]
        m1 = b[(b.margin >= 1) & (b.margin <= 4)]
        m5 = b[(b.margin >= 5) & (b.margin <= 11)]
        m12 = b[(b.margin >= 12) & (b.margin <= 19)]
        m20 = b[b.margin >= 20]
        rows = []
        for lab, s in [('all 0.80-0.95', b), ('lead 1-4', m1), ('lead 5-11', m5),
                       ('lead 12-19', m12), ('lead 20+', m20)]:
            rows.append(dict(panel=tag, bucket=lab, n=len(s), games=int(s.event_id.nunique()),
                             dates=int(s.slate_date.nunique()),
                             hit=float(s.leader_won.mean()) if len(s) else np.nan,
                             ask=float(s.ask_yes.mean()) if len(s) else np.nan,
                             edge=float(s.leader_won.mean() - s.ask_yes.mean()) if len(s) else np.nan))
        return rows

    bs = band_summary(qd, 'discovery') + band_summary(qh, 'holdout')
    bdf = pd.DataFrame(bs)
    bdf.to_csv(W / 'band_quote_summary.csv', index=False)
    print(bdf.to_string(index=False))
    print()
    print('snap-vs-game inflation (cells n>=50):',
          round(float(out[out.discovery_n >= 50].snap_game_gap.mean()), 4),
          'max', round(float(out[out.discovery_n >= 50].snap_game_gap.max()), 4))
    fc = out[out.family.notna()].sort_values(['verdict', 'discovery_hit'])
    print(fc[['cell', 'discovery_hit', 'discovery_game_hit', 'first_hit', 'holdout_hit',
              'holdout_first_hit', 'verdict']].to_string(index=False))


if __name__ == '__main__':
    main()
