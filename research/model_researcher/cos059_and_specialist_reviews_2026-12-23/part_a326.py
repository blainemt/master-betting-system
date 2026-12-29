
from audit_common import ROOT, HERE
from audit_common import *
import numpy as np, pandas as pd

# ============================================================================
# PART A1: FBQ-326 VETO_MARKET
# ============================================================================
MAP326 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm", "player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}


def load_hist_high_tail():
    d = pd.read_parquet(ROOT / "research/freebuff_runs/fs_parlay_legs.parquet",
                        columns=["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source"])
    d["date"] = d["date"].astype(str).str[:10]
    d = d[(d["side"].astype(str).str.upper() == "NO") & d["fair"].notna() & d["hit"].notna() & d["ask"].notna()]
    d = d[(d["fair"] >= 0.80) & (d["fair"] <= 1.0) & (d["ask"] > 0) & (d["ask"] < 1)]
    d = d[~d["date"].str[-5:].isin(["11-28", "11-29"])]
    return d


def fit_market_veto(train):
    flags = {}
    for mk, sub in train.groupby(train["market"].astype(str)):
        if len(sub) < 100:
            continue
        err = float((sub["hit"] - sub["fair"]).mean())
        if err < -0.02:
            flags[mk] = {"train_n": int(len(sub)), "train_err": err}
    return flags


def veto_eval(df, p_base, flags, gid, date, label):
    """FBQ-326 policy: veto flagged market legs (abstain), shift their probability by train error."""
    mk = df["market_mapped"].astype(str).to_numpy()
    veto = np.isin(mk, list(flags.keys()))
    shift = np.array([flags[m]["train_err"] if m in flags else 0.0 for m in mk])
    p_pol = np.clip(np.asarray(p_base, float) + shift, 0.01, 0.99)
    y = df["y"].to_numpy(float); ask = df["ask"].to_numpy(float)
    ones = np.ones(len(df), bool)
    base_roi = roi_block(y, ask, ones, gid, date)
    pol_roi = roi_block(y, ask, ~veto, gid, date)
    # paired ROI delta via cluster bootstrap of (policy ROI - baseline ROI)
    fc = fee_ceil(ask)
    prof = y - ask - fc; cost = ask + fc
    def droi(keys):
        keys = np.asarray([str(k) for k in keys]); uniq, inv = np.unique(keys, return_inverse=True); nc = len(uniq)
        a1 = np.bincount(inv, weights=prof, minlength=nc); b1 = np.bincount(inv, weights=cost, minlength=nc)
        a2 = np.bincount(inv, weights=np.where(~veto, prof, 0), minlength=nc); b2 = np.bincount(inv, weights=np.where(~veto, cost, 0), minlength=nc)
        rng = np.random.default_rng(SEED); idx = rng.integers(0, nc, size=(B, nc))
        r1 = a1[idx].sum(1) / b1[idx].sum(1); r2 = a2[idx].sum(1) / np.maximum(b2[idx].sum(1), 1e-12)
        dd = r2 - r1
        pt = pol_roi.get("roi_ceil", np.nan) - base_roi.get("roi_ceil", np.nan)
        cent = dd - pt
        p = 2 * min((np.sum(cent >= abs(pt)) + 1) / (B + 1), (np.sum(cent <= -abs(pt)) + 1) / (B + 1))
        return [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))], float(min(1, p)), float(pt)
    dg, pg, pt = droi(gid); dd_, pd_, _ = droi(date)
    res = {
        "label": label, "n": int(len(df)), "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique()),
        "vetoed_n": int(veto.sum()), "retained_n": int((~veto).sum()),
        "flagged_markets": sorted(flags.keys()),
        "baseline_prob": score_block(y, p_base, gid, date),
        "policy_prob": score_block(y, p_pol, gid, date),
        "delta_policy_minus_baseline": delta_block(y, p_pol, p_base, gid, date),
        "baseline_bet_all": base_roi, "policy_retained": pol_roi,
        "vetoed_legs": roi_block(y, ask, veto, gid, date) if veto.any() else {"n_selected": 0},
        "d_roi_ceil": pt, "d_roi_ceil_game_ci": dg, "d_roi_ceil_date_ci": dd_, "d_roi_game_p": pg, "d_roi_date_p": pd_,
    }
    if veto.any():
        res["vetoed_hit"] = float(y[veto].mean()); res["vetoed_mean_base_p"] = float(np.asarray(p_base)[veto].mean())
        res["retained_hit"] = float(y[~veto].mean()) if (~veto).any() else None
    return res


