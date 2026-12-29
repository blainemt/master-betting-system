"""4. Expected Value Inspector — Rusty_Bill method 4.

For every saved pregame pick/ticket (paper trial since Nov 6, real Kalshi
tickets, Dabble slips, locked Nov 10 tests), compute EV per $1 using the
actual recorded pregame price. Kalshi asks include taker fees. Combo tickets
compare posted (product of asks) vs the live RFQ fill after fees. Dabble
multipliers are used only when a slip captured the app number.

Compare each apparent edge to a no-vig market baseline, and show which edges
disappear once realistic execution is applied.

Read-only. Does not modify the model or place bets.
"""
from __future__ import annotations

import gzip
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

from common import (
    DATA,
    DABBLE_SLIPS,
    LOCKED_PANEL,
    PAPER_TRIAL,
    REAL_BETS,
    RESULTS,
    all_in_cost,
    as_utc,
    clamp_p,
    estimated_rfq_fill_frac,
    ev_per_dollar,
    kalshi_taker_fee,
    load_json,
    master,
    no_vig_two_sided,
    write_json,
)


def _prod(vals):
    out = 1.0
    for v in vals:
        if v is None:
            return None
        out *= float(v)
    return out


def _ticket_row(**kwargs) -> dict:
    keys = (
        "family", "id", "date", "status", "settled", "grade", "n_legs", "stake",
        "payout_if_win", "posted_mult", "exec_mult", "model_joint", "implied_exec",
        "implied_posted", "nv_joint", "ev_model_posted", "ev_model_exec",
        "ev_nv_exec", "edge_vanishes", "price_basis", "notes", "in_game",
        "realized_pnl",
    )
    row = {k: kwargs.get(k) for k in keys}
    return row


def ev_block(p: Optional[float], posted_mult: Optional[float], exec_mult: Optional[float],
             nv_joint: Optional[float] = None) -> dict:
    ev_posted = ev_per_dollar(p, 1.0, posted_mult) if (p is not None and posted_mult and posted_mult > 0) else None
    ev_exec = ev_per_dollar(p, 1.0, exec_mult) if (p is not None and exec_mult and exec_mult > 0) else None
    ev_nv = ev_per_dollar(nv_joint, 1.0, exec_mult) if (nv_joint is not None and exec_mult and exec_mult > 0) else None
    implied = (1.0 / exec_mult) if exec_mult and exec_mult > 0 else None
    vanishes = False
    if ev_posted is not None and ev_posted > 0 and (ev_exec is None or ev_exec <= 0):
        vanishes = True
    # also vanishes if model EV at exec is <= market/no-vig EV and not positive? keep simple
    if ev_exec is not None and ev_exec <= 0 and ev_posted is not None and ev_posted > 0:
        vanishes = True
    return {
        "ev_model_posted": ev_posted,
        "ev_model_exec": ev_exec,
        "ev_nv_exec": ev_nv,
        "implied_exec": implied,
        "edge_vanishes": vanishes,
    }


# -------------------- paper trial --------------------

