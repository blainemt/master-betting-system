#!/usr/bin/env python3
"""CLA-098 prototype: two-sided post-mortem additions (research only).

Adds five things the pipeline in research/loss_autopsy/ does not compute:
  1. rung and player counterfactuals on every taken leg (hits and misses);
  2. the same-player ladder detector (a tighter rung placed beside a safer one);
  3. ask-to-ask closing-line value per leg;
  4. a log decomposition of the combo fill (maker quote, structure, fee);
  5. walk-forward calibration cells and an out-of-sample test of leakage flags.

Reads JSONL only. Opens no database, calls no API, places nothing and writes
only under --out. Standard library only.

NOT EXECUTED in the authoring session: the runner refused python3. The numbers
in the report came from jq programs that implement the same definitions
(README.md in this folder). Run `python3 -I pm_two_sided.py --selftest` first
and expect `SELFTEST PASS`.
"""
import argparse
import collections
import json
import math
import os
import sys

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SPORT_ALIAS = {"cbb": "ncaab", "cfb": "ncaaf"}
# Ladder step and lowest listed rung per series family (assumed from tickers on
# the board; verify against Kalshi listings before trusting a fallback row).
LADDER = {"NBAPTS": (5, 5), "NBAREB": (2, 2), "NBAAST": (2, 2), "NBA3PT": (1, 1),
          "NHLPTS": (1, 1), "NHLGOAL": (1, 1), "NHLAST": (1, 1)}
GAME_LINE = ("SPREAD", "TOTAL", "GAME", "ML")
SHRINK_K = 100            # prior weight, in legs, for a calibration cell
MIN_PRIOR_DATES = 4       # walk-forward warm-up
FLAG_MIN_N = 30
FLAG_RESID = -0.03
B_LEG = 0.0083            # fitted ln(P/A) per leg (report section 6.2)
B_STACK = 0.0098          # fitted ln(P/A) per leg beyond the first in a game
HEDGE_16 = [10000, 250, 20, 8, 3, 1, 0.5]   # standard 16-pick Hedge table by misses


