#!/usr/bin/env python3
"""CLA-337 prototype: leg-selection rules from PP1 time-on-ice share (catalog NHL-04). SHADOW ONLY.

Nothing here places an order, calls a trading API, opens a database or edits production code.
Every row it writes carries action = "LOG_ONLY" and applied = false.

  python3 cla337_pp1_rules.py --selftest
  python3 cla337_pp1_rules.py --replay          graded tracked legs (Dec 3-26) through the leg rules
  python3 cla337_pp1_rules.py --slate 2026-12-27 pre-bet shadow rows for the slate (no outcome is read)

Inputs are JSONL extracts written by CLA-242 / CLA-243 and the pre-bet fields of ticket receipts.
"""
import argparse, collections, glob, json, math, os, sys

SCHEMA = "cla337.rules.v1"
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
ROOT = "/workspace/master-betting"
HOLDOUT_FROM = "2026-12-27"  # results from this slate on are sealed

TEAMS = ("ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LA MIN MTL NJ NSH NYI NYR OTT PHI PIT SEA SJ STL TB TOR UTA VAN "
         "VGK WPG WSH").split()
PLAYER_SERIES = ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST")
GAME_SERIES = ("KXNHLTOTAL", "KXNHLSPREAD", "KXNHLTEAMTOTAL", "KXNHLGAME")

P = {
    "pp1_share_min": 0.45, "pp1_rank_max": 5, "pp2_share_min": 0.15, "min_prior_games": 5, "star_share": 0.75,
    "role_delta": 0.25, "stale_days": 4.0, "off_pp_p1u_max": 0.05,
    "tight_width": 0.05, "min_bid": 0.30, "floor_85": 0.85, "floor_90": 0.90,
    "pp1_tail_cap": 0.93,            # shadow: a first-unit NO ceiling is never credited above this
    "max_points_no_per_ticket": 1,   # standing coaching rule of Nov 28 (NHL player-points NO)
    "max_player_legs_per_team_group": 1,
    "wave_cap_share": 0.40,          # POLICY (needs Blaine): share of a wave's stake on one game group
    "dabble_legs": 16, "dabble_model_credit_cap": 0.70,
}


# ------------------------------------------------------------------ tickers
def series_of(ticker):
    return (ticker or "").split("-")[0].upper()


def is_prot_series(series):
    """Protected Picks is a property of the SERIES name. A substring test on the whole ticker
    misreads WSHAPROTAS21 / WSHIPROTAS62 (the Protas brothers) as protected."""
    s = (series or "").upper()
    return s.endswith("PROT") and len(s) > 4


def split_matchup(mt):
    for i in (2, 3):
        if mt[:i] in TEAMS and mt[i:] in TEAMS:
            return mt[:i], mt[i:]
    return None, None


def parse_ticker(ticker):
    """Return series, away, home, kind and, per kind, team / n / player code. None for a non-NHL ticker."""
    parts = (ticker or "").upper().split("-")
    s = parts[0]
    base = s[:-4] if is_prot_series(s) else s
    if not base.startswith("KXNHL") or len(parts) < 3:
        return None
    away, home = split_matchup(parts[1][7:])
    out = {"series": s, "base_series": base, "away": away, "home": home, "game": parts[1][7:], "date_token": parts[1][:7]}
    if base in PLAYER_SERIES:
        code = parts[2]
        team = None
        for t in sorted((x for x in (away, home) if x), key=len, reverse=True):
            if code.startswith(t):
                team = t
                break
        out.update(kind="player", team=team, code=code, rung=int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else None)
    elif base == "KXNHLTOTAL":
        out.update(kind="total", n=int(parts[2]))
    elif base in ("KXNHLSPREAD", "KXNHLTEAMTOTAL"):
        body = parts[2]
        team = next((t for t in sorted(TEAMS, key=len, reverse=True) if body.startswith(t)), None)
        out.update(kind="spread" if base == "KXNHLSPREAD" else "team_total", team=team, n=int(body[len(team):]) if team else None)
    elif base == "KXNHLGAME":
        out.update(kind="moneyline", team=parts[2])
    else:
        out.update(kind="other")
    return out


# ------------------------------------------------------------------ role
def pp_class(prior_games, share_l10, rank5):
    if prior_games is None or prior_games < P["min_prior_games"] or share_l10 is None:
        return "unknown"
    if rank5 is not None and rank5 <= P["pp1_rank_max"] and share_l10 >= P["pp1_share_min"]:
        return "PP1"
    return "PP2" if share_l10 >= P["pp2_share_min"] else "noPP"


