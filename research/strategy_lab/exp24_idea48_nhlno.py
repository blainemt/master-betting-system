#!/usr/bin/env python3
"""Strategy Lab Exp 24 (Cycle 16, 2026-11-29 ~6:20 PM PST). PAPER / RESEARCH ONLY. Read-only. No network, no orders.
(Named exp24 because exp23_* and a "Cycle 15" log entry already exist from the 16:24-16:31 run.)

PART A - IDEA-48 ledger audit (Ideas Bot run 12 claim: settled 100x+ n=36, $118.58 staked, -$94.51, 0 wins;
under 100x n=17, $31.04, -$6.38, 5 wins; 16 of 69 settlement rows lack stake/pnl).
  Recompute from data/real_kalshi_combos.jsonl: settlement rows deduped by ticker; stake/pnl taken from the
  settlement row, else from the matching placement row (by ticker / market_ticker); multiplier = max_payout/stake
  (all-in). Then: expected wins and P(0 wins) if each ticket were priced FAIR (p = 1/mult), and under a hypothetical
  true edge k (p = k/mult). Descriptive; no verdict except "IDEA-48 counts verified / not verified".

PART B - Exp 22 lead "NHL main NO" (= NHL PROP:player_points 'Less' side, i.e. player gets 0 points), full history.
  Rows: same loader rules as Exp 22 (latest leg_grades per night, grade in win/loss, .02<=ask<=.98, dedup ticker+side).
  Stat: NO own excess x = y - a - 0.07a(1-a), points. TRAIN nights 11-06..11-22, TEST 11-23..11-28.
  Game- and night-clustered percentile bootstrap, 4000 reps, seed 24.
  PRE-WRITTEN READ (before running): the Exp 22 lead is a D (NO minus YES) result; it only matters for bet
  construction if the NO side's OWN excess is > 0. If TRAIN NO own excess <= 0 the lead is test-window-only (strike 1).
  If TEST NO own excess game-CI covers 0 the lead is not even in-sample significant on the actionable metric (strike 2).

PART C - forward prereg (frozen in PREREG_NHL_PTS_NO_FORWARD_2026-11-29.md, written before any Nov 30+ grade exists).
"""
import json, gzip, glob, os, random, collections
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/exp24_idea48_nhlno_results.json')
REPS = 4000

# ---------------- PART A ----------------
def part_a(upto=None):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))][:upto]
    plc, sets, closes = [], [], []
    for r in rows:
        ev = r.get('event')
        (sets if ev == 'settlement' else closes if ev == 'close' else plc).append(r)
    by_tk = {}
    for p in plc:
        tk = p.get('market_ticker') or p.get('ticker')
        if tk: by_tk.setdefault(tk, []).append(p)
    close_pnl = collections.defaultdict(float)
    for c in closes: close_pnl[c.get('ticker')] += float(c.get('pnl') or 0)
    seen, dups, out = set(), [], []
    for s in sets:
        tk = s.get('ticker') or s.get('market_ticker') or s.get('ref_id')
        if tk in seen: dups.append(tk); continue
        seen.add(tk)
        stake, pnl, mp = s.get('stake'), s.get('pnl'), s.get('max_payout')
        src = 'settlement'
        ps = by_tk.get(tk, [])
        if ps:
            p = ps[-1]
            if stake is None: stake = p.get('stake') or p.get('stake_allin') or p.get('total_cost'); src = 'placement'
            if mp is None: mp = p.get('max_payout') or p.get('payout_if_win') or p.get('contracts')
        won = s.get('won')
        if won is None: won = (s.get('result') == s.get('side', 'yes'))
        if pnl is None and stake is not None and mp is not None:
            pnl = (float(mp) - float(stake)) if won else -float(stake); src += '+pnl_derived'
        mult = float(mp) / float(stake) if (stake and mp) else None
        cashed = tk in close_pnl
        if cashed: pnl = float(pnl or 0) + close_pnl[tk]   # settlement row carries 0 after a cash-out
        out.append(dict(ticker=tk, stake=stake, pnl=pnl, cashed_out=cashed, single_leg=not str(tk).startswith('KXMVE'), mp=mp, mult=mult, won=bool(won), src=src,
                        has_own_stake_pnl=(s.get('stake') is not None and s.get('pnl') is not None),
                        n_placements=len(ps)))
    res = dict(n_rows=len(rows), n_placements=len(plc), n_settlement_rows=len(sets), n_close_rows=len(closes),
               dup_settlement_tickers=dups, n_unique_settled=len(out),
               n_settled_missing_own_stake_or_pnl=sum(not o['has_own_stake_pnl'] for o in out),
               n_settled_unlinked_and_missing=sum(o['stake'] is None for o in out),
               multi_placement_tickers=[o['ticker'] for o in out if o['n_placements'] > 1])
    def summ(g):
        st = [float(o['stake']) for o in g if o['stake'] is not None]
        pn = [float(o['pnl']) for o in g if o['pnl'] is not None]
        ms = [o['mult'] for o in g if o['mult']]
        ew = sum(1 / m for m in ms)
        p0 = float(np.prod([1 - 1 / m for m in ms])) if ms else None
        d = dict(n=len(g), wins=sum(o['won'] for o in g), n_cashed_out=sum(o['cashed_out'] for o in g),
                 cashout_pnl=round(sum(float(o['pnl']) for o in g if o['cashed_out']), 4), n_single_leg=sum(o['single_leg'] for o in g), stake=round(sum(st), 4), pnl=round(sum(pn), 4),
                 n_with_mult=len(ms), median_mult=round(float(np.median(ms)), 1) if ms else None,
                 exp_wins_fair=round(ew, 4), p_zero_wins_fair=round(p0, 4) if p0 is not None else None)
        for k in (2, 3, 5):
            d[f'p_zero_wins_if_true_edge_{k}x'] = (round(float(np.prod([1 - k / m for m in ms])), 4) if ms and min(ms) > k else None)
        return d
    hi = [o for o in out if o['mult'] and o['mult'] >= 100]
    lo = [o for o in out if o['mult'] and o['mult'] < 100]
    nm = [o for o in out if not o['mult']]
    res['ge100x'] = summ(hi); res['lt100x'] = summ(lo); res['no_mult'] = summ(nm)
    res['no_mult_tickers'] = [o['ticker'] for o in nm]
    res['all'] = summ(out)
    # power: how many fair-priced 300x tickets until P(0 wins | edge 2x) < 5%
    res['n_300x_tickets_for_p0_lt_5pct_if_edge_2x'] = int(np.ceil(np.log(0.05) / np.log(1 - 2 / 300)))
    res['n_300x_tickets_for_p0_lt_5pct_if_fair'] = int(np.ceil(np.log(0.05) / np.log(1 - 1 / 300)))
    return res

