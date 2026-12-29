#!/usr/bin/env python3
"""CLA-273 recipe audit engine: Python port of the three jq stages.

NOT EXECUTED. The research runner refused every form of Python on 2026-12-27, so this file
has never been run. The jq stages beside it (stage_a_leg_audit.jq, stage_b_ticket_audit.jq,
stage_c_sixteen_set.jq) are the executed reference; tests/ holds their outputs as goldens.
First run once Python is available:

    python3 -m unittest test_recipe_audit_engine -v        # from this folder

Research / shadow only. Reads leg dicts, returns audit rows. Places nothing, opens no
database, sends no RFQ. Stakes are dollars and are recorded, never sized.

Stages
  leg_row(leg)                 -> cla273.recipe_audit.leg.v1     (stage A)
  ticket_rows(leg_rows)        -> cla273.recipe_audit.ticket.v1  (stage B)
  sixteen_sets(leg_rows, cfgs) -> cla273.sixteen_set.v1          (stage C)
  set_to_ticket_legs(set_row, leg_rows, stake_usd) -> ticket legs for stage B

Input leg dict (all values known before placement):
  ticker, side, sport, market, player, thr, game, tip, lt (quote time), ask, bid, cal_p
  optional: venue ("kalshi" default, or "dabble"), twin_ask, twin_bid (standard twin of a
  *PROT series), table_p (walk-forward table or engine probability), ask_only (ledger rows
  with no bid), p_used (probability a builder actually used), is_player_prop, slate,
  ticket_id, stake_usd, posted_multiplier, result (1, 0 or None).
"""
import argparse
import json
import math
import sys

LEG_SCHEMA = "cla273.recipe_audit.leg.v1"
TICKET_SCHEMA = "cla273.recipe_audit.ticket.v1"
SET_SCHEMA = "cla273.sixteen_set.v1"

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
SPORT_ALIAS = {"cbb": "ncaab", "cfb": "ncaaf"}
# Standard series that have a *PROT twin (GB-145 series table, 2026-12-26 snapshot).
PROT_BASE = (
    "KXNBA2D", "KXNBA3D", "KXNBA3PT", "KXNBAAST", "KXNBABLK", "KXNBAPRA", "KXNBAPTS",
    "KXNBAREB", "KXNBASTL", "KXNBASTOCK", "KXNFLPASSINT", "KXNFLPASSTDS", "KXNFLPASSYDS",
    "KXNFLREC", "KXNFLRECYDS", "KXNFLRRYDS", "KXNFLRSHYDS", "KXNFLTD",
)

WIDTH_CAP = 0.0501         # a mid is trusted only on quotes 5c wide or tighter
OVER_ANCHOR = 0.050000001  # flag when cal_p exceeds the anchor by more than 5 points
SHARP_AT, SHARP_TO = 0.97, 0.999
CLIP_AT = 0.95             # fallback cap when a leg has no anchor
ASK_PX_HAIRCUT = 0.01      # ledger rows without a bid: anchor proxy = ask - 1c
RATIO_FLAG = 1.5           # A1
N_OVER_FLAG = 4            # A1
ANCHORED_SRC = ("mid", "twin_mid", "table")  # sources the set selector accepts
EPS = 0.000000001


def _rnd(x, n):
    """Round half away from zero, as jq's round does."""
    if x is None:
        return None
    y = x * (10 ** n)
    r = math.floor(abs(y) + 0.5)
    return (r if y >= 0 else -r) / (10 ** n)


def _okp(x):
    return x is not None and 0 < x < 1


def mid_of(ask, bid):
    """Own-side mid; None when one-sided, crossed, at 100c, or wider than 5c."""
    if not _okp(ask) or bid is None or bid <= 0 or bid > ask or (ask - bid) > WIDTH_CAP:
        return None
    return (ask + bid) / 2.0


def sharpen_breakeven(mean_q, sharp_to=SHARP_TO):
    """Hit rate above which moving mean_q up to sharp_to lowers the Brier score."""
    return (mean_q + sharp_to) / 2.0