def role_state(row):
    """row: pp_class, pp_share_l10, pp_role_change, p_first_unit_tonight, status, feature_age_days, in_last_unit (optional)."""
    c = row.get("pp_class") or "unknown"
    fresh = row.get("status") == "OK" and (row.get("feature_age_days") is None or row["feature_age_days"] <= P["stale_days"])
    p1u = row.get("p_first_unit_tonight")
    flags = []
    if c == "PP1" and (row.get("pp_share_l10") or 0) >= P["star_share"]:
        flags.append("STAR_SHARE")
    if row.get("pp_role_change") == "up":
        flags.append("ROLE_UP")
    if row.get("pp_role_change") == "down":
        flags.append("ROLE_DOWN")
    if c == "PP1" and row.get("in_last_unit") is False:
        flags.append("OUT_OF_LAST_UNIT")
    if not fresh:
        flags.append("STALE_OR_THIN")
    on = c == "PP1" and fresh and "ROLE_DOWN" not in flags and "OUT_OF_LAST_UNIT" not in flags and (p1u is None or p1u >= 0.90)
    off = c == "noPP" and fresh and "ROLE_UP" not in flags and p1u is not None and p1u <= P["off_pp_p1u_max"]
    return {"pp_class": c, "fresh": fresh, "flags": flags, "locked_on_first_unit": on, "locked_off_power_play": off}


# ------------------------------------------------------------------ Kalshi leg rule
def kalshi_leg_rule(leg, row=None, floor=None):
    """leg: ticker, side, ask, bid, mid, cal_p, quote_before_start. row: the player's as-of role row (player legs)."""
    floor = P["floor_85"] if floor is None else floor
    tk = parse_ticker(leg.get("ticker"))
    side = (leg.get("side") or "yes").lower()
    out = {"schema_version": SCHEMA, "row_type": "leg", "venue": "kalshi", "ticker": leg.get("ticker"), "side": side,
           "kind": tk["kind"] if tk else None, "series": tk["series"] if tk else None, "team": tk.get("team") if tk else None,
           "game_group": None, "team_group": None, "reasons": [], "p_use": None, "tier": None,
           "action": "LOG_ONLY", "applied": False, "max_stake_change_usd": 0}
    if tk is None:
        out["tier"] = "NOT_NHL"
        return out
    out["game_group"] = "nhl:game:%s:%s" % (tk["date_token"], tk["game"])
    if tk["kind"] == "player":
        out["team_group"] = "nhl:team:%s:%s" % (tk["date_token"], tk["team"])
    ask, bid, mid = leg.get("ask"), leg.get("bid"), leg.get("mid")
    if mid is None and ask is not None and bid is not None:
        mid = (ask + bid) / 2
    width = None if ask is None or bid is None else round(ask - bid, 3)
    cal = leg.get("cal_p")
    p_use = mid if cal is None or mid is None else min(mid, cal)
    out.update(ask=ask, mid=mid, width=width)
    if tk["kind"] != "player":
        out["tier"] = "GAME_LEVEL"          # PP share sets no gate on a game-level leg (section 4.7)
        out["p_use"] = p_use
        return out
    rs = role_state(row or {})
    out.update(pp_class=rs["pp_class"], role_flags=rs["flags"], locked_on_first_unit=rs["locked_on_first_unit"],
               locked_off_power_play=rs["locked_off_power_play"], rung=tk["rung"], model_only_forbidden=True)
    if side == "yes" and not is_prot_series(tk["series"]):
        out["tier"] = "BLOCK_NO_PROT"       # standing order; no NHL *PROT series exists
        out["reasons"].append("YES_PLAYER_PROP_NOT_PROT")
        return out
    if leg.get("quote_before_start") is False:
        out["tier"] = "BLOCK_IN_PLAY"
        out["reasons"].append("QUOTE_AFTER_START")
        return out
    if ask is None or bid is None or bid < P["min_bid"]:
        out["tier"] = "NO_QUOTE"
        out["reasons"].append("EMPTY_OR_ONE_SIDED_BOOK")
        return out
    if width >= P["tight_width"]:
        out["reasons"].append("WIDE_QUOTE")
    veto = []
    if tk["base_series"] == "KXNHLAST" and rs["pp_class"] == "PP1":
        veto.append("AST_NO_ON_FIRST_UNIT")
    if rs["pp_class"] == "PP1" and p_use is not None and p_use > P["pp1_tail_cap"]:
        p_use = P["pp1_tail_cap"]
        out["reasons"].append("PP1_TAIL_CAP")
    if "ROLE_UP" in rs["flags"]:
        out["reasons"].append("ROLE_UP_PRICE_ONLY")
    out["p_use"] = None if p_use is None else round(p_use, 4)
    out["meets_85"] = p_use is not None and p_use >= P["floor_85"]
    out["meets_90"] = p_use is not None and p_use >= P["floor_90"]
    if veto:
        out["tier"] = "VETO_SHADOW"
        out["reasons"] += veto
    elif "WIDE_QUOTE" in out["reasons"]:
        out["tier"] = "WIDE_QUOTE"
    elif p_use is None or p_use < floor:
        out["tier"] = "BELOW_FLOOR"
    elif rs["locked_off_power_play"]:
        out["tier"] = "ELIGIBLE_ROLE_LOCKED_OFF_PP"
    elif rs["pp_class"] == "PP1":
        out["tier"] = "ELIGIBLE_FIRST_UNIT"
    elif rs["pp_class"] == "unknown" or not rs["fresh"]:
        out["tier"] = "ELIGIBLE_PRICE_ONLY"
    else:
        out["tier"] = "ELIGIBLE_OFF_FIRST_UNIT"
    return out