def load_paper_tickets() -> list[dict]:
    out = []
    grades = {}
    for day_dir in sorted((PAPER_TRIAL / "days").iterdir()):
        for name in ("grades_v2_20261110T1105PT.json", "grades.json"):
            gpath = day_dir / name
            if gpath.exists():
                g = load_json(gpath)
                for t in g.get("tickets") or []:
                    grades[(day_dir.name, t.get("tag"))] = t
                break
        tpath = day_dir / "tickets.json"
        if not tpath.exists():
            continue
        blob = load_json(tpath)
        for t in blob.get("tickets") or []:
            legs = t.get("legs") or []
            asks = [clamp_p(lg.get("ask")) for lg in legs]
            model = [clamp_p(lg.get("model_p")) for lg in legs]
            joint = t.get("joint_model_p_independence")
            if joint is None:
                joint = _prod(model)
            posted = t.get("illustrative_payout_multiple")
            if not posted:
                quote = t.get("quote_estimate") or {}
                posted = quote.get("posted_multiple") or quote.get("multiple")
            if not posted and all(a and 0 < a < 1 for a in asks):
                # product of asks is the cost of $1 payout if filled at posted asks (no fee, no RFQ)
                cost = _prod(asks)
                posted = (1.0 / cost) if cost else None
            n_legs = t.get("n_legs") or len(legs)
            # No executable combo quote was recorded on these paper tickets.
            frac = estimated_rfq_fill_frac(int(n_legs))
            exec_mult = (posted * frac) if posted else None
            # no-vig joint from asks (each ask is a one-sided implied; without a no-side
            # we cannot true-devig; use 1 only if we have both, else leave None)
            nv_bits = []
            for lg in legs:
                a = clamp_p(lg.get("ask"))
                b = clamp_p(lg.get("no_ask") or lg.get("ask_no"))
                nv = no_vig_two_sided(a, b) if (a and b) else None
                nv_bits.append(nv)
            nv_joint = _prod(nv_bits) if nv_bits and all(x is not None for x in nv_bits) else None
            ev = ev_block(joint, posted, exec_mult, nv_joint)
            g = grades.get((day_dir.name, t.get("tag"))) or {}
            stake = float(t.get("stake_usd_modeled") or 0) or None
            grade = g.get("grade")
            pnl = g.get("illustrative_pnl_usd")
            out.append(_ticket_row(
                family="paper_trial",
                id=f"{day_dir.name}:{t.get('tag')}",
                date=day_dir.name,
                status=t.get("payout_status") or t.get("status"),
                settled=bool(grade),
                grade=grade,
                n_legs=n_legs,
                stake=stake,
                payout_if_win=t.get("modeled_payout_dollars_if_win"),
                posted_mult=posted,
                exec_mult=exec_mult,
                model_joint=joint,
                implied_exec=ev["implied_exec"],
                implied_posted=(1.0 / posted) if posted else None,
                nv_joint=nv_joint,
                ev_model_posted=ev["ev_model_posted"],
                ev_model_exec=ev["ev_model_exec"],
                ev_nv_exec=ev["ev_nv_exec"],
                edge_vanishes=ev["edge_vanishes"],
                price_basis=(
                    "illustrative posted multiple; no executable combo quote. "
                    f"exec_mult uses Nov 10 RFQ fill fraction {frac:.2f} for {n_legs} legs "
                    "(estimate, not a live quote)."
                ),
                notes=t.get("payout_status"),
                in_game=False,
                realized_pnl=pnl,
            ))
    return out


# -------------------- real Kalshi receipts --------------------

def _iter_placed_from_obj(obj: Any, source: str) -> list[dict]:
    found = []
    if isinstance(obj, dict):
        if obj.get("status") in {"PLACED", "BOTH_PLACED", "PARTIAL_1_OF_3_PLACED"} or obj.get("placed"):
            placed = obj.get("placed")
            if isinstance(placed, list):
                for p in placed:
                    if isinstance(p, dict) and (p.get("status") in {None, "PLACED"} or p.get("order_id") or p.get("stake_all_in") or p.get("fill_id")):
                        q = dict(p)
                        q["_source_file"] = source
                        found.append(q)
            elif obj.get("order_id") and obj.get("stake_all_in"):
                q = dict(obj)
                q["_source_file"] = source
                found.append(q)
        # some receipts are a single placed ticket at top level
        if obj.get("order_id") and (obj.get("stake") or obj.get("stake_all_in")) and obj.get("legs"):
            if not any(f.get("order_id") == obj.get("order_id") for f in found):
                q = dict(obj)
                q["_source_file"] = source
                found.append(q)
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_iter_placed_from_obj(item, source))
    return found


