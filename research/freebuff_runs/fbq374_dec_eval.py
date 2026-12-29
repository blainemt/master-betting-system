"""FBQ-374 Step 5: zero-refit Dec-2026 real Kalshi ask metrics (maker & taker ceil-fee ROI)."""
import json
import numpy as np
import pandas as pd

import fbq374_evaluate as E

RUN, WORK = E.RUN, E.WORK
DEC_FEATS = ['ta_nba_p_pf36_15g', 'ta_nba_min_cv10', 'ta_nba_coach_garbage_rate_prior',
             'ta_nba_opp_foul_draw_15g']
DEC_MAP = {'pf36_prior': 'ta_nba_p_pf36_15g', 'min_cv10': 'ta_nba_min_cv10',
           'blow_prior': 'ta_nba_coach_garbage_rate_prior', 'opp_pf_prior': 'ta_nba_opp_foul_draw_15g'}


def main():
    dec = pd.read_parquet(WORK + '/fbq374_dec_kalshi.parquet')
    br = pd.read_parquet(RUN + '/sharp_legs.parquet', columns=['gid', 'pid', 'line', 'actual', 'season'])
    br['gid'] = br.gid.astype(str)
    br['pid'] = br.pid.astype(str)
    br['season'] = br.season.astype(str)
    br['over'] = np.where(br.actual > br.line, 1.0, np.where(br.actual < br.line, 0.0, np.nan))
    br = br.dropna(subset=['over'])
    br = br[br.season.isin(['2023-24', '2024-25'])].copy()
    br['tkey'] = br.gid + '|' + br.pid
    tac = pd.read_parquet(E.TACT + '/nba_tactical_features.parquet', columns=['gid', 'pid'] + DEC_FEATS)
    tac['gid'] = tac.gid.astype(str)
    tac['pid'] = tac.pid.astype(str)
    tac['tkey'] = tac.gid + '|' + tac.pid
    tr = br[['tkey', 'over']].merge(tac.drop_duplicates('tkey'), on='tkey', how='inner')
    mu = tr[DEC_FEATS].mean().values
    sd = np.where(tr[DEC_FEATS].std().values > 1e-8, tr[DEC_FEATS].std().values, 1.0)

    def comp(df):
        Z = (df[DEC_FEATS].astype(float).values - mu) / sd
        return np.nanmean(Z, axis=1, keepdims=True)

    model = E.fit_logistic(comp(tr), tr.over.values, lam=1.0)
    print('zero-refit F2-frozen intercept/slope', model['w'], flush=True)

    dec_x = dec.rename(columns=DEC_MAP)
    p_cal_over = E.predict_logistic(model, comp(dec_x))
    dec['p_cal'] = p_cal_over
    dec['edge'] = dec.p_cal - dec.ask - np.array([E.fee(a) for a in dec.ask])

    out = {}
    for win, lo in [('gt6', 6.0), ('gt12', 12.0)]:
        s = dec[dec.lead_h >= lo].copy()
        if len(s) == 0:
            out[win] = dict(n=0, note='empty strict settleable real Kalshi slice')
            continue
        y = s.hit.values.astype(float)
        ask = s.ask.values
        bid = s.bid.values
        f_ask = np.array([E.fee(a) for a in ask])
        f_bid = np.array([E.fee(b) for b in bid])
        taker_all = (y - ask - f_ask) / (ask + f_ask)
        maker_all = (y - bid - f_bid) / (bid + f_bid)
        sel = s.edge.values > 0
        res = dict(
            n=int(len(s)), n_games=int(s.gid.nunique()), n_dates=int(s.date.nunique()),
            lead_h_min=float(s.lead_h.min()), lead_h_max=float(s.lead_h.max()),
            mean_ask=float(np.mean(ask)), mean_bid=float(np.mean(bid)),
            mean_p_cal=float(np.mean(s.p_cal.values)),
            realized_hit_rate=float(np.mean(y)),
            realized_minus_ask=float(np.mean(y - ask)),
            realized_minus_p_cal=float(np.mean(y - s.p_cal.values)),
            brier_cal=float(np.mean((s.p_cal.values - y) ** 2)),
            brier_ask=float(np.mean((ask - y) ** 2)),
            all_liquid_taker_roi=float(np.mean(taker_all)),
            all_liquid_maker_roi=float(np.mean(maker_all)),
            all_liquid_taker_gid=E.cluster_boot(taker_all, s.gid.values, seed=E.SEED),
            all_liquid_taker_date=E.cluster_boot(taker_all, s.date.values, seed=E.SEED + 1),
            all_liquid_maker_gid=E.cluster_boot(maker_all, s.gid.values, seed=E.SEED + 2),
            all_liquid_maker_date=E.cluster_boot(maker_all, s.date.values, seed=E.SEED + 3),
            n_selected=int(sel.sum()),
            mean_fee_ask=float(np.mean(f_ask)), mean_fee_bid=float(np.mean(f_bid)),
        )
        if sel.any():
            ys, asks, bids = y[sel], ask[sel], bid[sel]
            tr_ = (ys - asks - np.array([E.fee(a) for a in asks])) / (asks + np.array([E.fee(a) for a in asks]))
            mk_ = (ys - bids - np.array([E.fee(b) for b in bids])) / (bids + np.array([E.fee(b) for b in bids]))
            res['selected_taker_roi'] = float(np.mean(tr_))
            res['selected_maker_roi'] = float(np.mean(mk_))
            res['selected_taker_gid'] = E.cluster_boot(tr_, s.gid.values[sel], seed=E.SEED + 4)
            res['selected_taker_date'] = E.cluster_boot(tr_, s.date.values[sel], seed=E.SEED + 5)
            res['selected_maker_gid'] = E.cluster_boot(mk_, s.gid.values[sel], seed=E.SEED + 6)
            res['selected_maker_date'] = E.cluster_boot(mk_, s.date.values[sel], seed=E.SEED + 7)
        # diagnostic: top-10 by p_cal - ask even with negative edge
        rank = np.argsort(-s.p_cal.values + ask)[:10]
        yr, ar, br_ = y[rank], ask[rank], bid[rank]
        rtr = (yr - ar - np.array([E.fee(a) for a in ar])) / (ar + np.array([E.fee(a) for a in ar]))
        rmk = (yr - br_ - np.array([E.fee(b) for b in br_])) / (br_ + np.array([E.fee(b) for b in br_]))
        res['top10_diagnostic_taker_roi'] = float(np.mean(rtr))
        res['top10_diagnostic_maker_roi'] = float(np.mean(rmk))
        out[win] = res
        print(win, 'n', res['n'], 'mean_ask', round(res['mean_ask'], 4),
              'mean_p_cal', round(res['mean_p_cal'], 4), 'hit', round(res['realized_hit_rate'], 4),
              'all_taker_roi', round(res['all_liquid_taker_roi'], 4),
              'selected', res['n_selected'], flush=True)
    with open(WORK + '/fbq374_dec_metrics.json', 'w') as f:
        json.dump(dict(model=dict(w=model['w'].tolist(), mu=mu.tolist(), sd=sd.tolist(),
                                  features=DEC_FEATS, train_seasons=['2023-24', '2024-25']),
                       slices=out), f, indent=1)


if __name__ == '__main__':
    main()