# ------------------------------------------------------------------ dependence signs
def scoring_signs(leg):
    """+1: the leg is helped when that team scores more; -1: helped when it scores less."""
    tk = parse_ticker(leg.get("ticker"))
    if tk is None or tk.get("away") is None:
        return {}
    yes = (leg.get("side") or "yes").lower() == "yes"
    s = 1 if yes else -1
    a, h = tk["away"], tk["home"]
    if tk["kind"] == "player":
        return {tk["team"]: s} if tk["team"] else {}
    if tk["kind"] == "total":
        return {a: s, h: s}
    if tk["kind"] == "team_total":
        return {tk["team"]: s}
    if tk["kind"] in ("spread", "moneyline"):
        opp = h if tk["team"] == a else a
        return {tk["team"]: s, opp: -s}
    return {}


def ticket_audit(legs, stake_usd=None, ticket_id=None):
    """legs: list of dicts with ticker and side. Reads no outcome."""
    nhl = []
    for l in legs:
        tk = parse_ticker(l.get("ticker"))
        if tk is not None and tk.get("away"):
            nhl.append((l, tk))
    yes_np = [l["ticker"] for l, tk in nhl if tk["kind"] == "player" and (l.get("side") or "yes").lower() == "yes" and not is_prot_series(tk["series"])]
    pts_no = [l["ticker"] for l, tk in nhl if tk["base_series"] == "KXNHLPTS" and (l.get("side") or "").lower() == "no"]
    games = collections.defaultdict(list)
    teams = collections.Counter()
    for l, tk in nhl:
        games[tk["date_token"] + ":" + tk["game"]].append((l, tk))
        if tk["kind"] == "player":
            teams[tk["date_token"] + ":" + str(tk["team"])] += 1
    opp_pairs, same_blocks = [], []
    for g, items in games.items():
        if len(items) > 1:
            same_blocks.append({"game": g, "legs": len(items)})
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (la, ta), (lb, tb) = items[i], items[j]
                sa, sb = scoring_signs(la), scoring_signs(lb)
                if any(t in sb and sb[t] == -sa[t] for t in sa):
                    kinds = sorted((ta["kind"] == "player", tb["kind"] == "player"))
                    kind = "player_vs_player" if kinds == [True, True] else "player_vs_game" if kinds == [False, True] else "game_vs_game"
                    opp_pairs.append({"a": la["ticker"] + ":" + la["side"], "b": lb["ticker"] + ":" + lb["side"], "kind": kind})
    indep = sum(1 for g, items in games.items() if len(items) == 1 and items[0][1]["kind"] != "player")
    viol = []
    if yes_np:
        viol.append("YES_PLAYER_PROP_NOT_PROT")
    if len(pts_no) > P["max_points_no_per_ticket"]:
        viol.append("NHL_POINTS_NO_OVER_COACHING_CAP")
    if any(v > P["max_player_legs_per_team_group"] for v in teams.values()):
        viol.append("TEAM_GROUP_STACK")
    if any(p["kind"] != "game_vs_game" for p in opp_pairs):
        viol.append("OPPOSITE_DIRECTION_PLAYER_PAIR")
    return {"schema_version": SCHEMA, "row_type": "ticket", "ticket_id": ticket_id, "stake_usd": stake_usd, "n_legs": len(legs),
            "n_nhl_legs": len(nhl), "n_nhl_player_legs": sum(1 for _, tk in nhl if tk["kind"] == "player"),
            "n_nhl_points_no": len(pts_no), "yes_player_without_prot": yes_np, "nhl_game_groups": len(games),
            "same_game_blocks": same_blocks, "opposite_direction_pairs": opp_pairs, "independent_nhl_game_legs": indep,
            "violations": viol, "action": "LOG_ONLY", "applied": False, "max_stake_change_usd": 0}


