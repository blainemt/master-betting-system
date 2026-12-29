#!/usr/bin/env python3
"""Round 506: score Scout #380 on settled chalk_capture NFL TOTAL legs.

Exposed diagnostic on already-settled real-Kalshi legs. Read-only on chalk_capture.
Writes only under round_506/ and the look ledger.
"""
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
SAMPLE_ID = "scout380_nfl_kalshi_total_dec2_17_2026"
SEED = 506380
BOOT = 2000
CLIP = 0.001
ASK_LO, ASK_HI = 0.88, 0.995
LOW_MEDIAN = 41.0
DEEP = 7.0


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


def median_of(rs):
    pts = []
    for d in rs:
        mid = (d["ask"] + d["bid"]) / 2
        p = mid if d["side"] == "yes" else 1 - mid
        pts.append((d["strike"], p))
    above = [q for q in pts if q[1] >= 0.5]
    below = [q for q in pts if q[1] <= 0.5]
    if not above or not below:
        return None
    a = min(above, key=lambda q: q[0])
    b = max(below, key=lambda q: q[0])
    if a[1] == b[1]:
        return a[0]
    return a[0] + (a[1] - 0.5) / (a[1] - b[1]) * (b[0] - a[0])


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
    events = defaultdict(list)
    for d in raw:
        events[d["ticker"].split("-")[1]].append(d)
    rows = []
    for e, rs in events.items():
        M = median_of(rs)
        if M is None:
            continue
        for d in rs:
            tk, side = d["ticker"], d["side"]
            ask, bid = float(d["ask"]), float(d["bid"])
            mid = (ask + bid) / 2
            y = 1 if settled[tk] == side else 0
            fee = 0.07 * ask * (1 - ask)
            rows.append({
                "ticker": tk, "side": side, "cluster": e, "pt_date": d["pt_date"],
                "strike": float(d["strike"]), "median": float(M),
                "low_total": int(M <= LOW_MEDIAN),
                "cushion": float(abs(d["strike"] - M)),
                "deep": int(abs(d["strike"] - M) >= DEEP),
                "leg_type": "under" if side == "no" else "over",
                "ask": ask, "bid": bid, "mid": mid, "fee": fee, "outcome": y,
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
    for d in range(BOOT):
        idx = rng.integers(0, len(keys), size=len(keys))
        arr = np.concatenate([np.asarray(by[keys[j]], float) for j in idx])
        draws[d] = arr.mean()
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
    for d in range(BOOT):
        pa = rng.integers(0, len(ka), size=len(ka))
        pb = rng.integers(0, len(kb), size=len(kb))
        va = np.concatenate([np.asarray(by_a[ka[j]], float) for j in pa])
        vb = np.concatenate([np.asarray(by_b[kb[j]], float) for j in pb])
        draws[d] = va.mean() - vb.mean()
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
    blocked = [r for r in rows if r["low_total"] and r["deep"] and r["leg_type"] == "under"]
    deep_under = [r for r in rows if r["deep"] and r["leg_type"] == "under"]
    deep_over = [r for r in rows if r["deep"] and r["leg_type"] == "over"]

    primary = mean_boot([r["y_minus_ask_fee"] for r in blocked],
                        [r["cluster"] for r in blocked], SEED)
    primary["desc"] = desc(blocked)
    secondary = diff_boot([r["y_minus_mid"] for r in deep_under],
                          [r["cluster"] for r in deep_under],
                          [r["y_minus_mid"] for r in deep_over],
                          [r["cluster"] for r in deep_over], SEED + 1)
    secondary["under_desc"] = desc(deep_under)
    secondary["over_desc"] = desc(deep_over)

    sys.path.insert(0, str(ROOT / "research/model_continuous"))
    import look_ledger
    look_ledger.register_look(SAMPLE_ID, "506", "low_total_deep_under_hit_minus_ask_fee",
                              primary["effect"], primary["ci95_game_bootstrap"], primary["n"])
    look_ledger.register_look(SAMPLE_ID, "506", "deep_under_minus_deep_over_hit_minus_mid",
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

    overlap = 0
    r501 = ROOT / "research/model_continuous/round_501/scout255_ask_cent_result.json"
    if r501.exists():
        d501 = json.loads(r501.read_text())
        s501 = {(r.get("ticker"), r.get("side")) for r in (d501.get("rows") or [])}
        overlap = sum(1 for r in rows if (r["ticker"], r["side"]) in s501)

    descriptive = {
        "all": desc(rows),
        "deep_under": desc(deep_under),
        "deep_over": desc(deep_over),
        "blocked_low_deep_under": desc(blocked),
        "deep_under_by_low": {
            "low": desc([r for r in deep_under if r["low_total"]]),
            "other": desc([r for r in deep_under if not r["low_total"]]),
        },
        "deep_over_by_low": {
            "low": desc([r for r in deep_over if r["low_total"]]),
            "other": desc([r for r in deep_over if not r["low_total"]]),
        },
        "by_low_and_side_and_deep": {
            f"{'low' if low else 'other'}_{side}_{'deep' if deep else 'shallow'}": desc(
                [r for r in rows if bool(r["low_total"]) == low and r["leg_type"] == side
                 and bool(r["deep"]) == deep])
            for low in (False, True) for side in ("under", "over") for deep in (False, True)
        },
        "by_date": {},
        "by_ask_band": {},
    }
    for dt in sorted(set(r["pt_date"] for r in rows)):
        descriptive["by_date"][dt] = desc([r for r in rows if r["pt_date"] == dt])
    bands = {"0.88-0.93": (0.88, 0.93 + 1e-9), "0.93-0.95": (0.93, 0.95 + 1e-9),
             "0.95-0.995": (0.95, 0.995 + 1e-9)}
    for lab, (lo, hi) in bands.items():
        descriptive["by_ask_band"][lab] = desc([r for r in rows if lo <= r["ask"] < hi])

    result = {
        "round": "506",
        "hypothesis": "Scout #380: on settled real-Kalshi NFL KXNFLTOTAL chalk legs, low-total (median <= 41) deep under legs (cushion >= 7) hit below ask + fee (primary), and deep unders beat the mid by less than deep overs across all totals (secondary).",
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
            "deep_under": len(deep_under), "deep_over": len(deep_over),
            "blocked_low_deep_under": len(blocked),
            "overlap_with_round501_rows": overlap,
        },
        "primary_blocked_low_deep_under_hit_minus_ask_fee": primary,
        "secondary_deep_under_minus_deep_over_hit_minus_mid": secondary,
        "descriptive": descriptive,
        "rows": rows,
    }
    (ROUND / "scout380_nfl_total_result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    brief = {k: v for k, v in result.items() if k not in ("rows", "descriptive")}
    print(json.dumps(brief, indent=2))
    print(json.dumps({"all": descriptive["all"],
                      "blocked": descriptive["blocked_low_deep_under"],
                      "by_cell": descriptive["by_low_and_side_and_deep"]}, indent=2))


if __name__ == "__main__":
    main()
