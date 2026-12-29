#!/usr/bin/env python3
"""Round 532 verification: independently recompute slice counts and headline metrics from raw forward_tracker files."""
import json, collections, pathlib, sys

ROOT = pathlib.Path("/workspace/master-betting")
OUT = ROOT / "research/model_continuous/round_532"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))

import numpy as np
from engine import shadow_fixes as sf
import look_ledger as ll

res = {}
badr = 0
with (ROOT / "research/forward_tracker/results.jsonl").open() as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            badr += 1
            continue
        if r.get("result") in ("yes", "no") and r.get("ticker"):
            res[r["ticker"]] = r["result"]

latest = {}
badl = 0
with (ROOT / "research/forward_tracker/log.jsonl").open() as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            badl += 1
            continue
        src = str(r.get("src") or "")
        if src.startswith("import"):
            continue
        t = r.get("ticker")
        if not t or t not in res:
            continue
        side = str(r.get("side") or "").lower()
        if side not in ("yes", "no"):
            continue
        ask = r.get("ask")
        mp = r.get("model_p")
        if ask is None or mp is None:
            continue
        try:
            ask_f = float(ask)
            mp_f = float(mp)
        except Exception:
            continue
        if not (0.0 < ask_f < 1.0 and 0.0 < mp_f < 1.0):
            continue
        la = str(r.get("logged_at") or "")
        tip = str(r.get("tip") or "")
        if tip and la and la > tip:
            continue
        key = (t, side)
        prev = latest.get(key)
        if prev is None or la >= str(prev.get("logged_at") or ""):
            latest[key] = r

rows = []
for (t, side), r in latest.items():
    date = str(r.get("tip") or r.get("logged_at") or "")[:10]
    if date != "2026-12-25":
        continue
    rows.append((date, str(r.get("sport") or "").lower(), str(r.get("market") or "").lower(),
                 t, side, r, res[t]))

d = json.load((OUT / "shadow_fixes_post_dec25_result.json").open())
meta = d["data_meta"]
games = {str(x[5].get("game_id") or x[5].get("event") or x[3]) for x in rows}

def roi(y, ask):
    ask = np.asarray(ask, float); y = np.asarray(y, float)
    fee = np.ceil(7.0 * ask * (1.0 - ask) - 1e-12) / 100.0
    return float(np.sum(y - ask - fee) / np.sum(ask + fee))

def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))

checks = {
    "slice_legs": {"recomputed": len(rows), "json": meta["unique_dedup_pretip_legs"]},
    "slice_dates": {"recomputed": sorted(collections.Counter(x[0] for x in rows).items())},
    "slice_sports": {"recomputed": dict(collections.Counter(x[1] for x in rows))},
    "slice_games": {"recomputed": len(games)},
    "bad_results_lines": {"recomputed": badr, "json": meta["results_bad_lines_skipped"]},
    "bad_log_lines": {"recomputed": badl, "json": meta["log_bad_lines_skipped"]},
}

# Overall slice metrics (all NBA legs, same as fbq029 nba n)
y_all = [1.0 if x[6] == x[4] else 0.0 for x in rows]
ask_all = [float(x[5]["ask"]) for x in rows]
checks["overall"] = {
    "n": len(rows),
    "hit_recomputed": round(float(np.mean(y_all)), 6),
    "hit_json": d["fbq029_dec2026_real_ask"]["nba"]["hit"],
    "mean_ask_recomputed": round(float(np.mean(ask_all)), 6),
    "mean_ask_json": d["fbq029_dec2026_real_ask"]["nba"]["mean_ask"],
    "roi_ceil_recomputed": round(roi(y_all, ask_all), 6),
    "roi_ceil_json": d["fbq029_dec2026_real_ask"]["nba"]["roi_kalshi_ceil"],
}

# FBQ-188 pooled 80-99 recompute
b80 = [x for x in rows if 0.80 <= float(x[5]["model_p"]) <= 0.99]
y = [1.0 if x[6] == x[4] else 0.0 for x in b80]
pm = [float(x[5]["model_p"]) for x in b80]
ps = [float(sf.fbq188_fbq202_priorfit_transfer_shadow(float(x[5]["model_p"]), sport=x[1], ask=float(x[5]["ask"]))) for x in b80]
ask = [float(x[5]["ask"]) for x in b80]
checks["fbq188_pooled"] = {
    "n": len(b80),
    "n_json": d["fbq188_fbq202_dec2026_real_ask"]["pooled"]["n"],
    "dBrier_recomputed": brier(y, ps) - brier(y, pm),
    "dBrier_json": d["fbq188_fbq202_dec2026_real_ask"]["pooled"]["dBrier_vs_model"],
    "roi_ceil_recomputed": roi(y, ask),
    "roi_ceil_json": d["fbq188_fbq202_dec2026_real_ask"]["pooled"]["roi_kalshi_ceil"],
}

