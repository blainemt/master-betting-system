#!/usr/bin/env python3
"""Exp 143 addendum (IDEA-2026-12-02-177) FROZEN exploratory forward look: ask-bid gate (tight <= 0.02 vs wide > 0.02) on own-side ask 0.85-0.99 NBA/NHL prop legs.
PAPER / READ-ONLY / no RFQ / no order / no builder change.  Spec: exp143_idea177_spread_gate_forward_spec.md (hash in exp143_idea177_SHA256.txt).  Run ONCE after >= 14 settled nights (IDEA-56); before that it prints running counts and TOO SHORT.
Data: leg_selection_grid.load_u1() (public S-2h candle ask/bid; any new day directory under leg_selection_grid_data/ is auto-loaded).  Window: event date >= 2026-12-03.
r = (y - a - 0.07 a (1-a)) * 100 per leg, y of a NO leg = 1 - YES settlement value.  Game-clustered bootstrap, B=10000, seed 20261203.  Cells: (nba,no), (nba,yes), (nhl,no) props, own-side ask in [0.85, 0.9901)."""
import os, sys, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import leg_selection_grid as G
START = '2026-12-03'; B = 10000; SEED = 20261203; TIGHT = 0.0201
def boot(x, seed):
    g = x.assign(t=(x.spread <= TIGHT)).groupby(['gm', 't']).r.agg(['sum', 'size']).unstack(fill_value=0)
    s0, s1 = g['sum'].get(False, 0 * g.index.values).values, g['sum'].get(True, 0 * g.index.values).values
    n0, n1 = g['size'].get(False, 0 * g.index.values).values.astype(float), g['size'].get(True, 0 * g.index.values).values.astype(float)
    k = np.random.default_rng(seed).integers(0, len(g), (B, len(g))); a, b = n1[k].sum(1), n0[k].sum(1); ok = (a > 0) & (b > 0)
    d = s1[k].sum(1)[ok] / a[ok] - s0[k].sum(1)[ok] / b[ok]; return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
def cell(x, seed):
    t, w = x[x.spread <= TIGHT], x[x.spread > TIGHT]
    if len(t) < 30 or len(w) < 30: return dict(n_tight=len(t), n_wide=len(w), note='too few (<30) in a group')
    return dict(n_tight=len(t), n_wide=len(w), n_games=int(x.gm.nunique()), n_days=int(x.day.nunique()), r_tight=round(float(t.r.mean()), 2), r_wide=round(float(w.r.mean()), 2), diff=round(float(t.r.mean() - w.r.mean()), 2), ci=[round(q, 2) for q in boot(x, seed)])
def main():
    U1, _ = G.load_u1(); D = U1[(U1.blk == 'props') & (U1.day >= START) & (U1.a >= .85) & (U1.a < .9901) & (U1.spread.notna())]
    days = sorted(D.day.unique()); out = dict(window_start=START, n_days=len(days), date_min=days[0] if days else None, date_max=days[-1] if days else None, TOO_SHORT_IDEA56=len(days) < 14, cells={})
    print(f'settled nights since {START}: {len(days)} ({out["date_min"]}..{out["date_max"]})' + ('  -> TOO SHORT (<14), running counts only' if len(days) < 14 else ''))
    for lg, sd in (('nba', 'no'), ('nba', 'yes'), ('nhl', 'no')):
        x = D[(D.lg == lg) & (D.side == sd)]; c = dict(all=cell(x, SEED + 1)) if len(days) >= 14 else dict(counts=dict(n=len(x), n_tight=int((x.spread <= TIGHT).sum()), n_wide=int((x.spread > TIGHT).sum())))
        if len(days) >= 14:
            h = len(days) // 2; c['first_half'] = cell(x[x.day.isin(days[:h])], SEED + 2); c['second_half'] = cell(x[x.day.isin(days[h:])], SEED + 3)
        out['cells'][f'{lg}|{sd}'] = c; print(lg, sd, c)
    return out
if __name__ == '__main__':
    json.dump(main(), open(os.path.join(H, 'exp143_idea177_forward_look_output.json'), 'w'), indent=1)
