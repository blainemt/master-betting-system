"""cla663_bum_live_gate.py - shadow-only BUM x live/sharp tagger for MLB strikeout legs (CLA-663).

NEVER EXECUTED in the authoring runner (python3 needed approval). It ports the jq stage that wrote
shadow_cla663_2026_replay.jsonl (README.md, "Stage S") and adds the 2027 live fields
(assignment clock, Odds API 5M book block, re-quote gate). BUM weight is frozen at 0: the tagger
can never veto, boost, re-rung, pick a Dabble side or change a stake.

Inputs are plain dicts / dataclasses so the module has no dependency on production code.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

SCHEMA = "cla663.mlb_bum_live.leg.v1"

# Prior table constants (CLA-289 prior_ump_f3.jsonl, 91 qualified umpires, 2023-2025 pooled).
BUM_MEAN = 0.38545
BUM_SD = 11.7413
# Tercile cuts taken from the same table (low <= -4.486, high >= 4.778). Do not refit.
BUM_LOW_MAX = -4.4863
BUM_HIGH_MIN = 4.7783

MAX_QUOTE_AGE_S = 15 * 60       # leg-level re-quote gate (existing rule, restated)
MAX_BOOK_AGE_S = 10 * 60        # two Odds API 5-minute cycles
MAX_WIDTH = 0.05                # mid is null above 5c width
FLAT_PP = 1.0                   # steam_dir flat band, percentage points


@dataclass
class Assign:
    game_pk: int
    hp_id: Optional[int]
    hp_name: Optional[str]
    src: str                         # "statsapi_live" | "final_backfill"
    first_seen_utc: Optional[datetime]


@dataclass
class UmpPrior:
    hp_id: int
    bum100_shrunk: Optional[float]
    qualified: bool
    through: str                     # "YYYY-MM-DD", last date used to build the prior


@dataclass
class Quote:
    bid: Optional[float]
    ask: Optional[float]
    ts: Optional[datetime]

    def mid(self) -> Optional[float]:
        if self.bid is None or self.ask is None:
            return None
        if self.ask - self.bid > MAX_WIDTH + 1e-9:
            return None
        return (self.bid + self.ask) / 2

    def width(self) -> Optional[float]:
        if self.bid is None or self.ask is None:
            return None
        return round(self.ask - self.bid, 4)


def r4(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(x, 4)


def leg_class(mid_yes: Optional[float]) -> str:
    if mid_yes is None:
        return "NO_QUOTE"
    if mid_yes >= 0.85:
        return "YES_FLOOR_85"
    if mid_yes <= 0.15:
        return "NO_CEILING_85"
    if 0.25 <= mid_yes <= 0.75:
        return "MID_BAND"
    return "SHOULDER"


def bum_tercile(b: Optional[float]) -> Optional[str]:
    if b is None:
        return None
    if b <= BUM_LOW_MAX:
        return "low"
    if b >= BUM_HIGH_MIN:
        return "high"
    return "mid"


def ump_block(a: Optional[Assign], pr: Optional[UmpPrior], slate_date: str,
              build_utc: Optional[datetime], first_pitch_utc: Optional[datetime]) -> dict:
    """Status and flags. A missing clock BLOCKS (reverses the CLA-260 jq null-sorts-first trap)."""
    flags: list[str] = []
    if build_utc is None:
        flags.append("NO_CLOCK")
    if first_pitch_utc is not None and build_utc is not None and build_utc >= first_pitch_utc:
        flags.append("BUILT_AFTER_FIRST_PITCH")
    if a is None or a.hp_id is None:
        return {"ump_hp_id": None, "ump_name": None, "ump_status": "UNASSIGNED",
                "bum100_shrunk": None, "bum_z": None, "bum_tercile": None, "pitcher_lean_z": None,
                "ump_flags": flags + ["UNASSIGNED"], "ump_usable_prebet": False}
    if a.src == "final_backfill":
        flags.append("BACKFILL_ONLY")
    if a.first_seen_utc is None:
        flags.append("ASSIGNMENT_TIME_UNKNOWN")
    elif build_utc is not None and not (a.first_seen_utc < build_utc):
        flags.append("ASSIGNMENT_AFTER_BUILD")
    status, b = "RATED", None
    if pr is None or pr.bum100_shrunk is None or not pr.qualified:
        status = "UNQUALIFIED"
        flags.append("UNQUALIFIED")
    else:
        b = pr.bum100_shrunk
        if not (pr.through < slate_date):
            flags.append("LOOKAHEAD")
    z = None if b is None else (b - BUM_MEAN) / BUM_SD
    return {"ump_hp_id": a.hp_id, "ump_name": a.hp_name, "ump_status": status,
            "bum100_shrunk": r4(b), "bum_z": r4(z), "bum_tercile": bum_tercile(b),
            "pitcher_lean_z": None if z is None else r4(-z),
            "ump_flags": flags, "ump_usable_prebet": status == "RATED" and not flags}


def steam_pp(q_now: Quote, q_ref: Quote) -> Optional[float]:
    m1, m0 = q_now.mid(), q_ref.mid()
    return None if m1 is None or m0 is None else round(100 * (m1 - m0), 4)


def build_row(leg: dict, a: Optional[Assign], pr: Optional[UmpPrior], q6h: Quote, q60: Quote,
              qpre: Quote, build_utc: Optional[datetime], first_pitch_utc: Optional[datetime],
              book: Optional[dict] = None, outcome_yes: Optional[int] = None) -> dict:
    """One shadow row per candidate MLB strikeout YES rung per build. `leg` needs slate_date,
    game_pk, pitcher_id, rung, ticker. `book` (Odds API 5M, pitcher_strikeouts) is optional:
    {"line", "p_over_novig", "steam_pp", "age_s"}."""
    u = ump_block(a, pr, leg["slate_date"], build_utc, first_pitch_utc)
    mid_pre = qpre.mid()
    s6 = steam_pp(qpre, q6h)
    a60 = None if (q60.ask is None or qpre.ask is None) else round(100 * (qpre.ask - q60.ask), 4)
    age = None if (qpre.ts is None or build_utc is None) else int((build_utc - qpre.ts).total_seconds())
    mins = None if (first_pitch_utc is None or qpre.ts is None) else round((first_pitch_utc - qpre.ts).total_seconds() / 60, 1)
    row = {
        "schema_version": SCHEMA,
        "build_utc": None if build_utc is None else build_utc.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "slate_date": leg["slate_date"], "game_pk": leg["game_pk"], "pitcher_id": leg["pitcher_id"],
        "rung": leg["rung"], "ticker": leg.get("ticker"),
        "leg_class": leg_class(mid_pre),
        "prot_required_if_yes": True,
        **u,
        "assign_src": None if a is None else a.src,
        "assign_first_seen_utc": None if (a is None or a.first_seen_utc is None) else a.first_seen_utc.isoformat(),
        "mid_6h": r4(q6h.mid()), "mid_pre": r4(mid_pre), "width_pre": qpre.width(),
        "quote_age_s": age, "quote_min_before_start": mins,
        "steam_6h_pp": s6,
        "steam_dir": None if s6 is None else ("up" if s6 >= FLAT_PP else "down" if s6 <= -FLAT_PP else "flat"),
        "ask_move_60m_pre_pp": a60,
        "book_k_line": None, "book_over_p_novig": None, "book_steam_pp": None, "book_snapshot_age_s": None,
        "requote_required": age is None or age > MAX_QUOTE_AGE_S or mid_pre is None,
        "bum_weight": 0, "p_leg_yes": r4(mid_pre), "action": "NONE", "audit_status": "INFO",
        "outcome_yes": outcome_yes, "graded_utc": None,
    }
    if book and book.get("age_s") is not None and book["age_s"] <= MAX_BOOK_AGE_S:
        row.update(book_k_line=book.get("line"), book_over_p_novig=book.get("p_over_novig"),
                   book_steam_pp=book.get("steam_pp"), book_snapshot_age_s=book["age_s"])
    return row


def audit_line(r: dict) -> str:
    return (f"BUM INFO | {r['ump_name']} bum={r['bum100_shrunk']} z={r['bum_z']} ter={r['bum_tercile']} "
            f"| steam6h={r['steam_6h_pp']} 60m_ask={r['ask_move_60m_pre_pp']} | {r['leg_class']} "
            f"| status={r['ump_status']} usable={r['ump_usable_prebet']} | weight 0")


def replay_row_from_l663(x: dict) -> dict:
    """Mirror of the jq Stage S over CLA-663_scripts/l663.jsonl (backfilled assignments)."""
    status = {"NA": "UNASSIGNED", "UQ": "UNQUALIFIED"}.get(x["ter"], "RATED")
    s6 = None if x.get("m6") is None else round((x["mp"] - x["m6"]) * 100, 4)
    return {
        "schema_version": SCHEMA, "slate_date": x["d"], "game_pk": x["gp"], "pitcher_id": x["pid"],
        "rung": x["r"], "leg_class": leg_class(x["mp"]), "ump_hp_id": x["hp"], "ump_status": status,
        "bum100_shrunk": r4(x.get("bum")), "bum_z": x.get("bz"),
        "bum_tercile": x["ter"] if status == "RATED" else None,
        "pitcher_lean_z": None if x.get("bz") is None else r4(-x["bz"]), "csae_z": x.get("z"),
        "ump_flags": ["BACKFILL_ONLY", "ASSIGNMENT_TIME_UNKNOWN"] + ([] if status == "RATED" else [status]),
        "ump_usable_prebet": False,
        "mid_6h": r4(x.get("m6")), "mid_pre": r4(x["mp"]), "width_pre": r4(x["wp"]),
        "quote_min_before_start": x.get("mins"), "steam_6h_pp": s6,
        "steam_dir": None if s6 is None else ("up" if s6 >= 1 else "down" if s6 <= -1 else "flat"),
        "ask_move_60m_pre_pp": None if x.get("a60") is None else round((x["ap"] - x["a60"]) * 100, 4),
        "tight_ok": x.get("m6") is not None and x["wp"] <= 0.05 and x.get("w6") is not None and x["w6"] <= 0.05,
        "book_k_line": None, "book_over_p_novig": None, "book_steam_pp": None, "book_snapshot_age_s": None,
        "bum_weight": 0, "p_leg_yes": r4(x["mp"]), "action": "NONE", "audit_status": "INFO",
        "outcome_yes": x["y"],
    }


if __name__ == "__main__":  # minimal self-checks (unexecuted)
    t0 = datetime(2027, 4, 2, 20, 0, tzinfo=timezone.utc)
    fp = datetime(2027, 4, 2, 23, 5, tzinfo=timezone.utc)
    pr = UmpPrior(1, -20.0, True, "2026-12-31")
    a_ok = Assign(1, 1, "X", "statsapi_live", datetime(2027, 4, 2, 15, 0, tzinfo=timezone.utc))
    a_bf = Assign(1, 1, "X", "final_backfill", None)
    q = Quote(0.88, 0.91, datetime(2027, 4, 2, 19, 55, tzinfo=timezone.utc))
    leg = {"slate_date": "2027-04-02", "game_pk": 1, "pitcher_id": 2, "rung": 3}
    r = build_row(leg, a_ok, pr, Quote(0.86, 0.89, None), Quote(None, 0.9, None), q, t0, fp)
    assert r["ump_usable_prebet"] and r["bum_tercile"] == "low" and r["action"] == "NONE" and r["bum_weight"] == 0
    assert r["leg_class"] == "YES_FLOOR_85" and r["steam_6h_pp"] == 2.0 and r["steam_dir"] == "up"
    assert not build_row(leg, a_bf, pr, q, q, q, t0, fp)["ump_usable_prebet"]
    assert not build_row(leg, a_ok, pr, q, q, q, None, fp)["ump_usable_prebet"]          # no clock blocks
    assert not build_row(leg, a_ok, UmpPrior(1, 5.0, True, "2027-04-02"), q, q, q, t0, fp)["ump_usable_prebet"]
    assert build_row(leg, a_ok, pr, q, q, Quote(0.80, 0.86, q.ts), t0, fp)["mid_pre"] is None  # 6c width
    late = Assign(1, 1, "X", "statsapi_live", datetime(2027, 4, 2, 20, 30, tzinfo=timezone.utc))
    assert "ASSIGNMENT_AFTER_BUILD" in build_row(leg, late, pr, q, q, q, t0, fp)["ump_flags"]
    print("ok")
