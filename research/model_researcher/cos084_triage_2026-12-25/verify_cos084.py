"""CoS-084 triage verification: FBQ-568 vs 1-param side-intercept and Kalshi mid; XRES null summary.
Read-only inputs (parquet/json). No SQLite opened. Paper-only."""
import json, hashlib
import numpy as np, pandas as pd
from scipy.optimize import minimize_scalar

D = "research/model_researcher/cos084_triage_2026-12-25/"
J568 = "research/freebuff_runs/fbq568_ml_discrete_count_hurdle_kelly_low_count_props.json"
ev = pd.read_parquet(D + "fbq568_hist_events_rebuild.parquet")
f3 = pd.read_parquet(D + "fbq568_f3_panel_rebuild.parquet")
j = json.load(open(J568))
V = j["study"]["variants"]
hm = {(r["fold"], r["group"]): r for r in j["hist_models"]}

def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-z))
def ll(y, p):
    p = np.clip(p, 1e-12, 1 - 1e-12); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def fitc(e):
    y = np.concatenate([e.y_yes.values, 1 - e.y_yes.values])
    s = np.concatenate([np.ones(len(e)), -np.ones(len(e))])
    pm = np.concatenate([e.p_yes_mkt.values, 1 - e.p_yes_mkt.values])
    z = logit(pm)
    return float(minimize_scalar(lambda c: ll(y, sig(z + c * s)).mean(), bounds=(-2, 2), method="bounded").x)

def boot(delta, cl, B=2000, seed=84):
    rng = np.random.default_rng(seed)
    u, inv = np.unique(cl, return_inverse=True)
    sums = np.bincount(inv, weights=delta); cnt = np.bincount(inv)
    out = np.empty(B)
    for b in range(B):
        k = rng.integers(0, len(u), len(u)); out[b] = sums[k].sum() / cnt[k].sum()
    p = 2 * min((out >= 0).mean(), (out <= 0).mean())
    return [round(float(x), 6) for x in np.percentile(out, [2.5, 97.5])], round(float(min(1, p)), 4)

res = {"task": "CoS-084 triage", "live_wiring": False, "fbq568": {}, "xres_live": {}}

# F1/F2: 1-parameter global side-intercept, fitted on train log-loss, scored on paired YES/NO sides
hist = []
for fn, (tr, te) in {"F1": (["2023-24"], "2024-25"), "F2": (["2023-24", "2024-25"], "2025-26")}.items():
    Etr = ev[ev.season_label.isin(tr)]; Ete = ev[ev.season_label == te]
    cg = fitc(Etr)
    for gname in ["POOLED_LOWCOUNT"] + sorted(ev.group.unique()):
        b = Ete if gname == "POOLED_LOWCOUNT" else Ete[Ete.group == gname]
        y = np.concatenate([b.y_yes.values, 1 - b.y_yes.values])
        s = np.concatenate([np.ones(len(b)), -np.ones(len(b))])
        pm = np.concatenate([b.p_yes_mkt.values, 1 - b.p_yes_mkt.values])
        p = sig(logit(pm) + cg * s)
        r = hm[(fn, gname)]
        best = min(V, key=lambda v: r[v + "_delta_brier"])
        bestll = min(V, key=lambda v: r[v + "_delta_log_loss"])
        pc = [x["model"] for x in j["verdict"]["hist_pass_cells"] if x["group"] == gname]
        dB1 = float(((y - p) ** 2).mean() - ((y - pm) ** 2).mean())
        dL1 = float(ll(y, p).mean() - ll(y, pm).mean())
        row = dict(fold=fn, group=gname, n_sides=int(len(y)), n_sides_json=r["n_test"],
                   base_brier=round(float(((y - pm) ** 2).mean()), 6), base_brier_json=r["base_brier"],
                   c_global_train=round(cg, 5), one_param_dBrier=round(dB1, 6), one_param_dLL=round(dL1, 6),
                   best_fbq568_model=best, best_fbq568_dBrier=r[best + "_delta_brier"],
                   best_fbq568_dLL_model=bestll, best_fbq568_dLL=r[bestll + "_delta_log_loss"],
                   pass_cells_in_group=pc)
        if pc:
            bm = min(pc, key=lambda v: r[v + "_delta_brier"])
            row["best_pass_cell_model"] = bm
            row["best_pass_cell_dBrier"] = r[bm + "_delta_brier"]
            row["best_pass_cell_beats_1param"] = bool(r[bm + "_delta_brier"] < dB1)
        row["best_fbq568_beats_1param_brier"] = bool(r[best + "_delta_brier"] < dB1)
        hist.append(row)
