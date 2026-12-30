#!/usr/bin/env python3
import pandas as pd
from pathlib import Path

W = Path('/workspace/master-betting/research/freebuff_runs/gb200_005_opencode_work')
h = pd.read_csv(W / 'holdout_cells_with_diag.csv')


def fmt(v, d=3):
    return '—' if pd.isna(v) else f'{v:.{d}f}'


def price(n, hit, ask):
    if pd.isna(n) or n == 0:
        return '—'
    return f'{int(n)} @ {fmt(hit)}/{fmt(ask)}'


def row(r):
    c, m = r.cell.split('|')
    rule = f'clock {c} & lead {m}'
    fold = f'{fmt(r.fold1_hit, 2)}/{fmt(r.fold2_hit, 2)}/{fmt(r.fold3_hit, 2)}'
    return (f'| NBA | `{rule}` | {int(r.discovery_n)} / {fmt(r.discovery_hit)} '
            f'(g {fmt(r.discovery_game_hit)}) / '
            f'{price(r.discovery_band_n, r.discovery_band_hit, r.discovery_band_ask)} | {fold} | '
            f'{int(r.holdout_n)} / {fmt(r.holdout_hit)} (g {fmt(r.holdout_game_hit)}) / '
            f'{price(r.holdout_band_n, r.holdout_band_hit, r.holdout_band_ask)} | **{r.verdict}** |')


f = h[h.family.notna()].sort_values(['verdict', 'discovery_hit'], ascending=[True, False])
lines = ['| Sport | Rule | Discovery n / hit (game hit) / price band [n @ hit/ask] | Fold stability F1/F2/F3 | Holdout n / hit (game hit) / price band [n @ hit/ask] | Verdict |',
         '|---|---|---:|---|---:|---|']
lines += [row(r) for _, r in f.iterrows()]
(W / 'frozen_table.md').write_text('\n'.join(lines) + '\n')

b = h[(h.discovery_hit >= 0.80) & (h.discovery_hit <= 0.95) & (h.discovery_n >= 30)].sort_values('discovery_n', ascending=False)
blines = ['| Sport | Cell | Discovery n / hit (game hit) / price band [n @ hit/ask] | Fold stability F1/F2/F3 | Holdout n / hit (game hit) / price band [n @ hit/ask] | Verdict |',
          '|---|---|---:|---|---:|---|']
blines += [row(r) for _, r in b.iterrows()]
(W / 'band_map_table.md').write_text('\n'.join(blines) + '\n')
print('wrote', len(f), 'frozen rows and', len(b), 'band rows')
