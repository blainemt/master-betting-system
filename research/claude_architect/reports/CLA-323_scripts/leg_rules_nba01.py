#!/usr/bin/env python3
"""CLA-323 leg-selection rules for NBA rebound legs (catalog item NBA-01).

THIS FILE HAS NEVER BEEN EXECUTED. Python is refused in the research runner
that wrote it. It is a line-by-line port of the FIXED jq stages
(s1_leg_rules_fixed.jq, s2_ticket_lint_fixed.jq); the jq stages are what ran.
Run `python3 -m unittest test_leg_rules_nba01 -v` in this folder before use.

Shadow / research only: reads files, writes one output file, places nothing,
changes no stake (every row carries promoted=false, action=NONE, $0).
The class rate is a gate, not a probability: p_book is the quote mid.
Standard library only.
"""
import argparse
import json
import math
import os
import re
import sys

SCHEMA = "cla323.nba01.legrules.v1"
TICKER_RE = re.compile(
    r"(?P<ser>[A-Z0-9]+)-(?P<gm>[0-9A-Z]+)-(?P<tm>[A-Z]{3})(?P<pl>[A-Z]+)(?P<j>[0-9]*)-(?P<k>[0-9]+)")
POS_CODE_RE = re.compile(r"(PG|SG|SF|PF)$")
OK_INJURY_RE = re.compile(r"Not listed|Available|Probable")
REVIEW_FLAGS = ("STALE_HISTORY", "WIDE_QUOTE", "MINUTES_BELOW_WINDOW")
CHANCES_PER_36 = 65.0          # on-floor rebound chances per 36 minutes (CLA-138)
ANCHOR_RATE = 0.983
PROT_SHORTFALL = 0.055         # measured hit minus ask, Protected YES under 96c
MAX_REB_LEGS, MAX_TEAM, MAX_GAME, MISS_BUDGET = 6, 2, 3, 0.10


def r4(x):
    """jq: (. * 10000 | round) / 10000, half away from zero (inputs are >= 0)."""
    return None if x is None else math.floor(x * 10000 + 0.5) / 10000


def _alt(a, b):
    """jq `a // b`: b when a is null or false."""
    return b if a is None or a is False else a


def klass(cr):
    if cr is None:
        return "NONE"
    return "ANCHOR" if cr >= 3 else ("SUPPORT" if cr >= 2 else "THIN")


def band_rate(cr):
    if cr is None:
        return None
    for cut, rate in ((3, 0.983), (2.5, 0.934), (2, 0.910), (1.5, 0.837), (1, 0.661)):
        if cr >= cut:
            return rate
    return 0.362


def no_klass(ic):
    if ic is None:
        return "NONE"
    return "CEIL_3X" if ic >= 3 else ("CEIL_2P5X" if ic >= 2.5 else "CEIL_TIGHT")


def no_rate(ic):
    if ic is None:
        return None
    for cut, rate in ((3, 0.990), (2.5, 0.972), (2, 0.943), (1.5, 0.857)):
        if ic >= cut:
            return rate
    return 0.639


def is_reb(leg):
    return (leg.get("series") or "").startswith("KXNBAREB") or \
        (leg.get("ticker") or "").startswith("KXNBAREB")


def build_lookup(shadow_rows):
    """token -> shadow row (last row wins, as in jq) plus the ambiguous tokens."""
    rows, ids = {}, {}
    for s in shadow_rows:
        for t in s.get("kalshi_player_tokens") or []:
            rows[t] = s
            ids.setdefault(t, set()).add(s.get("athlete_id"))
    return {"rows": rows, "amb": {t for t, v in ids.items() if len(v) > 1}}


def _core(leg, lookup):
    """Shared by S1 and S2. Returns None when the ticker does not parse."""
    m = TICKER_RE.fullmatch(leg.get("ticker") or "")
    if m is None:
        return None
    c = m.groupdict()
    t1 = c["tm"] + c["pl"]
    t2 = c["tm"] + POS_CODE_RE.sub("", c["pl"])
    rows = lookup["rows"]
    tk = t1 if rows.get(t1) is not None else (t2 if rows.get(t2) is not None else None)
    amb = tk is not None and tk in lookup["amb"]
    s = None if (tk is None or amb) else rows[tk]
    k = int(c["k"])
    yes = (leg.get("side") or "").lower() == "yes"
    prot = "PROT" in c["ser"]
    f = (s or {}).get("features") or None
    mins = x = cr = None
    if f is not None:
        mins = min(f["pmin_20"], _alt(s.get("prod_projected_minutes"), f["pmin_20"]))
        x = mins * 65 / 36 * f["reb_conv_20"]
        cr = None if x <= 0 else x / k
    if cr is None:
        kl, q = "NONE", None
    elif yes:
        kl, q = klass(cr), band_rate(cr)
    else:
        kl, q = no_klass(1 / cr), no_rate(1 / cr)
    return dict(c=c, s=s, k=k, yes=yes, prot=prot, f=f, mins=mins, x=x, cr=cr,
                kl=kl, q=q, amb=amb)


