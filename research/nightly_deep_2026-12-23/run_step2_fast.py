#!/usr/bin/env python3
"""Step 2 (fast vectorized): Walk-forward OOS & calibration audit across NBA, NHL, NFL, CFB, CBB."""
import collections, json, math, sqlite3, sys
from pathlib import Path
import numpy as np

ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))

BUCKETS = [(0.0, 0.5, "<50"), (0.5, 0.6, "50-60"), (0.6, 0.7, "60-70"),
           (0.7, 0.8, "70-80"), (0.8, 0.9, "80-90"), (0.9, 0.95, "90-95"), (0.95, 1.0001, "95+")]

def bucket_table(rows, p_key="p"):
    out = []
    for lo, hi, lbl in BUCKETS:
        sub = [r for r in rows if lo <= r[p_key] < hi]
        n = len(sub)
        if n == 0:
            continue
        mp = sum(r[p_key] for r in sub) / n
        hit = sum(r["y"] for r in sub) / n
        out.append({"bucket": lbl, "n": n, "mean_p": round(mp, 4), "hit": round(hit, 4), "gap": round(hit - mp, 4)})
    return out

def brier(y, p):
    y = np.asarray(y, dtype=float); p = np.asarray(p, dtype=float)
    return float(np.mean((y - p) ** 2))

def log_loss(y, p):
    y = np.asarray(y, dtype=float); p = np.clip(np.asarray(p, dtype=float), 1e-3, 1.0 - 1e-3)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

report = {}

# 1. Inspect saved cal_blend_v1.json (fitted 2026-12-17) & verify master.db max slate
cb = json.loads((ROOT / "data/iteration/cal_blend_v1.json").read_text())
wf = cb.get("walk_forward", [])
evaluable = [w for w in wf if w.get("gate") != "insufficient sample"]
passed = [w for w in evaluable if w.get("gate") == "pass"]
failed = [w for w in evaluable if w.get("gate") == "fail"]
tot_n = sum(w["n"] for w in wf)
pb_raw = sum(w["brier_raw"] * w["n"] for w in wf) / tot_n if tot_n else None
pb_cal = sum(w["brier_cal"] * w["n"] for w in wf) / tot_n if tot_n else None
pll_raw = sum(w["ll_raw"] * w["n"] for w in wf) / tot_n if tot_n else None
pll_cal = sum(w["ll_cal"] * w["n"] for w in wf) / tot_n if tot_n else None

print("=== 1. CANONICAL cal_blend_v1.json WALK-FORWARD GATE ===")
print(f"fitted_at={cb.get('fitted_at')}, live={cb.get('live')}, n_rows={cb.get('n_rows')}, slates={cb['slates'][0]}..{cb['slates'][-1]} ({len(cb['slates'])}d)")
print(f"WF: total_slates={len(wf)}, evaluable={len(evaluable)}, pass={len(passed)}, fail={len(failed)}")
print(f"Pooled WF (n={tot_n}): Brier raw={pb_raw:.5f} -> cal={pb_cal:.5f} (dB={pb_cal-pb_raw:+.5f}); LL raw={pll_raw:.5f} -> cal={pll_cal:.5f} (dLL={pll_cal-pll_raw:+.5f})")
print("Failed slates:", [(w.get("slate") or w.get("date"), w["n"], round(w["brier_cal"]-w["brier_raw"], 5), round(w["ll_cal"]-w["ll_raw"], 5)) for w in failed])

report["cal_blend_v1"] = {
    "fitted_at": cb.get("fitted_at"),
    "live": cb.get("live"),
    "n_rows": cb.get("n_rows"),
    "slates_range": [cb["slates"][0], cb["slates"][-1]],
    "wf_evaluable": len(evaluable),
    "wf_pass": len(passed),
    "wf_fail": len(failed),
    "pooled_brier_raw": pb_raw,
    "pooled_brier_cal": pb_cal,
    "pooled_ll_raw": pll_raw,
    "pooled_ll_cal": pll_cal,
    "failed_slates": [{"slate": w.get("slate") or w.get("date"), "n": w["n"], "dB": round(w["brier_cal"]-w["brier_raw"], 5), "dLL": round(w["ll_cal"]-w["ll_raw"], 5)} for w in failed],
}

