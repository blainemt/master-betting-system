#!/usr/bin/env python3
"""CLA-960 follow-up passes.

F1  As-of feasibility of a sportsbook "fair" price: Odds API game_snapshots (prices only, no outcomes),
    December 2026. A snapshot taken for an earlier tip block also lists later games, so it is a true
    as-of book line for them. Measures coverage of an as-of line >= 60 min before tip and how far the
    consensus moves between that line and the last pre-tip snapshot (the look-ahead carried by a "close").
F2  Isolated walk-forward tests of the two post hoc cells from wf_recipes.py:
    (a) YES-side legs at mid 95c+ on the tracker panel, (b) model >= mid + 3 pp at mid 90c+.
Writes wf_followup_results.json beside this file.
"""
import glob
import json
import math
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-960_scripts")
import wf_recipes as W  # noqa: E402

B = "/workspace/master-betting/data/odds_api_historical/game_snapshots"
OUT = W.R + "/CLA-960_scripts/wf_followup_results.json"
US = {"draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "fanatics", "pinnacle", "circasports",
      "lowvig", "betonlineag", "bovada"}


def imp(am):
    return 100.0 / (am + 100.0) if am > 0 else (-am) / (-am + 100.0)


def f1():
    out = {}
    for sp in ("nba", "nhl", "nfl", "ncaab", "ncaaf"):
        recs = []
        for f in sorted(glob.glob(B + "/sport=%s/snap_202612*.parquet" % sp)):
            df = pd.read_parquet(f, columns=["snapshot_ts", "event_id", "commence_time", "home_team", "bookmaker",
                                             "market", "outcome", "point", "price"])
            if df.empty:
                continue
            df = df[df["bookmaker"].isin(US)]
            if df.empty:
                continue
            snap = pd.Timestamp(df["snapshot_ts"].iloc[0]).tz_convert(None) if pd.Timestamp(df["snapshot_ts"].iloc[0]).tzinfo else pd.Timestamp(df["snapshot_ts"].iloc[0])
            tips = pd.to_datetime(df.groupby("event_id")["commence_time"].first(), utc=True).dt.tz_convert(None)
            lead = (tips - snap).dt.total_seconds() / 60.0
            ishome = df["outcome"] == df["home_team"]
            tot = df[(df["market"] == "totals") & (df["outcome"] == "Over")].groupby("event_id")["point"].median()
            spr = df[(df["market"] == "spreads") & ishome].groupby("event_id")["point"].median()
            h = df[df["market"] == "h2h"].copy()
            pr = h["price"].astype(float)
            h["imp"] = np.where(pr > 0, 100.0 / (pr + 100.0), (-pr) / (-pr + 100.0))
            h["hi"] = np.where(h["outcome"] == h["home_team"], h["imp"], 0.0)
            gb = h.groupby(["event_id", "bookmaker"]).agg(s=("imp", "sum"), n=("imp", "size"), hi=("hi", "sum"))
            gb = gb[(gb["n"] == 2) & (gb["hi"] > 0)]
            ph = (gb["hi"] / gb["s"]).groupby(level=0).median()
            for ev, ld in lead.items():
                if ld < -1 or ld > 36 * 60:
                    continue
                recs.append((ev, float(ld), float(tot[ev]) if ev in tot.index else None,
                             float(spr[ev]) if ev in spr.index else None,
                             float(ph[ev]) if ev in ph.index else None, 0))
        by = defaultdict(list)
        for r in recs:
            by[r[0]].append(r[1:])
        n_ev = len(by)
        cov60 = cov_win = 0
        dT, dS, dP, leads = [], [], [], []
        for ev, rows in by.items():
            rows.sort(key=lambda x: x[0])  # ascending lead = closest to tip first
            fin = [r for r in rows if r[0] <= 30]
            aso = [r for r in rows if r[0] >= 60]
            if aso:
                cov60 += 1
            win = [r for r in aso if r[0] <= 180]
            if win:
                cov_win += 1
            if fin and win:
                a, c = win[0], fin[0]
                leads.append(a[0])
                if a[1] is not None and c[1] is not None:
                    dT.append(c[1] - a[1])
                if a[2] is not None and c[2] is not None:
                    dS.append(c[2] - a[2])
                if a[3] is not None and c[3] is not None:
                    dP.append(100 * (c[3] - a[3]))

        def q(v):
            if not v:
                return None
            a = np.abs(np.array(v))
            return {"n": len(v), "sd": round(float(np.std(v)), 3), "mean_abs": round(float(a.mean()), 3),
                    "p50_abs": round(float(np.median(a)), 3), "p90_abs": round(float(np.quantile(a, 0.9)), 3),
                    "share_ge1": round(float((a >= 1).mean()), 3), "share_ge2": round(float((a >= 2).mean()), 3)}
        out[sp] = {"events": n_ev, "snap_rows": len(recs), "cov_any_asof_ge60min": round(cov60 / max(1, n_ev), 3),
                   "cov_asof_60_180min": round(cov_win / max(1, n_ev), 3),
                   "asof_lead_min_median": round(float(np.median(leads)), 1) if leads else None,
                   "total_move_pts": q(dT), "spread_move_pts": q(dS), "home_prob_move_pp": q(dP)}
        print("F1", sp, json.dumps(out[sp]))
    return out


