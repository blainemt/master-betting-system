#!/usr/bin/env python3
"""CLA-338 stage R (projected-PP1 rules lint): Python port of stage_r_rules.jq.

UNEXECUTED DRAFT. python3 was refused in the session that wrote this file, so
this port has never been run. The jq program stage_r_rules.jq produced every
output on disk and is the reference. Run test_pp1_change_rules.py first; it
compares this port with tests/out_stage_r.jsonl row by row.

Shadow only: every row carries action LOG_ONLY, applied False and a stake
change of 0 dollars. Nothing here places a bet, sends an RFQ, changes a
probability or reads a database.

Inputs
  legs     JSONL rows with schema cla243.nhl05.leg.v1 (CLA-243 stage D output)
  tickets  JSONL rows {ticket_id, kind, stake_usd, legs: ["<ticker>:<side>", ...]}
           kind is "kalshi_combo" or "dabble16"

Output (one leg row per listed leg, then one ticket row, per ticket)
  cla338.nhl05.rule.leg.v1     pp1_call, confirmed, exposure_group, rules
  cla338.nhl05.rule.ticket.v1  unit groups, pair counts, rules

CLI
  python3 pp1_change_rules.py LEGS.jsonl TICKETS.jsonl [MORE_TICKETS.jsonl ...]
  python3 pp1_change_rules.py --selftest tests
"""
import json
import re
import sys
from collections import Counter

LEG_IN_SCHEMA = "cla243.nhl05.leg.v1"
LEG_SCHEMA = "cla338.nhl05.rule.leg.v1"
TICKET_SCHEMA = "cla338.nhl05.rule.ticket.v1"
REPLACEMENT_RULE = (
    "replace the leg with a different player outside every exposure_group "
    "already on the ticket; never a tighter rung on the same player; "
    "a Dabble slip stays at 16 legs"
)
PLAYER_PROP_RE = re.compile("PTS|AST|GOAL|SOG|SHOT")
CALLS = {"STAY": "ON", "PROMOTED": "CHANGED_UP", "DEMOTED": "CHANGED_DOWN", "OFF": "OFF"}
LEVELS = ("BLOCK_STANDING", "SHADOW_VETO", "ADVISORY")
NEW_TICKET_FIELDS = (
    "n_unique_legs", "duplicate_legs", "same_side_unit_player_pairs",
    "opposite_side_unit_player_pairs", "leg_rule_counts",
)


def _jq_text(value):
    """Text jq string interpolation would give (strings bare, the rest as JSON)."""
    return value if isinstance(value, str) else json.dumps(value, separators=(",", ":"))


def _jq_order(value):
    """Sort key matching jq ordering for the values met here: null before strings."""
    return (value is not None, value if value is not None else "")


def has_flag(leg, flag):
    return flag in (leg.get("flags") or [])


def market_of(leg, series):
    """Market from the leg row, else from the series name."""
    if leg.get("market") is not None:
        return leg["market"]
    if "AST" in series:
        return "assists"
    if "PTS" in series:
        return "points"
    if "GOAL" in series:
        return "goals"
    if "SOG" in series or "SHOT" in series:
        return "shots_on_goal"
    return None


def build_leg_index(rows):
    """Key '<ticker>:<side lower-case>'; a later row replaces an earlier one."""
    index = {}
    for row in rows:
        if isinstance(row, dict) and row.get("schema") == LEG_IN_SCHEMA:
            index[(row.get("ticker") or "") + ":" + (row.get("side") or "").lower()] = row
    return index


def parse_leg_id(raw):
    """Return (leg id, ticker, side, series). Never raises on a malformed id."""
    text = _jq_text(raw)
    # jq split on an empty string gives an empty list; str.split gives [""].
    parts = text.split(":") if text != "" else []
    ticker = parts[0] if len(parts) > 0 else ""
    side = (parts[1] if len(parts) > 1 else "").lower()
    series = ticker.split("-")[0] if ticker != "" else ""
    return ticker + ":" + side, ticker, side, series


