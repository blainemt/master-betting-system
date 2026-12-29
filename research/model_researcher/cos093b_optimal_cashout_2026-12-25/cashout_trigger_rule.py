"""CoS-093B Optimal Live Cash-Out Trigger (Pure Python, Zero External Dependencies).

Designed for direct import by Live Tracker zero-AI-credit local Python monitor (CoS-093C)
and Bet Placer execution layer (CoS-093A, scripts/cashout_combo.py).

Paper/decision-only module: never touches network, DBs, or order endpoints.
"""
from __future__ import annotations

import json
import math
import os
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any, Dict, Iterable, List, Optional, Tuple

DEFAULT_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cashout_trigger_config.json")
_DEFAULT_VOLATILE_TOKENS = ("STL", "BLK", "TD", "ANYTD", "3PT", "THREES", "HR", "STEAL", "BLOCK")
_TAKER_FEE_RATE = Decimal("0.07")
_CENTICENT = Decimal("0.0001")
_MICRO = Decimal("0.000001")


@dataclass(frozen=True)
class CashoutDecision:
    action: str  # "CASH_OUT" or "HOLD"
    delta_log_wealth: float
    delta_log_wealth_raw: float
    ce_hold_usd: float
    net_cashout_usd: float
    fee_usd: float
    p_rem_raw: float
    p_rem_eff: float
    ev_gap_usd: float
    bid_fair_ratio: float
    bankroll_frac: float
    stake_multiple: float
    n_volatile_open: int
    n_same_game_extra: int
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "delta_log_wealth": round(self.delta_log_wealth, 6),
            "delta_log_wealth_raw": round(self.delta_log_wealth_raw, 6),
            "ce_hold_usd": round(self.ce_hold_usd, 4),
            "net_cashout_usd": round(self.net_cashout_usd, 4),
            "fee_usd": round(self.fee_usd, 6),
            "p_rem_raw": round(self.p_rem_raw, 6),
            "p_rem_eff": round(self.p_rem_eff, 6),
            "ev_gap_usd": round(self.ev_gap_usd, 4),
            "bid_fair_ratio": round(self.bid_fair_ratio, 6),
            "bankroll_frac": round(self.bankroll_frac, 6),
            "stake_multiple": round(self.stake_multiple, 4),
            "n_volatile_open": self.n_volatile_open,
            "n_same_game_extra": self.n_same_game_extra,
            "reasons": list(self.reasons),
        }


def load_config(path: Optional[str] = None, preset: Optional[str] = None) -> Dict[str, Any]:
    """Load frozen JSON config, optionally overlaying a named preset."""
    cfg_path = path or DEFAULT_CONFIG_PATH
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    if preset:
        presets = cfg.get("presets", {})
        if preset not in presets:
            raise KeyError(f"Unknown preset {preset!r}; available: {sorted(presets)}")
        merged = dict(cfg)
        merged.update(presets[preset])
        merged["rule_name"] = preset
        return merged
    return cfg


def net_cashout_proceeds(
    contracts: float,
    yes_bid: float,
    fee_mode: str = "combo_centicent_floor",
) -> Tuple[float, float, float]:
    """Return (gross_proceeds, fee_dollars, net_proceeds) for selling YES contracts at yes_bid.

    Default mode combo_centicent_floor matches scripts/cashout_combo.py (CoS-093A abac22f92)
    with $0.000000 residual across all 3 Dec 25 live Kalshi cash-out fills:
      net_proceeds = floor_to_centicent(C * P_yes - 0.07 * C * P_yes * (1 - P_yes))
      fee_dollars  = C * P_yes - net_proceeds
    Stress mode per_contract_ceil uses contracts * ceil(7 * P_yes * (1 - P_yes)) / 100.
    """
    if not (math.isfinite(contracts) and math.isfinite(yes_bid)) or contracts <= 0.0 or yes_bid <= 0.0:
        return (0.0, 0.0, 0.0)
    if yes_bid >= 1.0:
        gross_d = (Decimal(str(contracts)) * Decimal(str(yes_bid))).quantize(_MICRO, rounding=ROUND_HALF_UP)
        g = float(gross_d)
        return (g, 0.0, g)
    if fee_mode == "per_contract_ceil":
        gross = contracts * yes_bid
        per_c = math.ceil(7.0 * yes_bid * (1.0 - yes_bid) - 1e-12) / 100.0
        fee = contracts * per_c
        return (gross, fee, max(0.0, gross - fee))
    c = Decimal(str(contracts))
    p = Decimal(str(yes_bid))
    q = Decimal("1") - p
    gross_d = c * p
    raw_fee_d = _TAKER_FEE_RATE * c * p * q
    net_d = (gross_d - raw_fee_d).quantize(_CENTICENT, rounding=ROUND_FLOOR)
    if net_d < Decimal("0"):
        net_d = Decimal("0.0000")
    fee_d = (gross_d - net_d).quantize(_MICRO, rounding=ROUND_HALF_UP)
    return (
        float(gross_d.quantize(_MICRO, rounding=ROUND_HALF_UP)),
        float(fee_d),
        float(net_d),
    )


