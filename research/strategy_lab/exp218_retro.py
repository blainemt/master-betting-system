"""Exp 218 retrospective (spec exp218_SPEC.md; hashed before this ran). PAPER, read-only. Writes exp218_retro_results.json."""
import sys, os, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import re
import numpy as np, pandas as pd
from statistics import NormalDist
import exp217_lib as L, exp217_retro as R, exp218_lib as M
OUT = {}; D8 = '2026-12-08'
def arms():
    lg = M.load_lg(); tr = M.load_tr('2026-12-03', '2026-12-07'); tr8 = M.load_tr(D8, D8, scout_dec8=True)
    keys_tr = set(zip(tr.ticker, tr.side)); lgx = lg[(lg.legdate < D8) & ~pd.Series([(t, s) in keys_tr for t, s in zip(lg.ticker, lg.side)], index=lg.index)]
    keep = ['ticker', 'side', 'sport', 'cat', 'game', 'legdate', 'y', 'ask', 'e', 'p', 'src']
    union = pd.concat([tr[keep], lgx[keep]], ignore_index=True)
    return dict(LG_exDec8=lg[lg.legdate < D8], TR_dec3_7=tr, UNION_exDec8=union, LG_dec8=lg[lg.legdate == D8], TR_dec8_cbb=tr8[tr8.legdate == D8] if len(tr8) else tr8), lg, tr, tr8
def band_table(d):
    t = {}
    for nm, lo, hi in M.BANDS3:
        x = d[M.band_mask(d, lo, hi, nm == '.85-.95')]; t[nm] = dict(e=M.stat_cell(x, 'e'), raw=M.stat_cell(x, 'raw'))
    return t
def r1(arm, d):
    o = dict(band_table=band_table(d))
    A = M.band_mask(d, .50, .70).values; B = M.band_mask(d, .85, .95, True).values; C = M.band_mask(d, .70, .85).values
    o['gap_short_minus_long_e'] = M.gap(d, A, B, 'e'); o['gap_short_minus_long_raw'] = M.gap(d, A, B, 'raw'); o['gap_short_minus_mid_e'] = M.gap(d, A, C, 'e')
    g = o['gap_short_minus_long_e']
    if 'gap_pp' in g:
        o['retro_pass_rule'] = dict(gap_ge_2pp=bool(g['gap_pp'] >= 2), ci_lower_gt_0=bool(g['CI95_pp'][0] > 0), n_ge_300_each=bool(g['n_A'] >= 300 and g['n_B'] >= 300), dates_ge_10=bool(min(g['dates_A'], g['dates_B']) >= 10))
        o['retro_PASS'] = all(o['retro_pass_rule'].values())
    sub = {}
    for nm, lo, hi in (('.50-.60', .50, .60), ('.60-.70', .60, .70), ('.55-.70', .55, .70), ('.50-.70 inclusive of .70', .50, .7000001)):
        sub[nm] = M.stat_cell(d[M.band_mask(d, lo, hi)], 'e')
    o['short_subbands_e'] = sub; return o
def v288a(lg, tr):
    o = {}; d = lg[(lg.legdate < D8)]; s = d[M.band_mask(d, .50, .70)]
    o['LG_exDec8_band50_70'] = M.stat_cell(s, 'e'); o['LG_exDec8_band50_70_raw'] = M.stat_cell(s, 'raw')
    o['n_model_picked'] = int(s.model_picked.sum());     o['by_cat'] = {c: dict(e=M.stat_cell(x, 'e'), raw=M.stat_cell(x, 'raw')) for c, x in s.groupby('cat')}
    o['by_model_picked'] = {str(k): M.stat_cell(x, 'e') for k, x in s.groupby('model_picked')}
    o['gap_modelpicked_minus_not'] = M.gap(s, s.model_picked.values, ~s.model_picked.values, 'e')
    o['by_cat_x_picked'] = {f'{c}|{k}': M.stat_cell(x, 'e') for (c, k), x in s.groupby(['cat', 'model_picked']) if len(x) >= 20}
    o['by_ask_subbucket'] = {nm: M.stat_cell(s[M.band_mask(s, lo, hi)], 'e') for nm, lo, hi in (('.50-.60', .50, .60), ('.60-.70', .60, .70))}
    lgk = set(zip(lg[(lg.legdate >= '2026-12-03') & (lg.legdate <= '2026-12-07')].ticker, lg[(lg.legdate >= '2026-12-03') & (lg.legdate <= '2026-12-07')].side))
    t = tr[M.band_mask(tr, .50, .70)].copy(); t['on_ticket'] = [(a, b) in lgk for a, b in zip(t.ticker, t.side)]
    o['TR_dec3_7_band50_70_selection'] = dict(all=M.stat_cell(t, 'e'), on_ticket=M.stat_cell(t[t.on_ticket], 'e'), off_ticket=M.stat_cell(t[~t.on_ticket], 'e'),
                                              gap_on_minus_off=M.gap(t, t.on_ticket.values, ~t.on_ticket.values, 'e'),
                                              by_cat={c: dict(n=int(len(x)), n_on=int(x.on_ticket.sum()), e_on=M.stat_cell(x[x.on_ticket], 'e').get('mean_pp'), e_off=M.stat_cell(x[~x.on_ticket], 'e').get('mean_pp')) for c, x in t.groupby('cat')})
    return o
