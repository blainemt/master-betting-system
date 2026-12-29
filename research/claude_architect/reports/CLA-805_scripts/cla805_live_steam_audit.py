#!/usr/bin/env python3
"""CLA-805 shadow prototype: live steam / model-gap audit layer (schema cla805.live_steam_audit.v1).

Research-only. Reads prewarm pool snapshots (JSON) and, optionally, forward-tracker quote rows
(JSONL, no results). Writes shadow rows that the parlay builder, the Dabble 16-leg builder and
the pre-bet audit can read. It never places orders, never sends RFQs, never opens SQLite and
never changes a leg probability above the current Kalshi mid.

What changed versus CLA-769 (cla769.steam_model_gate.v1):
  * S769-1 (steam against <= -2c AND best_p - mid >= +5c) is demoted from veto candidate to an
    AUDIT flag. On the unselected tracker universe (CLA-805 U1/U2) the cell is calibrated:
    core NBA+NHL 158 legs -0.9 pp (z -0.27); all sports 384 legs -3.4 pp (z -1.32).
  * S769-R (rank on min(model_p, mid)) is retired. On the universe top-50 per date it costs
    0.67 hits per date against the current blend (t -3.37, 18 dates); min() is also worse
    than the mid on Brier (0.1270 vs 0.1247). Ranking recommendation: the tight mid.
  * Steam source fix (CLA-769 D4): screen quote = the earliest pool snapshot at least
    SCREEN_MIN_LAG_MIN before the current build (covers team markets), falling back to the
    standard-series twin quote in the forward tracker for *PROT legs (PROT mid = standard mid,
    CLA-303; today 0.5c mean absolute difference, 99/100 flag agreement).
  * p_use is always the submit mid. No boost from steam, news, sharp or model.

Standing rules mirrored (not decided here): Protected Picks on every Kalshi parlay, *PROT on
every YES prop, *PROT YES needs submit mid >= 0.955, no NCAAB, no player NO, Dabble exactly
16 legs, switch player rather than tighter rung when the safer rung is capped. Stakes in dollars.

NOT EXECUTED in the CLA-805 runner (python3 refused); the core logic was replayed in inline jq
on the same fixtures (see README.md, "jq replay").
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SCHEMA = "cla805.live_steam_audit.v1"

# ----------------------------------------------------------------- frozen thresholds
VALID_MIN_BID = 0.30          # valid book: bid >= 0.30
VALID_MAX_WIDTH_C = 8         # valid book: ask - bid <= 8c
STEAM_AGAINST_C = -2          # steam against: mid_now - mid_screen <= -2c
STEAM_WITH_C = 2
MODEL_GAP_C = 5               # best_p - mid >= +5c
SCREEN_MIN_LAG_MIN = 60       # screen snapshot must be >= 60 min older than the current build
SCREEN_MAX_LAG_MIN = 180      # and no more than 180 min older (else NOT_EVALUATED)
PROT_SUBMIT_MID_FLOOR = 0.955 # in force (CLA-727 K2 / F2)
SHARP_GAME_MAX_AGE_MIN = 20.0
SHARP_PROP_MAX_AGE_MIN = 60.0
DABBLE_SLIP_LEGS = 16


def _c(x: float) -> int:
    """Round a probability difference to integer cents without the float trap (CLA-718)."""
    return int(math.floor(x * 100.0 + 0.5)) if x >= 0 else -int(math.floor(-x * 100.0 + 0.5))


def valid_mid(bid: Optional[float], ask: Optional[float]) -> Optional[float]:
    if bid is None or ask is None or bid < VALID_MIN_BID:
        return None
    if _c(ask - bid) > VALID_MAX_WIDTH_C:
        return None
    return (bid + ask) / 2.0


def leg_key(leg: Mapping[str, Any]) -> str:
    return "%s:%s" % (leg["ticker"], leg.get("side", "yes"))


def twin_key(leg: Mapping[str, Any]) -> Optional[str]:
    """Standard-series twin of a *PROT ticker: KXNBAREBPROT-... -> KXNBAREB-..."""
    t = leg["ticker"]
    head, sep, rest = t.partition("-")
    if not sep or not head.endswith("PROT"):
        return None
    return "%s-%s:%s" % (head[: -len("PROT")], rest, leg.get("side", "yes"))


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def pick_screen_snapshot(snapshots: Sequence[Mapping[str, Any]], now_gen: str) -> Optional[Mapping[str, Any]]:
    """Latest snapshot with lag in [SCREEN_MIN_LAG_MIN, SCREEN_MAX_LAG_MIN] before now_gen."""
    now = _parse(now_gen)
    best = None
    for s in snapshots:
        lag = (now - _parse(s["generated_pt"])).total_seconds() / 60.0
        if SCREEN_MIN_LAG_MIN <= lag <= SCREEN_MAX_LAG_MIN:
            if best is None or s["generated_pt"] > best["generated_pt"]:
                best = s
    return best


def twin_steam_c(quotes: Sequence[Mapping[str, Any]], screen_ts: str, now_ts: str) -> Optional[int]:
    """quotes: tracker rows {t, a, b} for one twin leg, local wall-clock ISO strings."""
    q = sorted(quotes, key=lambda r: r["t"])
    q0 = [r for r in q if r["t"] <= screen_ts]
    q1 = [r for r in q if r["t"] <= now_ts]
    if not q0 or not q1:
        return None
    m0, m1 = valid_mid(q0[-1]["b"], q0[-1]["a"]), valid_mid(q1[-1]["b"], q1[-1]["a"])
    if m0 is None or m1 is None:
        return None
    return _c(m1 - m0)


@dataclass
class ShadowRow:
    schema: str
    leg: str
    sport: str
    leg_type: str
    protected: bool
    phase: str
    bid: Optional[float]
    ask: Optional[float]
    mid: Optional[float]
    width_c: Optional[int]
    best_p: Optional[float]
    prob_source: Optional[str]
    gap_c: Optional[int]
    steam_c: Optional[int]
    steam_source: str                 # POOL_SNAPSHOT | PROT_TWIN_TRACKER | NOT_EVALUATED
    screen_gen: Optional[str]
    sharp_age_min: Optional[float]
    rank_p_current: Optional[float]   # production 0.5*best_p + 0.5*ask (read from the pool)
    rank_p_mid: Optional[float]       # CLA-805 recommendation: the tight mid
    p_use: Optional[float]            # always the submit mid
    flags: List[str] = field(default_factory=list)
    audit: Dict[str, bool] = field(default_factory=dict)
    action_live_rules: str = "PASS"
    action_shadow: str = "PASS"
    promotion_status: str = "SHADOW_ONLY"
    y: Optional[int] = None           # filled only by the post-mortem pass


def strict_mirror(leg: Mapping[str, Any], mid: Optional[float]) -> List[str]:
    """Mirror of standing rules the placer already enforces (BLOCK/SWAP reasons)."""
    out = []
    sport = str(leg.get("sport", "")).upper()
    lt = str(leg.get("leg_type", ""))
    side = leg.get("side", "yes")
    is_prop = leg.get("player") is not None or lt.startswith("prot_") or lt.startswith("player_")
    if sport in ("NCAAB", "CBB"):
        out.append("G7_NCAAB")
    if sport not in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
        out.append("G7_NON_CORE_SPORT")
    if is_prop and side == "yes" and not leg.get("protected"):
        out.append("G7_UNPROTECTED_YES_PROP")
    if is_prop and side == "no":
        out.append("G7_PLAYER_NO")
    if is_prop and side == "yes" and leg.get("protected") and mid is not None and mid < PROT_SUBMIT_MID_FLOOR:
        out.append("F2_PROT_UNDER_955")
    return out


def evaluate_leg(leg: Mapping[str, Any], screen: Optional[Mapping[str, Any]] = None,
                 twin_quotes: Optional[Sequence[Mapping[str, Any]]] = None,
                 screen_ts: Optional[str] = None, now_ts: Optional[str] = None) -> ShadowRow:
    bid, ask = leg.get("side_bid"), leg.get("side_ask")
    mid = valid_mid(bid, ask)
    width = _c(ask - bid) if (bid is not None and ask is not None) else None
    best_p = leg.get("best_p")
    gap = _c(best_p - mid) if (best_p is not None and mid is not None) else None

    steam, src = None, "NOT_EVALUATED"
    if screen is not None and mid is not None:
        sm = valid_mid(screen.get("side_bid"), screen.get("side_ask"))
        if sm is not None:
            steam, src = _c(mid - sm), "POOL_SNAPSHOT"
    if steam is None and twin_quotes and screen_ts and now_ts:
        ts = twin_steam_c(twin_quotes, screen_ts, now_ts)
        if ts is not None:
            steam, src = ts, "PROT_TWIN_TRACKER"

    phase = leg.get("phase", "unknown")
    flags = strict_mirror(leg, mid)
    if mid is None:
        flags.append("INVALID_BOOK")
    if phase != "pregame":
        flags.append("PHASE_NOT_PREGAME")
    if src == "NOT_EVALUATED":
        flags.append("STEAM_NOT_EVALUATED")
    if steam is not None and steam <= STEAM_AGAINST_C and phase == "pregame":
        flags.append("STEAM_AGAINST")
    sa = leg.get("sharp_age_min")
    if sa is not None:
        lim = SHARP_PROP_MAX_AGE_MIN if leg.get("player") else SHARP_GAME_MAX_AGE_MIN
        if sa > lim:
            flags.append("SHARP_STALE")
    if gap is not None and gap >= MODEL_GAP_C:
        flags.append("BEST_P_ABOVE_MID_5C")

    audit = {
        "S769_1_steam_against_model_above": bool(steam is not None and steam <= STEAM_AGAINST_C
                                                 and gap is not None and gap >= MODEL_GAP_C
                                                 and phase == "pregame"),
        "S769_2_steam_against_model_near": bool(steam is not None and steam <= STEAM_AGAINST_C
                                                and gap is not None and abs(gap) < MODEL_GAP_C
                                                and phase == "pregame"),
    }

    # live-rules mirror: the order the placer applies today
    if any(f in flags for f in ("G7_NCAAB", "G7_NON_CORE_SPORT", "G7_UNPROTECTED_YES_PROP", "G7_PLAYER_NO")):
        act = "BLOCK"
    elif "PHASE_NOT_PREGAME" in flags:
        act = "BLOCK"                      # live (LTT block, CLA-763) or unknown phase: fail closed
    elif "INVALID_BOOK" in flags:
        act = "REQUOTE"
    elif "F2_PROT_UNDER_955" in flags:
        act = "SWAP"                       # different player, same or safer rung
    else:
        act = "PASS"
    # shadow layer: steam against is a REQUOTE trigger, never a veto; S769-1 is audit only
    shadow = act
    if act == "PASS" and "STEAM_AGAINST" in flags:
        shadow = "REQUOTE"
    elif act == "PASS" and "SHARP_STALE" in flags:
        shadow = "WARN"

    return ShadowRow(
        schema=SCHEMA, leg=leg_key(leg), sport=str(leg.get("sport")), leg_type=str(leg.get("leg_type")),
        protected=bool(leg.get("protected")), phase=phase, bid=bid, ask=ask, mid=mid, width_c=width,
        best_p=best_p, prob_source=leg.get("prob_source"), gap_c=gap, steam_c=steam, steam_source=src,
        screen_gen=(screen or {}).get("_gen"), sharp_age_min=sa, rank_p_current=leg.get("rank_p"),
        rank_p_mid=mid, p_use=mid, flags=flags, audit=audit, action_live_rules=act, action_shadow=shadow,
    )


def evaluate_pool(current: Mapping[str, Any], snapshots: Sequence[Mapping[str, Any]],
                  tracker_rows: Iterable[Mapping[str, Any]] = ()) -> List[Dict[str, Any]]:
    scr = pick_screen_snapshot(snapshots, current["generated_pt"])
    smap: Dict[str, Dict[str, Any]] = {}
    if scr is not None:
        for l in scr.get("legs", []):
            smap[leg_key(l)] = dict(l, _gen=scr["generated_pt"])
    tq: Dict[str, List[Mapping[str, Any]]] = {}
    for r in tracker_rows:
        tq.setdefault(r["l"], []).append(r)
    now_ts = current["generated_pt"][:19]
    screen_ts = (scr["generated_pt"][:19] if scr is not None
                 else (_parse(current["generated_pt"]) - timedelta(minutes=90)).isoformat()[:19])
    rows = []
    for l in current.get("legs", []):
        tk = twin_key(l)
        rows.append(asdict(evaluate_leg(l, smap.get(leg_key(l)), tq.get(tk) if tk else None,
                                        screen_ts, now_ts)))
    return rows


def dabble_order(rows: Sequence[Mapping[str, Any]]) -> List[Mapping[str, Any]]:
    """Dabble candidate order: legal pregame legs by p_use (= mid), one leg per player, exactly 16.
    No sport tie-break (S735-3 retired); 95-96.5c NBA rebounds NO stays a watch item only."""
    ok = [r for r in rows if r["action_live_rules"] == "PASS" and r["p_use"] is not None]
    ok.sort(key=lambda r: (-r["p_use"], r["leg"]))
    seen, out = set(), []
    for r in ok:
        # entity = player/team code with trailing rung digits stripped (one leg per player/team)
        parts = r["leg"].split(":")[0].split("-")
        ent = (parts[1] + "|" + re.sub(r"[0-9]+$", "", parts[2])) if len(parts) >= 3 else r["leg"]
        if ent in seen:
            continue
        seen.add(ent)
        out.append(r)
        if len(out) == DABBLE_SLIP_LEGS:
            break
    return out if len(out) == DABBLE_SLIP_LEGS else []   # never a short slip


# ----------------------------------------------------------------- post-mortem
def cell_stats(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """n, games, hit, mid, gap (pp), game-clustered z of sum(y - mid)."""
    rows = [r for r in rows if r.get("y") is not None and r.get("mid") is not None]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    s = sum(r["y"] - r["mid"] for r in rows)
    by_g: Dict[str, float] = {}
    for r in rows:
        by_g[r["g"]] = by_g.get(r["g"], 0.0) + (r["y"] - r["mid"])
    v = sum(x * x for x in by_g.values())
    return {"n": n, "games": len(by_g), "hit": sum(r["y"] for r in rows) / n,
            "mid": sum(r["mid"] for r in rows) / n, "gap_pp": 100.0 * s / n,
            "z": (s / math.sqrt(v)) if v > 0 else None}


def selection_alarm(placed: Sequence[Mapping[str, Any]], universe: Sequence[Mapping[str, Any]],
                    flag: str = "S769_1_steam_against_model_above") -> Dict[str, Any]:
    """Compare a flagged cell on placed legs with the same cell on the unselected universe.
    ALARM if placed is >= 10 pp below universe and the placed cell alone has z <= -2.0 on >= 30 legs.
    A leg-level veto is only justified when the UNIVERSE cell itself fails (CLA-805 criterion P1)."""
    p = cell_stats([r for r in placed if r.get("audit", {}).get(flag)])
    u = cell_stats([r for r in universe if r.get("audit", {}).get(flag)])
    alarm = bool(p.get("n", 0) >= 30 and u.get("n", 0) >= 30 and p.get("z") is not None
                 and p["z"] <= -2.0 and (p["gap_pp"] - u["gap_pp"]) <= -10.0)
    return {"schema": "cla805.selection_alarm.v1", "flag": flag, "placed": p, "universe": u,
            "alarm": alarm, "reading": ("builder selection defect" if alarm else "no alarm")}


if __name__ == "__main__":  # pragma: no cover
    import argparse
    import glob
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True, help="current pool JSON (e.g. latest_pool.json)")
    ap.add_argument("--snapshots", default="", help="glob of earlier pool_*.json snapshots")
    ap.add_argument("--tracker", default="", help="JSONL of tracker quotes {l,t,a,b} (no results)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cur = json.load(open(a.pool))
    snaps = [json.load(open(f)) for f in sorted(glob.glob(a.snapshots))] if a.snapshots else []
    tr = [json.loads(x) for x in open(a.tracker)] if a.tracker else []
    with open(a.out, "w") as fh:
        for row in evaluate_pool(cur, snaps, tr):
            fh.write(json.dumps(row, sort_keys=True) + "\n")