def leg_rule(leg, lookup):
    """Stage S1 (fixed): one shadow row per rebound leg. Never drops a leg."""
    a, b = leg.get("side_ask"), leg.get("side_bid")
    base = {"schema_version": SCHEMA, "mode": "shadow", "ticker": leg.get("ticker")}
    tail = {"class_rate_is_gate_only": True, "promoted": False, "action": "NONE",
            "stake_change_usd": 0}
    d = _core(leg, lookup)
    if d is None:
        base.update(series=leg.get("series"), side=leg.get("side"), protected=None,
                    game_key=None, team=None, player=_alt(leg.get("player"), None),
                    player_token=None, athlete_id=None, rung=None, ask=a, bid=b, mid=None,
                    prod_model_p=_alt(leg.get("model_p"), None),
                    tip_utc=_alt(leg.get("start_utc"), None),
                    injury_status=_alt(leg.get("injury_status"), None), features=None,
                    anchor_rung=None, klass="NONE", class_rate=None,
                    vetoes=["TICKER_UNPARSED"], flags=[], decision="VETO", p_book=None,
                    eff=None)
        base.update(tail)
        return base
    c, s, f, yes, prot = d["c"], d["s"], d["f"], d["yes"], d["prot"]
    kl, q, cr, x = d["kl"], d["q"], d["cr"], d["x"]
    mid = (a + b) / 2 if (a is not None and b is not None) else None
    prod = None if s is None else s.get("prod_projected_minutes")
    v = []
    if not yes:
        v.append("NO_PLAYER_CEILING")
    if yes and not prot:
        v.append("YES_NOT_PROT")
    if _alt(leg.get("phase"), "pregame") != "pregame":
        v.append("NOT_PREGAME")
    if d["amb"]:
        v.append("AMBIGUOUS_PLAYER_TOKEN")
    elif s is None:
        v.append("NO_SHADOW_ROW")
    elif f is None:
        v.append("NO_HISTORY" if s.get("status") == "NO_HISTORY" else "HISTORY_LT_8")
    elif cr is None:
        v.append("NO_CUSHION")
    if yes and kl == "THIN":
        v.append("THIN_CUSHION")
    if yes and kl == "SUPPORT":
        v.append("CUSHION_UNDER_3")
    if b is None or b < 0.30:
        v.append("EMPTY_BOOK")
    if not OK_INJURY_RE.search(_alt(leg.get("injury_status"), "Not listed")):
        v.append("INJURY_TAG")
    fl = []
    if s is not None and s.get("status") == "STALE_HISTORY":
        fl.append("STALE_HISTORY")
    if a is not None and b is not None and (a - b) > 0.05:
        fl.append("WIDE_QUOTE")
    if f is not None and prod is not None and (prod - f["pmin_20"]) <= -5:
        fl.append("MINUTES_BELOW_WINDOW")
    if yes and prot and a is not None and a < 0.96:
        fl.append("PROT_UNDER_96")
    if q is not None and a is not None and a > q:
        fl.append("ASK_ABOVE_CLASS_RATE")
    feats = None
    if f is not None:
        hist = s.get("history") or {}
        feats = {"pmin_20": f["pmin_20"], "prod_projected_minutes": prod,
                 "minutes_used": r4(d["mins"]), "reb_conv_20": f["reb_conv_20"],
                 "xreb": r4(x), "cushion": r4(cr), "reb_mean_20": f.get("reb_mean_20"),
                 "reb_median_20": f.get("reb_median_20"),
                 "days_since_last_game": hist.get("days_since_last_game"),
                 "team_games_not_on_disk": hist.get("team_games_not_on_disk")}
    if v:
        decision = "VETO"
    elif any(g in REVIEW_FLAGS for g in fl):
        decision = "REVIEW"
    else:
        decision = "INCLUDE"
    eff = None
    if q is not None and a is not None and a < 1 and q < 1:
        eff = r4(math.log(1 / a) / math.log(1 / q))
    base.update(series=c["ser"], side=leg.get("side"), protected=prot, game_key=c["gm"],
                team=c["tm"], player=_alt(leg.get("player"), None),
                player_token=c["tm"] + c["pl"],
                athlete_id=None if s is None else _alt(s.get("athlete_id"), None),
                rung=d["k"], ask=a, bid=b, mid=mid,
                prod_model_p=_alt(leg.get("model_p"), None),
                tip_utc=_alt(leg.get("start_utc"), None),
                injury_status=_alt(leg.get("injury_status"), None), features=feats,
                anchor_rung=None if x is None else 2 * math.floor(x / 6),
                klass=kl, class_rate=q, vetoes=v, flags=fl, decision=decision,
                p_book=r4(mid), eff=eff)
    base.update(tail)
    return base