def leg_rule_row(ticket, raw, leg_index):
    leg_id, ticker, side, series = parse_leg_id(raw)
    prot = "PROT" in series  # series prefix only; a player code such as APROTAS21 is not a series
    player_prop = series.startswith("KXNHL") and PLAYER_PROP_RE.search(series) is not None
    leg = leg_index.get(leg_id)
    base = {
        "schema": LEG_SCHEMA,
        "ticket_id": ticket.get("ticket_id"),
        "kind": ticket.get("kind"),
        "leg": leg_id,
        "ticker": ticker,
        "side": side,
        "series": series,
        "is_prot_series": prot,
    }
    tail = {"action": "LOG_ONLY", "applied": False, "p_adjustment": 0, "stake_usd_change": 0}
    if leg is None or leg.get("join") != "OK":
        rules = []
        if side == "yes" and not prot and (leg is not None or player_prop):
            rules.append({"code": "YES_PLAYER_PROP_NOT_PROT", "level": "BLOCK_STANDING"})
        row = dict(base)
        row.update({
            "join": "NOT_IN_LEG_FILE" if leg is None else leg.get("join"),
            "pp1_call": "UNKNOWN",
            "confirmed": False,
            "touched": False,
            "exposure_group": None,
            "linked_stat": False,
            "player_key": None,
            "market": None,
            "rules": rules,
        })
        row.update(tail)
        return row

    call = CALLS.get(leg.get("proj_change"), "UNKNOWN")
    confirmed = (
        leg.get("unit_source") == "dfo_projected"
        and not has_flag(leg, "PP1_PROJECTION_PAGE_OLD")
        and not has_flag(leg, "PP1_DFO_INJURY_TAG")
    )
    fresh = not has_flag(leg, "PP1_STALE_REALIZED_UNIT")
    touched = leg.get("proj_pp1") is True or leg.get("in_last_unit") is True
    market = market_of(leg, series)
    linked = market in ("points", "assists")
    rules = []
    if side == "yes" and not prot:
        rules.append({"code": "YES_PLAYER_PROP_NOT_PROT", "level": "BLOCK_STANDING"})
    if side == "yes" and linked and not (call == "ON" and confirmed):
        rules.append({"code": "FLOOR_NEEDS_CONFIRMED_INCUMBENT", "level": "SHADOW_VETO"})
    if side == "no" and call == "CHANGED_DOWN":
        rules.append({"code": "DROP_IS_NOT_A_SAFER_CEILING", "level": "ADVISORY"})
    if side == "no" and call == "CHANGED_UP":
        rules.append({"code": "ROLE_RISING_CEILING", "level": "ADVISORY"})
    if touched and not confirmed:
        rules.append({"code": "PP1_UNCONFIRMED", "level": "ADVISORY"})
    if touched and not fresh:
        rules.append({"code": "REALIZED_UNIT_STALE", "level": "ADVISORY"})
    group = None
    if touched:
        group = "nhl:pp1:" + _jq_text(leg.get("slate_date")) + ":" + _jq_text(leg.get("team"))
    row = dict(base)
    row.update({
        "join": "OK",
        "slate_date": leg.get("slate_date"),
        "team": leg.get("team"),
        "player": leg.get("player"),
        "player_key": leg.get("player_key"),
        "market": market,
        "threshold": leg.get("threshold"),
        "ask": leg.get("ask"),
        "bid": leg.get("bid"),
        "mid": leg.get("mid"),
        "pp1_call": call,
        "proj_change": leg.get("proj_change"),
        "confirmed": confirmed,
        "realized_fresh": fresh,
        "touched": touched,
        "exposure_group": group,
        "linked_stat": linked,
        "rules": rules,
    })
    row.update(tail)
    return row


def _group_stable(rows, keyfn):
    """jq group_by: groups in ascending key order, input order kept inside a group."""
    groups = {}
    for row in rows:
        groups.setdefault(keyfn(row), []).append(row)
    return [groups[key] for key in sorted(groups, key=_jq_order)]


