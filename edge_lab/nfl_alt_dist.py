"""PREREG_NFL_ALT_DIST.md scorer: Kalshi NFL spread/total ladders vs earlier-season residual shape."""
import csv, json, math, os, re, sqlite3, statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261021


def kfee(p):
    return math.ceil(round(7 * p * (1 - p), 9)) / 100


def residuals(data, through_season):
    sp, tot = [], []
    for r in csv.DictReader(open(Path(data) / 'raw/nfl_games.csv')):
        s = int(r['season'])
        if 2015 <= s <= through_season and r['game_type'] in ('REG', 'WC', 'DIV', 'CON', 'SB') and r['result'] and r['spread_line'] and r['total'] and r['total_line']:
            sp.append(float(r['result']) - float(r['spread_line'])); tot.append(float(r['total']) - float(r['total_line']))
    return np.array(sp), np.array(tot)


class Shape:
    """P(X > x) where X = m + e, e from the empirical residuals (primary) or normal(0, sd)."""
    def __init__(self, e, kind='empirical'):
        self.e = np.sort(e); self.sd = float(np.std(e, ddof=1)); self.kind = kind

    def sf(self, x, m):
        if self.kind == 'normal':
            return 0.5 * math.erfc((x - m) / self.sd / math.sqrt(2))
        # mean(e > x - m) with right-continuity for ties
        return 1 - np.searchsorted(self.e, x - m, side='right') / len(self.e)

    def fit_location(self, pts):
        """pts: [(x, sign, mid)] where sign=+1 means P(X > x), -1 means P(X < -x)."""
        grid = np.arange(-40, 80, .05)
        best, arg = None, None
        for m in grid:
            err = 0.
            for x, sign, mid in pts:
                err += (self.p(x, sign, m) - mid) ** 2
            if best is None or err < best:
                best, arg = err, m
        return float(arg)

    def _atom(self, x, m):
        if self.kind == 'normal':
            return 0.
        lo = np.searchsorted(self.e, x - m - 1e-9, side='left'); hi = np.searchsorted(self.e, x - m + 1e-9, side='right')
        return (hi - lo) / len(self.e)

    def p(self, x, sign, m):
        # sign +1: P(X > x); sign -1: P(X < -x)
        if sign > 0:
            return float(self.sf(x, m))
        return float(1 - self.sf(-x, m) - self._atom(-x, m))


def parse_candles(rec):
    """-> {ticker: [(end_ts, bid, ask)]} from event-route or historical-market route records."""
    out = {}
    def val(c, k):
        o = c.get(k) or {}
        x = o.get('close_dollars')
        if x is not None:
            return float(x)
        x = o.get('close')
        if x is None:
            return None
        return float(x) if isinstance(x, str) else float(x) / 100  # historical tier: dollar strings
    body = rec['body']
    if rec['route'] == 'event':
        for t, cs in zip(body.get('market_tickers') or [], body.get('market_candlesticks') or []):
            out[t] = sorted((int(c['end_period_ts']), val(c, 'yes_bid'), val(c, 'yes_ask')) for c in cs)
    else:
        for t, b in body.items():
            out[t] = sorted((int(c['end_period_ts']), val(c, 'yes_bid'), val(c, 'yes_ask')) for c in (b.get('candlesticks') or []))
    return out


def quote(cs, decision):
    t = int(decision.timestamp()); best = None
    for ts, bid, ask in cs:
        if ts > t:
            break
        if ts >= t - 600:
            best = (bid, ask)
    if not best or best[0] is None or best[1] is None or not (0 < best[0] <= best[1] < 1):
        return None
    return best


ALIAS = {'JAC': 'JAX', 'LAR': 'LA', 'WSH': 'WAS'}


