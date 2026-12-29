#!/usr/bin/env python3
"""CLA-778 live/sharp layer for the CLA-726 leg rules (research prototype, NOT executed).

Applies the CLA-726 admission rules (L0-L10) on the *submit* quote, then the CLA-778
live/sharp layer (LS1-LS9): re-quote binding, price source, steam tag, injury-news hold,
verified clock, anchor re-verify, model staleness, Dabble timing feasibility.

Research only: reads a pool JSON and optional re-quote JSON, writes shadow JSONL rows.
It never talks to Kalshi, never places orders, never sends RFQs.

Usage:
  python3 -I cla778_live_layer.py --selftest
  python3 -I cla778_live_layer.py --pool data/prewarm_pool/latest_pool.json \
      --t-submit 2026-12-28T10:45:00-08:00 --out /tmp/cla778_shadow.jsonl
"""
import argparse
import datetime as dt
import json
import math
import sys

SCHEMA_LEG = "cla778.live_layer.leg.v1"
SCHEMA_TICKET = "cla778.live_layer.ticket.v1"
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}  # NCAAB is research-only (blocked on live tickets)
RESEARCH_SPORTS = CORE_SPORTS | {"NCAAB"}
GAME_NO_TYPES = {"spread_no", "team_total_no", "tail_total_no"}
MAX_QUOTE_AGE_S = 120
NEWS_HOLD_MIN = 20          # CLA-114: Kalshi lags ESPN injury news 10-20 min
MODEL_STALE_H = 6.0
STEAM_C = 2                 # tag only (CLA-778 N1: absorbed by the current mid)
BOOK_UNABSORBED_C = 4       # CLA-640: book moved >= 4c against, Kalshi mid did not
DABBLE_BUFFER_MIN = 15


def ts(s):
    if s is None:
        return None
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def mid_width(ask, bid):
    if ask is None or bid is None:
        return None, None
    return (ask + bid) / 2.0, round((ask - bid) * 100)


def cla726_action(leg, vm):
    """CLA-726 L0-L10 on the submit quote. First match wins."""
    sport = (leg.get("sport") or "").upper()
    lt = leg.get("leg_type") or ""
    ask, bid = leg.get("side_ask"), leg.get("side_bid")
    if sport not in RESEARCH_SPORTS:
        return "BLOCK_SPORT"
    if sport == "NCAAB":
        return "BLOCK_NCAAB"
    if vm is None:
        return "BLOCK_NO_CLOCK"
    if vm < 2:
        return "BLOCK_INPLAY"
    if ask is None or bid is None or bid < 0.30:
        return "BLOCK_NO_QUOTE"
    mid, w = mid_width(ask, bid)
    is_prop_yes = leg.get("side") == "yes" and ("prop" in (leg.get("kind") or "") or lt.startswith("prot_") or lt.startswith("prop_"))
    if is_prop_yes and not leg.get("protected"):
        return "BLOCK_UNPROT_YES"
    if lt == "prot_yes_floor" and ask < 0.96:
        return "BLOCK_PROT_UNDER_96"
    if w > 4:
        return "HOLD_WIDE"
    if lt == "prot_yes_floor":
        return "ANCHOR_OK"
    if ask >= 0.98:
        return "FILLER_98"
    if lt in GAME_NO_TYPES and 0.85 <= mid < 0.90:
        return "BOOSTER_OK"
    if mid >= 0.90:
        return "CORE_OK"
    return "BOOSTER_ONLY"