def wave_audit(tickets, cap_share=None):
    """tickets: list of (ticket_id, stake_usd, legs). Stake at risk per NHL game group and per leg."""
    cap = P["wave_cap_share"] if cap_share is None else cap_share
    total = sum(s or 0 for _, s, _ in tickets)
    by_game = collections.defaultdict(lambda: {"tickets": set(), "stake": 0.0, "legs": set()})
    by_leg = collections.defaultdict(lambda: {"tickets": set(), "stake": 0.0})
    for tid, stake, legs in tickets:
        seen = set()
        for l in legs:
            tk = parse_ticker(l.get("ticker"))
            if tk is None or not tk.get("away"):
                continue
            g = "nhl:game:%s:%s" % (tk["date_token"], tk["game"])
            key = l["ticker"] + ":" + (l.get("side") or "yes")
            by_leg[key]["tickets"].add(tid)
            by_leg[key]["stake"] += stake or 0
            by_game[g]["legs"].add(key)
            if g not in seen:
                seen.add(g)
                by_game[g]["tickets"].add(tid)
                by_game[g]["stake"] += stake or 0
    rows = []
    for g, v in sorted(by_game.items(), key=lambda kv: -kv[1]["stake"]):
        share = v["stake"] / total if total else None
        rows.append({"schema_version": SCHEMA, "row_type": "wave_group", "group": g, "tickets": len(v["tickets"]), "unique_legs": len(v["legs"]),
                     "stake_usd": round(v["stake"], 2), "share_of_wave_stake": None if share is None else round(share, 3),
                     "over_cap": share is not None and share > cap, "cap_share": cap,
                     "replacement_rule": "at the cap, take a leg from a different game group; never a tighter rung, never a unit mate",
                     "action": "LOG_ONLY", "applied": False})
    return {"wave_stake_usd": round(total, 2), "tickets": len(tickets), "groups": rows,
            "legs": sorted(({"leg": k, "tickets": len(v["tickets"]), "stake_usd": round(v["stake"], 2)} for k, v in by_leg.items()), key=lambda x: -x["stake_usd"])}


# ------------------------------------------------------------------ Dabble
def dabble_leg_rule(stat, side, row, model_p=None, anchor_p=None):
    rs = role_state(row or {})
    out = {"schema_version": SCHEMA, "row_type": "leg", "venue": "dabble", "stat": stat, "side": side, "pp_class": rs["pp_class"],
           "role_flags": rs["flags"], "reasons": [], "action": "LOG_ONLY", "applied": False}
    if stat == "goals" and side == "less":
        out["tier"] = "BLOCK_STANDING_ORDER"
        out["reasons"].append("NHL_GOALS_LESS_EXCLUDED")
        return out
    if stat not in ("shots_on_goal", "points", "assists"):
        out["tier"] = "NOT_IN_CORE_LIST"
        return out
    ps = [x for x in (model_p, anchor_p) if x is not None]
    p = min(ps) if ps else None
    if side == "less":
        if rs["pp_class"] == "PP1":
            out["tier"] = "VETO_SHADOW"; out["reasons"].append("LESS_ON_FIRST_UNIT")
        elif rs["pp_class"] == "unknown":
            out["tier"] = "VETO_SHADOW"; out["reasons"].append("LESS_ON_UNKNOWN_ROLE")
        else:
            out["tier"] = "ELIGIBLE_OFF_FIRST_UNIT"
    else:
        if rs["locked_on_first_unit"]:
            out["tier"] = "ELIGIBLE_FIRST_UNIT_LOCKED"
        elif rs["pp_class"] == "PP1":
            out["tier"] = "VETO_SHADOW"; out["reasons"].append("MORE_WITHOUT_ROLE_LOCK")
        else:
            out["tier"] = "PRICE_ONLY"; out["reasons"].append("MORE_OFF_FIRST_UNIT")
    if p is not None and out["tier"] in ("PRICE_ONLY",) and anchor_p is None:
        p = min(p, P["dabble_model_credit_cap"])
        out["reasons"].append("MODEL_CREDIT_CAP")
    out["p_use"] = None if p is None else round(p, 4)
    return out


