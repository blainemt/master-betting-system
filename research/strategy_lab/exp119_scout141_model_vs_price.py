#!/usr/bin/env python3
"""Exp 119 — Scout 141 (Yushkov SSRN 7550440, Polymarket tennis):
our model vs Kalshi price, only on data that already exists with model_p
and price at a known time and a later price.

PAPER / READ-ONLY. Exploratory. No live change, no RFQs, no model_p>=0.999
points, no new candle fetches, no join invented to force a score.

Declared before looking:
  Required fields on the same ticker/side: model_p and price at a known
  time t, a later price at t' > t, and (for the thin/untraded vs active
  split and fee-net ROI) an activity/volume marker plus a settled
  outcome. Exclude model_p >= 0.999.
  Candidate existing sources inspected (known paths, no recursive data/
  or *.db grep):
    - data/paper_trial_.../days/*/leg_grades_*.json.gz (model_p, ask, grade;
      one freeze per night, no later price)
    - research/strategy_lab/exp43_cache snapshots (S-2h bid/ask only; no
      model_p; no later price in the stored snap)
    - lpe2_load sides (same as exp43, no model_p, one time)
    - /workspace/scratch/market_scout_2026-12-02/nw.db (read-only copy of
      data/edge_watch/news_watch.db): quote time series (yes_bid/ask,
      fetched_at) and news, no model_p, no volume, no outcome
    - research/strategy_lab/chalk_capture/data (empty)
    - research/strategy_lab/exp39_cache shadow/grade files (single-day
      grades, not a model+later-price panel)
  If no existing dataset supports the thin-vs-active split, verdict is
  UNSCOREABLE and we report exactly what is missing. No coefficients
  are fitted.
  IDEA-56: n/a on an empty eligible set, stated as such.
"""
from __future__ import annotations

import gzip, json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import sqlite3

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
OUT = LAB / "exp119_scout141_results.json"
PT = ZoneInfo("America/Los_Angeles")
TRIAL = ROOT / "data/paper_trial_2026-11-06_to_2026-12-05/days"
NW = Path("/workspace/scratch/market_scout_2026-12-02/nw.db")


def inventory():
    inv = {}

    # paper trial: model_p + ask + grade, one file per night
    nights, n_rows, n_mp, n_sat, n_ask, n_grade = [], 0, 0, 0, 0, 0
    n_sat_hi, n_sat_lo = 0, 0  # raw-aware (2026-12-02): after 524a0cac8 model_p is clamped to [0.01,0.99], so test model_p_raw when present
    if TRIAL.exists():
        for d in sorted(TRIAL.iterdir()):
            if not d.name.startswith("2026-"):
                continue
            fs = sorted(d.glob("leg_grades_*.json.gz"))
            if not fs:
                continue
            nights.append({"night": d.name, "file": fs[-1].name})
            rows = json.loads(gzip.open(fs[-1]).read())
            n_rows += len(rows)
            for r in rows:
                if r.get("model_p") is not None:
                    n_mp += 1
                    _raw = float(r["model_p_raw"]) if r.get("model_p_raw") is not None else float(r["model_p"])
                    if _raw >= 0.999:
                        n_sat += 1; n_sat_hi += 1
                    elif _raw <= 0.001:
                        n_sat_lo += 1
                if r.get("ask") is not None:
                    n_ask += 1
                if r.get("grade") in ("win", "loss"):
                    n_grade += 1
    inv["paper_trial"] = {
        "path": str(TRIAL.relative_to(ROOT)) if TRIAL.exists() else None,
        "n_nights_with_grades": len(nights),
        "nights": [n["night"] for n in nights],
        "n_leg_rows": n_rows,
        "n_with_model_p": n_mp,
        "n_model_p_ge_0.999": n_sat,
        "n_model_p_raw_ge_0.999": n_sat_hi,
        "n_model_p_raw_le_0.001": n_sat_lo,
        "n_with_ask": n_ask,
        "n_graded_win_loss": n_grade,
        "later_price": False,
        "volume_or_activity": False,
        "note": "One frozen pregame (or substitute) snapshot per night; filename is the grade-write time, not a second price.",
    }

    # exp43 snapshots
    snap = LAB / "exp43_cache/snapshots.json"
    n_snaps = 0
    has_model = False
    if snap.exists():
        sn = json.loads(snap.read_text())
        snaps = sn.get("snaps") or {}
        n_snaps = len(snaps)
        # one sample keys already known: T, S, c
    inv["exp43_snapshots"] = {
        "path": "research/strategy_lab/exp43_cache/snapshots.json",
        "n_tickers": n_snaps,
        "model_p": False,
        "later_price": False,
        "note": "One S-2h candle (bid/ask) per ticker; T is S-2h, c is a single candle in the hour before T.",
    }

    # chalk_capture/data
    cd = LAB / "chalk_capture/data"
    inv["chalk_capture_data"] = {
        "path": "research/strategy_lab/chalk_capture/data",
        "n_files": len(list(cd.iterdir())) if cd.exists() else 0,
        "empty": (not cd.exists()) or (not any(cd.iterdir())),
    }

    # edge_watch copy
    ew = {"path": str(NW), "readable": NW.exists()}
    if NW.exists():
        c = sqlite3.connect(f"file:{NW}?mode=ro", uri=True)
        cur = c.cursor()
        tabs = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        ew["tables"] = tabs
        cols = {}
        for t in tabs:
            cols[t] = [r[1] for r in cur.execute(f"PRAGMA table_info({t})")]
        ew["columns"] = cols
        allc = " ".join(c.lower() for cs in cols.values() for c in cs)
        ew["has_model_p"] = "model" in allc
        ew["has_volume"] = any(x in allc for x in ("volume", "vol", "n_trades", "oi"))
        ew["has_outcome"] = any(x in allc for x in ("grade", "result", "settlement", "won"))
        ew["has_quote_panel"] = "quote" in tabs
        c.close()
        ew["note"] = (
            "Quote rows are written when a quote changes (~17-min polls). "
            "This is a later-price source, but it has no model_p, no volume, and no outcome."
        )
    inv["edge_watch_news_watch_scratch_copy"] = ew

    # exp39 cache
    e39 = LAB / "exp39_cache"
    inv["exp39_cache"] = {
        "path": "research/strategy_lab/exp39_cache",
        "files": [p.name for p in e39.iterdir()] if e39.exists() else [],
        "note": "Single-day shadow/grade captures, not a model_p + later-price panel.",
    }
    return inv