def live_layer(leg, t_submit, build=None, news=None, book=None):
    """Return a shadow row with the binding action at t_submit.

    leg   : pool leg re-quoted at t_submit (side_ask, side_bid, quote_utc, start_utc, start_source ...)
    build : the same leg as it was at build time (optional), for anchor flips and drift tags
    news  : {"label_changed_utc": iso or None} for the player (optional)
    book  : {"book_move_c_against": int, "kalshi_move_c_against": int, "book_last_update_utc": iso} (optional)
    """
    holds, tags = [], []
    start = ts(leg.get("start_utc"))
    src = leg.get("start_source") or ""
    vm = None
    if start is not None and "unreliable" not in src:
        vm = (start - t_submit).total_seconds() / 60.0
    q_t = ts(leg.get("quote_utc"))
    q_age = None if q_t is None else (t_submit - q_t).total_seconds()
    if q_age is None or q_age > MAX_QUOTE_AGE_S:
        holds.append("LS1_REQUOTE_STALE_QUOTE")
    act = cla726_action(leg, vm)
    if "unreliable" in src:
        tags.append("LS5_UNRELIABLE_START_SOURCE")
    if vm is not None and 2 <= vm < 15:
        tags.append("S726_LATE_2_15")
    mid, w = mid_width(leg.get("side_ask"), leg.get("side_bid"))
    if build is not None:
        b_act = build.get("act") or cla726_action(build, vm)
        if b_act == "ANCHOR_OK" and act != "ANCHOR_OK":
            holds.append("LS6_ANCHOR_FLIPPED_SWITCH_PLAYER")
        bm, _ = mid_width(build.get("side_ask"), build.get("side_bid"))
        if bm is not None and mid is not None:
            mv = round((mid - bm) * 100)
            if mv >= STEAM_C:
                tags.append("STEAM_UP2")
            elif mv <= -STEAM_C:
                tags.append("STEAM_DN2")
    if news and news.get("label_changed_utc"):
        age_min = (t_submit - ts(news["label_changed_utc"])).total_seconds() / 60.0
        if age_min < NEWS_HOLD_MIN:
            holds.append("LS4_NEWS_HOLD")
    if book:
        if book.get("book_last_update_utc") is None:
            tags.append("LS3_BOOK_STAMP_MISSING")
        elif book.get("book_move_c_against", 0) >= BOOK_UNABSORBED_C and book.get("kalshi_move_c_against", 0) < 2:
            holds.append("LS3_UNABSORBED_BOOK_STEAM")
    else:
        tags.append("LS3_BOOK_STAMP_MISSING")
    mg = ts(leg.get("model_generated"))
    if mg is not None and (t_submit - mg).total_seconds() / 3600.0 > MODEL_STALE_H:
        tags.append("LS7_MODEL_STALE")
    binding = act if not holds or not act.endswith("_OK") else "HOLD_" + holds[0]
    return {
        "schema": SCHEMA_LEG,
        "t_submit": t_submit.isoformat(),
        "leg": f"{leg.get('ticker')}:{leg.get('side')}",
        "sport": leg.get("sport"), "game_key": leg.get("game_key"), "leg_type": leg.get("leg_type"),
        "player": leg.get("player"),
        "ask": leg.get("side_ask"), "bid": leg.get("side_bid"),
        "mid": None if mid is None else round(mid, 4), "width_c": w,
        "p_leg": None if mid is None else round(mid, 4),   # LS2: submit mid, no learned offset
        "quote_age_s": None if q_age is None else round(q_age),
        "verified_min_to_start": None if vm is None else round(vm, 1),
        "start_source": src,
        "cla726_action": act, "binding_action": binding,
        "holds": holds, "tags": tags,
    }


def dabble_eligible(row, t_finalize):
    """LS8: a Dabble leg must start at least DABBLE_BUFFER_MIN after the finalize time."""
    vm = row.get("verified_min_to_start")
    if vm is None:
        return False
    t_sub = ts(row["t_submit"])
    start = t_sub + dt.timedelta(minutes=vm)
    return start >= t_finalize + dt.timedelta(minutes=DABBLE_BUFFER_MIN)


def ticket_summary(rows, label, target_posted=None):
    ok = [r for r in rows if r["binding_action"].endswith("_OK")]
    asks = [r["ask"] for r in ok]
    mids = [r["mid"] for r in ok]
    ln_post = sum(math.log(1 / a) for a in asks) if asks else 0.0
    out = {
        "schema": SCHEMA_TICKET, "label": label, "n_legs": len(ok),
        "n_games": len({r["game_key"] for r in ok}),
        "n_anchor": sum(r["binding_action"] == "ANCHOR_OK" for r in ok),
        "posted_x": round(math.exp(ln_post), 3),
        "mid_fair_x": round(math.prod(1 / m for m in mids), 3) if mids else None,
        "p_all_mid": round(math.prod(mids), 4) if mids else None,
        "exp_miss": round(sum(1 - m for m in mids), 3),
        "n_holds": sum(1 for r in rows if r["holds"]),
        "anchor_flips": sum("LS6_ANCHOR_FLIPPED_SWITCH_PLAYER" in r["holds"] for r in rows),
        "book_stamp_missing": sum("LS3_BOOK_STAMP_MISSING" in r["tags"] for r in rows),
    }
    if target_posted:
        gap = math.log(target_posted) - ln_post
        out.update({"target_posted_x": target_posted, "ln_gap": round(max(0.0, gap), 3),
                    "rung_verdict": "RUNG_OK" if gap <= 0 else "RUNG_SHORT"})
    if out["n_anchor"] == 0:
        out["rung_verdict"] = "NO_PROTECTED_ANCHOR"
    return out


