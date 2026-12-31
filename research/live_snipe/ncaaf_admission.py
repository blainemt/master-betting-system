"""NCAAF admission, Dec 30 2026. Frozen in-house joint team-score model,
evaluated on later ESPN games from the 2026 season (645 games with eligible lines)."""
from __future__ import annotations

import re

CALIBRATION = {
    "KXNCAAFGAME": {"live": False, "n": 90, "pred": 0.8994, "actual": 0.8111},
    "KXNCAAFSPREAD": {"live": True, "n": 1223, "pred": 0.9009, "actual": 0.9052},
    "KXNCAAFTOTAL": {"live": True, "n": 1131, "pred": 0.9014, "actual": 0.8939},
    "KXNCAAFTEAMTOTAL": {"live": True, "n": 2306, "pred": 0.9045, "actual": 0.9141},
}
NON_MODEL = {"live_market_price", "market_price", "kalshi_mid", "mid", "sharp", "market", "market_fallback", "no_model_p", ""}


def ncaaf_problem(l):
    tk = str(l.get("ticker") or l.get("market_ticker") or "").upper()
    if not tk.startswith("KXNCAAF"):
        return None
    series = tk.split("-")[0]
    source = str(l.get("model_source") or "").strip()
    model_p = l.get("model_p")
    real = False
    try:
        real = model_p is not None and 0.0 < float(model_p) <= 1.0
    except (TypeError, ValueError):
        pass
    low = source.lower()
    if (not real or low in NON_MODEL or low.startswith(("market", "kalshi", "odds_api", "sharp"))
            or str(l.get("prob_source") or "").lower() in {"market", "market_fallback", "no_model_p", "sharp"}):
        return "NCAAF leg has no real non-market model probability"
    if series in CALIBRATION:
        c = CALIBRATION[series]
        if not c["live"] or c["pred"] - c["actual"] > 0.015 + 1e-9:
            return "NCAAF %s calibration is overconfident in the 85-95%% band" % series
        if not source.startswith("models/sport_priors/team_scores.py:cfb:"):
            return "NCAAF game line does not use the validated in-house model"
        return None
    if re.search(r"\d[HQP]", series):
        return "NCAAF period market has not been walk-forward validated"
    # Player props: require an explicit in-house model, never a price proxy.
    if "PROT" in series or l.get("player") or len(tk.split("-")) >= 4:
        if low.startswith(("models/", "research/", "model:", "inhouse", "in-house", "prop_model")):
            return None
        return "NCAAF player prop has no recognized in-house model"
    return "NCAAF market has not been walk-forward validated"
