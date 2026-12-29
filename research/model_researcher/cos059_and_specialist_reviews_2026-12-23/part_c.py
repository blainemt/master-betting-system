from audit_common import *
from audit_common import ROOT, HERE
import numpy as np, pandas as pd, json, sqlite3, sys

# ============================================================================
# PART C: NFL Specialist fix
# ============================================================================
def sunday_week(s):
    d = pd.to_datetime(s)
    return (d + pd.to_timedelta((6 - d.dt.weekday) % 7, unit="D")).where(d.dt.weekday != 0, d - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")


def nfl_rows():
    from scripts.model_reliability import model_source
    c = sqlite3.connect(f"file:{ROOT}/data/master.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
    seen = {}
    for r in c.execute("""SELECT p.*, e.start_utc AS est FROM pick_log p JOIN events e USING(event_id)
            WHERE p.result IN ('win','loss') AND p.model_prob IS NOT NULL AND p.shown_at < e.start_utc
            AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' AND p.selection IN ('over','under') ORDER BY p.shown_at, p.id"""):
        if r["league"] != "nfl" or not model_source(r):
            continue
        k = (r["event_id"], r["player"] or "", r["market"], r["selection"], r["line"])
        if k in seen:
            continue
        m = r["market_nv"] if r["market_nv"] is not None else r["fair_prob"]
        d = dict(r); d["m"] = m if m is not None and 0 < m < 1 else None
        d["y"] = int(r["result"] == "win")
        d["slate"] = pd.Timestamp(r["est"]).tz_convert("America/Los_Angeles").date().isoformat()
        seen[k] = d
    latest = c.execute("select max(e.start_utc) from pick_log p join events e using(event_id) where p.league='nfl' and p.result in ('win','loss') and p.model_prob is not null").fetchone()[0]
    c.close()
    D = pd.DataFrame(list(seen.values()))
    D["mkt"] = D["m"].where(D["m"].notna(), D["venue_implied"])
    D["week"] = sunday_week(D["slate"])
    D["p"] = D["model_prob"].astype(float)
    D["gid"] = D["event_id"].astype(str)
    return D, latest


def part_c():
    from sklearn.linear_model import LogisticRegression
    out = {}
    D, latest = nfl_rows()
    out["graded_nfl_model_rows_latest_start_utc"] = latest
    p = D["p"].to_numpy(); y = D["y"].to_numpy(float)
    buckets = {}
    for lab, lo, hi in [("80-90", .8, .9), ("90-95", .9, .95), ("95+", .95, 1.01), ("80+", .8, 1.01)]:
        m = (p >= lo) & (p < hi)
        buckets[lab] = {"n": int(m.sum()), "mean_raw": float(p[m].mean()), "hit": float(y[m].mean()), "gap_pp": float(100 * (y[m].mean() - p[m].mean()))}
    out["nightly_set"] = {"n": int(len(D)), "slates": [D["slate"].min(), D["slate"].max()], "buckets": buckets,
                          "venues_80plus": D[p >= .8]["venue"].value_counts().to_dict(),
                          "cal_p_mean_80plus": float(D.loc[p >= .8, "cal_p"].mean())}
    h = D[p >= .8].copy()
    for col in ["venue", "selection"]:
        out["nightly_set"]["by_" + col + "_80plus"] = {str(k): {"n": int(len(g)), "hit": float(g["y"].mean()), "raw": float(g["p"].mean())} for k, g in h.groupby(col)}
    gap = h["p"] - h["mkt"]
    sep = {}
    for lab, mm in [("<=0", gap <= 0), ("0-10", (gap > 0) & (gap <= .1)), ("10-20", (gap > .1) & (gap <= .2)),
                    ("20-30", (gap > .2) & (gap <= .3)), (">30", gap > .3), ("no_market", gap.isna())]:
        if mm.sum():
            sep[lab] = {"n": int(mm.sum()), "hit": float(h.loc[mm, "y"].mean()), "raw": float(h.loc[mm, "p"].mean()),
                        "hit_game_ci": boot_mean(h.loc[mm, "y"].to_numpy(float), h.loc[mm, "gid"].to_numpy())["ci95"]}
    out["nightly_set"]["raw_minus_market_80plus"] = sep
    # bug window
    shown = pd.to_datetime(h["shown_at"], utc=True, format="mixed").dt.tz_convert("America/Los_Angeles")
    bw = (shown >= pd.Timestamp("2026-11-12", tz="America/Los_Angeles")) & (shown < pd.Timestamp("2026-11-23 13:33", tz="America/Los_Angeles"))
    ex_total = float((h["p"] - h["y"]).sum())
    out["nightly_set"]["bug_window"] = {
        "in": {"n": int(bw.sum()), "hit": float(h.loc[bw, "y"].mean()), "raw": float(h.loc[bw, "p"].mean())},
        "out": {"n": int((~bw).sum()), "hit": float(h.loc[~bw, "y"].mean()), "raw": float(h.loc[~bw, "p"].mean())},
        "share_of_excess_misses_in_window": float((h.loc[bw, "p"] - h.loc[bw, "y"]).sum() / ex_total)}

    # independent weekly walk-forward re-implementation
    def logit(x):
        x = np.clip(x, 1e-6, 1 - 1e-6); return np.log(x / (1 - x))
    def fit_k(tr):
        t = tr[tr["mkt"].notna()]; best, bk = 1e9, 0.0
        for k in np.linspace(0, 1, 101):
            b = np.mean((t["mkt"] + k * (t["p"] - t["mkt"]) - t["y"]) ** 2)
            if b < best - 1e-12:
                best, bk = b, k
        return float(bk)
    D = D.reset_index(drop=True)
    for col in ["q_shrink", "q_platt", "q_market", "q_shrink_fixedk", "q_issuesbot"]:
        D[col] = np.nan
    ks = {}
    for wk in sorted(D["week"].unique()):
        tr = D[D["week"] < wk]; te = D[D["week"] == wk]; idx = te.index
        if len(tr) < 50:
            continue
        lr = LogisticRegression(C=1.0).fit(logit(tr["p"].to_numpy()).reshape(-1, 1), tr["y"].to_numpy())
        fb = lr.predict_proba(logit(te["p"].to_numpy()).reshape(-1, 1))[:, 1]
        has = te["mkt"].notna().to_numpy(); mk = te["mkt"].fillna(0.5).to_numpy()
        D.loc[idx, "q_market"] = np.where(has, mk, fb)
        D.loc[idx, "q_platt"] = fb
        if len(tr) < 300:
            continue
        k = fit_k(tr); ks[wk] = k
        D.loc[idx, "q_shrink"] = np.where(has, mk + k * (te["p"].to_numpy() - mk), fb)
        D.loc[idx, "q_shrink_fixedk"] = np.where(has, mk + 0.21 * (te["p"].to_numpy() - mk), fb)
        # Issues Bot nfl_props_fixed style: per-stat w, cap 0.75 / 0.70 Dabble, never > m + 0.10; no price -> excluded
        wmap = {"reception_yds": 0.3, "receptions": 0.37, "rush_yds": 0.21, "pass_yds": 0.45}
        stat = te["market"].str.replace("PROP:player_", "", regex=False)
        w = stat.map(wmap).fillna(0.21).to_numpy()
        q = mk + w * (te["p"].to_numpy() - mk)
        cap = np.where(te["venue"].astype(str).str.lower() == "dabble", 0.70, 0.75)
        q = np.minimum(np.minimum(q, cap), mk + 0.10)
        D.loc[idx, "q_issuesbot"] = np.where(has, q, np.nan)
    ev = D[(D["week"] >= "2026-11-08") & D["q_shrink"].notna()].copy()
    out["wf_k_by_week"] = ks
    res = {}
    yv = ev["y"].to_numpy(float)
    for col, lab in [("p", "raw"), ("q_market", "market_platt_fallback"), ("q_shrink", "shrink_to_market_wf_k"),
                     ("q_shrink_fixedk", "shrink_k0.21"), ("q_platt", "platt"), ("q_issuesbot", "issuesbot_fixed_priced_only")]:
        m = ev[col].notna().to_numpy()
        pp = ev.loc[m, col].to_numpy(float); yy = yv[m]
        hi = pp >= 0.8
        r = {"n": int(m.sum()), "brier": float(np.mean((pp - yy) ** 2)), "logloss": float(np.mean(ll_row(pp, yy))), "ece10": ece(pp, yy),
             "n_ge80": int(hi.sum()), "hit_ge80": float(yy[hi].mean()) if hi.sum() else None}
        if col != "p":
            r["d_brier_vs_raw"] = boot_mean((pp - yy) ** 2 - (ev.loc[m, "p"].to_numpy(float) - yy) ** 2, ev.loc[m, "gid"].to_numpy())
            r["d_brier_vs_raw_date_ci"] = boot_mean((pp - yy) ** 2 - (ev.loc[m, "p"].to_numpy(float) - yy) ** 2, ev.loc[m, "slate"].to_numpy())["ci95"]
        res[lab] = r
    pr = ev["mkt"].notna().to_numpy()
    res["priced_only"] = {lab: float(np.mean((ev.loc[pr, col].to_numpy(float) - yv[pr]) ** 2)) for col, lab in
                          [("p", "raw"), ("mkt", "market"), ("q_shrink", "shrink"), ("q_platt", "platt"), ("q_issuesbot", "issuesbot")]}
    res["priced_only"]["n"] = int(pr.sum())
    res["priced_only"]["d_brier_shrink_minus_market"] = boot_mean((ev.loc[pr, "q_shrink"].to_numpy(float) - yv[pr]) ** 2 - (ev.loc[pr, "mkt"].to_numpy(float) - yv[pr]) ** 2, ev.loc[pr, "gid"].to_numpy())
    res["n_eval"] = int(len(ev)); res["games"] = int(ev["gid"].nunique()); res["weeks"] = sorted(ev["week"].unique())
    # floor-cap version of spec step 3 on shrink
    q = ev["q_shrink"].to_numpy(float).copy()
    dab = ev["venue"].astype(str).str.lower().to_numpy() == "dabble"
    kal = ev["venue"].astype(str).str.lower().to_numpy() == "kalshi"
    q_cap = np.where(dab, np.minimum(q, 0.70), q)
    q_cap = np.where(kal, np.minimum(q_cap, 0.75), q_cap)
    q_cap = np.where(kal & ev["venue_implied"].notna().to_numpy(), np.minimum(q_cap, ev["venue_implied"].fillna(1).to_numpy(float)), q_cap)
    res["shrink_with_floor_caps"] = {"brier": float(np.mean((q_cap - yv) ** 2)), "n_ge80": int((q_cap >= .8).sum())}
    # disagreement flag on eval rows priced
    ev_p = ev[pr]
    fl = {}
    for lab, mm in [("raw<=market", ev_p["p"] <= ev_p["mkt"]), ("gap>10pp", ev_p["p"] - ev_p["mkt"] > .10), ("gap>30pp", ev_p["p"] - ev_p["mkt"] > .30)]:
        fl[lab] = {"n": int(mm.sum()), "hit": float(ev_p.loc[mm, "y"].mean()), "raw": float(ev_p.loc[mm, "p"].mean())}
    res["disagreement_eval_rows"] = fl
    # ROI at logged venue price for raw>=80 legs vs shrink>=80 (if any)
    hv = ev[(ev["p"] >= .8) & ev["venue_implied"].notna()]
    res["raw80plus_eval_roi_at_venue_price"] = roi_block(hv["y"].to_numpy(float), hv["venue_implied"].to_numpy(float), np.ones(len(hv), bool), hv["gid"].to_numpy(), hv["slate"].to_numpy())
    out["wf_eval"] = res
    # compare with saved specialist predictions
    try:
        w = pd.read_pickle(ROOT / "research/nfl_specialist/ns5_work/ns5_wf_preds.pkl")
        we = w[w["week"] >= "2026-11-08"]
        out["specialist_saved_preds"] = {c: float(np.mean((we[c] - we["y"]) ** 2)) for c in ["q_raw", "q_market", "q_shrink", "q_platt", "q_platt_side"]}
        out["specialist_saved_preds"]["n"] = int(len(we))
        out["specialist_saved_preds"]["ids_match_ours"] = int(len(set(we["id"]) & set(ev["id"])))
    except Exception as e:
        out["specialist_saved_preds"] = str(e)
    # floor / patch inspection
    lf = (ROOT / "engine/leg_floor.py").read_text()
    patch = (ROOT / "research/issues_bot/nfl_prop_calib_fix/leg_floor_nfl_props.patch").read_text()
    out["leg_floor_inspection"] = {
        "leg_floor_reads_raw_model_prob": "('model_probability', 'model_prob', 'model', 'model_p', 'hit_prob', 'p_model')" in lf,
        "leg_floor_mentions_nfl": "nfl" in lf.lower(),
        "patch_applied": "nfl_props_fixed_p" in lf,
        "patch_effect": "NFL prop legs use only 'nfl_props_fixed_p' (scripts/nfl_props_fixed.py) and fail closed if absent; it does not implement p_nfl, the separate shadow column, or the disagreement flag.",
        "patch_present": bool(patch),
    }
    try:
        chk = json.loads((ROOT / "data/raw/nfl_v2/INPUTS_CHECK.json").read_text())
        out["inputs_check"] = {"checked_at_utc": chk.get("checked_at"), "coverage": chk.get("coverage")}
    except Exception as e:
        out["inputs_check"] = str(e)
    return out