def ticket_rule_row(ticket, leg_rows):
    ids = ticket.get("legs") or []
    all_ids = [row["leg"] for row in leg_rows]
    unique_ids = sorted(set(all_ids))
    dups = len(all_ids) - len(unique_ids)
    first = {}
    for row in leg_rows:
        first.setdefault(row["leg"], row)
    uniq_rows = [first[leg_id] for leg_id in unique_ids]
    unit_rows = [
        row for row in uniq_rows
        if row["join"] == "OK" and row["exposure_group"] is not None and row["linked_stat"]
    ]
    by_group = _group_stable(unit_rows, lambda row: row["exposure_group"])
    groups = [
        {
            "exposure_group": rows[0]["exposure_group"],
            "players": sorted({row["player_key"] for row in rows}, key=_jq_order),
            "linked_legs": len(rows),
            "yes": sum(1 for row in rows if row["side"] == "yes"),
            "no": sum(1 for row in rows if row["side"] == "no"),
        }
        for rows in by_group
    ]
    leg_pairs = []
    player_pairs = []
    for rows in by_group:
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                if rows[i]["player_key"] != rows[j]["player_key"]:
                    leg_pairs.append(rows[i]["side"] == rows[j]["side"])
        players = [
            sorted({row["side"] for row in prow})
            for prow in _group_stable(rows, lambda row: row["player_key"])
        ]
        for i in range(len(players)):
            for j in range(i + 1, len(players)):
                player_pairs.append({
                    "same": any(a == b for a in players[i] for b in players[j]),
                    "opp": any(a != b for a in players[i] for b in players[j]),
                })
    linked_ok = [row for row in uniq_rows if row["join"] == "OK" and row["linked_stat"]]
    stacks = sum(
        1 for rows in _group_stable(
            linked_ok, lambda row: (row["player_key"] or "") + "|" + (row["market"] or ""))
        if len(rows) > 1
    )
    counts = Counter(rule["code"] for row in uniq_rows for rule in row["rules"])
    same_side = sum(1 for pair in leg_pairs if pair)
    opp_side = sum(1 for pair in leg_pairs if not pair)
    max_players = max([len(group["players"]) for group in groups] or [0])
    is_dabble = ticket.get("kind") == "dabble16"
    rules = []
    if any(rule["code"] == "YES_PLAYER_PROP_NOT_PROT" for row in leg_rows for rule in row["rules"]):
        rules.append({"code": "YES_PLAYER_PROP_NOT_PROT", "level": "BLOCK_STANDING"})
    if is_dabble and (len(ids) != 16 or dups > 0):
        rules.append({"code": "DABBLE_NOT_16", "level": "BLOCK_STANDING"})
    if opp_side > 0:
        rules.append({"code": "OPPOSITE_SIDE_UNIT_PAIR", "level": "SHADOW_VETO"})
    if max_players > 2:
        rules.append({"code": "UNIT_CAP_EXCEEDED", "level": "SHADOW_VETO"})
    if stacks > 0:
        rules.append({"code": "SAME_PLAYER_RUNG_STACK", "level": "ADVISORY"})
    if dups > 0:
        rules.append({"code": "DUPLICATE_LEG", "level": "ADVISORY"})
    return {
        "schema": TICKET_SCHEMA,
        "ticket_id": ticket.get("ticket_id"),
        "kind": ticket.get("kind"),
        "stake_usd": ticket.get("stake_usd"),
        "n_legs": len(ids),
        "n_unique_legs": len(unique_ids),
        "duplicate_legs": dups,
        "n_nhl_player_legs": sum(1 for row in leg_rows if row["join"] == "OK"),
        "n_not_joined": sum(1 for row in leg_rows if row["join"] != "OK"),
        "groups": groups,
        "same_side_unit_pairs": same_side,
        "opposite_side_unit_pairs": opp_side,
        "same_side_unit_player_pairs": sum(1 for pair in player_pairs if pair["same"]),
        "opposite_side_unit_player_pairs": sum(1 for pair in player_pairs if pair["opp"]),
        "max_players_in_unit": max_players,
        "same_player_rung_stacks": stacks,
        "effective_exposures": len(unique_ids) - (len(unit_rows) - len(groups)),
        "leg_rule_counts": dict(sorted(counts.items())),
        "protected_picks_required": True,
        "dabble_16_ok": (len(ids) == 16 and dups == 0) if is_dabble else None,
        "rules": rules,
        "replacement_rule": REPLACEMENT_RULE,
        "action": "LOG_ONLY",
        "applied": False,
        "stake_usd_change": 0,
    }


