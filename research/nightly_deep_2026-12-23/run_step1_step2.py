#!/usr/bin/env python3
"""Step 1 & Step 2 read-only audit for nightly_deep_2026-12-23."""
import collections, json, math, os, sqlite3, sys
from pathlib import Path
import numpy as np

ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))

def kalshi_fee_ceil(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def brier(y, p):
    return float(np.mean((y - p) ** 2))

def log_loss(y, p):
    pc = np.clip(p, 1e-3, 1.0 - 1e-3)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))

def game_boot_ci(diff_arr, games, n_draws=2000, seed=20261223):
    gmap = collections.defaultdict(list)
    for i, g in enumerate(games):
        gmap[g].append(i)
    gkeys = list(gmap.keys())
    if len(gkeys) < 5:
        return None
    rng = np.random.default_rng(seed)
    g_sums = np.array([diff_arr[gmap[k]].sum() for k in gkeys])
    g_cnts = np.array([len(gmap[k]) for k in gkeys], dtype=float)
    idx = rng.integers(0, len(gkeys), size=(n_draws, len(gkeys)))
    vals = g_sums[idx].sum(axis=1) / g_cnts[idx].sum(axis=1)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [float(lo), float(hi)]

def summarize_rows(rows, label):
    if not rows:
        return {"label": label, "n": 0}
    y = np.array([r["y"] for r in rows], dtype=float)
    cal_p = np.array([r["cal_p"] for r in rows], dtype=float)
    mod_p = np.array([r["model_p"] for r in rows], dtype=float)
    ask = np.array([r["ask"] for r in rows], dtype=float)
    games = [r["game_id"] for r in rows]
    dates = sorted(set(r["date"] for r in rows))
    fees = np.array([kalshi_fee_ceil(a) for a in ask], dtype=float)
    pnl = np.where(y == 1.0, 1.0 - ask - fees, -ask - fees)
    cost = ask + fees
    roi = float(pnl.sum() / cost.sum())
    b_cal = brier(y, cal_p)
    b_mod = brier(y, mod_p)
    b_ask = brier(y, ask)
    ll_cal = log_loss(y, cal_p)
    ll_mod = log_loss(y, mod_p)
    ll_ask = log_loss(y, ask)
    db_diff = (y - cal_p) ** 2 - (y - ask) ** 2
    pc_cal = np.clip(cal_p, 1e-3, 1.0 - 1e-3)
    pc_ask = np.clip(ask, 1e-3, 1.0 - 1e-3)
    dll_diff = (-(y * np.log(pc_cal) + (1 - y) * np.log(1 - pc_cal))) - (-(y * np.log(pc_ask) + (1 - y) * np.log(1 - pc_ask)))

    out = {
        "label": label,
        "n": len(rows),
        "games": len(set(games)),
        "dates": [dates[0], dates[-1]] if dates else [],
        "n_dates": len(dates),
        "hit": float(y.mean()),
        "mean_cal_p": float(cal_p.mean()),
        "mean_model_p": float(mod_p.mean()),
        "mean_ask": float(ask.mean()),
        "brier_cal": b_cal,
        "brier_model": b_mod,
        "brier_ask": b_ask,
        "dBrier_cal_vs_ask": b_cal - b_ask,
        "dBrier_ci": game_boot_ci(db_diff, games),
        "ll_cal": ll_cal,
        "ll_model": ll_mod,
        "ll_ask": ll_ask,
        "dLL_cal_vs_ask": ll_cal - ll_ask,
        "dLL_ci": game_boot_ci(dll_diff, games),
        "roi_ask_ceil": roi,
    }
    mid_rows = [r for r in rows if r["mid"] is not None]
    if mid_rows:
        ym = np.array([r["y"] for r in mid_rows], dtype=float)
        cm = np.array([r["cal_p"] for r in mid_rows], dtype=float)
        mm = np.array([r["mid"] for r in mid_rows], dtype=float)
        out["n_mid"] = len(mid_rows)
        out["mean_mid"] = float(mm.mean())
        out["dBrier_cal_vs_mid"] = brier(ym, cm) - brier(ym, mm)
        out["dLL_cal_vs_mid"] = log_loss(ym, cm) - log_loss(ym, mm)
    return out

# 1. Load forward_tracker results + log (deduped to last pre-tip snapshot per ticker+side)
res_map = {}
res_bad = 0
with open(ROOT / "research/forward_tracker/results.jsonl") as f:
    for line in f:
        try:
            r = json.loads(line)
            t = r.get("ticker")
            v = r.get("result")
            if t and v in ("yes", "no"):
                res_map[t] = v
        except Exception:
            res_bad += 1

