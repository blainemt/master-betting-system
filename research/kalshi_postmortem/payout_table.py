"""Hit rate vs payout under measured Kalshi costs. Math only (PREREG H6)."""
import json, math
from pathlib import Path
HERE = Path(__file__).parent
M_LEG = 1.02        # measured RFQ markup per leg (combo1 2.46^(1/43)=1.021, combo2 1.30^(1/14)=1.019)
COMBO_FEE = 0.07    # measured combo fee / cost (0.0700, 0.0699)
def single_fee(q): return 0.07 * (1 - q)          # Kalshi taker fee / cost for a single at price q
def combo(X, q, gap):
    n = math.log(X * (1 + COMBO_FEE)) / -math.log(q * M_LEG)
    if q * M_LEG >= 1: return None
    n = max(1, math.ceil(n)); return dict(legs=n, hit=(min(1, q + gap)) ** n)
def ladder(X, q, gap):
    step = 1 / (q * (1 + single_fee(q))); n = max(1, math.ceil(math.log(X) / math.log(step)))
    return dict(steps=n, hit=(min(1, q + gap)) ** n)
def single(X, gap):
    q = 1 / (X * (1 + single_fee(1 / X)))
    return dict(price=round(q, 3), hit=min(1, q + gap)) if q >= .01 else None
def run():
    rows = []
    for X in (2, 5, 10, 100, 1000):
        for gap in (0.0, 0.015):
            r = dict(payout=X, gap=gap, fair=1 / X, single=single(X, gap),
                     combo={q: combo(X, q, gap) for q in (.5, .7, .85, .95)}, ladder={q: ladder(X, q, gap) for q in (.7, .9, .97)})
            cands = [v['hit'] for v in [r['single'], *r['combo'].values(), *r['ladder'].values()] if v]
            r['best'] = max(cands); rows.append(r)
    (HERE / 'payout_table.json').write_text(json.dumps(rows, indent=1)); return rows
if __name__ == '__main__':
    for r in run():
        print(r['payout'], r['gap'], 'fair %.4f' % r['fair'], 'best %.4f' % r['best'], 'single', r['single'],
              {q: (v['legs'], round(v['hit'], 5)) for q, v in r['combo'].items() if v}, {q: (v['steps'], round(v['hit'], 5)) for q, v in r['ladder'].items()})
