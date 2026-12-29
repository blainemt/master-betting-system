"""CLA-802 live layer v2 for the compliant sub-ticket and the Dabble 16 (research prototype).

Fixes the CLA-770 port (cla770_live_layer.py) and adds the feature builders this pass measured.
NOT EXECUTED in the CLA-802 runner (python3 needs approval there). Stdlib only. No network,
no orders, no RFQs, no SQLite. The only I/O is the optional read-only `--pool-k60` mode,
which reads a pool-panel JSONL (CLA-676 format) and writes shadow rows to stdout.

    python3 -I cla802_live_layer_v2.py --selftest                 # expect PASS
    python3 -I cla802_live_layer_v2.py --pool-k60 ../CLA-676_scripts/pool_panel.jsonl > k60.jsonl

The jq twin of --pool-k60 is stage_k60_pool.jq. It was executed, and its output is
shadow_k60_pool.jsonl. Both use integer half-cents, so they should agree row for row.

Rules: a live input can only hold, re-price or block a leg. It never boosts one (CLA-770 §4.1).
Every input that is missing gives NOT_EVALUATED, never PASS.

Defects fixed from v1 (report §5.1):
  V1-D1 news_own None blocked every game line (no own player): game lines now use team_injury_ok
  V1-D2 float threshold: abs(mid - m60) >= 0.02 misses 684 of 3,856 exact 2c moves; integer half-cents now
  V1-D3 sport check only removed NCAAB: core-6 allowlist now, and NCAAB stays blocked for live tickets
  V1-D4 missing tip_ts raised KeyError: it now fails closed as BLOCK_NO_CLOCK
  V1-D5 a quote with bid > ask, or bid <= 0, was not rejected: it now fails closed
  V1-D6 the steam window was undefined: it is now 50-70 min, with the nearest snapshot to 60 min
  V1-D7 sticky_pick logged an alternative that failed the gate: alt now comes from gated legs only
  V1-D8 Dabble ties sorted in input order: the tie-break is now (-mid_hc, leg)
"""
import json
import sys

CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_EXCLUDED = {"NCAAB"}             # standing order: no CBB legs on live tickets
PROT_MIN_ASK_C = 96
CORE_MIN_MID_HC = 180                 # 0.90 in half-cents
MAX_REQUOTE_AGE_S = 120
NEWS_HOLD_MIN = 20
LATE_HOLD_MIN = 20
WIDTH_HOLD_C = 4
ANCHOR_MAX_WIDTH_C = 8                # placer max_spread; L770-3
KMOVE_REPRICE_HC = 4                  # 2c, in half-cents
KMOVE_FLAT_HC = 2                     # 1c
K60_WINDOW_S = (3000, 4200)           # 50-70 min
BOOK_MOVE_HOLD_PTS = 1.0
BOOK_MAX_AGE_MIN = 15
DABBLE_LEGS = 16
DABBLE_PER_GAME = 2
DABBLE_PER_GAME_SHADOW = 3            # D802-1 shadow (report §3.4)
DABBLE_GAME_AFTER_BUILD_S = 1800
DABBLE_MIN_MID_HC = 180


def c(x):
    """price in dollars -> integer cents"""
    return int(round(x * 100))


def mid_hc(ask, bid):
    """mid in integer half-cents: (ask + bid) / 2 * 200 = (ask + bid) * 100"""
    return int(round((ask + bid) * 100))


def k_move_60(history, now_ts):
    """history: list of (ts, ask, bid) for this leg, any order. Returns (k_hc or None, m60_hc, age_s, status).
    Uses the snapshot closest to now - 60 min inside [now-70, now-50] min."""
    lo, hi = now_ts - K60_WINDOW_S[1], now_ts - K60_WINDOW_S[0]
    win = [(ts, a, b) for ts, a, b in history
           if lo <= ts <= hi and a is not None and b is not None and 0 < b <= a]
    if not win:
        return None, None, None, "NOT_EVALUATED"
    ts, a, b = min(win, key=lambda r: (abs(r[0] - (now_ts - 3600)), r[0]))
    now = [r for r in history if r[0] == now_ts]
    if not now:
        return None, mid_hc(a, b), now_ts - ts, "NOT_EVALUATED"
    _, a0, b0 = now[0]
    return mid_hc(a0, b0) - mid_hc(a, b), mid_hc(a, b), now_ts - ts, "EVALUATED"


