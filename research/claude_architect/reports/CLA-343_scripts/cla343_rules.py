#!/usr/bin/python3
"""CLA-343 rule stage (leg tagger, ticket lint, exposure ledger): plain-Python port.

NEVER EXECUTED HERE. python3 is refused in the runner that produced this file,
so this port is unrun and untested. The reference implementation is
stage_rules343.jq; the reference output is tests/expected_fixture.jsonl.

Usage:
    python3 cla343_rules.py <tickets.jsonl> <slate_date>   > shadow.jsonl

Input rows are in the tickets343.jsonl shape:
    {tag, d, stake, n, placed, live, pp, tgt, legs: [{t, side, sa, sb, title, ...}]}
Only pre-bet fields are read. Research only: no orders, no network, no database.
"""
import json
import math
import sys

SH = {
    "SPR2": 0.2521, "SPR3": 0.3786, "SPR4": 0.2596, "SPR5": 0.0789,
    "TT3": 0.0401, "TT4": 0.1332, "TT5": 0.2609, "TT6": 0.2583,
    "TOT6": 0.1226, "TOT7": 0.1361, "TOT8": 0.1728, "TOT9": 0.1518,
    "TOT10": 0.1875, "TOT11": 0.1429,
}
KIND = {
    "KXNHLSPREAD": "SPR",
    "KXNHLTEAMTOTAL": "TT",
    "KXNHLTOTAL": "TOT",
    "KXNHLGAME": "GAME",
}
EN_CLASS = {
    "SPR": "EN_MARGIN",
    "TT": "EN_TEAMTOTAL",
    "TOT": "EN_TOTAL",
    "GAME": "EN_NEUTRAL",
    "SKATER": "SKATER",
}
VETO_FLAGS = ("W2_NO_ANCHOR", "YES_SPREAD", "WIDE_QUOTE")
RANK = {"PASS": 0, "WARN": 1, "VETO": 2}
NAME = {0: "PASS", 1: "WARN", 2: "VETO"}
DIGITS = "0123456789"


def r4(x):
    """Round to 4 places, halves away from zero (jq round), not banker's."""
    y = x * 10000.0
    if y >= 0:
        return math.floor(y + 0.5) / 10000.0
    return -math.floor(-y + 0.5) / 10000.0


def worst(verdicts):
    m = 0
    for v in verdicts:
        m = max(m, RANK.get(v, 0))
    return NAME[m]


def leg_row(tk, leg, slate):
    t = leg["t"]
    p = t.split("-")
    ser = p[0]
    gk = p[1] if len(p) > 1 else None
    sfx = p[-1]
    kind = KIND.get(ser, "SKATER")
    num = "".join(c for c in sfx if c in DIGITS)
    rung = int(num) if (num and kind != "GAME") else None
    if kind in ("SPR", "TT"):
        tm = "".join(c for c in sfx if c not in DIGITS)
    elif kind == "GAME":
        tm = sfx
    else:
        tm = None
    ts = (gk or "")[7:]
    if tm is None:
        oth = None
    elif ts.startswith(tm):
        oth = ts[len(tm):]
    elif ts.endswith(tm):
        oth = ts[: len(ts) - len(tm)]
    else:
        oth = None
    side = leg.get("side")
    rung_txt = "null" if rung is None else str(rung)
    if kind in ("GAME", "SKATER"):
        cls = kind + "_" + side
    else:
        cls = kind + rung_txt + "_" + side
    if kind == "SPR":
        share = 0 if (rung is not None and rung >= 6) else SH.get("SPR" + rung_txt)
    elif kind in ("TT", "TOT"):
        share = SH.get(kind + rung_txt)
    elif kind == "GAME":
        share = 0
    else:
        share = None
    if kind == "SPR":
        ben = oth if side == "no" else tm
    elif kind in ("TT", "GAME"):
        ben = tm if side == "yes" else oth
    else:
        ben = None
    sa = leg.get("sa")
    sb = leg.get("sb")
    if sa is None or sb is None:
        mid = None
        width = None
    else:
        mid = r4((sa + sb) / 2.0)
        width = r4(sa - sb)
    flags = []
    if cls == "SPR2_no":
        flags.append("W2_NO_ANCHOR")
    if kind == "SPR" and side == "yes":
        flags.append("YES_SPREAD")
    if width is not None and width > 0.0501:
        flags.append("WIDE_QUOTE")
    if sb is None:
        flags.append("NO_BID")
    if cls == "SPR3_no":
        flags.append("EN_RUNG_W3")
    if kind in ("SPR", "TT") and mid is not None and mid < 0.8999:
        flags.append("MID_UNDER_90")
    if any(f in VETO_FLAGS for f in flags):
        verdict = "VETO"
    elif flags:
        verdict = "WARN"
    else:
        verdict = "PASS"
    return {
        "schema": "cla343.leg.v1",
        "slate_date": slate,
        "ticket_tag": tk.get("tag"),
        "stake": tk.get("stake"),
        "ticker": t,
        "side": side,
        "series": ser,
        "game_key": gk,
        "team": tm,
        "rung": rung,
        "cls": cls,
        "en_class": EN_CLASS[kind],
        "en_made_share": share,
        "side_ask": sa,
        "side_bid": sb,
        "mid": mid,
        "quote_width": width,
        "beneficiary": ben,
        "flags": flags,
        "verdict": verdict,
    }


