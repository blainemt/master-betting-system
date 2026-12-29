#!/usr/bin/env python3
"""Step 1 (Dec 25 Christmas Day graded results) & Step 2 (all-sport walk-forward OOS & calibration check) for Dec 26, 2026.
Streams quote_time_log snapshots in small batches to stay low-memory; strictly read-only on repo files.
"""
import json, os, sys, glob, collections, gc
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
SCRATCH = Path("/tmp/mr_overnight_20261226")
SCRATCH.mkdir(parents=True, exist_ok=True)
OUT_DIR = BASE / "research/model_researcher/overnight_2026-12-26"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "step12_results.json"

sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "research/model_continuous/quote_time_log"))
import score_quote_log as S

results = {}

# ============================================================
# STEP 1: Dec 25 graded results (real_kalshi_combos.jsonl)
# ============================================================
combos_rows = [json.loads(l) for l in open(BASE / "data/real_kalshi_combos.jsonl") if l.strip()]

dec25_setts = []
dec25_fills = []
for r in combos_rows:
    ev = r.get("event")
    rt = r.get("row_type")
    sd = str(r.get("slate_date") or "")
    st_pt = str(r.get("settled_pt") or r.get("settled_at") or "")
    if ev == "settlement" and (st_pt.startswith("2026-12-25") or st_pt.startswith("2026-12-26") or (not st_pt and sd == "2026-12-25")):
        dec25_setts.append(r)
    if ev in (None, "accept_fill", "combo_fill") and not rt and sd == "2026-12-25":
        dec25_fills.append(r)

sett_by_res = collections.Counter(r.get("result") for r in dec25_setts)
sett_stake = sum(float(r.get("stake_usd") or r.get("cost_usd") or r.get("all_in_usd") or r.get("cost") or 0) for r in dec25_setts)
sett_payout = sum(float(r.get("payout_usd") or r.get("revenue_usd") or r.get("payout") or 0) for r in dec25_setts)
sett_pnl = sum(float(r.get("pnl_usd") or r.get("pnl") or r.get("net_pnl_usd") or 0) for r in dec25_setts)
fill_stake = sum(float(r.get("stake_usd") or r.get("cost_usd") or r.get("all_in_usd") or r.get("cost") or 0) for r in dec25_fills)

results["dec25_combos"] = {
    "n_fills": len(dec25_fills),
    "fill_stake_usd": round(fill_stake, 4),
    "n_settlements": len(dec25_setts),
    "settlement_results": dict(sett_by_res),
    "settlement_stake_usd": round(sett_stake, 4),
    "settlement_payout_usd": round(sett_payout, 4),
    "settlement_pnl_usd": round(sett_pnl, 4),
}
print(f"STEP 1 combos: fills={len(dec25_fills)} (stake=${fill_stake:.2f}), settlements={len(dec25_setts)} {dict(sett_by_res)} (pnl=${sett_pnl:.2f})")

# ============================================================
# STEP 2A: Forward tracker report delta
# ============================================================
ft25_path = BASE / "research/forward_tracker/report_2026-12-25.json"
if ft25_path.exists():
    ft = json.load(open(ft25_path))
    results["forward_tracker_2026_12_25"] = {
        "overall": ft.get("overall"),
        "by_sport": ft.get("by_sport"),
        "pending_count": ft.get("pending_count"),
        "void_count": ft.get("void_count"),
    }
    print("Forward tracker 2026-12-25 overall:", ft.get("overall"))

# ============================================================
# STEP 2B: Quote-time log streaming evaluation (incl. Dec 25!)
# ============================================================
merged_res = {}
for p in (
    BASE / "research/forward_tracker/results.jsonl",
    Path("/workspace/mr_overnight_20261224/qtl/results_cache.jsonl"),
    BASE / "research/strategy_lab/pools/results_public_cache.jsonl",
):
    if p.exists():
        merged_res.update(S.load_results(p))
print(f"Merged settled ticker outcomes: {len(merged_res)}")

def stream_select_quotes(log_dir, target=30.0, lo=S.MIN_MTT, hi=S.MAX_MTT, batch_size=35):
    fs = sorted(glob.glob(str(Path(log_dir) / "snap_*.parquet")))
    acc = None
    for i in range(0, len(fs), batch_size):
        chunk = []
        for f in fs[i:i+batch_size]:
            df = pd.read_parquet(f)
            df = df[(df.pregame == True) & (df.minutes_to_tip >= lo) & (df.minutes_to_tip <= hi)]
            if not df.empty:
                chunk.append(df)
        if not chunk:
            continue
        part = pd.concat(chunk, ignore_index=True)
        if acc is not None:
            part = pd.concat([acc, part], ignore_index=True)
        part["_dist"] = (part.minutes_to_tip - target).abs()
        part = part.sort_values(["ticker", "side", "_dist", "snapshot_ts_utc"], ascending=[True, True, True, False])
        acc = part.drop_duplicates(["ticker", "side"], keep="first").drop(columns="_dist")
        del chunk, part
        gc.collect()
    return acc if acc is not None else pd.DataFrame(), len(fs)