# 2. Fast load from master.db via fit_cal_blend.load() to check if any new slates exist + exact per-league buckets
from scripts import fit_cal_blend as fcb
rows = fcb.load()
print(f"\nmaster.db fit_cal_blend.load(): n={len(rows)} (vs cal_blend_v1 n_rows={cb.get('n_rows')})")
by_league = collections.defaultdict(list)
for r in rows:
    by_league[r["league"]].append(r)

print("\n=== 2. MASTER.DB PER-LEAGUE CALIBRATION & OVERCONFIDENCE BUCKETS ===")
report["master_db_by_league"] = {}
for lg in sorted(by_league.keys()):
    lrows = by_league[lg]
    slates = sorted(set(r.get("slate") or r.get("date") for r in lrows))
    y = [r["y"] for r in lrows]
    p_raw = [r["p"] for r in lrows]
    mk = [r for r in lrows if r.get("m") is not None and 0 < r["m"] < 1]
    b_raw, ll_raw = brier(y, p_raw), log_loss(y, p_raw)
    b_mk = brier([r["y"] for r in mk], [r["m"] for r in mk]) if mk else None
    ll_mk = log_loss([r["y"] for r in mk], [r["m"] for r in mk]) if mk else None
    bt = bucket_table(lrows, "p")
    print(f"\n[{lg.upper()}] n={len(lrows)}, slates={slates[0]}..{slates[-1]} ({len(slates)}d), Brier_raw={b_raw:.5f}, LL_raw={ll_raw:.5f}" +
          (f", n_mkt={len(mk)}, Brier_mkt={b_mk:.5f}, LL_mkt={ll_mk:.5f}" if mk else ""))
    for b in bt:
        print(f"  {b['bucket']:>6}: n={b['n']:6d}  mean_p={b['mean_p']:.4f}  hit={b['hit']:.4f}  gap={b['gap']:+.4f}")
    report["master_db_by_league"][lg] = {
        "n": len(lrows), "slates": [slates[0], slates[-1]], "n_slates": len(slates),
        "brier_raw": b_raw, "ll_raw": ll_raw, "n_mkt": len(mk), "brier_mkt": b_mk, "ll_mkt": ll_mk,
        "buckets_raw": bt,
    }

# 3. Forward Tracker Dec 2-22 real-Kalshi-ask calibration buckets (NBA, NHL, NCAAB)
res_map = {}
with open(ROOT / "research/forward_tracker/results.jsonl") as f:
    for line in f:
        try:
            r = json.loads(line)
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                res_map[r["ticker"]] = r["result"]
        except Exception:
            pass

latest = {}
with open(ROOT / "research/forward_tracker/log.jsonl") as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = r.get("ticker")
        if t not in res_map:
            continue
        side = str(r.get("side", "")).lower()
        if side not in ("yes", "no"):
            continue
        ask, cal_p, mod_p = r.get("ask"), r.get("cal_p"), r.get("model_p")
        if ask is None or cal_p is None or mod_p is None or not (0 < float(ask) < 1):
            continue
        if str(r.get("src", "")).startswith("import"):
            continue
        la, tip = str(r.get("logged_at", "")), str(r.get("tip", ""))
        if tip and la and la > tip:
            continue
        k = (t, side)
        if k not in latest or la >= latest[k]["logged_at"]:
            latest[k] = {
                "sport": str(r.get("sport", "?")).lower(),
                "market": str(r.get("market", "?")),
                "date": la[:10],
                "logged_at": la,
                "cal_p": float(cal_p),
                "model_p": float(mod_p),
                "ask": float(ask),
                "y": 1.0 if res_map[t] == side else 0.0,
            }

