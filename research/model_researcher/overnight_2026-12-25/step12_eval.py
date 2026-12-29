#!/usr/bin/env python3
"""Step 1 (Dec 24 graded results) & Step 2 (all-sport walk-forward OOS & calibration check) for Dec 25, 2026.
Streams quote_time_log snapshots in small batches to stay low-memory; strictly read-only on repo files.
"""
import json, os, sys, glob, collections, sqlite3, gc
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
SCRATCH = Path("/tmp/mr_overnight_20261225")
SCRATCH.mkdir(parents=True, exist_ok=True)
OUT_JSON = BASE / "research/model_researcher/overnight_2026-12-25/step12_results.json"

sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "research/model_continuous/quote_time_log"))
import score_quote_log as S

results = {}

# ============================================================
# STEP 1: Dec 24 graded results (real_kalshi_combos.jsonl & 26DEC24HOUPHI legs)
# ============================================================
combos_rows = [json.loads(l) for l in open(BASE / "data/real_kalshi_combos.jsonl") if l.strip()]
dec24_setts = [r for r in combos_rows if r.get("event") == "settlement" and (str(r.get("settled_pt") or r.get("settled_at") or "").startswith("2026-12-24") or (not (r.get("settled_pt") or r.get("settled_at")) and r.get("slate_date") == "2026-12-24"))]
dec24_fills = [r for r in combos_rows if r.get("event") in (None, "accept_fill", "combo_fill") and not r.get("row_type") and r.get("slate_date") == "2026-12-24"]

dec24_legs = []
for r in combos_rows:
    if r.get("event") in (None, "accept_fill", "combo_fill") and not r.get("row_type") and r.get("legs"):
        for leg in r["legs"]:
            if isinstance(leg, dict) and "26DEC24" in str(leg.get("ticker", "")):
                dec24_legs.append({
                    "slate_date": r.get("slate_date"),
                    "tag": r.get("tag") or r.get("ticket_id"),
                    "ticker": leg.get("ticker"),
                    "side": leg.get("side"),
                    "ask": leg.get("side_ask") or leg.get("ask"),
                    "model_p": leg.get("model_p"),
                })

# Merge all local result caches first
merged_res = {}
for p in (
    BASE / "research/forward_tracker/results.jsonl",
    Path("/workspace/mr_overnight_20261224/qtl/results_cache.jsonl"),
    BASE / "research/strategy_lab/pools/results_public_cache.jsonl",
):
    if p.exists():
        merged_res.update(S.load_results(p))

# Stream quote_time_log in batches of 40 files to keep RAM low
def stream_select_quotes(log_dir, target=30.0, lo=S.MIN_MTT, hi=S.MAX_MTT, batch_size=40):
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

sel, n_snaps = stream_select_quotes(BASE / "research/model_continuous/quote_time_log/log")
now = pd.Timestamp.now("UTC")
sel_started = sel[pd.to_datetime(sel.game_start_utc, utc=True) < now].copy()

cache_path = SCRATCH / "merged_results_cache.jsonl"
with open(cache_path, "w") as f:
    for r in merged_res.values():
        f.write(json.dumps(r) + "\n")

need_dec24 = sorted({t for t in list(sel_started.ticker.unique()) + [x["ticker"] for x in dec24_legs]
                     if ("26DEC24" in t) and (t not in merged_res or merged_res[t].get("status") not in ("finalized", "settled"))})
print(f"Fetching {len(need_dec24)} unsettled 26DEC24 tickers from public Kalshi API...")
if need_dec24:
    merged_res = S.fetch_results(need_dec24, cache_path)

# Grade the 13 Dec 24 legs on earlier tickets
uniq_dec24_legs = {}
for x in dec24_legs:
    k = (x["ticker"], x["side"])
    if k not in uniq_dec24_legs:
        r = merged_res.get(x["ticker"], {})
        st = r.get("status")
        res_str = r.get("result")
        hit = (res_str == x["side"]) if (st in ("finalized", "settled") and res_str in ("yes", "no")) else None
        uniq_dec24_legs[k] = {**x, "status": st, "result": res_str, "hit": hit}

graded_24_legs = [v for v in uniq_dec24_legs.values() if v["hit"] is not None]
print(f"STEP 1: Dec 24 settlements={len(dec24_setts)}, fills={len(dec24_fills)}")
print(f"  26DEC24HOUPHI legs on earlier (already-lost D22) tickets: total_occ={len(dec24_legs)}, unique={len(uniq_dec24_legs)}, graded={len(graded_24_legs)}")
if graded_24_legs:
    hits = sum(1 for v in graded_24_legs if v["hit"])
    asks = [v["ask"] for v in graded_24_legs if v["ask"] is not None]
    print(f"  Unique 26DEC24HOUPHI legs hit: {hits}/{len(graded_24_legs)} ({hits/len(graded_24_legs)*100:.1f}%), mean ask={np.mean(asks)*100:.2f}% (n_ask={len(asks)})")
    for v in graded_24_legs:
        print(f"    {v['ticker']} {v['side']} ask={v['ask']} model={v['model_p']} -> res={v['result']} hit={v['hit']}")

