#!/usr/bin/env python3
"""Round 505: score Scout #395 on settled chalk_capture NBA SPREAD/TOTAL legs.

Exposed diagnostic on already-settled real-Kalshi legs. Read-only on chalk_capture
and ESPN summaries. Writes only under round_505/ and the look ledger.
"""
import datetime
import glob
import gzip
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
D = ROOT / "research/strategy_lab/chalk_capture/data"
PT = ZoneInfo("America/Los_Angeles")
SAMPLE_ID = "scout395_nba_kalshi_sigma_dec2_17_2026"
SEED = 505395
BOOT = 2000
CLIP = 0.001
ASK_LO, ASK_HI = 0.88, 0.995
BAND_LO, BAND_HI = 0.88, 0.93
ALIAS = {"NY": "NYK", "GS": "GSW", "NO": "NOP", "SA": "SAS", "UTAH": "UTA",
         "WSH": "WAS", "PHO": "PHX", "BRK": "BKN", "CHO": "CHA"}


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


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


def load_games():
    games = defaultdict(list)
    for f in glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json")):
        try:
            x = json.load(open(f))
        except Exception:
            continue
        try:
            comp = x["header"]["competitions"][0]
            dt = datetime.datetime.fromisoformat(comp["date"].replace("Z", "+00:00"))
            ptd = dt.astimezone(PT).date().isoformat()
            teams = {c["homeAway"]: c for c in comp["competitors"]}
            if "home" not in teams or "away" not in teams:
                continue
            pc = (x.get("pickcenter") or [])
            games[ptd].append({
                "away": teams["away"]["team"]["abbreviation"],
                "home": teams["home"]["team"]["abbreviation"],
                "spread": pc[0].get("spread") if pc else None,
                "total": pc[0].get("overUnder") if pc else None,
                "game_id": str(x["header"]["id"]),
            })
        except Exception:
            continue
    return games


def match_game(event, pt_date, games):
    if "-" not in event:
        return None
    code = event.split("-")[-1][7:]
    if len(code) != 6:
        return None
    a, h = code[:3], code[3:]
    for dd in (pt_date, (datetime.date.fromisoformat(pt_date) + datetime.timedelta(days=1)).isoformat()):
        for g in games.get(dd, []):
            if (g["away"] == a or ALIAS.get(g["away"]) == a or ALIAS.get(a) == g["away"]) and \
               (g["home"] == h or ALIAS.get(g["home"]) == h or ALIAS.get(h) == g["home"]):
                if g["spread"] is not None and g["total"] is not None:
                    return g
    return None


def build_rows():
    settled = load_settled()
    games = load_games()
    best = {}
    files = sorted(glob.glob(str(D / "snap_*.jsonl.gz")))
    for path in files:
        with gzip.open(path, "rt") as stream:
            for line_no, line in enumerate(stream):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("sport") != "NBA" or r.get("mtype") not in ("SPREAD", "TOTAL"):
                    continue
                tk, side = r.get("ticker"), r.get("side")
                if tk not in settled or settled[tk] not in ("yes", "no") or side not in ("yes", "no"):
                    continue
                try:
                    a, b = float(r["ask"]), float(r["bid"])
                    spr = float(r.get("spread", a - b))
                    hours = float(r["hours_to_occ"])
                except (KeyError, TypeError, ValueError):
                    continue
                if not (0.0 < b < a < 1.0):
                    continue
                if not (ASK_LO - 1e-9 <= a <= ASK_HI + 1e-9):
                    continue
                if spr > 0.05 + 1e-9 or not (0.0 < hours <= 16.0):
                    continue
                event = r.get("event") or ""
                if not event:
                    continue
                key = (tk, side)
                cand = (abs(hours - 5.0), str(r.get("fetch_ts") or ""), (path, line_no), r)
                if key not in best or cand[:3] < best[key][:3]:
                    best[key] = cand
    rows = []
    unmatched = 0
    for key in sorted(best):
        _d, _f, _o, r = best[key]
        g = match_game(r.get("event", ""), r.get("pt_date", ""), games)
        if g is None:
            unmatched += 1
            continue
        a, b = float(r["ask"]), float(r["bid"])
        mid = (a + b) / 2.0
        y = 1 if settled[r["ticker"]] == r["side"] else 0
        fee = 0.07 * a * (1.0 - a)
        p = min(max(a, CLIP), 1 - CLIP)
        pm = min(max(mid, CLIP), 1 - CLIP)
        abs_spread = abs(float(g["spread"]))
        rows.append({
            "ticker": r["ticker"], "side": r["side"], "mtype": r["mtype"],
            "event": r["event"], "pt_date": r.get("pt_date"), "sport": "NBA",
            "ask": a, "bid": b, "mid": mid, "fee": fee, "hours_to_occ": float(r["hours_to_occ"]),
            "outcome": y, "y_minus_mid": y - mid, "y_minus_ask": y - a,
            "y_minus_ask_fee": y - a - fee,
            "brier_ask": (a - y) ** 2, "brier_mid": (mid - y) ** 2,
            "logloss_ask": -(y * math.log(p) + (1 - y) * math.log(1 - p)),
            "logloss_mid": -(y * math.log(pm) + (1 - y) * math.log(1 - pm)),
            "game_spread": float(g["spread"]), "abs_spread": abs_spread,
            "game_total": float(g["total"]), "espn_game_id": g["game_id"],
            "cluster": r["event"].split("-", 1)[-1],
            "small_spread": int(abs_spread < 9.0),
        })
    rows.sort(key=lambda x: (x["pt_date"], x["ticker"], x["side"]))
    return rows, unmatched