def load(data):
    data = Path(data)
    pm = sqlite3.connect(f'file:{data}/pm.db?mode=ro', uri=True, timeout=60)
    meta = {}
    for t, e, res, line, md in pm.execute("SELECT market_id,event_id,result,line,metadata FROM pm_markets WHERE venue='kalshi' AND (event_id LIKE 'KXNFLSPREAD-%' OR event_id LIKE 'KXNFLTOTAL-%')"):
        m = json.loads(md)
        meta[t] = dict(event=e, result=res, strike=m.get('floor_strike', line), sub=m.get('yes_sub_title', ''), strike_type=m.get('strike_type'))
    games = {}
    for r in csv.DictReader(open(data / 'raw/nfl_games.csv')):
        games[(r['gameday'], r['away_team'] + r['home_team'])] = r
    recs = []
    for f in sorted((data / 'raw/nfl_alt').glob('KXNFL*.json')):
        rec = json.loads(f.read_text()); e = f.stem
        code = e.split('-')[1]
        MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
        day = f'20{code[:2]}-{MON[code[2:5]]:02d}-{code[5:7]}'
        g = None
        for k in (code[7:], *[code[7:].replace(a, b) for a, b in ALIAS.items()]):
            g = g or games.get((day, k))
        if not g:
            continue
        recs.append((e, g, datetime.fromisoformat(rec['start_utc']), parse_candles(rec)))
    return meta, recs


def legs_for(e, g, start, candles, meta, shapes, decision_min, anchor='ladder'):
    """All priced sides at the decision for one event, with fair probs under the frozen shape."""
    kind = 'spread' if e.startswith('KXNFLSPREAD') else 'total'
    shape = shapes[kind]
    dec = start - timedelta(minutes=decision_min)
    home, away = g['home_team'], g['away_team']
    rows = []
    for t, cs in candles.items():
        md = meta.get(t)
        if not md or md['result'] not in ('yes', 'no') or md['strike'] is None or md['strike_type'] not in (None, 'greater'):
            continue
        q = quote(cs, dec)
        if not q:
            continue
        x = float(md['strike'])
        if kind == 'spread':
            team = re.sub(r'\d+$', '', t.split('-')[-1]); team = ALIAS.get(team, team)
            if team == home:
                sign = 1
            elif team == away:
                sign = -1
            else:
                continue
        else:
            sign = 1
        rows.append(dict(t=t, x=x, sign=sign, bid=q[0], ask=q[1], mid=(q[0] + q[1]) / 2, yes=md['result'] == 'yes'))
    if anchor == 'ladder':
        pts = [(r['x'], r['sign'], r['mid']) for r in rows if .15 <= r['mid'] <= .85]
        if len(pts) < 2:
            return [], None
        m = shape.fit_location(pts)
    else:
        m = float(g['spread_line'] if kind == 'spread' else g['total_line'])
    out = []
    for r in rows:
        fy = shape.p(r['x'], r['sign'], m)
        z = ((r['x'] if r['sign'] > 0 else -r['x']) - m) / shape.sd
        for side, price, fair, won in (('yes', r['ask'], fy, r['yes']), ('no', round(1 - r['bid'], 4), 1 - fy, not r['yes'])):
            if not 0 < price < 1:
                continue
            fee = kfee(price); cost = price + fee
            out.append(dict(game=g['game_id'], season=int(g['season']), kind=kind, ticker=r['t'], side=side, price=price, cost=cost, fair=fair,
                            gap=fair - cost, z=z, likelier=(fair >= .5), won=won, net=(1. if won else 0.) - cost,
                            x=r['x'], sign=r['sign'], mid=r['mid']))
    return out, m


def boot(rows):
    per = defaultdict(lambda: [0., 0.])
    for r in rows:
        per[r['game']][0] += r['net']; per[r['game']][1] += r['cost']
    g = list(per); x = np.array([per[k][0] for k in g]); c = np.array([per[k][1] for k in g])
    res = dict(n=len(rows), games=len(g), roi=float(x.sum() / c.sum()) if len(g) else None,
               hit=statistics.mean(r['won'] for r in rows) if rows else None, avg_cost=statistics.mean(r['cost'] for r in rows) if rows else None,
               avg_fair=statistics.mean(r['fair'] for r in rows) if rows else None)
    if len(g) < 30:
        res.update(p=1.0, ci=None, status='untestable (<30 games)'); return res
    rng = np.random.Generator(np.random.PCG64(SEED))
    idx = rng.integers(0, len(g), size=(9999, len(g)))
    xc = x - x.mean()  # centre game net profit to zero mean (H0: ROI <= 0)
    null = xc[idx].sum(1) / c[idx].sum(1); bs = x[idx].sum(1) / c[idx].sum(1)
    res.update(p=float((1 + (null >= res['roi']).sum()) / 10000), ci=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], status='scored')
    return res