def f2():
    trk, per, mlb, plc = W.load()
    out = {}
    # (a) YES side at mid 95c+
    A = [r for r in trk if r["side"] == "Y" and r["m"] >= 0.95]
    t = {"all": W.summ(A)}
    for k in sorted({r["cls"] for r in A}):
        s = [r for r in A if r["cls"] == k]
        if len(s) >= 20:
            t[k] = W.summ(s)
    t["half1_dec03_14"] = W.summ([r for r in A if r["d"] <= "2026-12-14"])
    t["half2_dec15_26"] = W.summ([r for r in A if r["d"] >= "2026-12-15"])
    n = len(A)
    miss = n - sum(r["y"] for r in A)
    t["misses"] = {"observed": miss, "expected_at_mid": round(sum(1 - r["m"] for r in A), 1),
                   "expected_at_ask": round(sum(1 - r["a"] for r in A), 1)}
    wf = W.wf_shift([r for r in trk if r["m"] >= 0.80], lambda r: (r["side"], W.band(r["m"])))
    cellrows = [r for r in wf if r["side"] == "Y" and r["m"] >= 0.95]
    t["wf_cell_shift"] = W.dbrier(cellrows)
    t["wf_cell_mean_shift_pp"] = round(100 * float(np.mean([r["sh"] for r in cellrows])), 2) if cellrows else None
    # same cell on the period panel and placed legs (replication)
    t["replication_period_panel"] = W.summ([r for r in per if r["side"] == "Y" and r["m"] >= 0.95])
    t["replication_mlb"] = W.summ([r for r in mlb if r["side"] == "Y" and r["m"] >= 0.95])
    out["a_yes_95plus"] = t

    # (b) model >= mid + 3 pp at mid 90c+
    T = [dict(r, e=r["cp"] - r["m"]) for r in trk if r["cp"] is not None and r["m"] >= 0.85]
    Fl = [r for r in T if r["e"] >= 0.03]
    t = {"m90_all": W.summ([r for r in Fl if r["m"] >= 0.90]), "m85_90_all": W.summ([r for r in Fl if r["m"] < 0.90])}
    for k in sorted({r["cls"] for r in Fl}):
        s = [r for r in Fl if r["cls"] == k and r["m"] >= 0.90]
        if len(s) >= 20:
            t["m90/" + k] = W.summ(s)
    t["m90_half1"] = W.summ([r for r in Fl if r["m"] >= 0.90 and r["d"] <= "2026-12-14"])
    t["m90_half2"] = W.summ([r for r in Fl if r["m"] >= 0.90 and r["d"] >= "2026-12-15"])
    by_w = defaultdict(list)
    for r in Fl:
        if r["m"] >= 0.90:
            by_w[int(round(100 * r["w"]))].append(r)
    for w in sorted(by_w):
        t["m90/width_%dc" % w] = W.summ(by_w[w])
    # walk-forward: shift for flagged legs at 90c+ learned on strictly earlier dates
    wf = W.wf_shift([dict(r, fl=(r["e"] >= 0.03)) for r in T if r["m"] >= 0.90], lambda r: r["fl"])
    fl = [r for r in wf if r["fl"]]
    t["wf_flag_shift_flagged"] = W.dbrier(fl)
    t["wf_flag_shift_all90"] = W.dbrier(wf)
    t["wf_flag_mean_shift_pp"] = round(100 * float(np.mean([r["sh"] for r in fl])), 2) if fl else None
    # per-date sign count of the flagged gap
    byd = defaultdict(list)
    for r in Fl:
        if r["m"] >= 0.90:
            byd[r["d"]].append(r["y"] - r["m"])
    t["dates_positive"] = "%d of %d" % (sum(1 for v in byd.values() if np.mean(v) > 0), len(byd))
    out["b_model_ge3_at_90"] = t
    for k, v in out.items():
        print("F2", k)
        for k2, v2 in v.items():
            print("    ", k2, json.dumps(v2))
    return out


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "f2"
    res = {"F2": f2()} if which == "f2" else {"F1": f1()}
    with open(OUT.replace(".json", "_%s.json" % which), "w") as f:
        json.dump(res, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