def cluster_draws(vals, clusters, seed):
    by = defaultdict(list)
    for i, c in enumerate(clusters):
        by[c].append(i)
    keys = sorted(by)
    arrs = [np.asarray(by[k]) for k in keys]
    rng = np.random.default_rng(seed)
    vals = np.asarray(vals, float)
    draws = np.empty(BOOT)
    for d in range(BOOT):
        pick = rng.integers(0, len(keys), size=len(keys))
        idx = np.concatenate([arrs[j] for j in pick])
        draws[d] = vals[idx].mean()
    return draws


def summarize(vals, clusters, seed):
    m = float(np.mean(vals))
    draws = cluster_draws(vals, clusters, seed)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(vals)), "games": int(len(set(clusters))), "effect": m,
            "ci95_game_bootstrap": [float(lo), float(hi)]}


def diff_boot(vals_a, cl_a, vals_b, cl_b, seed):
    by_a = defaultdict(list)
    for v, c in zip(vals_a, cl_a):
        by_a[c].append(v)
    by_b = defaultdict(list)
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
    eff = float(np.mean(vals_a) - np.mean(vals_b))
    return {"n_a": len(vals_a), "n_b": len(vals_b), "games_a": len(ka), "games_b": len(kb),
            "effect": eff, "ci95_game_bootstrap": [float(lo), float(hi)]}


def desc(rows):
    if not rows:
        return None
    y = np.array([r["outcome"] for r in rows], float)
    a = np.array([r["ask"] for r in rows])
    m = np.array([r["mid"] for r in rows])
    f = np.array([r["fee"] for r in rows])
    return {
        "n": len(rows), "games": len(set(r["cluster"] for r in rows)),
        "dates": len(set(r["pt_date"] for r in rows)),
        "hit_rate": float(y.mean()), "mean_ask": float(a.mean()), "mean_mid": float(m.mean()),
        "hit_minus_mid": float((y - m).mean()), "hit_minus_ask": float((y - a).mean()),
        "hit_minus_ask_fee": float((y - a - f).mean()),
        "brier_ask": float(np.mean([r["brier_ask"] for r in rows])),
        "brier_mid": float(np.mean([r["brier_mid"] for r in rows])),
        "logloss_ask": float(np.mean([r["logloss_ask"] for r in rows])),
        "logloss_mid": float(np.mean([r["logloss_mid"] for r in rows])),
    }


