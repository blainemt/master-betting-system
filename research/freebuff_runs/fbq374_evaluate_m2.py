"""FBQ-374 Step 3: market-anchored (B0-offset) prior-season tactical calibration + signal-conditional CLV."""
import json
import numpy as np
import pandas as pd
from scipy.optimize import minimize

import fbq374_evaluate as E

RUN = E.RUN
WORK = E.WORK


def logit(p):
    p = E.clip(p)
    return np.log(p / (1 - p))


def fit_offset(X, y, off, lam=1.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    mu = X.mean(axis=0)
    sd = np.where(X.std(axis=0) > 1e-8, X.std(axis=0), 1.0)
    Z = (X - mu) / sd
    A = np.column_stack([np.ones(len(Z)), Z])

    def nll(w):
        p = E.clip(1.0 / (1.0 + np.exp(-(off + A @ w))))
        val = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)) + 0.5 * lam * np.sum(w[1:] ** 2) / len(y)
        g = A.T @ (p - y) / len(y)
        g[1:] += lam * w[1:] / len(y)
        return val, g

    r = minimize(nll, np.zeros(A.shape[1]), jac=True, method='L-BFGS-B')
    return dict(mu=mu, sd=sd, w=r.x)


def predict_offset(model, X, p0):
    Z = (np.asarray(X, float) - model['mu']) / model['sd']
    A = np.column_stack([np.ones(len(Z)), Z])
    return E.clip(1.0 / (1.0 + np.exp(-(logit(p0) + A @ model['w']))))


def evaluate_m2(panel, sport, sig_name, model, bstats):
    X = E.make_signal_features(panel, sport, sig_name, bstats)
    p0 = E.clip(panel.p_open.values)
    p1 = E.clip(panel.p_close.values)
    p_cal = predict_offset(model, X, p0)
    y = panel.over.values
    br_cal = (p_cal - y) ** 2
    br_b0 = (p0 - y) ** 2
    ll_cal = -(y * np.log(p_cal) + (1 - y) * np.log(1 - p_cal))
    ll_b0 = -(y * np.log(p0) + (1 - y) * np.log(1 - p0))
    dbrier = br_cal - br_b0
    dlogloss = ll_cal - ll_b0
    b = float(model['w'][1] / model['sd'][0])
    direction = 1.0 if b >= 0 else -1.0
    clv_cond = (p1 - p0) * direction
    sign_pc = np.where(p_cal >= p0, 1.0, -1.0)
    clv_signed = (p1 - p0) * sign_pc
    gids, dates = panel.gid.values, panel.date.values
    out = dict(
        n=int(len(y)), n_games=int(panel.gid.nunique()), n_dates=int(panel.date.nunique()),
        mean_ask=float(np.mean(p0)), mean_p_cal=float(np.mean(p_cal)), mean_p_close=float(np.mean(p1)),
        realized_hit_rate=float(np.mean(y)), realized_minus_ask=float(np.mean(y - p0)),
        realized_minus_p_cal=float(np.mean(y - p_cal)),
        brier_cal=float(np.mean(br_cal)), brier_b0=float(np.mean(br_b0)),
        logloss_cal=float(np.mean(ll_cal)), logloss_b0=float(np.mean(ll_b0)),
        dbrier=float(np.mean(dbrier)), dlogloss=float(np.mean(dlogloss)),
        clv_signed=float(np.mean(clv_signed)), clv_cond=float(np.mean(clv_cond)),
        clv_over=float(np.mean(p1 - p0)), slope_b=b, intercept_a=float(model['w'][0]),
    )
    for nm, v in [('dbrier', dbrier), ('dlogloss', dlogloss),
                  ('clv_signed', clv_signed), ('clv_cond', clv_cond), ('clv_over', p1 - p0)]:
        cg = E.cluster_boot(v, gids, seed=E.SEED)
        cd = E.cluster_boot(v, dates, seed=E.SEED + 1)
        out[nm + '_gid'] = dict(mean=cg['mean'], lo=cg['lo'], hi=cg['hi'], G=cg['G'], p=cg['p_boot'])
        out[nm + '_date'] = dict(mean=cd['mean'], lo=cd['lo'], hi=cd['hi'], G=cd['G'], p=cd['p_boot'])
    fee_o = np.array([E.fee(x) for x in p0])
    taker_roi = (y - p0 - fee_o) / (p0 + fee_o)
    bid = np.clip(p0 - 0.01, 0.01, 0.98)
    fee_m = np.array([E.fee(x) for x in bid])
    maker_roi = (y - bid - fee_m) / (bid + fee_m)
    sel = p_cal > p0 + fee_o
    out['hist_proxy_taker_roi_all'] = float(np.mean(taker_roi))
    out['hist_proxy_maker_roi_all'] = float(np.mean(maker_roi))
    out['hist_proxy_taker_roi_sel'] = float(np.mean(taker_roi[sel])) if sel.any() else None
    out['hist_proxy_maker_roi_sel'] = float(np.mean(maker_roi[sel])) if sel.any() else None
    out['hist_proxy_sel_n'] = int(sel.sum())
    return out


def main():
    panel = pd.read_parquet(WORK + '/fbq374_early_panel.parquet')
    cells = []
    fits = {}
    for fold, (tr, te) in E.FOLDS.items():
        tr_all = panel[panel.season.isin([s for ss in tr.values() for s in ss])]
        if len(tr_all) == 0:
            print(fold, 'no prior-season early snapshot rows; M2 unavailable', flush=True)
            continue
        for sport in E.SIGNALS:
            trp = tr_all[(tr_all.sport == sport) & (tr_all.season.isin(tr[sport]))]
            tep = panel[(panel.sport == sport) & (panel.season.isin(te[sport]))]
            if len(tep) == 0 or len(trp) < 50:
                continue
            models, bstats_all = {}, {}
            for sig in E.SIGNALS[sport]:
                bstats_all[sig] = E.base_stats(trp, sport, sig)
                Xtr = E.make_signal_features(trp, sport, sig, bstats_all[sig])
                models[sig] = fit_offset(Xtr, trp.over.values, logit(trp.p_open.values), lam=1.0)
            fits[f'{fold}|{sport}'] = {s: dict(w=m['w'].tolist(), mu=m['mu'].tolist(), sd=m['sd'].tolist())
                                      for s, m in models.items()}
            for win in ['gt6', 'gt12', '6_12']:
                sub = tep[tep.window == win]
                if len(sub) < 30:
                    continue
                for sig in E.SIGNALS[sport]:
                    r = evaluate_m2(sub, sport, sig, models[sig], bstats_all[sig])
                    r.update(dict(fold=fold, sport=sport, signal=sig, window=win,
                                  model='M2_offset', n_train_early=int(len(trp)),
                                  train_seasons=tr[sport], test_seasons=te[sport]))
                    cells.append(r)
                    print(f"{fold}|{sport}|{sig}|{win} n={r['n']} b={r['slope_b']:+.3f} "
                          f"dBrier={r['dbrier']:+.5f} dLL={r['dlogloss']:+.5f} "
                          f"CLVcond={r['clv_cond']:+.5f} CLVsig={r['clv_signed']:+.5f} "
                          f"p0={r['mean_ask']:.4f} pcal={r['mean_p_cal']:.4f} hit={r['realized_hit_rate']:.4f}",
                          flush=True)
    with open(WORK + '/fbq374_cells_m2.json', 'w') as f:
        json.dump(dict(cells=cells, fits=fits), f, indent=1)
    print('M2 cells', len(cells), 'saved', flush=True)


if __name__ == '__main__':
    main()