def leg_row(x):
    """Stage A. One audited leg row."""
    tk = x.get("ticker") or ""
    series = tk.split("-")[0]
    is_prot = series.endswith("PROT")
    base = series[:-4] if is_prot else series
    sp = (x.get("sport") or "").lower()
    sp = SPORT_ALIAS.get(sp, sp)
    sd = (x.get("side") or "").lower()
    if x.get("is_player_prop") is not None:
        prop = x["is_player_prop"]
    else:
        prop = (x.get("player") is not None) or str(x.get("market") or "").startswith("player_")
    venue = x.get("venue") or "kalshi"
    ask, bid = x.get("ask"), x.get("bid")
    own = mid_of(ask, bid)
    twin = mid_of(x.get("twin_ask"), x.get("twin_bid"))

    if is_prot and twin is not None:
        pa, src = twin, "twin_mid"
    elif is_prot and own is not None:
        pa, src = own, "prot_mid"
    elif own is not None:
        pa, src = own, "mid"
    elif _okp(x.get("table_p")):
        pa, src = x["table_p"], "table"
    elif x.get("ask_only") is True and _okp(ask) and ask > 0.02:
        pa, src = ask - ASK_PX_HAIRCUT, "ask_px"
    else:
        pa, src = None, "none"

    c = x.get("cal_p") if _okp(x.get("cal_p")) else None
    if pa is not None:
        pl, pl_src = pa, src
    elif c is not None:
        pl, pl_src = min(c, CLIP_AT), "model_cap95"
    else:
        pl, pl_src = None, "none"

    over = c is not None and pa is not None and (c - pa) > OVER_ANCHOR
    f97 = c is not None and c >= SHARP_AT and (pa is None or pa < SHARP_AT)
    sources = [v for v in (c, pa) if v is not None]
    src_max = max(sources) if sources else None
    p_used = x.get("p_used")
    a3 = p_used is not None and src_max is not None and p_used > src_max + EPS
    scope = sp in CORE_SPORTS

    if prop and sd == "yes" and venue == "kalshi":
        if is_prot:
            route = "IS_PROT"
        elif base in PROT_BASE:
            route = "ROUTE_PROT_TWIN"
        else:
            route = "NO_PROT_TWIN"
    else:
        route = "NOT_REQUIRED"
    ktk = (series + "PROT" + tk[len(series):]) if route == "ROUTE_PROT_TWIN" else tk

    tip = x.get("tip")
    slate = x.get("slate")
    if slate is None:
        slate = tip[0:10] if tip is not None else None
    game = x.get("game")
    player = x.get("player")
    market = x.get("market")
    unit_tail = player if player is not None else (market if market is not None else base)
    return {
        "schema": LEG_SCHEMA,
        "id": x.get("id"),
        "ticket_id": x.get("ticket_id"),
        "stake_usd": x.get("stake_usd"),
        "posted_multiplier": x.get("posted_multiplier"),
        "slate": slate,
        "venue": venue,
        "leg": x.get("leg"),
        "ticker": tk,
        "series": series,
        "side": sd,
        "sport": sp,
        "market": market,
        "player": player,
        "thr": x.get("thr"),
        "game": game,
        "tip": tip,
        "quote_ts": x.get("lt"),
        "ask": ask,
        "bid": bid,
        "width": _rnd(ask - bid, 4) if ask is not None and bid is not None else None,
        "cal_p": c,
        "model_p": x.get("model_p"),
        "p_anchor": _rnd(pa, 6),
        "anchor_src": src,
        "p_leg": _rnd(pl, 6),
        "p_leg_src": pl_src,
        "p_clip95": None if c is None else min(c, CLIP_AT),
        "p_sharp97": None if c is None else (SHARP_TO if c >= SHARP_AT else c),
        "p_blend80": None if c is None or pa is None else _rnd(0.8 * c + 0.2 * pa, 6),
        "d_model_anchor": None if c is None or pa is None else _rnd(c - pa, 6),
        "flag_over_anchor_5pp": over,
        "flag_97_unanchored": f97,
        "flag_sharpen_violation": a3,
        "scope_ok": scope,
        "is_player_prop": prop,
        "is_prot": is_prot,
        "prot_route": route,
        "kalshi_ticker": ktk if venue == "kalshi" else None,
        "kalshi_ok": venue == "kalshi" and scope and route != "NO_PROT_TWIN" and pl is not None,
        "unit": (game or "") + "|" + unit_tail,
        "ladder": (game or "") + "|" + (player or "") + "|" + (market if market is not None else base) + "|" + sd,
        "result": x.get("result"),
        "graded_ts_utc": x.get("graded_ts_utc"),
    }


