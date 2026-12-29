#!/usr/bin/env python3
"""Exp 264 (IDEA-322): frozen Exp 262 model on Oct21-Dec1 snapshots ladder. Spec exp264_SPEC_frozen_on_ladder.md (hash exp264_SHA256.txt). PAPER, read-only, no network.
  python3 exp264_frozen_on_ladder.py -> exp264_frozen_on_ladder_results.{json,md}"""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp259_batch as Bt
import exp239_nba_threes_tails as A9
X, F, M = Bt.X, Bt.F, Bt.M; PT = A9.PT
SER = {'KXNBAPTS': ('nba', 'player_points'), 'KXNBAREB': ('nba', 'player_rebounds'), 'KXNBA3PT': ('nba', 'player_threes'), 'KXNBAAST': ('nba', 'player_assists'), 'KXNHLPTS': ('nhl', 'player_points')}
P = json.load(open(os.path.join(H, 'exp262_forward', 'frozen_model.json'))); W = np.array(P['weights']); TOP = P['top_markets']
cov = collections.OrderedDict()
def load(lead_cap=3.0):
    res, scal = A9.load_results(); out = []; c = collections.Counter()
    for f in ('exp239_data/neartip6h_nba.json', 'exp240_data/neartip6h_nhl.json'):
        for r in json.load(open(os.path.join(H, f)))['legs']:
            c['tickers_total'] += 1
            if not (0 < r['lead_h'] <= lead_cap): c['tickers_lead_out'] += 1; continue
            c['tickers_lead_ok'] += 1
            sp, mk = SER[r['series']]
            for side, b, a in (('yes', r['yes_bid'], r['yes_ask']), ('no', r['no_bid'], r['no_ask'])):
                if a is None or b is None: c['side_missing_quote'] += 1; continue
                a, b = float(a), float(b)
                if not (0 < b < a < 1): c['side_bad_quote'] += 1; continue
                mid = (a + b) / 2
                if not (0.03 < mid < 0.97): c['mid_out_003_097'] += 1; continue
                rr = res.get(r['ticker'])
                if rr not in ('yes', 'no'): c['unsettled_or_scalar'] += 1; continue
                c['legs_scored_universe'] += 1
                ld = datetime.datetime.fromtimestamp(A9.T(r['start_utc']), PT).strftime('%Y-%m-%d')
                out.append(dict(lead=r['lead_h'], ask=a, bid=b, y=1.0 if rr == side else 0.0, day=ld, sport=sp, side=side, mkt=mk, game=M.gk(r['ticker']), ticker=r['ticker'], legdate=ld))
    return out, dict(c)
def split(rows, w=W, floor=P['floor'], hi=P['cut_hi'], lo=P['cut_lo']):
    Xm, off, mid, _ = Bt.feats(rows, TOP); q = Bt.pr(w, Xm, off) - mid; s = mid >= floor
    return [rows[i] for i in np.where(s & (q >= hi))[0]], [rows[i] for i in np.where(s & (q <= lo))[0]], q, mid, Xm
def ee(S): return float(np.mean([X.e_leg(x['y'], x['ask']) for x in S])) * 100 if S else None
def comp(S, key):
    c = collections.Counter(key(x) for x in S); return {str(k): dict(n=v, share=round(v / len(S), 3), e_c=round(ee([x for x in S if key(x) == k]), 2)) for k, v in sorted(c.items(), key=lambda kv: -kv[1])} if S else {}