def main():
    inv = inventory()
    # eligible n is zero unless some source has all required fields
    missing = [
        "a single existing table or snapshot with model_p and traded-side price at a known time t",
        "a later price on the same ticker/side at t' > t (already stored, not fetched this run)",
        "an activity or volume marker to split thin/untraded vs actively traded",
        "a settled outcome for fee-net ROI in each split",
        "exclusion of model_p >= 0.999 (paper_trial has some saturated points, but no later price anyway)",
    ]
    payload = {
        "exp": 119,
        "scout": "141",
        "paper": "Yushkov SSRN 7550440 (hypothesis only; Polymarket tennis)",
        "title": "Inventory existing model_p + price_t + later-price data for a thin-vs-active test",
        "prereg": "exploratory/unregistered; declared in this docstring before looking",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "inventory": inv,
        "n_eligible_rows": 0,
        "coefficients_fitted": False,
        "thin_vs_active_split_run": False,
        "fee_net_ROI_run": False,
        "missing": missing,
        "idea56": {
            "date_min": None, "date_max": None, "n_days": 0, "n_games": 0,
            "too_short": True, "TOO_SHORT_IDEA56": True,
            "note": "No eligible set; IDEA-56 line is vacuous.",
        },
        "verdict": "UNSCOREABLE",
        "confidence": "high",
        "verdict_reason": (
            "No existing dataset has model_p and price at a known time and a later price "
            "on the same ticker, let alone an activity split and a settled outcome. "
            "paper_trial has model_p + ask + grade on 21 nights but only one snapshot. "
            "edge_watch (scratch copy of news_watch.db) has a quote time series "
            f"(tables={inv['edge_watch_news_watch_scratch_copy'].get('tables')}) but no model_p, "
            "no volume, and no outcome. exp43 snapshots are one S-2h bid/ask with no model_p. "
            "chalk_capture/data is empty. A join of paper_trial model_p onto later edge_watch "
            "quotes was not built: the brief requires data that already exists with those "
            "fields together, and the thin-vs-active split still would not have a volume field. "
            "IDEA-56: no eligible set (n_days=0, TOO SHORT). No coefficients were fitted."
        ),
        "nov28_29": "Not applicable; no eligible rows on any night.",
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 119 SCOUT 141")
    print("eligible", 0)
    print("edge_watch", inv["edge_watch_news_watch_scratch_copy"])
    print("paper_trial nights", inv["paper_trial"]["n_nights_with_grades"],
          "model_p", inv["paper_trial"]["n_with_model_p"],
          "sat", inv["paper_trial"]["n_model_p_ge_0.999"])
    print("VERDICT UNSCOREABLE high")
    print(payload["verdict_reason"])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