def dabble_slip_audit(legs):
    """legs: dicts with team, stat, side, event_id. Exactly 16 legs; no opposite-direction pair on one team."""
    viol = []
    if len(legs) != P["dabble_legs"]:
        viol.append("NOT_16_LEGS")
    by_team = collections.defaultdict(list)
    for l in legs:
        if l.get("sport") == "nhl" and l.get("team"):
            by_team[(l.get("event_id"), l["team"])].append(l)
    opp, stacks = 0, 0
    for k, v in by_team.items():
        pts = [x for x in v if x["stat"] in ("points", "assists")]
        if {x["side"] for x in pts} == {"more", "less"}:
            opp += 1
        if len(pts) > 2:
            stacks += 1
    if opp:
        viol.append("OPPOSITE_DIRECTION_TEAM_PAIR")
    if stacks:
        viol.append("MORE_THAN_2_POINT_LEGS_ONE_TEAM")
    return {"schema_version": SCHEMA, "row_type": "dabble_slip", "n_legs": len(legs), "violations": viol, "action": "LOG_ONLY", "applied": False}


# ------------------------------------------------------------------ post-mortem
def postmortem(side, stat, hit, share_l10, realized_share, team_pp_sec, in_unit_tonight=None, unit_mates_2plus=0, team_goals=None):
    """Class of a graded leg. Uses tonight's realised numbers, so it is never a pre-game input."""
    if hit:
        return "HIT"
    dd = None if share_l10 is None or realized_share is None else realized_share - share_l10
    if side in ("yes", "more"):
        if team_pp_sec is not None and team_pp_sec < 120:
            return "MISS_LOW_TEAM_PP_TIME"
        if in_unit_tonight is False:
            return "MISS_OUT_OF_UNIT_TONIGHT"
        if dd is not None and dd <= -P["role_delta"]:
            return "MISS_DEPLOYMENT_SHORTFALL"
        return "MISS_VARIANCE"
    if unit_mates_2plus >= 1:
        return "MISS_UNIT_BLOWUP"
    if dd is not None and dd >= P["role_delta"]:
        return "MISS_ROLE_UP_TONIGHT"
    if team_goals is not None and team_goals >= 4:
        return "MISS_TEAM_SCORED_4_PLUS"
    return "MISS_VARIANCE"


# ------------------------------------------------------------------ CLI helpers
def rd(p):
    with open(p) as f:
        for l in f:
            l = l.strip()
            if l:
                yield json.loads(l)


def cell(rows, p="ask"):
    n = len(rows)
    if not n:
        return None
    e = [r["result"] - r[p] for r in rows]
    m = sum(e) / n
    g = collections.defaultdict(float)
    for r, x in zip(rows, e):
        g[r["slate_date"]] += x - m
    se = math.sqrt(sum(v * v for v in g.values())) / n if len(g) > 1 else None
    return {"n": n, "dates": len(g), "hit": round(sum(r["result"] for r in rows) / n, 4), "ask": round(sum(r["ask"] for r in rows) / n, 4),
            "gap": round(m, 4), "se": None if se is None else round(se, 4), "brier_ask": round(sum(x * x for x in e) / n, 5)}


