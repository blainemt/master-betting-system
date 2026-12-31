"""BP-95: wave guards for the Kalshi ladder placers.

Pure decision helpers (no network, no file writes):
  * RT-20261230-02 near-duplicate detection: leg-set overlap >= 0.80 of the smaller set,
    across rungs of one wave and open same-day ledger tickets.
  * H33 cross-rung shared-leg cap: a leg sits on at most 2 rungs per wave unless
    model_p - side_ask >= 0.05.
  * Shared-leg / near-duplicate rung action: when a higher rung shares >= 80% of the
    previous rung's legs and its best all-in payout is within 10% of that rung's, try a
    vetted swap, else the shorter ticket, then take the best quote.
  * RT-20261230-01 rung labels: posted multiple must reach the label; otherwise relabel
    with the real posted multiple rounded down to a clean tag; skip a relabeled rung that
    duplicates or inverts against a lower rung already accepted in the wave, and skip a
    higher rung whose inversion is still unresolved after the BP-92 rebuild.
"""
from __future__ import annotations

import math
from typing import Any, Callable, Iterable, Mapping, Optional, Sequence

NEAR_DUP_OVERLAP = 0.80          # RT-20261230-02 (Correlation Analyst co-owns the threshold)
SHARED_PREV_OVERLAP = 0.80       # share of the previous rung's legs
SHARED_PAYOUT_BAND = 0.10        # all-in payout within 10% of the previous rung
H33_SHARED_LEG_CAP = 2
H33_EDGE_EXEMPT = 0.05           # model_p - side_ask >= 5pp exempts a leg
CLEAN_TAGS = (1.0, 2.0, 3.0, 4.0, 5.0, 10.0, 15.0, 20.0, 25.0, 50.0, 75.0,
              100.0, 250.0, 500.0, 750.0, 1000.0)


def _f(x: Any) -> Optional[float]:
    if x in (None, ""):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def leg_set(legs: Iterable[Any]) -> frozenset:
    out = set()
    for l in legs or []:
        if isinstance(l, Mapping):
            t = l.get("ticker") or l.get("market_ticker")
            if t:
                out.add((str(t), str(l.get("side") or "yes").strip().lower()))
        elif isinstance(l, (tuple, list)) and len(l) == 2:
            out.add((str(l[0]), str(l[1]).strip().lower()))
    return frozenset(out)


def overlap_smaller(a: Iterable[Any], b: Iterable[Any]) -> float:
    A, B = leg_set(a), leg_set(b)
    if not A or not B:
        return 0.0
    return len(A & B) / min(len(A), len(B))


def find_near_duplicate(label: Any, legs: Iterable[Any], others: Iterable[tuple],
                        threshold: float = NEAR_DUP_OVERLAP) -> Optional[dict]:
    """others: iterable of (other_label, other_legs_or_legset, source).
    Returns the strongest overlap >= threshold (identical sets included), else None."""
    ls = leg_set(legs)
    if not ls:
        return None
    best = None
    for other, olegs, source in others:
        if other == label:
            continue
        os_ = leg_set(olegs)
        if not os_:
            continue
        shared = len(ls & os_)
        frac = shared / min(len(ls), len(os_))
        if frac >= threshold - 1e-9 and (best is None or frac > best["overlap"]):
            best = {"ticket": other, "shared": shared, "overlap": round(frac, 4),
                    "identical": ls == os_, "by": source,
                    "match": "identical" if ls == os_ else "near_duplicate"}
    return best


def leg_edge(l: Mapping[str, Any]) -> Optional[float]:
    mp, ask = _f(l.get("model_p")), _f(l.get("side_ask"))
    if mp is None or ask is None:
        return None
    return mp - ask