def load_real_kalshi() -> list[dict]:
    placed = []
    seen = set()
    for path in sorted(REAL_BETS.glob("*.json")):
        if "blocked" in path.name or path.name.endswith("_legs.json"):
            # legs files used later; blocked = not placed
            continue
        try:
            obj = load_json(path)
        except Exception:
            continue
        for p in _iter_placed_from_obj(obj, path.name):
            oid = p.get("order_id") or p.get("fill_id") or p.get("market")
            key = (oid, p.get("tag") or p.get("target"))
            if key in seen:
                continue
            # skip explicit not-placed
            if str(p.get("status") or "").upper() in {"NONE_PLACED", "NOT_PLACED", "BLOCKED"}:
                continue
            if not (p.get("order_id") or p.get("fill_id") or p.get("stake_all_in") or p.get("stake")):
                continue
            seen.add(key)
            placed.append(p)

    # jsonl ledgers (may duplicate receipts; prefer receipt with legs)
    for name in ("real_kalshi_combos.jsonl", "real_entries.jsonl"):
        fp = DATA / name
        if not fp.exists():
            continue
        for line in fp.read_text().splitlines():
            if not line.strip():
                continue
            try:
                p = json.loads(line)
            except Exception:
                continue
            if p.get("venue") and "kalshi" not in str(p.get("venue")).lower():
                continue
            oid = p.get("order_id")
            key = (oid, p.get("tag") or p.get("id"))
            if oid and any(x.get("order_id") == oid for x in placed):
                continue
            if key in seen:
                continue
            p["_source_file"] = name
            seen.add(key)
            placed.append(p)

    # settlement from ticket_log
    settled = {}
    con = master()
    try:
        for r in con.execute(
            "SELECT shown_at, result, stake, payout, rules_json FROM ticket_log "
            "WHERE venue='Kalshi' AND result IS NOT NULL "
            "AND result != 'invalid_import_superseded'"
        ):
            rules = json.loads(r["rules_json"] or "{}")
            oid = rules.get("order_id")
            if oid:
                settled[oid] = {
                    "result": r["result"], "stake": r["stake"], "payout": r["payout"],
                    "shown_at": r["shown_at"],
                }
    finally:
        con.close()

    out = []
    for p in placed:
        legs = p.get("legs") or []
        # load legs file if needed
        lf = p.get("legs_file")
        if not legs and lf:
            lp = Path(lf)
            if not lp.is_absolute():
                lp = DATA.parent / lf
            if lp.exists():
                try:
                    blob = load_json(lp)
                    if isinstance(blob, list):
                        legs = blob
                    elif isinstance(blob, dict):
                        legs = blob.get("legs") or []
                except Exception:
                    legs = []
        n_legs = p.get("n_legs") or p.get("size") or len(legs)
        try:
            n_legs = int(n_legs)
        except Exception:
            n_legs = len(legs)
        stake = p.get("stake_all_in") or p.get("stake")
        payout = p.get("payout_if_win") or p.get("max_payout") or p.get("contracts")
        try:
            stake = float(stake) if stake is not None else None
            payout = float(payout) if payout is not None else None
        except Exception:
            stake, payout = None, None
        exec_mult = p.get("mult_all_in")
        if exec_mult is None and stake and payout and stake > 0:
            exec_mult = payout / stake
        posted = p.get("posted_ask_mult") or p.get("prod_ask")
        if posted is not None and float(posted) < 1:
            # prod_ask is a cost, not a multiple
            posted = (1.0 / float(posted)) if float(posted) > 0 else None
        try:
            posted = float(posted) if posted is not None else None
            exec_mult = float(exec_mult) if exec_mult is not None else None
        except Exception:
            posted = posted if isinstance(posted, float) else None
        joint = p.get("model_joint_naive") or p.get("naive_joint") or p.get("model_joint_naive_independent") or p.get("joint_model") or p.get("joint_model_p")
        if joint is None and legs:
            ps = [clamp_p(lg.get("model_p") or lg.get("p") or lg.get("mid_live") or lg.get("mid")) for lg in legs]
            if all(x is not None for x in ps) and ps:
                joint = _prod(ps)
        joint = clamp_p(joint)
        nv_bits = []
        for lg in legs:
            a = clamp_p(lg.get("ask_at_placement") or lg.get("ask") or lg.get("mid_live"))
            b = clamp_p(lg.get("no_ask") or lg.get("ask_no"))
            nv_bits.append(no_vig_two_sided(a, b) if (a and b) else None)
        nv_joint = _prod(nv_bits) if nv_bits and all(x is not None for x in nv_bits) else None
        ev = ev_block(joint, posted or exec_mult, exec_mult, nv_joint)
        oid = p.get("order_id")
        s = settled.get(oid) if oid else None
        grade = None
        pnl = None
        if s:
            grade = s["result"]
            try:
                pnl = float(s["payout"] or 0) - float(s["stake"] or stake or 0)
            except Exception:
                pnl = None
        in_game = bool(p.get("in_game") or p.get("just_started_ok") or
                       "live" in str(p.get("note") or "").lower() or
                       "live" in str(p.get("_source_file") or "").lower())
        date = None
        ts = p.get("filled_at_pt") or p.get("filled_at_utc") or p.get("placed_at")
        dt = as_utc(ts)
        if dt:
            from common import as_pt
            date = as_pt(dt).date().isoformat()
        out.append(_ticket_row(
            family="real_kalshi",
            id=oid or p.get("tag") or p.get("id") or p.get("_source_file"),
            date=date,
            status="placed",
            settled=bool(s),
            grade=grade,
            n_legs=n_legs,
            stake=stake,
            payout_if_win=payout,
            posted_mult=posted,
            exec_mult=exec_mult,
            model_joint=joint,
            implied_exec=ev["implied_exec"],
            implied_posted=(1.0 / posted) if posted else None,
            nv_joint=nv_joint,
            ev_model_posted=ev["ev_model_posted"],
            ev_model_exec=ev["ev_model_exec"],
            ev_nv_exec=ev["ev_nv_exec"],
            edge_vanishes=ev["edge_vanishes"],
            price_basis="live RFQ fill, all-in (contracts*yes_price + recorded fees)" if exec_mult else "incomplete price",
            notes=p.get("tag") or p.get("_source_file"),
            in_game=in_game,
            realized_pnl=pnl,
        ))
    return out