def kalshi_combo_exit_fee(
    contracts: float,
    bid_price: float,
    fee_mode: str = "combo_centicent_floor",
) -> float:
    """Exact Kalshi combo sell taker fee in USD."""
    _, fee, _ = net_cashout_proceeds(contracts, bid_price, fee_mode=fee_mode)
    return fee


def net_cashout_from_bid(
    max_payout_usd: float,
    live_bid_usd: float,
    fee_mode: str = "combo_centicent_floor",
    bid_is_net: bool = False,
) -> Tuple[float, float]:
    """Return (net_cashout_usd, fee_usd) from gross live_bid_usd and max_payout_usd (= contracts)."""
    if live_bid_usd <= 0.0 or max_payout_usd <= 0.0:
        return 0.0, 0.0
    if bid_is_net:
        return float(live_bid_usd), 0.0
    bid_price = min(max(live_bid_usd / max_payout_usd, 0.0), 1.0)
    _, fee, net = net_cashout_proceeds(max_payout_usd, bid_price, fee_mode=fee_mode)
    return net, fee


def certainty_equivalent_hold(
    bankroll_usd: float,
    max_payout_usd: float,
    p_rem: float,
    gamma: float = 1.0,
) -> float:
    """Certainty equivalent dollar cash-out value of HOLDING under CRRA utility with risk aversion gamma."""
    if bankroll_usd <= 0.0 or max_payout_usd <= 0.0:
        return 0.0
    p = min(max(p_rem, 0.0), 1.0)
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return max_payout_usd
    w = bankroll_usd
    wp = w + max_payout_usd
    if abs(gamma - 1.0) < 1e-9:
        log_eu = p * math.log(wp) + (1.0 - p) * math.log(w)
        return math.exp(log_eu) - w
    one_m_g = 1.0 - gamma
    eu = p * (wp ** one_m_g) + (1.0 - p) * (w ** one_m_g)
    return (eu ** (1.0 / one_m_g)) - w


def expected_delta_log_wealth(
    bankroll_usd: float,
    max_payout_usd: float,
    net_cashout_usd: float,
    p_rem: float,
) -> float:
    """Expected log-wealth gain (in nats) of CASH_OUT vs HOLD."""
    if bankroll_usd <= 0.0 or net_cashout_usd < 0.0 or max_payout_usd < 0.0:
        return float("-inf")
    p = min(max(p_rem, 0.0), 1.0)
    u_cash = math.log(bankroll_usd + net_cashout_usd)
    u_hold = p * math.log(bankroll_usd + max_payout_usd) + (1.0 - p) * math.log(bankroll_usd)
    return u_cash - u_hold


def _is_volatile_leg(leg: Dict[str, Any], tokens: Iterable[str]) -> bool:
    hay = " ".join(
        str(leg.get(k, "") or "")
        for k in ("series", "ticker", "market_type", "stat", "title")
    ).upper()
    return any(tok in hay for tok in tokens)


def _extract_leg_prob(leg: Dict[str, Any]) -> Optional[float]:
    for k in ("live_p", "p_live", "prob", "mid", "p_cal", "model_p", "ask"):
        v = leg.get(k)
        if v is not None:
            try:
                fv = float(v)
                if 0.0 < fv <= 1.0:
                    return fv
            except (TypeError, ValueError):
                continue
    return None


