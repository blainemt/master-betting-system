#!/usr/bin/env python3
"""Round 508: score Scout #386 on settled chalk_capture NFL primetime TOTAL over legs.

Exposed diagnostic on already-settled real-Kalshi legs. Read-only on chalk_capture.
Writes only under round_508/ and the look ledger.
"""
import datetime
import glob
import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
D = ROOT / "research/strategy_lab/chalk_capture/data"
SAMPLE_ID = "scout386_nfl_kalshi_primetime_total_dec3_17_2026"
SEED = 508386
BOOT = 2000
CLIP = 0.001
ASK_LO, ASK_HI = 0.88, 0.995


def is_primetime(occ):
    if not isinstance(occ, str) or "T" not in occ:
        return False
    date_part, time_part = occ.split("T", 1)
    y, m, d = (int(x) for x in date_part.split("-"))
    wd = datetime.date(y, m, d).weekday()
    hhmm = time_part[:5]
    return (wd == 0 and hhmm == "04:20") or (wd == 1 and hhmm == "04:15")


def load_settled():
    settled = {}
    for line in (D / "settled.jsonl").open():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        tk, res = r.get("ticker"), r.get("result")
        if not tk:
            continue
        if tk in settled:
            if settled[tk] != res:
                raise SystemExit(f"conflicting settlement for {tk}")
            continue
        settled[tk] = res
    return settled


def build_rows():
    settled = load_settled()
    files = sorted(glob.glob(str(D / "snap_*.jsonl.gz")))
    best = {}
    for fi, f in enumerate(files):
        with gzip.open(f, "rt") as fh:
            for li, line in enumerate(fh):
                d = json.loads(line)
                if d.get("sport") != "NFL" or d.get("mtype") != "TOTAL":
                    continue
                tk, side = d.get("ticker"), d.get("side")
                if tk not in settled or settled[tk] not in ("yes", "no"):
                    continue
                if side not in ("yes", "no"):
                    continue
                ask, bid = d.get("ask"), d.get("bid")
                if not (isinstance(ask, (int, float)) and isinstance(bid, (int, float))):
                    continue
                if not (0 < bid < ask < 1):
                    continue
                if not (ASK_LO - 1e-9 <= ask <= ASK_HI + 1e-9):
                    continue
                if not (isinstance(d.get("spread"), (int, float)) and d["spread"] <= 0.05 + 1e-12):
                    continue
                if not (0 < d.get("hours_to_occ", 0) <= 16):
                    continue
                k = (tk, side)
                cand = (abs(d["hours_to_occ"] - 5.0), d.get("fetch_ts", ""), fi, li, d)
                if k not in best or cand[:4] < best[k][:4]:
                    best[k] = cand
    raw = [best[k][4] for k in sorted(best)]
    rows = []
    for d in raw:
        tk, side = d["ticker"], d["side"]
        ask, bid = float(d["ask"]), float(d["bid"])
        mid = (ask + bid) / 2
        y = 1 if settled[tk] == side else 0
        fee = 0.07 * ask * (1 - ask)
        rows.append({
            "ticker": tk, "side": side, "cluster": d["ticker"].split("-")[1],
            "pt_date": d["pt_date"], "strike": float(d["strike"]),
            "title": d.get("title"), "ask": ask, "bid": bid, "mid": mid,
            "fee": fee, "outcome": y, "primetime": is_primetime(d.get("occ")),
            "y_minus_mid": y - mid, "y_minus_ask": y - ask,
            "y_minus_ask_fee": y - ask - fee,
            "brier_ask": (ask - y) ** 2, "brier_mid": (mid - y) ** 2,
            "logloss_ask": -(y * math.log(max(CLIP, min(1 - CLIP, ask))) +
                             (1 - y) * math.log(max(CLIP, min(1 - CLIP, 1 - ask)))),
            "logloss_mid": -(y * math.log(max(CLIP, min(1 - CLIP, mid))) +
                             (1 - y) * math.log(max(CLIP, min(1 - CLIP, 1 - mid)))),
        })
    return rows


def mean_boot(vals, clusters, seed):
    by = defaultdict(list)
    for v, c in zip(vals, clusters):
        by[c].append(v)
    keys = sorted(by)
    rng = np.random.default_rng(seed)
    draws = np.empty(BOOT)
    for i in range(BOOT):
        idx = rng.integers(0, len(keys), size=len(keys))
        arr = np.concatenate([np.asarray(by[keys[j]], float) for j in idx])
        draws[i] = arr.mean()
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": len(vals), "games": len(keys), "effect": float(np.mean(vals)),
            "ci95_game_bootstrap": [float(lo), float(hi)]}


