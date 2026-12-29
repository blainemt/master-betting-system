#!/usr/bin/env python3
"""Target 4: 1Q / 1H fractional scaling shortcuts.

Tests whether Kalshi/books set 1Q/1H totals and spreads as crude constant
fractions of full-game lines, and compares the implied ratios with actual
2026-27 NBA quarter-score empirical ratios and settled period-market tail
calibration.

Research only. Read-only inputs. No bets/APIs.
"""
from __future__ import annotations

import glob
import json
import math
import re
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from fbq_pe_common import FR, INPUTS, PERIOD_DIR, ROOT, dump_json, summary_table

warnings.filterwarnings("ignore")
T0 = time.time()
STEM = "fbq_pe_target4_period_scaling"
OUT_JSON = FR / f"{STEM}.json"
OUT_MD = FR / f"{STEM}.md"
SUMMARY_DIR = ROOT / "data/raw/nba_v2/summary"


def log(msg):
    print(f"[T4 {time.time()-T0:6.1f}s] {msg}", flush=True)


def parse_strike_from_ticker(tkr):
    suf = str(tkr).rsplit("-", 1)[-1]
    m = re.search(r"(\d+)$", suf)
    if not m:
        return np.nan
    return int(m.group(1))


def ticker_event(tkr):
    parts = str(tkr).split("-")
    return parts[1] if len(parts) >= 2 else ""


def ticker_series(tkr):
    return str(tkr).split("-")[0]


