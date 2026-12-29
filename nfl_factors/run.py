"""Frozen nfl_situ round. OPENBLAS_NUM_THREADS=1 python3 -m nfl_factors.run"""
import json, hashlib, subprocess
from pathlib import Path
import numpy as np, pandas as pd
from edge_lab.stats import bh, clustered
from .engine import dec, devig, logit, sig, Offset, Boost, choose, profits, summarize, buckets, reliability
from .games import build as build_games
from .props import build as build_props
OUT = Path(__file__).resolve().parents[1]/'research/nfl_factors'

def D(G, k): return G['h_' + k] - G['a_' + k]
def S(G, k): return G['h_' + k] + G['a_' + k]

def game_features(G):
    f = {}
    for k in ('rest', 'short', 'bye', 'mini_bye', 'prev_ot', 'prev_margin', 'revenge', 'go4', 'rz_td', 'fum_luck', 'onescore_luck',
              'pyth_resid', 'pen_rate', 'qb_change', 'qb_starts', 'new_coach_early', 'tank', 'kick40', 'trail7_epa', 'trail14_epa',
              'lead7_def_epa', 'to_margin', 'inj_ol', 'inj_skill', 'inj_db', 'inj_front', 'ol_weight_edge', 'wr_height_edge'):
        f['d_' + k] = D(G, k)
    f['d_epa'] = (G.h_off_epa - G.h_def_epa) - (G.a_off_epa - G.a_def_epa)
    f['d_sr'] = (G.h_off_sr - G.h_def_sr) - (G.a_off_sr - G.a_def_sr)
    f['d_press'] = (G.h_sack_allowed + G.a_sack_forced) - (G.a_sack_allowed + G.h_sack_forced)
    f['d_expl'] = (G.h_expl_off - G.h_expl_def) - (G.a_expl_off - G.a_expl_def)
    f['a_travel'] = G.a_travel; f['a_tz'] = G.a_tz_shift
    f['clk_e'] = np.where(G.a_body_clock.notna(), (G.a_body_clock <= 10.5).astype(float), np.nan)
    night = G.gametime.astype(str) >= '19:00'
    f['clk_l'] = np.where(night & (G.a_tz_shift <= -2), 1.0, np.where(night & (G.a_tz_shift >= 2), -1.0, 0.0))
    f['clk_l'] = np.where(G.a_tz_shift.isna(), np.nan, f['clk_l'])
    f['altitude'] = G.altitude; f['a_surf'] = G.a_surf_mismatch; f['intl'] = G.intl
    f['div_dog'] = G['div'] * np.where(G.spread_line < 0, 1.0, np.where(G.spread_line > 0, -1.0, 0.0))
    f['hfa'] = G.hfa_resid; f['prime'] = G.prime
    # totals
    f['t_pace'] = S(G, 'pace'); f['t_noh'] = S(G, 'nohuddle'); f['t_proe'] = S(G, 'proe'); f['t_oepa'] = S(G, 'off_epa')
    f['t_depa'] = S(G, 'def_epa'); f['t_expl'] = S(G, 'expl_off') + S(G, 'expl_def'); f['t_rz'] = S(G, 'rz_td')
    f['t_trail'] = S(G, 'trail7_epa'); f['t_go4'] = S(G, 'go4'); f['t_press'] = S(G, 'sack_allowed') + S(G, 'sack_forced')
    f['t_pen'] = S(G, 'pen_rate'); f['t_kick'] = S(G, 'kick40'); f['t_wind'] = G.wind_x; f['t_cold'] = G.cold; f['t_prec'] = G.precip
    f['t_windproe'] = G.wind_x * S(G, 'proe'); f['t_dome'] = G.dome; f['t_alt'] = G.altitude; f['t_turf'] = G.turf
    f['t_short'] = np.fmax(G.h_short, G.a_short); f['t_thu'] = G.thursday; f['t_prime'] = G.prime; f['t_div'] = G['div']
    f['t_trav'] = G.a_travel; f['t_refp'] = G.ref_pts; f['t_refpen'] = G.ref_pen; f['t_qbchg'] = np.fmax(G.h_qb_change, G.a_qb_change)
    f['t_injoff'] = S(G, 'inj_ol') + S(G, 'inj_skill'); f['t_injdef'] = S(G, 'inj_db') + S(G, 'inj_front')
    f['t_ht'] = G.h_wr_height_edge.abs() + G.a_wr_height_edge.abs()
    return pd.DataFrame(f, index=G.index)

