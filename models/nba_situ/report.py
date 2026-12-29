"""Render research/nba_factors/RESULTS.md tables from results.json (narrative is written by hand)."""
import json
from pathlib import Path
RES = Path(__file__).resolve().parents[2]/'research/nba_factors'


def pct(x): return '—' if x is None else f'{100*x:.1f}%'
def ci(c): return '—' if not c or c[0] is None else f'[{100*c[0]:.1f}, {100*c[1]:.1f}]'


def tables():
    r = json.loads((RES/'results.json').read_text()); t = r['tests']
    L = ['| Test | Market / side | N / games | Hit − implied | Median-price ROI [95% CI] | 2025+ ROI (N) | p | q | Survivor |', '|---|---|---:|---:|---:|---:|---:|---:|---|']
    for k, v in t.items():
        L.append(f"| {k} | {v['market'].replace('player_','')} {v['side']} | {v['n']}/{v['games']} | {pct(v.get('effect'))} | {pct(v.get('median_roi'))} {ci(v.get('median_ci'))} | {pct(v.get('roi_2025'))} ({v.get('n_2025',0)}) | {v['p']:.3f} | {v['q']:.3f} | {'**YES**' if v['survivor'] else 'no'} |")
    S = ['| Market:season | B1−mkt ΔLL [CI] | Ridge−mkt ΔLL [CI] | XGB−mkt ΔLL [CI] | Ridge−B1 | XGB−B1 | N |', '|---|---|---|---|---|---|---:|']
    for k, v in r['scores'].items():
        f = lambda a: f"{-1000*v[a]['dll']:+.2f} [{-1000*v[a]['ci'][1]:+.2f}, {-1000*v[a]['ci'][0]:+.2f}]"
        S.append(f"| {k} | {f('p_b1_vs_market_p')} | {f('p_r_vs_market_p')} | {f('p_g_vs_market_p')} | {-1000*v['p_r_vs_p_b1']['dll']:+.2f} | {-1000*v['p_g_vs_p_b1']['dll']:+.2f} | {v['p_r_vs_market_p']['n']} |")
    G = ['| Model | Gap bucket (pts) | Season | N | Mean model p | Mean implied | Realized hit [CI] | ROI [CI] |', '|---|---|---|---:|---:|---:|---:|---:|']
    for m, rows in r['gap_buckets'].items():
        for x in rows:
            if not x['n']: G.append(f"| {m} | {x['bucket']} | {x['season']} | 0 | | | | |"); continue
            G.append(f"| {m} | {x['bucket']} | {x['season']} | {x['n']} | {pct(x['model_p'])} | {pct(x['implied'])} | {pct(x['hit'])} {ci(x['hit_ci'])} | {pct(x['roi'])} {ci(x['roi_ci'])} |")
    H = ['| Model | p_side ≥ | N | Mean model p | Mean implied | Realized hit [CI] |', '|---|---:|---:|---:|---:|---:|']
    for m, rows in r['high_prob'].items():
        for x in rows:
            H.append(f"| {m} | {x['threshold']:.2f} | {x['n']} | {pct(x['model_p'])} | {pct(x['implied'])} | {pct(x['hit'])} {ci(x['hit_ci'])} |")
    P = ['| Distribution | Predicted P(X ≥ k) bin | N | Mean predicted | Realized [CI] |', '|---|---|---:|---:|---:|']
    for m, v in r['pseudo_ladder'].items():
        for x in v['bins']:
            P.append(f"| {m} | {x['bin']} | {x['n']} | {pct(x['model_p'])} | {pct(x['hit'])} {ci(x['hit_ci'])} |")
        for mk, y in v['by_market'].items():
            P.append(f"| {m} | all .70–.95, {mk.replace('player_','')} | {y['n']} | {pct(y['model_p'])} | {pct(y['hit'])} |")
    A = ['| Model p_alt bin | N | Mean model | Mean alt no-vig | Realized |', '|---|---:|---:|---:|---:|']
    for x in r['alt_desc']['calib']:
        if x['n']: A.append(f"| {x['bin']} | {x['n']} | {pct(x['model'])} | {pct(x['market'])} | {pct(x['hit'])} |")
    return '\n'.join(L), '\n'.join(S), '\n'.join(G), '\n'.join(H), '\n'.join(P), '\n'.join(A), r


if __name__ == '__main__':
    for x in tables()[:6]: print(x, '\n')
