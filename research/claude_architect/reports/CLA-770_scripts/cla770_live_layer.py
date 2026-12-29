"""CLA-770 live layer for the CLA-733 compliant sub-ticket and Dabble 16 (research prototype).

NOT EXECUTED in the CLA-770 runner (python3 needs approval). Stdlib only, pure functions, no I/O,
no network, no orders. Run:  python3 -I cla770_live_layer.py --selftest   (expect PASS)

Never boosts a leg: every live input can only hold, re-price or block (report section 4.1).
"""
import sys

PROT_MIN_ASK = 0.96
CORE_MIN_MID = 0.90
MAX_REQUOTE_AGE_S = 120
NEWS_HOLD_MIN = 20
LATE_HOLD_MIN = 20
WIDTH_HOLD_C = 4
ANCHOR_MAX_WIDTH_C = 8          # placer max_spread; L770-3
KMOVE_REPRICE = 0.02
BOOK_MOVE_HOLD_PTS = 1.0
BOOK_MAX_AGE_MIN = 15
DABBLE_LEGS = 16
DABBLE_PER_GAME = 2
DABBLE_GAME_AFTER_BUILD_S = 1800


def live_leg_check(leg, ctx):
    """leg: dict(cls in ANCHOR|BOOSTER|CORE_GL, tip_ts, mid_build, sport)
    ctx: dict(now_ts, ask, bid, quote_age_s, mid_60m (or None), news_own (bool or None),
              news_mate_min (or None), book_move_aligned (or None), book_age_min (or None))
    Returns (action, flags, p_leg)."""
    flags = []
    if leg.get("sport", "").upper() in ("NCAAB", "CBB"):
        return "BLOCK_NCAAB", ["BLOCK_NCAAB"], None
    mtt = (leg["tip_ts"] - ctx["now_ts"]) / 60.0
    if mtt < 0:
        return "BLOCK_INPLAY", ["BLOCK_INPLAY"], None
    if ctx.get("news_own") is None:
        return "BLOCK_NO_INJURY_CHECK", ["BLOCK_NO_INJURY_CHECK"], None   # fail closed (CLA-650)
    if ctx["news_own"]:
        return "BLOCK_OWN_NEWS", ["BLOCK_OWN_NEWS"], None
    ask, bid = ctx.get("ask"), ctx.get("bid")
    if ask is None or bid is None or bid <= 0:
        return "BLOCK_NO_TWO_SIDED_QUOTE", ["BLOCK_NO_TWO_SIDED_QUOTE"], None
    if ctx.get("quote_age_s") is None or ctx["quote_age_s"] > MAX_REQUOTE_AGE_S:
        return "HOLD_REQUOTE", ["REQUOTE_STALE"], None
    mid = (ask + bid) / 2.0
    width_c = round((ask - bid) * 100)
    if mtt < LATE_HOLD_MIN:
        flags.append("HOLD_LATE")
    nm = ctx.get("news_mate_min")
    if nm is not None and nm < NEWS_HOLD_MIN:
        flags.append("HOLD_NEWS")
    if leg["cls"] == "ANCHOR":
        if ask < PROT_MIN_ASK:
            return "BLOCK_PROT_UNDER_96", flags + ["BLOCK_PROT_UNDER_96"], None
        if width_c > ANCHOR_MAX_WIDTH_C:
            flags.append("HOLD_REQUOTE")
        elif width_c > WIDTH_HOLD_C:
            flags.append("ANCHOR_WIDE_REQUOTE_ONCE")     # L770-3: not a block
    else:
        if width_c > WIDTH_HOLD_C:
            flags.append("HOLD_REQUOTE")
        if leg["cls"] == "CORE_GL" and mid < CORE_MIN_MID:
            return "BLOCK_UNDER_FLOOR", flags + ["BLOCK_UNDER_FLOOR"], None
    m60 = ctx.get("mid_60m")
    if m60 is None:
        flags.append("STEAM_NOT_EVALUATED")             # never PASS
    elif abs(mid - m60) >= KMOVE_REPRICE:
        flags.append("REPRICE")
    if leg["cls"] in ("BOOSTER", "CORE_GL"):
        bm, ba = ctx.get("book_move_aligned"), ctx.get("book_age_min")
        if bm is None or ba is None or ba > BOOK_MAX_AGE_MIN:
            flags.append("SHARP_NOT_EVALUATED")
        elif bm <= -BOOK_MOVE_HOLD_PTS and (m60 is None or abs(mid - m60) < 0.01):
            flags.append("HOLD_BOOK_MOVE")
    holds = [f for f in flags if f.startswith("HOLD")]
    if holds:
        return holds[0], flags, None
    if "REPRICE" in flags:
        return "REPRICE", flags, mid
    return "PLACE_OK", flags, mid