def v288b_analytic():
    rows = []
    for a, lab in ((0.62, 'SHORT a=.62'), (0.90, 'LONG a=.90')):
        for T in (10, 20, 50):
            for dl in (-0.02, 0.0, 0.02):
                q = a + dl; n = np.log(T) / np.log(1 / a); p = q ** n; h = M.hc(T)
                r = dict(legs=lab, target_multiple=T, n_legs_continuous=round(n, 2), per_leg_edge_pp=100 * dl, p_ticket=round(p, 5), haircut=round(h, 3), breakeven_per_leg_hit=round((1 / (T * h)) ** (1 / n), 4))
                for k in (1, 2, 3):
                    r[f'F1_k{k}_P_any'] = round(1 - (1 - p) ** k, 5); r[f'F1_k{k}_EV_per_$'] = round(p * T * h - 1, 4); r[f'F1_k{k}_payout_per_hit_$'] = round(T * h / k, 2)
                    Tk = k * T; nk = np.log(Tk) / np.log(1 / a); pk = q ** nk; hk = M.hc(Tk)
                    r[f'F2_k{k}_P_any'] = round(1 - (1 - pk) ** k, 5); r[f'F2_k{k}_EV_per_$'] = round(pk * Tk * hk - 1, 4); r[f'F2_k{k}_payout_per_hit_$'] = round(T * hk, 2); r[f'F2_k{k}_haircut'] = round(hk, 3)
                rows.append(r)
    return rows
def v288b_emp(pool, nlegs=6, draws=500):
    rng = np.random.default_rng(L.SEED); pool = pool[(pool.ask >= .55) & (pool.ask < .70)]; per = {1: [], 2: [], 3: []}
    for dt, g in pool.groupby('legdate'):
        gm = {k: (v.ask.values, v.y.values) for k, v in g.groupby('game')}; gl = list(gm)
        for k in (1, 2, 3):
            if len(gl) < nlegs * k: continue
            pe, pa, rt, ph = [], [], [], []
            for _ in range(draws):
                pick = rng.permutation(len(gl))[:nlegs * k]; anyhit = 0; anya = 1.0; ret = 0.0
                for t in range(k):
                    asks, ys = [], []
                    for gi in pick[t * nlegs:(t + 1) * nlegs]:
                        a, y = gm[gl[gi]]; j = rng.integers(len(a)); asks.append(a[j]); ys.append(y[j])
                    Mx = float(np.prod(1 / np.array(asks))); hit = float(np.all(np.array(ys) == 1)); anyhit = max(anyhit, hit); anya *= (1 - 1 / Mx); ret += hit * Mx * M.hc(Mx) / k
                    ph.append(hit)
                pe.append(anyhit); pa.append(1 - anya); rt.append(ret - 1)
            per[k].append(dict(date=dt, games=len(gl), draws=draws, emp_P_any=float(np.mean(pe)), askimplied_P_any=float(np.mean(pa)), emp_ticket_hit=float(np.mean(ph)), emp_ret_per_dollar=float(np.mean(rt))))
    res = {}; rng2 = np.random.default_rng(L.SEED)
    for k, v in per.items():
        if not v: res[k] = dict(note='no dates with enough games'); continue
        f = pd.DataFrame(v); res[k] = dict(n_dates=len(f), dates=f.date.tolist(), mean_emp_P_any=round(f.emp_P_any.mean(), 5), mean_askimplied_P_any=round(f.askimplied_P_any.mean(), 5), mean_emp_ticket_hit=round(f.emp_ticket_hit.mean(), 5),
                                           mean_emp_ret_per_dollar=round(f.emp_ret_per_dollar.mean(), 4),
                                           date_boot_CI95_emp_ret=[round(float(np.percentile([f.emp_ret_per_dollar.values[rng2.integers(0, len(f), len(f))].mean() for _ in range(2000)], q)), 4) for q in (2.5, 97.5)] if len(f) >= 4 else None, per_date=v)
    return res