def live_leg_check(leg, ctx):
    """leg: dict(cls in ANCHOR|BOOSTER|CORE_GL, sport, tip_ts (schedule, may be None), mid_build)
    ctx: dict(now_ts, ask, bid, quote_age_s, k60_hc (or None), ask_60_c (ask in cents at the k60 snapshot, or None),
              news_own (bool/None; props only),
              team_injury_ok (bool/None; both teams' injury check done), news_mate_min (or None),
              book_move_aligned (or None), book_age_min (or None))
    Returns (action, flags, p_leg)."""
    sport = str(leg.get("sport", "")).upper()
    if sport not in CORE6:
        return "BLOCK_NON_CORE_SPORT", ["BLOCK_NON_CORE_SPORT"], None
    if sport in LIVE_EXCLUDED:
        return "BLOCK_NCAAB", ["BLOCK_NCAAB"], None
    tip = leg.get("tip_ts")
    if tip is None:
        return "BLOCK_NO_CLOCK", ["BLOCK_NO_CLOCK"], None                 # V1-D4
    mtt = (tip - ctx["now_ts"]) / 60.0
    if mtt < 0:
        return "BLOCK_INPLAY", ["BLOCK_INPLAY"], None
    # injury check: own player for props (anchors); team-level for game lines (V1-D1)
    if leg["cls"] == "ANCHOR":
        if ctx.get("news_own") is None:
            return "BLOCK_NO_INJURY_CHECK", ["BLOCK_NO_INJURY_CHECK"], None
        if ctx["news_own"]:
            return "BLOCK_OWN_NEWS", ["BLOCK_OWN_NEWS"], None
    else:
        if ctx.get("team_injury_ok") is not True:
            return "BLOCK_NO_INJURY_CHECK", ["BLOCK_NO_INJURY_CHECK"], None
    ask, bid = ctx.get("ask"), ctx.get("bid")
    if ask is None or bid is None or bid <= 0 or bid > ask:                 # V1-D5
        return "BLOCK_NO_TWO_SIDED_QUOTE", ["BLOCK_NO_TWO_SIDED_QUOTE"], None
    if ctx.get("quote_age_s") is None or ctx["quote_age_s"] > MAX_REQUOTE_AGE_S:
        return "HOLD_REQUOTE", ["REQUOTE_STALE"], None
    ask_c, width_c, m_hc = c(ask), c(ask) - c(bid), mid_hc(ask, bid)
    flags = []
    if mtt < LATE_HOLD_MIN:
        flags.append("HOLD_LATE")
    nm = ctx.get("news_mate_min")
    if nm is not None and nm < NEWS_HOLD_MIN:
        flags.append("HOLD_NEWS")
    if leg["cls"] == "ANCHOR":
        if ask_c < PROT_MIN_ASK_C:
            return "BLOCK_PROT_UNDER_96", flags + ["BLOCK_PROT_UNDER_96"], None
        if width_c > ANCHOR_MAX_WIDTH_C:
            flags.append("HOLD_REQUOTE")
        elif width_c > WIDTH_HOLD_C:
            flags.append("ANCHOR_WIDE_REQUOTE_ONCE")                       # L770-3: not a block
    else:
        if leg["cls"] == "CORE_GL" and m_hc < CORE_MIN_MID_HC:
            return "BLOCK_UNDER_FLOOR", flags + ["BLOCK_UNDER_FLOOR"], None
        if width_c > WIDTH_HOLD_C:
            flags.append("HOLD_REQUOTE")
    k = ctx.get("k60_hc")
    if k is None:
        flags.append("STEAM_NOT_EVALUATED")                                # never PASS
    elif abs(k) >= KMOVE_REPRICE_HC:                                       # V1-D2
        if leg["cls"] == "ANCHOR" and ctx.get("ask_60_c") == ask_c:
            flags.append("WIDTH_CHANGE")                                   # L802-1(c): bid-side only
        else:
            flags.append("REPRICE")
    if leg["cls"] in ("BOOSTER", "CORE_GL"):
        bm, ba = ctx.get("book_move_aligned"), ctx.get("book_age_min")
        if bm is None or ba is None or ba > BOOK_MAX_AGE_MIN:
            flags.append("SHARP_NOT_EVALUATED")
        elif bm <= -BOOK_MOVE_HOLD_PTS and (k is None or abs(k) < KMOVE_FLAT_HC):
            flags.append("HOLD_BOOK_MOVE")
    holds = [f for f in flags if f.startswith("HOLD")]
    if holds:
        return holds[0], flags, None
    p = m_hc / 200.0
    if "REPRICE" in flags:
        return "REPRICE", flags, p
    return "PLACE_OK", flags, p


