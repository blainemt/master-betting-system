"""CLA-324 rebounds leg-selection rules: shadow-only Python port of the jq stages.

STATUS: written on 2026-12-27 and NEVER EXECUTED (python3 is refused in the
worker session). The jq stages in this folder are the executed reference:

    stage_r2_legrules.jq   -> classify_pool()
    stage_p_picks.jq       -> build_picks()
    stage_t_ticket_rows.jq -> lint_tickets()
    stage_t_ticket_lint.jq -> lint_summary()

Run `python3 cla324_reb_leg_rules.py --selftest` first. It compares this port
with the jq goldens in tests/. Fix any difference here, not in the goldens.

Research only. Nothing in this file places a bet, sends an RFQ, opens a
database or edits production code. Every output row is inert
(promoted=False, action="NONE", 0.0 pp, $0.00).

Deliberate differences from the jq (the jq crashes, the port returns None):
  * build_picks(): an empty ladder gets exp_miss_rule=None (jq: null * 100 error).
  * lint_summary(): a block with no ticket or no NO leg gets None for its means
    (jq: division error).
"""
import argparse
import json
import math
import os
import sys

SCHEMA_LEG = "cla324.nba02.legrules.v1"
SCHEMA_PICKS = "cla324.nba02.picks.v1"
PROMOTED = False
ACTION = "NONE"

A_MIN = 0.96
B_MIN = 0.9
C_MIN = 0.8
P_RULE_A_CAP = 0.97
P_RULE_B = 0.86
WIDE_GUARD = 0.0601          # same guard as the jq: a 6c quote passes, 7c fails
EMPTY_BOOK_BID = 0.3
LOW_MINUTES = 20

ROLE_RANK = {"ANCHOR": 0, "ANCHOR_CHECK": 1, "PRICED_FLOOR": 2,
             "PRICED_FLOOR_CHECK": 3, "LAST_RESORT": 4, "EXCLUDE": 5}
DEMOTING = ("C_INJURY_TAG", "C_LOW_MINUTES", "C_TEAM_CHANGED")
LADDERS = ("100x", "250x", "500x", "1000x")
ANCHOR_CAPS = (6, 6, 8, 8)
PRICED_CAPS = (2, 3, 3, 4)
MAX_PER_TEAM = 2
MAX_PER_GAME = 3
KEPT_A = 8
KEPT_C = 4
LINT_START = "2026-12-20"
LINT_END = "2026-12-26"      # results for 2026-12-27 and later stay sealed

LEG_KEYS = ("schema_version", "sport", "slate_date", "pool_snapshot", "ticker",
            "game", "team", "player_seg", "side", "protected", "threshold",
            "bid", "ask", "mid", "width", "minutes_to_start", "price_class",
            "p_rule", "vetoes", "notes", "role", "order_key", "feed",
            "promoted", "action", "leg_adjust_pp", "max_stake_change_usd",
            "rank")

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS_ROOT = os.path.dirname(HERE)   # .../research/claude_architect/reports


# ---------------------------------------------------------------- numerics

def jq_round(x):
    """jq rounds half away from zero; Python's round() rounds half to even."""
    if x >= 0:
        return math.floor(x + 0.5)
    return -math.floor(-x + 0.5)


def rn(x, scale):
    return jq_round(x * scale) / scale


def r4(x):
    return rn(x, 10000)


def prod(values):
    out = 1
    for v in values:
        out = out * v
    return out


def num_str(x):
    """jq tostring for the label fields. 2 -> "2", 2.0 -> "2.0", 0.98 -> "0.98"."""
    return str(x)


# ---------------------------------------------------------------- leg rules

def price_class(ask):
    if ask is None:
        return "X"
    if ask >= A_MIN:
        return "A"
    if ask >= B_MIN:
        return "B"
    if ask >= C_MIN:
        return "C"
    return "D"


def p_rule(cls, ask):
    if cls == "A":
        return min(ask, P_RULE_A_CAP)
    if cls == "B":
        return P_RULE_B
    if cls == "C":
        return ask
    return None


def _has(leg, flag):
    return flag in (leg.get("fl") or [])