def main():
    Bt.Reg.n = 0; rows, c = load(3.0); out = dict(spec='exp264_SPEC_frozen_on_ladder.md', run_at=F.now_pt(), coverage_counts=c)
    T, Bo, q, mid, Xm = split(rows)
    names = ['logit(mid)', 'yes', 'wide>=2.5c', 'sport_nba', 'sport_nhl', 'fav(mid>=.5)', 'yes*fav'] + ['mkt_' + m for m in TOP[1:]]
    out['coverage_features'] = {n: dict(nonzero=int((Xm[:, i] != 0).sum()), of=len(rows), weight=round(float(W[i + 1]), 4), status=('absent in ladder (always 0)' if (Xm[:, i] != 0).sum() == 0 else 'mapped')) for i, n in enumerate(names)}
    out['coverage_features']['reference classes (not in ladder)'] = 'sport ncaab, market total/moneyline: none in ladder; spread dummy always 0'
    sm = mid >= P['floor']; out['coverage_counts'].update(legs_mid_ge_75=int(sm.sum()), top=len(T), bottom=len(Bo), middle=int(sm.sum()) - len(T) - len(Bo), q_quantiles_mid_ge_75=[round(float(v), 5) for v in np.percentile(q[sm], [5, 25, 50, 75, 95])])
    out['primary'] = dict(top=Bt.cell(T, 'TOP e'), bottom=Bt.cell(Bo, 'BOTTOM e'), diff=Bt.diff(T, Bo, 'TOP-BOTTOM e'))
    d = out['primary']['diff']; out['verdict'] = 'PASS' if d['CI95_game'][0] > 0 else ('KILL' if d['diff_c'] <= 0 else 'INCONCLUSIVE')
    out['composition'] = {arm: dict(by_sport=comp(S, lambda x: x['sport']), by_market=comp(S, lambda x: x['sport'] + ':' + x['mkt']), by_side=comp(S, lambda x: x['side']), by_sidemkt=comp(S, lambda x: x['side'] + ':' + x['sport'] + ':' + x['mkt'])) for arm, S in (('TOP', T), ('BOTTOM', Bo))}
    wd = {}
    for nm, kf in (('sport', lambda x: x['sport']), ('market', lambda x: x['sport'] + ':' + x['mkt']), ('side', lambda x: x['side'])):
        for k in sorted({kf(x) for x in T} & {kf(x) for x in Bo}):
            A = [x for x in T if kf(x) == k]; B = [x for x in Bo if kf(x) == k]
            if len(A) >= 30 and len(B) >= 30: wd[f'{nm}={k}'] = Bt.diff(A, B, f'TOP-BOTTOM within {nm}={k}')
            else: wd[f'{nm}={k}'] = dict(n_a=len(A), n_b=len(B), note='<30 in an arm, not scored')
    out['within'] = wd
    # ask-band matched
    bands = [(.75, .80), (.80, .85), (.85, .90), (.90, .97001)]; bs = 0; bw = 0; ad = {}
    def bi(a):
        for i, (lo, hi) in enumerate(bands):
            if lo - 1e-9 <= a < hi: return i
    Tb = collections.defaultdict(list); Bb = collections.defaultdict(list)
    for x in T: Tb[bi(x['ask'])].append(x)
    for x in Bo: Bb[bi(x['ask'])].append(x)
    ks = [k for k in Tb if k is not None and len(Tb[k]) >= 10 and len(Bb.get(k, [])) >= 10]
    out['ask_band_counts'] = {str(k): dict(n_top=len(Tb[k]), n_bottom=len(Bb.get(k, []))) for k in sorted(k for k in Tb if k is not None)}
    # matched: reweight bottom to top's band mix by resampling in bootstrap -> use stratified difference with game bootstrap
    rows_m = [x for k in ks for x in Tb[k]] + [x for k in ks for x in Bb[k]]
    arm = {id(x): 1 for k in ks for x in Tb[k]}; bandk = {id(x): k for k in ks for x in Tb[k] + Bb[k]}
    games = sorted({x['game'] for x in rows_m}); gi = {g: i for i, g in enumerate(games)}; nb = len(bands)
    Su = np.zeros((len(games), nb, 2)); Nn = np.zeros((len(games), nb, 2))
    for k in ks:
        for x in Tb[k]: Su[gi[x['game']], k, 1] += X.e_leg(x['y'], x['ask']); Nn[gi[x['game']], k, 1] += 1
        for x in Bb[k]: Su[gi[x['game']], k, 0] += X.e_leg(x['y'], x['ask']); Nn[gi[x['game']], k, 0] += 1
    def st(Su_, Nn_):
        with np.errstate(invalid='ignore', divide='ignore'):
            mt = Su_[..., 1].sum(0) / Nn_[..., 1].sum(0); mb = Su_[..., 0].sum(0) / Nn_[..., 0].sum(0); w_ = Nn_[..., 1].sum(0); ok = (Nn_[..., 1].sum(0) > 0) & (Nn_[..., 0].sum(0) > 0)
            return float(((w_ * (mt - mb))[ok]).sum() / w_[ok].sum())
    rng = np.random.default_rng(20261209); bs_ = []
    for _ in range(2000):
        ix = rng.integers(0, len(games), len(games)); bs_.append(st(Su[ix], Nn[ix]))
    Bt.Reg.n += 1
    out['ask_band_matched_diff'] = dict(bands_used=[str(k) for k in ks], diff_c=X.pp(st(Su, Nn)), CI95_game=[X.pp(np.nanpercentile(bs_, 2.5)), X.pp(np.nanpercentile(bs_, 97.5))], n_top=sum(len(Tb[k]) for k in ks), n_bottom=sum(len(Bb[k]) for k in ks))
    out['halves'] = {nm: Bt.diff([x for x in T if f(x)], [x for x in Bo if f(x)], f'TOP-BOTTOM {nm}') for nm, f in (('H1 <=Nov10', lambda x: x['legdate'] <= '2026-11-10'), ('H2 >Nov10', lambda x: x['legdate'] > '2026-11-10'), ('Nov28-29 only', lambda x: x['legdate'] in ('2026-11-28', '2026-11-29')), ('ex Nov28-29', lambda x: x['legdate'] not in ('2026-11-28', '2026-11-29')))}
    # Exp 255 overlap
    npno = [rows[i] for i in range(len(rows)) if sm[i] and rows[i]['sport'] == 'nba' and rows[i]['side'] == 'no']
    tn = [x for x in T if x['sport'] == 'nba' and x['side'] == 'no']; bn = [x for x in Bo if x['sport'] == 'nba' and x['side'] == 'no']
    out['exp255_overlap'] = dict(all_nba_prop_NO_mid75=Bt.cell(npno, 'all NBA prop NO mid>=.75 e'), top_nba_NO=Bt.cell(tn, 'TOP NBA prop NO e'), bottom_nba_NO=Bt.cell(bn, 'BOTTOM NBA prop NO e'),
                                 top_nba_NO_share_of_top=round(len(tn) / max(1, len(T)), 3), top_minus_rest_of_nba_NO=Bt.diff(tn, [x for x in npno if x not in tn], 'TOP NBA NO minus other NBA NO mid>=.75'))
    # lead cap sensitivity
    sens = {}
    for lc in (1.0, 2.0, 6.0):
        r2, _c = load(lc); T2, B2, *_ = split(r2); sens[f'lead<={lc}h'] = dict(diff=Bt.diff(T2, B2, f'TOP-BOTTOM lead<={lc}h'), n_top=len(T2), n_bottom=len(B2))
    out['lead_cap_sensitivity'] = sens
    # V-322a weekly walk-forward
    d0 = datetime.date(2026, 10, 21)
    for x in rows: x['day'] = 'w%d' % ((datetime.date.fromisoformat(x['legdate']) - d0).days // 7)
    wks = sorted({x['day'] for x in rows}); TT = []; BB = []; per = {}
    for k in range(1, len(wks)):
        trd = set(wks[:k]); ted = {wks[k]}; a, b = Bt.run_split(rows, trd, ted, TOP, 0.25, 0.75, 'train')
        if a is None: continue
        per[wks[k]] = dict(n_top=len(a), n_bottom=len(b), diff_c=(round(ee(a) - ee(b), 2) if a and b else None)); TT += a; BB += b
    out['V322a_weekly_walkforward'] = dict(weeks=wks, per_week=per, top=Bt.cell(TT, 'WF TOP e'), bottom=Bt.cell(BB, 'WF BOTTOM e'), diff=Bt.diff(TT, BB, 'WF TOP-BOTTOM e'))
    out['cells'] = Bt.Reg.n; Bt.dump('exp264_frozen_on_ladder_results', out)
if __name__ == '__main__': main()