ft_by_sport = collections.defaultdict(list)
for v in latest.values():
    ft_by_sport[v["sport"]].append(v)

print("\n=== 3. FORWARD TRACKER (DEC 2-22 REAL KALSHI ASKS) CALIBRATION BUCKETS ===")
report["forward_tracker_calib"] = {}
for sp in sorted(ft_by_sport.keys()):
    srows = ft_by_sport[sp]
    bt_cal = bucket_table(srows, "cal_p")
    bt_mod = bucket_table(srows, "model_p")
    print(f"\n[FT {sp.upper()}] n={len(srows)} (cal_p vs hit):")
    for b in bt_cal:
        print(f"  {b['bucket']:>6}: n={b['n']:6d}  mean_cal={b['mean_p']:.4f}  hit={b['hit']:.4f}  gap={b['gap']:+.4f}")
    report["forward_tracker_calib"][sp] = {"n": len(srows), "buckets_cal_p": bt_cal, "buckets_model_p": bt_mod}

# 4. Game lines DB (NBA, NHL, NFL, CFB, CBB)
print("\n=== 4. GAME_LINES.DB COVERAGE (ALL SPORTS) ===")
gl_con = sqlite3.connect(f"file:{ROOT / 'data/game_lines.db'}?mode=ro", uri=True)
gl_summary = gl_con.execute("""
    SELECT e.sport, e.season, COUNT(DISTINCT e.event_key) as games,
           SUM(CASE WHEN r.home_score IS NOT NULL THEN 1 ELSE 0 END) as graded,
           MIN(e.game_date), MAX(e.game_date)
    FROM game_events e
    LEFT JOIN game_results r ON e.event_key = r.event_key
    GROUP BY e.sport, e.season
    ORDER BY e.sport, e.season DESC
""").fetchall()
report["game_lines_db"] = []
for row in gl_summary:
    print(" ", row)
    report["game_lines_db"].append({"sport": row[0], "season": row[1], "games": row[2], "graded": row[3], "min_date": row[4], "max_date": row[5]})
gl_con.close()

# 5. Check NCAAB alt spreads & totals in forward_tracker specifically
print("\n=== 5. NCAAB GAME LINES (SPREAD / TOTAL / ML) CALIBRATION IN FORWARD TRACKER ===")
report["ncaab_game_lines"] = {}
for mk in ["moneyline", "spread", "total"]:
    mrows = [r for r in ft_by_sport["ncaab"] if r["market"] == mk]
    if not mrows:
        continue
    y = [r["y"] for r in mrows]
    cp = [r["cal_p"] for r in mrows]
    ak = [r["ask"] for r in mrows]
    bt = bucket_table(mrows, "cal_p")
    print(f"  NCAAB {mk}: n={len(mrows)}, Brier_cal={brier(y,cp):.5f}, Brier_ask={brier(y,ak):.5f} (dB={brier(y,cp)-brier(y,ak):+.5f}), LL_cal={log_loss(y,cp):.5f}, LL_ask={log_loss(y,ak):.5f} (dLL={log_loss(y,cp)-log_loss(y,ak):+.5f})")
    for b in bt:
        print(f"    {b['bucket']:>6}: n={b['n']:5d}  mean_cal={b['mean_p']:.4f}  hit={b['hit']:.4f}  gap={b['gap']:+.4f}")
    report["ncaab_game_lines"][mk] = {"n": len(mrows), "brier_cal": brier(y,cp), "brier_ask": brier(y,ak), "ll_cal": log_loss(y,cp), "ll_ask": log_loss(y,ak), "buckets": bt}

(ROOT / "research/nightly_deep_2026-12-23/step2_wf_calib.json").write_text(json.dumps(report, indent=2))
print("\nDONE.")