def price_memory_flag(sport, mid_first_hc, mid_now_hc):
    """CLA-765 L4 shadow only. On HZ (report §3.1) the memory price has no Brier gain outside NCAAB,
    so for non-NCAAB legs it is logged and never used as p_leg."""
    if mid_first_hc is None or mid_now_hc is None:
        return None
    risen = mid_now_hc - mid_first_hc >= KMOVE_FLAT_HC
    return {"risen_1c": risen, "p_memory": min(mid_first_hc, mid_now_hc) / 200.0,
            "use_for_p_leg": False if str(sport).upper() != "NCAAB" else None}


def sticky_pick(build_pick, fresh, gate):
    """S770-2. fresh: {leg_id: mid_now_hc}. gate(leg_id) -> bool. Returns (leg, repick_reason, alt)."""
    ok = {k: v for k, v in fresh.items() if gate(k)}
    alt = min(ok, key=lambda k: (-ok[k], k)) if ok else None               # V1-D7
    if build_pick in ok:
        return build_pick, None, alt
    if not ok:
        return None, "NO_ELIGIBLE", None
    return alt, "HARD_GATE", alt


def _dabble_select(pool, cap):
    best = {}
    for x in pool:
        u = x["unit"]
        if u not in best or (-x["mid_hc"], x["leg"]) < (-best[u]["mid_hc"], best[u]["leg"]):
            best[u] = x
    per_game, legs = {}, []
    for x in sorted(best.values(), key=lambda r: (-r["mid_hc"], r["leg"])):  # V1-D8
        if per_game.get(x["game"], 0) >= cap:
            continue
        per_game[x["game"]] = per_game.get(x["game"], 0) + 1
        legs.append(x)
        if len(legs) == DABBLE_LEGS:
            break
    return legs


def dabble_build(cands, build_ts):
    """cands: list of dict(leg, unit, game, sport, tip_ts, mid_hc). Returns dict with the primary slip
    (cap 2, used) and the D802-1 shadow slip (cap 3, logged only). Exactly 16 legs or SHORT."""
    pool = [x for x in cands
            if str(x["sport"]).upper() in CORE6 - LIVE_EXCLUDED
            and x.get("tip_ts") is not None
            and x["tip_ts"] >= build_ts + DABBLE_GAME_AFTER_BUILD_S
            and x["mid_hc"] >= DABBLE_MIN_MID_HC]
    out = {}
    for name, cap in (("primary", DABBLE_PER_GAME), ("shadow_cap3", DABBLE_PER_GAME_SHADOW)):
        legs = _dabble_select(pool, cap)
        full = len(legs) == DABBLE_LEGS
        out[name] = {"status": "OK_16" if full else "SHORT(%d)" % len(legs),
                     "legs": legs if full else [],
                     "exp_hits_mid": round(sum(x["mid_hc"] for x in legs) / 200.0, 3) if full else None}
    return out