def bh(ps, q=.10):
    m = len(ps); order = sorted(range(m), key=lambda i: ps[i]); out = [1.] * m; prev = 1.
    for rank in range(m, 0, -1):
        i = order[rank - 1]; prev = min(prev, ps[i] * m / rank); out[i] = prev
    return out


def calib(rows):
    edges = [0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1.01]; out = []
    for lo, hi in zip(edges, edges[1:]):
        rs = [r for r in rows if lo <= r['fair'] < hi]
        if rs:
            out.append(dict(fair_bucket=f'{lo:.2f}-{min(hi,1):.2f}', n=len(rs), avg_fair=statistics.mean(r['fair'] for r in rs),
                            realized=statistics.mean(r['won'] for r in rs), avg_cost=statistics.mean(r['cost'] for r in rs)))
    return out


def run(data=None, write=True):
    data = Path(data or os.environ.get('MB_DATA_DIR', ROOT / 'data'))
    meta, recs = load(data)
    shapes_by = {}
    for season in (2025, 2026):
        sp, tot = residuals(data, season - 1)
        shapes_by[season] = {k: dict(empirical=Shape(v), normal=Shape(v, 'normal')) for k, v in (('spread', sp), ('total', tot))}
    allrows = defaultdict(list); locs = []
    for variant, dec, shape_kind, anchor in (('primary', 120, 'empirical', 'ladder'), ('T-60', 60, 'empirical', 'ladder'), ('normal', 120, 'normal', 'ladder'), ('close-anchor', 120, 'empirical', 'close')):
        for e, g, start, cs in recs:
            season = int(g['season'])
            sh = {k: v[shape_kind] for k, v in shapes_by[season].items()}
            legs, m = legs_for(e, g, start, cs, meta, sh, dec, anchor)
            allrows[variant] += legs
            if variant == 'primary' and m is not None:
                locs.append(dict(event=e, m=m, close=float(g['spread_line'] if 'SPREAD' in e else g['total_line'])))
    implied = defaultdict(list)  # descriptive: normal (m, sd) fitted to each ladder's mids at T-2h
    for e, g, start, cs in recs:
        kind = 'spread' if e.startswith('KXNFLSPREAD') else 'total'
        legs, _ = legs_for(e, g, start, cs, meta, {k: v['normal'] for k, v in shapes_by[int(g['season'])].items()}, 120)
        mids = [(l['x'] if l['sign'] > 0 else -l['x'], l['sign'], l['mid']) for l in legs if l['side'] == 'yes' and .05 <= l['mid'] <= .95]
        if len(mids) >= 4:
            from scipy.special import erfc
            SD, M = np.meshgrid(np.arange(8, 20.01, .25), np.arange(-25 if kind == 'spread' else 25, 25 if kind == 'spread' else 65, .25), indexing='ij')
            err = np.zeros_like(SD)
            for y, sg, mid in mids:
                sf = 0.5 * erfc((y - M) / SD / math.sqrt(2))
                err += ((sf if sg > 0 else 1 - sf) - mid) ** 2
            i = np.unravel_index(np.argmin(err), err.shape)
            best = (float(err[i]), float(SD[i]), float(M[i]))
            implied[kind].append(best[1])
    tests = []
    prim = allrows['primary']
    for tid, kind, rule in (('NA1', 'spread', 'gap'), ('NA2', 'total', 'gap'), ('NA3', 'spread', 'tail'), ('NA4', 'total', 'tail')):
        sel = lambda r: r['kind'] == kind and ((r['gap'] >= .05 - 1e-12) if rule == 'gap' else (abs(r['z']) >= .75 and r['likelier']))
        r25 = [r for r in prim if sel(r) and r['season'] == 2025]; r26 = [r for r in prim if sel(r) and r['season'] == 2026]
        t = dict(id=tid, kind=kind, rule=rule, s2025=boot(r25), s2026=boot(r26))
        for v in ('T-60', 'normal', 'close-anchor'):
            t[v] = boot([r for r in allrows[v] if sel(r)])
        tests.append(t)
    qs = bh([t['s2025']['p'] for t in tests])
    for t, q in zip(tests, qs):
        s, h = t['s2025'], t['s2026']
        t['q'] = q
        t['survivor'] = bool(q <= .10 and (s['roi'] or -1) > 0 and s['n'] >= 200 and s['games'] >= 30 and not (h.get('ci') and h['ci'][1] < 0))
    sd = {s: {k: shapes_by[s][k]['empirical'].sd for k in ('spread', 'total')} for s in shapes_by}
    out = dict(generated=datetime.now(timezone.utc).isoformat(), events=len(recs), residual_sd=sd,
               ladder_vs_close=dict(n=len(locs), mean_abs=statistics.mean(abs(l['m'] - l['close']) for l in locs) if locs else None),
               implied_sd={k: dict(n=len(v), median=statistics.median(v), mean=statistics.mean(v)) for k, v in implied.items() if v},
               tests=tests, calibration_primary=dict(spread=calib([r for r in prim if r['kind'] == 'spread']), total=calib([r for r in prim if r['kind'] == 'total'])),
               coverage=dict(rows={k: len(v) for k, v in allrows.items()}, games={k: len({r['game'] for r in v}) for k, v in allrows.items()}))
    if write:
        (ROOT / 'research/edge_lab/results_nfl_alt_dist.json').write_text(json.dumps(out, indent=1, default=str) + '\n')
        write_md(out)
    return out


