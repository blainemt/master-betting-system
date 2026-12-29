#!/usr/bin/env python3
"""Round 521 verification: independently recompute slice counts and headline metrics from raw forward_tracker files."""
import json, collections, pathlib

ROOT = pathlib.Path("/workspace/master-betting")
OUT = ROOT / "research/model_continuous/round_521"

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
        if str(r.get("src") or "").startswith("import"):
            continue
        t = r.get("ticker")
        if not t or t not in res:
            continue
        side = str(r.get("side") or "").lower()
        if side not in ("yes", "no"):
            continue
        if r.get("ask") is None or r.get("model_p") is None:
            continue
        try:
            a, mp = float(r["ask"]), float(r["model_p"])
        except Exception:
            continue
        if not (0 < a < 1 and 0 < mp < 1):
            continue
        if r.get("tip") and r.get("logged_at") and str(r["logged_at"]) > str(r["tip"]):
            continue
        key = (t, side)
        prev = latest.get(key)
        if prev is None or str(r.get("logged_at") or "") >= str(prev.get("logged_at") or ""):
            latest[key] = r

rows = []
for (t, side), r in latest.items():
    date = str(r.get("tip") or r.get("logged_at") or "")[:10]
    if date != "2026-12-23":
        continue
    rows.append((date, str(r.get("sport") or "").lower(), str(r.get("market") or "").lower(), t, side, r, res[t]))

d = json.load((OUT / "shadow_fixes_post_dec23_result.json").open())
meta = d["data_meta"]

games = {str(x[5].get("game_id") or x[5].get("event") or x[3]) for x in rows}
checks = {
    "slice_legs": {"recomputed": len(rows), "json": meta["unique_dedup_pretip_legs"]},
    "slice_dates": {"recomputed": sorted(collections.Counter(x[0] for x in rows).items())},
    "slice_sports": {"recomputed": dict(collections.Counter(x[1] for x in rows))},
    "slice_games": {"recomputed": len(games)},
    "bad_results_lines": {"recomputed": badr, "json": meta["results_bad_lines_skipped"]},
    "bad_log_lines": {"recomputed": badl, "json": meta["log_bad_lines_skipped"]},
}
# Headline metric independent recompute: GH-010 uses shadow_fixes function; FBQ-188 same.
import sys
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf
import numpy as np

def roi(y, ask):
    ask = np.asarray(ask, float); y = np.asarray(y, float)
    fee = np.ceil(7.0 * ask * (1.0 - ask) - 1e-12) / 100.0
    return float(np.sum(y - ask - fee) / np.sum(ask + fee))

def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))

ncaab = [x for x in rows if x[1] == "ncaab" and float(x[5]["model_p"]) >= 0.80]
y = [1.0 if x[6] == x[4] else 0.0 for x in ncaab]
pm = [float(x[5]["model_p"]) for x in ncaab]
ps = [float(sf.gh010_ncaab_zero_refit_shadow(float(x[5]["model_p"]), market=x[2], ask=float(x[5]["ask"]))) for x in ncaab]
ask = [float(x[5]["ask"]) for x in ncaab]
checks["gh010_p080"] = {
    "n": len(ncaab),
    "dBrier_recomputed": brier(y, ps) - brier(y, pm),
    "json": d["gh010_dec2026_ncaab_real_ask"]["p>=0.80"]["dBrier_vs_model"],
    "roi_ceil_recomputed": roi(y, ask),
    "roi_ceil_json": d["gh010_dec2026_ncaab_real_ask"]["p>=0.80"]["roi_kalshi_ceil"],
}
b80 = [x for x in rows if 0.80 <= float(x[5]["model_p"]) <= 0.99]
y = [1.0 if x[6] == x[4] else 0.0 for x in b80]
pm = [float(x[5]["model_p"]) for x in b80]
ps = [float(sf.fbq188_fbq202_priorfit_transfer_shadow(float(x[5]["model_p"]), sport=x[1], ask=float(x[5]["ask"]))) for x in b80]
ask = [float(x[5]["ask"]) for x in b80]
checks["fbq188_pooled"] = {
    "n": len(b80),
    "dBrier_recomputed": brier(y, ps) - brier(y, pm),
    "json": d["fbq188_fbq202_dec2026_real_ask"]["pooled"]["dBrier_vs_model"],
    "roi_ceil_recomputed": roi(y, ask),
    "roi_ceil_json": d["fbq188_fbq202_dec2026_real_ask"]["pooled"]["roi_kalshi_ceil"],
}
# GH-008 gated counts and registered band n
checks["gh008_p090_095"] = {
    "n": d["gh008_dec2026_real_ask"]["ast_reb_pooled"]["p_0.90_0.95"]["all"]["n"],
    "gated_ceil": d["gh008_dec2026_real_ask"]["ast_reb_pooled"]["p_0.90_0.95"]["gated_ceil"]["n"],
    "gated_cont": d["gh008_dec2026_real_ask"]["ast_reb_pooled"]["p_0.90_0.95"]["gated_cont"]["n"],
    "p095_n": d["gh008_dec2026_real_ask"]["ast_reb_pooled"]["p_0.95_1.00"]["all"]["n"],
}
# Overlap with MR-60 panel: MR-60 date range 2026-12-03..2026-12-18; our date_min 2026-12-23.
checks["overlap_with_MR60_panel"] = 0 if meta["date_min"] >= "2026-12-23" else None
# Overlap with round 510 panel: round 510 date range 2026-12-19..2026-12-22; our date_min 2026-12-23.
checks["overlap_with_round510_panel"] = 0 if meta["date_min"] >= "2026-12-23" and meta["date_max"] == "2026-12-23" else None
mr = json.load((ROOT / "research/model_researcher/shadow_fixes_real_ask_2026-12-22.json").open())
checks["mr60_meta"] = mr["data_meta"]
ok = (
    checks["slice_legs"]["recomputed"] == checks["slice_legs"]["json"] == 2116
    and checks["slice_games"]["recomputed"] == 24
    and abs(checks["gh010_p080"]["dBrier_recomputed"] - checks["gh010_p080"]["json"]) < 1e-5
    and abs(checks["fbq188_pooled"]["dBrier_recomputed"] - checks["fbq188_pooled"]["json"]) < 1e-5
    and abs(checks["gh010_p080"]["roi_ceil_recomputed"] - checks["gh010_p080"]["roi_ceil_json"]) < 1e-5
    and abs(checks["fbq188_pooled"]["roi_ceil_recomputed"] - checks["fbq188_pooled"]["roi_ceil_json"]) < 1e-5
    and checks["overlap_with_MR60_panel"] == 0
    and checks["overlap_with_round510_panel"] == 0
)
checks["all_pass"] = bool(ok)
(OUT / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
print(json.dumps(checks, indent=2))
assert ok