# -------------------- Dabble --------------------

def load_dabble() -> list[dict]:
    out = []
    for path in sorted(DABBLE_SLIPS.glob("*.json")):
        try:
            d = load_json(path)
        except Exception:
            continue
        if not isinstance(d, dict) or "legs" not in d:
            continue
        captured = d.get("multiplier")
        # standing rule: do not infer the app multiplier
        captured_ok = captured is not None and "inferred" not in str(d.get("probability_status") or "").lower()
        legs = d.get("legs") or []
        # joint: prefer recorded naive, else product of market_fair_p or model_p
        joint = None
        nj = d.get("naive_joint_chance")
        if isinstance(nj, dict):
            joint = nj.get("product")
        elif isinstance(nj, (int, float)):
            joint = nj
        if joint is None:
            ps = [clamp_p(lg.get("market_fair_p") or lg.get("model_p") or lg.get("p")) for lg in legs]
            if ps and all(x is not None for x in ps):
                joint = _prod(ps)
        joint = clamp_p(joint)
        stake = d.get("stake")
        try:
            stake = float(stake) if stake is not None else None
        except Exception:
            stake = None
        exec_mult = float(captured) if captured_ok else None
        ev = ev_block(joint, exec_mult, exec_mult, joint if captured_ok else None)
        # When no captured multiplier, we do not invent EV from the public decimal product.
        notes = d.get("probability_status") or d.get("placed_status") or ""
        if not captured_ok:
            ev = {**ev, "ev_model_posted": None, "ev_model_exec": None, "ev_nv_exec": None, "edge_vanishes": False}
        out.append(_ticket_row(
            family="dabble_slip",
            id=d.get("slip_id") or path.name,
            date=d.get("date"),
            status=d.get("placed_status"),
            settled=False,
            grade=None,
            n_legs=d.get("size") or len(legs),
            stake=stake,
            payout_if_win=(stake * exec_mult) if (stake and exec_mult) else d.get("potential"),
            posted_mult=exec_mult,
            exec_mult=exec_mult,
            model_joint=joint,
            implied_exec=ev["implied_exec"],
            implied_posted=(1.0 / exec_mult) if exec_mult else None,
            nv_joint=joint,  # many Dabble legs already carry no-vig market_fair_p
            ev_model_posted=ev["ev_model_posted"],
            ev_model_exec=ev["ev_model_exec"],
            ev_nv_exec=None,  # joint is already market-based on most later slips
            edge_vanishes=ev["edge_vanishes"],
            price_basis=(
                "captured app multiplier" if captured_ok
                else "NO captured app multiplier — EV not computed (standing rule: do not infer)"
            ),
            notes=str(notes)[:240],
            in_game=False,
            realized_pnl=None,
        ))
    # ticket_log Dabble: realized PnL only (table may be standard, not app capture)
    con = master()
    try:
        for r in con.execute(
            "SELECT id, shown_at, mode, size, stake, payout, result, p_joint, ev, rules_json "
            "FROM ticket_log WHERE venue='Dabble' AND result IS NOT NULL "
            "AND result != 'invalid_import_superseded'"
        ):
            from common import as_pt
            dt = as_pt(r["shown_at"])
            stake = float(r["stake"] or 0)
            payout = float(r["payout"] or 0)
            joint = clamp_p(r["p_joint"])
            # do not treat standard table as app multiplier
            out.append(_ticket_row(
                family="dabble_ticket_log",
                id=f"ticket_log:{r['id']}",
                date=dt.date().isoformat() if dt else None,
                status=r["result"],
                settled=True,
                grade=r["result"],
                n_legs=r["size"],
                stake=stake,
                payout_if_win=None,
                posted_mult=None,
                exec_mult=None,
                model_joint=joint,
                implied_exec=None,
                implied_posted=None,
                nv_joint=None,
                ev_model_posted=None,
                ev_model_exec=clamp_p(r["ev"]) if r["ev"] is None else float(r["ev"]),
                ev_nv_exec=None,
                edge_vanishes=False,
                price_basis="ticket_log recorded ev / realized PnL; payout table may be standard, not an app-captured multiplier",
                notes=r["mode"],
                in_game=False,
                realized_pnl=payout - stake,
            ))
    finally:
        con.close()
    return out


