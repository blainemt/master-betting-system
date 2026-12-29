#!/usr/bin/env python3
"""CLA-691 shadow tail-shape audit (schema cla691.tailshape.v1).

RESEARCH PROTOTYPE - NOT EXECUTED in the CLA-691 run (python3 needed approval).
Shadow only: writes append-only audit rows; never changes p_leg (always the tight
Kalshi mid), never adds/removes legs, never places orders or RFQs, opens no SQLite.

Inputs:
  --pool   candidate legs JSON (list or {"legs": [...]}) with keys:
           ticker, sport, market (total_no_over|total_yes_over|spread_fav_floor|spread_dog_floor),
           line, close, close_src, book_update_ts, spread (favourite's spread, points),
           cushion (spread legs: points of cushion from the close in the leg's favour),
           mid, width, bid, quote_ts, slate_date, cla647_row_id (optional)
  --train  JSONL of past games: {sport, d, close_total, final_total, spread_fav, fav_margin}
           (d strictly earlier than slate_date is enforced here)
  --out    shadow JSONL (appended)
"""
import argparse, bisect, json, math, sys
from datetime import datetime, timezone

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
MIN_TRAIN = 200
FLAG_GAP = 0.02
SIZE_EDGES = (3.0, 7.0, 10.0)  # |spread| buckets <3, 3-7, 7-10, 10+
EPS = 1e-6


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def cnt_lt(sorted_vals, t):
    """#values strictly below t (tie-safe)."""
    return bisect.bisect_left(sorted_vals, t - EPS)


def cnt_le(sorted_vals, t):
    return bisect.bisect_right(sorted_vals, t + EPS)


def size_bucket(spread):
    a = abs(spread)
    for i, e in enumerate(SIZE_EDGES):
        if a < e:
            return i
    return len(SIZE_EDGES)


def build_train(rows, sport, slate_date):
    g = [r for r in rows if r.get("sport") == sport and r.get("d", "9999") < slate_date]
    tot = [r for r in g if r.get("close_total") is not None and r.get("final_total") is not None]
    out = {"n": len(tot)}
    if tot:
        res = [r["final_total"] - r["close_total"] for r in tot]
        mbar = sum(r["close_total"] for r in tot) / len(tot)
        out.update(
            sigma=math.sqrt(sum(x * x for x in res) / len(res)),
            mbar=mbar,
            res=sorted(res),
            res_lv=sorted((r["final_total"] - r["close_total"]) / math.sqrt(r["close_total"] / mbar) for r in tot),
            train_end=max(r["d"] for r in tot),
        )
    spr = [r for r in g if r.get("spread_fav") is not None and r.get("fav_margin") is not None]
    by_size = {}
    for r in spr:
        by_size.setdefault(size_bucket(r["spread_fav"]), []).append(r["fav_margin"] - r["spread_fav"])
    out["fav_resid_by_size"] = {k: sorted(v) for k, v in by_size.items()}
    return out


def tail_probs(leg, tr):
    """Return p_normal, p_emp, p_emp_level, p_emp_size (None where not applicable)."""
    m, close, line = leg["market"], leg.get("close"), leg.get("line")
    out = dict(p_normal=None, p_emp=None, p_emp_level=None, p_emp_size=None, t=None)
    if m.startswith("total") and tr.get("n", 0) >= MIN_TRAIN and close is not None:
        n, sig, mbar = tr["n"], tr["sigma"], tr["mbar"]
        if m == "total_no_over":
            t = line - close
            out.update(p_normal=phi(t / sig),
                       p_emp=(cnt_lt(tr["res"], t) + 0.5) / (n + 1))
            tl = t / math.sqrt(close / mbar)
            out["p_emp_level"] = (cnt_lt(tr["res_lv"], tl) + 0.5) / (n + 1)
        else:  # total_yes_over: final > line  <=> res > -(close-line)
            t = close - line
            out.update(p_normal=phi(t / sig),
                       p_emp=(n - cnt_le(tr["res"], -t) + 0.5) / (n + 1))
            tl = t / math.sqrt(close / mbar)
            out["p_emp_level"] = (n - cnt_le(tr["res_lv"], -tl) + 0.5) / (n + 1)
        out["t"] = t
    elif m.startswith("spread") and leg.get("spread") is not None:
        arr = tr.get("fav_resid_by_size", {}).get(size_bucket(leg["spread"]), [])
        if len(arr) >= MIN_TRAIN // 2:
            t = leg["cushion"]  # points of cushion from the close in the leg's favour
            nb = len(arr)
            if m == "spread_fav_floor":
                out["p_emp_size"] = (nb - cnt_le(arr, -t) + 0.5) / (nb + 1)
            else:
                out["p_emp_size"] = (cnt_lt(arr, t) + 0.5) / (nb + 1)
            out["t"] = t
    return out