def diff_boot(vals_a, cl_a, vals_b, cl_b, seed):
    by_a, by_b = defaultdict(list), defaultdict(list)
    for v, c in zip(vals_a, cl_a):
        by_a[c].append(v)
    for v, c in zip(vals_b, cl_b):
        by_b[c].append(v)
    ka, kb = sorted(by_a), sorted(by_b)
    rng = np.random.default_rng(seed)
    draws = np.empty(BOOT)
    for i in range(BOOT):
        pa = rng.integers(0, len(ka), size=len(ka))
        pb = rng.integers(0, len(kb), size=len(kb))
        va = np.concatenate([np.asarray(by_a[ka[j]], float) for j in pa])
        vb = np.concatenate([np.asarray(by_b[kb[j]], float) for j in pb])
        draws[i] = va.mean() - vb.mean()
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n_a": len(vals_a), "n_b": len(vals_b), "games_a": len(ka), "games_b": len(kb),
            "effect": float(np.mean(vals_a) - np.mean(vals_b)),
            "ci95_game_bootstrap": [float(lo), float(hi)]}


def desc(rs):
    if not rs:
        return None
    y = np.array([r["outcome"] for r in rs], float)
    a = np.array([r["ask"] for r in rs])
    m = np.array([r["mid"] for r in rs])
    f = np.array([r["fee"] for r in rs])
    return {
        "n": len(rs), "games": len(set(r["cluster"] for r in rs)),
        "dates": len(set(r["pt_date"] for r in rs)),
        "hit_rate": float(y.mean()), "mean_ask": float(a.mean()), "mean_mid": float(m.mean()),
        "hit_minus_mid": float((y - m).mean()), "hit_minus_ask": float((y - a).mean()),
        "hit_minus_ask_fee": float((y - a - f).mean()),
        "brier_ask": float(np.mean([r["brier_ask"] for r in rs])),
        "brier_mid": float(np.mean([r["brier_mid"] for r in rs])),
        "logloss_ask": float(np.mean([r["logloss_ask"] for r in rs])),
        "logloss_mid": float(np.mean([r["logloss_mid"] for r in rs])),
    }


