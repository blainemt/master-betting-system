"""GB-209 Promoted Main-Line Model Gate Scorers (NCAAB ML ens_res/xgb_res & NBA Props Batch 22 ens_res).

Controlled by env flag MB_PROMOTED_MAINLINE_GATE (defaults ON = "1").
Always anchors on the in-house model probability (never substitutes a raw market price)
and falls back cleanly to the base in-house lookup on any missing data or error.
"""
from __future__ import annotations

import math
import os
import pickle
from pathlib import Path
from typing import Any, Mapping, Optional

ROOT = Path(__file__).resolve().parents[2]
ART_DIR = ROOT / "research" / "main_line_75" / "artifacts"
NCAAB_ART_PATH = ART_DIR / "ncaab_ml_ens_v1.pkl"
NBA_ART_PATH = ART_DIR / "nba_props_b22_cal_v1.pkl"

FLAG_ENV = "MB_PROMOTED_MAINLINE_GATE"
NBA_SUPPORTED_MARKETS = {"player_points", "player_rebounds", "player_assists", "player_threes"}

_CACHE: dict = {}


def is_enabled() -> bool:
    raw = os.environ.get(FLAG_ENV, "1").strip().lower()
    return raw not in ("0", "false", "off", "no", "disabled")


def _clip(p: float) -> float:
    return min(max(float(p), 1e-4), 1.0 - 1e-4)


def _logit(p: float) -> float:
    p = _clip(p)
    return math.log(p / (1.0 - p))


def _expit(x: float) -> float:
    if x >= 0:
        z = math.exp(-min(x, 60.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -60.0))
    return z / (1.0 + z)


def _load_artifact(key: str, path: Path) -> Optional[dict]:
    if key in _CACHE:
        return _CACHE[key]
    if not path.exists():
        _CACHE[key] = None
        return None
    try:
        with open(path, "rb") as f:
            art = pickle.load(f)
        _CACHE[key] = art if isinstance(art, dict) else None
    except Exception:
        _CACHE[key] = None
    return _CACHE[key]


def clear_cache() -> None:
    _CACHE.clear()


def promote_ncaab_ml(
    leg: Mapping[str, Any],
    base_gl: Mapping[str, Any],
    forecast_row: Optional[Mapping[str, Any]] = None,
) -> dict:
    """Refine NCAAB moneyline in-house model_p using promoted SOS-adjusted PIT ens_res/xgb_res.

    Falls back to dict(base_gl) if flag is OFF, not a GAME (ML) contract, or any lookup/inference fails.
    """
    out = dict(base_gl)
    if not is_enabled() or str(out.get("kind") or "").upper() != "GAME":
        return out
    try:
        art = _load_artifact("ncaab_ml", NCAAB_ART_PATH)
        if not art:
            return out
        base_p = float(out["model_p"])
        if not (0.0 <= base_p <= 1.0):
            return out
        side = str(leg.get("side") or "yes").lower()
        team_side = str(out.get("team_side") or "")
        if team_side not in ("home", "away"):
            return out

        # Convert base_p (for leg's side) back to P(home wins)
        p_yes = base_p if side == "yes" else 1.0 - base_p
        p_home_base = p_yes if team_side == "home" else 1.0 - p_yes

        row = forecast_row or {}
        abbr_map = art.get("abbr_to_tid") or {}
        tid_map = art.get("latest_by_tid") or {}

        h_tid = str(row.get("home_team_id") or abbr_map.get(str(row.get("home_abbr") or "").upper()) or "")
        a_tid = str(row.get("away_team_id") or abbr_map.get(str(row.get("away_abbr") or "").upper()) or "")
        hr = tid_map.get(h_tid)
        ar = tid_map.get(a_tid)
        if not hr or not ar:
            return out

        feat_vals = {
            "h_adj_oe": hr.get("adj_oe", float("nan")),
            "h_adj_de": hr.get("adj_de", float("nan")),
            "h_adj_em": hr.get("adj_em", float("nan")),
            "h_adj_tempo": hr.get("adj_tempo", float("nan")),
            "h_efg": hr.get("efg", float("nan")),
            "a_adj_oe": ar.get("adj_oe", float("nan")),
            "a_adj_de": ar.get("adj_de", float("nan")),
            "a_adj_em": ar.get("adj_em", float("nan")),
            "a_adj_tempo": ar.get("adj_tempo", float("nan")),
            "a_efg": ar.get("efg", float("nan")),
            "adj_em_diff": hr.get("adj_em", 0.0) - ar.get("adj_em", 0.0),
            "adj_tempo_avg": 0.5 * (hr.get("adj_tempo", 68.0) + ar.get("adj_tempo", 68.0)),
            "h_adj_off_vs_a_def": hr.get("adj_oe", 100.0) - ar.get("adj_de", 100.0),
            "a_adj_off_vs_h_def": ar.get("adj_oe", 100.0) - hr.get("adj_de", 100.0),
            "tempo_mismatch": abs(hr.get("adj_tempo", 68.0) - ar.get("adj_tempo", 68.0)),
            "h_gp": hr.get("n", float(out.get("min_games") or 10.0)),
            "a_gp": ar.get("n", float(out.get("min_games") or 10.0)),
            "early_season": 1.0 if min(hr.get("n", 10.0), ar.get("n", 10.0)) < 8 else 0.0,
        }
        import numpy as np
        import xgboost as xgb

        fcols = art["feat_cols"]
        X = np.array([[float(feat_vals.get(c, float("nan"))) for c in fcols]], dtype=np.float64)
        base_logit = _logit(p_home_base)
        dmat = xgb.DMatrix(X, base_margin=np.array([base_logit], dtype=np.float64))
        p_xgb = float(art["xgb_model"].predict(dmat)[0])
        delta_lgb = float(art["lgb_model"].predict(X, raw_score=True)[0])
        p_lgb = _expit(base_logit + delta_lgb)
        w = art.get("weights") or {"xgb": 0.6, "lgb": 0.4}
        p_ens_raw = w["xgb"] * p_xgb + w["lgb"] * p_lgb

        # Clamp residual logit shift for safety
        max_d = float(art.get("max_delta_logit", 0.45))
        delta = max(-max_d, min(max_d, _logit(p_ens_raw) - base_logit))
        p_home_new = _expit(base_logit + delta)

        p_yes_new = p_home_new if team_side == "home" else 1.0 - p_home_new
        p_side_new = p_yes_new if side == "yes" else 1.0 - p_yes_new
        p_side_new = round(min(max(p_side_new, 0.0), 1.0), 4)

        out["base_model_p"] = round(base_p, 4)
        out["model_p"] = p_side_new
        out["promoted_delta"] = round(p_side_new - base_p, 4)
        out["source"] = "%s+%s" % (out.get("source") or "ncaab_ml", art.get("version", "gb209_ncaab_ml_ens_v1"))
        return out
    except Exception:
        return dict(base_gl)