results["step1"] = {
    "dec24_settlements": len(dec24_setts),
    "dec24_fills": len(dec24_fills),
    "dec24_legs_on_earlier_tickets_total": len(dec24_legs),
    "dec24_legs_on_earlier_tickets_unique": len(uniq_dec24_legs),
    "dec24_legs_graded": graded_24_legs,
}

# ============================================================
# STEP 2A: Forward Tracker check
# ============================================================
print("\n=== STEP 2A: FORWARD TRACKER (DELTA CHECK SINCE DEC 24) ===")
ft_tips = collections.Counter()
with open(BASE / "research/forward_tracker/log.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        try: r = json.loads(line)
        except Exception: continue
        t = str(r.get("tip") or "")[:10]
        if t >= "2026-12-22":
            ft_tips[t] += 1
print("forward_tracker/log.jsonl tip dates >= Dec 22:", sorted(ft_tips.items()))

rep24 = json.load(open(BASE / "research/forward_tracker/report_2026-12-24.json"))
print("report_2026-12-24.json meta:", {k: rep24.get(k) for k in ("generated_at", "rows_logged", "unique_legs", "graded", "pending", "void") if k in rep24})
ft_rows = rep24.get("rows") or rep24.get("segments") or []
ft_summary = {"tip_dates_ge_dec22": dict(sorted(ft_tips.items())), "delta_graded_since_dec24": 0, "sports": {}}
for s in ft_rows:
    seg, val = s.get("segment"), s.get("value")
    if seg in ("all", "sport") or ("95" in str(val) and seg in ("cal_p_bucket", "sport_cal_p_bucket", "model_p_bucket")):
        ft_summary["sports"][f"{seg}:{val}"] = {
            "n": s.get("n"), "games": s.get("games"), "hit": s.get("hit"),
            "mean_model_p": s.get("mean_model_p"), "mean_cal_p": s.get("mean_cal_p"),
            "mean_ask": s.get("mean_ask"), "roi": s.get("roi"),
        }
        print(f"  FT {seg}:{str(val):16s} n={s.get('n')} g={s.get('games')} hit={s.get('hit')} model={s.get('mean_model_p')} cal={s.get('mean_cal_p')} ask={s.get('mean_ask')} roi={s.get('roi')}")
results["forward_tracker"] = ft_summary

# ============================================================
# STEP 2B: Quote-time log scoring
# ============================================================
print("\n=== STEP 2B: QUOTE-TIME LOG SCORING ===")
d = S.attach_outcomes(sel_started, merged_res)
print(f"QTL snapshots={n_snaps}, selected={len(sel)}, started={len(sel_started)}, outcome_states={d.outcome_state.value_counts().to_dict()}")

g = d[d.outcome_state == "graded"].copy()
g["tip_pt"] = pd.to_datetime(g.game_start_utc, utc=True).dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
if "game_date_pt" not in g.columns:
    g["game_date_pt"] = g["tip_pt"]

g24 = g[g.tip_pt == "2026-12-24"]
print(f"Dec 24 PT graded rows in quote_time_log: n={len(g24)}, sports={g24.sport.value_counts().to_dict() if len(g24) else {}}")
dec24_qtl_rows = []
if len(g24):
    for (sp, ser, side), sub in g24.groupby(["sport", "series", "side"]):
        row = {"sport": sp, "series": ser, "side": side, "n": int(len(sub)), "hit": round(float(sub.y.mean()), 4), "ask": round(float(sub.ask.mean()), 4), "model": round(float(sub.model_p.mean()), 4) if sub.model_p.notna().any() else None}
        dec24_qtl_rows.append(row)
        print(f"  Dec 24 {sp} {ser} {side}: n={len(sub)}, hit={sub.y.mean()*100:.1f}%, ask={sub.ask.mean()*100:.1f}%, model={row['model']}")
results["dec24_qtl_graded"] = dec24_qtl_rows

s = g[g.model_p.notna() & (g.saturated != True) & (g.ask_valid == True) & (g.model_age_min.fillna(0) >= 0)].copy()
print("\n--- Quote-time log: Model vs Ask Brier by sport (dB > 0 = model worse) ---")
qtl_sport_brier = {}
for sp, sub in s.groupby("sport"):
    L = S.row_losses(sub)
    pt, lo, hi, G = S.boot(L, B=2000, seed=20261203)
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

# NBA 95%+ props
print("\n--- NBA 95%+ props (quote_time_log, model_p >= 0.95) ---")
nba95 = s[(s.sport == "NBA") & (s.model_p >= 0.95)]
nba95_out = {}
for ser, sub in nba95.groupby("series"):
    nba95_out[ser] = {"n": int(len(sub)), "hit": round(float(sub.y.mean()), 4), "model": round(float(sub.model_p.mean()), 4), "ask": round(float(sub.ask.mean()), 4)}
    print(f"  {ser:16s}: n={len(sub):4d} hit={sub.y.mean()*100:.2f}% model={sub.model_p.mean()*100:.2f}% ask={sub.ask.mean()*100:.2f}%")
results["nba_95_props"] = nba95_out

# Game lines ask calibration
print("\n--- Game lines ask calibration ---")
gl = g[g.ask_valid == True].copy()
gl_buckets = {}
for ser, side, lo_a, hi_a in [
    ("KXNBASPREAD", "no", 0.90, 0.95), ("KXNBASPREAD", "no", 0.95, 1.01),
    ("KXNBASPREAD", "yes", 0.70, 0.80), ("KXNBATOTAL", "no", 0.70, 0.80),
    ("KXNCAAMBTOTAL", "yes", 0.80, 0.85), ("KXNCAAMBTOTAL", "yes", 0.85, 0.90), ("KXNCAAMBTOTAL", "yes", 0.95, 1.01),
    ("KXNHLSPREAD", "no", 0.85, 0.90), ("KXNHLSPREAD", "no", 0.90, 0.95),
    ("KXNFLSPREAD", "no", 0.80, 0.95), ("KXNFLTOTAL", "no", 0.80, 0.95),
    ("KXNFLSPREAD", "yes", 0.80, 0.90), ("KXNFLTOTAL", "yes", 0.80, 0.90),
]:
    sub = gl[(gl.series == ser) & (gl.side == side) & (gl.ask >= lo_a) & (gl.ask < hi_a)]
    if len(sub) > 0:
        key = f"{ser}_{side}_{int(lo_a*100)}_{int(min(hi_a,1.0)*100)}"
        gl_buckets[key] = {"n": int(len(sub)), "games": int(sub.game_key.nunique()), "hit": round(float(sub.y.mean()), 4), "ask": round(float(sub.ask.mean()), 4), "gap_pp": round(float(sub.y.mean() - sub.ask.mean())*100, 2)}
        print(f"  {key:28s}: n={len(sub):4d} g={sub.game_key.nunique():3d} hit={sub.y.mean()*100:.2f}% ask={sub.ask.mean()*100:.2f}% gap={(sub.y.mean()-sub.ask.mean())*100:+.2f}pp")
results["game_lines_buckets"] = gl_buckets

# Recent vs Earlier
print("\n--- Recent vs Earlier (before Dec 19 vs Dec 19+ PT) ---")
rec_out = {}
for sp in ("NBA", "NCAAB", "NHL", "NFL"):
    sub = s[s.sport == sp]
    for lbl, m in [("pre_dec19", sub.game_date_pt < "2026-12-19"), ("dec19_plus", sub.game_date_pt >= "2026-12-19")]:
        c = sub[m]
        if len(c):
            rec_out[f"{sp}_{lbl}"] = {"n": int(len(c)), "games": int(c.game_key.nunique()), "dates": int(c.game_date_pt.nunique()), "hit_minus_ask_pp": round(float(c.y.mean() - c.ask.mean())*100, 2), "dB": round(float(((c.model_p-c.y)**2 - (c.ask-c.y)**2).mean()), 5)}
            print(f"  {sp:6s} {lbl:10s}: n={len(c):5d} g={c.game_key.nunique():3d} d={c.game_date_pt.nunique():2d} hit-ask={(c.y.mean()-c.ask.mean())*100:+.2f}pp dB={((c.model_p-c.y)**2 - (c.ask-c.y)**2).mean():+.5f}")
results["recent_vs_earlier"] = rec_out

# CFB check in game_lines.db (read-only)
con = sqlite3.connect(f"file:{BASE / 'data/game_lines.db'}?mode=ro", uri=True)
cols = [r[1] for r in con.execute("PRAGMA table_info(game_events)").fetchall()]
date_col = next((c for c in cols if "date" in c or "time" in c or "start" in c), None)
if date_col:
    rows24 = con.execute(f"SELECT sport, COUNT(*) FROM game_events WHERE {date_col} >= '2026-12-24' AND {date_col} < '2026-12-25' GROUP BY sport").fetchall()
    print(f"\ngame_lines.db events on 2026-12-24 ({date_col}):", rows24)
    results["game_lines_db_dec24"] = dict(rows24)
con.close()

# Save graded panel for Step 3 reuse
d.to_parquet(SCRATCH / "qtl_started_with_outcomes.parquet", index=False)

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2)
print("\nSaved:", OUT_JSON)
