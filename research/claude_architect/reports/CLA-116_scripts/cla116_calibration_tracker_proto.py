#!/usr/bin/env python3
"""CLA-116 rolling calibration and leakage tracker - PROTOTYPE (shadow only).

STATUS: NOT EXECUTED in the authoring run (the research runner refused python3).
Every number in the CLA-116 report came from the inline jq programs in README.md.
First test after checkout:
    python3 cla116_calibration_tracker_proto.py --selftest        # must print "selftest ok"
    python3 cla116_calibration_tracker_proto.py --replay panel_trk.jsonl
The replay must reproduce the golden values in README.md (section "Golden values").

Reads JSONL only. Opens no SQLite database, places nothing, writes one shadow file.
Standard library only.
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SPORT_ALIAS = {"cbb": "ncaab", "cfb": "ncaaf", "ncaam": "ncaab", "ncaafb": "ncaaf"}
BANDS = [(0.70, "b0_lt70"), (0.80, "b1_70_80"), (0.85, "b2_80_85"),
         (0.90, "b3_85_90"), (0.95, "b4_90_95"), (9.99, "b5_95p")]
PRICE_SOURCES = {"kalshi_ask", "kalshi_mid", "dabble_novig", "sharp_novig"}
MODEL_SOURCES = {"model_cal_p", "model_raw", "dabble_model", "dabble_p_est"}

# Thresholds (report section 6). Kalshi values were backtested; Dabble values are
# the same rule with a wider gap floor because the graded sample is thin.
RULES = {
    "kalshi": {"n_min": 100, "k_min": 4, "gap_min": 0.02, "z_min": 2.0},
    "dabble": {"n_min": 60, "k_min": 4, "gap_min": 0.03, "z_min": 2.0},
}
SHRINK_K = 200          # pseudo-legs: shift is multiplied by n / (n + SHRINK_K)
SHIFT_MIN_N = 30        # no shift is fitted below this many training legs
SHIFT_CLAMP = 1.5       # logit units
NEWTON_STEPS = 6
LEAK_Z = 3.0            # game-clustered slope z that flags a feature as post-timestamp
MAX_INJURY_AGE_S = 3 * 3600


def norm_sport(s):
    s = (s or "").lower()
    return SPORT_ALIAS.get(s, s)


def band(p):
    for hi, name in BANDS:
        if p < hi:
            return name
    return "b5_95p"


def clip(p):
    return min(0.995, max(0.005, p))


def logit(p):
    p = clip(p)
    return math.log(p / (1.0 - p))


def sigmoid(v):
    return 1.0 / (1.0 + math.exp(-v))


def parse_ts(s):
    """ISO string to epoch seconds, honouring the UTC offset. None passes through."""
    if s is None:
        return None
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if len(s) == 16:            # 2026-12-26T03:30
        s += ":00+00:00"
    if len(s) == 22 and s[16] in "+-":   # 2026-12-26T03:30+00:00
        s = s[:16] + ":00" + s[16:]
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


# --------------------------------------------------------------------------- stats
def window_stat(rows):
    """rows: list of (date, y, x). Returns n, K, gap, date-clustered se, z."""
    n = len(rows)
    if n == 0:
        return {"n": 0, "K": 0, "gap": 0.0, "se": None, "z": 0.0, "se_binom": None, "z_binom": 0.0}
    gap = sum(y - x for _, y, x in rows) / n
    by_date = defaultdict(float)
    for d, y, x in rows:
        by_date[d] += (y - x - gap)
    k = len(by_date)
    se = None
    if k > 1:
        se = math.sqrt((k / (k - 1.0)) * sum(v * v for v in by_date.values())) / n
    z = gap / se if se else 0.0
    se_b = math.sqrt(sum(x * (1.0 - x) for _, _, x in rows)) / n
    z_b = gap / se_b if se_b > 0 else 0.0
    return {"n": n, "K": k, "gap": gap, "se": se, "z": z, "se_binom": se_b, "z_binom": z_b}


def fit_shift(rows):
    """Intercept-only logit shift by Newton steps, clamped, then shrunk toward zero."""
    n = len(rows)
    if n < SHIFT_MIN_N:
        return 0.0
    sy = sum(y for _, y, _ in rows)
    lx = [logit(x) for _, _, x in rows]
    d = 0.0
    for _ in range(NEWTON_STEPS):
        p = [sigmoid(v + d) for v in lx]
        d = d + (sy - sum(p)) / (sum(q * (1.0 - q) for q in p) + 1e-6)
    d = max(-SHIFT_CLAMP, min(SHIFT_CLAMP, d))
    return d * (n / (n + float(SHRINK_K)))


REQUIRE_BOTH_Z = False  # report 5.5: True also requires the binomial z; False matches the goldens


def alert_state(w, rule):
    if REQUIRE_BOTH_Z and abs(w.get("z_binom", 0.0)) < rule["z_min"]:
        return "none"
    if (w["n"] >= rule["n_min"] and w["K"] >= rule["k_min"]
            and abs(w["gap"]) >= rule["gap_min"] and abs(w["z"]) >= rule["z_min"]):
        return "OVERCONFIDENT" if w["gap"] < 0 else "UNDERCONFIDENT"
    return "none"


def severity(w):
    az, ag = abs(w["z"]), abs(w["gap"])
    if az >= 3.0 and ag >= 0.05:
        return "S3"
    if az >= 2.5 and ag >= 0.03:
        return "S2"
    return "S1"


def recommend(source, state, has_mid):
    """Recommendation table (report section 6.3). Never proposes dropping protection,
    never proposes a tighter rung on the same player."""
    if state == "none":
        return "HOLD"
    if source in PRICE_SOURCES:
        return "INFO_PRICE_DRIFT_NO_REFIT"
    if state == "OVERCONFIDENT":
        return "FALLBACK_TO_MID" if has_mid else "SHADOW_SHIFT_AND_EXCLUDE_FROM_FLOOR"
    return "HOLD_NO_UPGRADE_KEEP_MIN_OF_MODEL_AND_MID"


# ------------------------------------------------------------------ leakage checks
def leak_checks_leg(leg):
    """Per-leg timestamp ordering. Each key is optional; a missing key yields a NO_*_TS flag.
    Expected keys: t_pred, quote_ts, tip_ts_at_quote, tip_ts_final, forecast_built_ts,
    feature_ts (dict name -> ISO), label_available_ts, as_of_ts."""
    flags = []
    t_pred = parse_ts(leg.get("t_pred"))
    quote = parse_ts(leg.get("quote_ts"))
    tips = [parse_ts(leg.get(k)) for k in ("tip_ts_at_quote", "tip_ts_final")]
    tips = [t for t in tips if t is not None]
    if not tips:
        flags.append("NO_TIP_TS")
    elif quote is not None and quote >= min(tips):
        flags.append("L1_QUOTE_AT_OR_AFTER_START")
    if t_pred is None:
        flags.append("NO_PRED_TS")
    built = parse_ts(leg.get("forecast_built_ts"))
    if built is not None and tips and built >= min(tips):
        flags.append("L2_FORECAST_AT_OR_AFTER_START")
    if built is not None and t_pred is not None and built > t_pred:
        flags.append("L7_FORECAST_VERSION_AFTER_PREDICTION")
    for name, ts in (leg.get("feature_ts") or {}).items():
        f = parse_ts(ts)
        if f is None:
            flags.append("L4_FEATURE_ASOF_UNKNOWN:" + name)
        elif t_pred is not None and f > t_pred:
            flags.append("L3_FEATURE_AFTER_PREDICTION:" + name)
        elif built is not None and name.startswith("injury") and built - f > MAX_INJURY_AGE_S:
            flags.append("L5_STALE_INJURY")
    lab, asof = parse_ts(leg.get("label_available_ts")), parse_ts(leg.get("as_of_ts"))
    if lab is not None and asof is not None and lab > asof:
        flags.append("L6_LABEL_NOT_AVAILABLE_AT_ASOF")
    return flags


def residual_slope_z(rows):
    """rows: list of (game_id, residual, feature). OLS slope through the origin of the
    residual (y - p_pred) on a feature, with a game-clustered sandwich error.
    |z| >= LEAK_Z flags the feature as carrying post-prediction information."""
    sff = sum(f * f for _, _, f in rows)
    if sff <= 0:
        return None
    b = sum(f * e for _, e, f in rows) / sff
    by_game = defaultdict(float)
    for g, e, f in rows:
        by_game[g] += f * (e - b * f)
    se = math.sqrt(sum(v * v for v in by_game.values())) / sff
    return {"slope": b, "se": se, "z": (b / se if se > 0 else 0.0), "games": len(by_game)}


# ------------------------------------------------------------------ tracker core
def cell_key(row, x, level):
    if level == "L0":
        return row["sp"]
    base = "%s|%s|%s" % (row["sp"], row["ty"], row["sd"])
    return base if level == "L1" else base + "|" + band(x)


def daily_cells(rows, source_field, source_name, venue, as_of_date, windows=(7, 14, 28, 999),
                level="L2"):
    """Shadow rows for one as-of date: every cell with training legs strictly before it."""
    rule = RULES[venue]
    as_of_dn = date_num(as_of_date)
    cells = defaultdict(list)
    for r in rows:
        x = r.get(source_field)
        if x is None or not (0.0 < x < 1.0) or r["d"] >= as_of_date:
            continue
        if level != "L2" and x < 0.70:
            continue
        cells[cell_key(r, x, level)].append((r["d"], r["dn"], r["y"], x, r.get("m")))
    out = []
    for key, legs in sorted(cells.items()):
        for w in windows:
            tr = [(d, y, x) for d, dn, y, x, _ in legs if as_of_dn - w <= dn < as_of_dn]
            st = window_stat(tr)
            state = alert_state(st, rule)
            has_mid = any(m is not None for _, dn, _, _, m in legs if as_of_dn - w <= dn < as_of_dn)
            out.append({
                "schema": "cla116_calibration_shadow/1", "as_of_date": as_of_date,
                "venue": venue, "source": source_name, "level": level, "cell": key,
                "window_days": w, "n": st["n"], "dates": st["K"],
                "hit": (sum(y for _, y, _ in tr) / st["n"]) if st["n"] else None,
                "mean_p": (sum(x for _, _, x in tr) / st["n"]) if st["n"] else None,
                "gap": st["gap"], "se_date_clustered": st["se"], "z": st["z"],
                "brier": (sum((y - x) ** 2 for _, y, x in tr) / st["n"]) if st["n"] else None,
                "state": state, "severity": severity(st) if state != "none" else None,
                "shift_logit_shrunk": fit_shift(tr),
                "recommendation": recommend(source_name, state, has_mid),
                "on_cap_action": "switch_player", "protected_picks": "keep_enabled",
                "shadow_only": True,
            })
    return out


def date_num(d):
    return datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() / 86400.0


def replay(path, warmup_dates=5):
    """Walk-forward replay on the tracked panel; prints the golden-value block."""
    rows = []
    for line in open(path):
        r = json.loads(line)
        r["sp"] = norm_sport(r["sp"])
        if r.get("post") == 0 and r["sp"] in CORE_SPORTS:
            rows.append(r)
    dates = sorted({r["d"] for r in rows})
    test_dates = dates[warmup_dates:]
    rule = RULES["kalshi"]
    for field, name in (("a", "ask"), ("m", "mid"), ("c", "mod")):
        cells = defaultdict(list)
        for r in rows:
            x = r.get(field)
            if x is None or not (0.0 < x < 1.0):
                continue
            cells[cell_key(r, x, "L2")].append((r["d"], r["y"], x))
        agg = defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0])   # cell-days, legs, sum(y-x), b0, b1
        for key, legs in cells.items():
            for d in test_dates:
                te = [t for t in legs if t[0] == d]
                if not te:
                    continue
                tr = [t for t in legs if t[0] < d]
                st = window_stat(tr)
                state = alert_state(st, rule)
                dl = fit_shift(tr)
                a = agg[state]
                a[0] += 1
                a[1] += len(te)
                a[2] += sum(y - x for _, y, x in te)
                a[3] += sum((y - x) ** 2 for _, y, x in te)
                a[4] += sum((y - sigmoid(logit(x) + dl)) ** 2 for _, y, x in te)
        for state in ("OVERCONFIDENT", "UNDERCONFIDENT", "none"):
            cd, n, g, b0, b1 = agg[state]
            if n:
                print("%s\t%s\tcell_days=%d\tlegs=%d\tfwd_gap=%.4f\tbrier_raw=%.4f\tbrier_shift=%.4f"
                      % (name, state, cd, n, g / n, b0 / n, b1 / n))


def selftest():
    assert band(0.6999) == "b0_lt70" and band(0.70) == "b1_70_80" and band(0.95) == "b5_95p"
    assert norm_sport("CBB") == "ncaab" and norm_sport("cfb") == "ncaaf"
    assert abs(sigmoid(logit(0.9)) - 0.9) < 1e-12
    # 4 dates x 50 legs at p = 0.90 hitting 80 percent: overconfident by 10 points
    rows = []
    for i, d in enumerate(["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]):
        hits = 40 + (i % 2) * 2 - 1          # 39, 41, 39, 41
        rows += [(d, 1, 0.90)] * hits + [(d, 0, 0.90)] * (50 - hits)
    st = window_stat(rows)
    assert st["n"] == 200 and st["K"] == 4 and abs(st["gap"] + 0.10) < 1e-9
    assert alert_state(st, RULES["kalshi"]) == "OVERCONFIDENT"
    dl = fit_shift(rows)
    assert dl < 0 and abs(sigmoid(logit(0.90) + dl / (200 / 400.0)) - 0.80) < 0.002
    assert recommend("kalshi_ask", "OVERCONFIDENT", True) == "INFO_PRICE_DRIFT_NO_REFIT"
    assert recommend("model_cal_p", "OVERCONFIDENT", True) == "FALLBACK_TO_MID"
    leg = {"t_pred": "2026-12-25T18:00:00-08:00", "quote_ts": "2026-12-25T19:40:00-08:00",
           "tip_ts_at_quote": "2026-12-25T19:45:00-08:00", "tip_ts_final": "2026-12-25T19:30:00-08:00",
           "feature_ts": {"injury_fetched_at": "2026-12-26T03:00:00Z"},
           "label_available_ts": "2026-12-26T07:00:00Z", "as_of_ts": "2026-12-26T06:00:00Z"}
    fl = leak_checks_leg(leg)
    assert "L1_QUOTE_AT_OR_AFTER_START" in fl
    assert "L3_FEATURE_AFTER_PREDICTION:injury_fetched_at" in fl
    assert "L6_LABEL_NOT_AVAILABLE_AT_ASOF" in fl
    leak = residual_slope_z([("g%d" % (i % 40), (1 if i % 3 else 0) - 0.6,
                              ((1 if i % 3 else 0) - 0.6) * 0.1 + ((i % 5) - 2) * 0.01)
                             for i in range(400)])
    assert leak["z"] >= LEAK_Z
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--replay", metavar="PANEL_JSONL")
    ap.add_argument("--daily", metavar="PANEL_JSONL")
    ap.add_argument("--as-of", metavar="YYYY-MM-DD")
    ap.add_argument("--out", metavar="SHADOW_JSONL")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.replay:
        replay(a.replay)
    elif a.daily and a.as_of and a.out:
        rows = [json.loads(l) for l in open(a.daily)]
        rows = [dict(r, sp=norm_sport(r["sp"])) for r in rows if r.get("post", 0) == 0]
        dropped = sum(1 for r in rows if r["sp"] not in CORE_SPORTS)
        rows = [r for r in rows if r["sp"] in CORE_SPORTS]
        with open(a.out, "w") as fh:
            for field, name in (("a", "kalshi_ask"), ("m", "kalshi_mid"), ("c", "model_cal_p")):
                for level in ("L0", "L1", "L2"):
                    for row in daily_cells(rows, field, name, "kalshi", a.as_of, level=level):
                        fh.write(json.dumps(row) + "\n")
        print("wrote %s (non-core rows dropped: %d)" % (a.out, dropped), file=sys.stderr)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
