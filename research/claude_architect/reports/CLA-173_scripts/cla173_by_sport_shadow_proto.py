#!/usr/bin/env python3
"""CLA-173 by-sport shadow prototype.

NOT EXECUTED in the authoring run: the Claude Architect runner refuses Python.
Every number in the CLA-173 report came from the inline jq programs in README.md.

First test:   python3 cla173_by_sport_shadow_proto.py --selftest      -> prints "selftest ok"
Second test:  python3 cla173_by_sport_shadow_proto.py --panel ../CLA-116_scripts/panel_trk.jsonl
              -> must print the golden values listed in README.md: 12,678 test legs;
                 default --key m: Brier raw 0.09908, pooled 0.09909, sport 0.09909;
                 --key a: Brier raw 0.09921, pooled 0.09912, sport 0.09912.

Read-only. Writes nothing unless --out is given. Never opens a database.
Shadow rows always carry stake_usd = 0.00.
"""
import argparse
import json
import math
import random
import sys
from collections import defaultdict

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
# Longest prefixes first so KXNCAAF is not read as something shorter.
PREFIX_TO_SPORT = (
    ("KXNCAAMB", "ncaab"), ("KXNCAAWB", "ncaab"), ("KXNCAAF", "ncaaf"),
    ("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"),
)
LABEL_ALIASES = {"cbb": "ncaab", "cfb": "ncaaf"}
LINE_TOKENS = ("TOTAL", "SPREAD", "WINMARGIN", "1H", "1Q", "1P")
BAND_LO, BAND_HI, MAX_WIDTH = 0.80, 0.98, 0.05
MIN_LEGS, MIN_DATES, SHRINK_K = 300, 4, 2000
THRESHOLDS = (0.80, 0.85, 0.90, 0.95)
GAME_DEFF_90 = {"nba": 1.24, "nhl": 1.22, "ncaab": 1.71}  # report section 3; 1.5 where unmeasured


def clip(p, lo=0.005, hi=0.995):
    return min(hi, max(lo, p))


def logit(p):
    p = clip(p)
    return math.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def sport_of(ticker, label=None):
    """Core-sport name from a Kalshi ticker, or None when out of scope."""
    if label:
        lab = LABEL_ALIASES.get(label.lower(), label.lower())
        if lab in CORE_SPORTS:
            return lab
    t = (ticker or "").upper()
    for prefix, sport in PREFIX_TO_SPORT:
        if t.startswith(prefix):
            return sport
    return None


def leg_class(series, side):
    s = (series or "").upper()
    side = (side or "").lower()
    if any(tok in s for tok in LINE_TOKENS):
        return "game_line_tail"
    if s.endswith("PROT") and side == "yes":
        return "prot_floor_yes"
    if side == "no":
        return "prop_no_ceiling"
    return "std_prop_yes"


def is_nhl_no_prop(sport, series, side, width):
    return (sport == "nhl" and (series or "").upper() in ("KXNHLPTS", "KXNHLGOAL")
            and (side or "").lower() == "no" and width is not None and width <= 0.04 + 1e-9)


def fit_shift(rows, key):
    """Intercept-only logistic refit: delta solving sum(y - sigmoid(logit(x) + delta)) = 0."""
    if not rows:
        return 0.0
    sy = sum(r["y"] for r in rows)
    lx = [logit(r[key]) for r in rows]
    d = 0.0
    for _ in range(8):
        p = [sigmoid(x + d) for x in lx]
        d += (sy - sum(p)) / (sum(q * (1.0 - q) for q in p) + 1e-6)
    return d


def band_rows(rows):
    """Booster band of the report: ask 0.80-0.98, width <= 5c, quoted before the start."""
    out = []
    for r in rows:
        a, m = r.get("a"), r.get("m")
        if a is None or m is None or r.get("y") is None:
            continue
        if r.get("post", 0):
            continue
        if BAND_LO <= a <= BAND_HI and 2.0 * (a - m) <= MAX_WIDTH + 1e-4:
            out.append(r)
    return out


