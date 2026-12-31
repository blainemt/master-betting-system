"""
Second-stage leg recalibration & shadow miss-veto gate.

Design principles (Blaine's widening-first priority order):
  1. Recalibrate & re-price legs accurately (fix 95%+ overconfidence & winner's curse when model_p >> side_ask)
     WITHOUT blindly shrinking the pool.
  2. Flag route-to-*PROT upgrades for unprotected YES player props instead of dropping them.
  3. Score P(miss) for shadow veto logging; NEVER mutate or drop live legs unless explicitly enabled.

All parameters were fitted strictly on pre-holdout data (< 2026-12-28).
Holdout (2026-12-28 to 2027-02-25) was never touched for selection or fitting.
"""
from __future__ import annotations

import datetime
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

PARAMS_PATH = Path(__file__).resolve().parent / "model_params_v1.json"
DEFAULT_SHADOW_LOG = Path(__file__).resolve().parent / "shadow_eval_log.jsonl"

_CACHED_PARAMS: Optional[Dict[str, Any]] = None


def load_model_params(path: Optional[Path] = None) -> Dict[str, Any]:
    global _CACHED_PARAMS
    if path is None and _CACHED_PARAMS is not None:
        return _CACHED_PARAMS
    p = Path(path) if path is not None else PARAMS_PATH
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    if path is None:
        _CACHED_PARAMS = data
    return data


def _logit(p: float) -> float:
    p = min(max(float(p), 1e-4), 1.0 - 1e-4)
    return math.log(p / (1.0 - p))


def _sigmoid(x: float) -> float:
    x = max(min(float(x), 30.0), -30.0)
    return 1.0 / (1.0 + math.exp(-x))


def _parse_sport(leg: Dict[str, Any], ticker: str) -> str:
    s = str(leg.get("sport") or leg.get("sport_from_series") or "").strip().lower()
    if s in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"):
        return s.upper()
    if s in ("cbb", "ncaamb"):
        return "NCAAB"
    if s in ("cfb", "ncaafb"):
        return "NCAAF"
    prefix = (ticker or "").split("-")[0].upper()
    if "NCAAMB" in prefix or "CBB" in prefix:
        return "NCAAB"
    if "NCAAFB" in prefix or "CFB" in prefix:
        return "NCAAF"
    for sp in ("NBA", "NFL", "NHL", "MLB"):
        if sp in prefix:
            return sp
    return "OTHER"


def _parse_market_cat(ticker: str, series: str) -> tuple[str, bool]:
    p = (series or (ticker or "").split("-")[0]).upper()
    prot = p.endswith("PROT")
    base = p[:-4] if prot else p
    if base.endswith("TEAMTOTAL"):
        return "team_total", prot
    if base.endswith("TOTAL"):
        return "total", prot
    if base.endswith("SPREAD"):
        return "spread", prot
    if base.endswith("GAME"):
        return "moneyline", prot
    for suffix in (
        "PRA", "PTS", "REB", "AST", "3PT", "3PM", "BLK", "STL", "DD", "TD",
        "GOAL", "SOG", "RECYDS", "RUSHYDS", "RSHYDS", "PASSYDS", "PASS",
        "RUSH", "REC", "ANYTD", "HR", "HIT", "TB",
    ):
        if base.endswith(suffix):
            return "player_prop", prot
    return "other", prot


def _extract_side_ask(leg: Dict[str, Any], fallback: float) -> float:
    for k in ("side_ask", "ask", "live_ask", "price"):
        v = leg.get(k)
        if v is not None:
            try:
                fv = float(v)
                if fv > 1.5:
                    fv /= 100.0
                if 0.0 < fv < 1.0:
                    return fv
            except (TypeError, ValueError):
                pass
    return fallback


