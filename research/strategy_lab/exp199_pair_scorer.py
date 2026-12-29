"""Exp 199 FROZEN pair scorer (IDEA from Blindspots pass 79): Dec 4 NCAAB same-game TOTAL-YES + SPREAD-NO pairs priced as independent. Paper only, read-only, descriptive.
Frozen pairs: exp199_frozen_pairs.json (SHA pinned below; 38 ticket-pairs, 16 unique pairs, 12 games, tickets ACa AEa AIa AJa AKa ALa).
Run: python3 exp199_pair_scorer.py          (state row each run; ONE look; refuses a second look)
     python3 exp199_pair_scorer.py --selftest   (synthetic outcomes drawn from cal p, never writes the LOOK file)
Outcome sources (first that resolves a leg; a disagreement leaves the leg unresolved): (1) missed_legs_final_regrade rows (graded_complete True, n_unfinalized 0) matched on the ticket's mve ticker: y = 0 if (ticker, side) is in missed_legs_final, void if in voided_legs, else 1; (2) chalk_capture/data/settled.jsonl status finalized, result yes/no: y = 1 if result == side (read-only; chalk data is not committed).
Look gate: ALL 28 unique legs resolved AND box clock >= 2026-12-05 06:00 PT. Otherwise logs 'not settled' and exits. Voided pairs are dropped from the statistic and counted."""
import os, sys, json, ast, hashlib, datetime, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..'))
PAIRS = os.path.join(H, 'exp199_frozen_pairs.json'); PAIRS_SHA = '11746a3a3b0dd7759440b8ca81bbcc71e47711b8aca714d2f3593f6460c87770'
LOG = os.path.join(H, 'exp199_pair_scorer_log.jsonl'); LOOK = os.path.join(H, 'exp199_LOOK_pairs.json')
SEED = 20261204; B = 2000; GATE = datetime.datetime(2026, 12, 5, 6, 0, 0)
def now_pt(): return datetime.datetime.now().replace(microsecond=0)
def _lst(x):
    if isinstance(x, list): return x
    try: return ast.literal_eval(x) if isinstance(x, str) else []
    except Exception: return []
def load_frozen():
    sha = hashlib.sha256(open(PAIRS, 'rb').read()).hexdigest(); assert sha == PAIRS_SHA, 'frozen pairs file changed: %s' % sha
    return json.load(open(PAIRS))
def outcomes(F):
    """returns {(ticker, side): (y or None, source, note)}"""
    legs = {}
    for p in F['pairs']:
        for k in ('total', 'spread'): legs[(p[k]['ticker'], p[k]['side'])] = None
    mves = {t['mve'] for t in F['tickets']}; reg = collections.defaultdict(dict); chalk = {}
    for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')):
        if not l.strip(): continue
        r = json.loads(l)
        if r.get('event') == 'missed_legs_final_regrade' and r.get('ticker') in mves and str(r.get('graded_complete')) == 'True' and str(r.get('n_unfinalized')) in ('0', '0.0'):
            miss = {(m['ticker'], str(m['side']).lower()) for m in _lst(r.get('missed_legs_final'))}; void = {(m['ticker'], str(m['side']).lower()) for m in _lst(r.get('voided_legs'))}
            for k in legs: reg[k][r['ticker']] = 'void' if k in void else (0 if k in miss else 1)
    cp = os.path.join(H, 'chalk_capture', 'data', 'settled.jsonl')
    if os.path.exists(cp):
        for l in open(cp):
            if not l.strip(): continue
            r = json.loads(l)
            if r.get('status') == 'finalized': chalk[r['ticker']] = r.get('result')
    out = {}
    for k in legs:
        cands = []
        if k in reg:
            vals = set(reg[k].values()); cands.append(('regrade', 'void' if vals == {'void'} else (None if len(vals) > 1 else list(vals)[0])))
        if k[0] in chalk:
            res = chalk[k[0]]; cands.append(('chalk', (1 if res == k[1] else 0) if res in ('yes', 'no') else 'void'))
        ys = {c[1] for c in cands if c[1] is not None}
        if not cands or not ys: out[k] = (None, 'none', 'unsettled')
        elif len(ys) > 1: out[k] = (None, '+'.join(c[0] for c in cands), 'CONFLICT between sources')
        else: out[k] = (list(ys)[0], cands[0][0], 'ok')
    return out