def sticky_pick(build_pick, fresh, gate):
    """S770-2. build_pick: leg id chosen at build. fresh: {leg_id: mid_now}. gate(leg_id) -> True if it passes.
    Returns (leg_id, repick_reason or None, alt_repick_leg)."""
    alt = max(fresh, key=lambda k: fresh[k]) if fresh else None
    if build_pick in fresh and gate(build_pick):
        return build_pick, None, alt
    ok = {k: v for k, v in fresh.items() if gate(k)}
    if not ok:
        return None, "NO_ELIGIBLE", alt
    top = max(ok.values())
    tied = sorted(k for k, v in ok.items() if v >= top - 0.005)
    return tied[0], "HARD_GATE", alt


def dabble_build(cands, build_ts):
    """cands: list of dict(leg, unit, game, sport, tip_ts, mid). Returns (status, legs)."""
    pool = [c for c in cands
            if c["sport"].upper() not in ("NCAAB", "CBB")
            and c["tip_ts"] >= build_ts + DABBLE_GAME_AFTER_BUILD_S
            and c["mid"] >= 0.90]
    best = {}
    for c in pool:
        if c["unit"] not in best or c["mid"] > best[c["unit"]]["mid"]:
            best[c["unit"]] = c
    per_game, legs = {}, []
    for c in sorted(best.values(), key=lambda x: -x["mid"]):
        if per_game.get(c["game"], 0) >= DABBLE_PER_GAME:
            continue
        per_game[c["game"]] = per_game.get(c["game"], 0) + 1
        legs.append(c)
        if len(legs) == DABBLE_LEGS:
            return "OK_16", legs
    return "SHORT(%d)" % len(legs), []


def _selftest():
    now = 1_000_000
    anchor = {"cls": "ANCHOR", "tip_ts": now + 3 * 3600, "mid_build": 0.975, "sport": "NBA"}
    base = {"now_ts": now, "quote_age_s": 30, "news_own": False, "news_mate_min": None,
            "mid_60m": 0.975, "book_move_aligned": None, "book_age_min": None}
    # 1 wide anchor 5-7c at 96c+ ask: requote once, not blocked (L770-3)
    a, f, p = live_leg_check(anchor, dict(base, ask=0.98, bid=0.92, mid_60m=0.95))
    assert a == "PLACE_OK" and "ANCHOR_WIDE_REQUOTE_ONCE" in f and abs(p - 0.95) < 1e-9
    # 2 anchor ask under 96c blocks
    assert live_leg_check(anchor, dict(base, ask=0.95, bid=0.93))[0] == "BLOCK_PROT_UNDER_96"
    # 3 in play blocks from schedule clock
    assert live_leg_check(dict(anchor, tip_ts=now - 60), dict(base, ask=0.98, bid=0.97))[0] == "BLOCK_INPLAY"
    # 4 missing injury check fails closed
    assert live_leg_check(anchor, dict(base, ask=0.98, bid=0.97, news_own=None))[0] == "BLOCK_NO_INJURY_CHECK"
    # 5 no 60-min history -> NOT_EVALUATED flag, still placeable
    a, f, _ = live_leg_check(anchor, dict(base, ask=0.98, bid=0.97, mid_60m=None))
    assert a == "PLACE_OK" and "STEAM_NOT_EVALUATED" in f
    # 6 booster: book moved against, Kalshi flat -> hold
    boost = {"cls": "BOOSTER", "tip_ts": now + 7200, "mid_build": 0.88, "sport": "NHL"}
    a, f, _ = live_leg_check(boost, dict(base, ask=0.89, bid=0.87, mid_60m=0.88,
                                         book_move_aligned=-1.5, book_age_min=5))
    assert a == "HOLD_BOOK_MOVE"
    # 7 last 20 minutes -> HOLD_LATE
    assert live_leg_check(dict(anchor, tip_ts=now + 600), dict(base, ask=0.98, bid=0.97))[0] == "HOLD_LATE"
    # 8 sticky pick keeps the build leg even if another rose above it
    leg, why, alt = sticky_pick("A", {"A": 0.93, "B": 0.96}, lambda k: True)
    assert leg == "A" and why is None and alt == "B"
    # 9 Dabble: 15 eligible units -> SHORT, never padded; NCAAB and early games excluded
    c = [{"leg": "L%d" % i, "unit": "U%d" % i, "game": "G%d" % (i // 2), "sport": "NBA",
          "tip_ts": now + 7200, "mid": 0.95} for i in range(15)]
    c.append({"leg": "X", "unit": "UX", "game": "GX", "sport": "NCAAB", "tip_ts": now + 7200, "mid": 0.99})
    c.append({"leg": "E", "unit": "UE", "game": "GE", "sport": "NHL", "tip_ts": now + 600, "mid": 0.99})
    s, legs = dabble_build(c, now)
    assert s == "SHORT(15)" and legs == []
    c.append({"leg": "L15", "unit": "U15", "game": "G99", "sport": "NHL", "tip_ts": now + 7200, "mid": 0.94})
    s, legs = dabble_build(c, now)
    assert s == "OK_16" and len(legs) == 16
    print("PASS")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