SPREAD = [('S-REST', 'd_rest'), ('S-SHORT', 'd_short'), ('S-BYE', 'd_bye'), ('S-MINI', 'd_mini_bye'), ('S-OT', 'd_prev_ot'), ('S-PMARG', 'd_prev_margin'),
          ('S-TRAV', 'a_travel'), ('S-TZ', 'a_tz'), ('S-CLKE', 'clk_e'), ('S-CLKL', 'clk_l'), ('S-ALT', 'altitude'), ('S-SURF', 'a_surf'), ('S-INTL', 'intl'),
          ('S-DIVDOG', 'div_dog'), ('S-REV', 'd_revenge'), ('S-EPA', 'd_epa'), ('S-SR', 'd_sr'), ('S-TRAIL7', 'd_trail7_epa'), ('S-TRAIL14', 'd_trail14_epa'),
          ('S-LEAD', 'd_lead7_def_epa'), ('S-GO4', 'd_go4'), ('S-PRESS', 'd_press'), ('S-EXPL', 'd_expl'), ('S-RZ', 'd_rz_td'), ('S-TO', 'd_to_margin'),
          ('S-FUM', 'd_fum_luck'), ('S-ONE', 'd_onescore_luck'), ('S-PYTH', 'd_pyth_resid'), ('S-PEN', 'd_pen_rate'), ('S-QBCHG', 'd_qb_change'),
          ('S-QBEXP', 'd_qb_starts'), ('S-HFA', 'hfa'), ('S-COACH', 'd_new_coach_early'), ('S-TANK', 'd_tank'), ('S-KICK', 'd_kick40'), ('S-PRIME', 'prime'),
          ('S-INJOL', 'd_inj_ol'), ('S-INJSK', 'd_inj_skill'), ('S-INJDB', 'd_inj_db'), ('S-INJFR', 'd_inj_front'), ('S-OLWT', 'd_ol_weight_edge'), ('S-WRHT', 'd_wr_height_edge')]
TOTAL = [('T-PACE', 't_pace'), ('T-NOH', 't_noh'), ('T-PROE', 't_proe'), ('T-OEPA', 't_oepa'), ('T-DEPA', 't_depa'), ('T-EXPL', 't_expl'), ('T-RZ', 't_rz'),
         ('T-TRAIL', 't_trail'), ('T-GO4', 't_go4'), ('T-PRESS', 't_press'), ('T-PEN', 't_pen'), ('T-KICK', 't_kick'), ('T-WIND', 't_wind'), ('T-COLD', 't_cold'),
         ('T-PREC', 't_prec'), ('T-WINDPROE', 't_windproe'), ('T-DOME', 't_dome'), ('T-ALT', 't_alt'), ('T-TURF', 't_turf'), ('T-SHORT', 't_short'),
         ('T-THU', 't_thu'), ('T-PRIME', 't_prime'), ('T-DIV', 't_div'), ('T-TRAV', 't_trav'), ('T-REFP', 't_refp'), ('T-REFPEN', 't_refpen'),
         ('T-QBCHG', 't_qbchg'), ('T-INJOFF', 't_injoff'), ('T-INJDEF', 't_injdef'), ('T-HT', 't_ht')]