res["fbq568"]["hist_f1f2_vs_1param"] = hist

# F3 calibration vs Kalshi mid (from FBQ-568 JSON, panel n reproduced)
cal = j["f3_calibration"]
res["fbq568"]["f3_panel_rebuild"] = dict(rows=int(len(f3)), dates=int(f3.date.nunique()),
    groups={k: int(v) for k, v in f3.group.value_counts().items()},
    mid_brier_all=round(float(((f3.y - f3.p_market) ** 2).mean()), 6))
res["fbq568"]["f3_calibration_cells"] = len(cal)
res["fbq568"]["f3_calibration_cells_beating_mid_point"] = int(sum(1 for r in cal if r["delta_brier"] < 0))
res["fbq568"]["f3_calibration_cells_beating_mid_logloss_point"] = int(sum(1 for r in cal if r["delta_log_loss"] < 0))
t = [x for x in j["tests"] if x["part"] == "f3_calib"]
res["fbq568"]["f3_calib_tests"] = len(t)
res["fbq568"]["f3_calib_tests_negative_point"] = int(sum(1 for x in t if x["point"] < 0))
res["fbq568"]["f3_calib_best_by_cell"] = {
    c: min([r for r in cal if r["cell"] == c], key=lambda r: r["delta_brier"]) for c in sorted(set(r["cell"] for r in cal))}

# 1-param side-shift (fit on all 2023-26 historical, the F3 training window) applied to F3 Kalshi mid
Eall = ev[ev.season_label.isin(["2023-24", "2024-25", "2025-26"])]
cg = fitc(Eall)
f3rows = []
for cell in ["ALL_LOWCOUNT", "NBA_PROP_tpm", "NHL_PROP_points"]:
    sub = f3 if cell == "ALL_LOWCOUNT" else f3[f3.group == cell]
    y = sub.y.values; pm = sub.p_market.values; s = sub.side_sign.values
    p = sig(logit(pm) + cg * s)
    dB = (y - p) ** 2 - (y - pm) ** 2
    cid, pd_ = boot(dB, sub.date.astype(str).values); cig, pg = boot(dB, sub.gid.astype(str).values)
    best = min([r for r in cal if r["cell"] == cell], key=lambda r: r["delta_brier"])
    side_bias = {k: round(float((x.y - x.p_market).mean()), 5) for k, x in sub.groupby("side_l")}
    f3rows.append(dict(cell=cell, c_global_hist=round(cg, 5), n=int(len(sub)), dates=int(sub.date.nunique()),
                       one_param_dBrier_vs_mid=round(float(dB.mean()), 6),
                       one_param_dLL_vs_mid=round(float((ll(y, p) - ll(y, pm)).mean()), 6),
                       ci_date=cid, p_date=pd_, ci_gid=cig, p_gid=pg,
                       best_fbq568_model=best["model"], best_fbq568_dBrier=best["delta_brier"],
                       mean_y_minus_mid_by_side=side_bias))
res["fbq568"]["f3_1param_vs_mid"] = f3rows
res["fbq568"]["hist_nba_tpm_no_hit_minus_fair_by_season"] = {
    s: round(float(((1 - e.y_yes) - (1 - e.p_yes_mkt)).mean()), 5)
    for s, e in ev[ev.group == "NBA_PROP_tpm"].groupby("season_label")}

