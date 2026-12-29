#!/usr/bin/env python3
"""CLA-669 Booster Count v2.1-LS: shadow prototype (stdlib only).

Successor to CLA-636_scripts/cla636_booster_live_gate.py. It fixes every defect listed in
CLA-669_scripts/desk_check_cla636_py.md and applies the CLA-669 spec changes:
  * p_fresh = last tight (<= 5c) Kalshi mid, requoted <= 60 s before submit. A sharp number
    is used only as min(k_mid_now, s_p_now) when its book stamp is <= 20 min (game) / 30 min
    (props) old. A missing stamp -> G1 NOT_EVALUATED and fall back to k_mid_now (never DROP).
    Model/residual-CDF-only p is capped at 0.97; a two-sided mid is never capped.
  * G3: the CLA-636 "drop when Kalshi lags the sharp move" rule is REMOVED (null on 567 NCAAB
    total legs, +0.5 pp vs last mid). G3 re-prices only, plus one veto: Dabble NCAAB legs whose
    Kalshi mid fell >= 2c since the first quote -> DROP (NCAAB_DN2). BOOST is a ranking tie tag.
  * G1 fails closed only for tail-total boosters (consensus total age > 60 min or unknown).
  * Every standing rule in G0 fails closed (NCAAB off Kalshi, *PROT on YES player props, no player
    NO ceilings on Kalshi, switch player when a rung is capped, Protected Picks, one leg per game).

STATUS: UNEXECUTED. python3 was refused in the CLA-669 runner; the selftest was traced by hand.
Research/shadow only: never calls Kalshi or the Odds API, never places or quotes anything.
Requote/refresh results are passed in as leg fields.
"""
import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone

SCHEMA = "cla669.booster_count.v21"
EPS = 1e-9
REQUOTE_MAX_S, KQUOTE_MAX_S, TIGHT_W = 60.0, 120.0, 0.05
SHARP_GAME_MIN, SHARP_PROP_MIN, CONS_MAX_MIN = 20.0, 30.0, 60.0
NEWS_FREEZE_MIN, MAX_REFRESH = 20.0, 2
MODEL_CAP, FLOOR_MIN, PROT_FLOOR = 0.97, 0.85, 0.96
DN2, BOOST, DRAG_MIN = -0.02, 0.02, -0.14
LIVE_W, LIVE_MID, TAPE_MAX_S = 0.03, 0.90, 60.0
NCAAB_LABELS = {"ncaab", "cbb", "ncaam", "ncaamb", "mbb"}
PROP_RE = re.compile(r"(PTS|REB|AST|3PT|PRA|SOG|GOAL|SAVES|RUSH|REC|PASS|HITS|KS|TB|HR|BLK|STL)(PROT)?$")
GATES = ("G0", "G1", "G2", "G3", "G4", "G5")