def leg_vetoes(leg, cls):
    v = []
    side = leg.get("side")
    prot = leg.get("prot")
    bid = leg.get("bid")
    ask = leg.get("ask")
    mts = leg.get("mts")
    if side != "yes":
        v.append("V_NO_CEILING")
    if side == "yes" and (prot is None or prot is False):
        v.append("V_NOT_PROTECTED")
    if leg.get("pre") is not True or (mts is not None and mts <= 0):
        v.append("V_IN_PLAY")
    if leg.get("inj") == "Out" or _has(leg, "LISTED_OUT"):
        v.append("V_LISTED_OUT")
    if bid is None or ask is None:
        v.append("V_NO_QUOTE")
    elif bid < EMPTY_BOOK_BID:
        v.append("V_EMPTY_BOOK")
    elif (ask - bid) > WIDE_GUARD:
        v.append("V_WIDE_QUOTE")
    if cls == "D":
        v.append("V_BELOW_FLOOR_PRICE")
    return v


def leg_notes(leg, cls):
    n = []
    inj = leg.get("inj")
    pm = leg.get("pm")
    st = leg.get("st")
    if cls == "B":
        n.append("C_B_BAND")
    if inj is not None and inj != "Not listed" and inj != "Out":
        n.append("C_INJURY_TAG")
    if pm is not None and pm < LOW_MINUTES:
        n.append("C_LOW_MINUTES")
    if _has(leg, "TEAM_CHANGED"):
        n.append("C_TEAM_CHANGED")
    if st is None:
        n.append("N_NO_FEED")
    elif st in ("THIN_SAMPLE", "NO_HISTORY"):
        n.append("N_THIN_FEED")
    if _has(leg, "OPP_CRASH"):
        n.append("L_OPP_CRASH")
    if _has(leg, "CTW_HI"):
        n.append("L_CTW_HI")
    if _has(leg, "CTW_LO"):
        n.append("L_CTW_LO")
    return n


def leg_role(cls, vetoes, notes):
    dem = len([x for x in notes if x in DEMOTING])
    if vetoes:
        return "EXCLUDE"
    if cls == "A":
        return "ANCHOR" if dem == 0 else "ANCHOR_CHECK"
    if cls == "C":
        return "PRICED_FLOOR" if dem == 0 else "PRICED_FLOOR_CHECK"
    return "LAST_RESORT"


def classify_leg(leg, slate_date="2026-12-27", pool_snapshot="latest_1352"):
    """One joined pool leg (stage R1 shape) -> one legrules row without rank."""
    ask = leg.get("ask")
    bid = leg.get("bid")
    cls = price_class(ask)
    vetoes = leg_vetoes(leg, cls)
    notes = leg_notes(leg, cls)
    role = leg_role(cls, vetoes, notes)
    seg = leg["tk"].split(":")[0].split("-")
    width = r4(ask - bid) if (bid is not None and ask is not None) else None
    mid = r4((bid + ask) / 2) if width is not None else None
    return {
        "schema_version": SCHEMA_LEG, "sport": "NBA", "slate_date": slate_date,
        "pool_snapshot": pool_snapshot, "ticker": leg["tk"],
        "game": seg[1][7:], "team": seg[2][0:3], "player_seg": seg[2],
        "side": leg.get("side"), "protected": leg.get("prot"),
        "threshold": leg.get("th"), "bid": bid, "ask": ask, "mid": mid,
        "width": width, "minutes_to_start": leg.get("mts"),
        "price_class": cls, "p_rule": p_rule(cls, ask),
        "vetoes": vetoes, "notes": notes, "role": role,
        "order_key": [ROLE_RANK[role], 0 - (ask if ask is not None else 0),
                      (width if width is not None else 9), leg["tk"]],
        "feed": {"status": leg.get("st"), "position": leg.get("pos"),
                 "ctw_z10": leg.get("cz"), "opp_orb_asof": leg.get("orb"),
                 "projected_minutes": leg.get("pm"),
                 "injury_status": leg.get("inj")},
        "promoted": PROMOTED, "action": ACTION,
        "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
    }


def classify_pool(legs, slate_date="2026-12-27", pool_snapshot="latest_1352"):
    rows = [classify_leg(l, slate_date, pool_snapshot) for l in legs]
    rows.sort(key=lambda r: r["order_key"])     # stable, like jq sort_by
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return rows


