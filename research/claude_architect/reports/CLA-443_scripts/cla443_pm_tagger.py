"""CLA-443 prototype: possession-type pre-bet tagger and post-mortem attributor (shadow only).

Schema written: cla443.ptype_pm.v1 (one JSON object per leg, one per ticket, one per slate).
Every row carries action "none", p_adj 0 and stake_usd 0: nothing here changes a live ticket.

Inputs
  feed    : rows of schema cla254.ptype.v1 (CLA-254 stage C), kind "player"; fields used:
            slate, team, kalshi_key, player, status, leak_ok, tr_dep_c, flags
  tickets : [{ticket, stake, legs: [{tk, sd, a, prot?, y?, realised?}]}]
            y and realised are optional and are used only by attribute() after settlement.
  spreads : optional {kalshi game code: closing spread magnitude}; only feeds the T4 hypothesis tag.

Rules (thresholds fixed before any forward data; see report section 7)
  T1_TRDEP_YES_U96  NBA YES player prop, ask < 0.96, feed tr_dep_c >= 0.05 (flag TR_DEP_HI)
                    -> VETO_SHADOW, suggested action "switch_player" (never a tighter rung)
  T2_TRDEP_YES_U85  subset of T1 with ask < 0.85 -> severity "high"
  T3_TRDEP_STACK    two or more YES legs of one T1 player in one ticket -> WARN "one_leg_per_player_game"
  T4_TRDEP_SPREAD6  T1 leg in a game with |closing spread| >= 6 -> INFO (hypothesis H3, not a rule)
  W1_FEED_MISSING   NBA player prop with no usable feed row (status not OK/OK_STALE, or leak_ok false)
  W2_NOT_PROT       YES player prop whose series does not end in PROT (standing order breach)
Post-mortem modes (attribute): HIT, MISS_MINUTES (min < 0.75 x last-20 minutes),
  MISS_TR_STARVED (realised transition points at least 3 below the as-of per-game rate),
  MISS_OTHER, UNKNOWN (no realised data).
"""
import json, math, re, sys, collections

SCHEMA = "cla443.ptype_pm.v1"
PROPS = ("PTS", "3PT", "REB", "AST", "PRA", "STL", "BLK")
TR_DEP_CUT = 0.05
KAL2ESPN = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}
# audit-only shadow haircuts measured on placed legs Dec 3-26 (player-game weighted, report section 4.2).
# They are NOT prices and must not feed a live model.
HAIRCUT = {"lt85": -0.178, "85to95": -0.029}


def parse_leg(tk):
    p = tk.split("-")
    ser = p[0]
    if not ser.startswith("KXNBA"):
        return None
    mk = ser[5:].replace("PROT", "")
    if mk not in PROPS or len(p) < 4:
        return dict(series=ser, mk=mk, prop=False, game=p[1] if len(p) > 1 else None)
    team = KAL2ESPN.get(p[2][:3], p[2][:3])
    tok = re.sub("[0-9]", "", p[2][3:])
    try:
        thr = float(p[3])
    except ValueError:
        thr = None
    return dict(series=ser, mk=mk, prop=True, game=p[1], team=team, tok=tok, thr=thr, prot=ser.endswith("PROT"))


def index_feed(feed, slate):
    idx = {}
    for r in feed:
        if r.get("kind") != "player" or r.get("slate") != slate:
            continue
        idx[(r["team"], r.get("kalshi_key"))] = r
    return idx


