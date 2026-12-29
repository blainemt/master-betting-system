#!/usr/bin/env python3
"""Exp 263 ADDENDUM A (IDEA-323 missing parts): fresh-requote vs sat split, fee-rounding check, CBB in-sample note.
Spec exp265_SPEC_batch.md section A (hash exp265_SHA256.txt). PAPER, read-only, no network. Uses exp263_round_ask (frozen, imported, not edited).
  python3 exp263_addendumA_extract.py   (snapshots.db mode=ro, no outcomes) -> exp263A_data/prev_rows.json
  python3 exp263_addendumA.py           -> exp263_ADDENDUM_A_results.{json,md}"""
import os, sys, json, math, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp263_round_ask as R3
import exp259_batch as Bt
X = R3.X; Reg = R3.Reg
def info(S):
    dd = sorted({x['legdate'] for x in S}); return dict(date_min=dd[0] if dd else None, date_max=dd[-1] if dd else None, n_days=len(dd), n=len(S))
def joint_diff(A, Bb, label):
    """(tag contrast in A) - (tag contrast in Bb), joint game bootstrap, Exp 263 estimator."""
    Reg.n += 1
    for x in A + Bb: x['band'] = R3.bandof(x['ask'])
    games = sorted({x['game'] for x in A + Bb}); gi = {g: i for i, g in enumerate(games)}; nb = len(R3.BANDS)
    def agg(S):
        Su = np.zeros((len(games), nb, 2)); Nn = np.zeros((len(games), nb, 2))
        for x in S: Su[gi[x['game']], x['band'], int(x['tag'])] += x['e']; Nn[gi[x['game']], x['band'], int(x['tag'])] += 1
        return Su, Nn
    Sa, Na = agg(A); Sb, Nb = agg(Bb); rng = np.random.default_rng(R3.SEED); G = len(games)
    W = np.stack([np.bincount(rng.integers(0, G, G), minlength=G) for _ in range(R3.B)]).astype(float)
    pt = R3._stat_from(Sa.sum(0), Na.sum(0), True) - R3._stat_from(Sb.sum(0), Nb.sum(0), True)
    v = R3._stat_from(np.einsum('bg,gkt->bkt', W, Sa), np.einsum('bg,gkt->bkt', W, Na), True) - R3._stat_from(np.einsum('bg,gkt->bkt', W, Sb), np.einsum('bg,gkt->bkt', W, Nb), True)
    return dict(label=label, **info(A + Bb), n_a=len(A), n_b=len(Bb), diff_c=round(100 * float(pt), 2), ci_game=[round(100 * np.nanpercentile(v, 2.5), 2), round(100 * np.nanpercentile(v, 97.5), 2)])
