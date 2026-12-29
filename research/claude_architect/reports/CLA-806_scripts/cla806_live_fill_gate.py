#!/usr/bin/env python3
"""CLA-806 live fill gate v2 (shadow only): a Python port of the two jq stages.

Research prototype. It is NOT wired into any production path and must not be.
It places no orders, sends or accepts no RFQs, opens no database and makes no
network call. It reads JSONL rows already on disk and writes a shadow JSONL.

Port of:
  stage_a_leg_tagger.jq   -> tag_legs(leg_rows, s1_rows)
  stage_b_ticket_gate.jq  -> gate_tickets(ticket_rows, tagged_legs)

In mode="replay" (the default) the output must match the jq stages field by
field; test_cla806_live_fill_gate.py checks that against the fixtures and
their jq-generated expected files. This file was written in a runner that
refuses python3, so it has NOT been executed; the jq stages are the executed
reference.

Mode "live" changes two things only:
  * a PROT YES or ALT_SPREAD_NO leg with an unknown start (lead is None) gets
    the action HOLD_START_UNKNOWN (fail closed) in addition to its labels;
  * F4_BLOCK_STARTED is skipped only when live_ticket_requested=True
    (Blaine asked for a live ticket in this session). The same flag works in
    replay mode but defaults to False there, which is what the jq does.

Input row shapes
  leg rows   : CLA-765 l765.jsonl shape (ticket, tag, d, tk, sd, sport, cls,
               game, y, p2, a, b, mid, lead, age, mnow, m60, T, r96, nkall).
               Prices are probabilities (0.91), not cents.
  s1 rows    : CLA-806 s1_swap806.jsonl shape (d, tk, ncand, ntt, best{tk..}).
  ticket rows: CLA-806 tk806.jsonl shape (d, tk, tag, n, ap, r, win, nmiss,
               tgt, k, Tp).
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any, Iterable, Optional

SCHEMA = "cla806.live_fill_gate.v2"
GRADED_AT_REPLAY = "replay_through_2026-12-26"

# Thresholds (CLA-772 section 7.2 as amended by CLA-806)
R1_PROT_MIN_C = 96          # PROT YES leg priced under 96c -> swap to another player
R7_WIDE_C = 5               # ask - bid >= 5c -> remove
L3_LIVE_MIN = 20            # first 20 live minutes: lead in (-21, 0)
STEAM_C = 3                 # tracker 60-min move of 3c or more
P1_STALE_MIN = 90           # quote older than 90 min -> label only
S1_PRICE_MAX = 0.95         # NO legs under 95c
S1_SHARE_MIN = 0.20         # share of slate tickets carrying the contract
S1_MIN_TICKETS = 2          # and carried by at least two tickets (CLA-806 fix)
R5_JACCARD_MAX = 0.5        # overlap with an earlier ticket of the same slate
FH_SHORT_FILL = 0.5         # r_hat_f2 under 0.5 -> label EXPECT_SHORT_FILL
F1_COEF = (1.314, -0.369)               # log r = a + b ln posted
F2_COEF = (0.839, -0.398, 0.184)        # log r = a + b ln posted + c ln legs
BIG_TP = 9999999999

LINEISH = {"TAIL_TOTAL_NO", "ALT_SPREAD_NO", "SPREAD_YES", "MONEYLINE_YES",
           "MONEYLINE_NO", "TOTAL_FLOOR_YES"}


# ---------------------------------------------------------------- helpers
def jround(x: float) -> int:
    """jq round(): C round(), half away from zero."""
    if x >= 0:
        return int(math.floor(x + 0.5))
    return -int(math.floor(-x + 0.5))


def cents(p: float) -> int:
    """Integer cents, floored, with the jq epsilon: floor(p*100 + 1e-6)."""
    return int(math.floor(p * 100 + 0.000001))


def r3(x: Optional[float]) -> Optional[float]:
    return None if x is None else jround(x * 1000) / 1000


def series(tk: str) -> str:
    return tk.split("-")[0]


def is_prot_yes(row: dict) -> bool:
    # Series suffix test, never a substring test (player name Protas trap).
    return series(row["tk"]).endswith("PROT") and row.get("sd") == "yes"


def is_ncaab(row: dict) -> bool:
    s = series(row["tk"])
    return row.get("sport") == "ncaab" or s.startswith("KXNCAAMB") or s.startswith("KXNCAAB")


def _first_not_none(*vals):
    for v in vals:
        if v is not None:
            return v
    return None


def _safe_log(x: float) -> float:
    return math.log(x) if x > 0 else float("-inf")


# ---------------------------------------------------------------- fill model
def r_hat_f1(posted: float) -> float:
    a, b = F1_COEF
    return min(math.exp(a + b * _safe_log(posted)), 1.0)


def r_hat_f2(posted: float, n_legs: int) -> float:
    a, b, c = F2_COEF
    return min(math.exp(a + b * _safe_log(posted) + c * _safe_log(n_legs)), 1.0)


def fill_hat_f2(posted: float, n_legs: int) -> float:
    return jround(r_hat_f2(posted, n_legs) * posted * 10) / 10


# ---------------------------------------------------------------- stage A
def tag_legs(leg_rows: Iterable[dict], s1_rows: Iterable[dict] = (),
             mode: str = "replay", live_ticket_requested: bool = False) -> list[dict]:
    """Per-leg actions and labels. Output order: slate date ascending, input order within."""
    if mode not in ("replay", "live"):
        raise ValueError("mode must be replay or live")
    S: dict[str, dict] = {}
    legs: list[dict] = []
    for r in list(leg_rows) + list(s1_rows):
        if "ncand" in r:
            best = r.get("best") or {}
            S[r["d"] + "|" + r["tk"]] = {"ncand": r["ncand"], "ntt": r.get("ntt"),
                                          "swap": best.get("tk")}
        else:
            legs.append(r)

    by_d: dict[str, list[dict]] = {}
    for r in legs:
        by_d.setdefault(r["d"], []).append(r)

    out: list[dict] = []
    for d in sorted(by_d):
        D = by_d[d]
        nt = len({r["ticket"] for r in D})
        by_tk: dict[str, list[dict]] = {}
        for r in D:
            by_tk.setdefault(r["tk"], []).append(r)
        CT = {tk: len({r["ticket"] for r in rows}) for tk, rows in by_tk.items()}
        SH = {tk: CT[tk] / nt for tk in by_tk}
        FW: dict[str, Optional[float]] = {}
        for tk, rows in by_tk.items():
            priced = [r for r in rows if r.get("p2") is not None]
            priced.sort(key=lambda r: r.get("T") if r.get("T") is not None else 0)  # stable
            FW[tk] = priced[0]["p2"] if priced else None

        for x in D:
            p = _first_not_none(x.get("p2"), x.get("mid"), x.get("a"))
            py = is_prot_yes(x)
            nc = is_ncaab(x)
            mnow, m60 = x.get("mnow"), x.get("m60")
            sc = jround((mnow - m60) * 100) if (mnow is not None and m60 is not None) else None
            pc = cents(p) if p is not None else None
            fw = cents(FW[x["tk"]]) if FW[x["tk"]] is not None else None
            sh = SH[x["tk"]]
            lead = x.get("lead")
            started = lead is not None and lead < 0
            l020 = started and lead > -(L3_LIVE_MIN + 1)
            cls = x.get("cls")
            rp = (cents(mnow) if (sc is not None and sc <= -STEAM_C and cls in LINEISH
                                  and mnow is not None) else None)
            cand = [v for v in (pc, rp) if v is not None]
            pl = min(cand) if cand else None
            s1 = (x.get("sd") == "no" and p is not None and p < S1_PRICE_MAX and not nc
                  and not x.get("r96") and sh > S1_SHARE_MIN and CT[x["tk"]] >= S1_MIN_TICKETS)
            l3_class = py or cls == "ALT_SPREAD_NO"

            actions: list[str] = []
            if p is None:
                actions.append("NO_PRICE_REMOVE")
            if nc:
                actions.append("R2_REMOVE_NCAAB")
            if py and pl is not None and pl < R1_PROT_MIN_C:
                actions.append("R1_SWAP")
            a, b = x.get("a"), x.get("b")
            if a is not None and b is not None and jround((a - b) * 100) >= R7_WIDE_C:
                actions.append("R7_REMOVE_WIDE")
            if l020 and l3_class:
                actions.append("L3_BLOCK")
            if started and not live_ticket_requested:
                actions.append("F4_BLOCK_STARTED")
            if mode == "live" and lead is None and l3_class:
                actions.append("HOLD_START_UNKNOWN")

            labels: list[str] = []
            if lead is None:
                labels.append("START_UNKNOWN")
            if lead is None and l3_class:
                labels.append("L3_UNVERIFIED")
            if sc is None:
                labels.append("NO_STEAM_INPUT")
            elif sc <= -STEAM_C:
                labels.append("STEAM_AGAINST")
            elif sc >= STEAM_C:
                labels.append("STEAM_FOR")
            if rp is not None and pc is not None and pc > rp:
                labels.append("REPRICED_DOWN")
            if x.get("age") is not None and x["age"] > P1_STALE_MIN:
                labels.append("P1_STALE_QUOTE")
            if fw is not None and pc is not None and pc > fw:
                labels.append("PRICE_ROSE")
            if s1:
                labels.append("S1_SWAP_SHADOW")
            if x.get("nkall"):
                labels.append("NEWS_IN_FLIGHT")

            key = x["d"] + "|" + x["tk"]
            out.append({
                "ticket": x["ticket"], "tag": x.get("tag"), "d": x["d"],
                "leg": x["tk"] + ":" + x["sd"], "game": x.get("game"),
                "sport": x.get("sport"), "cls": cls, "prot_yes": py, "ncaab": nc,
                "p_c": pc, "p_leg_c": pl, "first_wave_c": fw,
                "share": jround(sh * 1000) / 1000, "lead": lead, "age": x.get("age"),
                "steam_c": sc, "T": x.get("T"), "y": x.get("y"),
                "actions": actions, "labels": labels,
                "s1_swap": (S.get(key, {}).get("swap") if s1 else None),
                "s1_ncand": ((S.get(key, {}).get("ncand") or 0) if s1 else None),
            })
    return out


# ---------------------------------------------------------------- stage B
def _jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    uni = len(sa | sb)
    return len(sa & sb) / uni if uni > 0 else 0.0


def gate_tickets(ticket_rows: Iterable[dict], tagged_legs: Iterable[dict],
                 mode: str = "replay") -> list[dict]:
    L: dict[str, list[dict]] = {}
    for r in tagged_legs:
        L.setdefault(r["ticket"], []).append(r)
    by_d: dict[str, list[dict]] = {}
    for t in ticket_rows:
        by_d.setdefault(t["d"], []).append(t)

    out: list[dict] = []
    for d in sorted(by_d):
        W = sorted(by_d[d], key=lambda t: (t.get("Tp") if t.get("Tp") is not None else BIG_TP, t["tk"]))
        for i, t in enumerate(W):
            rows = L.get(t["tk"], [])
            legset = sorted({r["leg"] for r in rows})
            jacs = []
            for e in W[:i]:  # earlier tickets of the same slate only
                o = sorted({r["leg"] for r in L.get(e["tk"], [])})
                if o:
                    jacs.append(_jaccard(legset, o))
            jac = max(jacs) if jacs else 0
            ap = t.get("ap")
            post = 1 / ap if (ap is not None and ap > 0) else None
            rh1 = r_hat_f1(post) if post is not None else None
            rh2 = r_hat_f2(post, t["n"]) if post is not None else None
            LA = sorted({a for r in rows for a in r["actions"]})
            TA = ["R5_REBUILD_OVERLAP"] if jac > R5_JACCARD_MAX else []
            k, tgt = t.get("k"), t.get("tgt")
            TL: list[str] = []
            if rh2 is not None and rh2 < FH_SHORT_FILL:
                TL.append("EXPECT_SHORT_FILL")
            if k is not None and k > 1.0:
                TL.append("F2P_OVER_TARGET")
            if k is not None and k > 3:
                TL.append("PAD_GT3X")
            if tgt is None:
                TL.append("NO_TARGET_TAG")
            if len(rows) == 0:
                TL.append("NO_LEG_FEATURES")
            elif len(legset) < t["n"]:
                TL.append("PARTIAL_LEG_FEATURES")
            if any("S1_SWAP_SHADOW" in r["labels"] for r in rows):
                TL.append("HAS_S1_LEG")
            n_stale = sum(1 for r in rows if "P1_STALE_QUOTE" in r["labels"])
            if rows and n_stale * 2 > len(rows):
                TL.append("MAJORITY_STALE")

            if rows and all(r["p_leg_c"] is not None for r in rows):
                first: dict[str, dict] = {}
                for r in rows:
                    first.setdefault(r["leg"], r)
                ptm = 1.0
                for lg in sorted(first):
                    ptm *= first[lg]["p_leg_c"] / 100
            else:
                ptm = None

            counts: dict[str, int] = {}
            for r in rows:
                for a in r["actions"]:
                    counts[a] = counts.get(a, 0) + 1

            if any("BLOCK" in a for a in LA):
                verdict = "BLOCK"
            elif LA or TA:
                verdict = "REBUILD"
            else:
                verdict = "OK"

            win = t.get("win")
            out.append({
                "schema": SCHEMA, "mode": mode, "slate_date": t["d"], "ticket": t["tk"],
                "tag": t.get("tag"), "wave_rank": i, "n_legs": t["n"], "n_rows": len(legset),
                "posted_mult": (jround(post * 100) / 100 if post is not None else None),
                "target_mult": tgt, "k_post_over_target": r3(k),
                "r_hat_f1": r3(rh1), "r_hat_f2": r3(rh2),
                "fill_hat_f2": (jround(rh2 * post * 10) / 10 if rh2 is not None else None),
                "p_ticket_mid": ptm, "jaccard_max": r3(jac),
                "leg_action_counts": counts, "ticket_actions": TA, "ticket_labels": TL,
                "verdict": verdict, "r_realized": r3(t.get("r")),
                "outcome": (None if win is None else ("WIN" if win else "LOSS")),
                "n_miss": t.get("nmiss"),
                "graded_at": GRADED_AT_REPLAY if mode == "replay" else None,
                "rows": [{k2: r[k2] for k2 in ("leg", "cls", "p_leg_c", "share", "lead", "y",
                                               "actions", "labels", "s1_swap")} for r in rows],
            })
    return out


# ---------------------------------------------------------------- IO
def read_jsonl(path: Optional[str]) -> list[dict]:
    if not path:
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _jqnum(o: Any) -> Any:
    """Write integral floats as ints, as jq does."""
    if isinstance(o, float) and math.isfinite(o) and o.is_integer():
        return int(o)
    if isinstance(o, dict):
        return {k: _jqnum(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_jqnum(v) for v in o]
    return o


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-806 shadow live fill gate (research only)")
    ap.add_argument("--legs", required=True, help="leg rows JSONL (l765 shape); rows with ncand are s1 rows")
    ap.add_argument("--s1", default=None, help="optional s1_swap806-shape JSONL")
    ap.add_argument("--tickets", required=True, help="ticket rows JSONL (tk806 shape)")
    ap.add_argument("--out", required=True, help="shadow JSONL to write")
    ap.add_argument("--legs-out", default=None, help="optional tagged-leg JSONL to write")
    ap.add_argument("--mode", choices=("replay", "live"), default="replay")
    ap.add_argument("--live-ticket-requested", action="store_true")
    args = ap.parse_args(argv)

    tagged = tag_legs(read_jsonl(args.legs), read_jsonl(args.s1), mode=args.mode,
                      live_ticket_requested=args.live_ticket_requested)
    shadow = gate_tickets(read_jsonl(args.tickets), tagged, mode=args.mode)
    if args.legs_out:
        with open(args.legs_out, "w", encoding="utf-8") as fh:
            for r in tagged:
                fh.write(json.dumps(_jqnum(r), separators=(",", ":")) + "\n")
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in shadow:
            fh.write(json.dumps(_jqnum(r), separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
