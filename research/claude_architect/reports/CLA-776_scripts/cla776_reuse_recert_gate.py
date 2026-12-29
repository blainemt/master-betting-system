"""CLA-776 shadow gate: concentration cap + live re-certification of re-used legs, with the
CLA-732 NO-ceiling lint kept as report-only. Research prototype: read-only, never imported by the
placer, no network, no orders. Stdlib only.

Decision per proposed ticket-leg copy, evaluated at the submit second (true UTC epoch):
  hard (shadow BLOCK):
    PROT_LT_96        *PROT YES with ask < 0.96 (standing order; re-confirmed forward in CLA-732)
    NCAAB_EXCLUDED    standing order
    IN_PLAY_OR_T20    game started or starts within 20 min (for any copy; CLA-763/764/776)
    LEG_SLATE_3       this exact contract already on 3 tickets this slate
    REPRICE_2C        re-use (copy >= 2) when |ask_now - ask_first| >= 0.02: re-price at the current
                      book and treat as a new leg decision (never chase a rise; never re-buy a fall)
  soft (shadow WARN, no block):
    LEG_WAVE_2        third copy inside one wave
    NO_CEIL_LINT      player NO with line - forecast median <= 1 (CLA-732 lint; priced in the ask, null)
    UNMODELED_NO      player NO on STL/BLK (no production pmf)
    NEWS_UNSEEN       teammate OUT/DOUBTFUL public but not yet in our snapshot (hold 20 min)
    LTT_ALERT         class lower-tail p <= 0.05 on prior-date + same-day-settled unique legs
"""
from __future__ import annotations
import json, math, time
from dataclasses import dataclass, field
from typing import Optional

SCHEMA = "cla776.reuse_recert_shadow.v1"
UNMODELED_NO_STATS = {"STL", "BLK"}


@dataclass
class LegCopy:
    leg: str                    # "TICKER:side"
    ticket: str
    sport: str
    leg_type: str               # pyP | pyS | pn | ly | ln
    ask_now: float              # submit-time ask from a fresh orderbook GET (never the tracker quote)
    t_submit: float             # true UTC epoch
    tip_utc: Optional[float]    # scheduled start, true UTC epoch
    wave: int
    stat: Optional[str] = None
    line: Optional[int] = None
    fc_median: Optional[int] = None
    news_unseen: bool = False
    ltt_p: Optional[float] = None
    book_age_s: Optional[float] = None


@dataclass
class SlateState:
    """Running per-slate memory, updated only after a ticket is actually submitted."""
    first_ask: dict = field(default_factory=dict)     # leg -> ask at first copy
    copies: dict = field(default_factory=dict)        # leg -> tickets so far
    wave_copies: dict = field(default_factory=dict)   # (leg, wave) -> count

    def record(self, c: LegCopy) -> None:
        self.first_ask.setdefault(c.leg, c.ask_now)
        self.copies[c.leg] = self.copies.get(c.leg, 0) + 1
        k = (c.leg, c.wave)
        self.wave_copies[k] = self.wave_copies.get(k, 0) + 1


def evaluate(c: LegCopy, st: SlateState, max_book_age_s: float = 30.0) -> dict:
    hard, soft = [], []
    if c.book_age_s is None or c.book_age_s > max_book_age_s:
        hard.append("STALE_BOOK")
    if c.leg_type == "pyP" and c.ask_now < 0.96:
        hard.append("PROT_LT_96")
    if c.sport == "ncaab":
        hard.append("NCAAB_EXCLUDED")
    if c.tip_utc is None or (c.tip_utc - c.t_submit) < 20 * 60:
        hard.append("IN_PLAY_OR_T20")
    rank = st.copies.get(c.leg, 0) + 1
    if rank > 3:
        hard.append("LEG_SLATE_3")
    if rank >= 2:
        fa = st.first_ask.get(c.leg)
        if fa is not None and abs(c.ask_now - fa) >= 0.02 - 1e-9:
            hard.append("REPRICE_2C")
    if st.wave_copies.get((c.leg, c.wave), 0) + 1 > 2:
        soft.append("LEG_WAVE_2")
    if c.leg_type == "pn":
        if c.stat in UNMODELED_NO_STATS:
            soft.append("UNMODELED_NO")
        elif c.line is not None and c.fc_median is not None and c.line - c.fc_median <= 1:
            soft.append("NO_CEIL_LINT")
    if c.news_unseen:
        soft.append("NEWS_UNSEEN")
    if c.ltt_p is not None and c.ltt_p <= 0.05:
        soft.append("LTT_ALERT")
    return {"leg": c.leg, "ticket": c.ticket, "rank": rank, "ask_now": c.ask_now,
            "ask_first": st.first_ask.get(c.leg, c.ask_now),
            "lead_min": None if c.tip_utc is None else round((c.tip_utc - c.t_submit) / 60, 1),
            "hard": hard, "soft": soft, "verdict": "BLOCK" if hard else ("WARN" if soft else "PASS")}