log_dir = BASE / "research/model_continuous/quote_time_log/log"
sel, n_snaps = stream_select_quotes(log_dir)
now_utc = pd.Timestamp.now(tz="UTC")
sel["game_start_dt"] = pd.to_datetime(sel.game_start_utc, utc=True)
sel_started = sel[sel.game_start_dt <= now_utc].copy()

d = S.attach_outcomes(sel_started, merged_res)
print(f"QTL snapshots={n_snaps}, selected={len(sel)}, started={len(sel_started)}, outcome_states={d.outcome_state.value_counts().to_dict()}")
results["qtl_meta"] = {
    "n_snapshots": n_snaps,
    "n_selected": int(len(sel)),
    "n_started": int(len(sel_started)),
    "outcome_states": {str(k): int(v) for k, v in d.outcome_state.value_counts().to_dict().items()},
}

g = d[d.outcome_state == "graded"].copy()
g["tip_pt"] = pd.to_datetime(g.game_start_utc, utc=True).dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
if "game_date_pt" not in g.columns:
    g["game_date_pt"] = g["tip_pt"]

# Dec 25 newly graded games in quote_time_log
g25 = g[g.tip_pt == "2026-12-25"]
print(f"\nDec 25 PT graded rows in quote_time_log: n={len(g25)}, games={g25.game_key.nunique() if len(g25) else 0}, sports={g25.sport.value_counts().to_dict() if len(g25) else {}}")
dec25_qtl = []
if len(g25):
    for (sp, ser, side), sub in g25.groupby(["sport", "series", "side"]):
        row = {
            "sport": sp, "series": ser, "side": side,
            "n": int(len(sub)), "games": int(sub.game_key.nunique()),
            "hit": round(float(sub.y.mean()), 4),
            "ask": round(float(sub.ask.mean()), 4) if sub.ask.notna().any() else None,
            "model": round(float(sub.model_p.mean()), 4) if sub.model_p.notna().any() else None,
        }
        dec25_qtl.append(row)
        print(f"  Dec 25 {sp:5s} {ser:16s} {side:3s}: n={len(sub):4d} g={sub.game_key.nunique():2d} hit={row['hit']*100:5.1f}% ask={(row['ask'] or 0)*100:5.1f}% model={row['model']}")
results["dec25_qtl_graded"] = dec25_qtl

# Scored subset (valid ask, non-saturated, causal model_age_min >= 0)
s = g[g.model_p.notna() & (g.saturated != True) & (g.ask_valid == True) & (g.model_age_min.fillna(0) >= 0)].copy()

print("\n--- All-Sport Model vs Ask Brier (dB > 0 = model worse, B=2000 game-clustered) ---")
qtl_sport_brier = {}
for sp, sub in s.groupby("sport"):
    L = S.row_losses(sub)
    pt, lo, hi, G = S.boot(L, B=2000, seed=20261226)
    i_db = S.STATS.index("dB")
    i_ha = S.STATS.index("hit_minus_ask")
    i_hm = S.STATS.index("hit_minus_model")
    n_days = int(sub.game_date_pt.nunique())
    qtl_sport_brier[sp] = {
        "n": int(len(sub)), "games": int(G), "dates": n_days,
        "brier_model": round(float(pt[0]), 5), "brier_ask": round(float(pt[1]), 5),
        "dB": round(float(pt[i_db]), 5), "dB_ci": [round(float(lo[i_db]), 5), round(float(hi[i_db]), 5)],
        "hit": round(float(sub.y.mean()), 4), "ask": round(float(sub.ask.mean()), 4), "model": round(float(sub.model_p.mean()), 4),
        "hit_minus_ask_pp": round(float(pt[i_ha]) * 100, 2),
        "hit_minus_model_pp": round(float(pt[i_hm]) * 100, 2),
    }
    print(f"  {sp:6s}: n={len(sub):6d} g={G:4d} d={n_days:2d} dB={pt[i_db]:+.5f} [{lo[i_db]:+.5f}, {hi[i_db]:+.5f}] hit={sub.y.mean()*100:.2f}% ask={sub.ask.mean()*100:.2f}% model={sub.model_p.mean()*100:.2f}%")
results["qtl_sport_brier"] = qtl_sport_brier