def validate_row(row):
    """Raise ValueError on any row that is not an inert, in-scope shadow row."""
    if tuple(row.keys()) != LEG_KEYS and set(row.keys()) != set(LEG_KEYS):
        raise ValueError("unexpected key set")
    if row["schema_version"] != SCHEMA_LEG:
        raise ValueError("schema_version")
    if row["sport"] != "NBA":
        raise ValueError("sport outside NBA")
    if row["promoted"] is not False:
        raise ValueError("promoted must be False")
    if row["action"] != "NONE":
        raise ValueError("action must be NONE")
    if row["leg_adjust_pp"] != 0:
        raise ValueError("leg_adjust_pp must be 0.0")
    if row["max_stake_change_usd"] != 0:
        raise ValueError("max_stake_change_usd must be 0.0 dollars")
    if row["role"] not in ROLE_RANK:
        raise ValueError("unknown role")
    if row["price_class"] not in ("A", "B", "C", "D", "X"):
        raise ValueError("unknown price class")
    if row["vetoes"] and row["role"] != "EXCLUDE":
        raise ValueError("a vetoed leg must be EXCLUDE")
    if row["side"] != "yes" and row["role"] != "EXCLUDE":
        raise ValueError("a NO rebounds leg must be EXCLUDE")
    if row["side"] == "yes" and row["protected"] is not True and row["role"] != "EXCLUDE":
        raise ValueError("a YES leg that is not protected must be EXCLUDE")
    if row["role"] in ("ANCHOR", "ANCHOR_CHECK") and row["price_class"] != "A":
        raise ValueError("an anchor must be price class A")
    if row["role"] != "EXCLUDE" and row["p_rule"] is None:
        raise ValueError("an eligible leg needs p_rule")
    return True


# ---------------------------------------------------------------- picks

def deal(rows, caps):
    """Round-robin deal over four ladders; a leg no ladder can take is dropped."""
    t = [[], [], [], []]
    i = 0
    for leg in rows:
        chosen = None
        for k in range(4):
            j = (k + i) % 4
            if (len(t[j]) < caps[j]
                    and len([x for x in t[j] if x["team"] == leg["team"]]) < MAX_PER_TEAM
                    and len([x for x in t[j] if x["game"] == leg["game"]]) < MAX_PER_GAME):
                chosen = j
                break
        if chosen is None:
            continue
        t[chosen].append(leg)
        i = (chosen + 1) % 4
    return t


def _group_max(rows, key):
    counts = {}
    for r in rows:
        counts[r[key]] = counts.get(r[key], 0) + 1
    return max(counts.values()) if counts else None


def _label(r):
    return r["player_seg"] + " " + num_str(r["threshold"]) + "+ @" + num_str(r["ask"])


def build_picks(rows, slate_date="2026-12-27", pool_snapshot="latest_1352"):
    anchors = sorted([r for r in rows if r["role"] == "ANCHOR"], key=lambda r: r["rank"])
    priced = sorted([r for r in rows if r["role"] == "PRICED_FLOOR"], key=lambda r: r["rank"])
    da = deal(anchors, ANCHOR_CAPS)
    dc = deal(priced, PRICED_CAPS)
    out = []
    for j in range(4):
        both = da[j] + dc[j]
        ask_product = prod([r["ask"] for r in both])
        out.append({
            "schema_version": SCHEMA_PICKS, "slate_date": slate_date,
            "pool_snapshot": pool_snapshot, "ladder": LADDERS[j],
            "anchors": [_label(r) for r in da[j]],
            "priced_floors": [_label(r) for r in dc[j]],
            "tickers": [r["ticker"] for r in both],
            "n_anchor": len(da[j]), "n_priced": len(dc[j]),
            "block_p_rule": rn(prod([r["p_rule"] for r in both]), 1000),
            "block_ask_product": rn(ask_product, 1000),
            "block_multiple": rn(1 / ask_product, 100),
            "exp_miss_rule": (rn(sum([1 - r["p_rule"] for r in both]), 100) if both else None),
            "max_per_team": _group_max(both, "team"),
            "max_per_game": _group_max(both, "game"),
            "promoted": PROMOTED, "action": ACTION,
        })
    return out


# ---------------------------------------------------------------- ticket lint

def ticket_leg_class(leg):
    if leg.get("s") != "yes":
        return "NO"
    if leg.get("prot") is None or leg.get("prot") is False:   # jq: (.prot | not)
        return "STD"
    a = leg["a"]
    if a >= A_MIN:
        return "A"
    if a >= B_MIN:
        return "B"
    if a >= C_MIN:
        return "C"
    return "D"


def _pr(leg):
    if leg["cls"] == "A":
        return min(leg["a"], P_RULE_A_CAP)
    if leg["cls"] == "B":
        return P_RULE_B
    return leg["a"]