def implied_s(d):
    nd = NormalDist(); S = {}
    for g, x in d.groupby('game'):
        pts = []; codes = set()
        for r in x.itertuples():
            code = re.sub(r'\d+$', '', r.ticker.split('-')[-1]); codes.add(code)
            if r.bid is None or r.bid != r.bid or (r.ask - r.bid) > 0.10: continue
            ym = (r.ask + r.bid) / 2 if r.side == 'yes' else 1 - (r.ask + r.bid) / 2
            if not (0.30 <= ym <= 0.70): continue
            pts.append((code, r.line, ym))
        ref = sorted(codes)[0]
        v = [(l if c == ref else -l) + M.SIG * nd.inv_cdf(m if c == ref else 1 - m) for c, l, m in pts]
        if len(v) >= 2: S[g] = (ref, float(np.median(v)), len(v))
    return S
def r4(tr, lg, label):
    c = tr[(tr.sport == 'cbb') & (tr.fam == 'spread')].copy()
    if len(c) == 0: return dict(label=label, note='empty')
    S = implied_s(c); rows = []
    for r in c.itertuples():
        if r.game not in S: continue
        ref, s, npt = S[r.game]; code = re.sub(r'\d+$', '', r.ticker.split('-')[-1]); sX = s if code == ref else -s; L_ = r.line
        if sX > 0: cls, cu = (('fav_cushion', sX - L_) if r.side == 'yes' else ('dog_cushion', L_ - sX))
        else: cls, cu = (('fav_cushion', abs(sX) + L_) if r.side == 'no' else (None, None))
        if cls is None or not (8 <= cu <= 12): continue
        rows.append(dict(ticker=r.ticker, side=r.side, game=r.game, legdate=r.legdate, y=r.y, ask=r.ask, e=r.e, cls=cls, cushion=cu, abs_s=abs(s)))
    q = pd.DataFrame(rows); o = dict(label=label, games_with_tracker_cbb_spread=int(c.game.nunique()), games_with_implied_s=len(S))
    if len(q) == 0: o['note'] = 'no cushion legs'; return o
    o['cushion_legs'] = L.idea56(q.assign(game=q.game))
    bk = [('<5', 0.5, 5), ('5-10', 5, 10), ('10-15', 10, 15), ('15+', 15, 99)]
    o['by_bucket'] = {}
    for nm, lo, hi in bk:
        x = q[(q.abs_s >= lo) & (q.abs_s < hi)]; dg = x.cls.eq('dog_cushion').values; fv = x.cls.eq('fav_cushion').values
        o['by_bucket'][nm] = dict(dog=M.stat_cell(x[dg], 'e'), fav=M.stat_cell(x[fv], 'e'), dog_minus_fav_e=M.gap(x, dg, fv, 'e') if (dg.sum() and fv.sum()) else None, mean_cushion_dog=round(float(x[dg].cushion.mean()), 2) if dg.sum() else None, mean_cushion_fav=round(float(x[fv].cushion.mean()), 2) if fv.sum() else None)
    return o
def main():
    A, lg, tr, tr8 = arms(); OUT['ts'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    OUT['data'] = {k: L.idea56(v) for k, v in A.items()}
    OUT['R1'] = {k: r1(k, v) for k, v in A.items() if len(v)}
    OUT['V288a'] = v288a(lg, tr)
    ps = {}
    for k in ('LG_exDec8', 'TR_dec3_7', 'UNION_exDec8'):
        g = OUT['R1'][k]['gap_short_minus_long_e']
        if 'gap_pp' in g: ps[f'gap_{k}'] = g['p_one_sided_gt0']
    for c, x in OUT['V288a']['by_cat'].items():
        if x['e'].get('n_legs', 0) >= 50: ps[f'cat_e_gt0_{c}'] = x['e']['p_one_sided_gt0']
    OUT['holm'] = L.holm(ps)
    OUT['V288b_analytic'] = v288b_analytic()
    pool = A['UNION_exDec8']; OUT['V288b_empirical_union_exDec8'] = v288b_emp(pool)
    OUT['V288b_empirical_TR_only'] = v288b_emp(A['TR_dec3_7'])
    OUT['R4_TR_dec3_7'] = r4(tr, lg, 'TR CBB spread Dec 3-7'); OUT['R4_TR_dec8'] = r4(tr8[tr8.legdate == D8] if len(tr8) else tr8, lg, 'TR CBB spread Dec 8 (scout cache)')
    c = lg[(lg.sport == 'cbb') & (lg.fam == 'spread')]; OUT['R4_LG_note'] = dict(lg_cbb_spread_legs=int(len(c)), lg_games=int(c.game.nunique()), lg_dates=sorted(c.legdate.unique())[:3] + ['...'] + sorted(c.legdate.unique())[-2:],
                                                                                 note='LG has no book/market mid per game, so implied spread exists only on tracker games; LG legs on those games are the same legs')
    json.dump(OUT, open(os.path.join(H, 'exp218_retro_results.json'), 'w'), indent=1, default=float); print('done', OUT['ts'])
if __name__ == '__main__': main()