def phi_boot(rows, games, ycols, pcols=None, rng=None):
    """pearson corr of (yT, yS) or of residuals; bootstrap by game."""
    def corr(idx):
        a = np.array([rows[i][ycols[0]] - (rows[i][pcols[0]] if pcols else 0) for i in idx], float); b = np.array([rows[i][ycols[1]] - (rows[i][pcols[1]] if pcols else 0) for i in idx], float)
        if len(a) < 3 or a.std() == 0 or b.std() == 0: return float('nan')
        return float(np.corrcoef(a, b)[0, 1])
    pt = corr(range(len(rows))); G = sorted(set(games)); gi = {g: [i for i, x in enumerate(games) if x == g] for g in G}; bs = []
    for _ in range(B):
        pick = rng.integers(0, len(G), len(G)); idx = [i for j in pick for i in gi[G[j]]]; bs.append(corr(idx))
    bs = np.array(bs); ok = bs[~np.isnan(bs)]
    return dict(point=None if pt != pt else round(pt, 4), CI95=[round(float(np.percentile(ok, 2.5)), 4), round(float(np.percentile(ok, 97.5)), 4)] if len(ok) >= 200 else None, boot_defined_frac=round(float(len(ok) / B), 3))
def stat(rows, label):
    """rows: dicts with game, yT, yS, calT, calS, askT, askS. Statistic = joint hit rate vs mean product of leg p (cal and ask), game-clustered bootstrap."""
    if not rows: return dict(label=label, note='no scorable pairs')
    games = [r['game'] for r in rows]; G = sorted(set(games)); n = len(rows)
    J = np.array([r['yT'] * r['yS'] for r in rows], float); Pc = np.array([r['calT'] * r['calS'] for r in rows]); Pa = np.array([r['askT'] * r['askS'] for r in rows])
    gi = {g: [i for i, x in enumerate(games) if x == g] for g in G}; rng = np.random.default_rng(SEED); picks = [rng.integers(0, len(G), len(G)) for _ in range(B)]
    def agg(idx, P): return (J[idx].sum() - P[idx].sum()) / len(idx)
    def ratio(idx, P): return J[idx].sum() / P[idx].sum() if P[idx].sum() > 0 else float('nan')
    allidx = list(range(n)); o = dict(label=label, n_pairs=n, n_games=len(G), n_days=1, date_min='2026-12-04', date_max='2026-12-04', joint_hits=int(J.sum()), joint_hit_rate=round(float(J.mean()), 4))
    for nm, P in (('cal', Pc), ('ask', Pa)):
        pt = agg(allidx, P); bs = np.array([agg([i for j in pk for i in gi[G[j]]], P) for pk in picks]) * 100; rt = ratio(allidx, P); br = np.array([ratio([i for j in pk for i in gi[G[j]]], P) for pk in picks]); br = br[~np.isnan(br)]
        lo, hi = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
        o['vs_' + nm] = dict(mean_product_p=round(float(P.mean()), 4), gap_pp=round(pt * 100, 2), CI95_pp=[round(lo, 2), round(hi, 2)], joint_over_product=round(float(rt), 4) if rt == rt else None, ratio_CI95=[round(float(np.percentile(br, 2.5)), 3), round(float(np.percentile(br, 97.5)), 3)] if len(br) else None, joint_below_product=bool(pt < 0))
    # marginals (to separate dependence from marginal miscalibration)
    o['marginals'] = dict(total_yes_hit=round(float(np.mean([r['yT'] for r in rows])), 4), total_yes_mean_cal=round(float(np.mean([r['calT'] for r in rows])), 4), spread_no_hit=round(float(np.mean([r['yS'] for r in rows])), 4), spread_no_mean_cal=round(float(np.mean([r['calS'] for r in rows])), 4))
    rng2 = np.random.default_rng(SEED + 1); o['phi_outcomes'] = phi_boot(rows, games, ('yT', 'yS'), None, rng2)
    rng3 = np.random.default_rng(SEED + 2); o['residual_corr_cal'] = phi_boot(rows, games, ('yT', 'yS'), ('calT', 'calS'), rng3)
    wk = min(o['vs_cal']['CI95_pp'][1] - o['vs_cal']['CI95_pp'][0], 999)
    o['flags'] = 'TOO SHORT (1 day, n_days<14); descriptive only' + ('; TOO THIN (CI>12pp or n_pairs<30)' if wk > 12 or n < 30 else '')
    return o