def replay():
    L = [r for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_legs_all.jsonl"))
         if r["slate_date"] < HOLDOUT_FROM and r["src"] in ("trk_dec03_21", "ft_dec26") and r["result"] is not None and r["joined"] and r["ask"] is not None]
    tiers = collections.defaultdict(list)
    for r in L:
        d = kalshi_leg_rule(r, r, floor=P["floor_85"])
        tiers[d["tier"]].append(r)
        if d["tier"].startswith("ELIGIBLE") and d.get("meets_90"):
            tiers[d["tier"] + "|90"].append(r)
    ds = sorted({r["slate_date"] for r in L})
    split = ds[len(ds) // 2]
    out = {"legs": len(L), "dates": len(ds), "split": split, "tiers": {}}
    for t, rows in sorted(tiers.items()):
        out["tiers"][t] = {"all": cell(rows), "first_half": cell([r for r in rows if r["slate_date"] < split]),
                           "second_half": cell([r for r in rows if r["slate_date"] >= split])}
    json.dump(out, open(os.path.join(HERE, "res_R_rule_replay.json"), "w"), indent=1)
    for t, v in out["tiers"].items():
        print(t, v["all"], "| H1", v["first_half"] and (v["first_half"]["n"], v["first_half"]["gap"]), "| H2", v["second_half"] and (v["second_half"]["n"], v["second_half"]["gap"]))


def unit_edges(slate):
    """Mean 10-game points per game of each team's first-unit skaters, from the as-of slate rows."""
    u = collections.defaultdict(list)
    opp = {}
    for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_nhl04_%s.jsonl" % slate)):
        opp[r["team"]] = r["opponent"]
        if r["pp_class"] == "PP1" and r["features"] and r["features"].get("pts_pg_l10") is not None:
            u[r["team"]].append(r["features"]["pts_pg_l10"])
    m = {t: sum(v) / len(v) for t, v in u.items() if len(v) >= 3}
    return {t: {"unit_points_pg": round(m[t], 3), "opp": opp.get(t), "edge": round(m[t] - m[opp[t]], 3) if opp.get(t) in m else None} for t in m}


def slate(day):
    assert day >= "2026-12-26"
    extra = {}
    p243 = os.path.join(R, "CLA-243_scripts", "legs_nhl05_%s.jsonl" % day)
    if os.path.exists(p243):
        for r in rd(p243):
            extra[r["ticker"] + ":" + r["side"]] = r
    rows = []
    for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_legs_nhl04_%s.jsonl" % day)):
        x = extra.get(r["leg"]) or {}
        r = dict(r, in_last_unit=x.get("in_last_unit") if r.get("pp_class") == "PP1" else None)
        d = kalshi_leg_rule(r, r)
        d.update(slate_date=day, player_name=r.get("player_name"), pp_share_l10=r.get("pp_share_l10"), p_first_unit_tonight=r.get("p_first_unit_tonight"),
                 feature_age_days=r.get("feature_age_days"), proj_pp1=x.get("proj_pp1"), result=None)
        rows.append(d)
    tickets = []
    for p in sorted(glob.glob(os.path.join(ROOT, "data/real_bets/%s_D2*.json" % day))):
        j = json.load(open(p))
        if not isinstance(j, dict) or not j.get("legs"):
            continue
        legs = [{"ticker": l.get("ticker"), "side": l.get("side") or "yes"} for l in j["legs"] if isinstance(l, dict) and l.get("ticker")]
        tickets.append((j.get("tag") or os.path.basename(p), j.get("stake"), legs))
    aud = [ticket_audit(legs, stake, tid) for tid, stake, legs in tickets]
    wave = wave_audit(tickets)
    edges = unit_edges(day)
    with open(os.path.join(HERE, "shadow_rules_%s.jsonl" % day), "w") as f:
        for d in rows:
            f.write(json.dumps(d) + "\n")
        for a in aud:
            f.write(json.dumps(dict(a, slate_date=day)) + "\n")
        for g in wave["groups"]:
            f.write(json.dumps(dict(g, slate_date=day)) + "\n")
    print("legs", len(rows), dict(collections.Counter(d["tier"] for d in rows)))
    print("eligible at 90", sum(1 for d in rows if d["tier"].startswith("ELIGIBLE") and d.get("meets_90")))
    print("tickets", len(aud), "with NHL legs", sum(1 for a in aud if a["n_nhl_legs"]), "violations", dict(collections.Counter(v for a in aud for v in a["violations"])))
    print("wave stake", wave["wave_stake_usd"])
    for g in wave["groups"]:
        print(g["group"], "tickets", g["tickets"], "stake", g["stake_usd"], "share", g["share_of_wave_stake"], "over_cap", g["over_cap"])
    for l in wave["legs"]:
        tk = parse_ticker(l["leg"].rsplit(":", 1)[0])
        e = edges.get(tk.get("team")) if tk and tk.get("team") else None
        print(l, "unit_edge", e)
    json.dump({"wave": wave, "unit_edges": edges, "tiers": dict(collections.Counter(d["tier"] for d in rows))},
              open(os.path.join(HERE, "res_S_slate_%s.json" % day), "w"), indent=1)


def selftest():
    import unittest
    sys.path.insert(0, HERE)
    suite = unittest.defaultTestLoader.discover(HERE, pattern="test_cla337_pp1_rules.py")
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if res.wasSuccessful() else 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--slate")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    if a.replay:
        replay()
    if a.slate:
        slate(a.slate)
