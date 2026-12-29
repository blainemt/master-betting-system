"""CLA-800 T800: shadow refit of the production book-to-probability translator.

Research prototype only. Reads prewarm pool legs (no network, no database), recovers
the mean that production's fixed-SD normal translator implied for each leg, and
re-prices the leg with walk-forward-fitted SDs. Emits `cla800.translator_shadow.v1`
rows and a `cla800.translator_summary.v1` summary.

This is a line-for-line port of `t800_translator.jq` (the jq version is the one
that was executed in CLA-800; this port was NOT executed in the research runner).
`test_t800.py` asserts parity against the jq golden output `t800_fixture_out.json`.

Usage (shadow, read-only):
    python3 t800_translator.py /workspace/master-betting/data/prewarm_pool/pool_YYYYMMDDTHHMM.json > shadow.json
"""
from __future__ import annotations

import json
import math
import re
import sys
from typing import Any, Mapping, Optional

# Production constants (research/live_snipe/prewarm_pool.py:863-864, read Dec 28 11:40 PT).
PROD_SD = {
    "nba": {"t": 18.0, "m": 12.0}, "nfl": {"t": 13.5, "m": 13.5}, "ncaaf": {"t": 16.0, "m": 15.5},
    "nhl": {"t": 2.2, "m": 2.3}, "mlb": {"t": 4.3, "m": 3.0}, "ncaab": {"t": 16.0, "m": 11.0},
}
# CLA-800 v1 fit table. NBA: expanding walk-forward fit, last cutoff 2026-12-22 (games
# Oct 20 - Dec 21). NFL was fitted (sp 12.62, tt 9.15, to 13.76) but did NOT beat production
# out of sample, so it is deliberately absent: NFL keeps production SDs (status FIT_UNAVAILABLE).
FIT_V1 = {"nba": {"sp": 14.0, "tt": 11.5, "to": 17.25}}
FIT_VERSION = "cla800_v1_nba_wf_2026-12-22"
FLOORS = (0.85, 0.90)


