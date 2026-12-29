#!/usr/bin/env python3
"""CLA-681 by-sport live/sharp gate v2 -- SHADOW PROTOTYPE (research only).

Changes against CLA-637's cla637_by_sport_live_gate.py, each backed by a CLA-681 measurement:
  * Book state replaces the flat "width > 5c -> VETO" rule.
      EMPTY  bid < 0.30 and the implied other-side ask (1 - bid) >= 0.80: nobody is making the market.
             p_leg = None (unpriced). VETO. Not a news signal (CLA-681 A1/A4: 0 own-player ESPN
             events in window; 110/111 NBA+NHL cases never two-sided; hit 0.49 across 155 legs).
      OS     bid < 0.30 otherwise (rare): p_leg = None, VETO.
      W10    two-sided, 5c < width <= 10c: p_leg = mid, PASS (NBA +1.15 pp, NCAAB -0.70 pp vs mid).
      WX     two-sided, width > 10c: p_leg = None in research (truth sits between mid and ask), VETO.
      T5     two-sided, width <= 5c: p_leg = mid, PASS.
    The live placer keeps its own --max-spread 0.08, which already rejects EMPTY/OS/WX.
  * Recovery: a book that was EMPTY earlier but is two-sided now is PASS on the current mid
    (A2: NBA +0.50 pp n 95, NCAAB +0.65 pp n 1,277). No memory penalty.
  * Quote age is a REQUOTE trigger only, never a veto or a probability shift (A3: two-sided quotes
    older than 4 h at decision time are calibrated at every horizon, NBA -0.52 pp at T-30).
  * S637-2 (NHL points NO, rung >= 2, falling mid) stays a shadow flag; both bucket definitions logged.

Never places orders, never sends/accepts RFQs, never opens SQLite, never reads credentials,
never touches the network. `live_effect` is always "none".

Modes
  --replay paths681.jsonl --horizon-min 30 --out shadow.jsonl   as-of replay on the CLA-681 extract
  --pool pool.jsonl --out shadow.jsonl [--now EPOCH]             score a pool already carrying fields
  --score shadow.jsonl                                           hit - p_leg by sport x action x reason
"""
import argparse, json, math, sys, time, collections

EPS = 1e-9
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_TICKET_EXCLUDED = {"ncaab"}