def filter_ticket_legs(rows, start=LINT_START, end=LINT_END):
    """Graded rebounds ticket-legs with an ask, inside the allowed date window."""
    return [r for r in rows
            if start <= r["ld"] <= end and r["m"].startswith("KXNBAREB")
            and r.get("a") is not None and r.get("y") is not None]


def lint_ticket(legs, include_no=False):
    """All kept rebounds legs of ONE ticket -> one lint row (stage_t_ticket_rows.jq)."""
    L = []
    for leg in legs:
        seg = leg["m"].split("-")
        x = dict(leg)
        x["cls"] = ticket_leg_class(leg)
        x["pseg"] = seg[2]
        x["team"] = seg[2][0:3]
        x["game"] = seg[1]
        L.append(x)
    KA = sorted([x for x in L if x["cls"] == "A"], key=lambda x: 0 - x["a"])[:KEPT_A]
    KC = sorted([x for x in L if x["cls"] == "C"], key=lambda x: 0 - x["a"])[:KEPT_C]
    K = KA + KC
    cnt = {}
    for x in L:
        cnt[x["cls"]] = cnt.get(x["cls"], 0) + 1
    mt = _group_max(L, "team")
    mg = _group_max(L, "game")
    mp = _group_max(L, "pseg")
    violations = []
    if cnt.get("B", 0) > 0:
        violations.append("HAS_B_BAND")
    if cnt.get("NO", 0) > 0:
        violations.append("HAS_NO_CEILING")
    if cnt.get("STD", 0) > 0:
        violations.append("HAS_UNPROTECTED_YES")
    if cnt.get("D", 0) > 0:
        violations.append("HAS_BELOW_FLOOR_PRICE")
    if cnt.get("C", 0) > KEPT_C:
        violations.append("C_OVER_4")
    if cnt.get("A", 0) > KEPT_A:
        violations.append("A_OVER_8")
    if mt is not None and mt > MAX_PER_TEAM:
        violations.append("TEAM_OVER_2")
    if mg is not None and mg > MAX_PER_GAME:
        violations.append("GAME_OVER_3")
    if mp is not None and mp > 1:
        violations.append("PLAYER_OVER_1")
    row = {
        "tk": legs[0]["tk"], "ld": max([x["ld"] for x in legs]), "n": len(L),
        "counts": {c: cnt.get(c, 0) for c in ("A", "B", "C", "D", "NO", "STD")},
        "max_team": mt, "max_game": mg, "max_player": mp,
        "violations": violations,
        "clean": 1 if len([x for x in L if x["y"] == 0]) == 0 else 0,
        "exp_ask": prod([x["a"] for x in L]),
        "exp_rule": prod([_pr(x) for x in L]),
        "kept": len(K), "keptA": len(KA), "keptC": len(KC),
        "kept_clean": 1 if len([x for x in K if x["y"] == 0]) == 0 else 0,
        "kept_exp": prod([_pr(x) for x in K]),
        "kept_ask": prod([x["a"] for x in K]),
    }
    if include_no:
        row["no_ask"] = [x["a"] for x in L if x["cls"] == "NO"]
        row["no_y"] = [x["y"] for x in L if x["cls"] == "NO"]
    return row


def lint_tickets(rows, include_no=False):
    """Raw ticket-leg rows -> one lint row per ticket, ordered by ticket id."""
    kept = filter_ticket_legs(rows)
    by_tk = {}
    for r in kept:
        by_tk.setdefault(r["tk"], []).append(r)
    return [lint_ticket(by_tk[tk], include_no) for tk in sorted(by_tk)]


def _mean(values, scale):
    if not values:
        return None
    return rn(sum(values) / len(values), scale)