def _slim(leg, lookup):
    a = leg.get("side_ask")
    side = (leg.get("side") or "").lower()
    d = _core(leg, lookup)
    if d is None:
        return dict(ticker=leg.get("ticker"), side=side, gm=None, tm=None, tok=None,
                    ask=a, kl="UNPARSED", amb=False, q=a, qh=a)
    if d["kl"] == "ANCHOR":
        qh = ANCHOR_RATE
    elif a is None:
        qh = None
    elif d["yes"] and d["prot"] and a < 0.96:
        qh = a - PROT_SHORTFALL
    else:
        qh = a
    c = d["c"]
    return dict(ticker=leg.get("ticker"), side=side, gm=c["gm"], tm=c["tm"],
                tok=c["tm"] + c["pl"], ask=a, kl=d["kl"], amb=d["amb"],
                q=_alt(d["q"], a), qh=qh)


def _count_groups(items, key):
    out = {}
    for it in items:
        out[key(it)] = out.get(key(it), 0) + 1
    return out


def _prod(vals):
    p = 1
    for v in vals:
        p = p * v
    return r4(p)


def ticket_lint(ticket, lookup):
    """Stage S2 (fixed), one ticket. Returns (row, slim_legs)."""
    legs = ticket.get("legs") or []
    R = [_slim(l, lookup) for l in legs if is_reb(l)]
    RP = [r for r in R if r["kl"] != "UNPARSED"]
    by_player = {}
    for l in legs:
        if l.get("player_key") is not None:
            by_player.setdefault(l["player_key"], []).append(is_reb(l))
    stacked = sum(1 for flags in by_player.values() if any(flags) and not all(flags))
    n = lambda pred: sum(1 for r in R if pred(r))
    n_reb, anchor = len(R), n(lambda r: r["kl"] == "ANCHOR")
    no_side = n(lambda r: r["side"] != "yes")
    unparsed, ask_missing = n(lambda r: r["kl"] == "UNPARSED"), n(lambda r: r["ask"] is None)
    dup = sum(1 for c in _count_groups(RP, lambda r: r["gm"] + "|" + r["tok"]).values() if c > 1)
    max_team = max(_count_groups(RP, lambda r: r["gm"] + r["tm"]).values(), default=0)
    max_game = max(_count_groups(RP, lambda r: r["gm"]).values(), default=0)
    miss = sum(1 - r["q"] for r in R if r["q"] is not None)
    lint = []
    for cond, code in ((no_side > 0, "REB_NO_SIDE"),
                       (n_reb > anchor + no_side, "REB_NON_ANCHOR"),
                       (dup > 0, "REB_DUP_PLAYER"), (max_team > MAX_TEAM, "REB_TEAM_CAP"),
                       (max_game > MAX_GAME, "REB_GAME_CAP"),
                       (n_reb > MAX_REB_LEGS, "REB_COUNT_CAP"),
                       (miss > MISS_BUDGET, "REB_MISS_BUDGET"),
                       (stacked > 0, "REB_STACKED_PLAYER"),
                       (unparsed > 0, "REB_TICKER_UNPARSED"),
                       (ask_missing > 0, "REB_ASK_MISSING")):
        if cond:
            lint.append(code)
    row = {"tag": ticket.get("tag"), "target": ticket.get("target_multiple"),
           "stake": ticket.get("stake"), "n_legs": ticket.get("n_legs"), "n_reb": n_reb,
           "anchor": anchor, "support": n(lambda r: r["kl"] == "SUPPORT"),
           "thin": n(lambda r: r["kl"] == "THIN"), "none": n(lambda r: r["kl"] == "NONE"),
           "no_side": no_side, "unparsed": unparsed, "ask_missing": ask_missing,
           "ambiguous": n(lambda r: r["amb"]),
           "ceil_classes": [r["kl"] for r in R if r["side"] != "yes"],
           "under96": n(lambda r: r["side"] == "yes" and r["ask"] is not None and r["ask"] < 0.96),
           "dup_player": dup, "max_team": max_team, "max_game": max_game,
           "stacked_players": stacked,
           "p_all_reb_asks": _prod(r["ask"] for r in R if r["ask"] is not None),
           "p_all_reb_class": _prod(r["q"] for r in R if r["q"] is not None),
           "p_all_reb_haircut": _prod(r["qh"] for r in R if r["qh"] is not None),
           "exp_reb_miss": r4(miss), "lint": lint}
    return row, R