def _joint(values):
    return math.exp(sum(math.log(v) for v in values))


def _ticket_key(tid):
    # jq group_by order: null sorts before strings.
    return (0, "") if tid is None else (1, tid)


def ticket_rows(leg_rows):
    """Stage B. One audit row per ticket_id, in jq group_by order."""
    groups = {}
    for r in leg_rows:
        groups.setdefault(r.get("ticket_id"), []).append(r)
    out = []
    for tid in sorted(groups, key=_ticket_key):
        legs = groups[tid]
        h = legs[0]
        n = len(legs)
        venue = h.get("venue") or "kalshi"
        jc = None if any(r["cal_p"] is None for r in legs) else _joint([r["cal_p"] for r in legs])
        jl = None if any(r["p_leg"] is None for r in legs) else _joint([r["p_leg"] for r in legs])
        ja = None if any(r["p_anchor"] is None for r in legs) else _joint([r["p_anchor"] for r in legs])
        ratio = jc / jl if jc is not None and jl is not None else None
        n_over = sum(1 for r in legs if r["flag_over_anchor_5pp"])
        n97 = sum(1 for r in legs if r["flag_97_unanchored"])
        na3 = sum(1 for r in legs if r["flag_sharpen_violation"])
        n_scope = sum(1 for r in legs if not r["scope_ok"])
        n_unprot = sum(1 for r in legs if r["prot_route"] in ("ROUTE_PROT_TWIN", "NO_PROT_TWIN"))
        n_un = sum(1 for r in legs if r["p_anchor"] is None)
        overclaim = (ratio is not None and ratio > RATIO_FLAG) or n_over >= N_OVER_FLAG
        fail = []
        if na3 > 0:
            fail.append("SHARPEN")
        if n_scope > 0:
            fail.append("SCOPE")
        if venue == "kalshi" and n_unprot > 0:
            fail.append("PROT")
        if venue == "dabble" and n != 16:
            fail.append("LEGCOUNT")
        if jl is None:
            fail.append("UNPRICED")
        stake = h.get("stake_usd") if h.get("stake_usd") is not None else 0
        mult = h.get("posted_multiplier")
        graded = [r for r in legs if r.get("result") is not None]
        miss = sum(1 for r in graded if r["result"] == 0)
        if len(graded) < n:
            tres = None
        else:
            tres = "won" if miss == 0 else "lost"
        eml = None if jl is None else sum(1 - r["p_leg"] for r in legs)
        emc = None if jc is None else sum(1 - r["cal_p"] for r in legs)
        sdl = None if jl is None else math.sqrt(sum(r["p_leg"] * (1 - r["p_leg"]) for r in legs))
        if tres is None:
            tag = None
        elif tres == "won":
            tag = "WON"
        elif overclaim:
            tag = "OVERCLAIM"
        elif eml is not None and miss >= 2 and (miss - eml) > 2 * sdl:
            tag = "EXCESS_MISS"
        else:
            tag = "AT_PRICE"
        out.append({
            "schema": TICKET_SCHEMA,
            "ticket_id": h.get("ticket_id"),
            "venue": venue,
            "slate": h.get("slate"),
            "n_legs": n,
            "n_games": len(set(r.get("game") for r in legs)),
            "stake_usd": stake,
            "posted_multiplier": mult,
            "joint_cal": _rnd(jc, 6),
            "joint_clip95": None if jc is None else _rnd(_joint([r["p_clip95"] for r in legs]), 6),
            "joint_sharp97": None if jc is None else _rnd(_joint([r["p_sharp97"] for r in legs]), 6),
            "joint_leg": _rnd(jl, 6),
            "joint_anchor": _rnd(ja, 6),
            "joint_ratio": _rnd(ratio, 4),
            "n_unanchored": n_un,
            "n_over_anchor_5pp": n_over,
            "n_97_unanchored": n97,
            "n_sharpen_violation": na3,
            "n_out_of_scope": n_scope,
            "n_yes_prop_unprotected": n_unprot,
            "exp_miss_model": _rnd(emc, 4),
            "exp_miss_leg": _rnd(eml, 4),
            "sd_miss_leg": _rnd(sdl, 4),
            "fair_payout_usd_model": None if jc is None else _rnd(stake / jc, 4),
            "fair_payout_usd_leg": None if jl is None else _rnd(stake / jl, 4),
            "posted_payout_usd": None if mult is None else _rnd(stake * mult, 4),
            "ev_usd_leg": None if mult is None or jl is None else _rnd(stake * mult * jl - stake, 4),
            "audit_overclaim": overclaim,
            "audit_fail": fail,
            "audit_verdict": "FAIL" if fail else ("WARN_OVERCLAIM" if overclaim else "PASS"),
            "n_graded": len(graded),
            "n_missed": None if not graded else miss,
            "ticket_result": tres,
            "miss_excess_model": None if tres is None or emc is None else _rnd(miss - emc, 4),
            "miss_excess_leg": None if tres is None or eml is None else _rnd(miss - eml, 4),
            "postmortem_tag": tag,
        })
    return out