def shadow_ticket(ticket_id: str, legs: list[LegCopy], st: SlateState, record_if_pass: bool = False) -> dict:
    rows = [evaluate(c, st) for c in legs]
    out = {"schema": SCHEMA, "ticket_label": ticket_id, "asof_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "n_legs": len(legs), "ask_product": round(math.prod(c.ask_now for c in legs), 6),
           "legs": rows, "would_block": any(r["hard"] for r in rows),
           "block_reasons": sorted({h for r in rows for h in r["hard"]}),
           "warn_reasons": sorted({s for r in rows for s in r["soft"]}),
           "outcome": {"held_win": None, "realized_result": None, "missed_legs": None}}
    # Shadow mode records what was actually placed, so the caller passes record_if_pass=True only for
    # tickets the live system really submitted (the state must mirror reality, not the shadow verdict).
    if record_if_pass:
        for c in legs:
            st.record(c)
    return out


def _tests() -> None:
    st = SlateState()
    tip = 1_800_000_000.0
    base = dict(sport="nba", leg_type="pn", t_submit=tip - 3 * 3600, tip_utc=tip, wave=0, book_age_s=5.0)
    a = LegCopy(leg="X:no", ticket="T1", ask_now=0.96, **base)
    r = evaluate(a, st); assert r["verdict"] == "PASS", r
    st.record(a)
    # Dec 25 pattern: same NO ceiling re-offered 11c lower, four hours later -> REPRICE_2C
    b = LegCopy(leg="X:no", ticket="T2", ask_now=0.85, **(base | {"t_submit": tip - 4 * 60 * 60 + 600, "wave": 1}))
    assert "REPRICE_2C" in evaluate(b, st)["hard"]
    # unchanged price, copies 2 and 3 pass; copy 4 blocked by LEG_SLATE_3
    for tk in ("T3", "T4"):
        c = LegCopy(leg="X:no", ticket=tk, ask_now=0.96, **base)
        assert evaluate(c, st)["verdict"] in ("PASS", "WARN"); st.record(c)
    d = LegCopy(leg="X:no", ticket="T5", ask_now=0.96, **base)
    assert "LEG_SLATE_3" in evaluate(d, st)["hard"]
    # *PROT at 95c blocked, at 96c passes
    p95 = LegCopy(leg="P:yes", ticket="T6", ask_now=0.95, **(base | {"leg_type": "pyP"}))
    p96 = LegCopy(leg="P2:yes", ticket="T6", ask_now=0.96, **(base | {"leg_type": "pyP"}))
    assert "PROT_LT_96" in evaluate(p95, st)["hard"] and evaluate(p96, st)["verdict"] == "PASS"
    # 15 min to tip -> IN_PLAY_OR_T20; stale book -> STALE_BOOK
    late = LegCopy(leg="Q:yes", ticket="T7", ask_now=0.97, **(base | {"leg_type": "pyP", "t_submit": tip - 900}))
    assert "IN_PLAY_OR_T20" in evaluate(late, st)["hard"]
    stale = LegCopy(leg="Q2:yes", ticket="T7", ask_now=0.97, **(base | {"leg_type": "pyP", "book_age_s": 120.0}))
    assert "STALE_BOOK" in evaluate(stale, st)["hard"]
    # lint and unmodeled NO are warnings only
    lint = LegCopy(leg="R:no", ticket="T8", ask_now=0.88, stat="REB", line=8, fc_median=7, **base)
    stl = LegCopy(leg="S:no", ticket="T8", ask_now=0.90, stat="STL", line=3, **base)
    assert evaluate(lint, st)["soft"] == ["NO_CEIL_LINT"] and evaluate(lint, st)["verdict"] == "WARN"
    assert evaluate(stl, st)["soft"] == ["UNMODELED_NO"]
    # NCAAB is a hard block
    nc = LegCopy(leg="N:yes", ticket="T9", ask_now=0.97, **(base | {"sport": "ncaab", "leg_type": "ly"}))
    assert "NCAAB_EXCLUDED" in evaluate(nc, st)["hard"]
    s = shadow_ticket("T10", [p96, lint], st)
    assert s["schema"] == SCHEMA and not s["would_block"] and s["warn_reasons"] == ["NO_CEIL_LINT"]
    print("cla776 gate: 12 assert statements passed")


if __name__ == "__main__":
    _tests()
