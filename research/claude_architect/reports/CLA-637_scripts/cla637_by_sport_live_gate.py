#!/usr/bin/env python3
"""CLA-637 by-sport live / sharp-market gate -- SHADOW PROTOTYPE, UNEXECUTED.

Research only. This file never places orders, never sends or accepts RFQs, never opens
SQLite, and never reads credentials. It reads a JSONL pool of candidate legs that already
carry quote, steam, news and live-state fields (see SHADOW SCHEMA in the report, section 6.4),
and writes one shadow row per leg with an action in {PASS, REQUOTE, HOLD, VETO} plus
shadow-only flags. `live_effect` is always "none".

Usage (after Blaine approves any test run):
    python3 cla637_by_sport_live_gate.py --pool legs.jsonl --out shadow.jsonl [--now EPOCH]
    python3 cla637_by_sport_live_gate.py --score graded_shadow.jsonl

Before any use: map legs637.jsonl rows to the pool schema (quote_ts = t1, game_key = g,
in_latest_pool = False, now = tip), run the writer, fill outcome from y, run --score, and check
that the NBA+NHL "g_drop_not_in_latest_pool" cell reproduces res_t1d_prop_gate.json
(n 1,401; hit - mid -4.08 pp) to 2 decimals. Note: the replay vetoes on wide quotes first, so
filter width > 5c out of both sides of that comparison.
"""
import argparse, json, math, sys, time
from collections import defaultdict

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_TICKET_EXCLUDED = {"ncaab"}          # standing rule; research rows only

# Per-sport timing / staleness thresholds (seconds unless noted). Sources in report section 5.
CFG = {
    "nba":   dict(quote_max_age=20*60, game_lag_drop=180*60, news_hold=20*60, book_snap_max=10*60,
                  min_books=4, live_tape_max=60, live_quote_max=20, prot_floor=0.96, has_prot=True),
    "nhl":   dict(quote_max_age=20*60, game_lag_drop=180*60, news_hold=20*60, book_snap_max=10*60,
                  min_books=4, live_tape_max=20, live_quote_max=20, prot_floor=None, has_prot=False,
                  goalie_confirm_required=True),
    "nfl":   dict(quote_max_age=20*60, game_lag_drop=180*60, news_hold=20*60, book_snap_max=10*60,
                  min_books=4, live_tape_max=60, live_quote_max=20, prot_floor=0.96, has_prot=True,
                  itt_qb_alarm=2.5, total_drop_hold=1.5, pinnacle_max_age=20*60),
    "ncaaf": dict(quote_max_age=20*60, game_lag_drop=180*60, news_hold=20*60, book_snap_max=10*60,
                  min_books=4, live_tape_max=60, live_quote_max=20, prot_floor=None, has_prot=False,
                  itt_qb_alarm=2.5, total_drop_hold=1.5, pinnacle_max_age=20*60),
    "mlb":   dict(quote_max_age=20*60, game_lag_drop=180*60, news_hold=20*60, book_snap_max=10*60,
                  min_books=4, live_tape_max=60, live_quote_max=20, prot_floor=None, has_prot=False,
                  requote_age=90*60, lineup_confirm_required=True),
    "ncaab": dict(quote_max_age=20*60, game_lag_drop=None, news_hold=20*60, book_snap_max=10*60,
                  min_books=4, live_tape_max=None, live_quote_max=None, prot_floor=None, has_prot=False),
}


def mid(ask, bid):
    """Standing anchor: mid if bid >= 0.30 else ask (CLA-470)."""
    if ask is None:
        return None
    if bid is not None and bid >= 0.30:
        return (ask + bid) / 2.0
    return ask