def shadow_row(ticket_req_id, leg, ctx, result, extra=None):
    action, flags, p_leg = result
    row = {"schema": "cla802.live_layer.v2", "ticket_req_id": ticket_req_id,
           "leg": leg.get("leg"), "class": leg["cls"], "sport": leg.get("sport"),
           "submit_ts": ctx.get("now_ts"),
           "minutes_to_tip": None if leg.get("tip_ts") is None else round((leg["tip_ts"] - ctx["now_ts"]) / 60.0),
           "ask_c": None if ctx.get("ask") is None else c(ctx["ask"]),
           "bid_c": None if ctx.get("bid") is None else c(ctx["bid"]),
           "k_move_60_hc": ctx.get("k60_hc"),
           "steam_status": "NOT_EVALUATED" if ctx.get("k60_hc") is None else "EVALUATED",
           "news_status": ("OWN_CHECKED" if ctx.get("news_own") is not None else
                           "TEAM_CHECKED" if ctx.get("team_injury_ok") is True else "NOT_EVALUATED"),
           "action": action, "flags": flags, "p_leg": p_leg, "outcome": None}
    if extra:
        row.update(extra)
    return row


def pool_k60_rows(lines):
    """Python twin of stage_k60_pool.jq (CLA-676 pool_panel rows). Generator of shadow dicts."""
    fam_of = {"prot_yes_floor": "ANCHOR", "team_total_no": "BOOSTER", "tail_total_no": "BOOSTER",
              "game_total_no": "BOOSTER", "spread_no": "BOOSTER", "moneyline_yes": "CORE_GL",
              "team_total_yes": "CORE_GL"}
    rows = [json.loads(s) for s in lines if s.strip()]
    builds = sorted({r["b"] for r in rows})
    keep = []
    for r in rows:
        f = fam_of.get(r.get("lt"))
        if (f and r.get("ph") == "pregame" and r.get("lead") is not None and r["lead"] >= 180
                and r.get("a") is not None and r.get("bi") is not None and r["bi"] > 0
                and str(r.get("sp", "")).upper() in CORE6 - LIVE_EXCLUDED):
            r = dict(r, fam=f, mid_hc=mid_hc(r["a"], r["bi"]))
            keep.append(r)
    hist = {}
    for r in keep:
        hist.setdefault(r["tk"] + ":" + r["sd"], {})[r["b"]] = r
    for r in keep:
        if r["fam"] == "ANCHOR" and c(r["a"]) < PROT_MIN_ASK_C:
            continue
        p = hist[r["tk"] + ":" + r["sd"]]
        win = [b for b in builds if r["b"] - K60_WINDOW_S[1] <= b <= r["b"] - K60_WINDOW_S[0]]
        have = [b for b in win if b in p]
        bb = min(have, key=lambda b: abs(b - (r["b"] - 3600))) if have else None
        q = p[bb] if bb is not None else None
        k = None if q is None else r["mid_hc"] - q["mid_hc"]
        wc = int(round(r["w"] * 100))
        if r["fam"] == "ANCHOR":
            wa = "HOLD_REQUOTE" if wc > 8 else "REQUOTE_ONCE_THEN_ASK" if wc > 4 else "OK"
        else:
            wa = "HOLD_REQUOTE" if wc > 4 else "OK"
        yield {"schema": "cla802.k60_pool.v1", "leg": r["tk"] + ":" + r["sd"], "fam": r["fam"],
               "sp": r["sp"], "gk": r["gk"], "b": r["b"], "bp": r["bp"], "lead_pool": r["lead"],
               "ask_c": c(r["a"]), "bid_c": c(r["bi"]), "width_c": wc, "mid_now": r["mid_hc"] / 200.0,
               "m60": None if q is None else q["mid_hc"] / 200.0,
               "m60_age_min": None if bb is None else round((r["b"] - bb) / 60.0),
               "k_move_60_hc": k,
               "steam_status": ("EVALUATED" if k is not None else
                                "NOT_EVALUATED_NO_BUILD" if not win else "NOT_EVALUATED_LEG_ABSENT"),
               "reprice": k is not None and abs(k) >= KMOVE_REPRICE_HC,
               "anchor_crossed_96": r["fam"] == "ANCHOR" and q is not None and c(q["a"]) < PROT_MIN_ASK_C,
               "width_action": wa}