def shadow_row(leg, tr, cla647_decision=None):
    sport = leg["sport"].lower()
    if sport not in CORE6:
        return None
    p = tail_probs(leg, tr)
    mid, width, bid = leg.get("mid"), leg.get("width"), leg.get("bid")
    mid_ok = mid is not None and width is not None and width <= 0.05 + 1e-9 and (bid or 0) >= 0.30
    m = leg["market"]
    f1 = (sport in {"mlb", "nhl", "nfl"} and m == "total_no_over" and p["p_normal"] is not None
          and p["p_emp_level"] is not None and p["p_normal"] - p["p_emp_level"] >= FLAG_GAP)
    f2 = (sport == "nfl" and m == "total_yes_over" and mid_ok and p["p_emp"] is not None
          and p["p_emp"] - mid >= FLAG_GAP)
    f3 = sport == "nfl" and m == "spread_fav_floor" and leg.get("spread") is not None and abs(leg["spread"]) >= 10
    if cla647_decision == "REQUOTE" or not mid_ok:
        decision = "REQUOTE"
    elif f1 or f2:
        decision = "REVIEW"
    else:
        decision = "PASS"
    reasons = [r for r, on in (("s647_1_normal_overstates", f1), ("s691_1_nfl_floor_underpriced", f2),
                               ("s691_2_big_fav_watch", f3), ("mid_invalid_or_wide", not mid_ok)) if on]
    return {
        "schema": "cla691.tailshape.v1",
        "ticker": leg.get("ticker"), "sport": sport, "market": m, "side": leg.get("side"),
        "line": leg.get("line"), "close": leg.get("close"), "close_src": leg.get("close_src"),
        "book_update_ts": leg.get("book_update_ts"),
        "t": p["t"], "sigma": tr.get("sigma"), "n_train": tr.get("n"), "train_end_date": tr.get("train_end"),
        "p_normal": p["p_normal"], "p_emp": p["p_emp"], "p_emp_level": p["p_emp_level"], "p_emp_size": p["p_emp_size"],
        "p_mid": mid, "width": width, "bid": bid, "quote_ts": leg.get("quote_ts"),
        "p_leg": mid,  # never replaced by a model number
        "flag_s647_1": f1, "flag_s691_1": f2, "flag_s691_2": f3,
        "gap_mid_emp": (round(mid - p["p_emp_level"], 4) if mid is not None and p["p_emp_level"] is not None else None),
        "decision_shadow": decision, "reasons": reasons,
        "cla647_row_id": leg.get("cla647_row_id"),
        "t_dec": datetime.now(timezone.utc).isoformat(), "outcome": None,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--train", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    pool = json.load(open(a.pool))
    legs = pool["legs"] if isinstance(pool, dict) else pool
    train = [json.loads(x) for x in open(a.train) if x.strip()]
    cache, n = {}, 0
    with open(a.out, "a") as fo:
        for leg in legs:
            if not isinstance(leg, dict) or "market" not in leg:
                continue
            key = (leg["sport"].lower(), leg["slate_date"])
            if key not in cache:
                cache[key] = build_train(train, *key)
            row = shadow_row(leg, cache[key], leg.get("cla647_decision"))
            if row:
                fo.write(json.dumps(row) + "\n")
                n += 1
    print(f"wrote {n} shadow rows", file=sys.stderr)


if __name__ == "__main__":
    main()
