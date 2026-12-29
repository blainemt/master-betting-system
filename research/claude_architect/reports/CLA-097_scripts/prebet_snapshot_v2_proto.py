#!/usr/bin/env python3
"""CLA-097 prototype: pre-bet snapshot v2 (leg probability resolver, five gates, deadline verdict).

STATUS: NOT EXECUTED in the authoring run (the research runner refuses python3). Review before use.
Pure functions, stdlib only. No network, no database, no file writes, no order or RFQ calls.
It is a shadow-stage companion to research/preflight/prebet_audit.py and never changes its verdicts.

Design source: research/claude_architect/reports/cla-097_pre_bet_audit_pipeline_improvements_immutable_snapshots_and.md
First acceptance test: `python3 prebet_snapshot_v2_proto.py --selftest` must print "selftest ok".
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SCHEMA = "prebet_snapshot_v2"
CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
DABBLE_REQUIRED_LEGS = 16
PASS, FLAG, BLOCK, UNVERIFIED = "PASS", "FLAG", "BLOCK", "UNVERIFIED"
_RANK = {PASS: 0, UNVERIFIED: 1, FLAG: 2, BLOCK: 3}

# Thresholds. Evidence for each is in report section 4; every value is a shadow-stage default.
TH: Dict[str, float] = {
    "quote_max_age_s": 120.0,        # refetch is 4.6 s for 122 markets, so a verdict never needs an older quote
    "quote_hard_age_s": 1800.0,      # rules.json quote_max_age_min = 30
    "spread_flag": 0.03,             # hit - ask = -1.4pp at 3-4c
    "spread_block": 0.05,            # hit - ask = -4.6pp at >= 5c
    "model_over_mid_flag": 0.02,     # model over market by > 2pp: hit 8.4pp below the model number
    "model_over_mid_cap": 0.07,      # existing SHARP_DISAGREE_CAP; here it caps, it does not refuse
    "steam_flag": 0.02,              # CLA-090: mid fell >= 2c since first quote
    "steam_block": 0.05,             # CLA-090: confirmed 5c fall
    "sharp_flag": 0.02,              # CLA-090 leg thresholds against sharp consensus
    "sharp_block": 0.04,
    "injury_max_age_min": 90.0,      # existing INJURY_STALE_MIN
    "live_state_max_age_s": 90.0,    # state tape cadence is 45 s
    "min_minutes_before_tip": 8.0,   # rules.json freshness
    "verdict_deadline_ms": 2000.0,
    "max_tickets_per_leg_wave": 2.0,       # CoS-085B hard cap
    "max_tickets_per_no_leg_slate": 1.0,   # BP-87 rule 2
}

SPORT_TOKENS = (("NCAAMB", "ncaab"), ("NCAAWB", "ncaab"), ("NCAAB", "ncaab"), ("NCAAF", "ncaaf"),
                ("NBA", "nba"), ("NFL", "nfl"), ("NHL", "nhl"), ("MLB", "mlb"))
GAME_LEVEL_SUFFIXES = ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "1HSPREAD", "1HTOTAL", "1QSPREAD")


def parse_ts(v: Any) -> Optional[datetime]:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(float(v), tz=timezone.utc)
    s = str(v).strip().replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def age_s(then: Optional[datetime], now: datetime) -> Optional[float]:
    return None if then is None else (now - then).total_seconds()


def num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def split_ticker(ticker: str) -> Dict[str, Any]:
    """KXNBAREBPROT-26DEC26MEMLAC-LACAGORDON32-2 -> series, base series, event, subject, rung."""
    parts = str(ticker or "").split("-")
    series = parts[0] if parts else ""
    base = series[:-4] if series.endswith("PROT") else series
    rung = num(parts[-1]) if len(parts) >= 3 else None
    subject = parts[2] if len(parts) > 2 else None
    if len(parts) == 3 and rung is not None:
        subject = "GAME"   # game totals: KXNHLTOTAL-26DEC26VANCGY-6 (the last part is the rung, not a subject)
    sport = "unknown"
    for tok, sp in SPORT_TOKENS:
        if tok in base:
            sport = sp
            break
    stem = base
    for tok, _ in SPORT_TOKENS:
        stem = stem.replace("KX" + tok, "")
    return {"series": series, "base_series": base, "protected": series.endswith("PROT"),
            "event": parts[1] if len(parts) > 1 else None, "subject": subject,
            "rung": rung, "sport": sport, "is_player_prop": bool(stem) and stem not in GAME_LEVEL_SUFFIXES}


def twin_key(ticker: str, side: str) -> str:
    """Model rows are logged under the non-PROT ticker; a PROT leg resolves its model through the twin."""
    t = split_ticker(ticker)
    rest = str(ticker).split("-", 1)[1] if "-" in str(ticker) else ""
    return f"{t['base_series']}-{rest}:{side}"


def family_key(ticker: str, side: str) -> Tuple[str, str, str, str]:
    t = split_ticker(ticker)
    return (t["base_series"], str(t["event"]), str(t["subject"]), side)


def is_safer(side: str, rung_a: float, rung_b: float) -> bool:
    """True when rung_a is the safer rung: lower N for YES on N+, higher N for NO on N+."""
    return rung_a < rung_b if side == "yes" else rung_a > rung_b


def resolve_probability(leg: Mapping[str, Any], now: datetime,
                        model_lookup: Optional[Mapping[str, Mapping[str, Any]]] = None,
                        calibrated_segments: Sequence[str] = (),
                        live_rules_cleared: Sequence[str] = ()) -> Dict[str, Any]:
    """Build the structured probability block. p_audit is the only number a floor may read."""
    ticker, side = str(leg.get("ticker") or ""), str(leg.get("side") or "yes").lower()
    info = split_ticker(ticker)
    ask, bid = num(leg.get("side_ask", leg.get("ask"))), num(leg.get("side_bid", leg.get("bid")))
    mid = (ask + bid) / 2.0 if ask is not None and bid is not None else None
    quote_ts = parse_ts(leg.get("quote_ts") or leg.get("ts_quote"))
    tip_ts = parse_ts(leg.get("tip_ts") or leg.get("tip") or leg.get("start_utc"))
    state = leg.get("live_state") if isinstance(leg.get("live_state"), Mapping) else None
    started = (tip_ts is not None and tip_ts <= now) or (state is not None and state.get("status") == "in")
    live = bool(leg.get("live_ingame")) or started

    p_raw, p_cal = num(leg.get("model_p")), num(leg.get("p_cal", leg.get("cal_p")))
    cal_source, model_ts, twin_used = leg.get("cal_source"), parse_ts(leg.get("model_generated_ts")), False
    if p_raw is None and p_cal is None and model_lookup is not None:
        row = model_lookup.get(twin_key(ticker, side))
        if row:
            p_raw, p_cal = num(row.get("model_p")), num(row.get("cal_p"))
            cal_source, model_ts, twin_used = row.get("cal_method"), parse_ts(row.get("model_generated")), True
    p_model = p_cal if p_cal is not None else p_raw
    segment = f"{info['sport']}|{info['base_series']}|{side}"
    certified = p_cal is not None and segment in calibrated_segments and str(cal_source or "raw") != "raw"

    p_live, live_rule = num(leg.get("live_p")), leg.get("live_rule_id")
    if live:
        # A pregame model number is void once the game starts (LIVE_LEG_STATUS.md).
        p_model, certified = None, False
        if not (p_live is not None and live_rule in live_rules_cleared):
            p_live = None

    cands = [p for p in (mid, p_live if live else p_model) if p is not None]
    p_audit = min(cands) if (mid is not None and cands) else None
    if p_audit is None:
        tier, src = "U", "none"
    elif live:
        tier, src = ("L1", "min(live_p,mid)") if p_live is not None else ("L0", "live_market_mid")
    elif p_model is None:
        tier, src = "C", "market_mid"
    else:
        tier = "A" if certified else "B"
        src = "min(model_cal,mid)" if p_cal is not None else "min(model_raw,mid)"
    return {"ticker": ticker, "side": side, "sport": info["sport"], "protected": info["protected"],
            "is_player_prop": info["is_player_prop"], "live_ingame": live,
            "tip_ts": tip_ts.isoformat() if tip_ts else None, "tip_source": leg.get("tip_source"),
            "quote_ts": quote_ts.isoformat() if quote_ts else None, "quote_source": leg.get("quote_source"),
            "quote_age_s": age_s(quote_ts, now), "ask": ask, "bid": bid, "mid": mid,
            "spread": (ask - bid) if mid is not None else None,
            "p_model_raw": p_raw, "p_model_cal": p_cal, "cal_source": cal_source, "cal_certified": certified,
            "model_generated_ts": model_ts.isoformat() if model_ts else None, "model_via_twin": twin_used,
            "p_live": p_live, "live_rule_id": live_rule if p_live is not None else None,
            "live_state": dict(state) if state else None,
            "model_minus_mid": (p_model - mid) if (p_model is not None and mid is not None) else None,
            "p_audit": p_audit, "p_audit_source": src, "p_tier": tier}


def gate_leg(prob: Mapping[str, Any], leg: Mapping[str, Any], now: datetime, venue: str,
             floor: float) -> List[Dict[str, Any]]:
    """Per-leg checks for gates G1 (leg part), G2, G3, G4, G5. Returns a list of check rows."""
    out: List[Dict[str, Any]] = []

    def add(gate: str, code: str, status: str, detail: str = "", repair: Optional[str] = None) -> None:
        out.append({"gate": gate, "code": code, "status": status, "detail": detail, "repair": repair})

    # G1 standing rules (leg part)
    if prob["sport"] not in CORE_SPORTS:
        add("G1", "NON_CORE_SPORT", BLOCK, prob["sport"], "drop")
    if venue == "kalshi" and prob["side"] == "yes" and prob["is_player_prop"] and not prob["protected"]:
        add("G1", "YES_PROP_NOT_PROT", BLOCK, prob["ticker"], "swap_to_prot_twin")
    # G2 probability
    if prob["p_audit"] is None:
        add("G2", "NO_P_AUDIT", BLOCK, "no fresh two-sided quote", "requote_or_swap")
    else:
        if prob["p_audit"] + 1e-9 < floor:
            add("G2", "BELOW_FLOOR", BLOCK, f"p_audit {prob['p_audit']:.4f} < floor {floor:.2f}", "swap")
        d = prob.get("model_minus_mid")
        if d is not None and d > TH["model_over_mid_cap"]:
            add("G2", "MODEL_OVER_MARKET_CAPPED", FLAG, f"model - mid = {d:+.3f}; p_audit uses the mid")
        elif d is not None and d > TH["model_over_mid_flag"]:
            add("G2", "MODEL_OVER_MARKET", FLAG, f"model - mid = {d:+.3f}")
        if prob["p_tier"] in ("C", "L0"):
            add("G2", "NO_MODEL_MARKET_ONLY", FLAG, prob["p_audit_source"])
    # G3 sharp consensus (signed: only a sharp number below ours is a problem)
    sharp = num(leg.get("p_sharp_novig"))
    if sharp is None:
        add("G3", "SHARP_UNAVAILABLE", UNVERIFIED, "no sharp no-vig probability on the leg")
    elif prob["p_audit"] is not None:
        gap = prob["p_audit"] - sharp
        if gap > TH["sharp_block"]:
            add("G3", "SHARP_AGAINST_4PP", BLOCK, f"p_audit - sharp = {gap:+.3f}", "swap")
        elif gap > TH["sharp_flag"]:
            add("G3", "SHARP_AGAINST_2PP", FLAG, f"p_audit - sharp = {gap:+.3f}")
    # G4 injury cascade
    st = str(leg.get("injury_status") or "").strip().lower()
    if st in ("out", "inactive", "ir", "suspended", "scratched"):
        add("G4", "PLAYER_OUT", BLOCK, st, "swap")
    elif st in ("questionable", "doubtful", "day-to-day", "gtd"):
        add("G4", "PLAYER_UNRESOLVED", FLAG, st)
    inj_ts, mdl_ts = parse_ts(leg.get("injury_report_ts")), parse_ts(prob.get("model_generated_ts"))
    a = age_s(inj_ts, now)
    if a is None:
        add("G4", "INJURY_TS_MISSING", UNVERIFIED)
    elif a > TH["injury_max_age_min"] * 60.0:
        add("G4", "INJURY_REPORT_STALE", FLAG, f"{a / 60.0:.0f} min old")
    if leg.get("team_status_changed_since_model") and inj_ts and mdl_ts and inj_ts > mdl_ts:
        add("G4", "MODEL_PREDATES_TEAM_NEWS", FLAG, "team status changed after the model was generated",
            "rerun_model_or_use_mid")
    # G5 microstructure
    qa = prob.get("quote_age_s")
    if qa is None or str(prob.get("quote_source") or "") in ("file_mtime", "pool_file_ts"):
        add("G5", "QUOTE_TS_MISSING", UNVERIFIED, "no leg-level quote timestamp", "requote")
    elif qa > TH["quote_hard_age_s"]:
        add("G5", "QUOTE_STALE_HARD", BLOCK, f"{qa:.0f} s", "requote")
    elif qa > TH["quote_max_age_s"]:
        add("G5", "QUOTE_STALE", FLAG, f"{qa:.0f} s", "requote")
    sp = prob.get("spread")
    if sp is not None and sp >= TH["spread_block"] - 1e-9:
        add("G5", "SPREAD_GE_5C", BLOCK, f"{sp:.2f}", "swap")
    elif sp is not None and sp >= TH["spread_flag"] - 1e-9:
        add("G5", "SPREAD_GE_3C", FLAG, f"{sp:.2f}")
    ref = num(leg.get("mid_at_selection"))
    if ref is not None and prob.get("mid") is not None:
        mv = prob["mid"] - ref
        if mv <= -TH["steam_block"] and leg.get("steam_confirmed"):
            add("G5", "STEAM_AGAINST_5C", BLOCK, f"mid moved {mv:+.3f} since selection", "swap")
        elif mv <= -TH["steam_flag"]:
            add("G5", "STEAM_AGAINST_2C", FLAG, f"mid moved {mv:+.3f} since selection")
    tip = parse_ts(prob.get("tip_ts"))
    if tip is None:
        add("G5", "TIP_TS_MISSING", UNVERIFIED, "no start time", "resolve_tip")
    elif not prob["live_ingame"] and (tip - now).total_seconds() < TH["min_minutes_before_tip"] * 60.0:
        add("G5", "TIP_IMMINENT", FLAG, "inside the pre-tip buffer")
    if prob["live_ingame"]:
        ls = prob.get("live_state") or {}
        sa = age_s(parse_ts(ls.get("state_ts")), now)
        if sa is None or sa > TH["live_state_max_age_s"]:
            add("G5", "LIVE_STATE_STALE", BLOCK, "no game state inside 90 s", "requote_state")
    return out


def gate_ticket(ticket: Mapping[str, Any], probs: Sequence[Mapping[str, Any]], venue: str,
                wave_leg_tickets: Optional[Mapping[str, int]] = None,
                wave_family_rungs: Optional[Mapping[Tuple[str, str, str, str], Mapping[float, int]]] = None
                ) -> List[Dict[str, Any]]:
    """Ticket-level standing rules: Protected Picks, Dabble 16, exposure caps, safer-rung cap."""
    out: List[Dict[str, Any]] = []
    n = len(probs)
    if venue == "dabble" and n != DABBLE_REQUIRED_LEGS:
        out.append({"gate": "G1", "code": "DABBLE_NOT_16", "status": BLOCK, "detail": f"{n} legs",
                    "repair": "replace_to_16_never_drop"})
    if venue == "kalshi" and ticket.get("protected_picks_enabled") is not True:
        out.append({"gate": "G1", "code": "PROTECTED_PICKS_OFF", "status": BLOCK,
                    "detail": "ticket does not record protected_picks_enabled = true", "repair": "enable"})
    stake = num(ticket.get("stake_usd"))
    cap = num(ticket.get("max_stake_usd"))
    if stake is None:
        out.append({"gate": "G1", "code": "STAKE_USD_MISSING", "status": UNVERIFIED, "detail": "", "repair": None})
    elif cap is not None and stake > cap + 1e-9:
        out.append({"gate": "G1", "code": "STAKE_OVER_CAP", "status": BLOCK,
                    "detail": f"${stake:.2f} > ${cap:.2f}", "repair": "reduce_stake"})
    for i, p in enumerate(probs):
        key = f"{p['ticker']}|{p['side']}"
        used = int((wave_leg_tickets or {}).get(key, 0))
        limit = TH["max_tickets_per_no_leg_slate"] if p["side"] == "no" else TH["max_tickets_per_leg_wave"]
        if used >= limit:
            out.append({"gate": "G1", "code": "LEG_AT_EXPOSURE_CAP", "status": BLOCK, "leg_index": i,
                        "detail": f"already on {used} tickets (cap {limit:.0f})",
                        "repair": "switch_player"})
        rung = split_ticker(p["ticker"])["rung"]
        fam = (wave_family_rungs or {}).get(family_key(p["ticker"], p["side"]), {})
        if rung is not None:
            for other, cnt in fam.items():
                if cnt >= limit and is_safer(p["side"], float(other), rung):
                    out.append({"gate": "G1", "code": "SAFER_RUNG_AT_CAP_TIGHTER_RUNG_USED", "status": BLOCK,
                                "leg_index": i, "detail": f"safer rung {other:g} is at its cap; this is rung {rung:g}",
                                "repair": "switch_player"})
                    break
    return out


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def audit(ticket: Mapping[str, Any], *, venue: str = "kalshi", now: Optional[datetime] = None,
          floor: float = 0.80, deadline_ms: Optional[float] = None, **ctx: Any) -> Dict[str, Any]:
    """Return a verdict inside the deadline. Checks not finished by then are recorded UNVERIFIED/DEADLINE."""
    t0 = time.monotonic()
    budget = TH["verdict_deadline_ms"] if deadline_ms is None else float(deadline_ms)
    now = now or datetime.now(timezone.utc)
    legs = list(ticket.get("legs") or [])
    probs, rows, timed_out = [], [], 0
    for i, leg in enumerate(legs):
        prob = resolve_probability(leg, now, ctx.get("model_lookup"), ctx.get("calibrated_segments", ()),
                                   ctx.get("live_rules_cleared", ()))
        probs.append(prob)
        if (time.monotonic() - t0) * 1000.0 > budget:
            timed_out += 1
            checks = [{"gate": "ALL", "code": "DEADLINE", "status": UNVERIFIED, "detail": "", "repair": None}]
        else:
            checks = gate_leg(prob, leg, now, venue, floor)
        worst = max([c["status"] for c in checks] or [PASS], key=lambda s: _RANK[s])
        repairs = [c["repair"] for c in checks if c["status"] == BLOCK and c.get("repair")]
        rows.append({"leg_index": i, "prob": prob, "checks": checks, "status": worst,
                     "action": "KEEP" if worst != BLOCK else (repairs[0] if repairs else "swap")})
    tchecks = gate_ticket(ticket, probs, venue, ctx.get("wave_leg_tickets"), ctx.get("wave_family_rungs"))
    hard = [c for c in tchecks if c["status"] == BLOCK] + \
           [c for r in rows for c in r["checks"] if c["status"] == BLOCK and c["gate"] == "G1"]
    soft = [r for r in rows if r["status"] == BLOCK]
    if hard:
        verdict = "REPAIR_STANDING_RULE"      # the only class the placer refuses on today
    elif soft:
        verdict = "PLACE_AFTER_SWAPS"         # advisory in shadow and warn modes
    elif any(r["status"] in (FLAG, UNVERIFIED) for r in rows) or tchecks:
        verdict = "PLACE_WITH_FLAGS"
    else:
        verdict = "PLACE"
    ps = [p["p_audit"] for p in probs if p["p_audit"] is not None]
    joint = None
    if len(ps) == len(probs) and ps:
        joint = 1.0
        for p in ps:
            joint *= p
    snap = {"schema": SCHEMA, "immutable": True, "venue": venue, "ticket_id": ticket.get("ticket_id"),
            "audited_at_utc": now.isoformat(), "floor": floor, "verdict": verdict,
            "stake_usd": num(ticket.get("stake_usd")), "protected_picks_enabled": ticket.get("protected_picks_enabled"),
            "n_legs": len(legs), "joint_p_audit_independent": joint, "ticket_checks": tchecks, "legs": rows,
            "deadline_ms": budget, "legs_timed_out": timed_out, "thresholds": TH}
    snap["content_sha256"] = hashlib.sha256(canonical(snap).encode("utf-8")).hexdigest()
    snap["elapsed_ms"] = round((time.monotonic() - t0) * 1000.0, 2)   # outside the hash, like elapsed_s in v1
    return snap


def _selftest() -> None:
    now = datetime(2026, 12, 27, 2, 8, 55, tzinfo=timezone.utc)   # 6:08:55 PM PT Dec 26
    lookup = {"KXNBAREB-26DEC26MEMLAC-LACAGORDON32-2:yes": {"model_p": 0.955, "cal_p": 0.95,
              "cal_method": "nba_rel:reb", "model_generated": "2026-12-27T00:50:00+00:00"}}
    base = {"side": "yes", "side_ask": 0.97, "side_bid": 0.95, "quote_ts": "2026-12-27T02:08:30+00:00",
            "quote_source": "leg", "injury_report_ts": "2026-12-27T01:30:00+00:00"}
    pre = dict(base, ticker="KXNBAREBPROT-26DEC26MEMLAC-LACAGORDON32-2", tip_ts="2026-12-27T03:30:00+00:00")
    p = resolve_probability(pre, now, lookup)
    assert p["model_via_twin"] and p["p_tier"] == "B" and abs(p["p_audit"] - 0.95) < 1e-9, p
    live = dict(base, ticker="KXNBAPTSPROT-26DEC26DETCHI-CHIXX1-10", tip_ts="2026-12-27T01:00:00+00:00",
                model_p=0.80, live_state={"status": "in", "state_ts": "2026-12-27T02:08:20+00:00"})
    q = resolve_probability(live, now, lookup)
    assert q["live_ingame"] and q["p_tier"] == "L0" and q["p_model_raw"] == 0.80 and abs(q["p_audit"] - 0.96) < 1e-9, q
    bare = dict(base, ticker="KXNBAREB-26DEC26MEMLAC-LACAGORDON32-2", tip_ts="2026-12-27T03:30:00+00:00")
    codes = [c["code"] for c in gate_leg(resolve_probability(bare, now, lookup), bare, now, "kalshi", 0.80)]
    assert "YES_PROP_NOT_PROT" in codes, codes
    wide = dict(pre, side_bid=0.90)
    codes = [c["code"] for c in gate_leg(resolve_probability(wide, now, lookup), wide, now, "kalshi", 0.80)]
    assert "SPREAD_GE_5C" in codes, codes
    fam = {family_key(pre["ticker"], "yes"): {1.0: 2}}
    t = {"ticket_id": "T", "stake_usd": 1.0, "max_stake_usd": 1.0, "protected_picks_enabled": True, "legs": [pre]}
    s = audit(t, now=now, model_lookup=lookup, wave_family_rungs=fam)
    assert s["verdict"] == "REPAIR_STANDING_RULE" and s["ticket_checks"][0]["repair"] == "switch_player", s
    s2 = audit(dict(t, legs=[pre] * 15), venue="dabble", now=now, model_lookup=lookup)
    assert any(c["code"] == "DABBLE_NOT_16" for c in s2["ticket_checks"]), s2["ticket_checks"]
    assert is_safer("yes", 2, 4) and is_safer("no", 16, 12) and not is_safer("no", 10, 12)
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        print(__doc__)
