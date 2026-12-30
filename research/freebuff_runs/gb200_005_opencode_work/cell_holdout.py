#!/usr/bin/env python3
"""GB200-005-O holdout: one-shot scoring of frozen cell rules (research only)."""
import json, os
from pathlib import Path
import numpy as np
import pandas as pd

INDIR = Path(os.environ['AGENT37_INPUT_DIR'])
OUTDIR = Path(os.environ['AGENT37_OUTPUT_DIR'])

CLOCK = ['OT', 'R0_120', 'R120_180', 'R180_300', 'R300_420', 'R420_600',
         'R600_720', 'R720_1080', 'R1080_1440', 'R1440_2160', 'R2160_2880']
MARGINS = ['1_2', '3_4', '5_7', '8_9', '10_11', '12_14', '15_19', '20p']


def find(name):
    hits = list(INDIR.rglob(name))
    if not hits:
        raise FileNotFoundError(f'{name} under {INDIR}')
    return hits[0]


def assign(df):
    d = df.copy()
    d['sec_game'] = np.where(d.period <= 4, d.sec + 720.0 * (4 - d.period), -d.sec)
    c = np.full(len(d), '', dtype=object)
    c[d.period >= 5] = 'OT'
    bounds = [(0, 120, 'R0_120'), (120, 180, 'R120_180'), (180, 300, 'R180_300'),
              (300, 420, 'R300_420'), (420, 600, 'R420_600'), (600, 720, 'R600_720'),
              (720, 1080, 'R720_1080'), (1080, 1440, 'R1080_1440'),
              (1440, 2160, 'R1440_2160'), (2160, 2880, 'R2160_2880')]
    for lo, hi, lab in bounds:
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
    fr = json.loads(find('frozen_candidates.json').read_text())
    dc = pd.read_csv(find('discovery_cells.csv'))
    st = assign(pd.read_parquet(find('holdout_states.parquet')))
    q = assign(pd.read_parquet(find('holdout_quotes.parquet')))
    out = []
    disc = dc.set_index('cell')
    for c in CLOCK:
        for m in MARGINS:
            name = c + '|' + m
            s = st[st.cell == name]
            qs = q[q.cell == name]
            qb = qs[(qs.ask_yes >= 0.80) & (qs.ask_yes <= 0.95)]
            n = len(s)
            ng = int(s.event_id.nunique())
            k = int(s.leader_won.sum())
            gh = float(s.groupby('event_id').leader_won.mean().mean()) if n else np.nan
            row = dict(sport='NBA', cell=name, clock_bin=c, margin_bin=m,
                       holdout_n=n, holdout_k=k, holdout_games=ng,
                       holdout_dates=int(s.slate_date.nunique()),
                       holdout_hit=k / n if n else np.nan, holdout_game_hit=gh,
                       holdout_price_n=len(qs), holdout_price_games=int(qs.event_id.nunique()),
                       holdout_price_hit=float(qs.leader_won.mean()) if len(qs) else np.nan,
                       holdout_price_ask=float(qs.ask_yes.mean()) if len(qs) else np.nan,
                       holdout_band_n=len(qb),
                       holdout_band_hit=float(qb.leader_won.mean()) if len(qb) else np.nan,
                       holdout_band_ask=float(qb.ask_yes.mean()) if len(qb) else np.nan)
            if name in disc.index:
                dr = disc.loc[name]
                row.update(dict(discovery_n=int(dr.discovery_n), discovery_games=int(dr.discovery_games),
                                discovery_hit=float(dr.discovery_hit),
                                discovery_game_hit=float(dr.discovery_game_hit),
                                fold1_hit=float(dr.fold1_hit), fold2_hit=float(dr.fold2_hit),
                                fold3_hit=float(dr.fold3_hit),
                                fold1_games=int(dr.fold1_games), fold2_games=int(dr.fold2_games),
                                fold3_games=int(dr.fold3_games),
                                discovery_band_n=int(dr.band_n), discovery_band_hit=float(dr.band_hit),
                                discovery_band_ask=float(dr.band_ask)))
            out.append(row)
        r = []
    res = pd.DataFrame(out)
    fz = pd.DataFrame(fr['frozen'])
    if len(fz):
        res = res.merge(fz[['cell', 'family', 'p0', 'direction', 'disc_p']], on='cell', how='left')
    else:
        res['family'] = None
    verdicts = []
    for _, r in res.iterrows():
        if pd.isna(r.get('family')):
            verdict = 'NOT FROZEN'
        else:
            thr = 0.97 if r.family == 'cell_hi97' else 0.80
            fold_hits = np.array([r.fold1_hit, r.fold2_hit, r.fold3_hit], dtype=float)
            fold_games = np.array([r.fold1_games, r.fold2_games, r.fold3_games], dtype=float)
            fold_ok = int(((fold_games >= 2) & (fold_hits >= thr)).sum()) >= 2
            if r.direction == 'neg':
                if r.holdout_games >= 3 and r.holdout_hit < 0.80 and r.holdout_game_hit < 0.80:
                    verdict = 'CONFIRMED'
                elif r.holdout_games >= 3 and r.holdout_hit >= 0.80:
                    verdict = 'NOT CONFIRMED'
                else:
                    verdict = 'INCONCLUSIVE'
            else:
                if r.holdout_games >= 3 and r.holdout_hit >= thr and r.holdout_game_hit >= thr and fold_ok:
                    verdict = 'CONFIRMED'
                elif r.holdout_games >= 3 and (r.holdout_hit < thr or r.holdout_game_hit < thr):
                    verdict = 'NOT CONFIRMED'
                else:
                    verdict = 'INCONCLUSIVE'
        verdicts.append(verdict)
    res['verdict'] = verdicts
    res.to_csv(OUTDIR / 'holdout_cells.csv', index=False)
    summary = dict(
        n_cells=len(res), n_frozen=int(res.family.notna().sum()),
        verdicts=res.verdict.value_counts().to_dict(),
        by_family={f'{k[0]}|{k[1]}': int(v) for k, v in res[res.family.notna()].groupby(['family', 'verdict']).size().items()},
        holdout_games=int(st.event_id.nunique()), holdout_dates=sorted(st.slate_date.unique().tolist()),
        holdout_price_n=int(len(q)), holdout_price_dates=sorted(q.slate_date.unique().tolist()),
        outcome_mismatch=int((q.y_yes != q.leader_won).sum()))
    (OUTDIR / 'holdout_summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, default=str))


if __name__ == '__main__':
    main()
