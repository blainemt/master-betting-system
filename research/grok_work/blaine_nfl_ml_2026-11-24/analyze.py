#!/usr/bin/env python3
"""Grade Blaine's manual NFL moneyline history and run a first OOS check of
preregistered hypotheses inspired by his approach. Paper only; no orders."""
from __future__ import annotations
import json, math, sqlite3
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
ROOT = Path("/workspace/master-betting")

TEAMS = {
    "ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB",
    "HOU","IND","JAC","JAX","KC","LAC","LAR","LV","MIA","MIN","NE","NO","NYG",
    "NYJ","PHI","PIT","SEA","SF","TB","TEN","WAS","WSH","LA","NOR","GBP","SFO",
    "KAN","TAM","NWE","GNB",
}
ALIAS = {"JAX":"JAC","WSH":"WAS","LA":"LAR","NOR":"NO","GBP":"GB","SFO":"SF",
         "KAN":"KC","TAM":"TB","NWE":"NE","GNB":"GB"}
# 2026 NFL divisions (same alignment since 2002)
DIV = {
    "BUF":"AFC East","MIA":"AFC East","NE":"AFC East","NYJ":"AFC East",
    "BAL":"AFC North","CIN":"AFC North","CLE":"AFC North","PIT":"AFC North",
    "HOU":"AFC South","IND":"AFC South","JAC":"AFC South","TEN":"AFC South",
    "DEN":"AFC West","KC":"AFC West","LAC":"AFC West","LV":"AFC West",
    "DAL":"NFC East","NYG":"NFC East","PHI":"NFC East","WAS":"NFC East",
    "CHI":"NFC North","DET":"NFC North","GB":"NFC North","MIN":"NFC North",
    "ATL":"NFC South","CAR":"NFC South","NO":"NFC South","TB":"NFC South",
    "ARI":"NFC West","LAR":"NFC West","SEA":"NFC West","SF":"NFC West",
}

def norm(t):
    t = (t or "").upper()
    return ALIAS.get(t, t)

def amer_p(a):
    if a is None: return None
    a = float(a)
    if a == 0: return None
    return (-a / (-a + 100.0)) if a < 0 else (100.0 / (a + 100.0))

def novig(p_a, p_b):
    if p_a is None or p_b is None or p_a + p_b <= 0:
        return p_a
    return p_a / (p_a + p_b)

def kalshi_fee(p):
    return 0.07 * p * (1 - p)

def to_pt(ts):
    if not ts: return None
    t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=PT)
    return t.astimezone(PT)

def fmt_pt(ts):
    t = to_pt(ts)
    return t.strftime("%Y-%m-%d %-I:%M %p PT") if t else None

def parse_nflgame(ticker):
    # KXNFLGAME-26NOV22ARIKC-KC
    if not ticker or not ticker.startswith("KXNFLGAME-"):
        return None
    body, pick = ticker.split("-", 2)[1], ticker.rsplit("-", 1)[-1]
    # body like 26NOV22ARIKC
    if len(body) < 9:
        return None
    datestr, teams = body[:7], body[7:]  # 26NOV22
    try:
        day = datetime.strptime(datestr, "%y%b%d").date()
    except ValueError:
        return None
    # split teams into two codes
    away = home = None
    for i in range(2, 5):
        a, b = teams[:i], teams[i:]
        if a in TEAMS and b in TEAMS:
            away, home = norm(a), norm(b)
            break
    if not away:
        return None
    return dict(date=day.isoformat(), away=away, home=home, pick=norm(pick), ticker=ticker)

def parse_spread(ticker):
    # KXNFLSPREAD-26NOV22JACNYG-JAC6
    if not ticker or not ticker.startswith("KXNFLSPREAD-"):
        return None
    parts = ticker.split("-")
    if len(parts) < 3:
        return None
    body, suffix = parts[1], parts[2]
    datestr, teams = body[:7], body[7:]
    try:
        day = datetime.strptime(datestr, "%y%b%d").date()
    except ValueError:
        return None
    away = home = None
    for i in range(2, 5):
        a, b = teams[:i], teams[i:]
        if a in TEAMS and b in TEAMS:
            away, home = norm(a), norm(b)
            break
    # suffix TEAM + integer line
    pick, line = None, None
    for i in range(len(suffix), 1, -1):
        if suffix[:i] in TEAMS and suffix[i:].isdigit():
            pick, line = norm(suffix[:i]), int(suffix[i:])
            break
    if not away or pick is None:
        return None
    return dict(date=day.isoformat(), away=away, home=home, pick=pick, line=line, ticker=ticker)

