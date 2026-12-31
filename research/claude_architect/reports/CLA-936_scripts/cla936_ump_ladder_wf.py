#!/usr/bin/env python3
"""CLA-936 reference port: MLB-06 umpire ladder-sum tests and 2027 shadow rows.

NOT EXECUTED. The runner refused python3, so every number in the report came
from the inline jq programs in README.md. This file restates the same logic in
pure standard-library Python for whoever wires the 2027 shadow log. Research
only: it reads JSONL files and writes nothing unless asked. It never opens a
database, places an order or touches production code.

Input rung rows (as in l634_copy.jsonl):
    d (YYYY-MM-DD), gp (game_pk), pid (pitcher id), r (rung), y (0/1 YES result),
    bp, ap (pre-game YES bid/ask), z (frozen umpire rating or None), hp (umpire id or None)
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from typing import Callable, Dict, Iterable, List, Optional

SHRINK_STARTS = 18          # idx18 = uR / (un + 18)
P1_Z, H1_Z = 1.0, -1.0      # extreme-umpire cuts
MLB06_WEIGHT = 0.0          # the umpire never changes a probability
MAX_WIDTH = 0.05            # staleness check: widest allowed spread


def load_jsonl(path: str) -> List[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def build_starts(rungs: Iterable[dict]) -> List[dict]:
    """One row per starter-start with ladder sums (README: s936 extract)."""
    groups: Dict[tuple, List[dict]] = defaultdict(list)
    for row in rungs:
        groups[(row["gp"], row["pid"])].append(row)
    starts = []
    for (gp, pid), rows in groups.items():
        mids = [(q["bp"] + q["ap"]) / 2.0 for q in rows]
        res = [q["y"] - m for q, m in zip(rows, mids)]
        first = rows[0]
        starts.append({
            "d": first["d"], "gp": gp, "pid": pid,
            "hp": first.get("hp"), "z": first.get("z"),
            "nr": len(rows),
            "EK": sum(mids),
            "V": sum(m * (1.0 - m) for m in mids),
            "R": sum(res),
            "Rlo": sum(e for e, m in zip(res, mids) if m >= 0.75),
            "Rhi": sum(e for e, m in zip(res, mids) if m <= 0.25),
            "Rmid": sum(e for e, m in zip(res, mids) if 0.25 < m < 0.75),
        })
    for s in starts:
        s["D"] = s["Rhi"] - s["Rlo"]
    starts.sort(key=lambda s: (s["d"], s["gp"], s["pid"]))
    return starts


def add_asof_index(starts: List[dict]) -> None:
    """Attach un, uR, idx18 using only the umpire's starts on strictly earlier dates."""
    by_ump: Dict[object, List[dict]] = defaultdict(list)
    for s in starts:
        if s["hp"] is None:
            s["un"], s["uR"], s["idx18"] = None, None, None
        else:
            by_ump[s["hp"]].append(s)
    for rows in by_ump.values():
        rows.sort(key=lambda s: s["d"])
        run_n, run_sum = 0, 0.0
        i = 0
        while i < len(rows):
            j = i
            while j < len(rows) and rows[j]["d"] == rows[i]["d"]:
                j += 1
            for s in rows[i:j]:                      # same date: none sees the others
                s["un"], s["uR"] = run_n, run_sum
                s["idx18"] = run_sum / (run_n + SHRINK_STARTS)
            run_n += j - i
            run_sum += sum(s["R"] for s in rows[i:j])
            i = j


def clustered_ols(rows: List[dict], x: Callable[[dict], float],
                  y: Callable[[dict], float], cluster: str = "d") -> Optional[dict]:
    """One-regressor OLS with a cluster-robust (sandwich) SE, as the jq `ols`."""
    n = len(rows)
    if n < 3:
        return None
    xs = [x(r) for r in rows]
    ys = [y(r) for r in rows]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((v - mx) ** 2 for v in xs)
    if sxx == 0:
        return None
    b = sum((xv - mx) * (yv - my) for xv, yv in zip(xs, ys)) / sxx
    scores: Dict[object, float] = defaultdict(float)
    for r, xv, yv in zip(rows, xs, ys):
        scores[r[cluster]] += (xv - mx) * ((yv - my) - b * (xv - mx))
    se = math.sqrt(sum(v * v for v in scores.values())) / sxx
    return {"b": b, "se": se, "t": (b / se if se > 0 else float("nan")), "n": n}