# ---------- parsing helpers ----------
def _f(x):
    if x is None or isinstance(x, bool):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _epoch(v):
    """Epoch seconds from an int/float, a numeric string or an ISO string (naive = UTC)."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _period(v):
    m = re.search(r"\d+", str(v)) if v is not None else None
    return int(m.group()) if m else None


def series(leg):
    return (leg.get("ticker") or "").split("-")[0].upper()


def game_code(leg):
    gc = leg.get("game_code")
    if gc:
        return str(gc)
    parts = (leg.get("ticker") or "").split("-")
    return parts[1] if len(parts) >= 2 and parts[1] else None


def is_ncaab(leg):
    return ((leg.get("sport") or "").lower() in NCAAB_LABELS
            or series(leg).startswith(("KXNCAAMB", "KXNCAAB")))


def sport_of(leg):
    if is_ncaab(leg):
        return "ncaab"
    s = (leg.get("sport") or "").lower()
    if s:
        return s
    for k in ("NBA", "NHL", "NFL", "MLB", "NCAAF"):
        if series(leg).startswith("KX" + k):
            return k.lower()
    return ""


def is_prot(leg):
    return bool(leg.get("is_prot")) or series(leg).endswith("PROT")


def is_player_prop(leg):
    return ("prop" in (leg.get("cls") or "").lower() or bool(PROP_RE.search(series(leg)))
            or bool(leg.get("player")))


def is_total(leg):
    return "total" in (leg.get("cls") or "").lower() or "TOTAL" in series(leg)


def is_spread(leg):
    return "spread" in (leg.get("cls") or "").lower() or "SPREAD" in series(leg)


# ---------- probabilities ----------
def kalshi_fresh(leg):
    m, w, ra = _f(leg.get("k_mid_now")), _f(leg.get("k_width_now")), _f(leg.get("requote_age_s"))
    qa = _f(leg.get("k_quote_age_s"))
    if m is None or w is None or ra is None:
        return None
    if ra > REQUOTE_MAX_S + EPS or (qa is not None and qa > KQUOTE_MAX_S + EPS) or w > TIGHT_W + EPS:
        return None
    return m


def sharp_fresh(leg):
    s, age = _f(leg.get("s_p_now")), _f(leg.get("s_age_min"))
    if s is None or age is None:
        return None
    thr = SHARP_PROP_MIN if is_player_prop(leg) else SHARP_GAME_MIN
    return s if age <= thr + EPS else None


def p_fresh(leg, live=False):
    """(p, source). Live: Kalshi mid only. *PROT: Kalshi mid only (PROT mid = standard mid)."""
    k, s, mp = kalshi_fresh(leg), sharp_fresh(leg), _f(leg.get("model_p"))
    if live:
        return (k, "kalshi_mid_live") if k is not None else (None, "none")
    if k is not None:
        if s is not None and not is_prot(leg):
            return min(k, s), "min_mid_sharp"
        return k, "kalshi_mid"
    if leg.get("venue") == "dabble":
        if s is not None:  # two-sided devigged mirror: never capped, but min with capped model
            return (min(s, mp, MODEL_CAP) if mp is not None else s), "sharp_mirror"
        if mp is not None and leg.get("model_only"):
            return min(mp, MODEL_CAP), "model_capped"
    return None, "none"


def drag(p, ask):
    if p is None or ask is None or not (0.0 < ask < 1.0) or p <= 0:
        return None
    return math.log(p / ask) / math.log(1.0 / ask)


def tighter_than_capped(leg, exposure):
    """True if this player has a capped rung and this rung is that rung or tighter (switch player)."""
    caps = exposure.get(leg.get("player")) if leg.get("player") else None
    if not caps:
        return False
    r = _f(leg.get("rung"))
    if r is None:
        return True  # fail closed
    yes = (leg.get("side") or "yes").lower() == "yes"
    return any((r >= c - EPS) if yes else (r <= c + EPS) for c in map(float, caps))


# ---------- gate ----------
def gate_leg(leg, ctx=None):
    ctx = ctx or {}
    venue = leg.get("venue") or ctx.get("venue") or "kalshi"
    leg = dict(leg, venue=venue)
    g = {k: "not_run" for k in GATES}
    out = {"decision": None, "reasons": [], "gates": g, "p_fresh": None, "p_src": None,
           "g1_status": "NOT_EVALUATED", "g3_tag": "not_run", "live": None,
           "count_status": "not_counted", "count_rank": None}

    def stop(gate, dec, why):
        g[gate] = dec.lower()
        out["decision"] = dec
        out["reasons"].append(why)
        return out

    side = (leg.get("side") or "yes").lower()
    prop = is_player_prop(leg)
    # G0 standing rules (fail closed)
    if game_code(leg) is None:
        return stop("G0", "BLOCK", "no_event_code")
    if venue == "kalshi" and is_ncaab(leg):
        return stop("G0", "BLOCK", "ncaab_off_kalshi")
    if venue == "kalshi" and prop and side == "yes" and not is_prot(leg):
        return stop("G0", "BLOCK", "yes_prop_needs_prot")
    if venue == "kalshi" and prop and side == "no":
        return stop("G0", "BLOCK", "player_no_ceiling")
    if prop and tighter_than_capped(leg, ctx.get("exposure") or {}):
        return stop("G0", "BLOCK", "rung_capped_switch_player")
    g["G0"] = "pass"
    # timing (part of G4): live derived from times, missing start fails closed
    ts, tp = _epoch(leg.get("t_start")), _epoch(leg.get("t_place", ctx.get("t_place")))
    if ts is None or tp is None:
        return stop("G4", "BLOCK", "no_start_or_place_time")
    live = bool(leg.get("live")) or tp >= ts
    out["live"] = live
    # G1 freshness
    k, s = kalshi_fresh(leg), sharp_fresh(leg)
    mirror_ok = venue == "dabble" and not live and (
        s is not None or (leg.get("model_only") and _f(leg.get("model_p")) is not None))
    if k is None and not mirror_ok:
        w, ra = _f(leg.get("k_width_now")), _f(leg.get("requote_age_s"))
        out["g1_status"] = "FAIL"
        if w is not None and w > TIGHT_W + EPS and ra is not None and ra <= REQUOTE_MAX_S + EPS:
            return stop("G1", "DROP", "wide_quote")
        if int(leg.get("refresh_cycles") or 0) >= MAX_REFRESH:
            return stop("G1", "DROP", "no_fresh_quote_after_2_cycles")
        return stop("G1", "REQUOTE", "quote_stale_or_missing")
    if _f(leg.get("s_age_min")) is None or _f(leg.get("s_p_now")) is None:
        out["reasons"].append("no_book_stamp_fallback_mid")
    elif s is None:
        out["reasons"].append("sharp_stale_ignored")
    else:
        out["g1_status"] = "PASS"
    if is_total(leg):
        ca = _f(leg.get("cons_total_age_min"))
        if ca is None or ca > CONS_MAX_MIN + EPS:
            out["g1_status"] = "FAIL"
            return stop("G1", "BLOCK", "consensus_total_stale_or_unknown")
    g["G1"] = out["g1_status"].lower()
    # G2 news freeze (leg news or any news on the game)
    frozen = game_code(leg) in (ctx.get("frozen_games") or set())
    if leg.get("news_flag") or frozen:
        na = _f(leg.get("news_age_min"))
        if frozen and not leg.get("news_flag"):
            return stop("G2", "FREEZE", "game_news_freeze")
        if na is None or na < NEWS_FREEZE_MIN - EPS:
            return stop("G2", "FREEZE", "news_freeze_20min")
        out["reasons"].append("post_freeze_requoted")
    g["G2"] = "pass"
    # G3 steam: re-price only, plus the Dabble NCAAB down-drift veto
    kn, kf, ksel = _f(leg.get("k_mid_now")), _f(leg.get("k_mid_first")), _f(leg.get("k_mid_sel"))
    if venue == "dabble" and is_ncaab(leg):
        if kn is not None and kf is not None and kn - kf <= DN2 + EPS:
            out["g3_tag"] = "NCAAB_DN2"
            return stop("G3", "DROP", "NCAAB_DN2")
        if kn is None or kf is None:
            out["reasons"].append("ncaab_dn2_not_evaluated")
    s_sel = _f(leg.get("s_p_sel"))
    d_sharp = (s - s_sel) if (s is not None and s_sel is not None) else None
    d_kal = (kn - ksel) if (kn is not None and ksel is not None) else None
    if d_sharp is None:
        out["g3_tag"] = "not_evaluated"
    elif d_sharp >= BOOST - EPS and (d_kal is None or d_sharp - d_kal >= BOOST - EPS):
        out["g3_tag"] = "BOOST"
    else:
        out["g3_tag"] = "reprice"
    g["G3"] = out["g3_tag"].lower()
    # G4 live
    if live:
        ta, w, per, sp = _f(leg.get("tape_age_s")), _f(leg.get("k_width_now")), _period(leg.get("period")), sport_of(leg)
        if ta is None or ta > TAPE_MAX_S + EPS:
            return stop("G4", "DROP", "tape_stale_or_missing")
        if leg.get("tape_mm") is not False:
            return stop("G4", "DROP", "tape_mismatch_or_unknown")
        if w is None or w > LIVE_W + EPS:
            return stop("G4", "DROP", "live_width_over_3c")
        if k is None or k < LIVE_MID - EPS:
            return stop("G4", "DROP", "live_mid_under_90_or_missing")
        if per is None:
            return stop("G4", "DROP", "period_unknown")
        if sp == "nba" and is_spread(leg) and per == 4:
            return stop("G4", "DROP", "shadow_veto_nba_spread_q4")
        if sp == "nhl" and is_total(leg) and per == 1:
            return stop("G4", "DROP", "shadow_veto_nhl_total_p1")
        g["G4"] = "pass"
    else:
        g["G4"] = "na"
    # G5 floor
    p, src = p_fresh(leg, live)
    out["p_fresh"], out["p_src"] = p, src
    if p is None:
        return stop("G5", "DROP", "no_p_fresh")
    if p < max(_f(ctx.get("floor")) or 0.0, FLOOR_MIN) - EPS:
        return stop("G5", "DROP", "below_floor")
    if venue == "kalshi" and prop and side == "yes" and (kn is None or kn < PROT_FLOOR - EPS):
        return stop("G5", "DROP", "prot_under_96c")
    g["G5"] = "pass"
    out["decision"] = "KEEP"
    return out


# ---------- ticket construction ----------
def news_frozen_games(legs):
    out = set()
    for l in legs:
        na = _f(l.get("news_age_min"))
        if l.get("news_flag") and (na is None or na < NEWS_FREEZE_MIN - EPS) and game_code(l):
            out.add(game_code(l))
    return out


def count_boosters(anchors, cands, ticket_meta, target_clean=None, ctx=None):
    if not ticket_meta or ticket_meta.get("protected_picks") is not True:
        raise ValueError("protected_picks must be True on every Kalshi parlay")
    ctx = dict(ctx or {})
    ctx["frozen_games"] = news_frozen_games(list(anchors) + list(cands))
    prod, used, ticket, rows = 1.0, set(), [], []
    for a in anchors:
        r = gate_leg(a, ctx)
        if r["decision"] != "KEEP" or r["p_fresh"] is None:
            raise ValueError("anchor %s not KEEP: %s" % (a.get("ticker"), r["reasons"]))
        r["count_status"] = "anchor"
        prod *= r["p_fresh"]
        used.add(game_code(a))
        ticket.append((a, r))
        rows.append((a, r))
    target = prod * 0.75 if target_clean is None else float(target_clean)
    kept = []
    for c in cands:
        r = gate_leg(c, ctx)
        rows.append((c, r))
        if r["decision"] == "KEEP":
            kept.append((c, r))
    kept.sort(key=lambda cr: (-round(cr[1]["p_fresh"], 4), 0 if cr[1]["g3_tag"] == "BOOST" else 1,
                              -(drag(cr[1]["p_fresh"], _f(cr[0].get("k_ask_now"))) or -9.0)))
    added = []
    for c, r in kept:
        gc = game_code(c)
        if gc in used:
            r["count_status"] = "skip_same_game"
            continue
        e = drag(r["p_fresh"], _f(c.get("k_ask_now")))
        if e is None:
            r["count_status"] = "skip_no_ask"
            continue
        if e < DRAG_MIN - EPS:
            r["count_status"] = "skip_drag"
            continue
        if prod * r["p_fresh"] < target - EPS:
            r["count_status"] = "stop_budget"
            break
        prod *= r["p_fresh"]
        used.add(gc)
        added.append((c, r))
        r["count_status"], r["count_rank"] = "added", len(added)
    tl = ticket + added
    emf = sum(1 - r["p_fresh"] for _, r in tl)
    ems = sum(1 - (_f(l.get("k_mid_sel")) if _f(l.get("k_mid_sel")) is not None else r["p_fresh"]) for l, r in tl)
    extra = {"ticket_count_after": len(tl), "expected_misses_fresh": emf, "expected_misses_stale": ems}
    return {"boosters": [c for c, _ in added], "n_boosters": len(added), "ticket_count": len(tl),
            "predicted_clean": prod, "target_clean": target, "expected_misses_fresh": emf,
            "expected_misses_stale": ems, "rows": [shadow_row(l, r, ticket_meta, extra) for l, r in rows]}


def dabble_fill16(cands, ctx=None, n=16):
    """Exactly n legs from n distinct games; dropped legs are replaced by the next-best other game."""
    ctx = dict(ctx or {}, venue="dabble")
    legs = [dict(c, venue="dabble") for c in cands]
    ctx["frozen_games"] = news_frozen_games(legs)
    keep = [(c, r) for c, r in ((c, gate_leg(c, ctx)) for c in legs) if r["decision"] == "KEEP"]
    keep.sort(key=lambda cr: -cr[1]["p_fresh"])
    out, used = [], set()
    for c, r in keep:
        gc = game_code(c)
        if gc is None or gc in used:
            continue
        used.add(gc)
        out.append((c, r))
        if len(out) == n:
            return out
    raise ValueError("only %d distinct-game legs pass; Dabble needs exactly %d" % (len(out), n))


# ---------- audit ----------
def shadow_row(leg, res, meta=None, extra=None):
    meta, extra = meta or {}, extra or {}
    f = lambda k: _f(leg.get(k))
    s_ok = sharp_fresh(leg) is not None
    s_now, s_sel, s_open, kn, ksel = f("s_p_now"), f("s_p_sel"), f("s_p_open"), f("k_mid_now"), f("k_mid_sel")
    d_sharp = (s_now - s_sel) if s_ok and s_sel is not None else None
    d_kal = (kn - ksel) if kn is not None and ksel is not None else None
    ts, tp = _epoch(leg.get("t_start")), _epoch(leg.get("t_place"))
    return {
        "schema": SCHEMA, "slate_date": meta.get("slate_date"), "wave": meta.get("wave"),
        "ticket_ref": meta.get("ticket_ref"), "ticker": leg.get("ticker"), "side": leg.get("side", "yes"),
        "sport": sport_of(leg), "cls": leg.get("cls"), "game_unit": game_code(leg),
        "venue": leg.get("venue", "kalshi"), "is_prot": is_prot(leg), "live": res.get("live"),
        "t_sel": _epoch(leg.get("t_sel")), "t_place": tp, "t_start": ts,
        "lead_h": ((ts - tp) / 3600.0) if ts is not None and tp is not None else None,
        "k_mid_first": f("k_mid_first"), "k_mid_sel": ksel, "k_mid_now": kn, "k_ask_now": f("k_ask_now"),
        "k_width_now": f("k_width_now"), "k_quote_age_s": f("k_quote_age_s"), "requote_age_s": f("requote_age_s"),
        "s_p_open": s_open, "s_p_sel": s_sel, "s_p_now": s_now, "s_age_min": f("s_age_min"),
        "s_source": leg.get("s_source"), "d_sharp": d_sharp,
        "d_open": (s_now - s_open) if s_ok and s_open is not None else None, "d_kal": d_kal,
        "lag_gap": (d_sharp - d_kal) if d_sharp is not None and d_kal is not None else None,
        "news_flag": int(bool(leg.get("news_flag"))), "news_age_min": f("news_age_min"),
        "cons_total_age_min": f("cons_total_age_min"), "tape_age_s": f("tape_age_s"),
        "tape_mm": leg.get("tape_mm"), "period": leg.get("period"), "need": leg.get("need"),
        "p_fresh": res.get("p_fresh"), "p_src": res.get("p_src"),
        "p_stale": ksel,  # A3: p_stale = k_mid_sel, the S arm of the count replay
        "e_drag": drag(res.get("p_fresh"), f("k_ask_now")),
        "g1_status": res.get("g1_status"), "g3_tag": res.get("g3_tag"),
        "refresh_cycles": int(leg.get("refresh_cycles") or 0), "gates": dict(res.get("gates") or {}),
        "decision": res.get("decision"), "reasons": list(res.get("reasons") or []),
        "count_status": res.get("count_status"), "count_rank": res.get("count_rank"),
        "ticket_count_after": extra.get("ticket_count_after"),
        "expected_misses_fresh": extra.get("expected_misses_fresh"),
        "expected_misses_stale": extra.get("expected_misses_stale"),
        "outcome": None, "post": {"k_mid_last_pregame": None, "k_ask_fill": None, "post_drift": None, "tag": None},
    }


def post_tag(row, post):
    """First match wins: STEAM_IGNORED, STEAM_AFTER, NEWS, LIVE_STATE, NCAAB_DN2, VARIANCE."""
    last, fill = _f(post.get("k_mid_last_pregame")), _f(post.get("k_ask_fill"))
    if row.get("d_sharp") is not None and row["d_sharp"] <= DN2 + EPS:
        return "STEAM_IGNORED"
    if last is not None and fill is not None and last - fill <= -0.03 + EPS:
        return "STEAM_AFTER"
    nt, ts = _epoch(post.get("news_ts")), row.get("t_start")
    if nt is not None and ts is not None and ts - 3600 <= nt <= ts:
        return "NEWS"
    ta = _f(post.get("tape_age_at_fill"))
    if row.get("live") or (ta is not None and ta > TAPE_MAX_S):
        return "LIVE_STATE"
    kf = row.get("k_mid_first")
    if row.get("sport") == "ncaab" and last is not None and kf is not None and last - kf <= DN2 + EPS:
        return "NCAAB_DN2"
    return "VARIANCE"


# ---------- selftest ----------
def _selftest():
    T0 = 1798570000
    res = {"pass": 0, "fail": 0}

    def chk(name, cond):
        res["pass" if cond else "fail"] += 1
        if not cond:
            print("FAIL", name)

    def mk(**kw):
        b = dict(ticker="KXNBATOTAL-26DEC29AAABBB-255", side="no", sport="nba", cls="tail_total_no",
                 venue="kalshi", k_mid_first=0.92, k_mid_sel=0.92, k_mid_now=0.92, k_width_now=0.02,
                 k_ask_now=0.93, requote_age_s=30, k_quote_age_s=40, s_p_sel=0.93, s_p_now=0.93,
                 s_age_min=10, cons_total_age_min=15, t_start=T0 + 7200, t_place=T0)
        b.update(kw)
        return b

    G = lambda leg, ctx=None: gate_leg(leg, ctx)
    D = lambda leg, ctx=None: G(leg, ctx)["decision"]
    near = lambda a, b: a is not None and abs(a - b) < 1e-9
    r = G(mk())
    chk("base_keep", r["decision"] == "KEEP" and near(r["p_fresh"], 0.92) and r["g1_status"] == "PASS")
    r = G(mk(s_age_min=None))
    chk("no_stamp_fallback", r["decision"] == "KEEP" and r["g1_status"] == "NOT_EVALUATED" and r["g3_tag"] == "not_evaluated")
    r = G(mk(s_age_min=25, s_p_now=0.80))
    chk("stale_sharp_ignored", r["decision"] == "KEEP" and near(r["p_fresh"], 0.92) and r["g1_status"] == "NOT_EVALUATED")
    r = G(mk(s_p_now=0.90))
    chk("steam_lag_reprice_not_drop", r["decision"] == "KEEP" and near(r["p_fresh"], 0.90) and r["g3_tag"] == "reprice")
    chk("requote_stale", D(mk(requote_age_s=90)) == "REQUOTE")
    chk("quote_age_stale", D(mk(k_quote_age_s=200)) == "REQUOTE")
    chk("refresh_cycles_drop", D(mk(requote_age_s=90, refresh_cycles=2)) == "DROP")
    chk("wide_drop", D(mk(k_width_now=0.06)) == "DROP")
    chk("cons_old_block", D(mk(cons_total_age_min=70)) == "BLOCK")
    chk("cons_none_block", D(mk(cons_total_age_min=None)) == "BLOCK")
    chk("ncaab_cbb_block", D(mk(sport="cbb")) == "BLOCK")
    chk("ncaab_ticker_block", D(mk(sport="", ticker="KXNCAAMBTOTAL-26DEC29CCCDDD-150")) == "BLOCK")
    pp = dict(ticker="KXNBAPTS-26DEC29AAABBB-AAAP1-25", side="yes", cls="nba_prop_yes", player="P1", rung=25,
              k_mid_now=0.97, k_mid_sel=0.97, k_ask_now=0.975, k_width_now=0.01)
    chk("yes_prop_no_prot_block", D(mk(**pp)) == "BLOCK")
    prot = dict(pp, ticker="KXNBAPTSPROT-26DEC29AAABBB-AAAP1-25")
    r = G(mk(**prot))
    chk("prot_keep", r["decision"] == "KEEP" and near(r["p_fresh"], 0.97))
    chk("prot_under_96_drop", D(mk(**dict(prot, k_mid_now=0.95))) == "DROP")
    chk("player_no_block", D(mk(ticker="KXNBAREB-26DEC29AAABBB-AAAP1-10", side="no", cls="nba_prop_no", player="P1", rung=10)) == "BLOCK")
    ex = {"exposure": {"P1": [20]}}
    chk("tighter_rung_block", D(mk(**prot), ex) == "BLOCK")
    chk("switch_player_keep", D(mk(**dict(prot, player="P2")), ex) == "KEEP")
    chk("safer_rung_keep", D(mk(**dict(prot, rung=15)), ex) == "KEEP")
    chk("no_event_code_block", D(mk(ticker="KXNBATOTAL")) == "BLOCK")
    chk("news_fresh_freeze", D(mk(news_flag=True, news_age_min=10)) == "FREEZE")
    chk("news_unknown_freeze", D(mk(news_flag=True, news_age_min=None)) == "FREEZE")
    chk("news_old_keep", D(mk(news_flag=True, news_age_min=25)) == "KEEP")
    r = G(mk(s_p_sel=0.90, s_p_now=0.93))
    chk("boost_tag", r["decision"] == "KEEP" and r["g3_tag"] == "BOOST" and near(r["p_fresh"], 0.92))
    nc = dict(venue="dabble", sport="ncaab", ticker="KXNCAAMBSPREAD-26DEC29CCCDDD-CCC20", cls="spread_no",
              k_mid_first=0.93, k_mid_now=0.91, k_mid_sel=0.93)
    chk("dabble_ncaab_dn2_drop", D(mk(**nc)) == "DROP" and G(mk(**nc))["g3_tag"] == "NCAAB_DN2")
    chk("dabble_ncaab_small_drift_keep", D(mk(**dict(nc, k_mid_first=0.92))) == "KEEP")
    lv = dict(t_start=T0 - 600, tape_age_s=30, tape_mm=False, period="Q2")
    r = G(mk(**lv))
    chk("live_from_times_keep", r["decision"] == "KEEP" and r["live"] is True and near(r["p_fresh"], 0.92))
    chk("live_flag", G(mk(live=True, tape_age_s=30, tape_mm=False, period="Q2"))["live"] is True)
    chk("live_tape_mm_drop", D(mk(**dict(lv, tape_mm=True))) == "DROP")
    chk("live_tape_mm_unknown_drop", D(mk(**dict(lv, tape_mm=None))) == "DROP")
    chk("live_tape_old_drop", D(mk(**dict(lv, tape_age_s=90))) == "DROP")
    chk("live_width_drop", D(mk(**dict(lv, k_width_now=0.04))) == "DROP")
    chk("live_mid_drop", D(mk(**dict(lv, k_mid_now=0.89))) == "DROP")
    chk("nba_spread_q4_drop", D(mk(**dict(lv, ticker="KXNBASPREAD-26DEC29AAABBB-AAA20", cls="spread_no", period="Q4"))) == "DROP")
    chk("nhl_total_p1_drop", D(mk(**dict(lv, ticker="KXNHLTOTAL-26DEC29GGGHHH-10", sport="nhl", period="P1"))) == "DROP")
    chk("no_start_block", D(mk(t_start=None)) == "BLOCK")
    iso = datetime.fromtimestamp(T0 + 7200, timezone.utc).isoformat()
    chk("iso_start_parse", near(_epoch(iso), T0 + 7200) and near(_epoch(iso.replace("+00:00", "Z")), T0 + 7200))
    chk("iso_start_keep", G(mk(t_start=iso))["live"] is False)
    chk("below_requested_floor", D(mk(), {"floor": 0.93}) == "DROP")
    chk("kalshi_model_only_requote", D(mk(k_mid_now=None, model_p=0.99, model_only=True)) == "REQUOTE")
    r = G(mk(**dict(pp, venue="dabble", k_mid_now=None, s_p_now=None, s_age_min=None, model_p=0.99, model_only=True)))
    chk("dabble_model_capped", r["decision"] == "KEEP" and near(r["p_fresh"], 0.97))
    r = G(mk(venue="dabble", k_mid_now=None, s_p_now=0.91, s_p_sel=0.91))
    chk("dabble_sharp_mirror", r["decision"] == "KEEP" and near(r["p_fresh"], 0.91))

    def cd(game, p, ask=-1.0, **kw):
        d = mk(ticker="KXNBATOTAL-26DEC29%s-250" % game, k_mid_now=p, k_mid_sel=p, k_mid_first=p,
               k_width_now=0.01, k_ask_now=(p + 0.005 if ask == -1.0 else ask), s_p_now=0.99, s_p_sel=0.99)
        d.update(kw)
        return d

    an = mk(ticker="KXNBAGAME-26DEC29AN1-AN1", side="yes", cls="game_yes", k_mid_now=0.95, k_mid_sel=0.95,
            k_width_now=0.01, k_ask_now=0.955, s_p_now=0.99, s_p_sel=0.99)
    cands = [cd("G1", 0.93, k_mid_sel=0.95), cd("AN1", 0.96), cd("G8", 0.92),
             cd("G3", 0.92, s_p_sel=0.90, s_p_now=0.95), cd("G4", 0.90, ask=0.99), cd("G5", 0.91, ask=None),
             cd("G6", 0.88), cd("G9", 0.94, news_flag=True, news_age_min=5), cd("G9", 0.945)]
    meta = {"protected_picks": True}
    try:
        count_boosters([an], cands, {"protected_picks": False})
        chk("protected_picks_required", False)
    except ValueError:
        chk("protected_picks_required", True)
    try:
        count_boosters([mk(k_mid_now=None)], cands, meta)
        chk("anchor_without_price_raises", False)
    except ValueError:
        chk("anchor_without_price_raises", True)
    out = count_boosters([an], cands, meta)
    st = {}
    for row in out["rows"]:
        st.setdefault(row["game_unit"].replace("26DEC29", ""), []).append(row)
    chk("count_n", out["n_boosters"] == 3 and out["ticket_count"] == 4)
    chk("same_game_skip", st["AN1"][-1]["count_status"] == "skip_same_game")
    chk("boost_first_on_tie", st["G3"][0]["count_rank"] == 2 and st["G8"][0]["count_rank"] == 3)
    chk("no_ask_skip", st["G5"][0]["count_status"] == "skip_no_ask")
    chk("drag_skip", st["G4"][0]["count_status"] == "skip_drag")
    chk("budget_stop", st["G6"][0]["count_status"] == "stop_budget")
    chk("game_news_freeze", all(rw["decision"] == "FREEZE" for rw in st["G9"]))
    chk("pred_clean", near(round(out["predicted_clean"], 6), round(0.95 * 0.93 * 0.92 * 0.92, 6)))
    chk("misses_fresh_stale", near(round(out["expected_misses_fresh"], 9), 0.28) and near(round(out["expected_misses_stale"], 9), 0.26))
    dl = [mk(venue="dabble", ticker="KXNBATOTAL-26DEC29D%02d-250" % i, k_width_now=0.01) for i in range(17)]
    dl += [mk(venue="dabble", ticker="KXNBATOTAL-26DEC29D00-240", k_width_now=0.01), mk(**nc)]
    f16 = dabble_fill16(dl)
    chk("dabble_16_distinct", len(f16) == 16 and len({game_code(c) for c, _ in f16}) == 16
        and all(not is_ncaab(c) for c, _ in f16))
    try:
        dabble_fill16(dl[:15])
        chk("dabble_short_raises", False)
    except ValueError:
        chk("dabble_short_raises", True)
    base_row = shadow_row(mk(), G(mk()))
    chk("tag_steam_ignored", post_tag(shadow_row(mk(s_p_now=0.90), G(mk(s_p_now=0.90))), {}) == "STEAM_IGNORED")
    chk("tag_steam_after", post_tag(base_row, {"k_mid_last_pregame": 0.88, "k_ask_fill": 0.93}) == "STEAM_AFTER")
    chk("tag_news", post_tag(base_row, {"news_ts": T0 + 7200 - 1800}) == "NEWS")
    chk("tag_live", post_tag(shadow_row(mk(**lv), G(mk(**lv))), {}) == "LIVE_STATE")
    ncr = shadow_row(mk(**dict(nc, k_mid_first=0.92)), G(mk(**dict(nc, k_mid_first=0.92))))
    chk("tag_ncaab_dn2", post_tag(ncr, {"k_mid_last_pregame": 0.89}) == "NCAAB_DN2")
    chk("tag_variance", post_tag(base_row, {}) == "VARIANCE")
    need = {"schema", "k_mid_first", "g1_status", "g3_tag", "refresh_cycles", "count_rank", "ticket_count_after",
            "expected_misses_fresh", "expected_misses_stale", "lag_gap", "post", "gates", "p_stale", "e_drag"}
    chk("schema_keys", need <= set(base_row) and base_row["schema"] == SCHEMA)
    print("selftest PASS %d FAIL %d" % (res["pass"], res["fail"]))
    return 0 if res["fail"] == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-669 booster count v2.1-LS shadow prototype (no network)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSON list of legs: gate each, print shadow rows")
    ap.add_argument("--count", help="JSON {anchors, cands, ticket_meta, target_clean}")
    ap.add_argument("--dabble16", help="JSON list of Dabble candidate legs")
    ap.add_argument("--floor", type=float, default=FLOOR_MIN)
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    ctx = {"floor": a.floor}
    if a.legs:
        with open(a.legs) as fh:
            for leg in json.load(fh):
                print(json.dumps(shadow_row(leg, gate_leg(leg, ctx))))
    if a.count:
        with open(a.count) as fh:
            spec = json.load(fh)
        out = count_boosters(spec["anchors"], spec["cands"], spec.get("ticket_meta"), spec.get("target_clean"), ctx)
        for row in out.pop("rows"):
            print(json.dumps(row))
        out["boosters"] = [b.get("ticker") for b in out["boosters"]]
        print(json.dumps({"summary": out}))
    if a.dabble16:
        with open(a.dabble16) as fh:
            for c, r in dabble_fill16(json.load(fh), ctx):
                print(json.dumps(shadow_row(c, r)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