# GH-010 NCAAB: 0 rows on all-NBA slice
checks["gh010_ncaab"] = {
    "ncaab_rows": sum(1 for x in rows if x[1] == "ncaab"),
    "json_keys": sorted(d["gh010_dec2026_ncaab_real_ask"].keys()),
}

# FBQ-191 veto kept/vetoed
pm_all = np.array([float(x[5]["model_p"]) for x in rows])
v = sf.fbq191_adverse_selection_veto(pm_all, np.asarray(ask_all), max_positive_gap=0.05)
checks["fbq191"] = {
    "n_kept_recomputed": int(np.sum(v["keep"])),
    "n_kept_json": d["fbq191_dec2026_adverse_selection_veto"]["pooled"]["n_kept"],
    "n_vetoed_recomputed": int(np.sum(v["vetoed"])),
    "n_vetoed_json": d["fbq191_dec2026_adverse_selection_veto"]["pooled"]["n_vetoed"],
}

# GH-008 gated counts
g = d["gh008_dec2026_real_ask"]["ast_reb_pooled"]
checks["gh008_gates"] = {
    "p095_all_n": g["p_0.95_1.00"]["all"]["n"],
    "p095_gated_ceil": g["p_0.95_1.00"]["gated_ceil"]["n"],
    "p090_095_all_n": g["p_0.90_0.95"]["all"]["n"],
    "p090_095_gated_ceil": g["p_0.90_0.95"]["gated_ceil"]["n"],
    "p090_095_gated_cont": g["p_0.90_0.95"]["gated_cont"]["n"],
}

# Overlap checks by date construction: new slice is 2026-12-25; prior panels are Dec 3-18 (MR-60), Dec 19-22 (round 510), Dec 23 (round 521)
checks["overlap_with_MR60_panel"] = 0 if meta["date_min"] == "2026-12-25" else None
checks["overlap_with_round510_panel"] = 0 if meta["date_min"] == "2026-12-25" else None
checks["overlap_with_round521_panel"] = 0 if meta["date_min"] == "2026-12-25" else None

# Look ledger registration check
lrows = [r for r in ll._read() if r["sample_id"] == "shadow_fixes_post_dec25_2026"]
checks["look_ledger"] = {
    "n_rows": len(lrows),
    "rounds": sorted(set(r["round"] for r in lrows)),
    "variants": sorted(r["variant"] for r in lrows),
    "fbq188_effect": next((r["effect"] for r in lrows if r["variant"] == "fbq188_pooled_p080_099_dBrier_vs_model"), None),
    "gh010_n": next((r["n"] for r in lrows if r["variant"] == "gh010_ncaab_p080_dBrier_vs_model"), None),
}

ok = (
    checks["slice_legs"]["recomputed"] == checks["slice_legs"]["json"] == 725
    and checks["slice_dates"]["recomputed"] == [("2026-12-25", 725)]
    and checks["slice_sports"]["recomputed"] == {"nba": 725}
    and checks["slice_games"]["recomputed"] == 5
    and checks["bad_results_lines"]["recomputed"] == checks["bad_results_lines"]["json"] == 0
    and checks["bad_log_lines"]["recomputed"] == checks["bad_log_lines"]["json"] == 0
    and abs(checks["overall"]["hit_recomputed"] - checks["overall"]["hit_json"]) < 1e-6
    and abs(checks["overall"]["mean_ask_recomputed"] - checks["overall"]["mean_ask_json"]) < 1e-6
    and abs(checks["overall"]["roi_ceil_recomputed"] - checks["overall"]["roi_ceil_json"]) < 1e-5
    and checks["fbq188_pooled"]["n"] == checks["fbq188_pooled"]["n_json"] == 386
    and abs(checks["fbq188_pooled"]["dBrier_recomputed"] - checks["fbq188_pooled"]["dBrier_json"]) < 1e-5
    and abs(checks["fbq188_pooled"]["roi_ceil_recomputed"] - checks["fbq188_pooled"]["roi_ceil_json"]) < 1e-5
    and checks["gh010_ncaab"]["ncaab_rows"] == 0
    and checks["gh010_ncaab"]["json_keys"] == []
    and checks["fbq191"]["n_kept_recomputed"] == checks["fbq191"]["n_kept_json"] == 638
    and checks["fbq191"]["n_vetoed_recomputed"] == checks["fbq191"]["n_vetoed_json"] == 87
    and checks["gh008_gates"]["p095_all_n"] == 0
    and checks["gh008_gates"]["p090_095_all_n"] == 65
    and checks["gh008_gates"]["p090_095_gated_ceil"] == 0
    and checks["overlap_with_MR60_panel"] == 0
    and checks["overlap_with_round510_panel"] == 0
    and checks["overlap_with_round521_panel"] == 0
    and checks["look_ledger"]["n_rows"] == 3
    and checks["look_ledger"]["rounds"] == ["532"]
    and abs(checks["look_ledger"]["fbq188_effect"] - 0.001484) < 1e-9
    and checks["look_ledger"]["gh010_n"] == 0
)
checks["all_pass"] = bool(ok)
(OUT / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
print(json.dumps(checks, indent=2))
assert ok
