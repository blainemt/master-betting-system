#!/usr/bin/env python3
"""Round 508 addendum: pregame-only sensitivity for Scout #386 primetime NFL totals.

The chalk_capture `occ` timestamps are +3h from standard ET-based UTC kickoff
(they encode Pacific wall-clock time with a Z suffix). Rows selected near the
nominal 5.0h mark from tickers that first entered the chalk band late are
actually in-game quotes. This script restricts to hours_to_occ > 3.5 (real
pregame lead > ~0.5h), scores the same two contrasts, and registers the
corrected primary look (third and last look for this sample).
"""
import datetime
import glob
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
D = ROOT / "research/strategy_lab/chalk_capture/data"
SAMPLE_ID = "scout386_nfl_kalshi_primetime_total_dec3_17_2026"
PREGAME_MIN_HOURS = 3.5


def is_primetime(occ):
    date_part, time_part = occ.split("T", 1)
    y, m, d = (int(x) for x in date_part.split("-"))
    wd = datetime.date(y, m, d).weekday()
    hhmm = time_part[:5]
    return (wd == 0 and hhmm == "04:20") or (wd == 1 and hhmm == "04:15")


def build():
    settled = {}
    for line in (D / "settled.jsonl").open():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        tk = r.get("ticker")
        if tk and tk not in settled:
            settled[tk] = r.get("result")
    best = {}
    files = sorted(glob.glob(str(D / "snap_*.jsonl.gz")))
    for fi, f in enumerate(files):
        with gzip.open(f, "rt") as fh:
            for li, line in enumerate(fh):
                d = json.loads(line)
                if d.get("sport") != "NFL" or d.get("mtype") != "TOTAL":
                    continue
                tk, side = d.get("ticker"), d.get("side")
                if tk not in settled or settled[tk] not in ("yes", "no") or side not in ("yes", "no"):
                    continue
                ask, bid = d.get("ask"), d.get("bid")
                if not (isinstance(ask, (int, float)) and isinstance(bid, (int, float))):
                    continue
                if not (0 < bid < ask < 1):
                    continue
                if not (0.88 - 1e-9 <= ask <= 0.995 + 1e-9):
                    continue
                if not (isinstance(d.get("spread"), (int, float)) and d["spread"] <= 0.05 + 1e-12):
                    continue
                if not (0 < d.get("hours_to_occ", 0) <= 16):
                    continue
                k = (tk, side)
                cand = (abs(d["hours_to_occ"] - 5.0), d.get("fetch_ts", ""), fi, li, d)
                if k not in best or cand[:4] < best[k][:4]:
                    best[k] = cand
    rows = []
    for d in best.values():
        d = d[4]
        if d["hours_to_occ"] <= PREGAME_MIN_HOURS:
            continue
        ask, bid = float(d["ask"]), float(d["bid"])
        mid = (ask + bid) / 2
        y = 1 if settled[d["ticker"]] == d["side"] else 0
        fee = 0.07 * ask * (1 - ask)
        rows.append(dict(ticker=d["ticker"], side=d["side"], cluster=d["ticker"].split("-")[1],
                         pt_date=d["pt_date"], strike=float(d["strike"]), ask=ask, bid=bid,
                         mid=mid, fee=fee, outcome=y, hours_to_occ=d["hours_to_occ"],
                         primetime=is_primetime(d["occ"]),
                         y_minus_mid=y - mid, y_minus_ask_fee=y - ask - fee))
    return rows


def mean_boot(rs, key, seed):
    by = defaultdict(list)
    for r in rs:
        by[r["cluster"]].append(r[key])
    keys = sorted(by)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(2000):
        idx = rng.integers(0, len(keys), len(keys))
        arr = np.concatenate([np.asarray(by[keys[j]], float) for j in idx])
        draws.append(arr.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": len(rs), "games": len(keys), "effect": float(np.mean([r[key] for r in rs])),
            "ci95_game_bootstrap": [float(lo), float(hi)]}