def walk_forward(rows, key="m", first_test=5):
    """Yield test rows with p_pool, p_sport, p_sport_shrunk fitted on strictly earlier dates."""
    dates = sorted({r["d"] for r in rows})
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["d"]].append(r)
    train = []
    for i, d in enumerate(dates):
        if i >= first_test:
            d_pool = fit_shift(train, key)
            by_sport = defaultdict(list)
            for r in train:
                by_sport[r["sp"]].append(r)
            fits = {}
            for sp, tr in by_sport.items():
                ok = len(tr) >= MIN_LEGS and len({r["d"] for r in tr}) >= MIN_DATES
                fits[sp] = (fit_shift(tr, key) if ok else d_pool, len(tr), ok)
            for r in by_date[d]:
                d_sp, n_sp, ok = fits.get(r["sp"], (d_pool, 0, False))
                lx = logit(r[key])
                w = n_sp / (n_sp + SHRINK_K) if ok else 0.0
                yield dict(r, p_raw=r[key], p_pool=sigmoid(lx + d_pool), p_sport=sigmoid(lx + d_sp),
                           p_sport_shrunk=sigmoid(lx + d_pool + w * (d_sp - d_pool)),
                           shift_pool=d_pool, shift_sport=d_sp, n_train_sport=n_sp, fallback=not ok)
        train.extend(by_date[d])


def score(rows, f):
    """Hit rate, mean p, gap with a date-clustered SE, Brier."""
    n = len(rows)
    if n == 0:
        return None
    gap = sum(r["y"] - r[f] for r in rows) / n
    cl = defaultdict(float)
    for r in rows:
        cl[r["d"]] += r["y"] - r[f] - gap
    D = len(cl)
    se = math.sqrt(D / (D - 1.0) * sum(v * v for v in cl.values())) / n if D > 1 else None
    return {"n": n, "dates": D, "hit": sum(r["y"] for r in rows) / n, "p": sum(r[f] for r in rows) / n,
            "gap": gap, "se": se, "brier": sum((r[f] - r["y"]) ** 2 for r in rows) / n}


def paired_brier(rows, f, g):
    """Mean Brier(f) - Brier(g) with a date-clustered SE. Negative favours f."""
    n = len(rows)
    cl = defaultdict(lambda: [0, 0.0])
    for r in rows:
        c = cl[r["d"]]
        c[0] += 1
        c[1] += (r[f] - r["y"]) ** 2 - (r[g] - r["y"]) ** 2
    mean = sum(c[1] for c in cl.values()) / n
    D = len(cl)
    se = math.sqrt(D / (D - 1.0) * sum((c[1] - mean * c[0]) ** 2 for c in cl.values())) / n if D > 1 else None
    return {"diff": mean, "se": se}


def slate_table(legs):
    """The 'By sport' table with class split, expected hits and effective count.

    legs: dicts with sport, leg_class, ask, mid, game_key.
    """
    out = []
    groups = defaultdict(list)
    for leg in legs:
        groups[(leg["sport"], leg["leg_class"])].append(leg)
    for (sport, cls), g in sorted(groups.items()):
        for t in THRESHOLDS:
            s = [x for x in g if x["ask"] >= t]
            if not s:
                continue
            deff = GAME_DEFF_90.get(sport, 1.5)
            out.append({"schema": "cla173.by_sport_slate.v1", "sport": sport, "leg_class": cls, "threshold": t,
                        "n_sides": len(s), "n_games": len({x["game_key"] for x in s}),
                        "n_effective": round(len(s) / deff), "mean_ask": sum(x["ask"] for x in s) / len(s),
                        "mean_mid": sum(x["mid"] for x in s) / len(s),
                        "expected_hits_mid": sum(x["mid"] for x in s), "hits": None})
    return out