def _selftest():
    T = ts("2026-12-28T10:45:00-08:00")
    base = {"ticker": "X", "side": "yes", "sport": "NBA", "game_key": "26DEC28MINDEN",
            "kind": "prot_prop", "leg_type": "prot_yes_floor", "protected": True,
            "side_ask": 0.98, "side_bid": 0.95, "quote_utc": "2026-12-28T18:44:30+00:00",
            "start_utc": "2026-12-29T03:40:00+00:00", "start_source": "odds_api_commence",
            "model_generated": "2026-12-28T04:12:53+00:00"}
    fails = []

    def chk(name, cond):
        if not cond:
            fails.append(name)

    r = live_layer(base, T, book={"book_last_update_utc": None})
    chk("anchor_ok", r["binding_action"] == "ANCHOR_OK")
    chk("model_stale_tag", "LS7_MODEL_STALE" in r["tags"])
    r = live_layer(dict(base, side_ask=0.95, side_bid=0.92), T, build=dict(base))
    chk("anchor_flip", r["cla726_action"] == "BLOCK_PROT_UNDER_96" and "LS6_ANCHOR_FLIPPED_SWITCH_PLAYER" in r["holds"])
    r = live_layer(dict(base, quote_utc="2026-12-28T18:30:00+00:00"), T)
    chk("stale_quote_hold", r["binding_action"].startswith("HOLD_LS1"))
    r = live_layer(dict(base, start_source="kalshi_occurrence_datetime(unreliable)"), T)
    chk("unreliable_clock", r["cla726_action"] == "BLOCK_NO_CLOCK")
    r = live_layer(dict(base, start_utc="2026-12-28T18:40:00+00:00"), T)
    chk("inplay", r["cla726_action"] == "BLOCK_INPLAY")
    r = live_layer(dict(base, start_utc="2026-12-28T18:55:00+00:00"), T)
    chk("late_tag", "S726_LATE_2_15" in r["tags"] and r["cla726_action"] == "ANCHOR_OK")
    r = live_layer(base, T, news={"label_changed_utc": "2026-12-28T18:35:00+00:00"})
    chk("news_hold", "LS4_NEWS_HOLD" in r["holds"])
    gl = dict(base, kind="game", leg_type="spread_no", side="no", protected=False, side_ask=0.88, side_bid=0.87)
    chk("booster", live_layer(gl, T)["cla726_action"] == "BOOSTER_OK")
    chk("core", live_layer(dict(gl, side_ask=0.94, side_bid=0.93), T)["cla726_action"] == "CORE_OK")
    chk("ncaab", live_layer(dict(gl, sport="NCAAB"), T)["cla726_action"] == "BLOCK_NCAAB")
    chk("soccer", live_layer(dict(gl, sport="EPL"), T)["cla726_action"] == "BLOCK_SPORT")
    chk("unabsorbed_book", "LS3_UNABSORBED_BOOK_STEAM" in live_layer(
        dict(gl, side_ask=0.94, side_bid=0.93), T,
        book={"book_last_update_utc": "2026-12-28T18:40:00+00:00", "book_move_c_against": 5, "kalshi_move_c_against": 0})["holds"])
    early = live_layer(dict(gl, side_ask=0.95, side_bid=0.94, start_utc="2026-12-28T19:00:00+00:00"), T)
    chk("dabble_early_excluded", not dabble_eligible(early, ts("2026-12-28T14:30:00-08:00")))
    late = live_layer(dict(gl, side_ask=0.95, side_bid=0.94), T)
    chk("dabble_late_ok", dabble_eligible(late, ts("2026-12-28T14:30:00-08:00")))
    s = ticket_summary([live_layer(base, T), late], "SELFTEST", target_posted=220)
    chk("rung_short", s["rung_verdict"] == "RUNG_SHORT" and s["n_anchor"] == 1)
    print("PASS" if not fails else "FAIL " + ",".join(fails))
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pool")
    ap.add_argument("--build-pool", help="earlier pool (build time) for anchor-flip and drift tags")
    ap.add_argument("--t-submit")
    ap.add_argument("--slate", default=None, help="game_key substring, e.g. 26DEC28")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(_selftest())
    pool = json.load(open(a.pool))
    gen = pool.get("generated_pt")
    T = ts(a.t_submit) if a.t_submit else ts(gen)
    build = {}
    if a.build_pool:
        bp = json.load(open(a.build_pool))
        build = {f"{l['ticker']}:{l['side']}": l for l in bp.get("legs", [])}
    rows = []
    for leg in pool.get("legs", []):
        if a.slate and a.slate not in (leg.get("game_key") or ""):
            continue
        leg = dict(leg)
        leg.setdefault("quote_utc", ts(gen).astimezone(dt.timezone.utc).isoformat() if gen else None)
        rows.append(live_layer(leg, T, build=build.get(f"{leg['ticker']}:{leg['side']}")))
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(json.dumps(ticket_summary(rows, "POOL_ALL_OK")))


if __name__ == "__main__":
    main()