# Per-sport card (seconds). quote_max_age is the REQUOTE trigger; nothing here vetoes on age alone.
CFG = {
    "nba":   dict(quote_max_age=1200, news_hold=1200, book_max_age=600, min_books=4, live_tape_max=60,
                  live_quote_max=20, prot_floor=0.96, has_prot=True, in_game="research_only"),
    "nfl":   dict(quote_max_age=1200, news_hold=1200, book_max_age=600, min_books=4, live_tape_max=60,
                  live_quote_max=20, prot_floor=0.96, has_prot=True, in_game="veto",
                  itt_qb_alarm=2.5, total_drop_flag=1.5, pinnacle_max_age=1200),
    "nhl":   dict(quote_max_age=1200, news_hold=1200, book_max_age=600, min_books=4, live_tape_max=20,
                  live_quote_max=20, prot_floor=None, has_prot=False, in_game="research_only",
                  goalie_confirm_required=True, freeze_after_goal_s=90),
    "ncaaf": dict(quote_max_age=1200, news_hold=1200, book_max_age=600, min_books=4, live_tape_max=60,
                  live_quote_max=20, prot_floor=None, has_prot=False, in_game="veto",
                  itt_qb_alarm=2.5, total_drop_flag=1.5),
    "mlb":   dict(quote_max_age=1200, news_hold=1200, book_max_age=600, min_books=4, live_tape_max=60,
                  live_quote_max=20, prot_floor=None, has_prot=False, in_game="research_only",
                  lineup_confirm_required=True),
    "ncaab": dict(quote_max_age=1200, news_hold=1200, book_max_age=600, min_books=4, live_tape_max=None,
                  live_quote_max=None, prot_floor=None, has_prot=False, in_game="veto"),
}
PROP_KEYS = ("PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "REC", "RSH", "PASS", "TD", "GOAL", "SOG", "KS")


def book_state(ask, bid):
    if ask is None or bid is None:
        return "NO_QUOTE"
    if bid < 0.30 - EPS:
        return "EMPTY" if (1.0 - bid) >= 0.80 - EPS else "OS"
    w = ask - bid
    if w <= 0.05 + EPS:
        return "T5"
    if w <= 0.10 + EPS:
        return "W10"
    return "WX"


def p_leg(ask, bid):
    st = book_state(ask, bid)
    return ((ask + bid) / 2.0, "mid") if st in ("T5", "W10") else (None, st.lower())


def is_prop(t):
    return any(k in t for k in PROP_KEYS)


def gate(leg, now):
    """Return (action, p, reasons, flags). Action in PASS / REQUOTE / HOLD / VETO."""
    sp = (leg.get("sport") or "").lower()
    reasons, flags = [], []
    if sp not in CORE6:
        return "VETO", None, ["non_core_sport"], flags
    c = CFG[sp]
    if sp in LIVE_TICKET_EXCLUDED:
        reasons.append("ncaab_live_excluded")
    t = leg.get("ticker", ""); side = leg.get("side", "yes")
    ask, bid = leg.get("ask"), leg.get("bid")
    p, src = p_leg(ask, bid)
    st = book_state(ask, bid)
    # 1. standing rules (unchanged)
    if side == "yes" and is_prop(t):
        if "PROT" not in t:
            return "VETO", p, reasons + ["yes_prop_not_prot"], flags
        if c["prot_floor"] is not None and (p is None or p < c["prot_floor"] - EPS):
            return "VETO", p, reasons + ["prot_yes_sub96"], flags
    if side == "no" and is_prop(t):
        reasons.append("player_no_not_kalshi_eligible")      # research / Dabble 'less' ranking only
    # 2. book state
    if st in ("EMPTY", "OS", "WX", "NO_QUOTE"):
        return "VETO", None, reasons + ["book_" + st.lower()], flags
    if leg.get("was_empty_earlier"):
        flags.append("recovered_book")                        # PASS on current mid (A2)
    # 3. live state
    if leg.get("in_game"):
        if c["in_game"] == "veto":
            return "VETO", p, reasons + ["in_game_blocked"], flags
        if c["live_tape_max"] is None or (leg.get("tape_age_s") or 1e9) > c["live_tape_max"] \
                or (leg.get("live_quote_age_s") or 1e9) > c["live_quote_max"]:
            return "HOLD", p, reasons + ["live_tape_or_quote_stale"], flags
        if sp == "nhl" and (leg.get("since_goal_s") is not None) and leg["since_goal_s"] < c["freeze_after_goal_s"]:
            return "HOLD", p, reasons + ["nhl_goal_freeze"], flags
    # 4. confirmations and news
    if c.get("goalie_confirm_required") and leg.get("goalie_confirmed") is False:
        return "HOLD", p, reasons + ["goalie_unconfirmed"], flags
    if c.get("lineup_confirm_required") and leg.get("lineup_confirmed") is False:
        return "HOLD", p, reasons + ["lineup_unconfirmed"], flags
    nt = leg.get("news_last_ts")
    if nt is not None and now - nt < c["news_hold"]:
        return "HOLD", p, reasons + ["news_hold"], flags
    if c.get("itt_qb_alarm") and leg.get("itt_move") is not None and leg["itt_move"] <= -c["itt_qb_alarm"]:
        return "HOLD", p, reasons + ["itt_qb_alarm"], flags
    # 5. re-quote triggers (refresh then re-run everything; never a probability shift)
    rq = []
    qa = leg.get("quote_age_s")
    if qa is None or qa > c["quote_max_age"]:
        rq.append("quote_age")
    if nt is not None and leg.get("quote_ts") is not None and nt > leg["quote_ts"]:
        rq.append("news_after_quote")
    if leg.get("book_move_since_quote"):
        rq.append("book_move_since_quote")
    # 6. shadow flags (log only)
    if sp == "nhl" and side == "no" and leg.get("kalshi_drift") is not None and leg.get("rung", 0) >= 2:
        d = round(100 * leg["kalshi_drift"], 1)
        if -3 < d < -1:
            flags.append("S637_2_strict")
        if -3 < d <= -1:
            flags.append("S637_2_incl")
    if c.get("total_drop_flag") and leg.get("total_move") is not None and leg["total_move"] <= -c["total_drop_flag"]:
        flags.append("S600_total_drop")
    if leg.get("book_age_s") is not None and leg["book_age_s"] > c["book_max_age"]:
        flags.append("book_unverified")
    if rq:
        return "REQUOTE", p, reasons + rq, flags
    return "PASS", p, reasons, flags


def shadow_row(leg, now, action, p, reasons, flags):
    return {"schema": "cla681.live_sharp_by_sport.v2", "built_at": int(now), "ticker": leg.get("ticker"),
            "side": leg.get("side"), "sport": leg.get("sport"), "game_key": leg.get("game_key"),
            "ask": leg.get("ask"), "bid": leg.get("bid"), "book_state": book_state(leg.get("ask"), leg.get("bid")),
            "p_leg": None if p is None else round(p, 4), "quote_age_s": leg.get("quote_age_s"),
            "kalshi_drift": leg.get("kalshi_drift"), "was_empty_earlier": bool(leg.get("was_empty_earlier")),
            "action": action, "reasons": reasons, "shadow_flags": flags, "live_effect": "none",
            "outcome": leg.get("outcome"), "anchor_for_scoring": leg.get("anchor_for_scoring")}


def replay(path, horizon_min, out):
    """As-of replay on paths681.jsonl: decision time = tip - horizon. Requote is simulated as
    'take the newest quote at decision time' (that is what a requote would fetch)."""
    n = 0
    with open(out, "w") as w:
        for line in open(path):
            L = json.loads(line)
            now = L["tip"] - horizon_min * 60
            qs = [x for x in L["q"] if x[0] <= now]
            if not qs:
                continue
            t, a, b = qs[-1]
            was_empty = any(book_state(x[1], x[2]) in ("EMPTY", "OS") for x in qs[:-1])
            rung = L["tk"].split("-")[-1]
            leg = {"ticker": L["tk"] if L["sd"] == "no" or "PROT" in L["tk"] else L["tk"].replace("-", "PROT-", 1),
                   # tracker NBA YES props are standard series; the replay treats them as their *PROT twin
                   # so the YES-prop rule does not veto every row (CLA-303: PROT mid = standard mid).
                   "side": L["sd"], "sport": L["s"], "game_key": L["g"], "ask": a, "bid": b,
                   "quote_ts": t, "quote_age_s": 0, "was_empty_earlier": was_empty,
                   "kalshi_drift": None, "rung": int(rung) if rung.isdigit() else 0,
                   "outcome": L["y"], "in_game": False}
            m0 = qs[0]
            if (now - t) <= 5400 and (t - m0[0]) >= 7200:
                pm = p_leg(a, b)[0]; p0 = p_leg(m0[1], m0[2])[0]
                if pm is not None and p0 is not None:
                    leg["kalshi_drift"] = pm - p0
            # the old CLA-470 anchor, for scoring vetoed rows against what research would have used
            leg["anchor_for_scoring"] = (a + b) / 2 if b >= 0.30 - EPS else a
            if not (0.80 - EPS <= leg["anchor_for_scoring"] <= 0.99 + EPS):
                continue
            action, p, reasons, flags = gate(leg, now)
            if action == "REQUOTE":         # replay: a requote returns the same newest quote
                action = "PASS"; reasons = [r for r in reasons if r not in ("quote_age", "news_after_quote", "book_move_since_quote")]
            w.write(json.dumps(shadow_row(leg, now, action, p, reasons, flags)) + "\n"); n += 1
    print(json.dumps({"rows": n, "horizon_min": horizon_min, "out": out}))


def score(path):
    cells = collections.defaultdict(list)
    for line in open(path):
        r = json.loads(line)
        if r.get("outcome") is None:
            continue
        p = r["p_leg"] if r["p_leg"] is not None else r.get("anchor_for_scoring")
        keys = ["%s|%s" % (r["sport"], r["action"])]
        keys += ["%s|%s|%s" % (r["sport"], r["action"], x) for x in r["reasons"] if not x.startswith("player_no")]
        keys += ["%s|flag|%s" % (r["sport"], f) for f in r["shadow_flags"]]
        for k in keys:
            cells[k].append((r["outcome"], p, r["game_key"]))
    outd = {}
    for k in sorted(cells):
        v = cells[k]; n = len(v)
        res = [y - p for y, p, g in v]; gs = collections.defaultdict(float)
        for (y, p, g), e in zip(v, res):
            gs[g] += e
        vg = sum(x * x for x in gs.values())
        outd[k] = {"n": n, "games": len(gs), "hit": round(sum(y for y, _, _ in v) / n, 4),
                   "p": round(sum(p for _, p, _ in v) / n, 4), "diff_pp": round(100 * sum(res) / n, 2),
                   "z_game": round(sum(res) / math.sqrt(vg), 2) if vg > 0 else None,
                   "brier": round(sum(e * e for e in res) / n, 5)}
        print(k, outd[k])
    return outd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay"); ap.add_argument("--horizon-min", type=int, default=30)
    ap.add_argument("--pool"); ap.add_argument("--out"); ap.add_argument("--now", type=float)
    ap.add_argument("--score"); ap.add_argument("--score-out")
    a = ap.parse_args()
    if a.replay:
        replay(a.replay, a.horizon_min, a.out)
    elif a.pool:
        now = a.now or time.time()
        with open(a.out, "w") as w:
            for line in open(a.pool):
                leg = json.loads(line)
                action, p, reasons, flags = gate(leg, now)
                w.write(json.dumps(shadow_row(leg, now, action, p, reasons, flags)) + "\n")
    elif a.score:
        o = score(a.score)
        if a.score_out:
            json.dump(o, open(a.score_out, "w"), indent=1)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