def h33_enforce(rungs: Mapping[float, list], *, cap: int = H33_SHARED_LEG_CAP,
                edge: float = H33_EDGE_EXEMPT, min_legs: int = 2,
                key: Optional[Callable[[Mapping[str, Any]], Any]] = None) -> tuple:
    """Walk rungs low -> high. A leg already on `cap` lower rungs is removed from this
    rung unless model_p - side_ask >= edge. Never trims a rung below min_legs; legs kept
    for that reason are reported as unresolved violations. Returns (rungs, report)."""
    key = key or (lambda l: (str(l.get("ticker") or l.get("market_ticker")),
                             str(l.get("side") or "yes").lower()))
    usage: dict = {}
    out: dict = {}
    dropped: list = []
    unresolved: list = []
    for rung in sorted(rungs, key=float):
        legs = list(rungs[rung] or [])
        keep = []
        for l in legs:
            k = key(l)
            e = leg_edge(l)
            exempt = e is not None and e >= edge - 1e-12
            if usage.get(k, 0) >= cap and not exempt:
                if len(legs) - sum(1 for d in dropped if d["rung"] == rung) - 1 >= max(2, min_legs):
                    dropped.append({"rung": rung, "ticker": k[0], "side": k[1],
                                    "already_on_rungs": usage.get(k, 0),
                                    "edge": None if e is None else round(e, 4)})
                    continue
                unresolved.append({"rung": rung, "ticker": k[0], "side": k[1],
                                   "reason": "min_legs"})
            keep.append(l)
        for l in keep:
            usage[key(l)] = usage.get(key(l), 0) + 1
        out[rung] = keep
    counts: dict = {}
    for rung, legs in out.items():
        for l in legs:
            counts.setdefault(key(l), []).append(rung)
    over = [{"ticker": k[0], "side": k[1], "rungs": v} for k, v in counts.items() if len(v) > cap]
    return out, {"cap": cap, "edge_exemption": edge, "dropped": dropped,
                 "unresolved_min_legs": unresolved, "legs_over_cap": over,
                 "max_rungs_per_leg": max((len(v) for v in counts.values()), default=0)}


def shared_with_previous(legs: Iterable[Any], prev_legs: Iterable[Any]) -> float:
    """Share of the previous rung's legs that this rung also holds."""
    P = leg_set(prev_legs)
    if not P:
        return 0.0
    return len(leg_set(legs) & P) / len(P)


def needs_diversify(legs, prev_legs, allin, prev_allin, *,
                    overlap: float = SHARED_PREV_OVERLAP,
                    band: float = SHARED_PAYOUT_BAND) -> dict:
    sh = shared_with_previous(legs, prev_legs)
    a, pa = _f(allin), _f(prev_allin)
    within = bool(a is not None and pa and abs(a - pa) <= band * pa + 1e-12)
    return {"shared_of_previous": round(sh, 4), "allin": a, "previous_allin": pa,
            "payout_within_band": within,
            "trigger": bool(sh >= overlap - 1e-9 and within)}


def clean_tag_floor(posted: Optional[float]) -> Optional[float]:
    p = _f(posted)
    if p is None:
        return None
    below = [t for t in CLEAN_TAGS if t <= p + 1e-9]
    if below:
        return max(below)
    return math.floor(p * 10) / 10.0 if p >= 0.1 else 0.0


def label_fields(target: Any, posted: Optional[float]) -> dict:
    """RT-20261230-01: keep the label when posted >= label, else relabel down."""
    t = _f(target)
    p = _f(posted)
    orig = "%gX" % t if t is not None else None
    if t is None or p is None or p >= t - 1e-9:
        return {"label_original": orig, "label_adjusted": orig, "relabeled": False,
                "posted_mult": p}
    adj = clean_tag_floor(p)
    return {"label_original": orig, "label_adjusted": "%gX" % adj, "relabeled": True,
            "posted_mult": p}


def rung_skip_reason(cand: Mapping[str, Any], accepted_lower: Sequence[Mapping[str, Any]]) -> Optional[str]:
    """Decide whether a rung must not fill.

    cand: {legs, posted, allin, label_adjusted, relabeled, inversion_unresolved}
    accepted_lower: earlier accepted rungs of this wave, same keys.
    Returns 'unresolved_inversion', 'duplicate_after_relabel' or None.
    """
    if cand.get("inversion_unresolved"):
        return "unresolved_inversion"
    a = _f(cand.get("allin"))
    ls = leg_set(cand.get("legs") or [])
    for lo in accepted_lower:
        la = _f(lo.get("allin"))
        if a is not None and la is not None and a < la - 1e-9:
            return "unresolved_inversion"
    if cand.get("relabeled"):
        # Duplicate = the same combo (identical leg set or same combo market ticker) as a
        # lower rung already accepted in this wave. A shared clean-tag label alone is not a
        # duplicate: distinct tickets that both relabel to e.g. 1X still fill (GB-214).
        mt = cand.get("market_ticker")
        for lo in accepted_lower:
            if ls and ls == leg_set(lo.get("legs") or []):
                return "duplicate_after_relabel"
            if mt and lo.get("market_ticker") and str(mt) == str(lo.get("market_ticker")):
                return "duplicate_after_relabel"
    return None