LATE = {'S-INJOL', 'S-INJSK', 'S-INJDB', 'S-INJFR', 'S-OLWT', 'S-WRHT', 'T-INJOFF', 'T-INJDEF', 'T-HT'}
PROXY = {'T-WIND', 'T-COLD', 'T-PREC', 'T-WINDPROE', 'T-REFP', 'T-REFPEN', 'P-WIND', 'P-DOMECOLD'}
PROPS = [('P-SHORT', 'p_short', 'rec yds rush'), ('P-WIND', 'p_wind', 'rec yds rush'), ('P-DOMECOLD', 'p_domecold', 'rec yds'), ('P-TZ', 'p_tz', 'rec yds rush'),
         ('P-CLOCK', 'p_clock', 'rec yds rush'), ('P-VACATE', 'p_vacate', 'rec yds rush'), ('P-CB1', 'p_cb1', 'rec yds'), ('P-OLOUT', 'p_olout', 'yds rush'),
         ('P-HEIGHT', 'p_height', 'rec yds'), ('P-PACE', 'p_pace', 'rec yds rush'), ('P-PROE', 'p_proe', 'rec yds rush'), ('P-FUNNEL', 'p_funnel', 'rec yds rush'),
         ('P-PRESSADOT', 'p_pressadot', 'yds'), ('P-DEEP', 'p_deep', 'yds'), ('P-STUFF', 'p_stuff', 'rush'), ('P-TRAILPROE', 'p_trailproe', 'rec yds rush'),
         ('P-GO4', 'p_go4', 'rec yds rush'), ('P-BLITZ', 'p_blitz', 'rec yds'), ('P-MANZONE', 'p_manzone', 'yds'), ('P-DIV', 'p_div', 'rec yds rush'),
         ('P-ALT', 'p_alt', 'rec yds rush'), ('P-TURF', 'p_turf', 'rec yds rush'), ('P-QBEXP', 'p_qbexp', 'rec yds')]
MK = {'rec': 'player_receptions', 'yds': 'player_reception_yds', 'rush': 'player_rush_yds'}

def game_panel(G, market):
    if market == 'spread':
        ok = G.home_spread_odds.notna() & G.away_spread_odds.notna() & G.spread_line.notna() & G.result.notna()
        p0 = devig(G.home_spread_odds, G.away_spread_odds); push = G.result == G.spread_line; yes = (G.result > G.spread_line).astype(float)
        dy, dn = dec(G.home_spread_odds), dec(G.away_spread_odds)
    elif market == 'total':
        ok = G.over_odds.notna() & G.under_odds.notna() & G.total_line.notna() & G.total.notna()
        p0 = devig(G.over_odds, G.under_odds); push = G.total == G.total_line; yes = (G.total > G.total_line).astype(float)
        dy, dn = dec(G.over_odds), dec(G.under_odds)
    else:
        ok = G.home_ml.notna() & G.away_ml.notna() & G.result.notna() & (G.home_ml != 0) & (G.away_ml != 0)
        p0 = devig(G.home_ml.where(ok, -110), G.away_ml.where(ok, -110)); push = G.result == 0; yes = (G.result > 0).astype(float)
        dy, dn = dec(G.home_ml.where(ok, -110)), dec(G.away_ml.where(ok, -110))
    P = pd.DataFrame(dict(event=G.game_id, season=G.season, p0=p0, push=push, yes=yes, dy=dy, dn=dn), index=G.index)
    return P[ok & (G.season >= 2007) & (G.season <= 2026)]