def game_rows(legs):
    by_game = {}
    for row in legs:
        by_game.setdefault(row["game_key"], []).append(row)
    out = []
    for gk in sorted(by_game, key=lambda k: (k is not None, k or "")):
        grp = by_game[gk]
        counts = {}
        for row in grp:
            b = row["beneficiary"]
            if b is not None:
                counts[b] = counts.get(b, 0) + 1
        spread_no = set(
            row["beneficiary"]
            for row in grp
            if row["series"] == "KXNHLSPREAD"
            and row["side"] == "no"
            and row["beneficiary"] is not None
        )
        has_total_no = any(
            row["series"] == "KXNHLTOTAL" and row["side"] == "no" for row in grp
        )
        has_tt_yes = any(
            row["series"] == "KXNHLTEAMTOTAL" and row["side"] == "yes" for row in grp
        )
        out.append(
            {
                "game_key": gk,
                "legs": len(grp),
                "same_family": (max(counts.values()) if counts else 0) >= 2,
                "opposed_spread": len(spread_no) >= 2,
                "total_with_teamtotal_yes": has_total_no and has_tt_yes,
            }
        )
    return out


def ticket_row(tk, all_legs, slate):
    legs = [row for row in all_legs if row["ticket_tag"] == tk.get("tag")]
    games = game_rows(legs)
    flags = []
    if any(g["same_family"] for g in games):
        flags.append("SAME_FAMILY")
    if any(g["opposed_spread"] for g in games):
        flags.append("OPPOSED_SPREAD")
    if any(g["total_with_teamtotal_yes"] for g in games):
        flags.append("TOTAL_VS_TEAMTOTAL")
    if any(g["legs"] > 2 for g in games):
        flags.append("GAME_LEG_CAP")
    if "OPPOSED_SPREAD" in flags:
        own = "VETO"
    elif flags:
        own = "WARN"
    else:
        own = "PASS"
    return {
        "schema": "cla343.ticket.v1",
        "slate_date": slate,
        "ticket_tag": tk.get("tag"),
        "stake": tk.get("stake"),
        "target_multiple": tk.get("tgt"),
        "n_legs": tk.get("n"),
        "nhl_legs": len(legs),
        "en_margin_legs": sum(
            1 for row in legs if row["en_class"] in ("EN_MARGIN", "EN_TEAMTOTAL")
        ),
        "games": games,
        "flags": flags,
        "verdict": worst([own] + [row["verdict"] for row in legs]),
    }


def exposure_rows(all_legs, slate, kind, keyfn, slate_stake):
    groups = {}
    for row in all_legs:
        groups.setdefault(keyfn(row), []).append(row)
    out = []
    ss = r4(slate_stake)
    for key in sorted(groups, key=lambda k: (k is not None, k or "")):
        grp = groups[key]
        stake_by_tag = {}
        for row in grp:
            if row["ticket_tag"] not in stake_by_tag:
                stake_by_tag[row["ticket_tag"]] = row["stake"] or 0
        stake = r4(sum(stake_by_tag.values()))
        share = r4(stake / ss) if ss > 0 else None
        out.append(
            {
                "schema": "cla343.exposure.v1",
                "slate_date": slate,
                "kind": kind,
                "key": key,
                "tickets": len(stake_by_tag),
                "stake": stake,
                "slate_stake": ss,
                "share": share,
                "over_cap": (share is not None and share > 0.25)
                or len(stake_by_tag) > 10,
            }
        )
    return out


def norm(x):
    """Print whole floats as integers, as jq does (5.0 -> 5)."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items()}
    if isinstance(x, list):
        return [norm(v) for v in x]
    return x


def run(path, slate):
    tickets = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("d") == slate and row.get("placed") is True:
                tickets.append(row)
    slate_stake = sum((tk.get("stake") or 0) for tk in tickets)
    legs = []
    for tk in tickets:
        for leg in tk.get("legs") or []:
            legs.append(leg_row(tk, leg, slate))
    rows = list(legs)
    rows += [ticket_row(tk, legs, slate) for tk in tickets]
    rows += exposure_rows(
        legs, slate, "leg", lambda r: r["ticker"] + "|" + r["side"], slate_stake
    )
    rows += exposure_rows(legs, slate, "game", lambda r: r["game_key"], slate_stake)
    return rows


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: cla343_rules.py <tickets.jsonl> <slate_date>\n")
        return 2
    for row in run(argv[1], argv[2]):
        sys.stdout.write(json.dumps(norm(row), separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