def wave_lint(tickets, lookup):
    """Stage S2 (fixed), whole wave: ticket rows plus cross-ticket leg exposure."""
    rows, groups = [], {}
    tot = sum(_alt(t.get("stake"), 0) for t in tickets)
    for t in tickets:
        row, R = ticket_lint(t, lookup)
        rows.append(row)
        for r in R:
            key = (r["ticker"] or "") + "|" + r["side"]
            groups.setdefault(key, []).append((r, _alt(t.get("stake"), 0)))
    legs = []
    for key in sorted(groups):
        g = groups[key]
        usd = sum(st for _, st in g)
        legs.append({"ticker": g[0][0]["ticker"], "side": g[0][0]["side"],
                     "kl": g[0][0]["kl"], "ask": g[0][0]["ask"], "tickets": len(g),
                     "usd": r4(usd), "share": r4(usd / tot) if tot > 0 else None})
    by_class = _count_groups(legs, lambda l: l["kl"])
    lint_counts = _count_groups([c for r in rows for c in r["lint"]], lambda c: c)
    wave = {"distinct_legs": len(legs),
            "by_class": [[k, by_class[k]] for k in sorted(by_class)],
            "top": sorted(legs, key=lambda l: -l["tickets"])[:6],
            "on_3_plus": sum(1 for l in legs if l["tickets"] > 2),
            "on_10_plus": sum(1 for l in legs if l["tickets"] >= 10),
            "over_quarter_stake": sum(1 for l in legs
                                      if l["share"] is not None and l["share"] > 0.25)}
    return {"tickets": rows, "wave": wave, "total_stake": r4(tot),
            "lint_counts": [[k, lint_counts[k]] for k in sorted(lint_counts)]}


def read_json_stream(path):
    """A file holding one or more JSON values back to back (JSONL or `cat a b`)."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    dec, pos, out = json.JSONDecoder(), 0, []
    while pos < len(text):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text):
            break
        obj, pos = dec.raw_decode(text, pos)
        out.append(obj)
    return out


def run_pool(shadow_path, pool_path):
    lookup = build_lookup(read_json_stream(shadow_path))
    pool = read_json_stream(pool_path)[0]
    out = []
    for leg in pool.get("legs") or []:
        if is_reb(leg):
            row = leg_rule(leg, lookup)
            row["pool_generated_pt"] = pool.get("generated_pt")
            out.append(row)
    return out


def run_tickets(shadow_path, ticket_paths):
    lookup = build_lookup(read_json_stream(shadow_path))
    tickets = [t for p in ticket_paths for t in read_json_stream(p)
               if isinstance(t, dict) and "tag" in t]
    return wave_lint(tickets, lookup)


def selftest():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")
    sh = os.path.join(here, "fixture_shadow.jsonl")
    got1 = run_pool(sh, os.path.join(here, "fixture_pool.json"))
    exp1 = read_json_stream(os.path.join(here, "expected_s1_fixed.jsonl"))
    got2 = run_tickets(sh, [os.path.join(here, "fixture_tickets.json"),
                            os.path.join(here, "fixture_tickets_edge.json")])
    exp2 = read_json_stream(os.path.join(here, "expected_s2_fixed.json"))[0]
    ok1 = json.dumps(got1, sort_keys=True) == json.dumps(exp1, sort_keys=True)
    ok2 = json.dumps(got2, sort_keys=True) == json.dumps(exp2, sort_keys=True)
    print("S1 rows %d expected %d exact_match %s" % (len(got1), len(exp1), ok1))
    print("S2 tickets %d exact_match %s" % (len(got2["tickets"]), ok2))
    print("exact text match can fail on float formatting; the unittest file compares with a tolerance")
    return 0 if (ok1 and ok2) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-323 rebound leg rules (shadow only)")
    ap.add_argument("--shadow", help="cla228.nba01.v1 shadow feed (JSONL)")
    ap.add_argument("--pool", help="prewarm pool JSON; writes S1 rows")
    ap.add_argument("--tickets", nargs="*", help="receipt files; writes the S2 lint")
    ap.add_argument("--out", help="output path (default: stdout)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.shadow or not (a.pool or a.tickets):
        ap.error("--shadow plus --pool or --tickets is required")
    if a.pool:
        text = "\n".join(json.dumps(r, ensure_ascii=False) for r in run_pool(a.shadow, a.pool)) + "\n"
    else:
        text = json.dumps(run_tickets(a.shadow, a.tickets), ensure_ascii=False) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