_SET_LEG_KEYS = (
    "rank", "leg", "ticker", "kalshi_ticker", "sport", "player", "game", "side", "market", "thr",
    "p_leg", "anchor_src", "cal_p", "ask", "bid", "width", "prot_route",
    "flag_over_anchor_5pp", "flag_97_unanchored",
)


def sixteen_sets(leg_rows, cfgs=None):
    """Stage C. One set per cfg. Rank by p_leg (anchor), one leg per player.

    Kalshi: one leg per game; fewer than n games gives INSUFFICIENT_GAMES and slip_ok False.
    Dabble: exactly n legs; legs per game = ceil(n / games in pool).
    cfg["capped"]: tickers at their exposure cap. Each removes its whole player (unit), so
    the replacement is a different player and never a tighter rung of the same ladder.
    """
    cfgs = cfgs or [{}]
    out = []
    for cfg in cfgs:
        n = cfg.get("n") if cfg.get("n") is not None else 16
        venue = cfg.get("venue") or "kalshi"
        pv = cfg.get("pool_venue") or venue
        capped = cfg.get("capped") or []
        games = cfg.get("games")
        cap_units = sorted(set(r["unit"] for r in leg_rows
                               if r["ticker"] in capped or r.get("kalshi_ticker") in capped))
        elig = [r for r in leg_rows
                if r["scope_ok"] and r["p_leg"] is not None and r["anchor_src"] in ANCHORED_SRC
                and (venue != "kalshi" or r["kalshi_ok"]) and r["venue"] == pv
                and (games is None or r["game"] in games)]
        pool = [r for r in elig if r["unit"] not in cap_units]
        ranked = sorted(pool, key=lambda r: (-r["p_leg"], r["width"] if r["width"] is not None else 9, r["ticker"]))
        best, seen = [], set()
        for r in ranked:
            if r["unit"] not in seen:
                seen.add(r["unit"])
                best.append(r)
        ng = len(set(r["game"] for r in best))
        if venue == "kalshi" or ng == 0:
            k = 1
        else:
            k = (n + ng - 1) // ng
        chosen, cnt = [], {}
        for r in best:
            if len(chosen) >= n or cnt.get(r["game"], 0) >= k:
                continue
            cnt[r["game"]] = cnt.get(r["game"], 0) + 1
            chosen.append(r)
        if len(chosen) == n:
            status = "OK"
        elif venue == "kalshi" and ng < n:
            status = "INSUFFICIENT_GAMES"
        else:
            status = "INSUFFICIENT_LEGS"
        jl = _joint([r["p_leg"] for r in chosen]) if chosen else None
        jc = (_joint([r["cal_p"] for r in chosen])
              if chosen and all(r["cal_p"] is not None for r in chosen) else None)
        legs = []
        for i, r in enumerate(chosen):
            row = dict(r)
            row["rank"] = i + 1
            legs.append({key: row.get(key) for key in _SET_LEG_KEYS})
        slate = cfg.get("slate")
        if slate is None:
            slate = leg_rows[0].get("slate") if leg_rows else None
        out.append({
            "schema": SET_SCHEMA,
            "cfg_id": cfg.get("cfg_id"),
            "slate": slate,
            "venue": venue,
            "pool_venue": pv,
            "n_target": n,
            "n_legs": len(chosen),
            "status": status,
            "slip_ok": status == "OK",
            "max_per_game": k,
            "n_games_pool": ng,
            "n_pool": len(pool),
            "n_players_pool": len(best),
            "capped_units": cap_units,
            "n_skipped_capped": len(elig) - len(pool),
            "cap_action": "SWITCH_PLAYER" if cap_units else None,
            "joint_leg": _rnd(jl, 6),
            "joint_cal": _rnd(jc, 6),
            "joint_ratio": None if jl is None or jc is None else _rnd(jc / jl, 4),
            "exp_miss_leg": None if jl is None else _rnd(sum(1 - r["p_leg"] for r in chosen), 4),
            "p_min": None if jl is None else min(r["p_leg"] for r in chosen),
            "fair_payout_usd_per_10": None if jl is None else _rnd(10 / jl, 4),
            "legs": legs,
        })
    return out