# -------------------- locked Nov 10 panel (single-leg EV) --------------------

def load_locked_panel_legs() -> dict:
    """Per-$1 EV on the frozen Nov 10 minutes-gap panel, pregame asks + Kalshi fee."""
    if not LOCKED_PANEL.exists():
        return {"n": 0, "error": "panel missing"}
    # Need starts to drop any post-start quotes (none expected)
    from common import event_starts
    starts = event_starts()
    rows = []
    with gzip.open(LOCKED_PANEL, "rt") as f:
        for line in f:
            r = json.loads(line)
            p = clamp_p(r.get("p"))
            m = clamp_p(r.get("m"))
            oa = clamp_p(r.get("over_ask"))
            ua = clamp_p(r.get("under_ask"))
            st = starts.get(str(r.get("g") or ""))
            qt = as_utc(r.get("quote_at"))
            if st and qt and qt >= st:
                continue  # do not use a post-start quote
            if p is None or oa is None:
                continue
            # p and m are the over-side probability (m ≈ oa/(oa+ua))
            fee_o = kalshi_taker_fee(oa)
            cost_o = oa + fee_o
            ev_o = ev_per_dollar(p, cost_o, 1.0)
            ev_o_nofee = ev_per_dollar(p, oa, 1.0)
            ev_o_nv = ev_per_dollar(m, cost_o, 1.0) if m is not None else None
            rec = {
                "event_id": r.get("g"), "player": r.get("player"), "market": r.get("market"),
                "line": r.get("line"), "model_p_over": p, "nv_over": m,
                "over_ask": oa, "under_ask": ua, "cost_over_allin": cost_o,
                "ev_model_over_ask": ev_o_nofee, "ev_model_over_allin": ev_o,
                "ev_nv_over_allin": ev_o_nv,
            }
            if ua is not None:
                fee_u = kalshi_taker_fee(ua)
                cost_u = ua + fee_u
                ev_u = ev_per_dollar(1 - p, cost_u, 1.0)
                ev_u_nofee = ev_per_dollar(1 - p, ua, 1.0)
                ev_u_nv = ev_per_dollar((1 - m) if m is not None else None, cost_u, 1.0)
                rec.update({
                    "cost_under_allin": cost_u,
                    "ev_model_under_ask": ev_u_nofee,
                    "ev_model_under_allin": ev_u,
                    "ev_nv_under_allin": ev_u_nv,
                })
            # selected side = side with higher model EV at all-in, if positive
            side = None
            ev_sel = None
            ev_sel_ask = None
            ev_sel_nv = None
            if rec.get("ev_model_over_allin") is not None and rec.get("ev_model_under_allin") is not None:
                if rec["ev_model_over_allin"] >= rec["ev_model_under_allin"]:
                    side, ev_sel, ev_sel_ask, ev_sel_nv = "over", rec["ev_model_over_allin"], rec["ev_model_over_ask"], rec["ev_nv_over_allin"]
                else:
                    side, ev_sel, ev_sel_ask, ev_sel_nv = "under", rec["ev_model_under_allin"], rec["ev_model_under_ask"], rec["ev_nv_under_allin"]
            rec["selected_side"] = side
            rec["ev_selected_allin"] = ev_sel
            rec["ev_selected_ask"] = ev_sel_ask
            rec["ev_selected_nv"] = ev_sel_nv
            rec["edge_vanishes"] = bool(
                ev_sel_ask is not None and ev_sel_ask > 0 and (ev_sel is None or ev_sel <= 0)
            )
            rec["model_edge_vs_nv_vanishes"] = bool(
                ev_sel is not None and ev_sel_nv is not None and ev_sel_ask is not None
                and ev_sel_ask > ev_sel_nv and ev_sel <= 0
            )
            rows.append(rec)

    def _mean(xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) / len(xs) if xs else None

    n = len(rows)
    pos_ask = sum(1 for r in rows if (r.get("ev_selected_ask") or -1) > 0)
    pos_allin = sum(1 for r in rows if (r.get("ev_selected_allin") or -1) > 0)
    vanish = sum(1 for r in rows if r.get("edge_vanishes"))
    pos_vs_nv_ask = sum(
        1 for r in rows
        if r.get("ev_selected_ask") is not None and r.get("ev_selected_nv") is not None
        and r["ev_selected_ask"] > r["ev_selected_nv"] and r["ev_selected_ask"] > 0
    )
    still_vs_nv = sum(
        1 for r in rows
        if r.get("ev_selected_allin") is not None and r.get("ev_selected_nv") is not None
        and r["ev_selected_allin"] > 0 and r["ev_selected_allin"] > (r["ev_selected_nv"] or 0)
    )
    return {
        "n": n,
        "mean_ev_selected_ask": _mean(r.get("ev_selected_ask") for r in rows),
        "mean_ev_selected_allin": _mean(r.get("ev_selected_allin") for r in rows),
        "mean_ev_selected_nv": _mean(r.get("ev_selected_nv") for r in rows),
        "n_positive_ev_at_ask_no_fee": pos_ask,
        "n_positive_ev_allin": pos_allin,
        "n_edge_vanishes_after_fee": vanish,
        "share_edge_vanishes_after_fee": (vanish / pos_ask) if pos_ask else None,
        "n_model_beats_nv_at_ask": pos_vs_nv_ask,
        "n_model_still_positive_vs_nv_allin": still_vs_nv,
        "note": (
            "Each row is one over/under market on the frozen Nov 10 pregame panel. "
            "p is the model over-probability, m is the no-vig (two-ask) over probability, "
            "prices are Kalshi asks. All-in adds the official taker fee. "
            "Selected side is the side with the higher model all-in EV (not a live bet)."
        ),
    }