def promote_nba_prop(
    leg: Mapping[str, Any],
    base_lookup: Mapping[str, Any],
    market_key: str,
) -> dict:
    """Refine NBA player-prop in-house model_p using promoted Batch 22 ens_res + GB-210 distilled traits.

    Distilled traits integrated:
      - Minutes & role stability (projected_minutes, pregame_starter, blowout_prob)
      - Vacated minutes / usage adjustment (vacated_adj on forecast market)
      - Sharp-vs-soft book divergence (when present on leg metadata)

    Falls back to dict(base_lookup) if flag is OFF, unsupported market, or any error.
    """
    out = dict(base_lookup)
    if not is_enabled() or market_key not in NBA_SUPPORTED_MARKETS:
        return out
    try:
        art = _load_artifact("nba_prop", NBA_ART_PATH)
        if not art:
            return blend_3pm_hybrid(leg, out) if market_key == "player_threes" else out
        cal = (art.get("cal_by_mkt") or {}).get(market_key)
        if not cal:
            return blend_3pm_hybrid(leg, out) if market_key == "player_threes" else out
        base_p = float(out["model_p"])
        if not (0.0 <= base_p <= 1.0):
            return out

        side = str(leg.get("side") or "yes").lower()
        p_over_base = base_p if side == "yes" else 1.0 - base_p
        l_base = _logit(p_over_base)

        prec = out.get("player_rec") or {}
        pred_min = prec.get("projected_minutes_adjusted")
        if pred_min is None:
            pred_min = prec.get("projected_minutes", 28.0)
        try:
            pred_min_f = float(pred_min)
        except (TypeError, ValueError):
            pred_min_f = 28.0

        # Batch 22 calibrated residual on P(over)
        c0, c1, c2 = cal["coef"]
        inter = cal["intercept"]
        # Blend gently toward Batch 22 calibrated logit while preserving extreme alt-line PMF tails
        l_cal = inter + c0 * l_base + c1 * ((pred_min_f - 28.0) / 10.0) + c2 * abs(l_base)
        # Apply Batch 22 residual shift weighted most strongly near main lines, tapered in far tails
        tail_weight = 1.0 / (1.0 + 0.18 * abs(l_base))
        delta = tail_weight * (l_cal - l_base)

        # GB-210 distilled traits: vacated minutes, blowout-starter risk, sharp-vs-soft divergence
        tw = art.get("gb210_trait_weights") or {}
        m_rec = (prec.get("markets") or {}).get(market_key) or {}
        try:
            vac = float(m_rec.get("vacated_adj") or 0.0)
        except (TypeError, ValueError):
            vac = 0.0
        if math.isfinite(vac) and abs(vac) > 1e-6:
            delta += float(tw.get("vacated_adj_per_unit", 0.04)) * max(-3.0, min(3.0, vac))

        starter = bool(prec.get("pregame_starter"))
        try:
            bp = float(prec.get("blowout_prob") or 0.0)
        except (TypeError, ValueError):
            bp = 0.0
        if starter and math.isfinite(bp) and bp > 0.25:
            delta += float(tw.get("blowout_starter_penalty", -0.08)) * min(1.0, bp)

        sharp_soft = leg.get("p_sharp_minus_soft")
        if sharp_soft is not None:
            try:
                ss = float(sharp_soft)
                if math.isfinite(ss):
                    delta += float(tw.get("sharp_soft_div", 0.25)) * max(-0.15, min(0.15, ss))
            except (TypeError, ValueError):
                pass

        max_d = float(art.get("max_delta_logit", 0.35))
        delta = max(-max_d, min(max_d, delta))
        p_over_new = _expit(l_base + delta)
        p_side_new = p_over_new if side == "yes" else 1.0 - p_over_new
        p_side_new = round(min(max(p_side_new, 0.0), 1.0), 4)

        out["base_model_p"] = round(base_p, 4)
        out["model_p"] = p_side_new
        out["promoted_delta"] = round(p_side_new - base_p, 4)
        out["source"] = "%s+%s" % (out.get("source") or "nba_prop", art.get("version", "gb209_nba_props_b22_ens_v1"))
        if market_key == "player_threes":
            out = blend_3pm_hybrid(leg, out)
        return out
    except Exception:
        out = dict(base_lookup)
        if market_key == "player_threes":
            out = blend_3pm_hybrid(leg, out)
        return out