def recalibrate_leg(leg: Dict[str, Any], params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Compute forward-recalibrated P(hit), P(miss), risk flags, and widening-first recommendation.

    Does NOT mutate leg.
    """
    cfg = params or load_model_params()
    ticker = str(leg.get("market_ticker") or leg.get("ticker") or "")
    series = str(leg.get("series") or (ticker.split("-")[0] if ticker else "")).upper()
    side = str(leg.get("side") or "").strip().lower()
    is_yes = side == "yes"
    sport = _parse_sport(leg, ticker)
    market_cat, prot_from_series = _parse_market_cat(ticker, series)
    protected = bool(prot_from_series or leg.get("protected"))

    raw_mp = leg.get("model_p")
    if raw_mp is None:
        raw_mp = leg.get("p_cal") or leg.get("cal_p")
    if raw_mp is None:
        return {
            "ticker": ticker,
            "side": side,
            "sport": sport,
            "market_cat": market_cat,
            "model_p_raw": None,
            "side_ask": _extract_side_ask(leg, 0.0) or None,
            "p_recal_blend": None,
            "p_recal_logreg": None,
            "p_miss_blend": None,
            "p_miss_logreg": None,
            "edge_gap": None,
            "risk_flags": ["missing_model_p"],
            "recommended_action": "unmodeled_widening_candidate",
        }

    mp = float(raw_mp)
    ask = _extract_side_ask(leg, mp)
    edge = mp - ask
    pos_edge = max(0.0, edge)

    is_ncaab_tot_yes = 1.0 if (sport == "NCAAB" and market_cat == "total" and is_yes) else 0.0
    is_nfl_rush = 1.0 if "RSHYDS" in series else 0.0
    is_unprot_yes_prop = 1.0 if (market_cat == "player_prop" and is_yes and not protected) else 0.0
    had_inj = bool(leg.get("had_inj_flag") or leg.get("inj_statuses") or leg.get("injury_flag"))
    inj_yes = 1.0 if (had_inj and is_yes) else 0.0
    inj_no = 1.0 if (had_inj and not is_yes) else 0.0

    # 1. Calibrated Blend + Structured Logit Penalties (best walk-forward OOS AUC=0.6596, Brier=0.08567)
    w_mp = float(cfg.get("blend_weights", {}).get("model_p", 0.30))
    w_ask = float(cfg.get("blend_weights", {}).get("side_ask", 0.70))
    base_blend = w_mp * mp + w_ask * ask
    z_blend = _logit(base_blend)
    if is_ncaab_tot_yes:
        z_blend -= 0.90
    if is_nfl_rush:
        z_blend -= 0.70
    if is_unprot_yes_prop:
        z_blend -= 0.15
    if inj_yes:
        z_blend -= 0.35
    elif inj_no:
        z_blend += 0.15
    pm = leg.get("proj_minutes")
    if pm is not None:
        try:
            pm_f = float(pm)
            if is_yes and pm_f < 28.0:
                z_blend -= 0.25
            elif is_yes and pm_f >= 34.0:
                z_blend += 0.20
            elif (not is_yes) and pm_f >= 34.0:
                z_blend -= 0.35
        except (TypeError, ValueError):
            pass
    p_blend = _sigmoid(z_blend)

    # 2. Compact 7-feature Logistic Meta-Model (walk-forward OOS AUC=0.6461, ECE=0.0095)
    coefs = cfg.get("coefficients", {})
    z_lr = float(cfg.get("intercept", 0.0))
    feats = {
        "logit_mp": _logit(mp),
        "logit_ask": _logit(ask),
        "pos_edge": pos_edge,
        "is_ncaab_tot_yes": is_ncaab_tot_yes,
        "is_nfl_rush": is_nfl_rush,
        "is_unprot_yes_prop": is_unprot_yes_prop,
        "inj_yes": inj_yes,
    }
    for k, v in feats.items():
        z_lr += float(coefs.get(k, 0.0)) * v
    p_lr = _sigmoid(z_lr)

    flags: List[str] = []
    if is_ncaab_tot_yes:
        flags.append("ncaab_total_yes_overconf")
    if is_nfl_rush:
        flags.append("nfl_rush_yds_high_var")
    if ask < 0.85:
        flags.append("ask_below_85_floor")
    if edge > 0.05:
        flags.append("winners_curse_edge_gt_5pp")
    if is_unprot_yes_prop:
        flags.append("unprotected_yes_prop_route_to_prot")
    if inj_yes:
        flags.append("injury_flag_on_yes_prop")
    if mp >= 0.95 and (p_blend < mp - 0.015):
        flags.append("tail_95plus_overconf_recalibrated")

    if is_unprot_yes_prop and p_blend >= 0.85:
        action = "route_to_prot"
    elif is_ncaab_tot_yes or is_nfl_rush or ask < 0.85:
        action = "veto_shadow"
    elif edge > 0.05 or inj_yes:
        action = "reprice"
    else:
        action = "keep"

    return {
        "ticker": ticker,
        "side": side,
        "sport": sport,
        "market_cat": market_cat,
        "model_p_raw": round(mp, 5),
        "side_ask": round(ask, 5),
        "edge_gap": round(edge, 5),
        "p_recal_blend": round(p_blend, 5),
        "p_recal_logreg": round(p_lr, 5),
        "p_miss_blend": round(1.0 - p_blend, 5),
        "p_miss_logreg": round(1.0 - p_lr, 5),
        "risk_flags": flags,
        "recommended_action": action,
    }


def evaluate_leg(
    leg: Dict[str, Any],
    *,
    mode: str = "blend",
    floor: float = 0.85,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Evaluate a single leg against the recalibrated floor. Returns decision dict without mutating leg."""
    rec = recalibrate_leg(leg, params=params)
    p_use = rec["p_recal_blend"] if mode == "blend" else rec["p_recal_logreg"]
    if p_use is None:
        rec["would_keep"] = True
        rec["p_recal"] = None
        rec["p_miss"] = None
    else:
        rec["p_recal"] = p_use
        rec["p_miss"] = round(1.0 - p_use, 5)
        rec["would_keep"] = bool(p_use >= floor)
    rec["mode"] = mode
    rec["floor"] = floor
    return rec


def evaluate_pool_shadow(
    legs: Iterable[Dict[str, Any]],
    *,
    mode: str = "blend",
    floor: float = 0.85,
    label: str = "",
    log_path: Optional[Path] = DEFAULT_SHADOW_LOG,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Shadow-evaluate a candidate leg pool.

    NEVER mutates or drops legs from the live pool. Returns a compact summary dict suitable
    for attaching to wave_report['leg_veto_shadow'] and optionally appends a JSONL record.
    """
    legs_list = list(legs)
    evals = [evaluate_leg(lg, mode=mode, floor=floor, params=params) for lg in legs_list]
    n_total = len(evals)
    n_would_keep = sum(1 for e in evals if e["would_keep"])
    n_would_veto = n_total - n_would_keep
    n_route_prot = sum(1 for e in evals if e["recommended_action"] == "route_to_prot")
    n_reprice = sum(1 for e in evals if e["recommended_action"] == "reprice")

    flag_counts: Dict[str, int] = {}
    for e in evals:
        for fl in e["risk_flags"]:
            flag_counts[fl] = flag_counts.get(fl, 0) + 1

    mean_raw = (
        sum(e["model_p_raw"] for e in evals if e["model_p_raw"] is not None)
        / max(1, sum(1 for e in evals if e["model_p_raw"] is not None))
    )
    mean_recal = (
        sum(e["p_recal"] for e in evals if e["p_recal"] is not None)
        / max(1, sum(1 for e in evals if e["p_recal"] is not None))
    )

    summary = {
        "ts_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "label": label,
        "shadow_only": True,
        "mode": mode,
        "floor": floor,
        "n_total": n_total,
        "n_would_keep": n_would_keep,
        "n_would_veto": n_would_veto,
        "keep_pct": round(n_would_keep / max(1, n_total), 4),
        "n_route_to_prot": n_route_prot,
        "n_reprice": n_reprice,
        "mean_model_p_raw": round(mean_raw, 5),
        "mean_p_recal": round(mean_recal, 5),
        "flag_counts": flag_counts,
        "top_veto_candidates": [
            {
                "ticker": e["ticker"],
                "side": e["side"],
                "model_p_raw": e["model_p_raw"],
                "side_ask": e["side_ask"],
                "p_recal": e["p_recal"],
                "flags": e["risk_flags"],
            }
            for e in sorted(
                (x for x in evals if not x["would_keep"]),
                key=lambda x: (x["p_recal"] if x["p_recal"] is not None else 1.0),
            )[:10]
        ],
    }

    if log_path is not None:
        try:
            lp = Path(log_path)
            lp.parent.mkdir(parents=True, exist_ok=True)
            with open(lp, "a", encoding="utf-8") as f:
                f.write(json.dumps(summary) + "\n")
        except Exception:
            pass

    return summary