def main():
    rows = build_rows()
    pt = [r for r in rows if r["primetime"]]
    other = [r for r in rows if not r["primetime"]]
    pt_over = [r for r in pt if r["side"] == "yes"]
    pt_under = [r for r in pt if r["side"] == "no"]
    other_over = [r for r in other if r["side"] == "yes"]
    other_under = [r for r in other if r["side"] == "no"]

    primary = mean_boot([r["y_minus_ask_fee"] for r in pt_over],
                        [r["cluster"] for r in pt_over], SEED)
    primary["desc"] = desc(pt_over)
    secondary = diff_boot([r["y_minus_mid"] for r in pt_over], [r["cluster"] for r in pt_over],
                          [r["y_minus_mid"] for r in other_over],
                          [r["cluster"] for r in other_over], SEED + 1)
    secondary["primetime_over_desc"] = desc(pt_over)
    secondary["other_over_desc"] = desc(other_over)

    sys.path.insert(0, str(ROOT / "research/model_continuous"))
    import look_ledger
    look_ledger.register_look(SAMPLE_ID, "508", "primetime_alt_over_hit_minus_ask_fee",
                              primary["effect"], primary["ci95_game_bootstrap"], primary["n"])
    look_ledger.register_look(SAMPLE_ID, "508", "primetime_minus_other_over_hit_minus_mid",
                              secondary["effect"], secondary["ci95_game_bootstrap"],
                              secondary["n_a"] + secondary["n_b"])

    Z = 1.959963984540054

    def p_from(e, ci):
        se = (e - ci[0] if 0 <= e else ci[1] - e) / Z
        if se <= 0:
            return 1.0
        return math.erfc(abs(e) / se / math.sqrt(2))

    ps = [p_from(primary["effect"], primary["ci95_game_bootstrap"]),
          p_from(secondary["effect"], secondary["ci95_game_bootstrap"])]
    order = sorted(range(2), key=lambda i: ps[i])
    holm = [None, None]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, ps[i] * (2 - rank)))
        holm[i] = running
    primary["raw_p"] = ps[0]
    primary["holm_p"] = holm[0]
    secondary["raw_p"] = ps[1]
    secondary["holm_p"] = holm[1]

    overlap501 = 0
    r501 = ROOT / "research/model_continuous/round_501/scout255_ask_cent_result.json"
    if r501.exists():
        d501 = json.loads(r501.read_text())
        s501 = {(r.get("ticker"), r.get("side")) for r in (d501.get("rows") or [])}
        overlap501 = sum(1 for r in rows if (r["ticker"], r["side"]) in s501)

    overlap506 = 0
    r506 = ROOT / "research/model_continuous/round_506/scout380_nfl_total_result.json"
    if r506.exists():
        d506 = json.loads(r506.read_text())
        s506 = {(r.get("ticker"), r.get("side")) for r in (d506.get("rows") or [])}
        overlap506 = sum(1 for r in rows if (r["ticker"], r["side"]) in s506)

    descriptive = {
        "all": desc(rows),
        "primetime_all": desc(pt),
        "primetime_over": desc(pt_over),
        "primetime_under": desc(pt_under),
        "other_all": desc(other),
        "other_over": desc(other_over),
        "other_under": desc(other_under),
        "primetime_by_event": {},
        "primetime_by_date": {},
        "primetime_over_by_ask_band": {},
        "nonprimetime_by_event": {},
    }
    for ev in sorted(set(r["cluster"] for r in pt)):
        descriptive["primetime_by_event"][ev] = desc([r for r in pt if r["cluster"] == ev])
    for dt in sorted(set(r["pt_date"] for r in pt)):
        descriptive["primetime_by_date"][dt] = desc([r for r in pt if r["pt_date"] == dt])
    bands = {"0.88-0.93": (0.88, 0.93 + 1e-9), "0.93-0.95": (0.93, 0.95 + 1e-9),
             "0.95-0.995": (0.95, 0.995 + 1e-9)}
    for lab, (lo, hi) in bands.items():
        descriptive["primetime_over_by_ask_band"][lab] = desc(
            [r for r in pt_over if lo <= r["ask"] < hi])
    for ev in sorted(set(r["cluster"] for r in other)):
        descriptive["nonprimetime_by_event"][ev] = desc([r for r in other if r["cluster"] == ev])

    result = {
        "round": "508",
        "hypothesis": "Scout #386: on settled real-Kalshi NFL KXNFLTOTAL chalk legs, primetime (MNF/SNF) alt-over legs hit below ask + fee (primary), and beat the mid by less than non-primetime alt-over legs (secondary).",
        "sample_id": SAMPLE_ID,
        "status": "scored_exposed_diagnostic",
        "exposed_n": len(rows),
        "prospective_n": 0,
        "held_out_oos_n": 0,
        "promoted": False,
        "round450_opened": False,
        "cohort": {
            "matched_legs": len(rows),
            "games": len(set(r["cluster"] for r in rows)),
            "dates": len(set(r["pt_date"] for r in rows)),
            "primetime_legs": len(pt),
            "primetime_games": len(set(r["cluster"] for r in pt)),
            "primetime_events": sorted(set(r["cluster"] for r in pt)),
            "primetime_over_legs": len(pt_over),
            "primetime_under_legs": len(pt_under),
            "nonprimetime_legs": len(other),
            "nonprimetime_games": len(set(r["cluster"] for r in other)),
            "nonprimetime_over_legs": len(other_over),
            "nonprimetime_under_legs": len(other_under),
            "overlap_with_round501_rows": overlap501,
            "overlap_with_round506_rows": overlap506,
        },
        "primary_primetime_over_hit_minus_ask_fee": primary,
        "secondary_primetime_minus_other_over_hit_minus_mid": secondary,
        "descriptive": descriptive,
        "rows": rows,
    }
    (ROUND / "scout386_nfl_primetime_result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    brief = {k: v for k, v in result.items() if k not in ("rows", "descriptive")}
    print(json.dumps(brief, indent=2))
    print(json.dumps({"primetime_over": descriptive["primetime_over"],
                      "primetime_under": descriptive["primetime_under"],
                      "other_over": descriptive["other_over"],
                      "other_under": descriptive["other_under"]}, indent=2))


if __name__ == "__main__":
    main()