def lint_summary(rows):
    """Raw ticket-leg rows -> the stage_t_ticket_lint.jq summary object."""
    T = lint_tickets(rows, include_no=True)
    K = [t for t in T if t["kept"] > 0]
    K26 = [t for t in K if t["ld"] == "2026-12-26"]
    no_n = sum([len(t["no_ask"]) for t in T])
    return {
        "tickets": len(T),
        "block": {"obs_clean": sum([t["clean"] for t in T]),
                  "exp_ask": rn(sum([t["exp_ask"] for t in T]), 100),
                  "exp_rule": rn(sum([t["exp_rule"] for t in T]), 100)},
        "kept": {"tickets": len(K),
                 "mean_kept": _mean([t["kept"] for t in K], 10),
                 "meanA": _mean([t["keptA"] for t in K], 10),
                 "meanC": _mean([t["keptC"] for t in K], 10),
                 "obs_clean": sum([t["kept_clean"] for t in K]),
                 "exp_rule": rn(sum([t["kept_exp"] for t in K]), 100),
                 "exp_ask": rn(sum([t["kept_ask"] for t in K]), 100),
                 "before_clean": sum([t["clean"] for t in K]),
                 "mean_mult": _mean([1 / t["kept_ask"] for t in K], 100)},
        "kept_dec26": {"tickets": len(K26),
                       "mean_kept": _mean([t["kept"] for t in K26], 10),
                       "obs_clean": sum([t["kept_clean"] for t in K26]),
                       "exp_rule": rn(sum([t["kept_exp"] for t in K26]), 100),
                       "before_clean": sum([t["clean"] for t in K26])},
        "no_legs": {"n": no_n,
                    "hits": sum([sum(t["no_y"]) for t in T]),
                    "ask": (rn(sum([sum(t["no_ask"]) for t in T]) / no_n * 1000, 1) / 10
                            if no_n else None)},
    }


# ---------------------------------------------------------------- io and cli

def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def safe_out_path(path):
    """Refuse any output path outside research/claude_architect/reports/."""
    real = os.path.realpath(path)
    root = os.path.realpath(REPORTS_ROOT)
    if os.path.commonpath([real, root]) != root:
        raise ValueError("output path must be under research/claude_architect/reports/")
    return real


def write_jsonl(path, rows):
    real = safe_out_path(path)
    with open(real, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def same(a, b, tol=1e-9):
    """Deep equality with a float tolerance; int 1 equals float 1.0."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


def selftest():
    t = os.path.join(HERE, "tests")
    fails = []
    rows = classify_pool(read_json(os.path.join(t, "fixture_pool_joined.json")))
    gold = read_jsonl(os.path.join(t, "expected_legrules.jsonl"))
    if len(rows) != len(gold):
        fails.append("legrules row count %d vs %d" % (len(rows), len(gold)))
    for got, exp in zip(rows, gold):
        if not same(got, exp):
            fails.append("legrules " + exp["ticker"])
        try:
            validate_row(got)
        except ValueError as err:
            fails.append("validate " + got["ticker"] + " " + str(err))
    picks = build_picks(rows)
    gold_p = read_jsonl(os.path.join(t, "expected_picks.jsonl"))
    for got, exp in zip(picks, gold_p):
        if not same(got, exp):
            fails.append("picks " + exp["ladder"])
    legs = read_jsonl(os.path.join(t, "fixture_ticket_legs.jsonl"))
    gold_t = read_jsonl(os.path.join(t, "expected_ticket_rows.jsonl"))
    got_t = lint_tickets(legs)
    if len(got_t) != len(gold_t):
        fails.append("ticket rows count")
    for got, exp in zip(got_t, gold_t):
        if not same(got, exp):
            fails.append("ticket row " + exp["tk"])
    gold_s = read_json(os.path.join(t, "expected_ticket_lint.json"))
    if not same(lint_summary(legs), gold_s):
        fails.append("ticket lint summary")
    print(json.dumps({"selftest": "PASS" if not fails else "FAIL",
                      "legrules": len(gold), "picks": len(gold_p),
                      "ticket_rows": len(gold_t), "fails": fails}))
    return 0 if not fails else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-324 rebounds leg rules (shadow only)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pool-joined", help="stage R1 output (JSON array)")
    ap.add_argument("--out", help="legrules JSONL, under research/claude_architect/reports/")
    ap.add_argument("--picks-out", help="picks JSONL, same root")
    ap.add_argument("--slate-date", default="2026-12-27")
    ap.add_argument("--pool-snapshot", default="latest_1352")
    ap.add_argument("--ticket-legs", help="ticket-leg JSONL (CLA-305 ticket_legs_rung shape)")
    ap.add_argument("--lint-out", help="per-ticket lint JSONL, same root")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.pool_joined:
        if not a.out:
            ap.error("--out is required with --pool-joined")
        rows = classify_pool(read_json(a.pool_joined), a.slate_date, a.pool_snapshot)
        for r in rows:
            validate_row(r)
        write_jsonl(a.out, rows)
        if a.picks_out:
            write_jsonl(a.picks_out, build_picks(rows, a.slate_date, a.pool_snapshot))
    if a.ticket_legs:
        legs = read_jsonl(a.ticket_legs)
        if a.lint_out:
            write_jsonl(a.lint_out, lint_tickets(legs))
        print(json.dumps(lint_summary(legs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