def load_jsonl(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def sport_of(s):
    s = (s or "").lower()
    return SPORT_ALIAS.get(s, s)


def is_game_line(market):
    # Suffix match: a substring test would call every KXMLB series a game line.
    return (market or "").replace("PROT", "").endswith(GAME_LINE)


def is_prot(market):
    return "PROT" in (market or "")


def family(market):
    m = (market or "").replace("PROT", "")
    return m[2:] if m.startswith("KX") else m


def twin(ticker):
    """Regular-series twin of a protected ticker (same event, player and rung)."""
    return ticker.replace("PROT-", "-", 1)


def base_key(ticker, side):
    return twin(ticker).rsplit("-", 1)[0] + "|" + side


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


# ---------------------------------------------------------------- inputs

def distinct_legs(slots):
    """Ticket-leg slots -> one row per (slate, ticker, side), core sports only."""
    groups = collections.defaultdict(list)
    for r in slots:
        if r.get("result") not in ("hit", "miss"):
            continue
        if sport_of(r.get("sport")) not in CORE_SPORTS:
            continue
        groups[(r["slate_date"], r["ticker"], r["side"])].append(r)
    legs = []
    for (d, tk, sd), g in sorted(groups.items()):
        f = g[0]
        asks = [x["ask"] for x in g if x.get("ask") is not None]
        placed = [x["placed"] for x in g if x.get("placed")]
        kill = sum(1.0 / x["ticket_n_missed"] for x in g
                   if x["result"] == "miss" and (x.get("ticket_n_missed") or 0) > 0)
        legs.append(dict(
            slate_date=d, ticker=tk, side=sd, sport=sport_of(f.get("sport")),
            market=f.get("market"), family=family(f.get("market")), prot=is_prot(f.get("market")),
            player=f.get("player"), thr=f.get("thr"), actual=f.get("actual"),
            hit=1 if f["result"] == "hit" else 0, ask=mean(asks),
            n_slots=len(g), n_tickets=len({x.get("tag") for x in g}), kill_share=kill,
            placed_first=min(placed) if placed else None,
            cal_p=f.get("cal_p"), model_p=f.get("model_p"),
            game=d + "|" + str(f.get("event_id") or tk.split("-")[1] if "-" in tk else "x")))
    return legs


def build_board(rows):
    """Board rows (CLA-090 panel layout: tk, sd, thr, la, lm, tip, hit, s, m)."""
    by_leg, ladders = {}, collections.defaultdict(list)
    for r in rows:
        by_leg[(r["tk"], r["sd"])] = r
        if r.get("thr") is not None:
            ladders[base_key(r["tk"], r["sd"])].append(r)
    for k in ladders:
        ladders[k].sort(key=lambda x: x["thr"])
    return by_leg, ladders


# ---------------------------------------------------------------- 1. counterfactuals

def rung_counterfactual(leg, by_leg, ladders):
    """Safer and tighter rung for one taken leg, hit or miss.

    Safer means lower threshold for YES and higher threshold for NO. The board
    rung is used when it exists; otherwise the realized stat and the assumed
    ladder step give the outcome with no price (`src` says which)."""
    out = dict(safer_exists=None, safer_thr=None, safer_ask=None, safer_hit=None,
               tighter_thr=None, tighter_ask=None, tighter_hit=None, src=None,
               close_ask=None, close_mid=None)
    if is_game_line(leg["market"]) or leg.get("thr") is None:
        return out
    b = by_leg.get((twin(leg["ticker"]), leg["side"]))
    if b:
        out["close_ask"], out["close_mid"] = b.get("la"), b.get("lm")
    lad = ladders.get(base_key(leg["ticker"], leg["side"]), [])
    t = leg["thr"]
    lower = [r for r in lad if r["thr"] < t]
    upper = [r for r in lad if r["thr"] > t]
    safer = (lower[-1:] if leg["side"] == "yes" else upper[:1])
    tight = (upper[:1] if leg["side"] == "yes" else lower[-1:])
    if safer:
        s = safer[0]
        out.update(safer_exists=True, safer_thr=s["thr"], safer_ask=s.get("la"),
                   safer_hit=s.get("hit"), src="board")
    if tight:
        x = tight[0]
        out.update(tighter_thr=x["thr"], tighter_ask=x.get("la"), tighter_hit=x.get("hit"))
    if out["safer_exists"] is None and leg.get("actual") is not None:
        fam = leg["family"]
        if fam in LADDER:
            step, floor = LADDER[fam]
            a = leg["actual"]
            if leg["side"] == "yes":
                if t - step >= floor:
                    out.update(safer_exists=True, safer_thr=t - step,
                               safer_hit=int(a >= t - step), src="realized_stat")
                else:
                    out.update(safer_exists=False, src="ladder_floor")
            else:
                out.update(safer_exists=True, safer_thr=t + step,
                           safer_hit=int(a < t + step), src="realized_stat")
    return out


def matched_player_pool(board_rows, taken_keys, band=0.02, min_pool=3, max_half_spread=0.02):
    """Price-matched passed legs on other players: stratum = date, market, side, ask band.

    Returns {stratum: (n_pool, pool_hit_rate, pool_mean_ask)}. A passed leg is
    excluded when the same player-stat-side ladder holds a taken leg."""
    taken_bases = {base_key(tk, sd) for tk, sd in taken_keys}
    pools = collections.defaultdict(list)
    for r in board_rows:
        if r.get("la") is None or r.get("lm") is None or r.get("hit") is None:
            continue
        if r["la"] - r["lm"] > max_half_spread + 1e-9:
            continue
        if (r["tk"], r["sd"]) in taken_keys or base_key(r["tk"], r["sd"]) in taken_bases:
            continue
        pools[stratum(r["tip"][:10], r["m"], r["sd"], r["la"], band)].append(r)
    return {k: (len(v), mean([x["hit"] for x in v]), mean([x["la"] for x in v]))
            for k, v in pools.items() if len(v) >= min_pool}


def stratum(date, market, side, ask, band=0.02):
    return "%s|%s|%s|%d" % (date, market, side, int(math.floor(ask / band + 1e-4)))


def classify_alternative(leg, cf, pool, cap_reached=False, min_gain=0.03):
    """Describe the alternative for one taken leg, for the post-mortem only.

    The pool hit rate is a same-slate outcome, so this label is hindsight and
    must not be used as a decision-time signal. It does not use this leg's own
    result.

    Standing rule: when the safer rung is at its exposure cap, the answer is a
    different player, never a tighter rung on the same player."""
    ask = cf.get("close_ask") or leg.get("ask")
    safer_ask = cf.get("safer_ask")
    if cf.get("safer_exists") and safer_ask is not None and ask is not None:
        if safer_ask - ask >= min_gain and not cap_reached:
            return "SAFER_RUNG"
    if pool is not None and ask is not None and pool[1] is not None and pool[1] - ask >= min_gain:
        return "SWITCH_PLAYER"
    if cap_reached:
        return "SWITCH_PLAYER_OR_PASS"
    return "KEEP"


# ---------------------------------------------------------------- 2. ladder detector

def ladder_displacement(slots):
    """Same slate, player, series family and side placed at two or more rungs.

    The safest rung is the highest threshold for NO and the lowest for YES.
    `later` marks a tighter rung first placed after the safest one;
    `bust_band` marks a tighter rung that missed while the safest rung hit."""
    groups = collections.defaultdict(list)
    for r in slots:
        if r.get("result") not in ("hit", "miss") or r.get("thr") is None or not r.get("player"):
            continue
        if is_game_line(r.get("market")):
            continue
        groups[(r["slate_date"], r["player"], family(r["market"]), r["side"])].append(r)
    out = []
    for (d, player, fam, side), g in sorted(groups.items()):
        rungs = sorted({x["thr"] for x in g})
        if len(rungs) < 2:
            continue
        safe = rungs[-1] if side == "no" else rungs[0]
        safe_rows = [x for x in g if x["thr"] == safe]
        safe_t0 = min((x.get("placed") or "") for x in safe_rows)
        safe_hit = int(safe_rows[0]["result"] == "hit")
        for t in rungs:
            if t == safe:
                continue
            rows = [x for x in g if x["thr"] == t]
            hit = int(rows[0]["result"] == "hit")
            out.append(dict(slate_date=d, player=player, family=fam, side=side,
                            safe_thr=safe, thr=t, safe_hit=safe_hit, hit=hit,
                            ask=mean([x.get("ask") for x in rows]), n_slots=len(rows),
                            later=min((x.get("placed") or "") for x in rows) > safe_t0,
                            bust_band=bool(safe_hit == 1 and hit == 0)))
    return out


# ---------------------------------------------------------------- 3. CLV

def leg_clv(entry_ask, close_ask, close_mid, placed_iso=None, tip_iso=None):
    """Ask-to-ask CLV is the headline: both prices are what a buyer pays.
    Mid-minus-ask is kept only to reconcile with pm_odds (it is biased down by
    half the closing spread)."""
    if entry_ask is None or close_ask is None:
        return None
    out = dict(clv_ask=close_ask - entry_ask,
               clv_mid_minus_ask=(close_mid - entry_ask) if close_mid is not None else None,
               half_spread_close=(close_ask - close_mid) if close_mid is not None else None)
    if placed_iso and tip_iso and len(placed_iso) >= 19 and len(tip_iso) >= 19:
        out["in_game"] = placed_iso[:19] > tip_iso[:19]   # same UTC offset assumed (PT)
    return out


# ---------------------------------------------------------------- 4. execution

def execution_row(prod_ask, fill_price, n_legs, n_games, cost, fee, contracts=None):
    """Log decomposition of one combo fill. All terms are >= 0 when they cost us.

      ln_total  = ln(all-in price / product of leg asks)
      ln_maker  = ln(fill price / product of leg asks)
      ln_fee    = ln((cost + fee) / cost)
      ln_struct = B_LEG * n + B_STACK * (n - n_games)   expected maker term
      ln_resid  = ln_maker - ln_struct                  maker- and time-specific
    """
    if not prod_ask or not fill_price or not n_legs or not cost:
        return None
    ln_maker = math.log(fill_price / prod_ask)
    ln_fee = math.log((cost + (fee or 0.0)) / cost)
    ln_struct = B_LEG * n_legs + B_STACK * max(0, n_legs - (n_games or n_legs))
    stake = cost + (fee or 0.0)
    ln_total = ln_maker + ln_fee
    drag = stake * (1.0 - math.exp(-ln_total))
    share = (lambda x: drag * x / ln_total) if abs(ln_total) > 1e-12 else (lambda x: 0.0)
    return dict(ln_total=ln_total, ln_maker=ln_maker, ln_fee=ln_fee, ln_struct=ln_struct,
                ln_resid=ln_maker - ln_struct, keep_prefee=prod_ask / fill_price,
                per_leg_haircut=1.0 - math.exp(-ln_maker / n_legs),
                stake=stake, dollar_drag=drag, drag_maker=share(ln_maker), drag_fee=share(ln_fee),
                drag_resid=share(ln_maker - ln_struct))


# ---------------------------------------------------------------- 5. calibration

def price_band(p):
    for hi, name in ((0.80, "lt80"), (0.85, "80_85"), (0.90, "85_90"), (0.95, "90_95")):
        if p < hi:
            return name
    return "ge95"


def leg_type(leg):
    if is_game_line(leg["market"]):
        return "line"
    if leg["side"] == "no":
        return "prop_no"
    return "prop_yes_prot" if leg["prot"] else "prop_yes"


def walk_forward(legs, k=SHRINK_K, warmup=MIN_PRIOR_DATES):
    """Expanding-window cell offsets. A leg on date D is scored only with
    cells built from dates before D. Returns the scored rows."""
    by_date = collections.defaultdict(list)
    for l in legs:
        if l.get("ask") is not None:
            by_date[l["slate_date"]].append(l)
    cells = collections.defaultdict(lambda: [0, 0.0, 0.0])   # n, hits, sum ask
    scored = []
    for i, d in enumerate(sorted(by_date)):
        for l in by_date[d]:
            c = "%s|%s|%s" % (l["sport"], leg_type(l), price_band(l["ask"]))
            n, h, a = cells[c]
            p = min(0.99, max(0.01, l["ask"] + (h - a) / (n + k)))
            flag = n >= FLAG_MIN_N and (h - a) / n <= FLAG_RESID
            if i >= warmup:
                scored.append(dict(l, cell=c, p_wf=p, prior_n=n, flagged=flag))
        for l in by_date[d]:
            c = "%s|%s|%s" % (l["sport"], leg_type(l), price_band(l["ask"]))
            cells[c][0] += 1
            cells[c][1] += l["hit"]
            cells[c][2] += l["ask"]
    return scored


def brier(rows, field):
    xs = [(r[field] - r["hit"]) ** 2 for r in rows if r.get(field) is not None]
    return mean(xs)


def clustered_residual(rows, price="ask", cluster="game"):
    """Mean of hit - price with a cluster-robust standard error."""
    rows = [r for r in rows if r.get(price) is not None]
    if not rows:
        return dict(n=0)
    m = mean([r["hit"] - r[price] for r in rows])
    sums = collections.defaultdict(float)
    for r in rows:
        sums[r[cluster]] += r["hit"] - r[price] - m
    se = math.sqrt(sum(v * v for v in sums.values())) / len(rows)
    return dict(n=len(rows), hit=mean([r["hit"] for r in rows]), price=mean([r[price] for r in rows]),
                resid=m, se=se, clusters=len(sums))


# ---------------------------------------------------------------- Dabble

def dabble_slip(legs, table=HEDGE_16):
    """One 16-leg slip: tier now, tier with one and two fewer misses, and the
    half-point count on both sides (hits by a half point and misses by one)."""
    if len(legs) != 16:
        raise ValueError("Dabble slips are always exactly 16 legs")
    graded = [l for l in legs if l.get("hit") in (0, 1)]
    miss = sum(1 - l["hit"] for l in graded)
    pay = lambda m: table[m] if 0 <= m < len(table) else 0.0
    near = lambda l: l.get("actual") is not None and abs(l["actual"] - l["line"]) <= 0.5
    return dict(graded=len(graded), misses=miss, tier_x=pay(miss),
                tier_x_one_fewer=pay(max(0, miss - 1)), tier_x_two_fewer=pay(max(0, miss - 2)),
                exp_miss_model=sum(1 - l["pe"] for l in graded if l.get("pe") is not None),
                exp_miss_market=sum(1 - l["q"] for l in graded if l.get("q") is not None),
                half_point_misses=sum(1 for l in graded if l["hit"] == 0 and near(l)),
                half_point_hits=sum(1 for l in graded if l["hit"] == 1 and near(l)))


# ---------------------------------------------------------------- driver

def run(args):
    slots = load_jsonl(args.legs)
    legs = distinct_legs(slots)
    by_leg, ladders = build_board(load_jsonl(args.board)) if args.board else ({}, {})
    board_rows = list(by_leg.values())
    taken = {(twin(l["ticker"]), l["side"]) for l in legs}
    pools = matched_player_pool(board_rows, taken) if board_rows else {}
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "leg_cf.jsonl"), "w", encoding="utf-8") as fh:
        for l in legs:
            if args.slate and l["slate_date"] != args.slate:
                continue
            cf = rung_counterfactual(l, by_leg, ladders)
            b = by_leg.get((twin(l["ticker"]), l["side"]))
            pool = None
            if b and b.get("la") is not None:
                pool = pools.get(stratum(b["tip"][:10], b["m"], b["sd"], b["la"]))
            clv = leg_clv(l["ask"], cf["close_ask"], cf["close_mid"], l["placed_first"], b["tip"] if b else None)
            row = dict(schema_version=1, shadow=True, **l)
            row.update(cf)
            row.update(alt_pool_n=pool[0] if pool else None, alt_pool_hit=pool[1] if pool else None,
                       alt_pool_ask=pool[2] if pool else None,
                       alternative=classify_alternative(l, cf, pool), clv=clv)
            fh.write(json.dumps(row) + "\n")
    with open(os.path.join(args.out, "ladder_flags.jsonl"), "w", encoding="utf-8") as fh:
        for r in ladder_displacement(slots):
            if not args.slate or r["slate_date"] == args.slate:
                fh.write(json.dumps(r) + "\n")
    scored = walk_forward(legs)
    summary = dict(n=len(scored), brier_ask=brier(scored, "ask"), brier_wf=brier(scored, "p_wf"),
                   brier_cal=brier(scored, "cal_p"),
                   flagged=clustered_residual([r for r in scored if r["flagged"]]),
                   unflagged=clustered_residual([r for r in scored if not r["flagged"]]))
    with open(os.path.join(args.out, "calibration_wf.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)
    print(json.dumps(summary))


def selftest():
    board = [dict(tk="KXNBAREB-26DEC01AAABBB-AAAX1-%d" % t, sd="no", thr=t, la=a, lm=a - 0.005,
                  tip="2026-12-01T19:00:00-08:00", hit=h, s="nba", m="player_rebounds")
             for t, a, h in ((10, 0.75, 0), (12, 0.86, 0), (14, 0.93, 1), (16, 0.97, 1))]
    by_leg, ladders = build_board(board)
    leg = dict(ticker="KXNBAREB-26DEC01AAABBB-AAAX1-12", side="no", market="KXNBAREB",
               family="NBAREB", thr=12, actual=13, hit=0, ask=0.85)
    cf = rung_counterfactual(leg, by_leg, ladders)
    assert cf["safer_thr"] == 14 and cf["safer_hit"] == 1 and cf["tighter_thr"] == 10, cf
    assert classify_alternative(leg, cf, None) == "SAFER_RUNG"
    assert classify_alternative(leg, cf, (5, 0.95, 0.86), cap_reached=True) == "SWITCH_PLAYER"
    yes = dict(ticker="KXNBAREB-26DEC01AAABBB-CCCY2-2", side="yes", market="KXNBAREBPROT",
               family="NBAREB", thr=2, actual=1, hit=0, ask=0.9)
    assert rung_counterfactual(yes, by_leg, ladders)["safer_exists"] is False
    slots = [dict(slate_date="2026-12-01", player="P", market="KXNBAREB", side="no", thr=t,
                  result=r, ask=a, placed=p, tag=g)
             for t, r, a, p, g in ((14, "hit", 0.93, "2026-12-01T10:00:00-08:00", "A"),
                                   (12, "miss", 0.86, "2026-12-01T11:00:00-08:00", "B"))]
    d = ladder_displacement(slots)
    assert len(d) == 1 and d[0]["later"] and d[0]["bust_band"], d
    c = leg_clv(0.85, 0.88, 0.875)
    assert abs(c["clv_ask"] - 0.03) < 1e-9 and abs(c["clv_mid_minus_ask"] - 0.025) < 1e-9
    e = execution_row(0.004, 0.006, 36, 12, 0.94, 0.066)
    assert abs(e["ln_maker"] - math.log(1.5)) < 1e-9 and abs(e["keep_prefee"] - 2 / 3) < 1e-9
    assert abs(e["drag_maker"] + e["drag_fee"] - e["dollar_drag"]) < 1e-9
    legs = [dict(slate_date="2026-12-%02d" % (1 + i // 40), sport="nba", market="KXNBAPTS", side="no",
                 prot=False, ask=0.9, hit=0 if i % 5 == 0 else 1, game=str(i // 8)) for i in range(400)]
    sc = walk_forward(legs)
    assert sc and all(0.01 <= r["p_wf"] <= 0.99 for r in sc)
    assert sc[-1]["p_wf"] < 0.9 and sc[-1]["flagged"]          # cell hits 80% at a 90c ask
    s = dabble_slip([dict(hit=1 if i > 2 else 0, line=1.5, actual=2.0 if i > 2 else 1.0, pe=0.7, q=0.68)
                     for i in range(16)])
    assert s["misses"] == 3 and s["tier_x"] == 8 and s["tier_x_one_fewer"] == 20
    assert s["half_point_misses"] == 3 and s["half_point_hits"] == 13
    print("SELFTEST PASS")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--legs", help="ticket-leg slots, layout of research/loss_autopsy/legs_all.jsonl")
    ap.add_argument("--board", help="board panel, layout of CLA-090_scripts/legs_fl.jsonl")
    ap.add_argument("--slate", help="YYYY-MM-DD; omit for every slate")
    ap.add_argument("--out", default="shadow_out")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.legs:
        ap.error("--legs is required")
    run(args)


if __name__ == "__main__":
    sys.exit(main())