def pct(x):
    return '–' if x is None else f'{100*x:+.1f}%'


def write_md(o):
    L = ['# NFL alt-ladder distribution test: results (PREREG_NFL_ALT_DIST.md)', '', f"Generated {o['generated']} UTC. Events with candles: {o['events']}. Residual SD (fit seasons → test season): {json.dumps(o['residual_sd'])}.",
         f"Kalshi ladder-implied normal SD at T−2h (descriptive): {json.dumps(o.get('implied_sd'))}. Ladder-implied location vs nflverse close: {json.dumps(o['ladder_vs_close'])}. Coverage: {json.dumps(o['coverage'])}.", '',
         'Execution caveat: candle bid/ask closes with unverified depth.', '',
         '| Test | Rule | 2025 N | Games | Avg cost | Avg fair | Hit | ROI | 95% CI | p | q | 2026-to-date N / ROI | T−60 ROI | Normal-shape ROI | Close-anchor ROI | Survivor |', '|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---|']
    for t in o['tests']:
        s, h = t['s2025'], t['s2026']
        ci = f"[{pct(s['ci'][0])}, {pct(s['ci'][1])}]" if s.get('ci') else '–'
        f = lambda v: '–' if v is None else f'{v:.3f}'
        L.append(f"| {t['id']} {t['kind']} | {t['rule']} | {s['n']} | {s['games']} | {f(s['avg_cost'])} | {f(s['avg_fair'])} | {f(s['hit'])} | {pct(s['roi'])} | {ci} | {s['p']:.4f} | {t['q']:.3f} | {h['n']} / {pct(h['roi'])} | {pct(t['T-60']['roi'])} | {pct(t['normal']['roi'])} | {pct(t['close-anchor']['roi'])} | {'YES' if t['survivor'] else 'no'} |")
    for k in ('spread', 'total'):
        L += ['', f'## Calibration ({k}, primary: empirical shape, ladder location, T−2h, both seasons)', '', '| Fair bucket | N sides | Avg fair | Realized | Avg cost (ask+fee) |', '|---|---:|---:|---:|---:|']
        for c in o['calibration_primary'][k]:
            L.append(f"| {c['fair_bucket']} | {c['n']} | {c['avg_fair']:.3f} | {c['realized']:.3f} | {c['avg_cost']:.3f} |")
    (ROOT / 'research/edge_lab/RESULTS_NFL_ALT_DIST.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    o = run()
    print(json.dumps([dict(id=t['id'], n=t['s2025']['n'], roi=t['s2025']['roi'], p=t['s2025']['p'], q=t['q'], n26=t['s2026']['n'], roi26=t['s2026']['roi'], surv=t['survivor']) for t in o['tests']], indent=0))