# ---------------- PART B ----------------
def fee(a): return 0.07 * a * (1 - a)
def load(lo_night='2026-11-06', hi_night='2026-11-28'):
    rows = []
    for dd in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*'))):
        night = os.path.basename(dd)
        if not (lo_night <= night <= hi_night): continue
        fs = sorted(glob.glob(dd + '/leg_grades_*.json.gz'))
        if not fs: continue
        seen = set()
        for l in json.load(gzip.open(fs[-1])):
            if l.get('grade') not in ('win', 'loss') or l.get('ask') is None: continue
            a = float(l['ask'])
            if not (0.02 <= a <= 0.98): continue
            k = (l['ticker'], l.get('side'))
            if k in seen: continue
            seen.add(k)
            if not (l.get('league') == 'nhl' and l.get('market_type') == 'main'): continue
            parts = l['ticker'].split('-')
            rows.append(dict(night=night, side=l.get('side'), market=l.get('market'), game=parts[1] if len(parts) > 1 else l['ticker'],
                             a=a, y=int(l['grade'] == 'win'), mp=l.get('model_p')))
    return rows
def xs(r): return r['y'] - r['a'] - fee(r['a'])
def mean_x(rs): return 100 * float(np.mean([xs(r) for r in rs])) if rs else None
def boot(rs, key, seed=24):
    cl = collections.defaultdict(list)
    for r in rs: cl[r[key]].append(xs(r))
    ks = list(cl); S = np.array([sum(cl[k]) for k in ks]); N = np.array([len(cl[k]) for k in ks])
    rng = np.random.default_rng(seed); v = []
    for _ in range(REPS):
        i = rng.integers(0, len(ks), len(ks)); v.append(100 * S[i].sum() / N[i].sum())
    return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
def block(rs):
    if not rs: return None
    return dict(n=len(rs), n_games=len({r['game'] for r in rs}), n_nights=len({r['night'] for r in rs}),
                mean_ask=round(float(np.mean([r['a'] for r in rs])), 4), hit=round(float(np.mean([r['y'] for r in rs])), 4),
                x_pts=round(mean_x(rs), 3), ci_game=boot(rs, 'game'), ci_night=boot(rs, 'night'))
def part_b():
    rows = load()
    res = dict(markets=dict(collections.Counter(r['market'] for r in rows)))
    for w, (a, b) in dict(train=('2026-11-06', '2026-11-22'), test=('2026-11-23', '2026-11-28'), all=('2026-11-06', '2026-11-28')).items():
        rw = [r for r in rows if a <= r['night'] <= b]
        res[w] = dict(NO=block([r for r in rw if r['side'] == 'no']), YES=block([r for r in rw if r['side'] == 'yes']))
    no = [r for r in rows if r['side'] == 'no']
    res['NO_by_night'] = {n: dict(n=len(g), x_pts=round(mean_x(g), 2)) for n, g in sorted(
        ((n, [r for r in no if r['night'] == n]) for n in sorted({r['night'] for r in no})))}
    res['NO_by_ask_bucket_all'] = {}
    for lo, hi in [(.02, .30), (.30, .50), (.50, .70), (.70, .981)]:
        g = [r for r in no if lo <= r['a'] < hi]
        if g: res['NO_by_ask_bucket_all'][f'{lo:.2f}-{hi:.2f}'] = dict(n=len(g), x_pts=round(mean_x(g), 2), ci_game=boot(g, 'game'))
    # model-agreement subset (descriptive): NO where model_p(NO) > ask
    g = [r for r in no if r['mp'] is not None and float(r['mp']) > r['a']]
    res['NO_model_gt_ask_all'] = block(g)
    return res

if __name__ == '__main__':
    out = dict(part_a=part_a(), part_a_through_row178=part_a(178), part_b=part_b())
    json.dump(out, open(OUT, 'w'), indent=1)
    print(json.dumps(out, indent=1))