def main():
    rows, unmatched = build_rows()
    band = [r for r in rows if BAND_LO - 1e-9 <= r["ask"] <= BAND_HI + 1e-9]
    spr = [r for r in band if r["mtype"] == "SPREAD"]
    tot = [r for r in band if r["mtype"] == "TOTAL"]
    small = [r for r in spr if r["small_spread"] == 1]
    large = [r for r in spr if r["small_spread"] == 0]

    primary = diff_boot([r["y_minus_mid"] for r in spr], [r["cluster"] for r in spr],
                        [r["y_minus_mid"] for r in tot], [r["cluster"] for r in tot], SEED)
    primary["spread_desc"] = desc(spr)
    primary["total_desc"] = desc(tot)
    secondary = diff_boot([r["y_minus_mid"] for r in small], [r["cluster"] for r in small],
                          [r["y_minus_mid"] for r in large], [r["cluster"] for r in large], SEED + 1)
    secondary["small_desc"] = desc(small)
    secondary["large_desc"] = desc(large)

    sys.path.insert(0, str(ROOT / "research/model_continuous"))
    import look_ledger
    look_ledger.register_look(SAMPLE_ID, "505", "spread_minus_total_hit_minus_mid_ask_088_093",
                              primary["effect"], primary["ci95_game_bootstrap"],
                              primary["n_a"] + primary["n_b"])
    look_ledger.register_look(SAMPLE_ID, "505", "spread_smallspread_minus_largespread_hit_minus_mid_ask_088_093",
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

    # overlap with round 501 rows
    overlap = 0
    r501 = ROOT / "research/model_continuous/round_501/scout255_ask_cent_result.json"
    if r501.exists():
        d501 = json.loads(r501.read_text())
        s501 = {(r.get("ticker"), r.get("side")) for r in (d501.get("rows") or [])}
        overlap = sum(1 for r in rows if (r["ticker"], r["side"]) in s501)

    bands = {"0.88-0.93": (0.88, 0.93 + 1e-9), "0.93-0.95": (0.93, 0.95 + 1e-9),
             "0.95-0.995": (0.95, 0.995 + 1e-9)}
    descriptive = {
        "all_matched": desc(rows),
        "by_mtype": {mt: desc([r for r in rows if r["mtype"] == mt]) for mt in ("SPREAD", "TOTAL")},
        "by_mtype_and_ask_band": {mt: {lab: desc([r for r in rows if r["mtype"] == mt and lo <= r["ask"] < hi])
                                      for lab, (lo, hi) in bands.items()} for mt in ("SPREAD", "TOTAL")},
        "spread_by_abs_spread": {lab: desc([r for r in rows if r["mtype"] == "SPREAD" and lo <= r["abs_spread"] < hi])
                                 for lab, lo, hi in (("<4.5", 0, 4.5), ("4.5-8.5", 4.5, 9.0), (">=9", 9.0, 99.0))},
        "by_side": {mt: {s: desc([r for r in rows if r["mtype"] == mt and r["side"] == s]) for s in ("yes", "no")}
                    for mt in ("SPREAD", "TOTAL")},
        "dates": sorted(set(r["pt_date"] for r in rows)),
    }

    result = {
        "round": "505",
        "hypothesis": "Scout #395: on settled real-Kalshi NBA alt-rung legs in ask [0.88,0.93], KXNBASPREAD legs beat the Kalshi mid by less than KXNBATOTAL legs (primary), and small-|spread| (<9) KXNBASPREAD legs beat the mid by less than large-|spread| (>=9) ones (secondary).",
        "sample_id": SAMPLE_ID,
        "status": "scored_exposed_diagnostic",
        "exposed_n": len(rows),
        "prospective_n": 0,
        "held_out_oos_n": 0,
        "promoted": False,
        "round450_opened": False,
        "cohort": {
            "matched_legs": len(rows), "unmatched_legs": unmatched,
            "games": len(set(r["cluster"] for r in rows)),
            "dates": len(set(r["pt_date"] for r in rows)),
            "ask_band_legs": len(band), "ask_band_spread": len(spr), "ask_band_total": len(tot),
            "ask_band_small_spread": len(small), "ask_band_large_spread": len(large),
            "overlap_with_round501_rows": overlap,
        },
        "selection": "settled yes/no; sport NBA, mtype SPREAD/TOTAL; 0<bid<ask<1; ask 0.88-0.995; spread<=0.05; 0<hours_to_occ<=16; nearest snapshot to 5.0h before occurrence per (ticker,side); event matched to ESPN summary closing spread/total by PT date (or +1d) and team codes; one row per (ticker,side); cluster by date+team-pair event key",
        "registered_band": [BAND_LO, BAND_HI],
        "primary_spread_minus_total_hit_minus_mid": primary,
        "secondary_small_minus_large_spread_hit_minus_mid": secondary,
        "holm": {"p_raw_primary": ps[0], "p_raw_secondary": ps[1],
                 "p_holm_primary": holm[0], "p_holm_secondary": holm[1]},
        "descriptive": descriptive,
        "rows": rows,
        "source_sha256": {
            "research/strategy_lab/chalk_capture/data/settled.jsonl": sha256(D / "settled.jsonl"),
            **{f"research/strategy_lab/chalk_capture/data/{Path(f).name}": sha256(Path(f))
               for f in sorted(glob.glob(str(D / "snap_*.jsonl.gz")))},
        },
    }
    (ROUND / "scout395_nba_sigma_result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "cohort": result["cohort"],
        "primary": {k: primary[k] for k in ("n_a", "n_b", "games_a", "games_b", "effect", "ci95_game_bootstrap")},
        "secondary": {k: secondary[k] for k in ("n_a", "n_b", "games_a", "games_b", "effect", "ci95_game_bootstrap")},
        "holm": result["holm"],
        "desc_spread_band": primary["spread_desc"],
        "desc_total_band": primary["total_desc"],
        "desc_small": secondary["small_desc"],
        "desc_large": secondary["large_desc"],
        "all_matched": descriptive["all_matched"],
    }, indent=2))


if __name__ == "__main__":
    main()