# ---------------------------------------------------------------------------
# GB-210 Round 3 decision (b): NBA_PROP_3PM_HYBRID parliament as a bounded model_p
# input for NBA 3PM props, applied after the GB-209 Batch 22 refinement.
# ---------------------------------------------------------------------------
HYBRID_3PM_ART_PATH = ROOT / "research" / "live_snipe" / "artifacts" / "nba_prop_3pm_hybrid_parl_v1.pkl"
HYBRID_3PM_FLAG_ENV = "MB_3PM_HYBRID_BLEND"
HYBRID_3PM_WEIGHT = 0.25          # share of the parliament-vs-in-house main-line logit gap applied
HYBRID_3PM_MAX_SHIFT_P = 0.02     # hard cap on the absolute model_p change
HYBRID_3PM_MIN_COVERAGE = 0.45    # minimum share of parliament features rebuilt live, else fallback
_HYBRID_LIVE_CACHE: dict = {}


def hybrid_3pm_enabled() -> bool:
    if not is_enabled():
        return False
    raw = os.environ.get(HYBRID_3PM_FLAG_ENV, "1").strip().lower()
    return raw not in ("0", "false", "off", "no", "disabled")


def _hybrid_parliament_p(art: dict, X_raw):
    import numpy as np
    med = np.asarray(art["med"], dtype=np.float64)
    mu = np.asarray(art["mu"], dtype=np.float64)
    sd = np.asarray(art["sd"], dtype=np.float64)
    imp = np.where(np.isnan(X_raw), med, X_raw)
    std = np.clip((imp - mu) / sd, -5.0, 5.0)
    mp = np.clip(X_raw[:, art["features"].index("f_p_over")], 0.02, 0.98)
    mp = np.where(np.isnan(mp), 0.5, mp)
    mp_logit = np.log(mp / (1.0 - mp))
    total = np.zeros(std.shape[0])
    for m in art["members"]:
        if m["kind"] == "neural":
            mask = np.asarray(m["mask"], dtype=np.float64)
            lin = std @ (np.asarray(m["W"], dtype=np.float64) * mask)
            h = np.tanh(std @ (np.asarray(m["U"], dtype=np.float64) * mask[:, None]))
            nonlin = h @ np.asarray(m["V"], dtype=np.float64)
            temp = math.exp(min(max(float(m["log_temp"]), -0.8), 1.0))
            logits = (lin + 0.35 * nonlin + float(m["b"]) + float(m["alpha"]) * mp_logit) / temp
            p = 1.0 / (1.0 + np.exp(-np.clip(logits, -12.0, 12.0)))
        else:
            cols = list(m["cols"])
            p = m["model"].predict_proba(imp[:, cols])[:, 1]
        total += float(m["w"]) * np.asarray(p, dtype=np.float64)
    return total


def _leg_slate(leg: Mapping[str, Any]) -> Optional[str]:
    import re
    t = str(leg.get("ticker") or leg.get("market_ticker") or "")
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", t)
    if not m:
        return None
    mons = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    if m.group(2) not in mons:
        return None
    return "%04d-%02d-%02d" % (2000 + int(m.group(1)), mons[m.group(2)], int(m.group(3)))


