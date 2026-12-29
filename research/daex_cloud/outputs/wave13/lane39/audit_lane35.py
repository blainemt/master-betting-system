"""Independent audit of Lane 35 umpire called-strike tendency (CLA-589).

Research only. Every rate, share, and hit probability here is synthetic.
This module does not place bets, does not score the holdout window, and
does not modify outputs/lane35.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

SCHEMA = "daex.audit.lane35_cla589.v1"
EASTERN = ZoneInfo("America/New_York")

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SYNTHETIC_LAST_ELIGIBLE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)
FILTER_FLOOR = 0.01
FULL_MOVE_RATE_GAP = 0.05
EXPOSURE_CAP_USD = 50.0

CS_PRIOR = 0.47
CS_KAPPA = 250
RUNS_PER_CS_DELTA = 7.5
RUN_CAP = 0.30
TAIL_HIT = 0.005
K_PER_CS_DELTA = 3.75
K_CAP = 0.15
ZONE_PRIORS = (0.28, 0.36, 0.24, 0.12)
ZONE_KAPPA = 200
WALK_QUOTE = 0.955
WALK_START = date(2026, 12, 1)

# Frozen at the Lane 35 close. A mismatch means the audited tree changed.
FROZEN = {
    "official_tendency.py": ("7b56514dcaedad6763c753bef41721db72e3375bac7193bb38a069cd60239576", 38840),
    "test_official_tendency.py": ("d1b623ec5fd74bc4f92a1933b80e365d14f204ce4b3aa43d6b73a30ded4d273e", 25382),
    "transfer_matrix.json": ("e1ec188046fb90653262702fe9a7f10a67a8eb3c0f325e81a985887cbe6351e9", 21478),
    "REPORT.md": ("75f37092d0fc100d5dda748e2b1a653237503a18138a7403c61da6518a8658cd", 9663),
}

SPORT_SPECS = (
    {"sport": "NBA", "prior": 0.185, "kappa": 800, "ceiling": 0.008, "k": 20, "n": 40,
     "unit": "officiating_crew", "event": "rim_attack", "outcome": "shooting_foul",
     "hard_never_veto": False},
    {"sport": "NFL", "prior": 0.11, "kappa": 400, "ceiling": 0.007, "k": 8, "n": 40,
     "unit": "officiating_crew", "event": "borderline_contact", "outcome": "dpi_or_holding",
     "hard_never_veto": False},
    {"sport": "NHL", "prior": 0.22, "kappa": 500, "ceiling": 0.006, "k": 15, "n": 50,
     "unit": "referee_pair", "event": "marginal_stick_or_holding", "outcome": "minor_penalty",
     "hard_never_veto": False},
    {"sport": "NCAAB", "prior": 0.46, "kappa": 900, "ceiling": 0.007, "k": 30, "n": 60,
     "unit": "officiating_crew", "event": "block_charge", "outcome": "offensive_charge",
     "hard_never_veto": False},
    {"sport": "NCAAF", "prior": 0.10, "kappa": 500, "ceiling": 0.006, "k": 6, "n": 40,
     "unit": "officiating_crew", "event": "borderline_contact", "outcome": "dpi_or_holding",
     "hard_never_veto": False},
    {"sport": "MLB", "prior": CS_PRIOR, "kappa": CS_KAPPA, "ceiling": TAIL_HIT, "k": 8, "n": 10,
     "unit": "plate_umpire", "event": "shadow_zone_taken_pitch", "outcome": "called_strike",
     "hard_never_veto": True},
)

ROOT = Path(__file__).resolve().parents[2]
LANE35 = ROOT / "outputs" / "lane35"
OUT = Path(__file__).resolve().parent

_CACHE = None


def dump_json(obj):
    """Stable JSON. allow_nan rejects a non-finite synthetic metric."""
    return json.dumps(obj, indent=2, allow_nan=False) + "\n"


def shrink_rate(successes, trials, prior, kappa):
    """Independent shrinkage. n = 0 returns the prior. Round to 6 decimals."""
    if trials == 0:
        return round(float(prior), 6)
    value = (successes + float(prior) * float(kappa)) / (trials + float(kappa))
    return round(value, 6)


def _clip(value, lo, hi):
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


def map_mlb_effect(cs_delta):
    """Independent MLB map. +called-strike delta lowers runs and lifts the under."""
    cs_delta = float(cs_delta)
    run_shift = _clip(-cs_delta * RUNS_PER_CS_DELTA, -RUN_CAP, RUN_CAP)
    under = _clip(-run_shift / RUN_CAP * TAIL_HIT, -TAIL_HIT, TAIL_HIT)
    k_shift = _clip(cs_delta * K_PER_CS_DELTA, -K_CAP, K_CAP)
    k_hit = _clip(k_shift / K_CAP * TAIL_HIT, -TAIL_HIT, TAIL_HIT)
    return {
        "cs_delta": round(cs_delta, 6),
        "run_shift": round(run_shift, 6),
        "delta_hit": round(under, 6),
        "k_shift": round(k_shift, 6),
        "delta_hit_pitcher_k": round(k_hit, 6),
        "under_unrounded": under,
    }


def map_analog_effect(rate_delta, ceiling):
    """A 0.05 shrunk gap is a full ceiling move. Ceiling must be under 0.01."""
    ceiling = float(ceiling)
    if ceiling <= 0 or ceiling >= FILTER_FLOOR:
        raise ValueError("analog ceiling must sit strictly below the filter floor")
    raw = float(rate_delta) * (ceiling / FULL_MOVE_RATE_GAP)
    return round(_clip(raw, -ceiling, ceiling), 6)


def classify_feature(delta_hit, filter_unlocked, hard_never_veto, floor=FILTER_FLOOR):
    """candidate_filter only when the magnitude, the unlock, and the veto lock all open."""
    magnitude = abs(float(delta_hit))
    if magnitude >= float(floor) and filter_unlocked is True and hard_never_veto is not True:
        return "candidate_filter"
    return "shadow_diagnostic"


def window_status(day):
    """Eastern calendar status. Holdout is 2026-12-28 through 2027-02-25 inclusive."""
    if day <= SYNTHETIC_LAST_ELIGIBLE:
        return "ok"
    if day < HOLDOUT_START:
        return "after_synthetic_cutoff"
    if day <= HOLDOUT_END:
        return "holdout_window"
    return "not_pre_holdout"


def parse_eastern_date(value):
    """Date-only is midnight Eastern. Z is UTC. Naive text is Eastern."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        dt = datetime.fromisoformat(text).replace(tzinfo=EASTERN)
    else:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=EASTERN)
    return dt.astimezone(EASTERN).date()


