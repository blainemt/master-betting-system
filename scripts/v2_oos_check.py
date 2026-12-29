"""Out-of-sample re-check of the promoted calibration version against real lines.

Rows: graded pregame pick_log legs with a real-book no-vig fair_prob AND a model_prob, shown strictly
after the newest version's eval window ended (never seen by the fit or the promotion decision).
One row per (show date, leg_key). Compares log loss of each registry version and market-only (w=0),
with a game-clustered bootstrap CI for (current - previous). Run: python3 scripts/v2_oos_check.py
"""
import json, math, random, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from models.iterate import predict

def ll(p, y): p = min(1 - 1e-9, max(1e-9, p)); return -(y * math.log(p) + (1 - y) * math.log(1 - p))

def main():
    reg = json.loads((ROOT / 'data/iteration/registry.json').read_text())
    cur = next(v for v in reg['versions'] if v['version'] == reg['current']); prev = reg['versions'][-2] if len(reg['versions']) > 1 else cur
    after = cur['fit_window']['eval_end'] if cur.get('fit_window') else '2000'
    c = sqlite3.connect(f"file:{ROOT/'data/master.db'}?mode=ro", uri=True, timeout=60); c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute("""SELECT p.* FROM pick_log p JOIN events e USING(event_id) WHERE p.result IN ('win','loss')
        AND p.shown_at<e.start_utc AND p.shown_at>? AND p.fair_prob IS NOT NULL AND p.model_prob IS NOT NULL
        AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' ORDER BY p.shown_at,p.id""", (after,))]
    uniq = {}
    for r in rows: uniq.setdefault((r['shown_at'][:10], r['leg_key']), r)
    rows = list(uniq.values())
    for r in rows:
        shrink = next((float(f.split('=', 1)[1]) for f in json.loads(r['flags'] or '[]') if f.startswith('calibration_shrink=')), .85)
        r['raw_fair'] = .5 + (r['fair_prob'] - .5) / shrink
        r['y'] = int(r['result'] == 'win')
    out = dict(after=after, n=len(rows), events=len({r['event_id'] for r in rows}), current=cur['version'], previous=prev['version'], by_kind={})
    for kind in ('prop', 'game', 'all'):
        sub = [r for r in rows if kind == 'all' or ('prop' if r['player'] else 'game') == kind]
        if not sub: continue
        def losses(params): return [ll(predict(r, params['prop' if r['player'] else 'game']) if params else r['raw_fair'], r['y']) for r in sub]
        lc, lp = losses(cur['params']), losses(prev['params'])
        lm = losses({k: dict(v, w=0) for k, v in cur['params'].items()})
        lraw = losses(None)
        ev = {}
        for i, r in enumerate(sub): ev.setdefault(r['event_id'], []).append(i)
        keys = list(ev); rnd = random.Random(20261028); diffs = []
        for _ in range(2000):
            idx = [i for k in (rnd.choice(keys) for _ in keys) for i in ev[k]]
            diffs.append(sum(lc[i] - lp[i] for i in idx) / len(idx))
        diffs.sort()
        m = lambda xs: sum(xs) / len(xs)
        out['by_kind'][kind] = dict(n=len(sub), events=len(keys), hit_rate=m([r['y'] for r in sub]), ll_current=m(lc), ll_previous=m(lp), ll_market_only_shrunk=m(lm), ll_raw_market=m(lraw),
                                    diff_current_minus_previous=m(lc) - m(lp), diff_ci95=[diffs[50], diffs[1949]])
    (ROOT / 'data/iteration/v2_oos_check.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))

if __name__ == '__main__': main()