def clustered_mean(rows: List[dict], f: Callable[[dict], float], cluster: str = "d") -> Optional[dict]:
    n = len(rows)
    if n == 0:
        return None
    vals = [f(r) for r in rows]
    mu = sum(vals) / n
    scores: Dict[object, float] = defaultdict(float)
    for r, v in zip(rows, vals):
        scores[r[cluster]] += v - mu
    se = math.sqrt(sum(v * v for v in scores.values())) / n
    return {"n": n, "m": mu, "se": se, "t": (mu / se if se > 0 else float("nan"))}


def split_half_tau2(starts: List[dict], min_starts: int = 20) -> dict:
    """Between-umpire variance of mean R: product of odd-game and even-game means."""
    by_ump: Dict[object, List[dict]] = defaultdict(list)
    for s in starts:
        if s["hp"] is not None:
            by_ump[s["hp"]].append(s)
    rows = []
    for ump, ss in by_ump.items():
        if len(ss) < min_starts:
            continue
        games: Dict[object, List[dict]] = defaultdict(list)
        for s in ss:
            games[s["gp"]].append(s)
        ordered = sorted(games.values(), key=lambda g: (g[0]["d"], g[0]["gp"]))
        a = [s["R"] for k, g in enumerate(ordered) if k % 2 == 0 for s in g]
        b = [s["R"] for k, g in enumerate(ordered) if k % 2 == 1 for s in g]
        if not a or not b:
            continue
        rows.append({"A": sum(a) / len(a), "B": sum(b) / len(b),
                     "mean": sum(s["R"] for s in ss) / len(ss)})
    gm = sum(r["mean"] for r in rows) / len(rows)
    prods = [(r["A"] - gm) * (r["B"] - gm) for r in rows]
    tau2 = sum(prods) / len(prods)
    sd = math.sqrt(sum((p - tau2) ** 2 for p in prods) / len(prods))
    se = sd / math.sqrt(len(prods))
    upper = max(0.0, tau2 + 1.645 * se)
    return {"umps": len(rows), "tau2": tau2, "se": se, "tau_upper95": math.sqrt(upper)}


def same_game_cov(starts: List[dict]) -> Optional[dict]:
    """Covariance of the two opposing starters' R (bounds any shared game factor)."""
    mu = sum(s["R"] for s in starts) / len(starts)
    games: Dict[object, List[dict]] = defaultdict(list)
    for s in starts:
        games[s["gp"]].append(s)
    rows = [{"d": g[0]["d"], "e": (g[0]["R"] - mu) * (g[1]["R"] - mu)}
            for g in games.values() if len(g) == 2]
    return clustered_mean(rows, lambda r: r["e"])


def forward_tests(starts: List[dict], rungs: List[dict]) -> dict:
    """The three pre-registered 2027 tests (report section 8.3). Run once."""
    rated = [s for s in starts if s["z"] is not None]
    s1 = clustered_ols(rated, lambda s: s["z"], lambda s: s["R"])
    # S936-2: safest floor per start with ask >= 0.90, P1 minus H1 on (hit - mid)
    by_start: Dict[tuple, List[dict]] = defaultdict(list)
    for q in rungs:
        if q["ap"] >= 0.90 and q.get("z") is not None:
            by_start[(q["gp"], q["pid"])].append(q)
    floors = []
    for qs in by_start.values():
        q = min(qs, key=lambda v: v["r"])
        if q["z"] >= P1_Z or q["z"] <= H1_Z:
            floors.append({"d": q["d"], "x": 1.0 if q["z"] >= P1_Z else 0.0,
                           "e": q["y"] - (q["bp"] + q["ap"]) / 2.0})
    s2 = clustered_ols(floors, lambda r: r["x"], lambda r: r["e"])   # b = P1 minus H1
    seasoned = [s for s in starts if s.get("un") is not None and s["un"] >= 20]
    s3 = clustered_ols(seasoned, lambda s: s["idx18"], lambda s: s["R"])
    return {
        "S936-1": {"stat": s1, "promote": bool(s1 and s1["t"] >= 3.0 and s1["b"] >= 0.04)},
        "S936-2": {"stat": s2, "promote": bool(s2 and s2["t"] >= 3.0)},   # also needs the N90 sign check
        "S936-3": {"stat": s3, "promote": bool(s3 and s3["t"] >= 3.0 and s3["b"] > 0)},
    }


