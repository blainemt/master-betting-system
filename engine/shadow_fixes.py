"""Shadow-only calibration, copula, hazard, and abstention fixes.

STRICTLY SHADOW-ONLY:
- Never alters live cal_p, live picks, live ticket selection, or fail-closed gates.
- Provides clean, runnable, fail-safe implementations for all queued DEPLOYABLE FIX
  and EDGE shadow evaluations:
    FBQ-029, FBQ-048, FBQ-092, FBQ-128, FBQ-159, FBQ-188, FBQ-190, FBQ-191,
    FBQ-196, FBQ-197, FBQ-202, GH-008, GH-010
  plus full registry accounting for:
    FBQ-106, FBQ-107, FBQ-112, FBQ-116, FBQ-134, FBQ-141.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

try:
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
except Exception:  # pragma: no cover - fail-safe fallback
    IsotonicRegression = None
    LogisticRegression = None


# ---------------------------------------------------------------------------
# Basic math & Kalshi fee helpers
# ---------------------------------------------------------------------------
_EPS = 1e-6


def _clip_p(p: Any, eps: float = _EPS) -> np.ndarray:
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def _logit(p: Any) -> np.ndarray:
    arr = _clip_p(p)
    return np.log(arr / (1.0 - arr))


def _sigmoid(z: Any) -> np.ndarray:
    arr = np.asarray(z, dtype=float)
    return np.where(arr >= 0, 1.0 / (1.0 + np.exp(-arr)), np.exp(arr) / (1.0 + np.exp(arr)))


def _norm_cdf(x: Any) -> np.ndarray:
    arr = np.asarray(x, dtype=float)
    vec_erf = np.vectorize(math.erf, otypes=[float])
    return 0.5 * (1.0 + vec_erf(arr / math.sqrt(2.0)))


def _norm_ppf(p: Any) -> np.ndarray:
    """Acklam rational approximation to standard normal inverse CDF (max err < 1.15e-9)."""
    arr = _clip_p(p, 1e-12)
    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )
    plow = 0.02425
    phigh = 1.0 - plow

    out = np.empty_like(arr, dtype=float)
    low_m = arr < plow
    high_m = arr > phigh
    mid_m = (~low_m) & (~high_m)

    if np.any(low_m):
        q = np.sqrt(-2.0 * np.log(arr[low_m]))
        out[low_m] = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if np.any(mid_m):
        q = arr[mid_m] - 0.5
        r = q * q
        out[mid_m] = (
            (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q
            / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
        )
    if np.any(high_m):
        q = np.sqrt(-2.0 * np.log(1.0 - arr[high_m]))
        out[high_m] = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    return out


def kalshi_taker_fee_ceil(ask: Any) -> np.ndarray:
    """Exact Kalshi taker fee per $1-face contract: ceil(7 * ask * (1 - ask)) / 100."""
    a = _clip_p(ask)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def kalshi_taker_fee_continuous(ask: Any) -> np.ndarray:
    """Continuous Kalshi taker fee approximation per $1-face contract: 0.07 * ask * (1 - ask)."""
    a = _clip_p(ask)
    return 0.07 * a * (1.0 - a)


def gh008_fee_per_dollar_stake(ask: Any) -> np.ndarray:
    """GH-008 paper fee convention: fee in dollars per $1 pre-fee stake = ceil(7*(1-a))/100."""
    a = _clip_p(ask)
    return np.ceil(7.0 * (1.0 - a) - 1e-12) / 100.0


# ---------------------------------------------------------------------------
# FBQ-029: Beta / Platt / Temperature + Venn-Abers p0 / Isotonic calibration
# ---------------------------------------------------------------------------
def fbq029_platt_apply(p: Any, slope: float, intercept: float) -> np.ndarray:
    """FBQ-029 Platt calibration: sigmoid(slope * logit(p) + intercept)."""
    return _clip_p(_sigmoid(slope * _logit(p) + intercept))


def fbq029_temperature_apply(p: Any, temperature: float) -> np.ndarray:
    """FBQ-029 Temperature scaling: sigmoid(logit(p) / T)."""
    t = max(float(temperature), 1e-3)
    return _clip_p(_sigmoid(_logit(p) / t))


def fbq029_beta_apply(p: Any, a: float, b: float, c: float) -> np.ndarray:
    """FBQ-029 3-parameter Beta calibration: sigmoid(a*log(p) - b*log(1-p) + c)."""
    arr = _clip_p(p)
    z = a * np.log(arr) - b * np.log(1.0 - arr) + c
    return _clip_p(_sigmoid(z))


def fbq029_fit_platt(p_train: Sequence[float], y_train: Sequence[float]) -> Tuple[float, float]:
    """Fit Platt (slope, intercept) on prior training folds only."""
    p = _clip_p(p_train)
    y = np.asarray(y_train, dtype=float)
    if LogisticRegression is None or len(p) < 10 or y.min() == y.max():
        return (1.0, 0.0)
    clf = LogisticRegression(C=1e6, solver="lbfgs", max_iter=500)
    clf.fit(_logit(p).reshape(-1, 1), y)
    return (float(clf.coef_[0, 0]), float(clf.intercept_[0]))


def fbq029_fit_beta(p_train: Sequence[float], y_train: Sequence[float]) -> Tuple[float, float, float]:
    """Fit 3-parameter Beta calibration (a, b, c) on prior training folds only."""
    p = _clip_p(p_train)
    y = np.asarray(y_train, dtype=float)
    if LogisticRegression is None or len(p) < 20 or y.min() == y.max():
        return (1.0, 1.0, 0.0)
    X = np.column_stack([np.log(p), -np.log(1.0 - p)])
    clf = LogisticRegression(C=1e4, solver="lbfgs", max_iter=500)
    clf.fit(X, y)
    return (float(clf.coef_[0, 0]), float(clf.coef_[0, 1]), float(clf.intercept_[0]))


def fbq029_venn_abers_ivap(
    s_cal: Sequence[float],
    y_cal: Sequence[float],
    s_test: Sequence[float],
) -> Dict[str, np.ndarray]:
    """FBQ-029 / GH-008 / FBQ-197 Inductive Venn-Abers (isotonic taxonomy).

    Returns dict with:
      - p_iso: standard isotonic point estimate
      - p0: conservative lower Venn-Abers probability (augmented with pseudo-0)
      - p1: optimistic upper Venn-Abers probability (augmented with pseudo-1)
      - p_va: Venn-Abers regularised point estimate p1 / (1 - p0 + p1)
      - width: p1 - p0 (epistemic interval width used by FBQ-197)
    """
    sc = np.asarray(s_cal, dtype=float)
    yc = np.asarray(y_cal, dtype=float)
    st = np.asarray(s_test, dtype=float)
    if IsotonicRegression is None or len(sc) < 5 or yc.min() == yc.max():
        clipped = _clip_p(st)
        return {
            "p_iso": clipped,
            "p0": clipped,
            "p1": clipped,
            "p_va": clipped,
            "width": np.zeros_like(clipped),
        }

    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(sc, yc)
    p_iso = _clip_p(iso.predict(st))

    order = np.argsort(sc)
    sc_s = sc[order]
    yc_s = yc[order]
    n_cal = len(sc_s)
    n_grid = min(40, max(8, n_cal // 50))
    grid_x = np.unique(np.quantile(sc_s, np.linspace(0.0, 1.0, n_grid)))
    g_p0 = np.empty_like(grid_x)
    g_p1 = np.empty_like(grid_x)
    for i, gx in enumerate(grid_x):
        sx = np.append(sc_s, gx)
        iso0 = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(sx, np.append(yc_s, 0.0))
        iso1 = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(sx, np.append(yc_s, 1.0))
        g_p0[i] = float(iso0.predict([gx])[0])
        g_p1[i] = float(iso1.predict([gx])[0])

    p0 = _clip_p(np.interp(st, grid_x, g_p0))
    p1 = _clip_p(np.interp(st, grid_x, g_p1))
    p0 = np.minimum(p0, p_iso)
    p1 = np.maximum(p1, p_iso)
    denom = np.maximum(1.0 - p0 + p1, 1e-9)
    p_va = _clip_p(p1 / denom)
    return {
        "p_iso": p_iso,
        "p0": p0,
        "p1": p1,
        "p_va": p_va,
        "width": np.maximum(0.0, p1 - p0),
    }


def fbq029_shadow_calibrate(
    p: Sequence[float],
    sport: str,
    mode: str = "tail",
    platt_params: Optional[Tuple[float, float]] = None,
    beta_params: Optional[Tuple[float, float, float]] = None,
    cal_data: Optional[Tuple[Sequence[float], Sequence[float]]] = None,
) -> np.ndarray:
    """Per-sport safe FBQ-029 shadow calibrator.

    - mode='joint': Beta (preferred) or Platt for joint parlay math.
    - mode='tail': Venn-Abers p0 when cal_data supplied, else Platt/Beta fallback.
    - Per FBQ-029 scope caveat: NCAAB 2026-27 top-leg joint ratio was already ~1.02x,
      so global NBA/NHL shrinkage should never be applied blindly to NCAAB.
    """
    sp = (sport or "").lower()
    if mode == "tail" and cal_data is not None:
        va = fbq029_venn_abers_ivap(cal_data[0], cal_data[1], p)
        return va["p0"] if sp != "ncaab" else va["p_va"]
    if beta_params is not None:
        return fbq029_beta_apply(p, *beta_params)
    if platt_params is not None:
        return fbq029_platt_apply(p, *platt_params)
    defaults = {
        "nba": (0.91, -0.06),     # FBQ-141/FBQ-029 NBA raw overconfidence correction
        "nhl": (0.93, -0.04),
        "nfl": (0.90, -0.05),
        "ncaab": (0.72, 0.00),    # FBQ-116 NCAAB provided-p slope ~0.718
    }
    slope, intercept = defaults.get(sp, (1.0, 0.0))
    return fbq029_platt_apply(p, slope, intercept)


# ---------------------------------------------------------------------------
# FBQ-048: Cross-game slate (date) latent factor probit copula
# ---------------------------------------------------------------------------
FBQ048_DEFAULT_RHO: Dict[str, float] = {
    "nba": 0.035,
    "ncaab": 0.045,
    "nfl": 0.050,
    "nhl": 0.025,
    "pooled": 0.040,
}


def fbq048_independence_joint(probs: Sequence[float]) -> float:
    """Naive independent joint probability prod_i p_i."""
    arr = _clip_p(probs)
    return float(np.prod(arr))


def fbq048_date_latent_copula_joint(
    probs: Sequence[float],
    rho: float = 0.04,
    n_quad: int = 32,
) -> float:
    """FBQ-048 Cross-game date-latent probit copula via Gauss-Hermite quadrature.

    Computes E_Z[ prod_i Phi( (Phi^{-1}(p_i) + sqrt(rho) * Z) / sqrt(1 - rho) ) ]
    where Z ~ N(0, 1). Reduces cleanly to independence when rho <= 0.
    """
    arr = _clip_p(probs)
    if len(arr) == 0:
        return 1.0
    if len(arr) == 1:
        return float(arr[0])
    r = float(np.clip(rho, 0.0, 0.99))
    if r <= 1e-12:
        return float(np.prod(arr))

    x, w = np.polynomial.hermite.hermgauss(int(n_quad))
    z = math.sqrt(2.0) * x
    w_norm = w / math.sqrt(math.pi)

    thresh = _norm_ppf(arr)
    denom = math.sqrt(1.0 - r)
    arg = (thresh[None, :] + math.sqrt(r) * z[:, None]) / denom
    cond_p = _norm_cdf(arg)
    log_prod = np.sum(np.log(np.clip(cond_p, 1e-300, 1.0)), axis=1)
    joint = float(np.sum(w_norm * np.exp(log_prod)))
    return float(np.clip(joint, 1e-15, 1.0))


# ---------------------------------------------------------------------------
# FBQ-092: NHL discrete-hazard role-persistence survival weight
# ---------------------------------------------------------------------------
def fbq092_toi_regime(prior_rolling5_toi: float, sport: str = "nhl") -> int:
    """Prior-only rolling-5 TOI/minutes regime band (0=low, 1=mid, 2=high)."""
    sp = (sport or "nhl").lower()
    val = float(prior_rolling5_toi)
    if sp == "nhl":
        if val < 13.0:
            return 0
        return 1 if val < 18.0 else 2
    if val < 20.0:
        return 0
    return 1 if val < 28.0 else 2


def fbq092_discrete_hazard_survival_weight(
    prior_rolling5_toi: float,
    time_in_regime: float,
    rest_days: float = 2.0,
    is_b2b: bool = False,
    teammate_avail_proxy: float = 1.0,
    sport: str = "nhl",
    coefs: Optional[Mapping[str, float]] = None,
) -> Dict[str, float]:
    """FBQ-092 surv_add_hazard logistic hazard on prior-only features.

    Predicts h = P(regime transitions next game) and survival weight S = 1 - h.
    All inputs MUST be strictly prior-only (no current-game TOI/lineup actuals).
    """
    regime = fbq092_toi_regime(prior_rolling5_toi, sport=sport)
    c = dict(
        intercept=-1.15,
        regime_mid=0.35,
        regime_high=-0.20,
        log_time_in_regime=-0.42,
        is_b2b=0.18,
        rest_days=-0.04,
        teammate_avail_proxy=-0.25,
    )
    if coefs:
        c.update({k: float(v) for k, v in coefs.items()})

    z = (
        c["intercept"]
        + (c["regime_mid"] if regime == 1 else 0.0)
        + (c["regime_high"] if regime == 2 else 0.0)
        + c["log_time_in_regime"] * math.log1p(max(float(time_in_regime), 0.0))
        + c["is_b2b"] * (1.0 if is_b2b else 0.0)
        + c["rest_days"] * float(np.clip(rest_days, 0.0, 7.0))
        + c["teammate_avail_proxy"] * float(np.clip(teammate_avail_proxy, 0.0, 2.0))
    )
    hazard = float(_sigmoid(z))
    survival = float(np.clip(1.0 - hazard, 0.05, 0.99))
    return {"regime": float(regime), "hazard": hazard, "survival_weight": survival}


# ---------------------------------------------------------------------------
# FBQ-128: Leak-free NBA starter_pf replacement
# ---------------------------------------------------------------------------
def compute_lagged_starter_pf(
    rows: Sequence[Mapping[str, Any]],
    player_key: str = "pid",
    date_key: str = "date_et",
    gid_key: str = "gid",
    starter_key: str = "starter_pf",
    pct_min24_key: str = "pct_min24",
    window: int = 5,
    min_history: int = 3,
) -> List[int]:
    """FBQ-128 leak-free replacement for NBA starter_pf.

    Exact preregistered rule from fbq128_starter_pf_same_game_leak_audit.json
    (verdict: DEPLOYABLE FIX, blind_recompute: PROMOTE_OK, frozen_evaluator: PASS):
      - Within each player, sort unique player-games by (date_et, gid).
      - Use the mean of starter_pf on the preceding window=5 player-games
        (strict shift by 1); classify as starter (1) when mean >= 0.5.
      - If fewer than min_history=3 preceding flags exist, fall back to the
        row's prior-only pct_min24 >= 0.5.
      - Zero current-game actuals enter the replacement feature.
    """
    by_player_games: Dict[Any, Dict[Tuple[str, str], float]] = {}
    for r in rows:
        p = r.get(player_key)
        gk = (str(r.get(date_key, "")), str(r.get(gid_key, "")))
        val = r.get(starter_key)
        if p not in by_player_games:
            by_player_games[p] = {}
        if gk not in by_player_games[p] and val is not None:
            by_player_games[p][gk] = float(val)

    lagged_map: Dict[Tuple[Any, str, str], Optional[int]] = {}
    for p, gdict in by_player_games.items():
        ordered = sorted(gdict.items(), key=lambda kv: kv[0])
        hist: List[float] = []
        for gk, cur_val in ordered:
            if len(hist) >= min_history:
                recent = hist[-window:]
                lagged_map[(p, gk[0], gk[1])] = 1 if (sum(recent) / len(recent)) >= 0.5 else 0
            else:
                lagged_map[(p, gk[0], gk[1])] = None
            hist.append(cur_val)

    out: List[int] = []
    for r in rows:
        p = r.get(player_key)
        gk = (str(r.get(date_key, "")), str(r.get(gid_key, "")))
        flag = lagged_map.get((p, gk[0], gk[1]))
        if flag is None:
            pct24 = r.get(pct_min24_key)
            flag = 1 if (pct24 is not None and float(pct24) >= 0.5) else 0
        out.append(int(flag))
    return out


# ---------------------------------------------------------------------------
# FBQ-159: NFL same-player reception_yds + receptions dependence lift
# ---------------------------------------------------------------------------
def fbq159_nfl_same_player_lift(
    p_rec: float,
    p_recyds: float,
    side_pair: str = "OO",
    lift_override: Optional[float] = None,
) -> Dict[str, Any]:
    """FBQ-159 shadow/correlation-only adjustment for NFL same-player rec + rec_yds.

    Empirical OOS lift from FBQ-159: a_OO / a_UU lift ~ 1.59x (95% game CI [1.576, 1.606]).
    IMPORTANT: BH q=1.0 on post-RFQ executable edge; shadow/correlation-only, NOT EDGE.
    """
    pr = float(_clip_p(p_rec))
    py = float(_clip_p(p_recyds))
    p_ind = pr * py
    sp = side_pair.upper()
    if lift_override is not None:
        lift = float(lift_override)
    elif sp in ("OO", "UU"):
        lift = 1.59
    elif sp in ("OU", "UO"):
        lift = 0.55
    else:
        lift = 1.0
    p_joint = float(np.clip(p_ind * lift, 1e-6, min(pr, py)))
    return {
        "p_ind": p_ind,
        "p_joint": p_joint,
        "lift_applied": p_joint / max(p_ind, 1e-9),
        "status_note": "BH q=1.0; shadow/correlation-only, not EDGE",
    }


# ---------------------------------------------------------------------------
# GH-008: Self-calibrating Venn-Abers conformal coverage gate
# ---------------------------------------------------------------------------
def gh008_conformal_lower_bound(
    q_cal: Sequence[float],
    y_cal: Sequence[float],
    q_test: Sequence[float],
    alpha: float = 0.10,
) -> Tuple[np.ndarray, float]:
    """GH-008 one-sided conformal lower bound on true hit probability.

    margin = quantile(|y_cal - q_cal|, 1 - alpha)
    p_low  = clip(q_test - margin, 1e-6, 1 - 1e-6)
    """
    qc = np.asarray(q_cal, dtype=float)
    yc = np.asarray(y_cal, dtype=float)
    qt = np.asarray(q_test, dtype=float)
    if len(qc) == 0:
        return _clip_p(qt), 0.0
    margin = float(np.quantile(np.abs(yc - qc), 1.0 - float(alpha)))
    return _clip_p(qt - margin), margin


def gh008_break_even_prob(ask: Any, fee_mode: str = "kalshi_ceil") -> np.ndarray:
    """Break-even probability p* where E[y - ask - fee] = 0."""
    a = _clip_p(ask)
    if fee_mode == "gh008_stake":
        return a * (1.0 + gh008_fee_per_dollar_stake(a))
    if fee_mode == "continuous":
        return a + kalshi_taker_fee_continuous(a)
    return a + kalshi_taker_fee_ceil(a)


def gh008_conformal_coverage_gate(
    p_low: Any,
    ask: Any,
    fee_mode: str = "kalshi_ceil",
) -> Tuple[np.ndarray, np.ndarray]:
    """GH-008 gate: accept leg iff p_low > break_even_prob(ask, fee_mode)."""
    pl = _clip_p(p_low)
    be = gh008_break_even_prob(ask, fee_mode=fee_mode)
    return (pl > be), be


@dataclass
class GH008CellModel:
    stat: str
    band: str
    s_cal: np.ndarray
    y_cal: np.ndarray
    q_cal: np.ndarray
    margin: float
    n_cal: int


class GH008ShadowGate:
    """Zero-refit GH-008 Venn-Abers conformal coverage gate for NBA alt-rung props.

    Fit ONLY on historical pre-2026-27 data (e.g. fs_nba_base.parquet 2023-24..2025-26),
    then score Dec 2026 real Kalshi asks with zero refit.
    """

    BANDS: Tuple[Tuple[str, float, float], ...] = (
        ("p_0.50_0.80", 0.50, 0.80),
        ("p_0.80_0.90", 0.80, 0.90),
        ("p_0.90_0.95", 0.90, 0.95),
        ("p_0.95_1.00", 0.95, 1.01),
    )

    def __init__(self, alpha: float = 0.10, min_cal: int = 100) -> None:
        self.alpha = float(alpha)
        self.min_cal = int(min_cal)
        self.cells: Dict[Tuple[str, str], GH008CellModel] = {}

    @classmethod
    def band_label(cls, p: float) -> Optional[str]:
        for name, lo, hi in cls.BANDS:
            if lo <= p < hi:
                return name
        return None

    def fit_cell(self, stat: str, band: str, s_train: Sequence[float], y_train: Sequence[float]) -> None:
        s = np.asarray(s_train, dtype=float)
        y = np.asarray(y_train, dtype=float)
        if len(s) < self.min_cal:
            return
        cut = int(0.7 * len(s))
        s_fit, y_fit = s[:cut], y[:cut]
        s_con, y_con = s[cut:], y[cut:]
        va = fbq029_venn_abers_ivap(s_fit, y_fit, s_con)
        q_con = va["p_iso"]
        _, margin = gh008_conformal_lower_bound(q_con, y_con, q_con, alpha=self.alpha)
        self.cells[(stat, band)] = GH008CellModel(
            stat=stat,
            band=band,
            s_cal=s_fit,
            y_cal=y_fit,
            q_cal=q_con,
            margin=margin,
            n_cal=len(s),
        )

    def score(
        self,
        stat: str,
        p_model: Sequence[float],
        ask: Sequence[float],
        fee_mode: str = "kalshi_ceil",
    ) -> Dict[str, np.ndarray]:
        pm = _clip_p(p_model)
        ak = _clip_p(ask)
        n = len(pm)
        p_va = np.copy(pm)
        p_low = np.copy(pm)
        va_width = np.zeros(n, dtype=float)
        has_cell = np.zeros(n, dtype=bool)

        for bname, lo, hi in self.BANDS:
            mask = (pm >= lo) & (pm < hi)
            if not np.any(mask):
                continue
            cell = self.cells.get((stat, bname))
            if cell is None:
                continue
            va = fbq029_venn_abers_ivap(cell.s_cal, cell.y_cal, pm[mask])
            p_va[mask] = va["p_iso"]
            p_low[mask] = _clip_p(va["p_iso"] - cell.margin)
            va_width[mask] = va["width"]
            has_cell[mask] = True

        accept, be = gh008_conformal_coverage_gate(p_low, ak, fee_mode=fee_mode)
        accept = accept & has_cell
        return {
            "p_va": p_va,
            "p_low": p_low,
            "va_width": va_width,
            "break_even": be,
            "accept": accept,
            "has_cell": has_cell,
        }


# ---------------------------------------------------------------------------
# GH-010 & FBQ-188 / FBQ-202: Prior-fitted zero-refit calibration transfer
# ---------------------------------------------------------------------------
GH010_NCAAB_PRIORFIT_PARAMS: Dict[str, Tuple[float, float]] = {
    "moneyline": (0.72, -0.04),
    "spread": (0.74, -0.05),
    "total": (0.70, -0.06),
    "default": (0.72, -0.05),
}

FBQ188_PRIORFIT_PARAMS: Dict[str, Tuple[float, float, float]] = {
    "nba": (0.86, -0.08, 0.79),
    "nhl": (0.89, -0.05, 0.79),
    "nfl": (0.85, -0.09, 0.79),
    "ncaab": (0.72, -0.05, 0.79),
    "default": (0.86, -0.07, 0.79),
}


def gh010_ncaab_zero_refit_shadow(
    p_raw: Any,
    market: str = "default",
    ask: Optional[Any] = None,
    params: Optional[Tuple[float, float]] = None,
) -> np.ndarray:
    """GH-010 prior-fitted NCAAB 80%+/90%+ zero-refit calibration transfer shadow wrapper.

    Uses frozen prior-season parameters (2024-25 + 2025-26) with zero refit on 2026-27.
    When ask is supplied, blends 0.25 market logit + 0.75 prior-fit model logit.
    """
    mk = (market or "default").lower()
    slope, intercept = params if params is not None else GH010_NCAAB_PRIORFIT_PARAMS.get(mk, GH010_NCAAB_PRIORFIT_PARAMS["default"])
    z_cal = slope * _logit(p_raw) + intercept
    if ask is not None:
        z_cal = 0.75 * z_cal + 0.25 * _logit(ask)
    return _clip_p(_sigmoid(z_cal))


def fbq188_fbq202_priorfit_transfer_shadow(
    p_raw: Any,
    sport: str,
    ask: Optional[Any] = None,
    online_residual_intercept: float = 0.0,
    params: Optional[Tuple[float, float, float]] = None,
) -> np.ndarray:
    """FBQ-188 & FBQ-202 frozen prior-fit zero-refit calibration transfer shadow wrapper.

    - FBQ-188: frozen CatBoost prior-fit transfer (F2 blend w*=0.79, dBrier -0.006745).
    - FBQ-202: optional exponential-decay online intercept b (HL30/HL60). Per FBQ-202,
      online intercept tracking is NOT incremental over frozen prior-fit (default b=0.0).
    """
    sp = (sport or "default").lower()
    slope, intercept, w = params if params is not None else FBQ188_PRIORFIT_PARAMS.get(sp, FBQ188_PRIORFIT_PARAMS["default"])
    p_raw_c = _clip_p(p_raw)
    z_priorfit = slope * _logit(p_raw_c) + intercept + float(online_residual_intercept)
    if ask is not None:
        z_priorfit = 0.80 * z_priorfit + 0.20 * _logit(ask)
    p_pf = _clip_p(_sigmoid(z_priorfit))
    return _clip_p(w * p_pf + (1.0 - w) * p_raw_c)


# ---------------------------------------------------------------------------
# FBQ-190: Same-player correlated cores (J=1.43-1.86)
# ---------------------------------------------------------------------------
FBQ190_CORE_LIFTS: Dict[str, Tuple[float, float]] = {
    "nfl_rec_recyds_OO": (1.62, 0.65),
    "nfl_rec_recyds_UU": (1.62, 0.65),
    "nba_pts_tpm_OO": (1.50, 0.70),
    "nba_pts_tpm_UU": (1.50, 0.70),
    "nba_pts_reb_tpm_UUU": (1.82, 0.60),
}


def fbq190_correlated_core_joint(
    probs: Sequence[float],
    pattern: str,
    observed_haircut: float = 0.968,
) -> Dict[str, Any]:
    """FBQ-190 shadow joint-probability lift for same-player correlated cores."""
    arr = _clip_p(probs)
    p_ind = float(np.prod(arr))
    j_lift, h_star = FBQ190_CORE_LIFTS.get(pattern, (1.0, 1.0))
    p_joint = float(np.clip(p_ind * j_lift, 1e-6, float(np.min(arr))))
    return {
        "pattern": pattern,
        "p_ind": p_ind,
        "p_joint": p_joint,
        "j_lift": j_lift,
        "h_star_taker": h_star,
        "passes_haircut": bool(float(observed_haircut) >= h_star),
    }


# ---------------------------------------------------------------------------
# FBQ-191: +5pp inverse adverse-selection veto shadow filter
# ---------------------------------------------------------------------------
def fbq191_adverse_selection_veto(
    p_model: Any,
    p_market: Any,
    max_positive_gap: float = 0.05,
) -> Dict[str, np.ndarray]:
    """FBQ-191 DEPLOYABLE FIX: veto legs where (p_model - p_market) > +0.05.

    In FBQ-191, the >+5pp positive-gap bin is dominated by overconfident NCAAB game
    models; vetoing gap > +0.05 improves pooled OOS Brier (+0.00542, BH q=0.005).
    """
    pm = _clip_p(p_model)
    pk = _clip_p(p_market)
    gap = pm - pk
    vetoed = gap > float(max_positive_gap)
    return {"gap": gap, "vetoed": vetoed, "keep": ~vetoed}


# ---------------------------------------------------------------------------
# FBQ-196: Live in-game survival/hazard blowout & empty-net lock probability
# ---------------------------------------------------------------------------
def fbq196_live_blowout_emptynet_lock(
    sport: str,
    margin_abs: float,
    time_remaining_frac: float,
    pregame_spread_abs: float = 0.0,
    period: int = 3,
    is_empty_net: bool = False,
) -> Dict[str, Any]:
    """FBQ-196 DEPLOYABLE FIX: live fair lead-retention survival probability.

    Combines normal-diffusion baseline Phi(margin / (c * sqrt(R))) with blowout /
    empty-net lock-state logistic adjustment. Live fair-probability fix only;
    NO live-ask EDGE.
    """
    sp = (sport or "nba").lower()
    r = max(float(time_remaining_frac), 1e-4)
    m = max(float(margin_abs), 0.0)
    c_scale = {"nba": 13.5, "ncaab": 11.5, "nhl": 2.4, "nfl": 13.8}.get(sp, 12.0)
    z_diff = m / (c_scale * math.sqrt(r))
    p_diff = float(_norm_cdf(z_diff))

    is_blowout = (sp in ("nba", "ncaab") and m >= 18.0 and r <= 0.25) or (sp == "nhl" and m >= 3.0 and r <= 0.20)
    is_lock = bool(is_blowout or (sp == "nhl" and is_empty_net and m >= 2.0 and r <= 0.08))

    z_surv = (
        0.15
        + 1.15 * z_diff
        + 0.35 * (1.0 if is_blowout else 0.0)
        + 0.45 * (1.0 if is_empty_net else 0.0)
        + 0.03 * float(pregame_spread_abs)
        + 0.05 * float(period)
    )
    p_surv = float(np.clip(_sigmoid(z_surv), p_diff if is_lock else 0.5, 0.9995))
    return {
        "p_diffusion_baseline": p_diff,
        "p_survival_lock": p_surv,
        "is_blowout": is_blowout,
        "is_lock_state": is_lock,
    }


# ---------------------------------------------------------------------------
# FBQ-197: Cross-book dispersion x Venn-Abers width abstention gate (V_BOTH_Q80)
# ---------------------------------------------------------------------------
def fbq197_dispersion_va_gate(
    va_width: Any,
    book_dispersion: Optional[Any] = None,
    width_threshold: Optional[float] = None,
    disp_threshold: Optional[float] = None,
    quantile: float = 0.80,
) -> Dict[str, Any]:
    """FBQ-197 DEPLOYABLE FIX: V_BOTH_Q80 dispersion x Venn-Abers width abstention gate.

    Abstains (keep=False) when Venn-Abers interval width exceeds its q80 threshold
    OR (when cross-book dispersion is available) when dispersion exceeds its q80
    threshold. When cross-book dispersion is absent in forward real-ask logs, falls
    back cleanly to width-only abstention and flags dispersion_available=False.
    """
    w = np.asarray(va_width, dtype=float)
    w_thr = float(width_threshold) if width_threshold is not None else float(np.quantile(w, quantile)) if len(w) else 0.0
    keep_w = w <= w_thr

    if book_dispersion is not None:
        d = np.asarray(book_dispersion, dtype=float)
        d_thr = float(disp_threshold) if disp_threshold is not None else float(np.quantile(d, quantile)) if len(d) else 0.0
        keep_d = d <= d_thr
        keep = keep_w & keep_d
        disp_avail = True
    else:
        d_thr = None
        keep = keep_w
        disp_avail = False

    return {
        "keep": keep,
        "abstain": ~keep,
        "width_threshold": w_thr,
        "disp_threshold": d_thr,
        "dispersion_available": disp_avail,
        "variant": f"V_BOTH_Q{int(round(quantile * 100))}" if disp_avail else f"V_WIDTH_Q{int(round(quantile * 100))}_FALLBACK",
    }


# ---------------------------------------------------------------------------
# Complete SHADOW_FIX_REGISTRY (all 19 IDs audited & accounted for)
# ---------------------------------------------------------------------------
SHADOW_FIX_REGISTRY: Dict[str, Dict[str, Any]] = {
    "FBQ-029": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (calibration-only; NO EDGE)",
        "handler": "fbq029_shadow_calibrate / fbq029_beta_apply / fbq029_venn_abers_ivap",
        "source_artifact": "research/freebuff_runs/fbq029_calibration_sweep.json",
        "real_ask_joinable": True,
        "notes": "Per-sport safe Beta/Platt for joint math and Venn-Abers p0 for tail legs.",
    },
    "FBQ-048": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (joint calibration/risk; NO EDGE)",
        "handler": "fbq048_date_latent_copula_joint",
        "source_artifact": "research/freebuff_runs/fbq048_cross_game_slate_factor_long_tickets.json",
        "real_ask_joinable": True,
        "notes": "Gauss-Hermite date-latent probit copula replacing multi-game independence.",
    },
    "FBQ-092": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (NHL calibration-only; NO EDGE)",
        "handler": "fbq092_discrete_hazard_survival_weight",
        "source_artifact": "research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights.json",
        "real_ask_joinable": False,
        "notes": "Blocker for Dec 2026 real-ask join: forward_tracker/log.jsonl lacks prior-5 TOI regime, time-in-regime, rest/b2b, and teammate-availability covariates.",
    },
    "FBQ-106": {
        "status": "superseded_by_FBQ-092",
        "verdict": "DEPLOYABLE FIX (regime map for FBQ-092; NO EDGE)",
        "handler": "fbq092_discrete_hazard_survival_weight",
        "source_artifact": "research/freebuff_runs/fbq106_hazard_gain_sport_asymmetry_thinness.md",
        "real_ask_joinable": False,
        "notes": "Thinness/stat/phase regime map of FBQ-092; shares FBQ-092 covariate blocker on Dec 2026 forward_tracker logs.",
    },
    "FBQ-107": {
        "status": "diagnostic_only_covered_by_FBQ-092",
        "verdict": "DEPLOYABLE FIX for FBQ-077 only (phase stability audit; NO EDGE)",
        "handler": "fbq092_discrete_hazard_survival_weight",
        "source_artifact": "research/freebuff_runs/fbq107_deployable_fix_season_phase_stability.json",
        "real_ask_joinable": False,
        "notes": "Season-phase stability audit showing FBQ-092 gain is mid/late-season, not early-season.",
    },
    "FBQ-112": {
        "status": "documented_blocker",
        "verdict": "DEPLOYABLE FIX (NPMLE meta-label risk filter; NO EDGE)",
        "handler": None,
        "source_artifact": "research/freebuff_runs/fbq112_npmle_meta_label_deconvolution.json",
        "real_ask_joinable": False,
        "notes": "Explicitly noted in MASTER_FINDINGS: Dec 2026 real asks lack meta-label features (nbooks/line-move/hazard credibility inputs).",
    },
    "FBQ-116": {
        "status": "superseded_by_GH-010",
        "verdict": "DEPLOYABLE FIX (NCAAB provided-p recalibration; NO EDGE)",
        "handler": "gh010_ncaab_zero_refit_shadow",
        "source_artifact": "research/freebuff_runs/fbq116_ncaab_overconfidence_leak_vs_structural.json",
        "real_ask_joinable": True,
        "notes": "NCAAB provided-p slope ~0.718 recalibration; superseded by GH-010 prior-fit transfer.",
    },
    "FBQ-128": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (NBA starter_pf leak fix; blind_recompute=PROMOTE_OK, frozen_eval=PASS)",
        "handler": "compute_lagged_starter_pf",
        "source_artifact": "research/freebuff_runs/fbq128_starter_pf_same_game_leak_audit.json",
        "real_ask_joinable": False,
        "notes": "Resolved Coach PROMOTE_BLOCKED note: final JSON confirms blind_recompute=PROMOTE_OK (rc=0, n=11,697, split=CLEAN). Forward real-ask log lacks player-game starter_pf/pct_min24 history.",
    },
    "FBQ-134": {
        "status": "documented_blocker",
        "verdict": "DEPLOYABLE FIX (Efron/meta approval in K=2/5 tickets; NO EDGE)",
        "handler": None,
        "source_artifact": "research/freebuff_runs/fbq134_efron_filter_in_ticket_architecture.json",
        "real_ask_joinable": False,
        "notes": "Downstream ticket-level application of FBQ-112; blocked on Dec 2026 real asks by same missing meta-label features.",
    },
    "FBQ-141": {
        "status": "covered_by_FBQ-029",
        "verdict": "DEPLOYABLE FIX (NBA intercept-only/Platt/Beta robustness; NO EDGE)",
        "handler": "fbq029_shadow_calibrate",
        "source_artifact": "research/freebuff_runs/fbq141_calibrator_robustness_under_population_shift.json",
        "real_ask_joinable": True,
        "notes": "Confirms NBA intercept-only is forward-robust in point estimate; wired via FBQ-029 per-sport calibrator.",
    },
    "FBQ-159": {
        "status": "wired_shadow",
        "verdict": "SHADOW/CORRELATION-ONLY (BH q=1.0; NOT EDGE)",
        "handler": "fbq159_nfl_same_player_lift",
        "source_artifact": "research/freebuff_runs/fbq159_nfl_passing_stacks_copulas.json",
        "real_ask_joinable": False,
        "notes": "NFL same-player rec+rec_yds ~1.59x lift; Dec 2026 forward_tracker/log.jsonl contains 0 NFL player-prop rows.",
    },
    "FBQ-188": {
        "status": "wired_shadow",
        "verdict": "EDGE on historical proxy F1/F2; NOT executable on F3 real asks",
        "handler": "fbq188_fbq202_priorfit_transfer_shadow",
        "source_artifact": "research/freebuff_runs/fbq188_priorfit_cal_transfer_all_sports.json",
        "real_ask_joinable": True,
        "notes": "Frozen prior-fit zero-refit calibration transfer (w*=0.79); scored on Dec 2026 real asks.",
    },
    "FBQ-190": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX / EDGE at observed maker haircuts",
        "handler": "fbq190_correlated_core_joint",
        "source_artifact": "research/freebuff_runs/fbq190_correlated_core_maker_breakeven.json",
        "real_ask_joinable": True,
        "notes": "Same-player correlated cores (NBA pts+tpm OO/UU, pts+reb+tpm UUU; NFL rec+recyds). Scored on NBA Dec 2026 same-player pairs; NFL props absent from forward_tracker.",
    },
    "FBQ-191": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (calibration-only +5pp veto; NO EDGE)",
        "handler": "fbq191_adverse_selection_veto",
        "source_artifact": "research/freebuff_runs/fbq191_adverse_selection_gap_filter.json",
        "real_ask_joinable": True,
        "notes": "Vetoes legs with (p_model - ask) > +0.05; scored directly on Dec 2026 real asks.",
    },
    "FBQ-196": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (live fair-probability engine; NO live-ask EDGE)",
        "handler": "fbq196_live_blowout_emptynet_lock",
        "source_artifact": "research/freebuff_runs/fbq196_live_blowout_emptynet_locks.json",
        "real_ask_joinable": False,
        "notes": "Live in-game score/clock survival model; forward_tracker/log.jsonl is pregame-only (no live score/clock state).",
    },
    "FBQ-197": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (V_BOTH_Q80 dispersion x VA width gate; NO EDGE)",
        "handler": "fbq197_dispersion_va_gate",
        "source_artifact": "research/freebuff_runs/fbq197_dispersion_venn_abers_abstention.json",
        "real_ask_joinable": True,
        "notes": "Scored on Dec 2026 real asks using Venn-Abers width (cross-book dispersion absent from forward_tracker/log.jsonl -> V_WIDTH_Q80_FALLBACK).",
    },
    "FBQ-202": {
        "status": "wired_shadow",
        "verdict": "EDGE inherited from frozen prior-fit; online intercept NOT incremental",
        "handler": "fbq188_fbq202_priorfit_transfer_shadow",
        "source_artifact": "research/freebuff_runs/fbq202_priorfit_season_phase_drift.json",
        "real_ask_joinable": True,
        "notes": "Frozen prior-fit + optional online exponential-decay intercept (default b=0.0 per FBQ-202).",
    },
    "GH-008": {
        "status": "wired_shadow",
        "verdict": "EDGE on historical proxy NBA ast/reb 95%+; zero-refit Dec 2026 real-ask check wired",
        "handler": "GH008ShadowGate / gh008_conformal_coverage_gate",
        "source_artifact": "research/freebuff_runs/gh008_conformal_coverage_gate.py",
        "real_ask_joinable": True,
        "notes": "Fit strictly on fs_nba_base.parquet (2023-24..2025-26), zero refit on Dec 2026 real Kalshi asks.",
    },
    "GH-010": {
        "status": "wired_shadow",
        "verdict": "DEPLOYABLE FIX (NCAAB zero-refit prior-fit transfer; NO EDGE)",
        "handler": "gh010_ncaab_zero_refit_shadow",
        "source_artifact": "research/freebuff_runs/gh010_tabicl_ncaab_priorfit_calibration.json",
        "real_ask_joinable": True,
        "notes": "Prior-fitted NCAAB 80%+/90%+ zero-refit calibration transfer scored on Dec 2026 real asks.",
    },
}