def _mean(xs):
    xs = [x for x in xs if x is not None and isinstance(x, (int, float)) and math.isfinite(x)]
    return sum(xs) / len(xs) if xs else None


def summarize(tickets: list[dict], family: Optional[str] = None, pregame_only: bool = False) -> dict:
    rows = tickets
    if family:
        rows = [t for t in rows if t["family"] == family]
    if pregame_only:
        rows = [t for t in rows if not t.get("in_game")]
    ev_rows = [t for t in rows if t.get("ev_model_exec") is not None]
    vanish = [t for t in ev_rows if t.get("edge_vanishes")]
    pos_posted = [t for t in rows if (t.get("ev_model_posted") or -1) > 0]
    pos_exec = [t for t in ev_rows if (t.get("ev_model_exec") or -1) > 0]
    joint_beats = [
        t for t in ev_rows
        if t.get("model_joint") is not None and t.get("implied_exec") is not None
        and t["model_joint"] > t["implied_exec"]
    ]
    return {
        "n": len(rows),
        "n_with_exec_ev": len(ev_rows),
        "mean_ev_model_posted": _mean(t.get("ev_model_posted") for t in rows),
        "mean_ev_model_exec": _mean(t.get("ev_model_exec") for t in ev_rows),
        "mean_ev_nv_exec": _mean(t.get("ev_nv_exec") for t in rows),
        "n_positive_posted": len(pos_posted),
        "n_positive_exec": len(pos_exec),
        "n_edge_vanishes": len(vanish),
        "n_joint_beats_implied_exec": len(joint_beats),
        "vanishes_ids": [t["id"] for t in vanish][:20],
        "positive_exec_ids": [t["id"] for t in pos_exec][:20],
    }