# F3 taker
arms = [a for a in j["f3_taker_arms"] if a.get("roi_post_fee") is not None]
srt = sorted(arms, key=lambda a: -a["roi_post_fee"])
roi_tests = [x for x in j["tests"] if x["part"] == "f3_roi"]
res["fbq568"]["f3_taker"] = dict(
    arms_total=len(j["f3_taker_arms"]), arms_scored=len(arms),
    arms_too_few=int(sum(1 for a in j["f3_taker_arms"] if a.get("status") == "too_few")),
    arms_positive_roi=int(sum(1 for a in arms if a["roi_post_fee"] > 0)),
    arms_dates_ge15=int(sum(1 for a in arms if a["dates"] >= 15)),
    arms_dates_ge15_positive=int(sum(1 for a in arms if a["dates"] >= 15 and a["roi_post_fee"] > 0)),
    top3=srt[:3],
    f3_roi_pass_arms=j["verdict"]["f3_roi_pass_arms"],
    f3_roi_tests=len(roi_tests),
    f3_roi_tests_positive=int(sum(1 for x in roi_tests if x["point"] > 0)),
    f3_roi_tests_bh_le05_and_negative=int(sum(1 for x in roi_tests if x["bh_q"] <= 0.05 and x["point"] < 0)),
    min_holm_p_all_tests=min(x["holm_p"] for x in j["tests"]),
    holm_le05_all=int(sum(1 for x in j["tests"] if x["holm_p"] <= 0.05)),
    multiplicity=j["multiplicity"],
    frozen_evaluator=j["frozen_evaluator"]["metrics"],
    frozen_blind=j["frozen_evaluator"]["blind"],
)
res["fbq568"]["verdict_self_reported"] = {k: j["verdict"][k] for k in ["verdict", "EDGE", "DEPLOYABLE_FIX", "hist_pass"]}
res["fbq568"]["gate_definitions"] = j["verdict"]["gate_definitions"]

# XRES
x = json.load(open("research/freebuff_runs/xres_live_2136465547822838217_stick_or_switch_gate.json"))
v = json.load(open(D + "verify_xres_null.json"))
res["xres_live"]["claimed_k25"] = {m: x["module3_null_replay_fwer"]["by_k"]["25"][m]["fwer"] for m in x["module3_null_replay_fwer"]["by_k"]["25"]}
res["xres_live"]["reproduced_iid_k25"] = v["iid_repro_k25"]
res["xres_live"]["block_signflip_k25"] = v["block_null_k25"]
res["xres_live"]["pool"] = dict(size=v["pool_size"], sd=v["pool_sd"])
res["xres_live"]["lag_acf"] = v["acf"]
res["xres_live"]["candidate_replay_summary"] = x["recent_candidate_replay_audit"]["summary"]
res["xres_live"]["power_rows"] = x["power_curve_minimum_detectable_edge"].get("rows") or x["power_curve_minimum_detectable_edge"]
res["xres_live"]["EDGE"] = x["EDGE"]; res["xres_live"]["DEPLOYABLE_FIX"] = x["DEPLOYABLE_FIX"]
res["xres_live"]["verdict_label"] = x["verdict_label"]
json.dump(res, open(D + "results.json", "w"), indent=1, default=float)
print(json.dumps(res["fbq568"]["hist_f1f2_vs_1param"], indent=0, default=float))
print(json.dumps(res["fbq568"]["f3_1param_vs_mid"], default=float))
print(json.dumps({k: res["fbq568"][k] for k in ["f3_panel_rebuild", "f3_calibration_cells", "f3_calibration_cells_beating_mid_point", "f3_calibration_cells_beating_mid_logloss_point", "f3_calib_tests_negative_point", "hist_nba_tpm_no_hit_minus_fair_by_season"]}, default=float))
print(json.dumps(res["fbq568"]["f3_taker"], default=float)[:2500])
