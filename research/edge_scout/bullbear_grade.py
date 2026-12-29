#!/usr/bin/env python3
"""Grade the Bull/Bear debate log against settled results (read-only on all sources).

Usage:
  python3 research/edge_scout/bullbear_grade.py [--bullbear research/edge_scout/bullbear_*.jsonl]
        [--kalshi-results research/forward_tracker/results.jsonl]
        [--dabble-ledger research/dabble_tracking/builders/*/grade_*/dabble_ledger.csv]
        [--blend-field blend_p] [--exclude-late] [--boot 2000] [--out-prefix research/edge_scout/bullbear_grade]

Frozen test (see BULLBEAR.md):
  miss ~ logit(blend_p) + bear_strength, logistic regression, game-clustered bootstrap for the
  bear_strength coefficient; plus top-tercile bear_strength miss rate vs expected from blend_p.
Writes only <out-prefix>_legs.csv and <out-prefix>_summary.json under research/edge_scout/.
"""
import argparse, csv, glob, json, math, os, sys
import numpy as np

ROOT = '/workspace/master-betting'
ES = os.path.join(ROOT, 'research/edge_scout')

def logit(p):
    p = min(max(float(p), 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))

def load_kalshi_results(path):
    res = {}
    if not os.path.exists(path):
        return res
    for line in open(path):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get('result') in ('yes', 'no') and r.get('ticker'):
            res[r['ticker']] = r['result']   # later rows overwrite earlier ones (latest settlement wins)
    return res

def load_dabble_ledger(patterns):
    rows = []
    for pat in patterns:
        for p in sorted(glob.glob(os.path.join(ROOT, pat) if not os.path.isabs(pat) else pat)):
            with open(p) as f:
                for r in csv.DictReader(f):
                    r['_file'] = os.path.relpath(p, ROOT)
                    rows.append(r)
    return rows

def norm_num(x):
    try:
        return float(x)
    except Exception:
        return None

def grade_row(r, kres, dled):
    """Return (hit: 1/0/None, graded_from)."""
    if r['source'] == 'kalshi':
        ticker = r['leg_id'].split('|')[0]
        mres = kres.get(ticker)
        if mres is None:
            return None, None
        return (1 if mres == r['side'] else 0), 'research/forward_tracker/results.jsonl'
    # dabble
    slip = r.get('slip_id'); leg_no = int(r['leg_id'].rsplit('#', 1)[1])
    for d in dled:
        if d.get('slip_id') == slip and str(d.get('leg_number')) == str(leg_no):
            res = (d.get('result') or '').lower()
            if res in ('win', 'loss'):
                return (1 if res == 'win' else 0), d['_file']
            return None, d['_file']   # push / dnp / unresolved
    # fallback: match on player/stat/line/side within slip
    for d in dled:
        if d.get('slip_id') == slip and d.get('player') == r.get('player') and \
           norm_num(d.get('line')) == norm_num(r.get('line')) and (d.get('side') or '').lower() == (r.get('side') or '').lower():
            res = (d.get('result') or '').lower()
            if res in ('win', 'loss'):
                return (1 if res == 'win' else 0), d['_file']
    return None, None

def fit_logit(X, y):
    from sklearn.linear_model import LogisticRegression
    # Newton-Raphson on the unpenalized logistic likelihood (statsmodels not installed; sklearn here is slow)
    Z = np.column_stack([np.ones(len(y)), X])
    beta = np.zeros(Z.shape[1])
    for _ in range(100):
        eta = Z @ beta
        p = 1 / (1 + np.exp(-eta))
        W = p * (1 - p) + 1e-12
        H = Z.T @ (Z * W[:, None]) + 1e-9 * np.eye(Z.shape[1])
        g = Z.T @ (y - p)
        step = np.linalg.solve(H, g)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return beta