def walk(P, X, est, first, gate, min_train=500, min_games=50, keep=None):
    """Expanding walk-forward. Returns bets list + all predictions (for calibration)."""
    bets = []; preds = []
    X = X.reindex(P.index)
    for t in range(first, 2027):
        tr = (P.season < t) & ~P.push & X.notna().any(axis=1) if est != 'single' else (P.season < t) & ~P.push & X.notna().all(axis=1)
        te = (P.season == t) & (X.notna().any(axis=1) if est != 'single' else X.notna().all(axis=1))
        if tr.sum() < min_train or P.event[tr].nunique() < min_games or te.sum() == 0: continue
        m = (Offset(20., False) if est == 'single' else Offset(20., True) if est == 'ridge' else Boost())
        m.fit(X[tr].values, P.yes[tr].values, P.p0[tr].values)
        p = m.predict(X[te].values, P.p0[te].values)
        Q = P[te]
        preds += [dict(event=e, season=s, p=pp, p0=q0, yes=y, push=pu, dy=a, dn=b) for e, s, pp, q0, y, pu, a, b in zip(Q.event, Q.season, p, Q.p0, Q.yes, Q.push, Q.dy, Q.dn)]
        side, ps, qs, ds = choose(p, Q.p0.values, Q.dy.values, Q.dn.values, gate)
        pr = profits(side, Q.yes.values, Q.push.values, ds)
        for i in np.nonzero(side)[0]:
            hit = None if Q.push.values[i] else int((Q.yes.values[i] == 1) == (side[i] == 1))
            bets.append(dict(event=Q.event.values[i], season=int(Q.season.values[i]), profit=float(pr[i]), push=bool(Q.push.values[i]),
                             hit=hit, implied=float(qs[i]), p=float(ps[i]), side=int(side[i]), dec=float(ds[i])))
    return bets, preds

def prop_panel(Pp, mk):
    from odds_hist.eval import decimal
    X = Pp[Pp.market == MK[mk]].copy()
    def med(qs, side):
        d = sorted(decimal(q[side + '_price']) for q in qs); return d[(len(d) - 1) // 2]
    X['dy'] = [med(q, 'over') for q in X.quotes]; X['dn'] = [med(q, 'under') for q in X.quotes]
    X['p0'] = X.market_p; X['push'] = X.actual == X.line; X['yes'] = (X.actual > X.line).astype(float)
    X['event'] = 'nfl:' + X.event_id
    return X

def calib(preds, gate=0.0):
    rows = []
    for q in preds:
        if q['push']: continue
        side = 1 if q['p'] >= .5 else -1
        sp = q['p'] if side == 1 else 1 - q['p']; si = q['p0'] if side == 1 else 1 - q['p0']
        rows.append((sp, si, int((q['yes'] == 1) == (side == 1)), q['event']))
    return rows

def scores(preds):
    z = [q for q in preds if not q['push']]
    if not z: return {}
    y = np.array([q['yes'] for q in z]); p = np.clip([q['p'] for q in z], 1e-6, 1 - 1e-6); p0 = np.clip([q['p0'] for q in z], 1e-6, 1 - 1e-6)
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p)); ll0 = -(y * np.log(p0) + (1 - y) * np.log(1 - p0))
    d = clustered(list(ll0 - ll), [q['event'] for q in z], reps=2000)
    late = np.array([q['season'] >= 2025 for q in z])
    return dict(n=len(z), ll_model=float(ll.mean()), ll_market=float(ll0.mean()), ll_gain=float((ll0 - ll).mean()), ll_gain_ci=d['ci'],
                brier_model=float(((y - p) ** 2).mean()), brier_market=float(((y - p0) ** 2).mean()),
                n25=int(late.sum()), ll_gain25=float((ll0 - ll)[late].mean()) if late.any() else None)

