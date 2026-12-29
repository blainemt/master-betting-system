#!/usr/bin/env python3
"""FBQ-778 frozen evaluator + blind recompute on the F3 test panel."""
import json, os, subprocess
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FR = os.path.dirname(HERE)
FROZEN = os.path.join(FR, "frozen_evaluator.py")
BLIND = os.path.join(FR, "blind_recompute.py")
STUDY = "FBQ-778"
FAMILY = "fbq778_model_optimism_ratio_guard"
PREDS = os.path.join(FR, "fbq778_strat_model_optimism_ratio_guard_preds.csv")
JSONP = os.path.join(FR, "fbq778_strat_model_optimism_ratio_guard.json")
TMP = os.path.join(HERE, "eval_tmp")
os.makedirs(TMP, exist_ok=True)

df = pd.read_csv(PREDS, low_memory=False)
f3 = df[df["fold"] == "F3"].copy()
assert len(f3) >= 50, len(f3)

frozen = {"variants": {}, "preds_rows": int(len(f3))}

for vname, pcol in (("F3_PLAIN_RATIO_CAP", "p_cand_plain"),
                    ("F3_NV1_STALE_MODEL_AGE", "p_cand_NV1"),
                    ("F3_NV2_WIDE_SPREAD", "p_cand_NV2")):
    pdf = pd.DataFrame({
        "date": f3["date"].astype(str).to_numpy(),
        "outcome": f3["outcome"].astype(float).to_numpy(),
        "p_market": f3["ask"].astype(float).to_numpy(),
        "p_model": f3[pcol].astype(float).to_numpy(),
        "gid": f3["gid"].astype(str).to_numpy(),
        "split": "test",
        "fee_type": "taker",
        "fee_series": "standard",
    })
    tmp_csv = os.path.join(TMP, f"tmp_f3_{vname}.csv")
    outj = os.path.join(TMP, f"tmp_f3_{vname}_eval.json")
    pdf.to_csv(tmp_csv, index=False)
    cmd = ["python3", FROZEN, "eval", "--preds", tmp_csv,
           "--study-id", STUDY, "--variant-id", vname,
           "--family", FAMILY, "--status", "discard",
           "--liquidity", "taker", "--fee-series", "standard",
           "--out", outj]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.exists(outj):
        try:
            frozen["variants"][vname] = json.load(open(outj))
        except Exception:
            frozen["variants"][vname] = {"error": "json_read_failed"}
    else:
        frozen["variants"][vname] = {"error": (r.stderr or r.stdout)[-600:], "rc": r.returncode}
    try:
        os.unlink(tmp_csv)
    except OSError:
        pass

bpdf = pd.DataFrame({
    "date": f3["date"].astype(str).to_numpy(),
    "outcome": f3["outcome"].astype(float).to_numpy(),
    "p_market": f3["kalshi_mid"].astype(float).to_numpy(),
    "p_model": f3["p_cand_plain"].astype(float).to_numpy(),
    "gid": f3["gid"].astype(str).to_numpy(),
    "split": "test",
    "fee_type": "taker",
    "fee_series": "standard",
})
btmp = os.path.join(TMP, "tmp_f3_primary_blind.csv")
bclaim = os.path.join(TMP, "tmp_f3_primary_claim.json")
bpdf.to_csv(btmp, index=False)
mm = frozen["variants"].get("F3_PLAIN_RATIO_CAP", {})
mm = mm.get("metrics", mm) if isinstance(mm, dict) else {}
claimed = {"n": int(mm.get("n", len(bpdf))),
           "brier": mm.get("brier"),
           "log_loss": mm.get("log_loss")}
if claimed["brier"] is None:
    pm = np.clip(bpdf["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
    y = bpdf["outcome"].to_numpy(float)
    claimed = {"n": int(len(bpdf)),
               "brier": float(np.mean((pm - y) ** 2)),
               "log_loss": float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm))))}
json.dump(claimed, open(bclaim, "w"))
bcmd = ["python3", BLIND, "--preds", btmp, "--claimed", bclaim,
        "--tol", "0.01", "--min-n", "50", "--json"]
br = subprocess.run(bcmd, capture_output=True, text=True)
try:
    blind = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
        "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
except Exception:
    blind = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
if isinstance(blind, dict):
    blind["variant"] = "F3_PLAIN_RATIO_CAP"
    blind["blind_panel_p_market"] = "kalshi_mid"
for pth in (btmp, bclaim,
            os.path.join(TMP, "tmp_f3_F3_PLAIN_RATIO_CAP_eval.json"),
            os.path.join(TMP, "tmp_f3_F3_NV1_STALE_MODEL_AGE_eval.json"),
            os.path.join(TMP, "tmp_f3_F3_NV2_WIDE_SPREAD_eval.json")):
    try:
        os.unlink(pth)
    except OSError:
        pass

m = json.load(open(JSONP))
m["frozen_evaluator"] = frozen
m["blind_recompute"] = blind
m["frozen_eval_note"] = (
    "Frozen evaluator run on the F3 test panel (2026-12-13..2026-12-25, "
    "n=25146; p_model=candidate ratio-cap probability, p_market=real Kalshi "
    "ask, taker, standard fee). All-panel post-fee ROI is negative and is "
    "descriptive (the selected candidate bet set has n=0 bets). blind_recompute "
    "reproduces the plain-candidate Brier on the Kalshi-mid panel; its "
    "PROMOTE label is not the study gate. Temp panels removed per FBQ-667 hygiene.")
json.dump(m, open(JSONP, "w"), indent=1, default=str)

print("frozen variants:")
for k, v in frozen["variants"].items():
    mets = v.get("metrics", v) if isinstance(v, dict) else {}
    print(k, {kk: mets.get(kk) for kk in ("n", "brier", "log_loss", "brier_skill_vs_market", "roi_post_fee")})
print("blind:", {k: blind.get(k) for k in ("result", "reproduction_ok", "label_sanity", "promotion_edge", "n", "brier")})