def shrunk_shares(counts, priors, kappa=ZONE_KAPPA):
    """Dirichlet-style shares. The 6-decimal residual lands on the last component."""
    total = sum(counts)
    raw = [
        (count + float(prior) * float(kappa)) / (total + float(kappa))
        for count, prior in zip(counts, priors)
    ]
    micros = [int(round(value * 1_000_000)) for value in raw]
    micros[-1] += 1_000_000 - sum(micros)
    return [micro / 1_000_000 for micro in micros]


def worked_example(spec):
    rate = shrink_rate(spec["k"], spec["n"], spec["prior"], spec["kappa"])
    rate_delta = round(rate - spec["prior"], 6)
    if spec["sport"] == "MLB":
        effect = map_mlb_effect(rate_delta)
        delta_hit = effect["delta_hit"]
        run_shift = effect["run_shift"]
    else:
        effect = None
        delta_hit = map_analog_effect(rate_delta, spec["ceiling"])
        run_shift = None
    role = classify_feature(delta_hit, False, spec["hard_never_veto"])
    return {
        "sport": spec["sport"],
        "synthetic": True,
        "k": spec["k"],
        "n": spec["n"],
        "prior": spec["prior"],
        "kappa": spec["kappa"],
        "ceiling": spec["ceiling"],
        "official_unit": spec["unit"],
        "marginal_event": spec["event"],
        "strict_outcome": spec["outcome"],
        "hard_never_veto": spec["hard_never_veto"],
        "shrunk_rate": rate,
        "rate_delta": rate_delta,
        "run_shift": run_shift,
        "delta_hit": delta_hit,
        "role": role,
        "filter_candidate": role == "candidate_filter",
        "veto": False,
        "effect": effect,
    }


def recompute_walk_forward():
    """26 pre-holdout days from the published DGP. No holdout row is generated."""
    days = []
    for index in range(26):
        day = WALK_START + timedelta(days=index)
        trials = 30 + (index % 5) * 40
        raw_p = 0.47 + ((index % 6) - 2) * 0.03
        successes = int(round(trials * raw_p))
        shrunk = shrink_rate(successes, trials, CS_PRIOR, CS_KAPPA)
        rate_delta = round(shrunk - CS_PRIOR, 6)
        effect = map_mlb_effect(rate_delta)
        delta_hit = effect["delta_hit"]
        lattice = ((index * 17 + 3) % 100) / 100.0
        truth = WALK_QUOTE + delta_hit
        quote_hit = lattice < WALK_QUOTE
        hit = lattice < truth
        role = classify_feature(delta_hit, False, True)
        days.append(
            {
                "date": day.isoformat(),
                "window": window_status(day),
                "n": trials,
                "k": successes,
                "raw_p": round(raw_p, 6),
                "shrunk_rate": shrunk,
                "rate_delta": rate_delta,
                "delta_hit": delta_hit,
                "run_shift": effect["run_shift"],
                "role": role,
                "filter_candidate": role == "candidate_filter",
                "veto": False,
                "u": lattice,
                "truth": round(truth, 6),
                "quote_hit": quote_hit,
                "hit": hit,
                "hit_changed_vs_quote": hit != quote_hit,
            }
        )
    return days


def summarize_walk(days):
    positive = [day for day in days if day["delta_hit"] > 0]
    nonpositive = [day for day in days if day["delta_hit"] <= 0]

    def _rate(group):
        if not group:
            return None
        return round(sum(1 for day in group if day["hit"]) / len(group), 6)

    hit_changes = sum(1 for day in days if day["hit_changed_vs_quote"])
    pos_rate = _rate(positive)
    neg_rate = _rate(nonpositive)
    separates = bool(
        hit_changes > 0 and pos_rate is not None and neg_rate is not None and pos_rate > neg_rate
    )
    leaked = sum(1 for day in days if day["window"] != "ok" or day["date"] > "2026-12-26")
    return {
        "synthetic": True,
        "n_days": len(days),
        "start": days[0]["date"] if days else None,
        "end": days[-1]["date"] if days else None,
        "max_abs_delta_hit": round(max(abs(day["delta_hit"]) for day in days), 6),
        "mean_delta_hit": round(sum(day["delta_hit"] for day in days) / len(days), 6),
        "positive_days": len(positive),
        "nonpositive_days": len(nonpositive),
        "hit_rate_positive_delta": pos_rate,
        "hit_rate_nonpositive_delta": neg_rate,
        "days_hit_changed_vs_quote": hit_changes,
        "lattice_separates_hits": separates,
        "max_u": max(day["u"] for day in days),
        "quote": WALK_QUOTE,
        "filter_candidate_count": sum(1 for day in days if day["filter_candidate"]),
        "veto_count": sum(1 for day in days if day["veto"]),
        "non_shadow_roles": sum(1 for day in days if day["role"] != "shadow_diagnostic"),
        "leaked_days": leaked,
        "day0_delta_hit": days[0]["delta_hit"],
        "day0_under_unrounded": map_mlb_effect(days[0]["rate_delta"])["under_unrounded"],
    }