def ceilc(v): return math.ceil(round(v * 100, 9)) / 100
def main():
    Reg.n = 0; out = dict(spec='exp265_SPEC_batch.md section A', run_at=Bt.F.now_pt())
    L, excl = R3.ladder(); out['ladder_n'] = len(L)
    lastfa = {}
    for f in ('exp239_data/neartip6h_nba.json', 'exp240_data/neartip6h_nhl.json'):
        for r in json.load(open(os.path.join(H, f)))['legs']: lastfa[r['ticker']] = r['fetched_at']
    P = json.load(open(os.path.join(H, 'exp263A_data', 'prev_rows.json'))); out['extract'] = dict(rows_scanned=P['rows_scanned'], n_tickers=P['n_tickers']); PT_ = P['t']
    c = collections.Counter(); FR, SA = [], []
    for x in L:
        p = PT_.get(x['ticker'])
        if p is None: c['no_extract_row'] += 1; continue
        if p['last_fa'] != lastfa.get(x['ticker']): c['last_row_mismatch'] += 1; continue
        if p['prev_fa'] is None: c['no_prev'] += 1; continue
        pa = p['prev_ya'] if x['side'] == 'yes' else p['prev_na']
        if pa is None: c['prev_side_missing'] += 1; continue
        x['gap'] = p['gap_min']
        if abs(float(pa) - x['ask']) > 1e-9: x['fresh'] = True; FR.append(x)
        else: x['fresh'] = False; SA.append(x)
    out['fresh_counts'] = dict(c, fresh=len(FR), sat=len(SA), median_gap_min_fresh=float(np.median([x['gap'] for x in FR])) if FR else None, median_gap_min_sat=float(np.median([x['gap'] for x in SA])) if SA else None,
                               tag_share_fresh=round(np.mean([x['tag'] for x in FR]), 4) if FR else None, tag_share_sat=round(np.mean([x['tag'] for x in SA]), 4) if SA else None)
    out['a_FRESH'] = R3.contrast(FR, 'FRESH requote: tagged-untagged adj'); out['a_SAT'] = R3.contrast(SA, 'SAT still: tagged-untagged adj')
    out['a_FRESH_minus_SAT'] = joint_diff(FR, SA, 'FRESH contrast minus SAT contrast')
    out['a_SAT_gap_le15'] = R3.contrast([x for x in SA if x['gap'] <= 15], 'SAT, prev row <=15 min old', date_ci=False)
    out['a_SAT_gap_gt15'] = R3.contrast([x for x in SA if x['gap'] > 15], 'SAT, prev row >15 min old', date_ci=False)
    # (b) fee rounding
    fee = {}
    for x in L:
        a = x['ask']; f = 0.07 * a * (1 - a); f1 = ceilc(f); f10 = ceilc(10 * f) / 10
        x['f'], x['f1'], x['f10'] = f, f1, f10
    for nm, cs in (('cent%5=0', (0,)), ('cent%5=1 (tag)', (1,)), ('cent%5=4', (4,)), ('cent%5=2,3', (2, 3)), ('untagged all', (0, 2, 3, 4))):
        S = [x for x in L if x['c5'] in cs]
        fee[nm] = dict(n=len(S), mean_fee_unrounded_c=round(100 * np.mean([x['f'] for x in S]), 3), mean_excess_C1_c=round(100 * np.mean([x['f1'] - x['f'] for x in S]), 3), mean_excess_C10_c=round(100 * np.mean([x['f10'] - x['f'] for x in S]), 3))
    Reg.n += 2
    fee['tag_minus_untagged_excess_C1_c'] = round(fee['cent%5=1 (tag)']['mean_excess_C1_c'] - fee['untagged all']['mean_excess_C1_c'], 3)
    fee['tag_minus_untagged_excess_C10_c'] = round(fee['cent%5=1 (tag)']['mean_excess_C10_c'] - fee['untagged all']['mean_excess_C10_c'], 3)
    fee['artifact_flag(>0.25c)'] = abs(fee['tag_minus_untagged_excess_C1_c']) > 0.25 or abs(fee['tag_minus_untagged_excess_C10_c']) > 0.25
    # per-cent table (descriptive)
    fee['per_cent_C1_excess_c'] = {str(k): round(100 * (ceilc(0.07 * k / 100 * (1 - k / 100)) - 0.07 * k / 100 * (1 - k / 100)), 3) for k in range(70, 98)}
    out['b_fee'] = fee
    L1 = [dict(x, e=x['y'] - x['ask'] - x['f1']) for x in L]; L10 = [dict(x, e=x['y'] - x['ask'] - x['f10']) for x in L]
    out['b_contrast_C1'] = R3.contrast(L1, 'pooled adj, fee rounded up at C=1', date_ci=False); out['b_contrast_C10'] = R3.contrast(L10, 'pooled adj, fee rounded up at C=10', date_ci=False)
    # (c) CBB tracker in-sample reproduction
    rows = [x for x in Bt.scout_rows() if x['sport'] == 'ncaab' and .70 - 1e-9 <= x['ask'] <= .97 + 1e-9]
    C = [dict(ticker=x['ticker'], side=x['side'], ask=x['ask'], y=x['y'], e=X.e_leg(x['y'], x['ask']), game=x['game'], legdate=x['legdate'], tag=int(round(100 * x['ask'])) % 5 == 1, c5=int(round(100 * x['ask'])) % 5) for x in rows]
    out['c_CBB_tracker_IN_SAMPLE'] = R3.contrast(C, 'CBB tracker near-tip IN-SAMPLE (scout window) tagged-untagged adj')
    out['c_note'] = 'Ladder has no CBB. Tracker CBB legs are the scout sample itself (Dec 2-9): in-sample only. No CBB OOS before Dec 10.'
    fr = out['a_FRESH']; out['verdict'] = 'Exp 263 KILLED stands' if not (fr.get('ci_game') and fr['ci_game'][0] > 0) else 'FRESH tagged contrast CI>0: new lead for a spec curve (not a pass)'
    out['m_cells'] = Reg.n
    json.dump(out, open(os.path.join(H, 'exp263_ADDENDUM_A_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 263 ADDENDUM A results ({out['run_at']}) cells {Reg.n}"]
    for k, v in out.items():
        if k == 'b_fee': v = {kk: vv for kk, vv in v.items() if kk != 'per_cent_C1_excess_c'}
        t.append(f"- {k}: {json.dumps(v, default=float)}")
    open(os.path.join(H, 'exp263_ADDENDUM_A_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__': main()