def load_period_meta():
    rows = []
    for f in sorted(glob.glob(str(PERIOD_DIR / "mk_*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for r in d:
            rows.append({
                "ticker": r.get("ticker"),
                "series": ticker_series(r.get("ticker")),
                "event_ticker": r.get("event_ticker") or "",
                "event": ticker_event(r.get("ticker")),
                "floor_strike": r.get("floor_strike"),
                "result": r.get("result"),
                "market_status": r.get("status"),
            })
    df = pd.DataFrame(rows).drop_duplicates("ticker")
    df["y"] = np.where(df["result"].astype(str).str.lower() == "yes", 1.0,
                       np.where(df["result"].astype(str).str.lower() == "no", 0.0, np.nan))
    return df


def load_period_snapshots(meta):
    snap = json.load(open(PERIOD_DIR / "snapshots.json"))["snaps"]
    rows = []
    for tkr, v in snap.items():
        c = v.get("c") if isinstance(v, dict) else None
        if not isinstance(c, dict):
            continue
        try:
            bid = float(c.get("bid")); ask = float(c.get("ask"))
        except Exception:
            continue
        if not (0 <= bid < ask <= 1):
            continue
        rows.append({"ticker": tkr, "series": ticker_series(tkr), "event": ticker_event(tkr),
                     "bid": bid, "ask": ask, "mid": (bid + ask) / 2.0,
                     "quote_ts": c.get("ts"), "T": v.get("T"), "S": v.get("S")})
    df = pd.DataFrame(rows)
    df = df.merge(meta[["ticker", "floor_strike", "y", "result"]], on="ticker", how="left")
    df["spread"] = df["ask"] - df["bid"]
    return df


def parse_full_snapshot_main_line(series_name):
    """From kalshi_pregame_snapshots, return event -> (main_line, mid, n_strikes, snapshot_id)."""
    cols = ["snapshot_id", "sport", "series", "ticker", "game_start_utc", "minutes_to_tip",
            "pregame", "side", "bid", "ask"]
    k = pd.read_parquet(INPUTS / "kalshi_pregame_snapshots.parquet", columns=cols)
    k = k[(k["series"] == series_name) & (k["side"].astype(str).str.lower() == "yes")].copy()
    k["bid"] = pd.to_numeric(k["bid"], errors="coerce")
    k["ask"] = pd.to_numeric(k["ask"], errors="coerce")
    k["mtt"] = pd.to_numeric(k["minutes_to_tip"], errors="coerce")
    k["pregame_b"] = k["pregame"].fillna(False).astype(bool)
    k = k[k["pregame_b"] & (k["mtt"] > 0) & (k["bid"] >= 0) & (k["ask"] <= 1) & (k["ask"] > k["bid"])].copy()
    k["mid"] = (k["bid"] + k["ask"]) / 2.0
    k["event"] = k["ticker"].map(ticker_event)
    # choose the snapshot closest to tip per event, then keep all strikes at that snapshot_id
    best = k.loc[k.groupby("event")["mtt"].idxmin(), ["event", "snapshot_id"]].drop_duplicates("event")
    kk = k.merge(best, on=["event", "snapshot_id"], how="inner").copy()
    out = []
    for ev, g in kk.groupby("event"):
        g = g.copy()
        g["our_line"] = g["ticker"].map(parse_strike_from_ticker) - 0.5
        g = g.dropna(subset=["our_line"])
        if len(g) == 0:
            continue
        g["dist"] = (g["mid"] - 0.5).abs()
        best = g.sort_values("dist").iloc[0]
        out.append({"event": ev, "full_line": float(best["our_line"]), "full_mid_at_main": float(best["mid"]),
                    "n_strikes": int(len(g)), "snapshot_id": str(best["snapshot_id"]),
                    "sport": best["sport"]})
    return pd.DataFrame(out)


def period_main_lines(psnap, series_name):
    s = psnap[psnap["series"] == series_name].copy()
    s = s.dropna(subset=["floor_strike"])
    s["dist"] = (s["mid"] - 0.5).abs()
    # one main line per event (closest to 0.5); if tie use higher mid closest
    idx = s.groupby("event")["dist"].idxmin()
    out = s.loc[idx].copy()
    out["period_line"] = out["floor_strike"].astype(float).abs()
    return out[["event", "period_line", "mid", "bid", "ask", "floor_strike", "ticker"]]


def ratio_stats(df, period_col, full_col, label, frac=None):
    x = df[full_col].to_numpy(float)
    y = df[period_col].to_numpy(float)
    ok = np.isfinite(x) & np.isfinite(y) & (x > 0)
    x, y = x[ok], y[ok]
    if len(x) < 5:
        return None
    r = y / x
    b, a = np.polyfit(x, y, 1)
    pred = a + b * x
    resid = y - pred
    out = {
        "ratio_test": label, "n_games": int(len(x)),
        "period_mean": float(y.mean()), "full_mean": float(x.mean()),
        "ratio_mean": float(r.mean()), "ratio_median": float(np.median(r)),
        "ratio_sd": float(r.std(ddof=1)), "ratio_p10": float(np.percentile(r, 10)),
        "ratio_p90": float(np.percentile(r, 90)),
        "ols_slope": float(b), "ols_intercept": float(a),
        "ols_resid_sd": float(resid.std(ddof=1)), "pearson_r": float(np.corrcoef(x, y)[0, 1]),
        "pct_within_2pp_of_frac": float(100 * np.mean(np.abs(r - frac) <= 0.02)) if frac else None,
    }
    return out


def main():
    log("loading period metadata and snapshots")
    meta = load_period_meta()
    psnap = load_period_snapshots(meta)
    log(f"period meta {len(meta)} snapshots {len(psnap)} series={sorted(psnap['series'].dropna().unique())[:12]}")
    psnap["et_date"] = pd.to_datetime(psnap["quote_ts"], unit="s", utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    psnap = psnap[~psnap["et_date"].isin(["2026-11-28", "2026-11-29"])]

    # ratio tests for period vs full-game Kalshi lines
    full_map = {
        "KXNBA1QTOTAL": ("KXNBATOTAL", "total", 0.25),
        "KXNBA1HTOTAL": ("KXNBATOTAL", "total", 0.50),
        "KXNBA1QSPREAD": ("KXNBASPREAD", "spread", 0.25),
        "KXNBA1HSPREAD": ("KXNBASPREAD", "spread", 0.50),
        "KXNHL1PTOTAL": ("KXNHLTOTAL", "total", None),
        "KXNHL1PSPREAD": ("KXNHLSPREAD", "spread", None),
    }
    full_lines = {}
    for pser, (fser, kind, frac) in full_map.items():
        if fser not in full_lines:
            full_lines[fser] = parse_full_snapshot_main_line(fser)
            log(f"full {fser}: {len(full_lines[fser])} events")
        pl = period_main_lines(psnap, pser)
        j = pl.merge(full_lines[fser][["event", "full_line"]], on="event", how="inner")
        j = j[j["full_line"] > 0].copy()
        j["ratio"] = j["period_line"] / j["full_line"]
        full_lines[pser + "_joined"] = j

    ratio_rows = []
    for pser, (fser, kind, frac) in full_map.items():
        j = full_lines.get(pser + "_joined")
        if j is None or len(j) == 0:
            continue
        rs = ratio_stats(j, "period_line", "full_line", f"{pser}|{kind}", frac)
        if rs:
            ratio_rows.append(rs)

    # empirical NBA quarter-score ratios (2026-27 summary files)
    log("parsing NBA summary linescores")
    emp = []
    for f in sorted(glob.glob(str(SUMMARY_DIR / "*.json"))):
        try:
            d = json.load(open(f))
            comp = d["header"]["competitions"][0]
        except Exception:
            continue
        comps = comp.get("competitors", [])
        if len(comps) != 2:
            continue
        ls = []
        for c in comps:
            scores = [int(x.get("displayValue")) for x in c.get("linescores", []) if str(x.get("displayValue", "")).isdigit()]
            if len(scores) < 4:
                ls = []
                break
            ls.append(scores)
        if not ls:
            continue
        h = ls[0]; a = ls[1]
        full = sum(h) + sum(a)
        q1 = h[0] + a[0]
        h1 = sum(h[:2]) + sum(a[:2])
        q1_margin = abs(h[0] - a[0])
        h1_margin = abs(sum(h[:2]) - sum(a[:2]))
        full_margin = abs(sum(h) - sum(a))
        if full <= 0 or full_margin <= 0:
            continue
        emp.append({
            "date": str(comp.get("date", ""))[:10], "full_total": full, "q1_total": q1, "h1_total": h1,
            "q1_ratio": q1 / full, "h1_ratio": h1 / full,
            "full_margin": full_margin, "q1_margin": q1_margin, "h1_margin": h1_margin,
            "q1_spread_ratio": q1_margin / full_margin, "h1_spread_ratio": h1_margin / full_margin,
        })
    emp = pd.DataFrame(emp)
    log(f"empirical NBA games {len(emp)}")
    emp_stats = []
    for col, full_col, label in [
        ("q1_total", "full_total", "NBA_emp|1Q_total|ratio"),
        ("h1_total", "full_total", "NBA_emp|1H_total|ratio"),
    ]:
        rs = ratio_stats(emp, col, full_col, label, 0.25 if "1Q" in label else 0.50)
        if rs:
            emp_stats.append(rs)
    for col_p, col_f, label, frac in [
        ("q1_margin", "full_margin", "NBA_emp|1Q_spread|ratio", 0.25),
        ("h1_margin", "full_margin", "NBA_emp|1H_spread|ratio", 0.50),
    ]:
        ok = emp[col_f] > 0
        rr = emp.loc[ok, col_p] / emp.loc[ok, col_f]
        emp_stats.append({
            "ratio_test": label, "n_games": int(ok.sum()),
            "ratio_mean": float(rr.mean()), "ratio_median": float(rr.median()),
            "ratio_sd": float(rr.std(ddof=1)),
            "ratio_p10": float(rr.quantile(0.1)), "ratio_p90": float(rr.quantile(0.9)),
        })
    # 1Q/1H ratio empirical and book
    emp["h1_over_q1"] = emp["h1_total"] / emp["q1_total"]
    emp_1hq1 = {"n_games": int(len(emp)), "mean": float(emp["h1_over_q1"].mean()),
                "median": float(emp["h1_over_q1"].median()), "sd": float(emp["h1_over_q1"].std(ddof=1))}

    # period quote tail calibration using settled results
    log("period quote tail calibration")
    cal = psnap[psnap["y"].notna()].copy()
    cal["tail_prob"] = np.maximum(cal["mid"], 1 - cal["mid"])
    cal["tail_hit"] = np.where(cal["mid"] >= 0.5, cal["y"], 1 - cal["y"])
    cal["side"] = np.where(cal["mid"] >= 0.5, "yes_floor", "no_ceiling")
    cal_rows = []
    for (ser, side), s in cal.groupby(["series", "side"], observed=True):
        for lo, hi in [(0.85, 0.90), (0.90, 0.95), (0.95, 0.98), (0.98, 1.0001)]:
            ss = s[(s["tail_prob"] >= lo) & (s["tail_prob"] < hi)]
            if len(ss) < 15:
                continue
            cal_rows.append({
                "series": ser, "side": side, "bucket": f"{int(lo*100)}-{int(min(hi,1)*100)}",
                "n": int(len(ss)), "mean_book_prob": float(ss["tail_prob"].mean()),
                "emp_hit_rate": float(ss["tail_hit"].mean()),
                "tail_residual_emp_minus_book": float(ss["tail_hit"].mean() - ss["tail_prob"].mean()),
                "mean_spread": float(ss["spread"].mean()),
            })
    cal_tbl = pd.DataFrame(cal_rows)

    # period quote volume/spread summary
    qsum = []
    for ser, s in psnap.groupby("series"):
        qsum.append({"series": ser, "n_quotes": int(len(s)), "n_events": int(s["event"].nunique()),
                     "mean_spread": float(s["spread"].mean()), "share_with_result": float(s["y"].notna().mean())})

    out = {
        "study": STEM,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "inputs": {
            "period_snapshot_rows": int(len(psnap)),
            "period_series": sorted(psnap["series"].dropna().unique().tolist()),
            "empirical_nba_games": int(len(emp)),
            "empirical_date_min": str(emp["date"].min()) if len(emp) else None,
            "empirical_date_max": str(emp["date"].max()) if len(emp) else None,
        },
        "ratio_tests_kalshi": ratio_rows,
        "ratio_tests_empirical_nba": emp_stats,
        "empirical_1h_over_1q_total": emp_1hq1,
        "period_quote_tail_calibration": cal_tbl.to_dict("records"),
        "period_quote_summary": qsum,
        "caveats": [
            "Kalshi period lines are the strike with mid closest to 0.5 at the single recorded snapshot per ticker; full-game lines are the strike closest to 0.5 at the last pregame snapshot per event.",
            "Ratio SD includes 0.5/1.0 point line rounding and different snapshot timestamps between period and full snapshots.",
            "Empirical ratios use 2026-27 NBA quarter linescores from data/raw/nba_v2/summary (344 games).",
            "Period outcome calibration uses Kalshi settled results joined from mk_*.json; no ROI/EDGE claim.",
        ],
    }
    dump_json(out, OUT_JSON)

    md = [f"# Target 4 — 1Q / 1H Fractional Scaling Shortcuts\n",
          f"Generated {out['generated_utc']}. Research only; read-only inputs.\n",
          "**Question:** Are 1Q/1H lines just constant fractions (0.25x / 0.50x) of full-game lines, or do they track true period-specific variance/script?\n",
          "## Inputs\n", summary_table([out["inputs"]]),
          "## Kalshi period line / full-game line ratios\n",
          summary_table(ratio_rows),
          "## Empirical 2026-27 NBA ratio tests (actual quarter scores)\n",
          summary_table(emp_stats),
          "### Empirical 1H total / 1Q total\n", summary_table([emp_1hq1]),
          "## Period quote tail calibration (settled results)\n",
          summary_table(cal_tbl.to_dict("records") if len(cal_tbl) else []),
          "## Period quote summary by series\n", summary_table(qsum),
          "## Caveats\n", "\n".join(f"- {c}" for c in out["caveats"]) + "\n"]
    OUT_MD.write_text("\n".join(md))
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}")


if __name__ == "__main__":
    main()