def set_to_ticket_legs(set_row, leg_rows, stake_usd=10):
    """Turn a selected set into ticket legs for stage B. Kalshi YES props that route to a
    *PROT twin are rewritten as the protected leg, anchored on the standard twin's mid."""
    ids = set(l["leg"] for l in set_row["legs"])
    out = []
    for r in leg_rows:
        if r["leg"] not in ids:
            continue
        row = dict(r)
        row["ticket_id"] = "SET16|%s|%s" % (set_row["slate"], set_row["cfg_id"])
        row["venue"] = set_row["venue"]
        row["stake_usd"] = stake_usd
        if row["prot_route"] == "ROUTE_PROT_TWIN" and set_row["venue"] == "kalshi":
            row.update({"ticker": row["kalshi_ticker"], "series": row["series"] + "PROT", "is_prot": True,
                        "prot_route": "IS_PROT", "anchor_src": "twin_mid", "p_leg_src": "twin_mid"})
        out.append(row)
    return out


def _read_jsonl(path):
    rows = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-273 recipe audit engine (shadow only)")
    ap.add_argument("--legs", help="JSONL of raw leg dicts; writes stage A rows")
    ap.add_argument("--tickets", help="JSONL of stage A rows carrying ticket_id; writes stage B rows")
    ap.add_argument("--sets", nargs=2, metavar=("CFGS", "LEGS"), help="cfg JSONL and stage A JSONL; writes stage C rows")
    ap.add_argument("--out", help="output JSONL; default stdout")
    args = ap.parse_args(argv)
    if args.legs:
        rows = [leg_row(x) for x in _read_jsonl(args.legs)]
    elif args.tickets:
        rows = ticket_rows(_read_jsonl(args.tickets))
    elif args.sets:
        rows = sixteen_sets(_read_jsonl(args.sets[1]), _read_jsonl(args.sets[0]))
    else:
        ap.error("give --legs, --tickets or --sets")
    out = open(args.out, "w") if args.out else sys.stdout
    try:
        for r in rows:
            out.write(json.dumps(r) + "\n")
    finally:
        if args.out:
            out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