def diff_boot(rsa, rsb, key, seed):
    def mk(rs):
        by = defaultdict(list)
        for r in rs:
            by[r["cluster"]].append(r[key])
        return {k: np.asarray(v, float) for k, v in by.items()}
    ba, bb = mk(rsa), mk(rsb)
    ka, kb = sorted(ba), sorted(bb)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(2000):
        pa = rng.integers(0, len(ka), len(ka))
        pb = rng.integers(0, len(kb), len(kb))
        va = np.concatenate([ba[ka[j]] for j in pa])
        vb = np.concatenate([bb[kb[j]] for j in pb])
        draws.append(va.mean() - vb.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n_a": len(rsa), "n_b": len(rsb), "games_a": len(ka), "games_b": len(kb),
            "effect": float(np.mean([r[key] for r in rsa]) - np.mean([r[key] for r in rsb])),
            "ci95_game_bootstrap": [float(lo), float(hi)]}


def desc(rs):
    if not rs:
        return None
    y = np.array([r["outcome"] for r in rs], float)
    a = np.array([r["ask"] for r in rs])
    m = np.array([r["mid"] for r in rs])
    f = np.array([r["fee"] for r in rs])
    return {"n": len(rs), "games": len(set(r["cluster"] for r in rs)),
            "hit_rate": float(y.mean()), "mean_ask": float(a.mean()), "mean_mid": float(m.mean()),
            "hit_minus_mid": float((y - m).mean()),
            "hit_minus_ask_fee": float((y - a - f).mean())}


def main():
    rows = build()
    pt = [r for r in rows if r["primetime"]]
    oth = [r for r in rows if not r["primetime"]]
    pto = [r for r in pt if r["side"] == "yes"]
    ptu = [r for r in pt if r["side"] == "no"]
    oo = [r for r in oth if r["side"] == "yes"]
    ou = [r for r in oth if r["side"] == "no"]

    primary = mean_boot(pto, "y_minus_ask_fee", 508388)
    secondary = diff_boot(pto, oo, "y_minus_mid", 508389)
    primary["desc"] = desc(pto)
    secondary["primetime_over_desc"] = desc(pto)
    secondary["other_over_desc"] = desc(oo)

    sys.path.insert(0, str(ROOT / "research/model_continuous"))
    import look_ledger
    look_ledger.register_look(SAMPLE_ID, "508", "pregame_primetime_alt_over_hit_minus_ask_fee",
                              primary["effect"], primary["ci95_game_bootstrap"], primary["n"])

    result = {
        "round": "508_addendum",
        "sample_id": SAMPLE_ID,
        "note": "Pregame-only sensitivity: chalk_capture occ is +3h vs real ET UTC kickoff, so hours_to_occ <= 3.5 rows selected near the nominal 5h mark can be in-game quotes; filter hours_to_occ > 3.5.",
        "pregame_min_hours_to_occ": PREGAME_MIN_HOURS,
        "exposed_n": len(rows),
        "pregame_primetime_legs": len(pt),
        "pregame_primetime_games": len(set(r["cluster"] for r in pt)),
        "pregame_primetime_over_legs": len(pto),
        "pregame_primetime_under_legs": len(ptu),
        "pregame_other_legs": len(oth),
        "pregame_other_games": len(set(r["cluster"] for r in oth)),
        "pregame_other_over_legs": len(oo),
        "pregame_other_under_legs": len(ou),
        "primary_pregame_primetime_over_hit_minus_ask_fee": primary,
        "secondary_pregame_primetime_minus_other_over_hit_minus_mid": secondary,
        "descriptive": {
            "primetime_over": desc(pto),
            "primetime_under": desc(ptu),
            "other_over": desc(oo),
            "other_under": desc(ou),
        },
        "rows": rows,
    }
    (ROUND / "scout386_nfl_primetime_pregame_result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows",)}, indent=2))


if __name__ == "__main__":
    main()