def phi(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def phi_inv(p: float) -> float:
    """Acklam approximation, identical to prewarm_pool._phi_inv."""
    p = min(max(p, 1e-6), 1 - 1e-6)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - pl:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def r4(x: float) -> float:
    # jq: . * 10000 | round / 10000  (round half away from zero)
    v = x * 10000
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / 10000


def mid(leg: Mapping[str, Any]) -> float:
    bid = leg.get("side_bid")
    if bid is not None and bid > 0:
        return (leg["side_ask"] + bid) / 2
    return leg["side_ask"]


def method_of(leg: Mapping[str, Any]) -> str:
    src = leg.get("sharp_source") or ""
    if leg.get("sharp_p") is None:
        return "NONE"
    if "ml_margin_model" in src and leg.get("kind") == "spread" and leg.get("side") == "no":
        return "ML_MARGIN"
    if "derived_team_total" in src:
        return "DERIVED_TT"
    if "normal_shift_from_main" in src:
        return "NORMAL_SHIFT"
    return "EXACT"


def refit(leg: Mapping[str, Any], method: str, P: Mapping[str, float], F: Optional[Mapping[str, float]]):
    """Return (implied, p_fit, z_fit). implied = z_win for ML_MARGIN, mean otherwise."""
    sp, L = leg.get("sharp_p"), leg.get("line")
    if method == "ML_MARGIN" and F and F.get("sp") is not None:
        zw = L / P["m"] - phi_inv(sp)
        dz = L / F["sp"] - zw
        return zw, phi(dz), dz
    if method == "DERIVED_TT" and F and F.get("tt") is not None:
        sdp = P["t"] / math.sqrt(2)
        mu = L - sdp * phi_inv(1 - sp) if leg["side"] == "yes" else L - sdp * phi_inv(sp)
        z = (L - mu) / F["tt"]
        if leg["side"] == "yes":
            return mu, 1 - phi(z), -z
        return mu, phi(z), z
    if method == "NORMAL_SHIFT" and F and F.get("to") is not None:
        main = float(re.search(r"main_([0-9.]+)", leg.get("sharp_source") or "").group(1))
        mu = L - P["t"] * phi_inv(sp)
        zu = (main - mu) / P["t"]
        dz = (L - main) / F["to"] + zu
        return mu, phi(dz), dz
    if method == "EXACT":
        return None, sp, None
    return None, None, None


def t800(legs, prod=PROD_SD, fit=FIT_V1, floors=FLOORS, fit_version=FIT_VERSION):
    rows = []
    for leg in legs:
        if leg.get("ticker") is None:
            continue
        sport = (leg.get("sport") or "").lower()
        P = prod.get(sport, {"t": 14.0, "m": 12.0})
        F = fit.get(sport)
        m_ = method_of(leg)
        imp, pf_raw, dz = refit(leg, m_, P, F)
        live = (leg.get("phase") or "pregame") != "pregame"
        if m_ == "NONE":
            st = "NO_SHARP"
        elif live and m_ != "EXACT":
            st = "INPLAY_INVALID"
        elif m_ == "EXACT":
            st = "EXACT_PASS"
        elif pf_raw is None:
            st = "FIT_UNAVAILABLE"
        else:
            st = "REFIT"
        pf = r4(pf_raw) if st in ("REFIT", "EXACT_PASS") else None
        mm = mid(leg)
        sp = leg.get("sharp_p")
        flags = []
        if st == "REFIT" and abs(pf - sp) >= 0.02:
            flags.append("TRANSLATOR_SHIFT_2C")
        if st == "INPLAY_INVALID":
            flags.append("SHARP_INPLAY_FULLGAME_SD")
        if st == "FIT_UNAVAILABLE":
            flags.append("SHARP_SD_UNFITTED")
        for f in floors:
            if pf is not None and sp is not None and ((sp >= f) != (pf >= f)):
                flags.append("FLOOR_FLIP_%d" % round(f * 100))
        rows.append({
            "schema": "cla800.translator_shadow.v1", "fit_version": fit_version,
            "ticker": leg["ticker"], "side": leg.get("side"), "sport": leg.get("sport"), "kind": leg.get("kind"),
            "game": leg.get("game_key") or leg.get("event_ticker"), "phase": leg.get("phase") or "pregame",
            "line": leg.get("line"), "method": m_, "translator_status": st, "mid": mm, "sharp_p": sp,
            "sharp_p_fit": pf,
            "shift": None if (pf is None or sp is None) else r4(pf - sp),
            "prod_minus_mid": None if sp is None else r4(sp - mm),
            "fit_minus_mid": None if pf is None else r4(pf - mm),
            "implied_mean": None if imp is None else r4(imp),
            "z_fit": None if (dz is None or st != "REFIT") else r4(dz),
            "p_floor": mm if pf is None else min(mm, pf),
            "flags": flags,
        })
    return {"rows": rows, "summary": summarize(legs, rows)}


def summarize(legs, rows):
    def counts(xs):
        out = {}
        for x in sorted(xs):
            out[x] = out.get(x, 0) + 1
        return out or None
    by = {}
    for r in rows:
        if r["translator_status"] == "REFIT":
            by.setdefault(r["sport"] + "_" + r["method"], []).append(r)
    by_method = [{"k": k, "n": len(v),
                  "prod_minus_mid": r4(sum(x["prod_minus_mid"] for x in v) / len(v)),
                  "fit_minus_mid": r4(sum(x["fit_minus_mid"] for x in v) / len(v)),
                  "mean_shift": r4(sum(x["shift"] for x in v) / len(v))} for k, v in sorted(by.items())]
    return {"schema": "cla800.translator_summary.v1", "n_in": len(legs), "n_rows": len(rows),
            "status_counts": counts(r["translator_status"] for r in rows),
            "flag_counts": counts(f for r in rows for f in r["flags"]),
            "by_method": by_method}


def main(argv):
    pool = json.load(open(argv[1]))
    legs = pool["legs"] if isinstance(pool, dict) else pool
    json.dump(t800(legs), sys.stdout)


if __name__ == "__main__":
    main(sys.argv)