def part_a_fbq326(ft):
    out = {}
    hist = load_hist_high_tail()
    out["historical_high_tail_no"] = {
        "n": int(len(hist)),
        "by_sport": {s: {"n": int(len(g)), "ask_eq_fair_frac": float(np.mean(np.isclose(g["ask"], g["fair"]))),
                         "mean_ask": float(g["ask"].mean()), "mean_fair": float(g["fair"].mean()), "hit": float(g["hit"].mean())}
                     for s, g in hist.groupby("sport")},
        "price_source": hist["price_source"].value_counts().to_dict(),
    }
    flags3 = fit_market_veto(hist)
    out["f3_train_market_flags_recomputed"] = flags3
    # reproduce their F3 on their parquet (zero refit)
    fw = pd.read_parquet(ROOT / "research/freebuff_runs/fs_parlay_forward_legs.parquet")
    fw["date"] = fw["date"].astype(str).str[:10]
    fw = fw[(fw["side"].astype(str).str.upper() == "NO") & fw["fair"].notna() & fw["hit"].notna() & fw["ask"].notna()]
    fw = fw[(fw["fair"] >= 0.8) & (fw["fair"] <= 1.0) & (fw["ask"] > 0) & (fw["ask"] < 1)]
    fw = fw[~fw["date"].str[-5:].isin(["11-28", "11-29"])].copy()
    fmap = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}, "NCAAB": {"game": "moneyline"},
            "NHL": {"points": "player_points", "assists": "player_assists", "goals": "player_goals"}}
    fw["market_mapped"] = [fmap.get(s, {}).get(m, m) for s, m in zip(fw["sport"].astype(str), fw["market"].astype(str))]
    fw["y"] = fw["hit"].astype(float)
    out["their_f3_parquet"] = {
        "n": int(len(fw)), "date_min": fw["date"].min(), "date_max": fw["date"].max(),
        "ask_eq_fair_frac": float(np.mean(np.isclose(fw["ask"], fw["fair"]))),
        "by_sport": fw.groupby("sport").size().to_dict(),
        "eval_fair_baseline": veto_eval(fw, fw["fair"].to_numpy(float), flags3, (fw["sport"] + ":" + fw["gid"].astype(str)).to_numpy(), fw["date"].to_numpy(), "their F3 parquet, baseline=fair"),
    }
    dec = fw[fw["date"] >= "2026-12-03"]
    out["their_f3_parquet_dec3plus"] = veto_eval(dec, dec["fair"].to_numpy(float), flags3, (dec["sport"] + ":" + dec["gid"].astype(str)).to_numpy(), dec["date"].to_numpy(), "their F3 parquet Dec 3-16")

    # clean shadow on forward_tracker Dec 3-22
    no = ft[(ft["side"] == "NO") & (ft["ask"] >= 0.80)].copy()
    no["market_mapped"] = [MAP326.get(m, m) if sp == "NBA" else m for sp, m in zip(no["sport"].astype(str), no["market"].astype(str))]
    gid = no["gid"].to_numpy(); date = no["date"].to_numpy()
    out["tracker_slice"] = {"rule": "forward_tracker last pre-tip snapshot per (ticker, side); side NO; ask >= 0.80; tip date Dec 3-22",
                            "n": int(len(no)), "by_sport_market": no.groupby(["sport", "market_mapped"]).size().to_dict().__repr__(),
                            "note": "tracker logs only legs with max(model_p, cal_p) >= 0.70, so this is a selected high-confidence subset"}
    res = {}
    res["baseline_ask_all_sports"] = veto_eval(no, no["ask"].to_numpy(float), flags3, gid, date, "tracker NO ask>=0.80, baseline prob = ask")
    res["baseline_cal_p_all_sports"] = veto_eval(no, no["cal_p"].fillna(no["ask"]).to_numpy(float), flags3, gid, date, "tracker, baseline prob = cal_p")
    res["baseline_model_p_all_sports"] = veto_eval(no, no["model_p"].fillna(no["ask"]).to_numpy(float), flags3, gid, date, "tracker, baseline prob = model_p")
    nba = no[no["sport"] == "NBA"]
    res["baseline_ask_nba_only"] = veto_eval(nba, nba["ask"].to_numpy(float), flags3, nba["gid"].to_numpy(), nba["date"].to_numpy(), "tracker NBA NO ask>=0.80 (training universe is 99.7% NBA), baseline=ask")
    res["baseline_cal_p_nba_only"] = veto_eval(nba, nba["cal_p"].fillna(nba["ask"]).to_numpy(float), flags3, nba["gid"].to_numpy(), nba["date"].to_numpy(), "tracker NBA, baseline=cal_p")
    # per market calibration on the tracker slice
    res["tracker_by_market"] = {f"{s}|{m}": {"n": int(len(g)), "ask": float(g["ask"].mean()), "hit": float(g["y"].mean()),
                                            "err_hit_minus_ask_pp": float(100 * (g["y"] - g["ask"]).mean()),
                                            "err_game_ci": boot_mean((g["y"] - g["ask"]).to_numpy(), g["gid"].to_numpy())["ci95"],
                                            "flagged_by_veto_market": m in flags3}
                                for (s, m), g in no.groupby(["sport", "market_mapped"])}
    # walk-forward variant: flags refit including their F3 parquet Nov rows? not needed; add alternative threshold check
    out["tracker_results"] = res
    return out