def stage_r(rows):
    """rows: leg rows and ticket rows mixed, in file order. Returns output rows."""
    leg_index = build_leg_index(rows)
    out = []
    for ticket in rows:
        if not (isinstance(ticket, dict) and "ticket_id" in ticket):
            continue
        leg_rows = [leg_rule_row(ticket, raw, leg_index) for raw in (ticket.get("legs") or [])]
        out.extend(leg_rows)
        out.append(ticket_rule_row(ticket, leg_rows))
    return out


def validate_leg_row(row):
    problems = []
    if row.get("schema") != LEG_SCHEMA:
        problems.append("schema")
    for name in ("confirmed", "touched", "linked_stat", "is_prot_series", "applied"):
        if not isinstance(row.get(name), bool):
            problems.append(name + " is not a boolean")
    if row.get("pp1_call") not in ("ON", "OFF", "CHANGED_UP", "CHANGED_DOWN", "UNKNOWN"):
        problems.append("pp1_call")
    if row.get("applied") is not False or row.get("action") != "LOG_ONLY":
        problems.append("shadow fields changed")
    if row.get("p_adjustment") != 0 or row.get("stake_usd_change") != 0:
        problems.append("non-zero adjustment")
    if row.get("exposure_group") is not None and not row.get("touched"):
        problems.append("group without a unit link")
    for rule in row.get("rules") or []:
        if rule.get("level") not in LEVELS:
            problems.append("rule level " + str(rule.get("level")))
    return problems


def validate_ticket_row(row):
    problems = []
    if row.get("schema") != TICKET_SCHEMA:
        problems.append("schema")
    if row.get("applied") is not False or row.get("action") != "LOG_ONLY":
        problems.append("shadow fields changed")
    if row.get("stake_usd_change") != 0:
        problems.append("non-zero stake change")
    if row.get("protected_picks_required") is not True:
        problems.append("protected_picks_required")
    if row.get("kind") == "dabble16" and not isinstance(row.get("dabble_16_ok"), bool):
        problems.append("dabble_16_ok")
    if row.get("n_unique_legs", 0) + row.get("duplicate_legs", 0) != row.get("n_legs"):
        problems.append("leg counts do not add up")
    for rule in row.get("rules") or []:
        if rule.get("level") not in LEVELS:
            problems.append("rule level " + str(rule.get("level")))
    return problems


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def compare_rows(got, want):
    """Return None when equal, else a short description of the first difference."""
    if len(got) != len(want):
        return "row count %d != %d" % (len(got), len(want))
    for i, (g, w) in enumerate(zip(got, want)):
        if g != w:
            keys = sorted(k for k in set(g) | set(w) if g.get(k) != w.get(k))
            return "row %d differs in %s" % (i, ", ".join(keys))
    return None


def selftest(directory):
    rows = (
        read_jsonl(directory + "/fx_legs.jsonl")
        + read_jsonl(directory + "/fx_tickets.jsonl")
        + read_jsonl(directory + "/fx_tickets_edge_null.jsonl")
    )
    diff = compare_rows(stage_r(rows), read_jsonl(directory + "/out_stage_r.jsonl"))
    print("selftest ok" if diff is None else "selftest FAILED: " + diff)
    return 0 if diff is None else 1


def main(argv):
    if len(argv) == 3 and argv[1] == "--selftest":
        return selftest(argv[2])
    if len(argv) < 3:
        sys.stderr.write(__doc__)
        return 2
    rows = []
    for path in argv[1:]:
        rows.extend(read_jsonl(path))
    for row in stage_r(rows):
        sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