def shadow_row(date: str, game_pk: int, pitcher_id: int, ladder: List[dict],
               quote_ts_utc: str, first_pitch_utc: str,
               hp_ump_id: Optional[int], hp_first_seen_utc: Optional[str],
               ump: Optional[dict], asof: Optional[dict]) -> dict:
    """Pre-game shadow row (report section 8.2). `ladder` items: r, bid, ask.

    `ump` holds csae_z, games_prior, seed_date; `asof` holds un, uR for this umpire.
    Timestamps are ISO-8601 UTC strings, so string comparison orders them.
    """
    rungs = [{"r": q["r"], "bid": q["bid"], "ask": q["ask"],
              "mid": (q["bid"] + q["ask"]) / 2.0} for q in sorted(ladder, key=lambda v: v["r"])]
    z = ump.get("csae_z") if ump else None
    games_prior = ump.get("games_prior") if ump else None
    if hp_ump_id is None:
        tier = "U0"
    elif z is None or games_prior is None or games_prior < 20:
        tier = "U1"
    elif z >= 0.4307:
        tier = "P"
    elif z <= -0.4307:
        tier = "H"
    else:
        tier = "N"
    ext = None
    if tier == "P" and z >= P1_Z:
        ext = "P1"
    elif tier == "H" and z <= H1_Z:
        ext = "H1"
    un = asof.get("un") if asof else None
    u_r = asof.get("uR") if asof else None
    public = None
    if hp_first_seen_utc and quote_ts_utc:
        public = hp_first_seen_utc < quote_ts_utc
    return {
        "schema": "mlb06_ladder_v1",
        "date": date, "game_pk": game_pk, "pitcher_id": pitcher_id,
        "hp_ump_id": hp_ump_id, "hp_first_seen_utc": hp_first_seen_utc,
        "first_pitch_utc": first_pitch_utc, "assignment_public_prebet": public,
        "ump_csae_z": z, "ump_games_prior": games_prior, "ump_tier": tier, "ump_ext": ext,
        "ump_seed_date": ump.get("seed_date") if ump else None,
        "ump_un": un, "ump_uR": u_r,
        "ump_idx18": (u_r / (un + SHRINK_STARTS)) if un is not None and u_r is not None else None,
        "quote_ts_utc": quote_ts_utc, "n_rungs": len(rungs),
        "rmin": rungs[0]["r"] if rungs else None, "rmax": rungs[-1]["r"] if rungs else None,
        "max_width": max((q["ask"] - q["bid"] for q in rungs), default=None),
        "rungs": rungs,
        "EK": sum(q["mid"] for q in rungs),
        "V": sum(q["mid"] * (1.0 - q["mid"]) for q in rungs),
        "weight": MLB06_WEIGHT, "action": "LOG_ONLY",
    }


def settle(row: dict, strikeouts: int) -> dict:
    """Fill the post-settlement fields of a shadow row."""
    res = [((1 if strikeouts >= q["r"] else 0) - q["mid"], q["mid"]) for q in row["rungs"]]
    out = dict(row)
    out["k_actual"] = strikeouts
    out["hits"] = sum(1 for q in row["rungs"] if strikeouts >= q["r"])
    out["R"] = sum(e for e, _ in res)
    out["Rlo"] = sum(e for e, m in res if m >= 0.75)
    out["Rhi"] = sum(e for e, m in res if m <= 0.25)
    out["Rmid"] = sum(e for e, m in res if 0.25 < m < 0.75)
    out["D"] = out["Rhi"] - out["Rlo"]
    return out


def counts_toward_test(row: dict, minutes_before_first_pitch: float) -> bool:
    """Staleness checks from report section 8.2."""
    return bool(row["n_rungs"] >= 3 and row["max_width"] is not None
                and row["max_width"] <= MAX_WIDTH + 1e-9
                and 0 <= minutes_before_first_pitch <= 60
                and row["assignment_public_prebet"] is True)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("usage: cla936_ump_ladder_wf.py <rung_rows.jsonl>")
    legs = load_jsonl(sys.argv[1])
    st = build_starts(legs)
    add_asof_index(st)
    rated_rows = [s for s in st if s["z"] is not None]
    print(json.dumps({
        "starts": len(st),
        "R_on_z": clustered_ols(rated_rows, lambda s: s["z"], lambda s: s["R"]),
        "split_half": split_half_tau2(st),
        "same_game_cov": same_game_cov(st),
        "forward_tests": forward_tests(st, legs),
    }, indent=2, default=str))