def pb_ge(ps, k):
    """P(X >= k) for Poisson-binomial with independent p_i."""
    n = len(ps)
    dp = [1.0] + [0.0] * n
    for p in ps:
        p = max(0.0, min(1.0, float(p)))
        for s in range(n - 1, -1, -1):
            dp[s + 1] = dp[s + 1] * (1 - p) + dp[s] * p
        dp[0] *= (1 - p)
    return sum(dp[k:])

def load_prices_last_week():
    """Kalshi ask + DK American, nearest at or before 2026-11-22 03:08Z (12-leg entry).
    CIN first appears Sunday morning; use first pregame quote and flag it."""
    con = sqlite3.connect(f"file:{ROOT}/data/master.db?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    evs = list(con.execute("""
        SELECT event_id, start_utc, home_abbr, away_abbr, home_score, away_score
        FROM events WHERE league='nfl' AND start_utc BETWEEN '2026-11-22' AND '2026-11-24T06:00:00'
        ORDER BY start_utc"""))
    target = "2026-11-22T03:08:14+00:00"
    out = {}
    for e in evs:
        home, away = norm(e["home_abbr"]), norm(e["away_abbr"])
        key = (e["start_utc"][:10], home, away)  # utc date != PT date for MNF/SNF
        # better key by team pair
        rec = dict(event_id=e["event_id"], start_utc=e["start_utc"], start_pt=fmt_pt(e["start_utc"]),
                   home=home, away=away, home_score=e["home_score"], away_score=e["away_score"],
                   kalshi_ask_home=None, kalshi_ask_away=None, kalshi_fetched=None, kalshi_note=None,
                   dk_home=None, dk_away=None, dk_fetched=None)
        for book, sel_field, price_field in (
            ("Kalshi", "home", "kalshi_ask_home"),
            ("Kalshi", "away", "kalshi_ask_away"),
            ("DraftKings", "home", "dk_home"),
            ("DraftKings", "away", "dk_away"),
        ):
            # prefer latest quote at or before target; else earliest pregame
            rows = list(con.execute("""
                SELECT price, ask, fetched_at, pregame FROM quotes
                WHERE event_id=? AND book=? AND market='ML' AND selection=?
                ORDER BY fetched_at""", (e["event_id"], book, sel_field)))
            before = [r for r in rows if r["fetched_at"] <= target]
            chosen = before[-1] if before else (rows[0] if rows else None)
            if not chosen:
                continue
            if book == "Kalshi":
                ask = chosen["ask"]
                if ask is None and chosen["price"] is not None:
                    pr = chosen["price"]
                    ask = pr if 0 < pr < 1 else amer_p(pr)
                rec[price_field] = float(ask) if ask is not None else None
                rec["kalshi_fetched"] = chosen["fetched_at"]
                if not before:
                    rec["kalshi_note"] = "first pregame quote is after Saturday-night entry (still before kickoff)"
            else:
                rec[price_field] = float(chosen["price"]) if chosen["price"] is not None else None
                rec["dk_fetched"] = chosen["fetched_at"]
        out[(home, away)] = rec
        out[("pair", home, away)] = rec
    con.close()
    return out

def cashout_pnl(fills):
    buys = [f for f in fills if f["action"] == "buy"]
    sells = [f for f in fills if f["action"] == "sell"]
    if not buys:
        return None
    b = buys[0]
    cost = b["count"] * b["yes"] + b["fee"]
    if sells:
        s = sells[0]
        proceeds = s["count"] * s["yes"] - s["fee"]
        return dict(cost=round(cost, 4), proceeds=round(proceeds, 4),
                    pnl=round(proceeds - cost, 4), cashed_out=True,
                    buy_time=b["created_time"], sell_time=s["created_time"],
                    buy_yes=b["yes"], sell_yes=s["yes"], contracts=b["count"],
                    buy_fee=b["fee"], sell_fee=s["fee"])
    return dict(cost=round(cost, 4), proceeds=None, pnl=None, cashed_out=False,
                buy_time=b["created_time"], sell_time=None,
                buy_yes=b["yes"], sell_yes=None, contracts=b["count"],
                buy_fee=b["fee"], sell_fee=0.0)

def hold_pnl(t, cash):
    """If held to settlement: winning YES pays $1/contract; losing pays 0."""
    if not cash:
        return None
    res = t.get("result") or (t.get("settlement") or {}).get("market_result")
    if res not in ("yes", "no"):
        return dict(status="pending", would_pnl=None)
    if res == "yes":
        payout = cash["contracts"] * 1.0
        return dict(status="would_win", payout=payout, would_pnl=round(payout - cash["cost"], 4))
    return dict(status="would_lose", payout=0.0, would_pnl=round(-cash["cost"], 4))


def main():
    inv = json.loads((RAW / "ticket_inventory.json").read_text())
    legs_m = json.loads((RAW / "leg_markets.json").read_text())
    prices = load_prices_last_week()

    def grade_leg(leg):
        tkr = leg["market_ticker"]
        side = leg["side"]
        m = legs_m.get(tkr) or {}
        result = m.get("result")
        hit = None if result not in ("yes", "no") else (result == side)
        kind = "ML" if tkr.startswith("KXNFLGAME") else (
            "SPREAD" if "NFLSPREAD" in tkr else ("TD" if "NFLTD" in tkr else "OTHER"))
        parsed = parse_nflgame(tkr) if kind == "ML" else (parse_spread(tkr) if kind == "SPREAD" else None)
        info = dict(ticker=tkr, side=side, kind=kind, result=result, hit=hit,
                    title=m.get("title") or m.get("yes_sub_title"),
                    status=m.get("status"))
        if parsed:
            info.update(date=parsed["date"], home=parsed["home"], away=parsed["away"],
                        pick=parsed["pick"], line=parsed.get("line"))
            info["ha"] = "home" if parsed["pick"] == parsed["home"] else (
                "away" if parsed["pick"] == parsed["away"] else "?")
            info["div"] = DIV.get(parsed["home"]) == DIV.get(parsed["away"]) if parsed.get("home") else None
        # attach last-week prices if we have them
        if parsed and (parsed["home"], parsed["away"]) in prices:
            pr = prices[(parsed["home"], parsed["away"])]
            if kind == "ML":
                ask = pr["kalshi_ask_home"] if info["ha"] == "home" else pr["kalshi_ask_away"]
                opp = pr["kalshi_ask_away"] if info["ha"] == "home" else pr["kalshi_ask_home"]
                dk = pr["dk_home"] if info["ha"] == "home" else pr["dk_away"]
                dk_opp = pr["dk_away"] if info["ha"] == "home" else pr["dk_home"]
                info.update(
                    kalshi_ask=ask, kalshi_ask_opp=opp,
                    kalshi_novig=novig(ask, opp) if ask is not None and opp is not None else None,
                    dk_amer=dk, dk_amer_opp=dk_opp,
                    dk_novig=novig(amer_p(dk), amer_p(dk_opp)) if dk is not None and dk_opp is not None else None,
                    kalshi_fetched=pr["kalshi_fetched"], kalshi_note=pr["kalshi_note"],
                    start_pt=pr["start_pt"], score=f"{parsed['away']} {pr['away_score']:.0f} @ {parsed['home']} {pr['home_score']:.0f}"
                    if pr["home_score"] is not None else None,
                )
                if ask is not None:
                    info["fav_dog"] = "fav" if ask >= 0.5 else "dog"
        return info

    tickets_out = []
    for t in inv["tickets"]:
        if not t.get("is_xc0"):
            continue
        cash = cashout_pnl(t["fills"])
        held = hold_pnl(t, cash) if cash else None
        graded = [grade_leg(l) for l in t["legs"]]
        ml = [g for g in graded if g["kind"] == "ML"]
        sp = [g for g in graded if g["kind"] == "SPREAD"]
        def rec(rows):
            settled = [r for r in rows if r["hit"] is not None]
            return dict(n=len(rows), settled=len(settled),
                        wins=sum(r["hit"] for r in settled),
                        pending=sum(r["hit"] is None for r in rows))
        tickets_out.append(dict(
            ticker=t["ticker"], title=t["title"], only_nfl_ml=t["only_nfl_ml"],
            series=t["series"], kalshi_ticket_result=t["result"], status=t["status"],
            fills=t["fills"], cash=cash, if_held=held,
            legs=graded, ml=rec(ml), spread=rec(sp), all_legs=rec(graded),
        ))

    # Last week = tickets bought Nov 21 (UTC Nov 22 early) / cashed Nov 22
    def is_last_week(t):
        times = [f["created_time"] for f in t["fills"]]
        return any(x.startswith("2026-11-22") for x in times)

    last = [t for t in tickets_out if is_last_week(t)]
    pending = [t for t in tickets_out if t["status"] == "active" or (t["if_held"] or {}).get("status") == "pending"]

    # Unique last-week ML picks (from the 12-leg, which is the 12-pick slate)
    uniq = {}
    for t in last:
        for g in t["legs"]:
            if g["kind"] != "ML":
                continue
            key = (g.get("date"), g.get("home"), g.get("away"), g.get("pick"))
            uniq.setdefault(key, g)
    uniq_ml = list(uniq.values())

    def summarize(rows, pkey="kalshi_ask"):
        settled = [r for r in rows if r.get("hit") is not None]
        ps = [r[pkey] for r in settled if r.get(pkey) is not None]
        wins = sum(r["hit"] for r in settled)
        exp = sum(ps) if ps else None
        pval = pb_ge(ps, wins) if ps and len(ps) == len(settled) else None
        # ROI if bet $1 at Kalshi ask + fee (counterfactual singles, not the parlay)
        roi = None
        if all(r.get("kalshi_ask") is not None for r in settled) and settled:
            pnls = []
            for r in settled:
                p = r["kalshi_ask"]
                fee = kalshi_fee(p)
                pnls.append((1 - p - fee) if r["hit"] else (-p - fee))
            staked = sum(r["kalshi_ask"] + kalshi_fee(r["kalshi_ask"]) for r in settled)
            roi = dict(n=len(settled), staked=round(staked, 4),
                       pnl=round(sum(pnls), 4), roi=round(sum(pnls) / staked, 4) if staked else None,
                       note="Counterfactual $1-contract singles at Kalshi ask + taker fee; NOT the parlay P&L")
        return dict(n=len(rows), settled=len(settled), wins=wins,
                    record=f"{wins}/{len(settled)}" if settled else "pending",
                    expected_wins=round(exp, 3) if exp is not None else None,
                    p_value_ge=round(pval, 4) if pval is not None else None,
                    singles_counterfactual=roi)

    # Characterizations
    def bucket(rows, key):
        out = {}
        for r in rows:
            if r.get("hit") is None or r.get(key) in (None, "?"):
                continue
            out.setdefault(r[key], {"wins": 0, "n": 0})
            out[r[key]]["n"] += 1
            out[r[key]]["wins"] += int(r["hit"])
        for k, v in out.items():
            v["record"] = f"{v['wins']}/{v['n']}"
        return out

    last_ml_sum = summarize(uniq_ml)
    char = dict(
        fav_dog=bucket(uniq_ml, "fav_dog"),
        home_away=bucket(uniq_ml, "ha"),
        division=bucket(uniq_ml, "div"),
        price_bands={},
    )
    for r in uniq_ml:
        if r.get("kalshi_ask") is None or r.get("hit") is None:
            continue
        p = r["kalshi_ask"]
        band = ("35-49% dog" if p < 0.50 else
                "50-69% short fav" if p < 0.70 else
                "70-84% fav" if p < 0.85 else "85%+ heavy fav")
        char["price_bands"].setdefault(band, {"wins": 0, "n": 0, "picks": []})
        char["price_bands"][band]["n"] += 1
        char["price_bands"][band]["wins"] += int(r["hit"])
        char["price_bands"][band]["picks"].append(r.get("pick"))
    for v in char["price_bands"].values():
        v["record"] = f"{v['wins']}/{v['n']}"

    # All-time unique ML picks from XC0 (settled only), excluding last week's already counted separately too
    all_ml = {}
    for t in tickets_out:
        for g in t["legs"]:
            if g["kind"] != "ML" or g.get("hit") is None:
                continue
            key = (g.get("date"), g.get("home"), g.get("away"), g.get("pick"))
            all_ml.setdefault(key, g)
    alltime = summarize(list(all_ml.values()), pkey="kalshi_ask")  # last-week have asks; older may not
    # record regardless of price
    settled_all = [g for g in all_ml.values() if g["hit"] is not None]
    alltime_record = dict(wins=sum(g["hit"] for g in settled_all), n=len(settled_all),
                          record=f"{sum(g['hit'] for g in settled_all)}/{len(settled_all)}",
                          by_week=None)
    by_week = defaultdict(lambda: {"wins": 0, "n": 0, "picks": []})
    for g in settled_all:
        wk = g.get("date") or "?"
        by_week[wk]["n"] += 1
        by_week[wk]["wins"] += int(g["hit"])
        by_week[wk]["picks"].append(f"{g.get('pick')} ({'W' if g['hit'] else 'L'})")
    alltime_record["by_date"] = {k: {**v, "record": f"{v['wins']}/{v['n']}"} for k, v in sorted(by_week.items())}

    # Cash-out totals last week
    cash_rows = [t["cash"] for t in last if t.get("cash")]
    cash_tot = dict(
        tickets=len(cash_rows),
        staked=round(sum(c["cost"] for c in cash_rows), 4),
        returned=round(sum(c["proceeds"] or 0 for c in cash_rows), 4),
        pnl=round(sum(c["pnl"] or 0 for c in cash_rows), 4),
    )
    cash_tot["roi"] = round(cash_tot["pnl"] / cash_tot["staked"], 4) if cash_tot["staked"] else None
    hold_tot = dict(
        staked=cash_tot["staked"],
        returned=0.0,
        pnl=round(-cash_tot["staked"], 4),
        roi=-1.0,
        note="All three tickets settled NO. If held to final, stake would have been lost.",
    )

    analysis = dict(
        pulled_at_pt=datetime.now(PT).strftime("%Y-%m-%d %-I:%M %p PT"),
        no_singles="Account history (fills from 2026-09-18 through 2026-11-24) has zero KXNFLGAME singles. The only non-combo NFL fills are two routine P5 reception-yard NO singles on MNF (ours). All of Blaine's NFL ML activity is in CROSSCATEGORY0 combo tickets.",
        last_week=dict(
            note="Blaine remembered 10/12. Official Kalshi settlements + scores: the 12-leg ML parlay finished 9/12. Misses were BAL, JAC, and CIN. The 10-leg (subset, no KC/BUF) finished 7/10 on the same three misses. He cashed all three tickets out at 12:36–12:37 PM PT Sunday, mid-slate, while they were still live (early games ongoing or just ending; late/SNF/MNF not started).",
            unique_ml=last_ml_sum,
            unique_picks=[{k: g.get(k) for k in (
                "pick","away","home","ha","fav_dog","kalshi_ask","kalshi_novig","dk_amer","dk_novig",
                "hit","score","start_pt","kalshi_note","div","ticker")} for g in uniq_ml],
            characterization=char,
            tickets=[{k: t[k] for k in (
                "ticker","title","only_nfl_ml","series","kalshi_ticket_result","cash","if_held","ml","spread","all_legs"
            )} | {"legs": [{k: lg.get(k) for k in (
                "kind","side","pick","away","home","ha","fav_dog","kalshi_ask","hit","score","title","ticker","line"
            )} for lg in t["legs"]]} for t in last],
            cash_out_totals=cash_tot,
            if_held_totals=hold_tot,
        ),
        all_time_unique_ml=alltime_record,
        all_xc0_tickets=[{k: t[k] for k in (
            "ticker","title","only_nfl_ml","series","kalshi_ticket_result","status","cash","if_held","ml","spread","all_legs"
        )} for t in tickets_out],
        open_tickets=[{k: t[k] for k in ("ticker","title","only_nfl_ml","series","cash","ml","spread")} for t in pending],
        gaps=[
            "Fills API returns history from 2026-09-18 only. Twelve executed June 23–26, 2026 orders (mostly KXMVESPORTSMULTIGAMEEXTENDED) have no fills or settlements left in the API and their market objects 404, so those tickets cannot be graded.",
            "CIN@WAS had no Kalshi/DK quote in master.db at Saturday-night entry; first pregame quote is Sunday 7:55 AM PT (Kalshi ask 0.73, DK -296). Used that, flagged.",
            "Per-leg 'price paid' is the Kalshi yes-ask nearest entry (combo fill is one joint price, not 12 single fills).",
        ],
    )
    (HERE / "analysis.json").write_text(json.dumps(analysis, indent=2, default=str))
    print("LAST WEEK unique ML", last_ml_sum)
    print("CASH OUT", cash_tot)
    print("IF HELD", hold_tot)
    print("CHAR", json.dumps(char, indent=2))
    print("ALLTIME", alltime_record["record"], "dates", list(alltime_record["by_date"]))
    for t in last:
        print(t["title"][:80], "ML", t["ml"], "cash", t["cash"]["pnl"] if t["cash"] else None, "held", t["if_held"])
    return analysis

if __name__ == "__main__":
    main()