def auc(score, y):
    pos = score[y == 1]; neg = score[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return None
    # Mann-Whitney
    allv = np.concatenate([pos, neg])
    order = allv.argsort()
    ranks = np.empty_like(order, dtype=float)
    ranks[order] = np.arange(1, len(allv) + 1)
    # tie handling
    vals, inv, cnt = np.unique(allv, return_inverse=True, return_counts=True)
    sums = np.zeros(len(vals)); np.add.at(sums, inv, ranks)
    ranks = (sums / cnt)[inv]
    rp = ranks[:len(pos)].sum()
    return float((rp - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bullbear', nargs='+', default=[os.path.join(ES, 'bullbear_*.jsonl')])
    ap.add_argument('--kalshi-results', default=os.path.join(ROOT, 'research/forward_tracker/results.jsonl'))
    ap.add_argument('--dabble-ledger', nargs='+', default=['research/dabble_tracking/builders/*/grade_*/dabble_ledger.csv'])
    ap.add_argument('--blend-field', default='blend_p')
    ap.add_argument('--exclude-late', action='store_true', help='drop legs whose scored_at_pt is not before start_time_pt')
    ap.add_argument('--boot', type=int, default=2000)
    ap.add_argument('--seed', type=int, default=20261208)
    ap.add_argument('--out-prefix', default=os.path.join(ES, 'bullbear_grade'))
    a = ap.parse_args()
    outp = os.path.abspath(a.out_prefix)
    if not outp.startswith(ES + os.sep):
        sys.exit('refusing to write outside research/edge_scout/')

    files = []
    for pat in a.bullbear:
        files += sorted(glob.glob(pat))
    legs = []
    for p in files:
        for line in open(p):
            if line.strip():
                legs.append(json.loads(line))
    kres = load_kalshi_results(a.kalshi_results)
    dled = load_dabble_ledger(a.dabble_ledger)

    out = []
    for r in legs:
        hit, src = grade_row(r, kres, dled)
        late = bool(r.get('started_before_scoring'))
        rec = dict(date=r.get('date'), source=r['source'], ticket_or_slip=r.get('ticket_id') if r['source'] == 'kalshi' else r.get('slip_id'),
                   leg_id=r['leg_id'], sport=r.get('sport'), game=r.get('game'), start_time_pt=r.get('start_time_pt'),
                   scored_at_pt=r.get('scored_at_pt'), late=late, blend_p=r.get(a.blend_field), model_p=r.get('model_p'),
                   price=r.get('price'), bear_strength=r.get('bear_strength'), hit=hit, graded_from=src)
        rec['miss'] = None if hit is None else 1 - hit
        out.append(rec)

    with open(outp + '_legs.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()) if out else ['leg_id'])
        w.writeheader()
        for r in out:
            rr = dict(r); rr['ticket_or_slip'] = json.dumps(rr['ticket_or_slip']) if isinstance(rr['ticket_or_slip'], list) else rr['ticket_or_slip']
            w.writerow(rr)

    use = [r for r in out if r['miss'] is not None and r['blend_p'] is not None and r['bear_strength'] is not None]
    if a.exclude_late:
        use = [r for r in use if not r['late']]
    summary = dict(bullbear_files=[os.path.relpath(p, ROOT) for p in files], n_logged=len(out),
                   n_graded=sum(r['miss'] is not None for r in out), n_used=len(use),
                   n_late_logged=sum(r['late'] for r in out), blend_field=a.blend_field,
                   by_source={s: dict(logged=sum(r['source'] == s for r in out), graded=sum(r['source'] == s and r['miss'] is not None for r in out)) for s in ('kalshi', 'dabble')})
    if len(use) >= 20 and 0 < sum(r['miss'] for r in use) < len(use):
        y = np.array([r['miss'] for r in use], dtype=float)
        lb = np.array([logit(r['blend_p']) for r in use])
        bs = np.array([float(r['bear_strength']) for r in use])
        games = np.array([f"{r['date']}|{r['game']}" for r in use])
        X0 = lb.reshape(-1, 1); X1 = np.column_stack([lb, bs])
        b0 = fit_logit(X0, y); b1 = fit_logit(X1, y)
        def ll(beta, X):
            z = beta[0] + X @ beta[1:]
            p = 1 / (1 + np.exp(-z)); p = np.clip(p, 1e-9, 1 - 1e-9)
            return float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))
        lr = 2 * (ll(b1, X1) - ll(b0, X0))
        # game-clustered bootstrap
        rng = np.random.default_rng(a.seed)
        ug = np.unique(games)
        idx_by_g = {g: np.where(games == g)[0] for g in ug}
        coefs = []
        for _ in range(a.boot):
            pick = rng.choice(ug, size=len(ug), replace=True)
            idx = np.concatenate([idx_by_g[g] for g in pick])
            yy = y[idx]
            if yy.min() == yy.max():
                continue
            try:
                coefs.append(fit_logit(X1[idx], yy)[2])
            except Exception:
                pass
        coefs = np.array(coefs)
        ci = [float(np.percentile(coefs, 2.5)), float(np.percentile(coefs, 97.5))] if len(coefs) else None
        # top tercile check (within-source terciles so Kalshi/Dabble scales don't mix)
        top_mask = np.zeros(len(use), dtype=bool)
        srcs = np.array([r['source'] for r in use])
        for s in np.unique(srcs):
            m = srcs == s
            cut = np.quantile(bs[m], 2 / 3)
            top_mask |= m & (bs >= cut)
        blend = np.array([float(r['blend_p']) for r in use])
        summary['logistic'] = dict(
            baseline_coef=dict(intercept=float(b0[0]), logit_blend=float(b0[1])),
            full_coef=dict(intercept=float(b1[0]), logit_blend=float(b1[1]), bear_strength=float(b1[2])),
            bear_strength_boot_ci95_game_clustered=ci, n_boot_ok=int(len(coefs)),
            lr_stat_1df=float(lr), n_games=int(len(ug)))
        summary['top_tercile'] = dict(
            n=int(top_mask.sum()), miss_rate=float(y[top_mask].mean()) if top_mask.any() else None,
            expected_miss_from_blend=float((1 - blend[top_mask]).mean()) if top_mask.any() else None,
            rest_n=int((~top_mask).sum()), rest_miss_rate=float(y[~top_mask].mean()) if (~top_mask).any() else None,
            rest_expected_miss_from_blend=float((1 - blend[~top_mask]).mean()) if (~top_mask).any() else None)
        summary['auc_miss_bear_strength'] = auc(bs, y)
    else:
        summary['note'] = 'fewer than 20 graded legs with blend_p and bear_strength (or no variation in miss): test not run'
    with open(outp + '_summary.json', 'w') as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))

if __name__ == '__main__':
    main()