def tag_ticket(t, idx, spreads=None):
    spreads = spreads or {}
    rows, t1_players = [], collections.Counter()
    for leg in t["legs"]:
        pl = parse_leg(leg["tk"])
        rules, verdict, sev, sugg = [], "PASS", None, None
        feed = None
        if pl and pl["prop"]:
            if leg["sd"] == "yes" and not pl["prot"]:
                rules.append("W2_NOT_PROT")
            # kalshi_key in the feed is first initial + last name; ticker token may join all name parts
            feed = idx.get((pl["team"], pl["tok"]))
            if feed is None:
                for (tm, kk), r in idx.items():
                    if tm == pl["team"] and kk and (pl["tok"].endswith(kk[1:]) and pl["tok"][:1] == kk[:1]):
                        feed = r
                        break
            ok = feed is not None and feed.get("status") in ("OK", "OK_STALE") and feed.get("leak_ok") is True
            if not ok:
                rules.append("W1_FEED_MISSING")
            elif leg["sd"] == "yes" and leg["a"] is not None and leg["a"] < 0.96 and (feed.get("tr_dep_c") or -1) >= TR_DEP_CUT:
                rules.append("T1_TRDEP_YES_U96")
                t1_players[feed["player"]] += 1
                sev = "high" if leg["a"] < 0.85 else "normal"
                if leg["a"] < 0.85:
                    rules.append("T2_TRDEP_YES_U85")
                if abs(spreads.get(pl["game"], 0) or 0) >= 6:
                    rules.append("T4_TRDEP_SPREAD6")
                sugg = "switch_player"
        rows.append(dict(leg=leg, pl=pl, feed=feed, rules=rules, sev=sev, sugg=sugg))
    out = []
    for r in rows:
        if "T1_TRDEP_YES_U96" in r["rules"] and t1_players[r["feed"]["player"]] >= 2:
            r["rules"].append("T3_TRDEP_STACK")
        rl = r["rules"]
        verdict = "VETO_SHADOW" if "T1_TRDEP_YES_U96" in rl else ("WARN" if any(x.startswith(("W", "T3")) for x in rl) else ("INFO" if rl else "PASS"))
        a = r["leg"]["a"]
        p_shadow = a
        if "T1_TRDEP_YES_U96" in rl and a is not None:
            p_shadow = min(0.999, max(0.001, a + (HAIRCUT["lt85"] if a < 0.85 else HAIRCUT["85to95"])))
        out.append(dict(schema=SCHEMA, kind="leg", ticket=t["ticket"], tk=r["leg"]["tk"], sd=r["leg"]["sd"], ask=a,
                        player=(r["feed"] or {}).get("player"), team=(r["pl"] or {}).get("team"), mk=(r["pl"] or {}).get("mk"),
                        tr_dep_c=(r["feed"] or {}).get("tr_dep_c"), feed_status=(r["feed"] or {}).get("status", "NO_ROW") if r["pl"] and r["pl"].get("prop") else "NA",
                        rules=rl, verdict=verdict, severity=r["sev"], suggestion=r["sugg"], p_shadow_audit=p_shadow,
                        action="none", p_adj=0, stake_usd=0))
    legs = out
    ea = sum(1 - l["ask"] for l in legs if l["ask"] is not None)
    es = sum(1 - l["p_shadow_audit"] for l in legs if l["p_shadow_audit"] is not None)
    vr = 1.0
    for l in legs:
        if l["verdict"] == "VETO_SHADOW":
            vr *= l["p_shadow_audit"] / l["ask"]
    tick = dict(schema=SCHEMA, kind="ticket", ticket=t["ticket"], stake_usd_placed=t.get("stake"), legs=len(legs),
                t1_legs=sum(1 for l in legs if l["verdict"] == "VETO_SHADOW"), t2_legs=sum(1 for l in legs if "T2_TRDEP_YES_U85" in l["rules"]),
                t3_players=sorted(p for p, c in t1_players.items() if c >= 2), exp_miss_ask=round(ea, 3), exp_miss_shadow_audit=round(es, 3),
                winprob_ratio_shadow_audit=round(vr, 4), action="none", p_adj=0, stake_usd=0)
    return legs, tick


def attribute(leg_row, leg_in):
    """Post-mortem mode for one settled leg. leg_in may carry y and realised {min, min20, tr_pts, tppg}."""
    y = leg_in.get("y")
    rz = leg_in.get("realised") or {}
    if y is None:
        return "UNSETTLED"
    if y == 1:
        return "HIT"
    if not rz:
        return "UNKNOWN"
    if rz.get("min") is not None and rz.get("min20") and rz["min"] < 0.75 * rz["min20"]:
        return "MISS_MINUTES"
    if rz.get("tr_pts") is not None and rz.get("tppg") is not None and rz["tr_pts"] - rz["tppg"] <= -3:
        return "MISS_TR_STARVED"
    return "MISS_OTHER"


def run(feed, tickets, slate, spreads=None, settled=False):
    idx = index_feed(feed, slate)
    out, tk_rows = [], []
    for t in tickets:
        legs, tick = tag_ticket(t, idx, spreads)
        if settled:
            for l, li in zip(legs, t["legs"]):
                l["pm_mode"] = attribute(l, li)
                l["y"] = li.get("y")
            tick["misses"] = sum(1 for li in t["legs"] if li.get("y") == 0)
            tick["t1_misses"] = sum(1 for l in legs if l["verdict"] == "VETO_SHADOW" and l.get("y") == 0)
            tick["rescuable_by_t1"] = tick["misses"] > 0 and tick["misses"] == tick["t1_misses"]
        out += legs
        tk_rows.append(tick)
    out += tk_rows
    pl_usd = collections.defaultdict(float)
    tot = sum(t.get("stake") or 0 for t in tickets)
    for t, tick in zip(tickets, tk_rows):
        for p in set(l["player"] for l in out if l["kind"] == "leg" and l["ticket"] == t["ticket"] and l["verdict"] == "VETO_SHADOW"):
            pl_usd[p] += t.get("stake") or 0
    out.append(dict(schema=SCHEMA, kind="slate", slate=slate, tickets=len(tickets), stake_usd_placed=round(tot, 4),
                    t1_player_dollar_share={p: round(v / tot, 3) for p, v in sorted(pl_usd.items(), key=lambda x: -x[1])} if tot else {},
                    action="none", p_adj=0, stake_usd=0))
    return out


if __name__ == "__main__":
    # usage: cla443_pm_tagger.py FEED.jsonl TICKETS.json SLATE OUT.jsonl [--settled]
    feed = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    tickets = json.load(open(sys.argv[2]))
    rows = run(feed, tickets, sys.argv[3], settled="--settled" in sys.argv)
    with open(sys.argv[4], "w") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    c = collections.Counter(r["verdict"] for r in rows if r["kind"] == "leg")
    print(len(rows), dict(c))