def file_fingerprint(path):
    payload = path.read_bytes()
    return {
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "cr": payload.count(b"\r"),
    }


def load_lane35():
    """Import the frozen module. The audit does not write under outputs/lane35."""
    lane = str(LANE35)
    if lane not in sys.path:
        sys.path.insert(0, lane)
    import official_tendency as ot

    return ot


def _feature_view(feature):
    keys = (
        "accepted", "reason", "veto", "role", "filter_candidate", "filter_unlocked",
        "hard_never_veto", "place_bets", "research_only", "synthetic", "shrunk_rate",
        "rate_delta", "delta_hit", "trials", "strict_calls", "n_eff", "low_history", "ceiling",
    )
    return {key: feature[key] for key in keys}


def observe_behaviors(ot):
    """Call the frozen API. These checks do not score a holdout date."""
    holdout = ot.mlb_called_strike_tendency(
        [
            {
                "sport": "MLB",
                "official_id": "ump-1",
                "ts": "2026-12-26T12:00:00",
                "zone": "shadow",
                "swing": False,
                "call": "strike",
            }
        ],
        "ump-1",
        "2026-12-28T18:00:00",
    )
    cutoff = ot.mlb_called_strike_tendency([], "ump-1", "2026-12-27T12:00:00")
    after = ot.mlb_called_strike_tendency([], "ump-1", "2027-02-26T12:00:00")
    blank = ot.official_tendency([], "NBA", "  ", "2026-12-26T18:00:00")
    mixed = ot.mlb_called_strike_tendency(
        [
            {"sport": "MLB", "official_id": "u", "ts": "2026-12-26T12:00:00", "zone": "shadow", "swing": False, "call": "strike"},
            {"sport": "MLB", "official_id": "u", "ts": "2026-12-26T12:00:01", "zone": "shadow", "swing": True, "call": "strike"},
            {"sport": "MLB", "official_id": "u", "ts": "2026-12-26T12:00:02", "zone": "heart", "swing": False, "call": "ball"},
            {"sport": "MLB", "official_id": "u", "ts": "2026-12-26T12:00:03", "zone": "shadow", "swing": False, "call": "ball"},
            {"sport": "MLB", "official_id": "u", "ts": "2026-12-26T12:00:04", "zone": "shadow", "swing": 0, "call": "strike"},
            {"sport": "MLB", "official_id": "u", "ts": "2026-12-26T12:00:05", "zone": "shadow", "swing": False, "call": None},
            {"sport": "soccer", "official_id": "u", "ts": "2026-12-26T12:00:06", "zone": "shadow", "swing": False, "call": "strike"},
            {"sport": "MLB", "official_id": "other", "ts": "2026-12-26T12:00:07", "zone": "shadow", "swing": False, "call": "strike"},
            {"sport": "MLB", "official_id": "u", "ts": "2026-12-28T12:00:00", "zone": "shadow", "swing": False, "call": "strike"},
            {"sport": "NBA", "official_id": "u", "ts": "2026-12-26T12:00:08", "zone": "shadow", "swing": False, "call": "strike"},
        ],
        "u",
        "2026-12-26T18:00:00",
    )
    shares = ot.shrunk_shares([10, 3, 0, 1], ot.MLB_ZONE_PRIORS, ot.ZONE_KAPPA)
    ncaaf_rows = [
        {"sport": "NCAAF", "official_id": "crew", "ts": "2026-12-20T12:00:00", "event": "targeting", "strict_call": True},
        {"sport": "NCAAF", "official_id": "crew", "ts": "2026-12-20T12:00:01", "event": "borderline_contact", "strict_call": True},
        {"sport": "NCAAF", "official_id": "crew", "ts": "2026-12-20T12:00:02", "event": "borderline_contact", "strict_call": False},
    ]
    ncaaf = ot.official_tendency(ncaaf_rows, "NCAAF", "crew", "2026-12-26T18:00:00")
    nfl_rows = [
        {"sport": "NFL", "official_id": "crew", "ts": "2026-12-20T12:00:00", "event": "roughing", "strict_call": True},
        {"sport": "NFL", "official_id": "crew", "ts": "2026-12-20T12:00:01", "event": "borderline_contact", "strict_call": True},
    ]
    nfl = ot.official_tendency(nfl_rows, "NFL", "crew", "2026-12-26T18:00:00")
    nba_rows = []
    for index in range(40):
        nba_rows.append(
            {
                "sport": "NBA",
                "official_id": "crew",
                "ts": "2026-12-20T12:00:%02d" % index,
                "event": "rim_attack",
                "strict_call": index < 20,
            }
        )
    nba = ot.official_tendency(nba_rows, "NBA", "crew", "2026-12-26T18:00:00")
    history_rows = [
        {
            "sport": "MLB",
            "official_id": "ump-h",
            "ts": "2026-12-26T12:00:00",
            "zone": "shadow",
            "swing": False,
            "call": "strike" if index < 40 else "ball",
        }
        for index in range(80)
    ]
    full_history = ot.mlb_called_strike_tendency(history_rows, "ump-h", "2026-12-26T18:00:00")
    invalid_raises = False
    try:
        ot.parse_pit("not-a-date")
    except ValueError:
        invalid_raises = True
    non_core = []
    for name in ("soccer", "tennis", "UFC", "EPL"):
        try:
            ot.normalize_sport(name)
        except ValueError:
            non_core.append(name)
    switch = ot.ceiling_rung_action(
        "A",
        10.0,
        {"A": 45.0, "B": 0.0, "C": 0.0},
        [
            {"player_id": "A", "rung": "safer", "eligible": True},
            {"player_id": "C", "rung": "tighter", "eligible": True},
            {"player_id": "B", "rung": "safer", "eligible": True},
        ],
    )
    blocked = ot.ceiling_rung_action(
        "A",
        10.0,
        {"A": 45.0, "B": 45.0},
        [
            {"player_id": "A", "rung": "safer", "eligible": True},
            {"player_id": "B", "rung": "safer", "eligible": True},
            {"player_id": "C", "rung": "tighter", "eligible": True},
        ],
    )
    refused = ot.ceiling_rung_action("A", 10.0, {}, [], rung="tighter")
    base_leg = {
        "sport": "MLB",
        "ts": "2026-12-26T12:00:00",
        "stake_usd": 5,
        "currency": "USD",
        "kind": "player_prop",
        "side": "YES",
        "ticker": "MLB-K*PROT",
    }
    good_legs = []
    for _ in range(16):
        leg = dict(base_leg)
        leg["kind"] = "game"
        good_legs.append(leg)
    dabble_ok = ot.slip_audit({"product": "dabble", "legs": good_legs})
    dabble_short = ot.slip_audit({"product": "dabble", "legs": good_legs[:15]})
    lowercase = dict(base_leg)
    lowercase["ticker"] = "MLB-K*prot"
    case_slip = ot.slip_audit({"product": "kalshi", "protected_picks": True, "legs": [lowercase]})
    missing = dict(base_leg)
    missing["ticker"] = "MLB-K"
    missing_slip = ot.slip_audit({"product": "kalshi", "protected_picks": True, "legs": [missing]})
    contracts = dict(base_leg)
    contracts["stake_contracts"] = 3
    contract_slip = ot.slip_audit({"product": "kalshi", "protected_picks": True, "legs": [contracts]})
    return {
        "holdout_as_of": _feature_view(holdout),
        "cutoff_as_of": _feature_view(cutoff),
        "post_holdout_as_of": _feature_view(after),
        "unassigned": _feature_view(blank),
        "mixed_trials": mixed["trials"],
        "mixed_strict_calls": mixed["strict_calls"],
        "mixed_composition_pitches": mixed["audit"]["composition_pitches"],
        "mixed_rejected": mixed["audit"]["rejected"],
        "mixed_other_official": mixed["audit"]["other_official"],
        "mixed_veto": mixed["veto"],
        "mixed_role": mixed["role"],
        "mixed_shares_sum": round(sum(mixed["zone_composition"]["shares"].values()), 6),
        "sample_shares": shares,
        "sample_shares_sum": round(sum(shares), 6),
        "ncaaf_trials": ncaaf["trials"],
        "ncaaf_strict_calls": ncaaf["strict_calls"],
        "ncaaf_rejected": ncaaf["audit"]["rejected"],
        "ncaaf_veto": ncaaf["veto"],
        "nfl_trials": nfl["trials"],
        "nfl_rejected": nfl["audit"]["rejected"],
        "nba_shrunk_rate": nba["shrunk_rate"],
        "nba_delta_hit": nba["delta_hit"],
        "nba_role": nba["role"],
        "nba_veto": nba["veto"],
        "nba_low_history": nba["low_history"],
        "full_history_low_history": full_history["low_history"],
        "full_history_n_eff": full_history["n_eff"],
        "full_history_veto": full_history["veto"],
        "full_history_role": full_history["role"],
        "invalid_as_of_raises": invalid_raises,
        "non_core_rejected": non_core,
        "window_0430z": ot.window_status("2026-12-27T04:30:00Z"),
        "window_0500z": ot.window_status("2026-12-27T05:00:00Z"),
        "classify_open": ot.classify_feature(0.02, True, False),
        "classify_locked": ot.classify_feature(0.02, False, False),
        "classify_truthy_one": ot.classify_feature(0.02, 1, False),
        "classify_mlb_lock": ot.classify_feature(0.02, True, True),
        "classify_small": ot.classify_feature(0.005, True, False),
        "switch_player": switch,
        "no_substitute": blocked,
        "tighter_refused": refused,
        "dabble_16_ok": dabble_ok["ok"],
        "dabble_15_reasons": dabble_short["reasons"],
        "prot_case_reasons": case_slip["reasons"],
        "prot_missing_reasons": missing_slip["reasons"],
        "contract_reasons": contract_slip["reasons"],
        "place_bets_on_switch": switch["place_bets"],
    }


