"""Tail-strike calibration of the frozen kalshi_alt NB distribution (PREREG_TAIL_CAL.md)."""
import json, math, os, sqlite3, statistics
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[1]
EDGES = [-math.inf, -2.5, -1.5, -1, -.5, 0, .5, 1, 1.5, 2.5, math.inf]


def dbucket(d):
    for lo, hi in zip(EDGES, EDGES[1:]):
        if lo <= d < hi:
            return f'[{lo},{hi})'


def run(data=None):
    from odds_hist.eval import contracts, STATS, devig
    from models.lab.kalshi_alt import artifact, bucket
    data = Path(data or os.environ.get('MB_DATA_DIR', ROOT / 'data'))
    params = artifact()['parameters']
    db = sqlite3.connect(f'file:{data}/odds_hist.db?mode=ro', uri=True)
    obs = defaultdict(list)  # (lg, market, dbucket) -> [(gid, pred, y)]
    deciles = defaultdict(list)
    n_contracts = defaultdict(int)
    for sport, lg, mk in (('basketball_nba', 'nba', ['player_points', 'player_rebounds', 'player_assists', 'player_threes']), ('icehockey_nhl', 'nhl', ['player_points', 'player_shots_on_goal'])):
        _, rows, _ = contracts(db, data, sport, mk, '2025-07-01', '2026-06-30', include_quotes=True, include_pushes=True)
        for r in rows:
            cell = params.get(f"{lg}|PROP:{r['market']}|{bucket(r['line'])}")
            if not cell:
                continue
            q = r['quotes']; pin = [x for x in q if x['book'].lower() == 'pinnacle']
            p = statistics.median(devig(x['over_price'], x['under_price']) for x in (pin or q))
            if not 0 < p < 1:
                continue
            rr = cell['dispersion']; main = r['line']
            sf = lambda x, mu: float(nbinom.sf(math.floor(x), rr, rr / (rr + mu)))
            hi = max(100, main * 4)
            while sf(main, hi) < p:
                hi *= 2
            try:
                mu = brentq(lambda m: sf(main, m) - p, 1e-9, hi)
            except ValueError:
                continue
            sd = math.sqrt(mu + mu * mu / rr)
            n_contracts[(lg, r['market'])] += 1
            ks = np.arange(-60, 61)
            strikes = main + ks
            strikes = strikes[(strikes > 0) & (ks != 0)]
            preds = nbinom.sf(np.floor(strikes), rr, rr / (rr + mu))
            for L, pr in zip(strikes, preds):
                if not .02 <= pr <= .98:
                    continue
                y = 1.0 if r['actual'] > L else 0.0
                key = (lg, r['market'], dbucket((L - main) / sd))
                obs[key].append((r['gid'], float(pr), y))
                deciles[(lg, r['market'], min(int(pr * 10), 9))].append((r['gid'], float(pr), y))
    rng = np.random.default_rng(20261021)

    def summarize(items):
        gids = sorted({g for g, _, _ in items}); gi = {g: i for i, g in enumerate(gids)}
        diff = np.zeros(len(gids)); cnt = np.zeros(len(gids))
        for g, pr, y in items:
            diff[gi[g]] += y - pr; cnt[gi[g]] += 1
        est = diff.sum() / cnt.sum()
        bs = []
        for _ in range(2000):
            s = rng.integers(0, len(gids), len(gids)); bs.append(diff[s].sum() / cnt[s].sum())
        lo, hi = np.percentile(bs, [2.5, 97.5])
        return dict(n=len(items), games=len(gids), pred=statistics.mean(p for _, p, _ in items), real=statistics.mean(y for _, _, y in items),
                    diff=float(est), ci=[float(lo), float(hi)], unreliable=bool((lo > 0 or hi < 0) and abs(est) >= .02))
    table = []
    for key in sorted(obs, key=lambda k: (k[0], k[1], EDGES.index(float(k[2][1:].split(',')[0])) if k[2][1:].split(',')[0] not in ('-inf',) else -1)):
        table.append(dict(league=key[0], market=key[1], distance=key[2], **summarize(obs[key])))
    dec = [dict(league=k[0], market=k[1], decile=k[2], **summarize(v)) for k, v in sorted(deciles.items())]
    out = dict(prereg='research/edge_lab/PREREG_TAIL_CAL.md', holdout='2025-07-01..2026-06-30', contracts={f'{a}|{b}': n for (a, b), n in n_contracts.items()}, by_distance=table, by_pred_decile=dec)
    art = dict(version=1, source='edge_lab/tail_cal.py', holdout=out['holdout'], unreliable=[dict(league=t['league'], market='PROP:' + t['market'], distance=t['distance'], bias=t['diff'], ci=t['ci']) for t in table if t['unreliable']], all=[{k: t[k] for k in ('league', 'market', 'distance', 'n', 'pred', 'real', 'diff', 'ci', 'unreliable')} for t in table])
    (ROOT / 'models/lab/artifacts/kalshi_alt_tailcal.json').write_text(json.dumps(art, indent=1) + '\n')
    (ROOT / 'research/edge_lab/tail_cal.json').write_text(json.dumps(out, indent=1) + '\n')
    L = ['# Tail-strike calibration results (PREREG_TAIL_CAL.md)', '', f"Holdout {out['holdout']}; contracts {out['contracts']}.", '',
         '| League | Market | Distance (sd, signed; + = above main) | Strike-obs | Games | Mean predicted P(over) | Realized | Realized − predicted | 95% CI | Unreliable |', '|---|---|---|---:|---:|---:|---:|---:|---|---|']
    for t in table:
        L.append(f"| {t['league']} | {t['market']} | {t['distance']} | {t['n']} | {t['games']} | {t['pred']:.3f} | {t['real']:.3f} | {100*t['diff']:+.1f}pp | [{100*t['ci'][0]:+.1f}, {100*t['ci'][1]:+.1f}] | {'YES' if t['unreliable'] else ''} |")
    (ROOT / 'research/edge_lab/RESULTS_TAIL_CAL.md').write_text('\n'.join(L) + '\n')
    return out


if __name__ == '__main__':
    o = run()
    for t in o['by_distance']:
        print(t['league'], t['market'], t['distance'], t['n'], round(t['pred'], 3), round(t['real'], 3), round(100 * t['diff'], 1), [round(100 * x, 1) for x in t['ci']], 'UNRELIABLE' if t['unreliable'] else '')