def is_prop(leg):
    t = leg.get("ticker", "")
    return any(k in t for k in ("PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "REC", "RSH", "PASS", "TD", "GOAL", "SOG", "KS"))


def gate(leg, now, game_last_quote):
    """Return (action, reasons, shadow_flags). Ordered from hardest stop to softest."""
    sp = leg["sport"]
    reasons, flags = [], []
    if sp not in CORE6:
        return "VETO", ["non_core_sport"], flags
    c = CFG[sp]
    if sp in LIVE_TICKET_EXCLUDED:
        reasons.append("ncaab_live_excluded")          # row kept for research / placebo only
    side = leg.get("side", "yes")
    ask, bid = leg.get("ask"), leg.get("bid")
    m = mid(ask, bid)
    # 1. Protected Picks / *PROT rules (unchanged standing rules)
    if side == "yes" and is_prop(leg):
        if "PROT" not in leg.get("ticker", ""):
            return "VETO", reasons + ["yes_prop_not_prot"], flags
        if c["prot_floor"] is not None and m is not None and m < c["prot_floor"]:
            return "VETO", reasons + ["prot_yes_sub96"], flags
    # 2. Quote width trap (CLA-125): wide or one-sided books carry fake mids
    if ask is None or bid is None or ask - bid > 0.05:
        return "VETO", reasons + ["quote_width_or_one_sided"], flags
    # 3. Staleness of our own quote
    q_age = now - leg["quote_ts"]
    if q_age > c["quote_max_age"]:
        reasons.append("quote_age")
    # 4. G_DROP: leg stopped being served while its game kept updating (T1d: -4.08 pp, z -2.91)
    if c["game_lag_drop"] is not None and is_prop(leg):
        lag = game_last_quote.get(leg["game_key"], leg["quote_ts"]) - leg["quote_ts"]
        if lag > c["game_lag_drop"] and not leg.get("in_latest_pool", False):
            return "VETO", reasons + ["g_drop_not_in_latest_pool"], flags
        if lag > c["game_lag_drop"]:
            reasons.append("g_drop_requote")
    # 5. News: any Out/Doubtful/QB change stamped after our quote, or inside the hold window
    nt = leg.get("last_news_ts")          # ESPN / official stamp for own player, teammates, opp starters
    if nt is not None:
        if nt > leg["quote_ts"]:
            reasons.append("news_after_quote")
        if now - nt < c["news_hold"]:
            return "HOLD", reasons + ["news_hold_window"], flags
    if c.get("goalie_confirm_required") and not leg.get("goalie_confirmed", False):
        return "HOLD", reasons + ["goalie_unconfirmed"], flags
    if c.get("lineup_confirm_required") and not leg.get("lineup_confirmed", False):
        return "HOLD", reasons + ["lineup_unconfirmed"], flags
    # 6. Sharp-book steam: alarm and re-quote only; never a probability shift (T2/T3)
    bk = leg.get("book", {})
    if bk:
        if now - bk.get("snap_ts", 0) > c["book_snap_max"] or bk.get("n_books", 0) < c["min_books"]:
            flags.append("book_unverified")
        itt_move = bk.get("itt_move")                  # close-now minus open, team implied total
        if c.get("itt_qb_alarm") and itt_move is not None and itt_move <= -c["itt_qb_alarm"]:
            return "HOLD", reasons + ["itt_drop_qb_alarm"], flags
        tot_move = bk.get("total_move")
        if c.get("total_drop_hold") and tot_move is not None and tot_move <= -c["total_drop_hold"] \
                and is_prop(leg) and side == "yes":
            flags.append("S600_total_drop_floor")      # shadow veto lead (CLA-600)
        if sp == "nhl" and bk.get("dk_total_up") and abs(leg.get("kalshi_drift", 0)) < 0.01:
            flags.append("S616_dk_up_kalshi_flat")     # lag lead, WF t -1.08: shadow only
    # 7. Kalshi drift: last mid is the probability; NHL points NO reversion is shadow only
    d = leg.get("kalshi_drift")                        # last pre-placement mid minus first quote mid
    if sp == "nhl" and side == "no" and d is not None and -0.03 < d < -0.01:
        flags.append("S637_2_nhl_no_drift_reversion")
    # 8. Live state (in-game legs only); live auto-cash-out stays OFF regardless
    if leg.get("in_game"):
        if c["live_tape_max"] is None:
            return "VETO", reasons + ["no_live_tape"], flags
        if sp == "nfl":
            return "VETO", reasons + ["nfl_in_game_blocked"], flags
        if now - leg.get("tape_ts", 0) > c["live_tape_max"] or q_age > c["live_quote_max"]:
            return "HOLD", reasons + ["live_state_or_quote_stale"], flags
        if leg.get("tape_score_disagrees"):
            return "HOLD", reasons + ["tape_vs_kalshi_disagree"], flags
    if sp in LIVE_TICKET_EXCLUDED:
        return "VETO", reasons, flags
    if any(r in reasons for r in ("quote_age", "g_drop_requote", "news_after_quote")):
        return "REQUOTE", reasons, flags
    return "PASS", reasons, flags


def run(pool_path, out_path, now):
    legs = [json.loads(l) for l in open(pool_path) if l.strip()]
    game_last = defaultdict(float)
    for lg in legs:
        game_last[lg["game_key"]] = max(game_last[lg["game_key"]], lg["quote_ts"])
    with open(out_path, "w") as f:
        for lg in legs:
            action, reasons, flags = gate(lg, now, game_last)
            row = dict(schema="cla637.live_sharp_by_sport.v1", built_at=now, ticker=lg["ticker"],
                       side=lg.get("side", "yes"), sport=lg["sport"], game_key=lg["game_key"],
                       ask=lg.get("ask"), bid=lg.get("bid"), p_leg=mid(lg.get("ask"), lg.get("bid")),
                       quote_age_s=now - lg["quote_ts"],
                       game_lag_s=game_last[lg["game_key"]] - lg["quote_ts"],
                       action=action, reasons=reasons, shadow_flags=flags,
                       live_effect="none", outcome=None)
            f.write(json.dumps(row) + "\n")


def score(path):
    """Graded shadow rows (outcome filled) -> hit - p_leg by action and flag, game-clustered z."""
    cells = defaultdict(list)
    for l in open(path):
        r = json.loads(l)
        if r.get("outcome") is None or r.get("p_leg") is None:
            continue
        y = 1.0 if r["outcome"] == r["side"] else 0.0
        keys = [("action", r["action"])] + [("flag", fl) for fl in r["shadow_flags"]] + [("reason", x) for x in r["reasons"]]
        for k in keys:
            cells[(r["sport"],) + k].append((r["game_key"], y - r["p_leg"]))
    for k, rows in sorted(cells.items()):
        n = len(rows)
        g = defaultdict(float)
        for gk, e in rows:
            g[gk] += e
        se = math.sqrt(sum(v * v for v in g.values())) / n
        mean = sum(e for _, e in rows) / n
        print(json.dumps(dict(cell=k, n=n, games=len(g), resid_pp=round(100 * mean, 2),
                              z=round(mean / se, 2) if se > 0 else None)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool"); ap.add_argument("--out"); ap.add_argument("--now", type=float)
    ap.add_argument("--score")
    a = ap.parse_args()
    if a.score:
        score(a.score)
    elif a.pool and a.out:
        run(a.pool, a.out, a.now or time.time())
    else:
        ap.print_help(); sys.exit(2)