def _check(findings, disputes, finding_id, kind, detail, lane35_value, recomputed):
    status = "reproduced" if lane35_value == recomputed else "disputed"
    findings.append(
        {
            "id": finding_id,
            "status": status,
            "kind": kind,
            "detail": detail,
            "lane35": lane35_value,
            "recomputed": recomputed,
            "synthetic": True,
        }
    )
    if status == "disputed":
        disputes.append(
            {
                "id": finding_id,
                "lane35": lane35_value,
                "recomputed": recomputed,
                "detail": detail,
            }
        )


def _scan_roles(obj, vetoes, roles, filters, bets):
    if isinstance(obj, dict):
        if obj.get("veto") is True:
            vetoes.append(True)
        role = obj.get("role")
        if role is not None and role != "shadow_diagnostic":
            roles.append(role)
        if obj.get("filter_candidate") is True:
            filters.append(True)
        if "place_bets" in obj and obj["place_bets"] is not False:
            bets.append(obj["place_bets"])
        for value in obj.values():
            _scan_roles(value, vetoes, roles, filters, bets)
    elif isinstance(obj, list):
        for value in obj:
            _scan_roles(value, vetoes, roles, filters, bets)


def preregistered_oos_plan():
    """Same gates as Lane 35. This audit does not execute them."""
    return {
        "status": "not_executed",
        "synthetic_thresholds": True,
        "holdout_start": HOLDOUT_START.isoformat(),
        "holdout_end": HOLDOUT_END.isoformat(),
        "do_not_score_dates": "2026-12-28 through 2027-02-25 inclusive",
        "baseline": "quote_only",
        "treatment": "add shrunk official delta as a logit offset capped at the sport ceiling",
        "metric": "incremental_log_loss_per_leg",
        "promote_to_candidate_filter_if": {
            "log_loss_improvement_per_leg_min": 0.002,
            "improvement_positive_in_each_of_last_n_weeks": 4,
            "abs_mean_residual_does_not_exceed_sport_ceiling": True,
            "min_officials_with_n_eff_gte_kappa": 30,
            "n_eff_definition": "official trial count",
        },
        "otherwise": "remain shadow_diagnostic and do not veto",
        "mlb_extra_lock": "hard_never_veto stays on for the plate umpire even if the log-loss gate passes",
        "note": "Thresholds are preregistered. Lane 39 did not estimate them and did not score holdout rows.",
    }