def main():
    G = build_games(); F = game_features(G)
    Pp, src = build_props()
    results = []; diag = {}
    panels = {m: game_panel(G, m) for m in ('spread', 'total', 'ml')}
    for tid, col in SPREAD:
        for m in ('spread', 'ml'):
            first = 2022 if tid in LATE else 2010
            b, _ = walk(panels[m], F[[col]], 'single', first, .03)
            results.append(dict(id=f'{tid}:{m}', market=m, feature=col, label='ML-TIMING-UNVERIFIED' if m == 'ml' else '', **summarize(b), _bets=b))
    for tid, col in TOTAL:
        first = 2022 if tid in LATE else 2010
        b, _ = walk(panels['total'], F[[col]], 'single', first, .03)
        results.append(dict(id=tid, market='total', feature=col, label='PROXY' if tid in PROXY else '', **summarize(b), _bets=b))
    pp = {k: prop_panel(Pp, k) for k in MK}
    for tid, col, mks in PROPS:
        for k in mks.split():
            X = pp[k]
            b, _ = walk(X, X[[col]], 'single', 2024, .03)
            results.append(dict(id=f'{tid}:{k}', market=MK[k], feature=col, label='PROXY' if tid in PROXY else '', **summarize(b), _bets=b))
    # combined
    scols = [c for _, c in SPREAD if _ not in LATE] + ['spread_line', 'total_line', 'week']
    tcols = [c for _, c in TOTAL if _ not in LATE] + ['spread_line', 'total_line', 'week']
    F2 = F.assign(spread_line=G.spread_line, total_line=G.total_line, week=G.week)
    pcols = [c for _, c, _m in PROPS] + ['line', 'home', 'spread_team', 'total_line']
    combos = {}
    for m, cols in (('spread', scols), ('total', tcols), ('ml', scols)):
        for est in ('ridge', 'lgbm'):
            for gate in (.03, .05):
                b, pr = walk(panels[m], F2[cols], est, 2010, gate)
                results.append(dict(id=f'C-{m.upper()}-{est}-e{int(gate*100):02d}', market=m, label='ML-TIMING-UNVERIFIED' if m == 'ml' else '', **summarize(b), _bets=b))
                combos[(m, est, gate)] = (b, pr)
    for k in MK:
        X = pp[k]
        for est in ('ridge', 'lgbm'):
            for gate in (.03, .05):
                b, pr = walk(X, X[pcols].assign(lp0=logit(X.p0)), est, 2024, gate)
                results.append(dict(id=f'C-{k.upper()}-{est}-e{int(gate*100):02d}', market=MK[k], **summarize(b), _bets=b))
                combos[(k, est, gate)] = (b, pr)
    # high confidence
    for key in ('spread', 'total', 'ml', 'rec', 'yds', 'rush'):
        for est in ('ridge', 'lgbm'):
            b = [x for x in combos[(key, est, .03)][0] if x['p'] >= .70]
            results.append(dict(id=f'HC-{key.upper()}-{est}', market=key, label='ML-TIMING-UNVERIFIED' if key == 'ml' else '', **summarize(b), _bets=b))
    # diagnostics for combined
    for (k, est, gate), (b, pr) in combos.items():
        if gate != .03: continue
        diag[f'{k}:{est}'] = dict(scores=scores(pr), gap_buckets=buckets(b), reliability=reliability(calib(pr)))
    # injury-augmented 2022+ diagnostic
    allcols = scols + [c for t, c in SPREAD if t in LATE]
    for m, cols in (('spread', allcols), ('total', tcols + [c for t, c in TOTAL if t in LATE]), ('ml', allcols)):
        b, pr = walk(panels[m], F2[cols], 'ridge', 2022, .03)
        diag[f'{m}:ridge+injuries_2022+'] = dict(scores=scores(pr), bets=summarize(b))
    from .alt import alt_tests
    alt = alt_tests(G, F2, scols, tcols, panels)
    results += alt['tests']; diag['alt'] = alt['diag']
    q = bh([r['p'] for r in results])
    for r, qq in zip(results, q):
        r['q'] = qq
        r['survivor'] = bool(qq <= .10 and r['n'] >= 300 and r['games'] >= 30 and (r.get('n25') or 0) >= 1 and (r.get('roi25') or -1) > 0)
    return results, diag, src

if __name__ == '__main__':
    import pickle, sys
    res, diag, src = main()
    (OUT/'results_raw.pickle').write_bytes(pickle.dumps((res, diag, src)))
    print('done', len(res), sum(r['survivor'] for r in res))