def estimate_p_rem_eff(
    remaining_legs: List[Dict[str, Any]],
    config: Dict[str, Any],
    p_rem_override: Optional[float] = None,
) -> Tuple[float, float, int, int]:
    """Return (p_rem_raw, p_rem_eff, n_volatile_open, n_same_game_extra)."""
    tokens = tuple(t.upper() for t in config.get("volatile_series_tokens", _DEFAULT_VOLATILE_TOKENS))
    vol_decay = float(config.get("vol_decay", 0.97))
    vol_floor = float(config.get("vol_floor", 0.88))
    corr_decay = float(config.get("corr_decay", 0.985))
    corr_floor = float(config.get("corr_floor", 0.90))
    generic_corr_floor = float(config.get("generic_corr_floor", 0.92))

    if p_rem_override is not None:
        p_raw = float(p_rem_override)
    else:
        if not remaining_legs:
            return 0.0, 0.0, 0, 0
        p_raw = 1.0
        n_priced = 0
        for lg in remaining_legs:
            lp = _extract_leg_prob(lg)
            if lp is not None:
                p_raw *= lp
                n_priced += 1
        if n_priced == 0:
            return 0.0, 0.0, 0, 0

    p_raw = min(max(p_raw, 1e-9), 0.999999)

    n_vol = 0
    games: Counter[str] = Counter()
    for lg in remaining_legs or ():
        if _is_volatile_leg(lg, tokens):
            n_vol += 1
        g = lg.get("game") or lg.get("event") or lg.get("event_ticker")
        if g:
            games[str(g)] += 1

    vol_factor = max(vol_floor, vol_decay ** n_vol) if n_vol > 0 else 1.0

    if games:
        n_same_game_extra = sum(max(0, cnt - 1) for cnt in games.values())
        corr_factor = max(corr_floor, corr_decay ** n_same_game_extra) if n_same_game_extra > 0 else 1.0
    elif remaining_legs and len(remaining_legs) > 1:
        n_same_game_extra = min(len(remaining_legs) - 1, 6)
        corr_factor = max(generic_corr_floor, corr_decay ** n_same_game_extra)
    else:
        n_same_game_extra = 0
        corr_factor = 1.0

    p_eff = min(max(p_raw * vol_factor * corr_factor, 1e-6), 0.9999)
    return p_raw, p_eff, n_vol, n_same_game_extra


