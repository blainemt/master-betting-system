"""Lane 40: independent audit of Lane 36 synthetic marginal-leg deliverables.

Reads outputs/lane36/ as the subject under audit, never writes there, and
recomputes every reported synthetic metric from first principles using its
own pricing math, deterministic book regeneration, and guard checks.

Pure Python 3 stdlib. Research only; all metrics are synthetic.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import importlib.util
import json
import math
import os
import random
import sys

sys.dont_write_bytecode = True

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC")
AUDIT_TOLERANCE = 1e-6
DECISION_EPS = 1e-12

HERE = os.path.dirname(os.path.abspath(__file__))
SUBJECT_DIR = os.path.join(os.path.dirname(HERE), "lane36")
SUBJECT_MODULE_PATH = os.path.join(SUBJECT_DIR, "marginal_leg_transfer.py")
SUBJECT_CSV_PATH = os.path.join(SUBJECT_DIR, "sport_comparison.csv")
SUBJECT_REPORT_PATH = os.path.join(SUBJECT_DIR, "REPORT.md")
SUBJECT_TEST_PATH = os.path.join(SUBJECT_DIR, "test_marginal_leg_transfer.py")
RESULTS_PATH = os.path.join(HERE, "audit_results.json")

_INT_FIELDS = {
    "n_books",
    "kalshi_base_legs",
    "kalshi_combo_legs",
    "dabble_base_legs",
    "dabble_combo_legs",
}
_BOOL_FIELDS = {
    "synthetic_only",
    "kalshi_decision_changes_with_quote_band",
    "dabble_decision_changes_with_quote_band",
}
_STRING_FIELDS = {"sport"}

_SUBJECT_CACHE = None


class AuditError(ValueError):
    """Raised when audit inputs are invalid."""


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_subject_module():
    """Read-only import of the Lane 36 module with bytecode writing disabled."""
    global _SUBJECT_CACHE
    if _SUBJECT_CACHE is not None:
        return _SUBJECT_CACHE
    if not os.path.exists(SUBJECT_MODULE_PATH):
        raise AuditError(f"missing subject module: {SUBJECT_MODULE_PATH}")
    spec = importlib.util.spec_from_file_location(
        "lane36_subject_under_audit", SUBJECT_MODULE_PATH
    )
    if spec is None or spec.loader is None:
        raise AuditError("could not create import spec for Lane 36 module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _SUBJECT_CACHE = module
    return module


def validate_sport(sport):
    if not isinstance(sport, str):
        raise AuditError("sport must be a string")
    normalized = sport.strip().upper()
    if normalized not in CORE_SPORTS:
        raise AuditError(f"not a core-six sport: {sport!r}")
    return normalized


def parse_iso_date(value):
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        raise AuditError(f"invalid ISO date: {value!r}")
    from datetime import date

    return date.fromisoformat(value)


def audit_synthetic_date_ok(value):
    """Independent rule: synthetic dates only 2025-11-01..2026-12-26."""
    d = parse_iso_date(value)
    return parse_iso_date("2025-11-01") <= d <= parse_iso_date("2026-12-26")


# ---------------------------------------------------------------------------
# Independent pricing math (does not call Lane 36 math functions)
# ---------------------------------------------------------------------------


def _require_prob(p):
    if not isinstance(p, (int, float)) or isinstance(p, bool) or not math.isfinite(p):
        raise AuditError("probability must be finite")
    if p <= 0.0 or p > 1.0:
        raise AuditError("probability must be in (0, 1]")
    return float(p)


def _require_shade(s):
    if not isinstance(s, (int, float)) or isinstance(s, bool) or not math.isfinite(s):
        raise AuditError("quote shade must be finite")
    if s <= 0.0:
        raise AuditError("quote shade must be positive")
    return float(s)


def audit_leg_multiplier(p, shade):
    return 1.0 / (_require_prob(p) * _require_shade(shade))


def audit_combo_multiplier(probs, shades):
    if len(probs) != len(shades):
        raise AuditError("length mismatch")
    m = 1.0
    for p, s in zip(probs, shades):
        m *= audit_leg_multiplier(p, s)
    return m


def audit_joint_prob(probs):
    jp = 1.0
    for p in probs:
        jp *= _require_prob(p)
    return jp


def audit_marginal(base_probs, base_shades, add_prob, add_shade, stake=10.0):
    if len(base_probs) != len(base_shades) or not base_probs:
        raise AuditError("invalid base combo inputs")
    p_add = _require_prob(add_prob)
    s_add = _require_shade(add_shade)
    stake = float(stake)
    if not (math.isfinite(stake) and stake > 0):
        raise AuditError("stake must be positive dollars")
    base_hit = audit_joint_prob(base_probs)
    combo_hit = audit_joint_prob(list(base_probs) + [p_add])
    base_mult = audit_combo_multiplier(base_probs, base_shades)
    add_mult = audit_leg_multiplier(p_add, s_add)
    combo_mult = base_mult * add_mult
    delta_mult = combo_mult - base_mult
    delta_hit = combo_hit - base_hit
    base_ev = base_hit * base_mult - 1.0
    combo_ev = combo_hit * combo_mult - 1.0
    delta_ev = combo_ev - base_ev
    return {
        "base_calibrated_hit_prob": base_hit,
        "combo_calibrated_hit_prob": combo_hit,
        "delta_joint_hit_prob": delta_hit,
        "base_multiplier": base_mult,
        "add_leg_multiplier": add_mult,
        "combo_multiplier": combo_mult,
        "delta_multiplier": delta_mult,
        "base_ev_per_dollar": base_ev,
        "combo_ev_per_dollar": combo_ev,
        "delta_ev_per_dollar": delta_ev,
        "delta_ev_dollars": delta_ev * stake,
        "base_break_even_prob": 1.0 / base_mult,
        "combo_break_even_prob": 1.0 / combo_mult,
        "base_calibration_edge": base_hit - 1.0 / base_mult,
        "combo_calibration_edge": combo_hit - 1.0 / combo_mult,
        "add_decision": bool(delta_ev > DECISION_EPS),
        "combo_positive_ev": bool(combo_ev > DECISION_EPS),
    }


def audit_quote_band(base_probs, base_shades, add_prob, low, high, stake=10.0):
    vlow, vhigh = float(low), float(high)
    if not (math.isfinite(vlow) and math.isfinite(vhigh) and 0 < vlow <= vhigh):
        raise AuditError("invalid quote band")
    mid = 0.5 * (vlow + vhigh)
    out = {}
    for label, shade in (("low", vlow), ("mid", mid), ("high", vhigh)):
        eff = audit_marginal(base_probs, base_shades, add_prob, shade, stake=stake)
        out[f"add_decision_at_{label}_shade"] = eff["add_decision"]
        out[f"delta_ev_at_{label}_shade"] = eff["delta_ev_per_dollar"]
    out["decision_flips_within_band"] = (
        out["add_decision_at_low_shade"] != out["add_decision_at_high_shade"]
    )
    return out


# ---------------------------------------------------------------------------
# Independent guard checks (do not call Lane 36 guard functions)
# ---------------------------------------------------------------------------


def _audit_stake_dollars(stake):
    ok_units = {"usd", "dollar", "dollars", "$"}
    bad_units = {"contract", "contracts", "share", "shares", "unit", "units", "percent", "pct", "%"}
    if isinstance(stake, bool):
        return False
    if isinstance(stake, (int, float)) and math.isfinite(stake):
        return stake > 0
    if not isinstance(stake, dict):
        return False
    for forbidden in ("contracts", "shares", "units", "percent"):
        if forbidden in stake:
            return False
    amt = stake.get("amount")
    if not isinstance(amt, (int, float)) or isinstance(amt, bool) or not math.isfinite(amt) or amt <= 0:
        return False
    unit = stake.get("currency", stake.get("unit", stake.get("stake_unit")))
    if not isinstance(unit, str):
        return False
    u = unit.strip().lower()
    return u in ok_units and u not in bad_units


def audit_kalshi_kalshi_guard(legs, protected_picks_enabled, stake):
    errors = []
    if not protected_picks_enabled:
        errors.append("protected_picks_disabled")
    if not isinstance(legs, (list, tuple)) or not legs:
        errors.append("empty_or_invalid_legs")
        return {"valid": False, "errors": errors}
    if not _audit_stake_dollars(stake):
        errors.append("stake_not_dollar_only")
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            errors.append(f"leg_{idx}_not_dict")
            continue
        side = str(leg.get("side", "")).strip().upper()
        if side not in ("YES", "NO"):
            errors.append(f"leg_{idx}_bad_side")
        mt = str(leg.get("market_type", "player_prop" if leg.get("is_player_prop") else "team")).lower()
        is_prop = mt in ("player_prop", "player", "player_props", "yes_player_prop") or bool(
            leg.get("is_player_prop")
        )
        ticker = str(leg.get("ticker", "")).upper()
        prot = "*PROT" in ticker or bool(leg.get("prot"))
        if is_prop and side == "YES" and not prot:
            errors.append(f"leg_{idx}_missing_star_prot")
    return {"valid": not errors, "errors": errors}


def audit_dabble_guard(legs):
    errors = []
    if not isinstance(legs, (list, tuple)):
        return {"valid": False, "errors": ["legs_not_sequence"]}
    if len(legs) != 16:
        errors.append(f"leg_count_{len(legs)}_not_16")
    seen = set()
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            errors.append(f"leg_{idx}_not_dict")
            continue
        eid = leg.get("event_id")
        if eid is None:
            errors.append(f"leg_{idx}_missing_event")
        elif eid in seen:
            errors.append(f"leg_{idx}_duplicate_event")
        else:
            seen.add(eid)
        if leg.get("independence_flag") is not True:
            errors.append(f"leg_{idx}_missing_or_false_independence_flag")
    return {"valid": not errors, "errors": errors}


# ---------------------------------------------------------------------------
# Subject configuration / CSV / probes
# ---------------------------------------------------------------------------


def subject_file_hashes():
    paths = {
        "marginal_leg_transfer.py": SUBJECT_MODULE_PATH,
        "test_marginal_leg_transfer.py": SUBJECT_TEST_PATH,
        "sport_comparison.csv": SUBJECT_CSV_PATH,
        "REPORT.md": SUBJECT_REPORT_PATH,
    }
    for name, path in paths.items():
        if not os.path.exists(path):
            raise AuditError(f"missing subject file: {path}")
    return {name: _sha256(path) for name, path in sorted(paths.items())}


def subject_config_audit():
    mod = load_subject_module()
    subjects = {
        "MASTER_SEED": mod.MASTER_SEED,
        "N_BOOKS_DEFAULT": mod.N_BOOKS_DEFAULT,
        "STAKE_DOLLARS": mod.STAKE_DOLLARS,
        "KALSHI_BASE_LEGS": mod.KALSHI_BASE_LEGS,
        "DABBLE_BASE_LEGS": mod.DABBLE_BASE_LEGS,
        "DABBLE_EXACT_LEGS": mod.DABBLE_EXACT_LEGS,
        "SPORT_CONFIGS": {
            s: {
                "p_band": list(mod.SPORT_CONFIGS[s]["p_band"]),
                "quote_band": list(mod.SPORT_CONFIGS[s]["quote_band"]),
                "base_legs": int(mod.SPORT_CONFIGS[s]["base_legs"]),
            }
            for s in CORE_SPORTS
        },
    }
    return subjects


def _parse_reported_row(row):
    parsed = {}
    for key, val in row.items():
        if key in _STRING_FIELDS:
            parsed[key] = val
        elif key in _BOOL_FIELDS:
            if val.lower() not in ("true", "false"):
                raise AuditError(f"invalid boolean in CSV {key}={val!r}")
            parsed[key] = val.lower() == "true"
        elif key in _INT_FIELDS:
            parsed[key] = int(val)
        else:
            parsed[key] = float(val)
    return parsed


def load_reported_rows():
    with open(SUBJECT_CSV_PATH, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
    if [r["sport"] for r in rows] != list(CORE_SPORTS):
        raise AuditError("unexpected sport rows/order in Lane 36 CSV")
    return {r["sport"]: _parse_reported_row(r) for r in rows}


def _seed_for_sport(sport, master_seed, seed_extra=0):
    return int(master_seed) + int(seed_extra) + (CORE_SPORTS.index(sport) + 1) * 100003


def _materialize_kalshi_legs(sport, base_probs, base_shades, add_prob, add_shade):
    legs = []
    for j, (p, s) in enumerate(zip(base_probs, base_shades)):
        legs.append(
            {
                "sport": sport,
                "market_type": "player_prop",
                "side": "YES",
                "ticker": f"SYN-{sport}-P{j}*PROT",
                "prot": True,
                "calibrated_prob": p,
                "quote_shade": s,
            }
        )
    legs.append(
        {
            "sport": sport,
            "market_type": "player_prop",
            "side": "YES",
            "ticker": f"SYN-{sport}-P{len(base_probs)}*PROT",
            "prot": True,
            "calibrated_prob": add_prob,
            "quote_shade": add_shade,
        }
    )
    return legs


def _materialize_dabble_legs(sport, base_probs, base_shades, add_prob, add_shade):
    legs = []
    for j, (p, s) in enumerate(zip(base_probs, base_shades)):
        legs.append(
            {
                "sport": sport,
                "market_type": "player_prop",
                "side": "YES",
                "event_id": f"SYN-{sport}-EVENT-{j:03d}",
                "independence_flag": True,
                "calibrated_prob": p,
                "quote_shade": s,
            }
        )
    legs.append(
        {
            "sport": sport,
            "market_type": "player_prop",
            "side": "YES",
            "event_id": f"SYN-{sport}-EVENT-{len(base_probs):03d}",
            "independence_flag": True,
            "calibrated_prob": add_prob,
            "quote_shade": add_shade,
        }
    )
    return legs


def _recompute_mode(sport, reported, master_seed, mode):
    """Regenerate deterministic books and compute all metrics independently."""
    p_lo = reported["p_band_lo"]
    p_hi = reported["p_band_hi"]
    q_lo = reported["quote_band_lo"]
    q_hi = reported["quote_band_hi"]
    n_books = reported["n_books"]
    stake = reported["stake_dollars"]
    if mode == "kalshi":
        base_legs = reported["kalshi_base_legs"]
        seed = _seed_for_sport(sport, master_seed, 0)
    elif mode == "dabble16":
        base_legs = reported["dabble_base_legs"]
        seed = _seed_for_sport(sport, master_seed, 500009)
    else:
        raise AuditError("unknown mode")
    rng = random.Random(seed)
    sums = {
        "base_hit": 0.0,
        "combo_hit": 0.0,
        "delta_hit": 0.0,
        "base_mult": 0.0,
        "add_mult": 0.0,
        "combo_mult": 0.0,
        "delta_mult": 0.0,
        "base_ev": 0.0,
        "combo_ev": 0.0,
        "delta_ev": 0.0,
        "delta_ev_dollars": 0.0,
        "base_be": 0.0,
        "combo_be": 0.0,
        "base_edge": 0.0,
        "combo_edge": 0.0,
        "add_actual": 0.0,
        "add_low": 0.0,
        "add_mid": 0.0,
        "add_high": 0.0,
        "delta_ev_low": 0.0,
        "delta_ev_mid": 0.0,
        "delta_ev_high": 0.0,
        "flip": 0.0,
    }
    guard_valid = 0
    guard_checked = 0
    for _ in range(n_books):
        base_probs = [rng.uniform(p_lo, p_hi) for _ in range(base_legs)]
        base_shades = [rng.uniform(q_lo, q_hi) for _ in range(base_legs)]
        add_prob = rng.uniform(p_lo, p_hi)
        add_shade = rng.uniform(q_lo, q_hi)
        eff = audit_marginal(base_probs, base_shades, add_prob, add_shade, stake=stake)
        band = audit_quote_band(
            base_probs, base_shades, add_prob, q_lo, q_hi, stake=stake
        )
        sums["base_hit"] += eff["base_calibrated_hit_prob"]
        sums["combo_hit"] += eff["combo_calibrated_hit_prob"]
        sums["delta_hit"] += eff["delta_joint_hit_prob"]
        sums["base_mult"] += eff["base_multiplier"]
        sums["add_mult"] += eff["add_leg_multiplier"]
        sums["combo_mult"] += eff["combo_multiplier"]
        sums["delta_mult"] += eff["delta_multiplier"]
        sums["base_ev"] += eff["base_ev_per_dollar"]
        sums["combo_ev"] += eff["combo_ev_per_dollar"]
        sums["delta_ev"] += eff["delta_ev_per_dollar"]
        sums["delta_ev_dollars"] += eff["delta_ev_dollars"]
        sums["base_be"] += eff["base_break_even_prob"]
        sums["combo_be"] += eff["combo_break_even_prob"]
        sums["base_edge"] += eff["base_calibration_edge"]
        sums["combo_edge"] += eff["combo_calibration_edge"]
        sums["add_actual"] += 1.0 if eff["add_decision"] else 0.0
        sums["add_low"] += 1.0 if band["add_decision_at_low_shade"] else 0.0
        sums["add_mid"] += 1.0 if band["add_decision_at_mid_shade"] else 0.0
        sums["add_high"] += 1.0 if band["add_decision_at_high_shade"] else 0.0
        sums["delta_ev_low"] += band["delta_ev_at_low_shade"]
        sums["delta_ev_mid"] += band["delta_ev_at_mid_shade"]
        sums["delta_ev_high"] += band["delta_ev_at_high_shade"]
        sums["flip"] += 1.0 if band["decision_flips_within_band"] else 0.0
        if mode == "kalshi":
            legs = _materialize_kalshi_legs(
                sport, base_probs, base_shades, add_prob, add_shade
            )
            guard = audit_kalshi_kalshi_guard(legs, True, stake)
        else:
            legs = _materialize_dabble_legs(
                sport, base_probs, base_shades, add_prob, add_shade
            )
            guard = audit_dabble_guard(legs)
        guard_checked += 1
        guard_valid += 1 if guard["valid"] else 0
    means = {key: total / n_books for key, total in sums.items()}
    return {
        "means": means,
        "guard_checked": guard_checked,
        "guard_valid": guard_valid,
        "guard_valid_rate": guard_valid / guard_checked if guard_checked else 0.0,
        "base_legs": base_legs,
        "combo_legs": base_legs + 1,
        "seed": seed,
    }


def _csv_recomputed_map(sport, reported, kalshi, dabble):
    km = kalshi["means"]
    dm = dabble["means"]
    out = {
        "sport": sport,
        "synthetic_only": True,
        "n_books": reported["n_books"],
        "stake_dollars": reported["stake_dollars"],
        "p_band_lo": reported["p_band_lo"],
        "p_band_hi": reported["p_band_hi"],
        "quote_band_lo": reported["quote_band_lo"],
        "quote_band_hi": reported["quote_band_hi"],
        "kalshi_base_legs": kalshi["base_legs"],
        "kalshi_combo_legs": kalshi["combo_legs"],
        "kalshi_mean_base_calibrated_hit_prob": km["base_hit"],
        "kalshi_mean_combo_calibrated_hit_prob": km["combo_hit"],
        "kalshi_mean_delta_joint_hit_prob": km["delta_hit"],
        "kalshi_mean_base_multiplier": km["base_mult"],
        "kalshi_mean_add_leg_multiplier": km["add_mult"],
        "kalshi_mean_combo_multiplier": km["combo_mult"],
        "kalshi_mean_delta_multiplier": km["delta_mult"],
        "kalshi_mean_base_ev_per_dollar": km["base_ev"],
        "kalshi_mean_combo_ev_per_dollar": km["combo_ev"],
        "kalshi_mean_delta_ev_per_dollar": km["delta_ev"],
        "kalshi_mean_delta_ev_dollars": km["delta_ev_dollars"],
        "kalshi_mean_base_break_even_prob": km["base_be"],
        "kalshi_mean_combo_break_even_prob": km["combo_be"],
        "kalshi_mean_base_calibration_edge": km["base_edge"],
        "kalshi_mean_combo_calibration_edge": km["combo_edge"],
        "kalshi_mean_delta_ev_at_band_low": km["delta_ev_low"],
        "kalshi_mean_delta_ev_at_band_mid": km["delta_ev_mid"],
        "kalshi_mean_delta_ev_at_band_high": km["delta_ev_high"],
        "kalshi_add_rate_actual_quote": km["add_actual"],
        "kalshi_add_rate_at_band_low": km["add_low"],
        "kalshi_add_rate_at_band_mid": km["add_mid"],
        "kalshi_add_rate_at_band_high": km["add_high"],
        "kalshi_decision_flip_rate_within_band": km["flip"],
        "kalshi_decision_changes_with_quote_band": (km["add_low"] != km["add_high"]),
        "kalshi_guard_valid_rate": kalshi["guard_valid_rate"],
        "dabble_base_legs": dabble["base_legs"],
        "dabble_combo_legs": dabble["combo_legs"],
        "dabble_mean_base_calibrated_hit_prob": dm["base_hit"],
        "dabble_mean_combo_calibrated_hit_prob": dm["combo_hit"],
        "dabble_mean_delta_joint_hit_prob": dm["delta_hit"],
        "dabble_mean_base_multiplier": dm["base_mult"],
        "dabble_mean_add_leg_multiplier": dm["add_mult"],
        "dabble_mean_combo_multiplier": dm["combo_mult"],
        "dabble_mean_delta_multiplier": dm["delta_mult"],
        "dabble_mean_base_ev_per_dollar": dm["base_ev"],
        "dabble_mean_combo_ev_per_dollar": dm["combo_ev"],
        "dabble_mean_delta_ev_per_dollar": dm["delta_ev"],
        "dabble_mean_delta_ev_dollars": dm["delta_ev_dollars"],
        "dabble_mean_base_break_even_prob": dm["base_be"],
        "dabble_mean_combo_break_even_prob": dm["combo_be"],
        "dabble_mean_combo_calibration_edge": dm["combo_edge"],
        "dabble_add_rate_actual_quote": dm["add_actual"],
        "dabble_add_rate_at_band_low": dm["add_low"],
        "dabble_add_rate_at_band_high": dm["add_high"],
        "dabble_decision_flip_rate_within_band": dm["flip"],
        "dabble_decision_changes_with_quote_band": (dm["add_low"] != dm["add_high"]),
        "dabble_guard_valid_rate": dabble["guard_valid_rate"],
    }
    return out


def _compare_maps(sport, scope, reported, recomputed, tolerance=AUDIT_TOLERANCE):
    mismatches = []
    compared = 0
    matched = 0
    diffs = {}
    for key, rep in reported.items():
        if key not in recomputed:
            mismatches.append(
                {
                    "sport": sport,
                    "scope": scope,
                    "field": key,
                    "reason": "missing from recomputed map",
                }
            )
            continue
        rec = recomputed[key]
        compared += 1
        if isinstance(rep, bool):
            ok = isinstance(rec, bool) and rec == rep
            diff = 0.0 if ok else 1.0
        elif isinstance(rep, int) and not isinstance(rep, bool):
            ok = int(rec) == rep
            diff = abs(float(rec) - float(rep))
        elif isinstance(rep, float):
            diff = abs(float(rec) - rep)
            ok = diff <= tolerance
        else:
            ok = str(rec) == str(rep)
            diff = 0.0 if ok else 1.0
        if ok:
            matched += 1
        else:
            mismatches.append(
                {
                    "sport": sport,
                    "scope": scope,
                    "field": key,
                    "reported": rep,
                    "recomputed": rec,
                    "abs_diff": diff,
                }
            )
        if isinstance(rep, float):
            diffs[key] = diff
    return {
        "compared": compared,
        "matched": matched,
        "mismatches": mismatches,
        "max_abs_diff": max(diffs.values()) if diffs else 0.0,
    }


def _probe_subject_guards():
    mod = load_subject_module()
    valid_kalshi = [
        {"market_type": "player_prop", "side": "YES", "ticker": "SYN-NBA-P1*PROT"},
        {"market_type": "team", "side": "NO", "ticker": "SYN-NBA-TEAM"},
    ]
    valid16 = [
        {"event_id": f"E{i}", "independence_flag": True} for i in range(16)
    ]
    probes = {"kalshi": {}, "dabble": {}}

    try:
        out = mod.validate_kalshi_combo(valid_kalshi, True, 10.0)
        probes["kalshi"]["valid_case_accepted"] = bool(out.get("valid") is True)
    except Exception:
        probes["kalshi"]["valid_case_accepted"] = False

    def record_kalshi(name, legs, enabled, stake):
        rejected = False
        error_type = None
        try:
            mod.validate_kalshi_combo(legs, enabled, stake)
        except Exception as exc:  # noqa: BLE001
            rejected = True
            error_type = type(exc).__name__
        probes["kalshi"][name] = {
            "rejected": rejected,
            "error_type": error_type,
            "expected_error": "ComboRuleError",
            "ok": rejected and error_type == "ComboRuleError",
        }

    record_kalshi(
        "missing_star_prot",
        [{"market_type": "player_prop", "side": "YES", "ticker": "SYN-NBA-P1"}],
        True,
        10.0,
    )
    record_kalshi("protected_picks_disabled", valid_kalshi, False, 10.0)
    record_kalshi("stake_contracts", valid_kalshi, True, {"amount": 25, "currency": "contracts"})
    record_kalshi("stake_shares", valid_kalshi, True, {"amount": 25, "unit": "shares"})
    record_kalshi("stake_percent", valid_kalshi, True, {"amount": 25, "unit": "percent"})
    record_kalshi("stake_zero", valid_kalshi, True, 0)
    record_kalshi("stake_bool", valid_kalshi, True, True)

    try:
        out = mod.validate_dabble_slip(valid16)
        probes["dabble"]["valid_case_accepted"] = bool(out.get("valid") is True)
    except Exception:
        probes["dabble"]["valid_case_accepted"] = False

    def record_dabble(name, legs):
        rejected = False
        error_type = None
        try:
            mod.validate_dabble_slip(legs)
        except Exception as exc:  # noqa: BLE001
            rejected = True
            error_type = type(exc).__name__
        probes["dabble"][name] = {
            "rejected": rejected,
            "error_type": error_type,
            "expected_error": "DabbleRuleError",
            "ok": rejected and error_type == "DabbleRuleError",
        }

    record_dabble("15_legs", valid16[:15])
    record_dabble(
        "17_legs",
        valid16 + [{"event_id": "E16", "independence_flag": True}],
    )
    record_dabble(
        "missing_independence_flag",
        [{"event_id": f"E{i}"} for i in range(16)],
    )
    bad_false = [dict(x) for x in valid16]
    bad_false[3]["independence_flag"] = False
    record_dabble("false_independence_flag", bad_false)
    record_dabble(
        "duplicate_event",
        [{"event_id": f"E{i % 15}", "independence_flag": True} for i in range(16)],
    )
    return probes


def _subject_rule_checks():
    mod = load_subject_module()
    date_cases = {
        "accept_2025_11_01": "2025-11-01",
        "accept_2026_12_26": "2026-12-26",
        "reject_2026_12_27": "2026-12-27",
        "reject_2026_12_28": "2026-12-28",
        "reject_2027_01_15": "2027-01-15",
        "reject_2027_02_25": "2027-02-25",
    }
    date_results = {}
    for name, value in date_cases.items():
        independent_ok = audit_synthetic_date_ok(value)
        subject_accepted = True
        try:
            mod.validate_synthetic_date(value)
        except Exception:  # noqa: BLE001
            subject_accepted = False
        date_results[name] = {
            "independent_accept": independent_ok,
            "subject_accept": subject_accepted,
            "match": independent_ok == subject_accepted,
        }
    subject_sports = tuple(mod.CORE_SPORTS)
    non_core_rejections = {}
    for bad in REJECTED_SPORTS:
        rejected = False
        try:
            mod.validate_sport(bad)
        except Exception:  # noqa: BLE001
            rejected = True
        non_core_rejections[bad] = rejected
    # Static stdlib-only / no forbidden DB-or-network import scan of subject module.
    with open(SUBJECT_MODULE_PATH, "r", encoding="utf-8") as fh:
        source = fh.read()
    tree = ast.parse(source)
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    forbidden = sorted(
        imports
        & {
            "sqlite3",
            "requests",
            "urllib",
            "http",
            "socket",
            "psycopg2",
            "pymysql",
            "boto3",
            "smtplib",
        }
    )
    allowed_stdlib = {"__future__", "argparse", "csv", "datetime", "math", "os", "random", "re"}
    return {
        "date_checks": date_results,
        "core_sports": list(subject_sports),
        "core_six_matches": tuple(subject_sports) == CORE_SPORTS,
        "non_core_rejections": non_core_rejections,
        "subject_imports": sorted(imports),
        "stdlib_only_expected": sorted(allowed_stdlib),
        "unexpected_imports": sorted(imports - allowed_stdlib),
        "forbidden_db_or_network_imports": forbidden,
        "ceiling_rung_exposure_cap_rule": "not_applicable_no_ceiling_rung_or_exposure_cap_logic_present",
    }


def run_audit(write_json=True):
    hashes = subject_file_hashes()
    subject_cfg = subject_config_audit()
    reported_rows = load_reported_rows()

    # Config cross-check between subject module declarations and CSV declarations.
    config_issues = []
    for sport in CORE_SPORTS:
        rep = reported_rows[sport]
        cfg = subject_cfg["SPORT_CONFIGS"][sport]
        if abs(cfg["p_band"][0] - rep["p_band_lo"]) > 1e-12 or abs(
            cfg["p_band"][1] - rep["p_band_hi"]
        ) > 1e-12:
            config_issues.append(f"{sport}: p_band mismatch")
        if abs(cfg["quote_band"][0] - rep["quote_band_lo"]) > 1e-12 or abs(
            cfg["quote_band"][1] - rep["quote_band_hi"]
        ) > 1e-12:
            config_issues.append(f"{sport}: quote_band mismatch")
        if int(cfg["base_legs"]) != rep["kalshi_base_legs"]:
            config_issues.append(f"{sport}: base_legs mismatch")
    if int(subject_cfg["N_BOOKS_DEFAULT"]) != reported_rows[CORE_SPORTS[0]]["n_books"]:
        config_issues.append("N_BOOKS_DEFAULT mismatch")
    if float(subject_cfg["STAKE_DOLLARS"]) != reported_rows[CORE_SPORTS[0]]["stake_dollars"]:
        config_issues.append("STAKE_DOLLARS mismatch")
    if int(subject_cfg["DABBLE_BASE_LEGS"]) != reported_rows[CORE_SPORTS[0]]["dabble_base_legs"]:
        config_issues.append("DABBLE_BASE_LEGS mismatch")
    if int(subject_cfg["DABBLE_EXACT_LEGS"]) != reported_rows[CORE_SPORTS[0]]["dabble_combo_legs"]:
        config_issues.append("DABBLE_EXACT_LEGS mismatch")

    kalshi_results = {}
    dabble_results = {}
    all_disputes = []
    total_fields_compared = 0
    total_fields_matched = 0
    total_kalshi_books = 0
    total_kalshi_valid = 0
    total_dabble_books = 0
    total_dabble_valid = 0
    max_abs_diff = 0.0
    master_seed = subject_cfg["MASTER_SEED"]

    for sport in CORE_SPORTS:
        rep = reported_rows[sport]
        k = _recompute_mode(sport, rep, master_seed, "kalshi")
        d = _recompute_mode(sport, rep, master_seed, "dabble16")
        total_kalshi_books += k["guard_checked"]
        total_kalshi_valid += k["guard_valid"]
        total_dabble_books += d["guard_checked"]
        total_dabble_valid += d["guard_valid"]
        km = k["means"]
        dm = d["means"]
        # Required audit metrics (reported vs recomputed).
        k_req_rep = {
            "delta_multiplier": rep["kalshi_mean_delta_multiplier"],
            "delta_joint_hit_prob": rep["kalshi_mean_delta_joint_hit_prob"],
            "delta_ev_dollars": rep["kalshi_mean_delta_ev_dollars"],
            "add_rate": rep["kalshi_add_rate_actual_quote"],
            "quote_band_low_add_rate": rep["kalshi_add_rate_at_band_low"],
            "quote_band_mid_add_rate": rep["kalshi_add_rate_at_band_mid"],
            "quote_band_high_add_rate": rep["kalshi_add_rate_at_band_high"],
            "quote_band_flip_rate": rep["kalshi_decision_flip_rate_within_band"],
            "decision_changes_with_quote_band": rep[
                "kalshi_decision_changes_with_quote_band"
            ],
            "mean_delta_ev_at_band_low": rep["kalshi_mean_delta_ev_at_band_low"],
            "mean_delta_ev_at_band_mid": rep["kalshi_mean_delta_ev_at_band_mid"],
            "mean_delta_ev_at_band_high": rep["kalshi_mean_delta_ev_at_band_high"],
            "combo_calibration_edge": rep["kalshi_mean_combo_calibration_edge"],
        }
        k_req_rec = {
            "delta_multiplier": km["delta_mult"],
            "delta_joint_hit_prob": km["delta_hit"],
            "delta_ev_dollars": km["delta_ev_dollars"],
            "add_rate": km["add_actual"],
            "quote_band_low_add_rate": km["add_low"],
            "quote_band_mid_add_rate": km["add_mid"],
            "quote_band_high_add_rate": km["add_high"],
            "quote_band_flip_rate": km["flip"],
            "decision_changes_with_quote_band": km["add_low"] != km["add_high"],
            "mean_delta_ev_at_band_low": km["delta_ev_low"],
            "mean_delta_ev_at_band_mid": km["delta_ev_mid"],
            "mean_delta_ev_at_band_high": km["delta_ev_high"],
            "combo_calibration_edge": km["combo_edge"],
        }
        d_req_rep = {
            "delta_multiplier": rep["dabble_mean_delta_multiplier"],
            "delta_joint_hit_prob": rep["dabble_mean_delta_joint_hit_prob"],
            "delta_ev_dollars": rep["dabble_mean_delta_ev_dollars"],
            "add_rate": rep["dabble_add_rate_actual_quote"],
            "quote_band_low_add_rate": rep["dabble_add_rate_at_band_low"],
            "quote_band_high_add_rate": rep["dabble_add_rate_at_band_high"],
            "quote_band_flip_rate": rep["dabble_decision_flip_rate_within_band"],
            "decision_changes_with_quote_band": rep[
                "dabble_decision_changes_with_quote_band"
            ],
            "combo_calibration_edge": rep["dabble_mean_combo_calibration_edge"],
        }
        d_req_rec = {
            "delta_multiplier": dm["delta_mult"],
            "delta_joint_hit_prob": dm["delta_hit"],
            "delta_ev_dollars": dm["delta_ev_dollars"],
            "add_rate": dm["add_actual"],
            "quote_band_low_add_rate": dm["add_low"],
            "quote_band_high_add_rate": dm["add_high"],
            "quote_band_flip_rate": dm["flip"],
            "decision_changes_with_quote_band": dm["add_low"] != dm["add_high"],
            "combo_calibration_edge": dm["combo_edge"],
        }
        # Compare every CSV field via recomputed map.
        rec_map = _csv_recomputed_map(sport, rep, k, d)
        cmp_all = _compare_maps(sport, "all_csv_fields", rep, rec_map)
        total_fields_compared += cmp_all["compared"]
        total_fields_matched += cmp_all["matched"]
        max_abs_diff = max(max_abs_diff, cmp_all["max_abs_diff"])
        all_disputes.extend(cmp_all["mismatches"])
        k_cmp_req = _compare_maps(sport, "kalshi_required", k_req_rep, k_req_rec)
        d_cmp_req = _compare_maps(sport, "dabble_required", d_req_rep, d_req_rec)
        all_disputes.extend(k_cmp_req["mismatches"])
        all_disputes.extend(d_cmp_req["mismatches"])

        kalshi_results[sport] = {
            "reported": k_req_rep,
            "recomputed": k_req_rec,
            "match": not k_cmp_req["mismatches"] and not cmp_all["mismatches"],
            "max_abs_diff_all_csv_fields": cmp_all["max_abs_diff"],
            "fields_compared": cmp_all["compared"],
            "fields_matched": cmp_all["matched"],
            "recomputed_extra": {
                "base_calibrated_hit_prob": km["base_hit"],
                "combo_calibrated_hit_prob": km["combo_hit"],
                "base_multiplier": km["base_mult"],
                "add_leg_multiplier": km["add_mult"],
                "combo_multiplier": km["combo_mult"],
                "base_ev_per_dollar": km["base_ev"],
                "combo_ev_per_dollar": km["combo_ev"],
                "delta_ev_per_dollar": km["delta_ev"],
                "base_break_even_prob": km["base_be"],
                "combo_break_even_prob": km["combo_be"],
                "base_calibration_edge": km["base_edge"],
                "combo_calibration_edge": km["combo_edge"],
            },
            "guards": {
                "books_checked": k["guard_checked"],
                "books_valid": k["guard_valid"],
                "guard_valid_rate": k["guard_valid_rate"],
            },
        }
        dabble_results[sport] = {
            "reported": d_req_rep,
            "recomputed": d_req_rec,
            "match": not d_cmp_req["mismatches"] and not cmp_all["mismatches"],
            "max_abs_diff_all_csv_fields": cmp_all["max_abs_diff"],
            "fields_compared": cmp_all["compared"],
            "fields_matched": cmp_all["matched"],
            "recomputed_extra": {
                "base_calibrated_hit_prob": dm["base_hit"],
                "combo_calibrated_hit_prob": dm["combo_hit"],
                "base_multiplier": dm["base_mult"],
                "add_leg_multiplier": dm["add_mult"],
                "combo_multiplier": dm["combo_mult"],
                "base_ev_per_dollar": dm["base_ev"],
                "combo_ev_per_dollar": dm["combo_ev"],
                "delta_ev_per_dollar": dm["delta_ev"],
                "base_break_even_prob": dm["base_be"],
                "combo_break_even_prob": dm["combo_be"],
                "combo_calibration_edge": dm["combo_edge"],
                "mean_delta_ev_at_band_low": dm["delta_ev_low"],
                "mean_delta_ev_at_band_mid": dm["delta_ev_mid"],
                "mean_delta_ev_at_band_high": dm["delta_ev_high"],
            },
            "guards": {
                "slips_checked": d["guard_checked"],
                "slips_valid": d["guard_valid"],
                "guard_valid_rate": d["guard_valid_rate"],
            },
        }

    probe_results = _probe_subject_guards()
    kalshi_probe_ok = probe_results["kalshi"].get("valid_case_accepted", False) and all(
        v["ok"] for k, v in probe_results["kalshi"].items() if isinstance(v, dict)
    )
    dabble_probe_ok = probe_results["dabble"].get("valid_case_accepted", False) and all(
        v["ok"] for k, v in probe_results["dabble"].items() if isinstance(v, dict)
    )
    guard_audit = {
        "kalshi_generated_books_checked": total_kalshi_books,
        "kalshi_generated_books_valid": total_kalshi_valid,
        "kalshi_generated_guard_rate": total_kalshi_valid / total_kalshi_books,
        "kalshi_subject_probes": probe_results["kalshi"],
        "kalshi_probe_all_ok": kalshi_probe_ok,
        "dabble_generated_slips_checked": total_dabble_books,
        "dabble_generated_slips_valid": total_dabble_valid,
        "dabble_generated_guard_rate": total_dabble_valid / total_dabble_books,
        "dabble_subject_probes": probe_results["dabble"],
        "dabble_probe_all_ok": dabble_probe_ok,
    }
    guard_audit["all_guard_checks_passed"] = bool(
        total_kalshi_books == total_kalshi_valid
        and total_dabble_books == total_dabble_valid
        and kalshi_probe_ok
        and dabble_probe_ok
    )
    rule_checks = _subject_rule_checks()
    rule_checks["config_issues"] = config_issues
    rule_checks["all_rule_checks_passed"] = bool(
        not config_issues
        and rule_checks["core_six_matches"]
        and all(v["match"] for v in rule_checks["date_checks"].values())
        and all(rule_checks["non_core_rejections"].values())
        and not rule_checks["unexpected_imports"]
        and not rule_checks["forbidden_db_or_network_imports"]
    )

    # Re-hash subject files to prove audit did not modify them.
    hashes_after = subject_file_hashes()
    subject_unchanged = hashes == hashes_after
    status = (
        "reproduced"
        if (
            not all_disputes
            and subject_unchanged
            and guard_audit["all_guard_checks_passed"]
            and rule_checks["all_rule_checks_passed"]
        )
        else "disputed"
    )
    result = {
        "lane": "lane40",
        "audit_of": "outputs/lane36",
        "all_metrics_synthetic": True,
        "status": status,
        "summary": {
            "sports_audited": list(CORE_SPORTS),
            "kalshi_books_audited": total_kalshi_books,
            "dabble16_slips_audited": total_dabble_books,
            "fields_compared": total_fields_compared,
            "fields_matched": total_fields_matched,
            "disputed_fields_count": len(all_disputes),
            "max_abs_diff_vs_csv": max_abs_diff,
            "tolerance": AUDIT_TOLERANCE,
            "subject_files_unchanged": subject_unchanged,
        },
        "subject_files_sha256": hashes,
        "subject_config": subject_cfg,
        "audit_method": {
            "pricing_math": "independent reimplementation; no Lane 36 math functions called in recomputation",
            "book_regeneration": "independent random.Random loop matching declared bands, leg counts and sport seeds",
            "aggregation": "per-book arithmetic means across n_books regenerated books",
            "decision_rule": "ADD iff delta EV per dollar > 1e-12",
            "stake_dollars": subject_cfg["STAKE_DOLLARS"],
            "tolerance": AUDIT_TOLERANCE,
        },
        "kalshi": kalshi_results,
        "dabble16": dabble_results,
        "disputes": all_disputes,
        "guard_audit": guard_audit,
        "rule_checks": rule_checks,
    }
    if write_json:
        with open(RESULTS_PATH, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, indent=2, sort_keys=True)
            fh.write("\n")
    return result


def main():
    result = run_audit(write_json=True)
    print(
        f"status={result['status']} sports={len(CORE_SPORTS)} "
        f"fields={result['summary']['fields_matched']}/{result['summary']['fields_compared']} "
        f"disputes={result['summary']['disputed_fields_count']} "
        f"max_abs_diff={result['summary']['max_abs_diff_vs_csv']:.3g}"
    )
    print(
        f"guards_kalshi={result['guard_audit']['kalshi_generated_books_valid']}/"
        f"{result['guard_audit']['kalshi_generated_books_checked']} "
        f"guards_dabble={result['guard_audit']['dabble_generated_slips_valid']}/"
        f"{result['guard_audit']['dabble_generated_slips_checked']} "
        f"all_guards={result['guard_audit']['all_guard_checks_passed']}"
    )
    print(f"wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