def _hybrid_live_table(slate: str):
    if slate in _HYBRID_LIVE_CACHE:
        return _HYBRID_LIVE_CACHE[slate]
    table = None
    try:
        import json
        import glob as _glob
        from research.live_snipe import live_3pm_hybrid_features as LF
        files = [f for f in _glob.glob(str(ROOT / "data" / "predictions" / ("nba_%s*.json" % slate))) if not f.endswith(".provenance.json")]
        names = set()
        for f in files:
            try:
                d = json.loads(Path(f).read_text())
            except Exception:
                continue
            for k, p in (d.get("players") or {}).items():
                names.add(p.get("display") or k)
        df = LF.build_live_features(slate, sorted(names)) if names else None
        if df is not None and len(df):
            table = {r["player_norm"]: r for r in df.to_dict("records")}
    except Exception:
        table = None
    _HYBRID_LIVE_CACHE[slate] = table
    return table


def hybrid_3pm_main_p(player: str, slate: str) -> Optional[dict]:
    """Parliament P(over main 3PM line) for a player on a slate, or None if unavailable."""
    try:
        import numpy as np
        art = _load_artifact("hybrid_3pm", HYBRID_3PM_ART_PATH)
        if not art:
            return None
        table = _hybrid_live_table(slate)
        if not table:
            return None
        from research.live_snipe.live_3pm_hybrid_features import norm
        row = table.get(norm(player))
        if not row or row.get("main_line") is None or row.get("market_p") is None:
            return None
        feats = art["features"]
        x = np.array([[float(row[c]) if row.get(c) is not None and _finite(row.get(c)) else float("nan") for c in feats]], dtype=np.float64)
        coverage = float(np.mean(~np.isnan(x)))
        if coverage < HYBRID_3PM_MIN_COVERAGE:
            return None
        if np.isnan(x[0, feats.index("f_p_over")]):
            return None
        p = float(_hybrid_parliament_p(art, x)[0])
        if not (0.0 < p < 1.0):
            return None
        return {"p_over_main": p, "main_line": float(row["main_line"]), "market_p": float(row["market_p"]),
                "coverage": coverage, "line_source": row.get("line_source"), "version": art.get("version")}
    except Exception:
        return None


def _finite(v) -> bool:
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def blend_3pm_hybrid(leg: Mapping[str, Any], out: Mapping[str, Any]) -> dict:
    """Bounded blend of the 3PM parliament's main-line lean into the in-house leg model_p.

    shift = WEIGHT * (logit(parliament P(over main)) - logit(in-house P(over main))), applied in the
    leg's direction (YES = over, NO = under) and capped at HYBRID_3PM_MAX_SHIFT_P in probability.
    Falls back to the unchanged input on any missing data or error.
    """
    res = dict(out)
    if not hybrid_3pm_enabled():
        return res
    try:
        slate = _leg_slate(leg)
        if not slate:
            return res
        player = leg.get("player") or str(leg.get("title") or "").replace("NO:", "").split(":")[0].strip()
        h = hybrid_3pm_main_p(player, slate)
        if not h:
            res["hybrid_3pm"] = "fallback_unavailable"
            return res
        prec = out.get("player_rec") or {}
        pmf = ((prec.get("markets") or {}).get("player_threes") or {}).get("pmf")
        if not pmf:
            res["hybrid_3pm"] = "fallback_no_pmf"
            return res
        k = int(math.floor(h["main_line"])) + 1  # over x.5 means made >= x+1
        p_in_over = float(sum(pmf[k:])) if k < len(pmf) else 0.0
        if k <= 0:
            p_in_over = 1.0
        base_p = float(res["model_p"])
        side = str(leg.get("side") or "yes").lower()
        gap = _logit(h["p_over_main"]) - _logit(p_in_over)
        shift = HYBRID_3PM_WEIGHT * gap
        if side != "yes":
            shift = -shift
        new_p = _expit(_logit(base_p) + shift)
        new_p = min(base_p + HYBRID_3PM_MAX_SHIFT_P, max(base_p - HYBRID_3PM_MAX_SHIFT_P, new_p))
        new_p = round(min(max(new_p, 0.0), 1.0), 4)
        res["pre_hybrid_model_p"] = round(base_p, 4)
        res["model_p"] = new_p
        res["hybrid_3pm"] = {"parliament_p_over_main": round(h["p_over_main"], 4), "inhouse_p_over_main": round(p_in_over, 4),
                             "main_line": h["main_line"], "line_source": h.get("line_source"),
                             "feature_coverage": round(h["coverage"], 3), "delta": round(new_p - base_p, 4),
                             "version": h.get("version")}
        res["source"] = "%s+%s" % (res.get("source") or "nba_prop", h.get("version") or "gb210_3pm_hybrid")
        return res
    except Exception:
        return dict(out)