def evaluate_cashout(
    bankroll_usd: float,
    stake_usd: float,
    max_payout_usd: float,
    live_bid_usd: float,
    remaining_legs: List[Dict[str, Any]],
    config: Optional[Dict[str, Any]] = None,
    *,
    p_rem_override: Optional[float] = None,
    bid_is_net: bool = False,
) -> CashoutDecision:
    """Evaluate whether to CASH_OUT or HOLD an open live Kalshi parlay."""
    cfg = config if config is not None else load_config()
    reasons: List[str] = []

    if cfg.get("enabled", True) is False:
        return CashoutDecision(
            action="HOLD", delta_log_wealth=0.0, delta_log_wealth_raw=0.0,
            ce_hold_usd=0.0, net_cashout_usd=0.0, fee_usd=0.0,
            p_rem_raw=0.0, p_rem_eff=0.0, ev_gap_usd=0.0, bid_fair_ratio=0.0,
            bankroll_frac=0.0, stake_multiple=0.0, n_volatile_open=0, n_same_game_extra=0,
            reasons=["rule_disabled"],
        )

    if bankroll_usd <= 0.0 or max_payout_usd <= 0.0 or live_bid_usd <= 0.0:
        return CashoutDecision(
            action="HOLD", delta_log_wealth=0.0, delta_log_wealth_raw=0.0,
            ce_hold_usd=0.0, net_cashout_usd=0.0, fee_usd=0.0,
            p_rem_raw=0.0, p_rem_eff=0.0, ev_gap_usd=0.0, bid_fair_ratio=0.0,
            bankroll_frac=0.0, stake_multiple=0.0, n_volatile_open=0, n_same_game_extra=0,
            reasons=["invalid_nonpositive_inputs"],
        )

    fee_mode = str(cfg.get("fee_mode", "combo_centicent_floor"))
    c_net, fee_usd = net_cashout_from_bid(max_payout_usd, live_bid_usd, fee_mode=fee_mode, bid_is_net=bid_is_net)
    p_raw, p_eff, n_vol, n_sg_extra = estimate_p_rem_eff(remaining_legs, cfg, p_rem_override=p_rem_override)

    if p_raw <= 0.0 or p_raw >= 1.0:
        return CashoutDecision(
            action="HOLD", delta_log_wealth=0.0, delta_log_wealth_raw=0.0,
            ce_hold_usd=0.0, net_cashout_usd=c_net, fee_usd=fee_usd,
            p_rem_raw=p_raw, p_rem_eff=p_eff, ev_gap_usd=0.0, bid_fair_ratio=0.0,
            bankroll_frac=c_net / bankroll_usd,
            stake_multiple=(c_net / stake_usd) if stake_usd > 0 else 0.0,
            n_volatile_open=n_vol, n_same_game_extra=n_sg_extra,
            reasons=["missing_or_degenerate_p_rem"],
        )

    fair_ev = p_raw * max_payout_usd
    ev_gap = c_net - fair_ev
    bid_fair_ratio = (c_net / fair_ev) if fair_ev > 0.0 else 0.0
    bankroll_frac = c_net / bankroll_usd
    stake_mult = (c_net / stake_usd) if stake_usd > 0 else 0.0

    gamma = float(cfg.get("gamma", 1.0))
    ce_hold = certainty_equivalent_hold(bankroll_usd, max_payout_usd, p_eff, gamma=gamma)
    dlog_eff = expected_delta_log_wealth(bankroll_usd, max_payout_usd, c_net, p_eff)
    dlog_raw = expected_delta_log_wealth(bankroll_usd, max_payout_usd, c_net, p_raw)

    if "static_multiple" in cfg:
        sm = float(cfg["static_multiple"])
        if stake_usd > 0.0 and stake_mult >= sm:
            reasons.append(f"static_multiple_hit:{stake_mult:.2f}x>={sm:.2f}x")
            action = "CASH_OUT"
        else:
            reasons.append(f"below_static_multiple:{stake_mult:.2f}x<{sm:.2f}x")
            action = "HOLD"
        return CashoutDecision(
            action=action, delta_log_wealth=dlog_eff, delta_log_wealth_raw=dlog_raw,
            ce_hold_usd=ce_hold, net_cashout_usd=c_net, fee_usd=fee_usd,
            p_rem_raw=p_raw, p_rem_eff=p_eff, ev_gap_usd=ev_gap,
            bid_fair_ratio=bid_fair_ratio, bankroll_frac=bankroll_frac,
            stake_multiple=stake_mult, n_volatile_open=n_vol,
            n_same_game_extra=n_sg_extra, reasons=reasons,
        )

    min_cash = float(cfg.get("min_cashout_usd", 1.0))
    min_mult = float(cfg.get("min_stake_multiple", 1.0))
    min_bf = float(cfg.get("min_bankroll_frac", 0.05))
    min_bfr = float(cfg.get("min_bid_fair_ratio", 0.70))
    lowball_override = float(cfg.get("lowball_override_delta_log_w", 0.15))
    margin_nats = float(cfg.get("margin_nats", 0.015))

    blocked = False
    if c_net < min_cash:
        reasons.append(f"below_min_cashout:USD{c_net:.2f}<USD{min_cash:.2f}")
        blocked = True
    if stake_usd > 0.0 and stake_mult < min_mult:
        reasons.append(f"below_min_stake_multiple:{stake_mult:.2f}x<{min_mult:.2f}x")
        blocked = True
    if bankroll_frac < min_bf:
        reasons.append(f"below_min_bankroll_frac:{bankroll_frac:.3f}<{min_bf:.3f}")
        blocked = True
    if bid_fair_ratio < min_bfr:
        if dlog_eff >= lowball_override:
            reasons.append(f"lowball_overridden_by_large_dlog:{dlog_eff:.4f}>={lowball_override:.2f}")
        else:
            reasons.append(f"illiquid_lowball_bid:{bid_fair_ratio:.3f}<{min_bfr:.2f}")
            blocked = True

    if abs(gamma - 1.0) < 1e-9:
        ce_pass = (c_net > ce_hold) and (dlog_eff >= margin_nats)
    else:
        ce_pass = c_net >= ce_hold * (1.0 + margin_nats)

    if not ce_pass:
        reasons.append(f"below_ce_threshold:C_net=USD{c_net:.2f},CE=USD{ce_hold:.2f},dlog={dlog_eff:+.4f}<{margin_nats:.3f}")
        blocked = True

    if not blocked:
        reasons.append(f"kelly_ce_triggered:C_net=USD{c_net:.2f}>CE=USD{ce_hold:.2f},dlog={dlog_eff:+.4f}nats")
        if n_vol > 0:
            reasons.append(f"volatile_open_legs={n_vol}")
        if n_sg_extra > 0:
            reasons.append(f"same_game_extra_legs={n_sg_extra}")
        action = "CASH_OUT"
    else:
        action = "HOLD"

    return CashoutDecision(
        action=action,
        delta_log_wealth=dlog_eff,
        delta_log_wealth_raw=dlog_raw,
        ce_hold_usd=ce_hold,
        net_cashout_usd=c_net,
        fee_usd=fee_usd,
        p_rem_raw=p_raw,
        p_rem_eff=p_eff,
        ev_gap_usd=ev_gap,
        bid_fair_ratio=bid_fair_ratio,
        bankroll_frac=bankroll_frac,
        stake_multiple=stake_mult,
        n_volatile_open=n_vol,
        n_same_game_extra=n_sg_extra,
        reasons=reasons,
    )