def score(F, oc):
    ups = collections.OrderedDict(); trows = []; dropped = 0
    for p in F['pairs']:
        yT = oc[(p['total']['ticker'], 'yes')][0]; yS = oc[(p['spread']['ticker'], 'no')][0]
        if yT == 'void' or yS == 'void': dropped += 1; continue
        trows.append(dict(game=p['event'], yT=yT, yS=yS, calT=p['total']['cal'], calS=p['spread']['cal'], askT=p['total']['ask'], askS=p['spread']['ask'], tag=p['tag']))
        u = ups.setdefault((p['total']['ticker'], p['spread']['ticker']), dict(game=p['event'], yT=yT, yS=yS, c=[], a=[])); u['c'].append((p['total']['cal'], p['spread']['cal'])); u['a'].append((p['total']['ask'], p['spread']['ask']))
    urows = [dict(game=u['game'], yT=u['yT'], yS=u['yS'], calT=float(np.mean([c[0] for c in u['c']])), calS=float(np.mean([c[1] for c in u['c']])), askT=float(np.mean([a[0] for a in u['a']])), askS=float(np.mean([a[1] for a in u['a']]))) for u in ups.values()]
    return dict(PRIMARY_unique_pairs=stat(urows, 'unique (total, spread) pairs, leg p averaged across the tickets that carry them'), SECONDARY_ticket_pairs=stat(trows, 'all ticket-pair rows (38 before voids; a pair on 4 tickets counts 4x, so this is NOT independent)'), voided_ticket_pairs_dropped=dropped)
def main(selftest=False):
    F = load_frozen(); oc = outcomes(F); t = now_pt()
    if selftest:
        rng = np.random.default_rng(7); cal = {}
        for p in F['pairs']:
            for k in ('total', 'spread'): cal[(p[k]['ticker'], p[k]['side'])] = p[k]['cal']
        oc = {k: (int(rng.random() < cal[k]), 'synthetic', 'ok') for k in cal}
    res = sum(1 for v in oc.values() if v[0] is not None); nlegs = len(oc); nvoid = sum(1 for v in oc.values() if v[0] == 'void'); conf = [k for k, v in oc.items() if 'CONFLICT' in v[2]]
    st = dict(asof=t.strftime('%Y-%m-%d %H:%M:%S PT'), n_ticket_pairs=F['n_ticket_pairs'], n_unique_pairs=F['n_unique_pairs'], n_games=F['n_games'], unique_legs=nlegs, legs_resolved=res, legs_void=nvoid, conflicts=len(conf), gate_time=GATE.strftime('%Y-%m-%d %H:%M PT'), selftest=selftest)
    if os.path.exists(LOOK) and not selftest:
        st['status'] = 'LOOK ALREADY TAKEN - refusing a second look'; open(LOG, 'a').write(json.dumps(st) + '\n'); print(json.dumps(st)); return
    settled = (res == nlegs) and (t >= GATE or selftest)
    if not settled:
        st['status'] = 'not settled: ' + ('legs unresolved (%d of %d resolved)' % (res, nlegs) if res < nlegs else 'all legs resolved but before the Dec 5 06:00 PT gate')
        if not selftest: open(LOG, 'a').write(json.dumps(st) + '\n')
        print(json.dumps(st)); return
    out = dict(st, status='LOOK TAKEN' if not selftest else 'SELFTEST (synthetic outcomes, not a result)', frozen_pairs_sha256=PAIRS_SHA, result=score(F, oc), sources={k[0] + '|' + k[1]: v[1] for k, v in oc.items()})
    if not selftest:
        json.dump(out, open(LOOK, 'w'), indent=1); open(LOG, 'a').write(json.dumps(dict(st, status='LOOK TAKEN')) + '\n')
    print(json.dumps(out, indent=1)[:6000])
if __name__ == '__main__': main('--selftest' in sys.argv)