# Pre-Dec 19 vs Dec 19+ drift check
print("\n--- Drift Check: Pre-Dec 19 vs Dec 19+ PT ---")
drift = {}
for sp, sub in s.groupby("sport"):
    drift[sp] = {}
    for label, mask in [("pre_dec19", sub.tip_pt < "2026-12-19"), ("dec19_plus", sub.tip_pt >= "2026-12-19"), ("dec25_only", sub.tip_pt == "2026-12-25")]:
        ss = sub[mask]
        if len(ss) == 0:
            continue
        bm = float(((ss.model_p - ss.y) ** 2).mean())
        ba = float(((ss.ask - ss.y) ** 2).mean())
        drift[sp][label] = {
            "n": int(len(ss)), "games": int(ss.game_key.nunique()), "dates": int(ss.tip_pt.nunique()),
            "dB": round(bm - ba, 5), "hit": round(float(ss.y.mean()), 4),
            "ask": round(float(ss.ask.mean()), 4), "model": round(float(ss.model_p.mean()), 4),
        }
        print(f"  {sp:6s} {label:10s}: n={len(ss):5d} g={ss.game_key.nunique():3d} d={ss.tip_pt.nunique():2d} dB={bm-ba:+.5f} hit={ss.y.mean()*100:.2f}% ask={ss.ask.mean()*100:.2f}% model={ss.model_p.mean()*100:.2f}%")
results["drift_check"] = drift

# NBA 95%+ props
print("\n--- NBA 95%+ props (model_p >= 0.95) ---")
nba95 = s[(s.sport == "NBA") & (s.model_p >= 0.95)]
nba95_out = {}
for ser, sub in nba95.groupby("series"):
    nba95_out[ser] = {
        "n": int(len(sub)), "games": int(sub.game_key.nunique()),
        "hit": round(float(sub.y.mean()), 4), "model": round(float(sub.model_p.mean()), 4), "ask": round(float(sub.ask.mean()), 4),
        "gap_vs_model_pp": round(float(sub.y.mean() - sub.model_p.mean()) * 100, 2),
        "gap_vs_ask_pp": round(float(sub.y.mean() - sub.ask.mean()) * 100, 2),
    }
    print(f"  {ser:16s}: n={len(sub):4d} g={sub.game_key.nunique():3d} hit={sub.y.mean()*100:.2f}% model={sub.model_p.mean()*100:.2f}% ask={sub.ask.mean()*100:.2f}%")
results["nba_95_props"] = nba95_out

# Game lines & NFL 80-90% ask calibration
print("\n--- Game lines & NFL 80-90% ask calibration ---")
gl = g[g.ask_valid == True].copy()
gl_buckets = {}
for ser, side, lo_a, hi_a in [
    ("KXNBASPREAD", "no", 0.90, 0.95), ("KXNBASPREAD", "no", 0.95, 1.01),
    ("KXNBASPREAD", "yes", 0.70, 0.80), ("KXNBATOTAL", "no", 0.70, 0.80),
    ("KXNBATOTAL", "no", 0.85, 0.95), ("KXNBATOTAL", "yes", 0.85, 0.95),
    ("KXNCAAMBTOTAL", "yes", 0.80, 0.85), ("KXNCAAMBTOTAL", "yes", 0.85, 0.90), ("KXNCAAMBTOTAL", "yes", 0.95, 1.01),
    ("KXNHLSPREAD", "no", 0.85, 0.90), ("KXNHLSPREAD", "no", 0.90, 0.95),
    ("KXNFLSPREAD", "no", 0.80, 0.95), ("KXNFLTOTAL", "no", 0.80, 0.95),
    ("KXNFLSPREAD", "yes", 0.80, 0.90), ("KXNFLTOTAL", "yes", 0.80, 0.90),
]:
    sub = gl[(gl.series == ser) & (gl.side == side) & (gl.ask >= lo_a) & (gl.ask < hi_a)]
    if len(sub) > 0:
        key = f"{ser}_{side}_{int(lo_a*100)}_{int(min(hi_a,1.0)*100)}"
        gl_buckets[key] = {
            "n": int(len(sub)), "games": int(sub.game_key.nunique()),
            "hit": round(float(sub.y.mean()), 4), "ask": round(float(sub.ask.mean()), 4),
            "gap_pp": round(float(sub.y.mean() - sub.ask.mean()) * 100, 2),
        }
        print(f"  {key:28s}: n={len(sub):4d} g={sub.game_key.nunique():3d} hit={sub.y.mean()*100:.2f}% ask={sub.ask.mean()*100:.2f}% gap={(sub.y.mean()-sub.ask.mean())*100:+.2f}pp")
results["game_lines_buckets"] = gl_buckets

# Save compact graded parquet to scratch for Step 3 reuse
g.to_parquet(SCRATCH / "qtl_graded_near_tip.parquet", index=False)

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2)
print(f"\nSaved {OUT_JSON} and {SCRATCH / 'qtl_graded_near_tip.parquet'}")