log_bad = 0
latest_by_key = {}
with open(ROOT / "research/forward_tracker/log.jsonl") as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            log_bad += 1
            continue
        t = r.get("ticker")
        if t not in res_map:
            continue
        side = str(r.get("side", "")).lower()
        if side not in ("yes", "no"):
            continue
        ask = r.get("ask")
        cal_p = r.get("cal_p")
        mod_p = r.get("model_p")
        if ask is None or cal_p is None or mod_p is None:
            continue
        if not (0 < float(ask) < 1):
            continue
        # Exclude seed imports
        if str(r.get("src", "")).startswith("import"):
            continue
        logged_at = str(r.get("logged_at", ""))
        tip = str(r.get("tip", ""))
        # Pre-tip check when both present
        if tip and logged_at and logged_at > tip:
            continue
        key = (t, side)
        prev = latest_by_key.get(key)
        if prev is None or logged_at >= prev["logged_at"]:
            bid = r.get("bid")
            mid = (float(ask) + float(bid)) / 2.0 if (bid is not None and 0 < float(bid) < 1) else None
            latest_by_key[key] = {
                "ticker": t,
                "side": side,
                "sport": str(r.get("sport", "?")).lower(),
                "market": str(r.get("market", "?")),
                "game_id": str(r.get("game_id") or r.get("event") or t),
                "date": logged_at[:10],
                "logged_at": logged_at,
                "cal_p": float(cal_p),
                "model_p": float(mod_p),
                "ask": float(ask),
                "mid": mid,
                "y": 1.0 if res_map[t] == side else 0.0,
            }

all_ft = list(latest_by_key.values())
print(f"FT loaded: settled_tickers={len(res_map)} (bad={res_bad}), log_bad={log_bad}, deduped_pretip_legs={len(all_ft)}")

print("\n=== STEP 1: FORWARD TRACKER DEC 22, 2026 ===")
dec22 = [r for r in all_ft if r["date"] == "2026-12-22"]
print(json.dumps(summarize_rows(dec22, "ALL_DEC22"), indent=2))
for sp in sorted(set(r["sport"] for r in dec22)):
    sub = [r for r in dec22 if r["sport"] == sp]
    print(json.dumps(summarize_rows(sub, f"DEC22_{sp}"), indent=2))
    for mk in sorted(set(r["market"] for r in sub)):
        msub = [r for r in sub if r["market"] == mk]
        if len(msub) >= 10:
            s = summarize_rows(msub, f"DEC22_{sp}_{mk}")
            print(f"  {s['label']}: n={s['n']}, g={s['games']}, hit={s['hit']:.4f}, cal={s['mean_cal_p']:.4f}, ask={s['mean_ask']:.4f}, dB={s['dBrier_cal_vs_ask']:+.5f}, dLL={s['dLL_cal_vs_ask']:+.5f}, ROI={s['roi_ask_ceil']:+.4f}")

print("\n=== STEP 1B: FORWARD TRACKER FULL DEC 3-22 BY SPORT ===")
for sp in sorted(set(r["sport"] for r in all_ft)):
    sub = [r for r in all_ft if r["sport"] == sp]
    s = summarize_rows(sub, f"ALL_{sp}")
    print(f"{s['label']}: n={s['n']}, g={s['games']}, dates={s['dates']}({s['n_dates']}d), hit={s['hit']:.4f}, cal={s['mean_cal_p']:.4f}, mod={s['mean_model_p']:.4f}, ask={s['mean_ask']:.4f}, dB_ask={s['dBrier_cal_vs_ask']:+.5f} {s['dBrier_ci']}, dLL_ask={s['dLL_cal_vs_ask']:+.5f} {s['dLL_ci']}, dB_mid={s.get('dBrier_cal_vs_mid')}, ROI={s['roi_ask_ceil']:+.4f}")

# Check game_lines.db tables and CFB/CBB presence
print("\n=== GAME_LINES.DB & CFB/CBB INVENTORY ===")
gl_path = ROOT / "data/game_lines.db"
if gl_path.exists():
    con = sqlite3.connect(f"file:{gl_path}?mode=ro", uri=True)
    tabs = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    for t in tabs:
        cnt = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")').fetchall()]
        print(f"  {t}: n={cnt}, cols={cols}")
    con.close()
else:
    print("  game_lines.db MISSING")

# Check CFB files in data/ and research/
cfb_files = list(ROOT.glob("data/*cfb*")) + list(ROOT.glob("data/*ncaaf*")) + list(ROOT.glob("research/freebuff_runs/*cfb*")) + list(ROOT.glob("research/freebuff_runs/*ncaab*")) + list(ROOT.glob("research/freebuff_runs/*nfl*"))
print("CFB/CBB/NFL files:", [str(p.relative_to(ROOT)) for p in sorted(cfb_files)[:30]])