def build_audit_results():
    """Recompute, call Lane 35, and record reproduced versus disputed."""
    global _CACHE
    if _CACHE is not None:
        return _CACHE

    ot = load_lane35()
    findings = []
    disputes = []
    examples = [worked_example(spec) for spec in SPORT_SPECS]
    by_sport = {row["sport"]: row for row in examples}
    days = recompute_walk_forward()
    summary = summarize_walk(days)
    observed_walk = ot.synthetic_walk_forward()
    extreme = ot.extreme_called_strike_example()
    behaviors = observe_behaviors(ot)
    matrix_path = LANE35 / "transfer_matrix.json"
    matrix_text = matrix_path.read_text(encoding="utf-8")
    matrix = json.loads(matrix_text)
    fresh = ot.dump_json(ot.build_transfer_matrix())

    small = by_sport["MLB"]
    zero = shrink_rate(0, 0, CS_PRIOR, CS_KAPPA)
    extreme_rate = shrink_rate(6700, 10000, CS_PRIOR, CS_KAPPA)
    extreme_delta = round(extreme_rate - CS_PRIOR, 6)
    extreme_effect = map_mlb_effect(extreme_delta)
    plus_four = map_mlb_effect(0.04)

    _check(findings, disputes, "small_sample_shrinkage", "verified_arithmetic",
           "k=8 n=10 prior 0.47 kappa 250",
           matrix["worked_examples"]["small_sample_shrinkage"]["shrunk_rate"], small["shrunk_rate"])
    _check(findings, disputes, "small_sample_delta_hit", "verified_arithmetic",
           "MLB small-sample under-total shift",
           matrix["sports"][5]["worked_example"]["delta_hit"], small["delta_hit"])
    _check(findings, disputes, "zero_trial_prior", "verified_arithmetic",
           "n=0 returns the called-strike prior",
           matrix["worked_examples"]["zero_shadow_taken"]["shrunk_rate"], zero)
    _check(findings, disputes, "extreme_shrunk_rate", "verified_arithmetic",
           "k=6700 n=10000", extreme["shrunk_rate"], extreme_rate)
    _check(findings, disputes, "extreme_rate_delta", "verified_arithmetic",
           "extreme rate delta", extreme["rate_delta"], extreme_delta)
    _check(findings, disputes, "extreme_run_shift", "verified_arithmetic",
           "run shift clips at -0.30", extreme["run_shift"], extreme_effect["run_shift"])
    _check(findings, disputes, "extreme_delta_hit", "verified_arithmetic",
           "hit probability clips at 0.005", extreme["delta_hit"], extreme_effect["delta_hit"])
    _check(findings, disputes, "extreme_k_shift", "verified_arithmetic",
           "strikeout shift clips at 0.15", extreme["k_shift"], extreme_effect["k_shift"])
    _check(findings, disputes, "extreme_still_shadow", "verified_rule",
           "extreme sample does not become a filter or a veto",
           [extreme["role"], extreme["filter_candidate"], extreme["veto"], extreme["hard_never_veto"]],
           ["shadow_diagnostic", False, False, True])
    _check(findings, disputes, "plus_0_04_maps_to_full_cap", "verified_arithmetic",
           "+0.04 called-strike delta maps to -0.30 runs and +0.005 hit probability",
           [ot.map_mlb_effect(0.04)["run_shift"], ot.map_mlb_effect(0.04)["delta_hit"]],
           [plus_four["run_shift"], plus_four["delta_hit"]])

    for index, spec in enumerate(SPORT_SPECS):
        published = matrix["sports"][index]["worked_example"]
        recomputed = by_sport[spec["sport"]]
        _check(
            findings, disputes, "worked_%s" % spec["sport"], "verified_arithmetic",
            "worked example uses hypothesized prior, kappa, and ceiling",
            [published["shrunk_rate"], published["rate_delta"], published["delta_hit"], published["role"]],
            [recomputed["shrunk_rate"], recomputed["rate_delta"], recomputed["delta_hit"], recomputed["role"]],
        )
        _check(
            findings, disputes, "ceiling_%s" % spec["sport"], "verified_rule",
            "published ceiling matches the independent spec and sits under 0.01",
            matrix["quantitative_snapshot"]["ceilings"][spec["sport"]],
            spec["ceiling"],
        )

    _check(findings, disputes, "all_ceilings_below_floor", "verified_rule",
           "every ceiling is strictly below the 0.01 filter floor",
           matrix["quantitative_snapshot"]["all_ceilings_below_filter_floor"],
           all(spec["ceiling"] < FILTER_FLOOR for spec in SPORT_SPECS))
    _check(findings, disputes, "roles_all_shadow", "verified_rule",
           "snapshot roles",
           matrix["quantitative_snapshot"]["roles"],
           {spec["sport"]: "shadow_diagnostic" for spec in SPORT_SPECS})
    _check(findings, disputes, "ncaab_not_nba_copy", "verified_rule",
           "NCAAB prior, event, and kappa are not the NBA foul specification",
           [matrix["sports"][3]["prior"], matrix["sports"][3]["marginal_event"], matrix["sports"][3]["kappa"]],
           [0.46, "block_charge", 900])
    _check(findings, disputes, "ncaab_distinct_numbers", "verified_arithmetic",
           "NCAAB worked shrunk rate is not the NBA rate",
           by_sport["NCAAB"]["shrunk_rate"] != by_sport["NBA"]["shrunk_rate"]
           and by_sport["NCAAB"]["prior"] != by_sport["NBA"]["prior"],
           True)

    published_days = observed_walk["days"]
    day_matches = 0
    for recomputed, published in zip(days, published_days):
        same = all(
            recomputed[key] == published[key]
            for key in (
                "date", "window", "n", "k", "raw_p", "shrunk_rate", "rate_delta",
                "delta_hit", "role", "filter_candidate", "u", "truth", "quote_hit",
                "hit", "hit_changed_vs_quote",
            )
        )
        if same:
            day_matches += 1
    _check(findings, disputes, "walk_forward_day_match", "verified_arithmetic",
           "all 26 DGP days match Lane 35 synthetic_walk_forward",
           day_matches, 26)
    _check(findings, disputes, "walk_forward_n_days", "verified_rule",
           "pre-holdout length", observed_walk["n_days"], summary["n_days"])
    _check(findings, disputes, "walk_forward_bounds", "verified_rule",
           "2026-12-01 through 2026-12-26",
           [observed_walk["start"], observed_walk["end"], observed_walk["all_pre_holdout"]],
           ["2026-12-01", "2026-12-26", True])
    _check(findings, disputes, "walk_forward_max_abs", "verified_arithmetic",
           "max |delta_hit|", observed_walk["max_abs_delta_hit"], summary["max_abs_delta_hit"])
    _check(findings, disputes, "walk_forward_mean", "verified_arithmetic",
           "mean delta_hit", observed_walk["mean_delta_hit"], summary["mean_delta_hit"])
    _check(findings, disputes, "walk_forward_split", "verified_arithmetic",
           "positive versus nonpositive days",
           [
               sum(1 for day in published_days if day["delta_hit"] > 0),
               sum(1 for day in published_days if day["delta_hit"] <= 0),
           ],
           [summary["positive_days"], summary["nonpositive_days"]])
    _check(findings, disputes, "walk_forward_hit_rates", "verified_arithmetic",
           "lattice hit rates are descriptive, not an edge",
           [observed_walk["lattice_hit_rate_positive_delta"], observed_walk["lattice_hit_rate_nonpositive_delta"]],
           [summary["hit_rate_positive_delta"], summary["hit_rate_nonpositive_delta"]])
    _check(findings, disputes, "lattice_separates_hits", "verified_arithmetic",
           "separation flag", observed_walk["lattice_separates_hits"], summary["lattice_separates_hits"])
    _check(findings, disputes, "days_hit_changed", "verified_arithmetic",
           "hits versus the quote-only baseline",
           observed_walk["days_hit_changed_vs_quote"], summary["days_hit_changed_vs_quote"])
    _check(findings, disputes, "max_lattice_u", "verified_arithmetic",
           "largest lattice draw",
           max(day["u"] for day in published_days), summary["max_u"])
    _check(findings, disputes, "walk_filter_candidates", "verified_rule",
           "no walk-forward day clears the filter",
           observed_walk["filter_candidate_count"], summary["filter_candidate_count"])
    _check(findings, disputes, "leaked_rows", "verified_rule",
           "published literal 0 agrees with an independent date scan",
           observed_walk["leaked_rows_included"], summary["leaked_days"])

    _check(findings, disputes, "holdout_as_of_rejected", "verified_rule",
           "as_of inside the holdout is not scored and does not veto",
           [behaviors["holdout_as_of"]["accepted"], behaviors["holdout_as_of"]["reason"],
            behaviors["holdout_as_of"]["veto"], behaviors["holdout_as_of"]["shrunk_rate"],
            behaviors["holdout_as_of"]["role"]],
           [False, "as_of_holdout_window", False, None, "shadow_diagnostic"])
    _check(findings, disputes, "cutoff_distinct_from_holdout", "verified_rule",
           "2026-12-27 is after_synthetic_cutoff",
           behaviors["cutoff_as_of"]["reason"], "as_of_after_synthetic_cutoff")
    _check(findings, disputes, "post_holdout_rejected", "verified_rule",
           "after 2027-02-25 is not_pre_holdout",
           behaviors["post_holdout_as_of"]["reason"], "as_of_not_pre_holdout")
    _check(findings, disputes, "eastern_late_utc", "verified_rule",
           "04:30Z is still 2026-12-26 and 05:00Z is the cutoff",
           [behaviors["window_0430z"], behaviors["window_0500z"],
            window_status(parse_eastern_date("2026-12-27T04:30:00Z")),
            window_status(parse_eastern_date("2026-12-27T05:00:00Z"))],
           ["ok", "after_synthetic_cutoff", "ok", "after_synthetic_cutoff"])
    _check(findings, disputes, "unassigned_no_veto", "verified_rule",
           "blank official does not impute and does not veto",
           [behaviors["unassigned"]["reason"], behaviors["unassigned"]["veto"], behaviors["unassigned"]["delta_hit"]],
           ["official_unassigned", False, None])
    _check(findings, disputes, "swings_out_of_denominator", "verified_rule",
           "taken shadow pitches only; swings stay in the composition",
           [behaviors["mixed_trials"], behaviors["mixed_strict_calls"], behaviors["mixed_composition_pitches"]],
           [2, 1, 4])
    _check(findings, disputes, "mixed_rejections", "verified_rule",
           "bad swing, missing call, non-core, holdout, and sport mismatch stay out",
           behaviors["mixed_rejected"],
           {"swing_not_bool": 1, "missing_call": 1, "non_core_sport": 1, "holdout_window": 1, "sport_mismatch": 1})
    _check(findings, disputes, "other_official_counted", "verified_rule",
           "a different umpire is counted and not dropped silently",
           behaviors["mixed_other_official"], 1)
    _check(findings, disputes, "zone_shares_sum", "verified_arithmetic",
           "rounded shares sum to 1",
           [behaviors["mixed_shares_sum"], behaviors["sample_shares"]],
           [1.0, shrunk_shares([10, 3, 0, 1], ZONE_PRIORS, ZONE_KAPPA)])
    _check(findings, disputes, "ncaaf_targeting_excluded", "verified_rule",
           "targeting does not enter the NCAAF mean",
           [behaviors["ncaaf_trials"], behaviors["ncaaf_strict_calls"], behaviors["ncaaf_rejected"], behaviors["ncaaf_veto"]],
           [2, 1, {"excluded_event": 1}, False])
    _check(findings, disputes, "nfl_roughing_not_primary", "verified_rule",
           "roughing is the wrong NFL event",
           [behaviors["nfl_trials"], behaviors["nfl_rejected"]],
           [1, {"wrong_event": 1}])
    _check(findings, disputes, "nba_row_path", "verified_arithmetic",
           "20 of 40 rim attacks shrink to 0.2 and stay shadow",
           [behaviors["nba_shrunk_rate"], behaviors["nba_delta_hit"], behaviors["nba_role"], behaviors["nba_veto"]],
           [0.2, 0.0024, "shadow_diagnostic", False])
    _check(findings, disputes, "low_history_still_returned", "verified_rule",
           "under 80 trials is low_history and still not a veto; 80 clears the flag",
           [behaviors["nba_low_history"], behaviors["full_history_low_history"], behaviors["full_history_n_eff"],
            behaviors["full_history_veto"], behaviors["full_history_role"]],
           [True, False, 80, False, "shadow_diagnostic"])
    _check(findings, disputes, "non_core_rejected", "verified_rule",
           "soccer, tennis, UFC, and EPL raise",
           behaviors["non_core_rejected"], ["soccer", "tennis", "UFC", "EPL"])
    _check(findings, disputes, "invalid_as_of_raises", "verified_rule",
           "invalid as_of text raises", behaviors["invalid_as_of_raises"], True)
    _check(findings, disputes, "classify_predicate", "verified_rule",
           "unlock must be boolean True, MLB hard lock holds, floor is 0.01",
           [behaviors["classify_open"], behaviors["classify_locked"], behaviors["classify_truthy_one"],
            behaviors["classify_mlb_lock"], behaviors["classify_small"]],
           ["candidate_filter", "shadow_diagnostic", "shadow_diagnostic", "shadow_diagnostic", "shadow_diagnostic"])
    _check(findings, disputes, "independent_classify_agrees", "verified_rule",
           "audit predicate matches Lane 35 on the same inputs",
           behaviors["classify_truthy_one"],
           classify_feature(0.02, 1, False))
    _check(findings, disputes, "exposure_switches_player", "verified_rule",
           "safer rung stays; tighter candidate is ignored",
           [behaviors["switch_player"]["action"], behaviors["switch_player"]["player_id"],
            behaviors["switch_player"]["rung"], behaviors["switch_player"]["do_not_drop_rung"],
            behaviors["switch_player"]["official_tendency_changes_rung"]],
           ["switch_player", "B", "safer", True, False])
    _check(findings, disputes, "exposure_no_substitute", "verified_rule",
           "no tighter-rung fallback when every safer player is capped",
           [behaviors["no_substitute"]["action"], behaviors["no_substitute"]["player_id"],
            behaviors["no_substitute"]["reason"], behaviors["no_substitute"]["rung"],
            behaviors["no_substitute"]["do_not_drop_rung"]],
           ["stop", None, "exposure_cap_no_substitute", None, True])
    _check(findings, disputes, "tighter_rung_refused", "verified_rule",
           "calling the tighter rung is refused",
           behaviors["tighter_refused"]["reason"], "tighter_rung_refused")
    _check(findings, disputes, "dabble_sixteen", "verified_rule",
           "16 legs pass and 15 fail",
           [behaviors["dabble_16_ok"], "dabble_leg_count" in behaviors["dabble_15_reasons"]],
           [True, True])
    _check(findings, disputes, "prot_marker", "verified_rule",
           "*PROT is required and case-sensitive on YES player props",
           ["prot_marker_case" in behaviors["prot_case_reasons"],
            "prot_marker_missing" in behaviors["prot_missing_reasons"]],
           [True, True])
    _check(findings, disputes, "stakes_are_dollars", "verified_rule",
           "contract stakes fail",
           "stake_unit_not_dollars" in behaviors["contract_reasons"], True)

    vetoes, roles, filters, bets = [], [], [], []
    _scan_roles(matrix, vetoes, roles, filters, bets)
    _check(findings, disputes, "matrix_has_no_veto", "verified_rule",
           "transfer_matrix.json contains no veto true, no other role, no filter candidate, no bet",
           [len(vetoes), roles, len(filters), bets], [0, [], 0, []])
    _check(findings, disputes, "matrix_matches_builder", "verified_rule",
           "transfer_matrix.json text equals dump_json(build_transfer_matrix())",
           hashlib.sha256(matrix_text.encode("utf-8")).hexdigest(),
           hashlib.sha256(fresh.encode("utf-8")).hexdigest())
    _check(findings, disputes, "plan_not_executed", "verified_rule",
           "Lane 35 plan status",
           matrix["preregistered_plan"]["status"], "not_executed")
    _check(findings, disputes, "audit_plan_not_executed", "verified_rule",
           "Lane 39 does not execute the holdout gates",
           preregistered_oos_plan()["status"], "not_executed")
    _check(findings, disputes, "research_only_flags", "verified_rule",
           "schema flags",
           [matrix["research_only"], matrix["place_bets"], matrix["synthetic"], matrix["claim"]],
           [True, False, True, "no_real_out_of_sample_edge"])

    fingerprints = {}
    for name, (digest, size) in FROZEN.items():
        current = file_fingerprint(LANE35 / name)
        fingerprints[name] = current
        _check(
            findings, disputes, "frozen_%s" % name, "verified_integrity",
            "Lane 35 file bytes match the close fingerprint",
            [current["sha256"], current["bytes"], current["cr"]],
            [digest, size, 0],
        )

    source = (LANE35 / "official_tendency.py").read_text(encoding="utf-8")
    observations = [
        {
            "id": "sport_record_filter_candidate_constant",
            "status": "consistent",
            "detail": (
                "_sport_record writes filter_candidate as the constant false. "
                "classify_feature cannot return candidate_filter while the lock is closed "
                "and every ceiling is under 0.01, so the emitted value matches the predicate."
            ),
            "present_in_source": '"filter_candidate": False' in source,
        },
        {
            "id": "snapshot_roles_constant",
            "status": "consistent",
            "detail": (
                "quantitative_snapshot fills every role with shadow_diagnostic directly. "
                "The worked-example roles from classify_feature are the same string."
            ),
        },
        {
            "id": "leaked_rows_literal",
            "status": "consistent",
            "detail": (
                "synthetic_walk_forward stores leaked_rows_included as the literal 0. "
                "An independent scan of the 26 generated dates found 0 days outside the pre-holdout window."
            ),
        },
        {
            "id": "day0_rounding",
            "status": "reproduced",
            "detail": (
                "Day-index 0's pre-round under shift is the float -0.0009375. "
                "Python 3.11 round(value, 6) returns -0.000937. Lane 35 and this audit both use that call, "
                "so the published day matches. A hand decimal half-to-even step would produce -0.000938. "
                "That hand result is not what this interpreter returns, and it is not a Lane 35 disagreement."
            ),
            "rounded": summary["day0_delta_hit"],
            "unrounded": summary["day0_under_unrounded"],
        },
        {
            "id": "walk_forward_is_mlb_only",
            "status": "consistent",
            "detail": (
                "The 26-day lattice is the MLB called-strike DGP. Other sports are worked examples "
                "and row checks, not a second walk-forward. The report describes that MLB lattice."
            ),
        },
        {
            "id": "lattice_hit_rate_is_not_an_edge",
            "status": "reproduced",
            "detail": (
                "Both groups hit at 1.0 because every lattice u is at most 0.94 and the quote is 0.955. "
                "That common rate is the lattice. It is not an umpire edge, and it was not retuned."
            ),
        },
    ]

    reproduced = sum(1 for row in findings if row["status"] == "reproduced")
    disputed = sum(1 for row in findings if row["status"] == "disputed")
    result = {
        "schema": SCHEMA,
        "synthetic": True,
        "research_only": True,
        "place_bets": False,
        "claim": "no_real_out_of_sample_edge",
        "metric_label": "synthetic",
        "task": "CLA-589",
        "auditor": "lane39",
        "audited": "outputs/lane35",
        "lane35_modified": False,
        "summary": {
            "reproduced": reproduced,
            "disputed": disputed,
            "verdict": "reproduced" if disputed == 0 else "disputed",
            "synthetic": True,
        },
        "recomputed": {
            "synthetic": True,
            "worked_examples": examples,
            "zero_trial_shrunk_rate": zero,
            "extreme": {
                "synthetic": True,
                "k": 6700,
                "n": 10000,
                "shrunk_rate": extreme_rate,
                "rate_delta": extreme_delta,
                "run_shift": extreme_effect["run_shift"],
                "k_shift": extreme_effect["k_shift"],
                "delta_hit": extreme_effect["delta_hit"],
                "role": "shadow_diagnostic",
                "veto": False,
            },
            "plus_0_04": {
                "run_shift": plus_four["run_shift"],
                "delta_hit": plus_four["delta_hit"],
            },
            "ceilings": {spec["sport"]: spec["ceiling"] for spec in SPORT_SPECS},
            "filter_floor": FILTER_FLOOR,
            "walk_forward": summary,
            "walk_days": days,
        },
        "findings": findings,
        "disputes": disputes,
        "observations": observations,
        "integrity": fingerprints,
        "behaviors": {
            "holdout_as_of_reason": behaviors["holdout_as_of"]["reason"],
            "holdout_scored": behaviors["holdout_as_of"]["shrunk_rate"] is not None,
            "veto_on_rejected_holdout": behaviors["holdout_as_of"]["veto"],
            "mixed_trials": behaviors["mixed_trials"],
            "non_core_rejected": behaviors["non_core_rejected"],
        },
        "preregistered_oos_plan": preregistered_oos_plan(),
    }
    _CACHE = result
    return result


def write_results(path=None):
    """Write audit_results.json under outputs/lane39 only."""
    target = OUT / "audit_results.json" if path is None else Path(path)
    if target.parent.resolve() != OUT.resolve():
        raise ValueError("audit results stay under outputs/lane39")
    text = dump_json(build_audit_results())
    target.write_text(text, encoding="utf-8", newline="\n")
    return target


def main():
    path = write_results()
    summary = build_audit_results()["summary"]
    print("%s reproduced=%s disputed=%s verdict=%s" % (
        path.name, summary["reproduced"], summary["disputed"], summary["verdict"]))


if __name__ == "__main__":
    main()
