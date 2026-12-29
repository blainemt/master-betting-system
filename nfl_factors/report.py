"""Write RESULTS.md / results.json from results_raw.pickle."""
import json, pickle, hashlib, subprocess
from pathlib import Path
OUT = Path(__file__).resolve().parents[1]/'research/nfl_factors'
def pct(x): return 'NA' if x is None else f'{x:+.1%}'
def ci(c): return 'NA' if c is None or c[0] is None else f'[{c[0]:+.1%}, {c[1]:+.1%}]'
def r3(x): return 'NA' if x is None else f'{x:.3f}'
def main():
    res, diag, src = pickle.loads((OUT/'results_raw.pickle').read_bytes())
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    js = [{k: v for k, v in r.items() if k != '_bets'} for r in res]
    (OUT/'results.json').write_text(json.dumps(dict(code_head=head, prop_panel_source=src, tests=js, diagnostics=diag), indent=1, default=str))
    L = []
    L.append('| ID | Label | N bets / games | ROI at actual price [95% CI] | hit − implied | 2025+ N / ROI | p | q | Verdict |')
    L.append('|---|---|---:|---|---:|---|---:|---:|---|')
    for r in res:
        v = 'SURVIVOR' if r['survivor'] else ('underpowered' if r['n'] < 300 else 'rejected')
        if r['id'].startswith('A-'): v = 'rejected' if r['p'] > .1 else v
        L.append(f"| {r['id']} | {r.get('label','')} | {r['n']}/{r['games']} | {pct(r['roi'])} {ci(r['ci'])} | {pct(r.get('effect'))} | {r.get('n25',0)} / {pct(r.get('roi25'))} | {r['p']:.4f} | {r['q']:.3f} | {v} |")
    (OUT/'_table.md').write_text('\n'.join(L))
    G = []
    for k, v in diag.items():
        if k == 'alt' or 'gap_buckets' not in v: continue
        s = v['scores']
        G.append(f"**{k}** — OOS non-push N {s['n']}: log loss model {r3(s['ll_model'])} vs market {r3(s['ll_market'])} (gain {s['ll_gain']:+.4f}, CI [{s['ll_gain_ci'][0]:+.4f}, {s['ll_gain_ci'][1]:+.4f}]); Brier {r3(s['brier_model'])} vs {r3(s['brier_market'])}; 2025+ N {s['n25']} gain {s['ll_gain25']:+.4f}\n")
        G.append('| Gap bucket (pts) | N | mean model p | mean implied | realized hit [95% CI] | ROI |'); G.append('|---|---:|---:|---:|---|---:|')
        for b in v['gap_buckets']:
            G.append(f"| {b['bucket']} | {b['n']} | {r3(b['model_p'])} | {r3(b['implied'])} | {r3(b['hit'])} {'[' + r3(b['hit_ci'][0]) + ', ' + r3(b['hit_ci'][1]) + ']' if b['hit_ci'][0] is not None else ''} | {pct(b['roi'])} |")
        G.append('\n| Side-prob bin | model N | model pred → hit | market N | market pred → hit |'); G.append('|---|---:|---|---:|---|')
        for b in v['reliability']:
            m, k2 = b['model'], b['market']
            G.append(f"| {b['bin']} | {m['n']} | {r3(m['pred'])} → {r3(m['hit'])} | {k2['n']} | {r3(k2['pred'])} → {r3(k2['hit'])} |")
        G.append('')
    (OUT/'_gaps.md').write_text('\n'.join(G))
if __name__ == '__main__': main()