def _selftest():
    now = 1_000_000
    anchor = {"cls": "ANCHOR", "tip_ts": now + 3 * 3600, "mid_build": 0.975, "sport": "NBA", "leg": "A"}
    base = {"now_ts": now, "quote_age_s": 30, "news_own": False, "team_injury_ok": True,
            "news_mate_min": None, "k60_hc": 0, "book_move_aligned": None, "book_age_min": None}
    # 1 wide anchor (6c) at a 98c ask: re-quote once, not blocked (L770-3); p_leg = mid
    a, f, p = live_leg_check(anchor, dict(base, ask=0.98, bid=0.92))
    assert a == "PLACE_OK" and "ANCHOR_WIDE_REQUOTE_ONCE" in f and abs(p - 0.95) < 1e-9
    # 2 anchor ask under 96c blocks
    assert live_leg_check(anchor, dict(base, ask=0.95, bid=0.93))[0] == "BLOCK_PROT_UNDER_96"
    # 3 in play blocks on the schedule clock
    assert live_leg_check(dict(anchor, tip_ts=now - 60), dict(base, ask=0.98, bid=0.97))[0] == "BLOCK_INPLAY"
    # 4 no clock fails closed (V1-D4); v1 raised KeyError
    assert live_leg_check(dict(anchor, tip_ts=None), dict(base, ask=0.98, bid=0.97))[0] == "BLOCK_NO_CLOCK"
    # 5 anchor without an own-player injury check fails closed
    assert live_leg_check(anchor, dict(base, ask=0.98, bid=0.97, news_own=None))[0] == "BLOCK_NO_INJURY_CHECK"
    # 6 game-line booster with news_own None but team check done is NOT blocked (V1-D1)
    boost = {"cls": "BOOSTER", "tip_ts": now + 7200, "mid_build": 0.88, "sport": "NHL", "leg": "B"}
    a, f, p = live_leg_check(boost, dict(base, ask=0.89, bid=0.87, news_own=None))
    assert a == "PLACE_OK" and "SHARP_NOT_EVALUATED" in f and abs(p - 0.88) < 1e-9
    # 7 the same booster with no team check fails closed
    assert live_leg_check(boost, dict(base, ask=0.89, bid=0.87, team_injury_ok=None))[0] == "BLOCK_NO_INJURY_CHECK"
    # 8 an exact 2c move made of half-cent mids reprices (V1-D2): 0.92->0.90 as (0.93+0.91)/2 vs (0.91+0.89)/2
    hist = [(now - 3600, 0.91, 0.89), (now, 0.93, 0.91)]
    k, m60, age, st = k_move_60(hist, now)
    assert st == "EVALUATED" and k == 4 and age == 3600
    a, f, _ = live_leg_check(dict(boost, cls="CORE_GL"), dict(base, ask=0.93, bid=0.91, k60_hc=k))
    assert a == "REPRICE" and "REPRICE" in f
    # 8b anchor: mid fell 2c with an unchanged 98c ask (bid withdrew) -> WIDTH_CHANGE, not REPRICE
    a, f, p = live_leg_check(anchor, dict(base, ask=0.98, bid=0.93, k60_hc=-4, ask_60_c=98))
    assert a == "PLACE_OK" and "WIDTH_CHANGE" in f and "REPRICE" not in f and abs(p - 0.955) < 1e-9
    # 9 no snapshot in the 50-70 min window -> NOT_EVALUATED, still placeable, never PASS
    assert k_move_60([(now - 1800, 0.9, 0.88), (now, 0.9, 0.88)], now)[3] == "NOT_EVALUATED"
    a, f, _ = live_leg_check(anchor, dict(base, ask=0.98, bid=0.97, k60_hc=None))
    assert a == "PLACE_OK" and "STEAM_NOT_EVALUATED" in f
    # 10 booster: book moved against by 1.5 pts and Kalshi flat -> hold
    a, _, _ = live_leg_check(boost, dict(base, ask=0.89, bid=0.87, book_move_aligned=-1.5, book_age_min=5))
    assert a == "HOLD_BOOK_MOVE"
    # 11 last 20 minutes -> HOLD_LATE
    assert live_leg_check(dict(anchor, tip_ts=now + 600), dict(base, ask=0.98, bid=0.97))[0] == "HOLD_LATE"
    # 12 non-core sport and NCAAB block
    assert live_leg_check(dict(anchor, sport="EPL"), dict(base, ask=0.98, bid=0.97))[0] == "BLOCK_NON_CORE_SPORT"
    assert live_leg_check(dict(anchor, sport="NCAAB"), dict(base, ask=0.98, bid=0.97))[0] == "BLOCK_NCAAB"
    # 13 crossed book fails closed (V1-D5)
    assert live_leg_check(anchor, dict(base, ask=0.97, bid=0.98))[0] == "BLOCK_NO_TWO_SIDED_QUOTE"
    # 14 sticky pick keeps the build leg though another rose; alt only from gated legs (V1-D7)
    leg, why, alt = sticky_pick("A", {"A": 186, "B": 192, "C": 196}, lambda k: k != "C")
    assert leg == "A" and why is None and alt == "B"
    leg, why, alt = sticky_pick("A", {"A": 186, "B": 192}, lambda k: k != "A")
    assert leg == "B" and why == "HARD_GATE"
    # 15 price memory is logged, never used outside NCAAB
    pm = price_memory_flag("NBA", 186, 190)
    assert pm["risen_1c"] and abs(pm["p_memory"] - 0.93) < 1e-9 and pm["use_for_p_leg"] is False
    # 16 Dabble: 6 games x 3 eligible units. Cap 2 -> SHORT(12); cap-3 shadow -> 16 (report §3.4 shape)
    cands = [{"leg": "L%02d" % i, "unit": "U%02d" % i, "game": "G%d" % (i // 3), "sport": "NBA",
              "tip_ts": now + 7200, "mid_hc": 190} for i in range(18)]
    cands.append({"leg": "X", "unit": "UX", "game": "GX", "sport": "NCAAB", "tip_ts": now + 7200, "mid_hc": 198})
    cands.append({"leg": "E", "unit": "UE", "game": "GE", "sport": "NHL", "tip_ts": now + 600, "mid_hc": 198})
    cands.append({"leg": "S", "unit": "US", "game": "GS", "sport": "UFC", "tip_ts": now + 7200, "mid_hc": 198})
    d = dabble_build(cands, now)
    assert d["primary"]["status"] == "SHORT(12)" and d["primary"]["legs"] == []
    assert d["shadow_cap3"]["status"] == "OK_16" and len(d["shadow_cap3"]["legs"]) == 16
    assert all(x["sport"] == "NBA" for x in d["shadow_cap3"]["legs"])
    assert abs(d["shadow_cap3"]["exp_hits_mid"] - 15.2) < 1e-9
    # 17 shadow row: game line with team check reports TEAM_CHECKED
    r = shadow_row("T1", boost, dict(base, ask=0.89, bid=0.87, news_own=None),
                   live_leg_check(boost, dict(base, ask=0.89, bid=0.87, news_own=None)))
    assert r["news_status"] == "TEAM_CHECKED" and r["action"] == "PLACE_OK" and r["ask_c"] == 89
    print("PASS")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    elif "--pool-k60" in sys.argv:
        path = sys.argv[sys.argv.index("--pool-k60") + 1]
        with open(path) as fh:
            for row in pool_k60_rows(fh):
                print(json.dumps(row, separators=(",", ":")))