def shadow_leg_row(leg, d_pool, d_sport, n_sport, dates_sport, fallback, cell_gate=None, cell_key=None):
    """One zero-dollar shadow row (schema cla173.by_sport_leg.v1)."""
    width = leg["ask"] - leg["bid"]
    mid = 0.5 * (leg["ask"] + leg["bid"])
    tier = 0.90 if mid >= 0.90 else (0.85 if mid >= 0.85 else None)
    sport = sport_of(leg["ticker"], leg.get("sport"))
    series = leg["ticker"].split("-")[0]
    return {"schema": "cla173.by_sport_leg.v1", "slate_date": leg.get("slate_date"), "ticker": leg["ticker"],
            "side": leg["side"], "sport": sport, "leg_class": leg_class(series, leg["side"]), "series": series,
            "game_key": leg["ticker"].split("-")[1] if "-" in leg["ticker"] else None,
            "ask": leg["ask"], "bid": leg["bid"], "mid": mid, "width": width, "tier": tier,
            "p_mid": mid, "p_pool": sigmoid(logit(mid) + d_pool), "p_sport": sigmoid(logit(mid) + d_sport),
            "shift_pool": d_pool, "shift_sport": d_sport, "n_train_sport": n_sport,
            "dates_train_sport": dates_sport, "fallback": fallback,
            "nhl_no_prop_flag": is_nhl_no_prop(sport, series, leg["side"], width),
            "cell_gate": cell_gate, "cell_key": cell_key,
            "mid_rule": "pass" if (tier is not None and width <= 0.04 + 1e-9) else "block",
            "stake_usd": 0.00, "y": None, "graded_at_utc": None}


def selftest():
    assert sport_of("KXNCAAFSPREAD-26DEC27X") == "ncaaf"
    assert sport_of("KXNCAAMBTOTAL-26DEC27X") == "ncaab"
    assert sport_of("KXNBAPTSPROT-26DEC27X") == "nba"
    assert sport_of("KXEPLTOTAL-26DEC27X") is None
    assert sport_of("anything", "cbb") == "ncaab"
    assert leg_class("KXNBAPTSPROT", "yes") == "prot_floor_yes"
    assert leg_class("KXNHLPTS", "no") == "prop_no_ceiling"
    assert leg_class("KXNHLTOTAL", "no") == "game_line_tail"
    assert leg_class("KXNBAREB", "yes") == "std_prop_yes"
    assert is_nhl_no_prop("nhl", "KXNHLPTS", "no", 0.02) and not is_nhl_no_prop("nhl", "KXNHLAST", "no", 0.02)
    rng = random.Random(173)
    rows = []
    for i in range(40000):
        m = 0.80 + 0.18 * rng.random()
        true_p = sigmoid(logit(m) + 0.20)
        rows.append({"m": m, "a": m + 0.01, "y": 1 if rng.random() < true_p else 0,
                     "d": "2026-12-%02d" % (1 + i % 20), "sp": "nhl" if i % 2 else "nba", "post": 0})
    d = fit_shift(rows, "m")
    assert abs(d - 0.20) < 0.06, d
    test = list(walk_forward(band_rows(rows), "m"))
    assert test and all(0.0 < r["p_sport"] < 1.0 for r in test)
    s_raw, s_pool = score(test, "p_raw"), score(test, "p_pool")
    assert s_pool["brier"] <= s_raw["brier"] + 1e-6
    assert abs(paired_brier(test, "p_pool", "p_pool")["diff"]) < 1e-12
    row = shadow_leg_row({"ticker": "KXNHLPTS-26DEC27NYIBOS-X-2", "side": "no", "ask": 0.87, "bid": 0.85},
                         0.0046, 0.2058, 1280, 14, False)
    assert row["nhl_no_prop_flag"] and row["stake_usd"] == 0.0 and row["tier"] == 0.85
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--panel", help="JSONL with fields sp, d, a, m, y, post (CLA-116 panel layout)")
    ap.add_argument("--key", default="m", choices=("m", "a"), help="price to calibrate: mid (m) or ask (a)")
    ap.add_argument("--out", help="optional JSONL path for the walk-forward test rows")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if not args.panel:
        ap.error("give --selftest or --panel")
    with open(args.panel) as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    rows = [r for r in rows if r.get("sp") in CORE_SPORTS]
    test = list(walk_forward(band_rows(rows), args.key))
    groups = {"ALL": test}
    for r in test:
        groups.setdefault(r["sp"], []).append(r)
    for name, g in groups.items():
        for f in ("p_raw", "p_pool", "p_sport", "p_sport_shrunk"):
            print(name, f, json.dumps(score(g, f)))
        print(name, "sport_minus_pool", json.dumps(paired_brier(g, "p_sport", "p_pool")))
    if args.out:
        with open(args.out, "w") as fh:
            for r in test:
                fh.write(json.dumps(r) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
