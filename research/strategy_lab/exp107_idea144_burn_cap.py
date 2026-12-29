#!/usr/bin/env python3
"""Exp 107 — IDEA-144 expected-burn cap + high-payout cal_EV_filled floor.

PREREGISTERED (declared before any confirmation-window computation).
PAPER ONLY. Read-only on data/real_kalshi_combos.jsonl and data/real_bets receipts.
No builder/placer change. Exploratory / unregistered (8 preregs remain open).

Claims to verify (Dec 1 stored cal_EV_filled, not used to pick the rule):
  T1a/T2a/T3a = 0.982 / 0.979 / 0.982
  H50/H100/H250b = 0.699 / 0.574 / 0.461
Independent recompute: prod(cal_p) * filled_allin_mult (T tickets: allin_mult
when filled_allin_mult is absent). Stored 3-dp values may be truncated, not rounded.

Rule (frozen a priori from IDEAS.md Run 42; NOT fit on Nov 28-29 or Dec 1):
  - High-payout tickets are allowed only if cal_EV_filled >= 0.90.
  - After the floor, if a slate's summed expected burn > $0.15, drop the
    highest-expected-burn remaining ticket until under the cap or one ticket
    remains. Always keep >= 1 ticket per slate (forced $1 parlay constraint).
  - Expected burn := stake * (1 - ev). Judge on expected burn, not small-n PnL.
  - Success: on the confirmation window, blocked expected burn >= 50% of that
    window's total expected burn, and every slate keeps >= 1 ticket.

Windows (America/Los_Angeles):
  CONFIRM (only window that may inform a verdict on the cap): 2026-11-20 .. 2026-11-27.
  BARRED from rule selection (shown separately): 2026-11-28, 2026-11-29.
  DESCRIPTIVE only (not used to pick): 2026-11-30, 2026-12-01.
  Dec 1 is the hypothesis-generating slate.

EV source hierarchy (first hit wins; family is recorded):
  cal:   stored cal_EV_filled / cal_EV / cal_joint * filled_allin_mult (or allin)
         or prod(cal_p or cal_use) * filled_allin_mult from receipt/legs.
  market: market_joint * all-in multiple (NOT cal_EV_filled).
  model:  model_joint or prod(model_p) * all-in multiple (NOT cal_EV_filled).
Formal confirmation requires the cal family. If cal coverage on CONFIRM is
too thin to score the cap, the verdict is INCONCLUSIVE and the missing field
is stated. market/model replays are exploratory only and cannot adopt the rule.

HP definition (predeclared): label/tag/source/id contains high-payout / hp_ /
high_payout / 50x / 100x / 250x / 400x / 500x / 750x / 800x / 1000x,
OR all-in multiple >= 50. Forced-attempt tickets with all-in multiple < 10
are not HP (T1a-style shorts).

Settlement join: event==settlement by ref_id in {id, tag, order_id} or ticker
match. A ticket WINS iff settlement.won is True (market result==yes is not
sufficient when the bet side is NO). Realized pnl from settlement.pnl when
present, else (payout or revenue) - stake if won else -stake.

IDEA-56 holdout line is printed on the verdict: date_min, date_max, n_days,
n_games. n_days < 14 = TOO SHORT.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
BETS = ROOT / "data/real_bets"
OUT = ROOT / "research/strategy_lab/exp107_idea144_results.json"

PT = ZoneInfo("America/Los_Angeles")
CONFIRM_LO = date(2026, 11, 20)
CONFIRM_HI = date(2026, 11, 27)
CAP = 0.15
HP_FLOOR = 0.90
SEED_NOTE = 144  # not used for fitting; rule is frozen

T_TAGS = {
    "dec01_forced_T1a_01a233fc": "T1a",
    "dec01_forced_T2a_01a233fb": "T2a",
    "dec01_forced_T3a_01a233fc": "T3a",
}
H_TAGS = {
    "dec01_hp_50x": "H50",
    "dec01_hp_100x": "H100",
    "dec01_hp_250x": "H250b",
}
CLAIMED = {
    "T1a": 0.982, "T2a": 0.979, "T3a": 0.982,
    "H50": 0.699, "H100": 0.574, "H250b": 0.461,
}


def _f(x):
    try:
        if x is None or x is False:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


def _prod(xs):
    p = 1.0
    n = 0
    for x in xs:
        v = _f(x)
        if v is None:
            return None
        p *= v
        n += 1
    return p if n else None


def parse_dt_pt(s):
    if not s:
        return None
    t = str(s).strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT)


def night_of(row, receipt=None):
    for src in (row, receipt or {}):
        for k in ("ts_pt", "placed_at_pt", "placed_at"):
            dt = parse_dt_pt(src.get(k))
            if dt:
                return dt.date()
    return None


def load_jsonl():
    orders, settles = [], []
    with JSONL.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("event") == "settlement":
                settles.append(r)
            else:
                orders.append(r)
    return orders, settles


def index_receipts():
    """Read data/real_bets/*receipt*.json once (flat directory, no recursive walk)."""
    by_name = {}
    by_tag = defaultdict(list)
    by_oid = {}
    by_market = {}
    files = sorted(p for p in BETS.iterdir() if p.is_file() and "receipt" in p.name.lower() and p.suffix == ".json")
    for p in files:
        try:
            d = json.load(p.open())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(d, dict):
            continue
        rec = {"_path": str(p.relative_to(ROOT)), **d}
        by_name[p.name] = rec
        tag = d.get("tag")
        if tag:
            by_tag[str(tag)].append(rec)
        for k in ("order_id", "orderId"):
            if d.get(k):
                by_oid[str(d[k])] = rec
        if isinstance(d.get("order"), dict) and d["order"].get("order_id"):
            by_oid[str(d["order"]["order_id"])] = rec
        mkt = d.get("market") or (d.get("rfq") or {}).get("market_ticker") if isinstance(d.get("rfq"), dict) else d.get("market")
        if mkt:
            by_market[str(mkt)] = rec
    return {"files": files, "by_name": by_name, "by_tag": dict(by_tag), "by_oid": by_oid, "by_market": by_market}


def match_receipt(order, idx):
    oid = order.get("order_id") or order.get("id")
    if oid and str(oid) in idx["by_oid"]:
        return idx["by_oid"][str(oid)]
    tag = order.get("tag")
    if tag and tag in idx["by_tag"] and len(idx["by_tag"][tag]) == 1:
        return idx["by_tag"][tag][0]
    ident = str(order.get("id") or "")
    if ident:
        # filename contains the ticket id stem
        hits = [r for name, r in idx["by_name"].items() if ident in name]
        if len(hits) == 1:
            return hits[0]
        # id kalshi_nov20_T1_20261120 vs receipt kalshi_nov20_T1_27leg_receipt_...
        stem = re.sub(r"_20\d{6}$", "", ident)
        hits = [r for name, r in idx["by_name"].items() if stem and stem in name]
        if len(hits) == 1:
            return hits[0]
    lf = order.get("legs_file") or ""
    if lf:
        base = Path(lf).name
        for suf in ("_legs.json", ".json"):
            if base.endswith(suf):
                base = base[: -len(suf)]
                break
        hits = [r for name, r in idx["by_name"].items() if base and base in name]
        if len(hits) == 1:
            return hits[0]
        # nov27 NBA files sometimes omit _legs in one of the names
        hits = [r for name, r in idx["by_name"].items() if base and base.replace("_legs", "") in name]
        if len(hits) == 1:
            return hits[0]
    mkt = order.get("market_ticker")
    if mkt and mkt in idx["by_market"]:
        return idx["by_market"][mkt]
    return None


def load_legs(order, receipt):
    legs = []
    if receipt and isinstance(receipt.get("legs"), list):
        legs = receipt["legs"]
    lf = order.get("legs_file")
    if not legs and lf:
        p = ROOT / lf if not str(lf).startswith("/") else Path(lf)
        if p.exists():
            try:
                raw = json.load(p.open())
            except (OSError, json.JSONDecodeError):
                raw = None
            if isinstance(raw, list):
                legs = raw
            elif isinstance(raw, dict):
                legs = raw.get("legs") or []
    if not legs and isinstance(order.get("legs"), list):
        legs = order["legs"]
    return legs or []


def allin_mult(order, receipt, stake):
    rec = receipt or {}
    # Prefer precise filled multiples: explicit filled field, then payout/stake,
    # and only then the 2-decimal allin_mult display field.
    for src in (rec, order):
        for k in ("filled_allin_mult", "payout_multiple_allin"):
            v = _f(src.get(k))
            if v and v > 0:
                return v
    payout = _f((rec or {}).get("payout_if_win") or (rec or {}).get("max_payout") or (order or {}).get("max_payout"))
    if payout and stake and stake > 0:
        return payout / stake
    for src in (rec, order):
        for k in ("allin_mult", "mult_all_in", "multiplier"):
            v = _f(src.get(k))
            if v and v > 0:
                return v
    return None


def ev_from_sources(order, receipt, legs, stake):
    """Return (ev, family, src, details)."""
    rec = receipt or {}
    details = {}
    # 1) stored / receipt cal_EV_filled
    for src, label in ((order, "order"), (rec, "receipt")):
        v = _f(src.get("cal_EV_filled"))
        if v is not None:
            return v, "cal", f"{label}.cal_EV_filled", details
    # 2) cal_joint * filled / all-in multiple
    mult = allin_mult(order, rec, stake)
    details["allin_mult"] = mult
    for src, label in ((order, "order"), (rec, "receipt")):
        cj = _f(src.get("cal_joint") or src.get("cal_joint_p"))
        if cj is not None and mult:
            ev = cj * _f(src.get("filled_allin_mult") or src.get("payout_multiple_allin") or src.get("allin_mult") or src.get("mult_all_in") or mult)
            return ev, "cal", f"{label}.cal_joint*allin_mult", details
        v = _f(src.get("cal_EV") or src.get("cal_EV_quote"))
        if v is not None:
            return v, "cal", f"{label}.cal_EV", details
    # 3) prod(cal_p) * mult from legs
    cal_ps = []
    for lg in legs:
        if not isinstance(lg, dict):
            continue
        cp = _f(lg.get("cal_p") or lg.get("cal_use") or lg.get("p_cal"))
        # only count as cal if explicitly calibrated; p_method raw-uncalibrated is not cal
        if cp is not None:
            cal_ps.append(cp)
    if legs and len(cal_ps) == len(legs) and mult:
        ev = _prod(cal_ps) * mult
        if ev is not None:
            details["n_cal_p"] = len(cal_ps)
            return ev, "cal", "prod(cal_p)*allin_mult", details
    # 4) market_joint * mult
    for src, label in ((rec, "receipt"), (order, "order")):
        mj = _f(src.get("market_joint") or src.get("ask_joint") or src.get("prod_ask"))
        if mj is not None and mult:
            return mj * mult, "market", f"{label}.market_joint*allin_mult", details
    # 5) model_joint * mult
    for src, label in ((rec, "receipt"), (order, "order")):
        md = _f(src.get("model_joint") or src.get("joint_model") or src.get("model_joint_p"))
        if md is not None and mult:
            return md * mult, "model", f"{label}.model_joint*allin_mult", details
    model_ps = []
    for lg in legs:
        if not isinstance(lg, dict):
            continue
        mp = _f(lg.get("model_p") or lg.get("p") or lg.get("raw_p"))
        if mp is not None:
            model_ps.append(mp)
    if legs and len(model_ps) == len(legs) and mult:
        ev = _prod(model_ps) * mult
        if ev is not None:
            details["n_model_p"] = len(model_ps)
            return ev, "model", "prod(model_p)*allin_mult", details
    return None, None, None, details


def is_hp(order, receipt, mult, label_blob):
    blob = " ".join(
        str(x or "")
        for x in (
            order.get("label"),
            order.get("tag"),
            order.get("source"),
            order.get("id"),
            order.get("note"),
            (receipt or {}).get("label"),
            (receipt or {}).get("tag"),
            (receipt or {}).get("source"),
            (receipt or {}).get("target_multiple"),
            label_blob,
        )
    ).lower()
    if re.search(r"forced attempt(?!/high-payout)", blob) and (mult is None or mult < 10):
        return False
    if re.search(r"high[-_ ]?payout|\bhp[_-]|\bhp\d|50x|100x|250x|400x|500x|750x|800x|1000x", blob):
        return True
    if "forced attempt/high-payout" in blob or "high-payout" in blob:
        return True
    if mult is not None and mult >= 50:
        return True
    return False


def join_settlement(order, settles_by_ref, settles_by_ticker):
    for k in (order.get("id"), order.get("tag"), order.get("order_id")):
        if k and k in settles_by_ref:
            return settles_by_ref[k]
    mkt = order.get("market_ticker")
    if mkt and mkt in settles_by_ticker:
        return settles_by_ticker[mkt]
    return None


def realized(order, settle, stake):
    if not settle:
        return None, None  # pnl, won
    won = settle.get("won") is True
    if settle.get("pnl") is not None:
        return _f(settle["pnl"]), won
    payout = _f(settle.get("payout") if settle.get("payout") is not None else settle.get("revenue"))
    if won:
        return (payout - stake if payout is not None and stake is not None else None), True
    # settled loss
    if settle.get("result") is not None or settle.get("won") is False:
        return (-stake if stake is not None else None), False
    return None, None


def window_of(d):
    if d is None:
        return "undated"
    if CONFIRM_LO <= d <= CONFIRM_HI:
        return "confirm"
    if d == date(2026, 11, 28):
        return "barred_nov28"
    if d == date(2026, 11, 29):
        return "barred_nov29"
    if d == date(2026, 11, 30):
        return "holdout_nov30"
    if d == date(2026, 12, 1):
        return "descriptive_dec01"
    if d >= date(2026, 11, 20):
        return "other_post_nov20"
    return "pre_nov20"


def apply_rule(tickets, ev_key):
    """Apply HP floor then $0.15 cap. tickets is a list of dicts for one slate."""
    kept = []
    blocked = []
    for t in tickets:
        ev = t.get(ev_key)
        if ev is None:
            # cannot apply EV rules; keep (do not invent EV) and mark
            t = dict(t, rule_note="no_ev_kept")
            kept.append(t)
            continue
        if t["is_hp"] and ev < HP_FLOOR:
            blocked.append(dict(t, block_reason="hp_floor"))
        else:
            kept.append(t)
    # If floor removed everyone, restore the lowest-burn ticket so slate is non-empty
    if not kept and tickets:
        # prefer tickets with ev; lowest expected burn
        def burn(t):
            ev = t.get(ev_key)
            st = t["stake"] or 0
            return st * (1 - ev) if ev is not None else 1e9

        restore = min(blocked or tickets, key=burn)
        blocked = [t for t in blocked if t["key"] != restore["key"]]
        kept.append(dict(restore, block_reason=None, rule_note="restored_last_ticket"))
    # Cap: drop highest burn until under CAP or one remains
    def eb(t):
        ev = t.get(ev_key)
        st = t["stake"] or 0
        return st * (1 - ev) if ev is not None else 0.0

    while len(kept) > 1 and sum(eb(t) for t in kept) > CAP:
        kept.sort(key=lambda t: (eb(t), t["key"]))
        drop = kept.pop()  # highest burn
        blocked.append(dict(drop, block_reason="burn_cap"))
    return kept, blocked


def summarize(tickets, kept, blocked, ev_key):
    def ssum(xs, k):
        return float(sum((t.get(k) or 0) for t in xs))

    def eb(t):
        ev = t.get(ev_key)
        st = t.get("stake") or 0
        return st * (1 - ev) if ev is not None else None

    tot_eb = [eb(t) for t in tickets]
    blk_eb = [eb(t) for t in blocked]
    keep_eb = [eb(t) for t in kept]
    def _sum_known(xs):
        vs = [v for v in xs if v is not None]
        return float(sum(vs)), len(vs)

    tot_sum, tot_n = _sum_known(tot_eb)
    blk_sum, blk_n = _sum_known(blk_eb)
    keep_sum, keep_n = _sum_known(keep_eb)
    wins_all = [t for t in tickets if t.get("won") is True]
    wins_blk = [t for t in blocked if t.get("won") is True]
    wins_keep = [t for t in kept if t.get("won") is True]
    settled = [t for t in tickets if t.get("settled")]
    out = {
        "n_tickets": len(tickets),
        "n_with_ev": sum(1 for t in tickets if t.get(ev_key) is not None),
        "n_kept": len(kept),
        "n_blocked": len(blocked),
        "n_settled": len(settled),
        "n_unsettled": len(tickets) - len(settled),
        "expected_burn_total": round(tot_sum, 6),
        "expected_burn_blocked": round(blk_sum, 6),
        "expected_burn_kept": round(keep_sum, 6),
        "expected_burn_block_share": (round(blk_sum / tot_sum, 6) if tot_sum else None),
        "success_block_ge_50pct": (blk_sum >= 0.50 * tot_sum) if tot_sum else None,
        "all_slates_kept_ge1": None,  # filled by caller
        "stake_total": round(ssum(tickets, "stake"), 6),
        "stake_blocked": round(ssum(blocked, "stake"), 6),
        "stake_kept": round(ssum(kept, "stake"), 6),
        "realized_pnl_settled": round(sum((t["pnl"] or 0) for t in settled), 6),
        "realized_pnl_blocked_settled": round(sum((t["pnl"] or 0) for t in blocked if t.get("settled")), 6),
        "realized_pnl_kept_settled": round(sum((t["pnl"] or 0) for t in kept if t.get("settled")), 6),
        "n_wins": len(wins_all),
        "n_wins_removed": len(wins_blk),
        "wins_removed": [
            {"key": t["key"], "night": str(t["night"]), "pnl": t.get("pnl"), "ev": t.get(ev_key), "reason": t.get("block_reason")}
            for t in wins_blk
        ],
        "n_wins_kept": len(wins_keep),
        "block_reasons": {},
    }
    from collections import Counter
    out["block_reasons"] = dict(Counter(t.get("block_reason") for t in blocked))
    return out


def ticket_games(order, receipt, legs):
    games = set()
    for src in (order, receipt or {}):
        g = src.get("games")
        if isinstance(g, list):
            for x in g:
                if isinstance(x, str):
                    games.add(x)
                elif isinstance(x, dict) and x.get("game"):
                    games.add(str(x["game"]))
    for lg in legs:
        if isinstance(lg, dict) and lg.get("game"):
            games.add(str(lg["game"]))
    return sorted(games)


def verify_dec01_claims(tickets):
    rows = []
    for t in tickets:
        lab = t.get("short_label")
        if lab not in CLAIMED:
            for ident, name in {**T_TAGS, **H_TAGS}.items():
                blob = " ".join(str(t.get(k) or "") for k in ("key", "id", "tag", "label", "short_label"))
                if ident in blob or name in (t.get("short_label"), t.get("key"), t.get("tag")):
                    lab = name
                    break
        if lab not in CLAIMED:
            continue
        stored = t.get("stored_cal_EV_filled")
        recomputed = t.get("recomputed_cal")
        claimed = CLAIMED[lab]
        stored_ok = stored is not None and abs(stored - claimed) < 1e-3 + 1e-12
        # 3dp truncation vs rounding: stored may equal floor(recomputed, 3)
        note = None
        if recomputed is not None and stored is not None:
            trunc = math.floor(recomputed * 1000 + 1e-12) / 1000
            rnd = round(recomputed, 3)
            if abs(stored - rnd) < 1e-9 + 1e-12:
                note = "stored matches 3dp rounding of prod(cal_p)*(payout_if_win/stake or filled_allin_mult)"
            elif abs(stored - trunc) < 1e-9:
                note = "stored is 3dp truncation of prod(cal_p)*filled all-in multiple"
            else:
                note = f"abs(stored-recomputed)={abs(stored-recomputed):.6f}"
        rows.append({
            "label": lab,
            "claimed": claimed,
            "stored_cal_EV_filled": stored,
            "recomputed_prod_cal_p_x_allin": recomputed,
            "stored_matches_claimed": stored_ok,
            "note": note,
            "won": t.get("won"),
            "settled": t.get("settled"),
            "pnl": t.get("pnl"),
            "stake": t.get("stake"),
            "is_hp": t["is_hp"],
        })
    return rows


def recompute_cal_from_legs(legs, order, receipt, stake):
    cal_ps = []
    for lg in legs:
        if not isinstance(lg, dict):
            return None
        cp = _f(lg.get("cal_p") or lg.get("cal_use"))
        if cp is None:
            return None
        cal_ps.append(cp)
    if len(cal_ps) != len(legs) or not legs:
        return None
    rec = receipt or {}
    # prefer filled_allin_mult
    mult = _f(rec.get("filled_allin_mult") or rec.get("payout_multiple_allin"))
    if mult is None:
        # T tickets: allin_mult
        mult = allin_mult(order, rec, stake)
    pj = _prod(cal_ps)
    if pj is None or not mult:
        return None
    return pj * mult


def idea56(tickets):
    nights = sorted({t["night"] for t in tickets if t.get("night")})
    games = set()
    for t in tickets:
        for g in t.get("games") or []:
            games.add(g)
    return {
        "date_min": str(nights[0]) if nights else None,
        "date_max": str(nights[-1]) if nights else None,
        "n_days": len(nights),
        "n_games": len(games),
        "too_short": len(nights) < 14,
        "nights": [str(d) for d in nights],
    }


def main():
    orders, settles = load_jsonl()
    idx = index_receipts()
    settles_by_ref = {}
    settles_by_ticker = {}
    for s in settles:
        if s.get("ref_id"):
            settles_by_ref[s["ref_id"]] = s
        if s.get("ticker"):
            settles_by_ticker[s["ticker"]] = s

    tickets = []
    for o in orders:
        rec = match_receipt(o, idx)
        night = night_of(o, rec)
        if night is None or night < CONFIRM_LO:
            continue
        legs = load_legs(o, rec)
        stake = _f(o.get("stake_allin") or o.get("stake"))
        if stake is None and rec is not None:
            stake = _f(rec.get("stake_allin") or rec.get("stake") or rec.get("est_allin"))
        if not stake or stake <= 0:
            continue
        ev, family, src, det = ev_from_sources(o, rec, legs, stake)
        mult = allin_mult(o, rec, stake)
        # short label for Dec 1
        short = None
        blob_id = o.get("id") or o.get("tag") or ""
        for ident, name in {**T_TAGS, **H_TAGS}.items():
            if ident == blob_id or ident in str(blob_id):
                short = name
        if o.get("tag") in CLAIMED:
            short = o.get("tag")
        if o.get("ticket") in CLAIMED:
            short = o.get("ticket")
        if short is None and rec and rec.get("ticket") in CLAIMED:
            short = rec.get("ticket")
        ishp = is_hp(o, rec, mult, short or "")
        settle = join_settlement(o, settles_by_ref, settles_by_ticker)
        pnl, won = realized(o, settle, stake)
        stored_cal = _f(o.get("cal_EV_filled") or (rec or {}).get("cal_EV_filled"))
        recomputed = recompute_cal_from_legs(legs, o, rec, stake)
        key = str(o.get("id") or o.get("tag") or o.get("order_id") or o.get("market_ticker") or f"anon_{len(tickets)}")
        t = {
            "key": key,
            "id": o.get("id"),
            "tag": o.get("tag"),
            "label": o.get("label"),
            "source": o.get("source"),
            "short_label": short,
            "night": night,
            "window": window_of(night),
            "stake": stake,
            "allin_mult": mult,
            "is_hp": ishp,
            "ev": ev,
            "ev_family": family,
            "ev_src": src,
            "stored_cal_EV_filled": stored_cal,
            "recomputed_cal": recomputed,
            "settled": bool(settle),
            "won": won,
            "pnl": pnl,
            "result": (settle or {}).get("result"),
            "games": ticket_games(o, rec, legs),
            "n_legs": len(legs) or o.get("n_legs"),
            "receipt": None if rec is None else rec.get("_path"),
            "ev_details": det,
        }
        tickets.append(t)

    # Split EV keys for formal vs exploratory: ev_cal only when family==cal
    for t in tickets:
        t["ev_cal"] = t["ev"] if t["ev_family"] == "cal" else None
        t["ev_any"] = t["ev"]  # best available, mixed families — exploratory
        # market-or-cal: prefer cal, else market (skip pure model)
        if t["ev_family"] == "cal":
            t["ev_cal_or_market"] = t["ev"]
        elif t["ev_family"] == "market":
            t["ev_cal_or_market"] = t["ev"]
        else:
            t["ev_cal_or_market"] = None

    dec01 = [t for t in tickets if t["window"] == "descriptive_dec01"]
    claims = verify_dec01_claims(dec01)
    claims_ok = bool(claims) and all(r["stored_matches_claimed"] for r in claims)

    results_by_window = {}
    ev_keys = {
        "cal": "ev_cal",
        "cal_or_market_exploratory": "ev_cal_or_market",
        "any_ev_exploratory": "ev_any",
    }

    slates_detail = defaultdict(list)

    for ev_name, ev_key in ev_keys.items():
        by_window_tickets = defaultdict(list)
        for t in tickets:
            by_window_tickets[t["window"]].append(t)
        ev_block = {}
        for w, ts in by_window_tickets.items():
            by_slate = defaultdict(list)
            for t in ts:
                by_slate[t["night"]].append(t)
            all_kept, all_blocked = [], []
            slate_ok = True
            slate_rows = []
            for night, sl in sorted(by_slate.items(), key=lambda kv: kv[0]):
                kept, blocked = apply_rule(sl, ev_key)
                if len(kept) < 1:
                    slate_ok = False
                all_kept.extend(kept)
                all_blocked.extend(blocked)
                def eb_list(xs):
                    s = 0.0
                    n = 0
                    for t in xs:
                        ev = t.get(ev_key)
                        if ev is None:
                            continue
                        s += (t["stake"] or 0) * (1 - ev)
                        n += 1
                    return s, n
                te, tn = eb_list(sl)
                be, bn = eb_list(blocked)
                row = {
                    "night": str(night),
                    "n": len(sl),
                    "n_with_ev": tn,
                    "n_kept": len(kept),
                    "n_blocked": len(blocked),
                    "expected_burn_total": round(te, 6),
                    "expected_burn_blocked": round(be, 6),
                    "kept_keys": [t["key"] for t in kept],
                    "blocked": [{"key": t["key"], "reason": t.get("block_reason"), "ev": t.get(ev_key), "stake": t["stake"], "won": t.get("won"), "pnl": t.get("pnl"), "is_hp": t["is_hp"]} for t in blocked],
                }
                slate_rows.append(row)
                if ev_name == "cal":
                    slates_detail[w].append(row)
            summ = summarize(ts, all_kept, all_blocked, ev_key)
            summ["all_slates_kept_ge1"] = slate_ok and all(r["n_kept"] >= 1 for r in slate_rows)
            summ["n_slates"] = len(slate_rows)
            summ["success"] = bool(
                summ["success_block_ge_50pct"] and summ["all_slates_kept_ge1"] and summ["n_with_ev"] == summ["n_tickets"]
            )
            # Do not claim success if some tickets lack this EV family
            if summ["n_with_ev"] < summ["n_tickets"]:
                summ["success"] = False
                summ["coverage_gap"] = summ["n_tickets"] - summ["n_with_ev"]
            ev_block[w] = {"summary": summ, "slates": slate_rows}
        results_by_window[ev_name] = ev_block

    # Coverage table
    cov = []
    for t in tickets:
        cov.append({
            "key": t["key"],
            "night": str(t["night"]),
            "window": t["window"],
            "stake": t["stake"],
            "allin_mult": t["allin_mult"],
            "is_hp": t["is_hp"],
            "ev": t["ev"],
            "ev_family": t["ev_family"],
            "ev_src": t["ev_src"],
            "stored_cal_EV_filled": t["stored_cal_EV_filled"],
            "recomputed_cal": t["recomputed_cal"],
            "settled": t["settled"],
            "won": t["won"],
            "pnl": t["pnl"],
            "receipt": t["receipt"],
            "short_label": t["short_label"],
            "n_games": len(t["games"] or []),
        })

    confirm = [t for t in tickets if t["window"] == "confirm"]
    n_confirm_cal = sum(1 for t in confirm if t["ev_family"] == "cal")
    can_score_cal = n_confirm_cal == len(confirm) and len(confirm) > 0
    idea56_confirm = idea56(confirm)
    idea56_all = idea56(tickets)

    cal_confirm = results_by_window["cal"].get("confirm", {}).get("summary") or {}
    mkt_confirm = results_by_window["cal_or_market_exploratory"].get("confirm", {}).get("summary") or {}
    dec01_cal = results_by_window["cal"].get("descriptive_dec01", {}).get("summary") or {}

    if can_score_cal:
        if idea56_confirm["too_short"]:
            verdict = "INCONCLUSIVE"
            conf = "low"
            why = "Confirmation window is TOO SHORT (IDEA-56 n_days < 14)."
        elif cal_confirm.get("success"):
            verdict = "ALIVE"
            conf = "medium"
            why = "Cap+floor blocked >=50% of confirm expected burn with >=1 ticket kept on every slate, on cal_EV."
        else:
            # formally scored and failed
            share = cal_confirm.get("expected_burn_block_share")
            if share is not None and share < 0.50:
                verdict = "DEAD"
                conf = "medium"
                why = f"Confirm-window blocked expected-burn share is {share}, below the 50% success bar, on cal_EV."
            else:
                verdict = "INCONCLUSIVE"
                conf = "low"
                why = "cal_EV confirmation ran but did not meet the predeclared success rule."
    else:
        verdict = "INCONCLUSIVE"
        conf = "high"
        why = (
            f"Cannot formally score the cap on cal_EV_filled in the confirmation window "
            f"(Nov 20-27): {n_confirm_cal}/{len(confirm)} tickets have a cal-family EV "
            f"(cal_EV_filled, cal_joint, or prod(cal_p)). Pre-Dec 1 receipts/legs typically "
            f"store only market_joint/model_joint or raw-uncalibrated p, not cal_p. "
            f"Dec 1 claims are verified separately and are NOT used to pick the rule. "
            f"market/model replays below are exploratory only."
        )

    payload = {
        "exp": 107,
        "idea": "IDEA-144",
        "title": "per-slate $0.15 expected-burn cap + HP cal_EV_filled >= 0.90 floor",
        "prereg": "exploratory/unregistered (8 preregs remain open; no new prereg opened)",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "rule": {
            "cap_usd": CAP,
            "hp_floor": HP_FLOOR,
            "keep_at_least_one_per_slate": True,
            "success": "blocked expected burn >= 50% of total on CONFIRM, every slate keeps >=1 ticket",
            "confirm_window": "2026-11-20..2026-11-27",
            "excluded_from_rule_selection": ["2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01"],
        },
        "n_jsonl_orders_scored": len(tickets),
        "n_receipts_indexed": len(idx["by_name"]),
        "dec01_cal_EV_filled_verification": {
            "claimed": CLAIMED,
            "rows": claims,
            "all_stored_match_claimed": claims_ok,
        },
        "coverage": {
            "confirm_n": len(confirm),
            "confirm_n_cal": n_confirm_cal,
            "confirm_n_market": sum(1 for t in confirm if t["ev_family"] == "market"),
            "confirm_n_model": sum(1 for t in confirm if t["ev_family"] == "model"),
            "confirm_n_none": sum(1 for t in confirm if t["ev_family"] is None),
            "by_window_family": {},
        },
        "idea56_confirm": idea56_confirm,
        "idea56_all_nov20plus": idea56_all,
        "verdict": verdict,
        "confidence": conf,
        "verdict_reason": why,
        "results": results_by_window,
        "tickets": cov,
    }
    # coverage by window x family
    from collections import Counter
    cc = defaultdict(Counter)
    for t in tickets:
        cc[t["window"]][t["ev_family"] or "none"] += 1
    payload["coverage"]["by_window_family"] = {w: dict(c) for w, c in cc.items()}

    OUT.write_text(json.dumps(payload, indent=2, default=str) + "\n")

    # stdout report
    print("=" * 72)
    print("EXP 107  IDEA-144  expected-burn cap + HP floor")
    print("=" * 72)
    print("IDEA-56 confirm:", json.dumps(idea56_confirm))
    print("IDEA-56 all Nov20+:", json.dumps({k: idea56_all[k] for k in ("date_min", "date_max", "n_days", "n_games", "too_short")}))
    print(f"VERDICT {verdict}  confidence={conf}")
    print(why)
    print()
    print("Dec 1 cal_EV_filled verification (descriptive, not used to pick):")
    print("  all_stored_match_claimed:", claims_ok)
    for r in claims:
        print(" ", r)
    print()
    print(f"CONFIRM coverage: {len(confirm)} tickets, cal={n_confirm_cal}, "
          f"market={payload['coverage']['confirm_n_market']}, "
          f"model={payload['coverage']['confirm_n_model']}, "
          f"none={payload['coverage']['confirm_n_none']}")
    for ev_name in ev_keys:
        print(f"\n--- replay ev={ev_name} ---")
        for w in ("confirm", "barred_nov28", "barred_nov29", "holdout_nov30", "descriptive_dec01"):
            block = results_by_window[ev_name].get(w)
            if not block:
                print(f"  {w}: (no tickets)")
                continue
            s = block["summary"]
            print(
                f"  {w}: n={s['n_tickets']} with_ev={s['n_with_ev']} kept={s['n_kept']} blocked={s['n_blocked']} "
                f"eb_total={s['expected_burn_total']} eb_blocked={s['expected_burn_blocked']} "
                f"share={s['expected_burn_block_share']} success_flag={s['success']} "
                f"realized_blocked={s['realized_pnl_blocked_settled']} realized_kept={s['realized_pnl_kept_settled']} "
                f"wins_removed={s['n_wins_removed']} {s['wins_removed']} reasons={s['block_reasons']}"
            )
    print("wrote", OUT)


if __name__ == "__main__":
    main()