def run() -> dict:
    RESULTS.mkdir(parents=True, exist_ok=True)
    paper = load_paper_tickets()
    kalshi = load_real_kalshi()
    dabble = load_dabble()
    locked = load_locked_panel_legs()
    tickets = paper + kalshi + dabble
    payload = {
        "schema": "audit_suite_ev_v1",
        "source_thread": "https://x.com/Rusty_Bill/status/2120266989541499028",
        "method": "4. The Expected Value Inspector",
        "model_modified": False,
        "definitions": {
            "ev_per_dollar": "p_hit * (gross_payout / stake) - 1, i.e. expected net per $1 risked",
            "posted": "product of pregame Kalshi asks, or the receipt's posted_ask_mult (no RFQ discount)",
            "exec": "all-in fill: contracts * yes_price + recorded fees, or estimated RFQ fraction for paper tickets with no quote",
            "no_vig": "two-sided proportional devig of yes/no asks where both were recorded; many combo legs are one-sided only",
            "dabble_rule": "App multipliers used only when a slip captured them. Public board decimals are not inferred into a payout.",
            "edge_vanishes": "Model EV at posted/ask was positive, but EV at all-in / RFQ fill is <= 0",
        },
        "summary_by_family": {
            "paper_trial": summarize(tickets, "paper_trial"),
            "real_kalshi_all": summarize(tickets, "real_kalshi"),
            "real_kalshi_pregame": summarize(tickets, "real_kalshi", pregame_only=True),
            "dabble_slip": summarize(tickets, "dabble_slip"),
            "dabble_ticket_log": summarize(tickets, "dabble_ticket_log"),
        },
        "locked_nov10_panel": locked,
        "tickets": tickets,
    }
    write_json(RESULTS / "ev.json", payload)
    return payload


if __name__ == "__main__":
    payload = run()
    print("EV inspector written to", RESULTS / "ev.json")
    for k, v in payload["summary_by_family"].items():
        print(f"  {k}: n={v['n']} exec_ev={v['n_with_exec_ev']} mean_exec={v['mean_ev_model_exec']} "
              f"pos_posted={v['n_positive_posted']} pos_exec={v['n_positive_exec']} vanishes={v['n_edge_vanishes']} "
              f"joint_beats={v['n_joint_beats_implied_exec']}")
    loc = payload["locked_nov10_panel"]
    print(f"  locked panel: n={loc.get('n')} mean_allin={loc.get('mean_ev_selected_allin')} "
          f"pos_ask={loc.get('n_positive_ev_at_ask_no_fee')} pos_allin={loc.get('n_positive_ev_allin')} "
          f"vanishes={loc.get('n_edge_vanishes_after_fee')}")
