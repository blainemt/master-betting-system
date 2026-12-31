#!/usr/bin/env python3
"""CLA-967 shadow layer: harvest coverage tags for candidate legs.

STATUS: UNEXECUTED PROTOTYPE. This runner refuses python3, so nothing in this
file has been run. The jq programs in README.md produced every number in the
report; the values asserted in _self_test() are the jq golden values.

Research only. Reads JSONL files passed on the command line. It never opens a
database, never calls the network, never places an order, and it sets
cov_shift = 0 and p_shadow = mid on every row: the coverage tier is a
composition label for audits, not a probability input.

Schema written: cla967.harvest_cov_leg.v1
"""
import json
import re
import sys

SCHEMA = "cla967.harvest_cov_leg.v1"
POSITION_CODES = ("PG", "SG", "SF", "PF")
NAME_SUFFIXES = ("III", "JR", "SR", "II", "IV")
NAME_PAIR = re.compile(r"\b([A-Z])[A-Za-z.'\-]* (?=([A-Z][A-Za-z'\-]+))")


def player_key(ticker, game_token):
    """First initial + surname, lower case, from a Kalshi player token.

    Returns None for a game-level leg or when no team prefix matches.
    """
    parts = ticker.split(":")[0].split("-")
    if len(parts) < 3:
        return None
    tok = parts[2]
    rem = game_token[7:]
    cands = [rem[:3], rem[-3:], rem[:2], rem[-2:]]
    cands = [c for c in cands if c and tok.startswith(c)]
    if not cands:
        return None
    pre = max(cands, key=len)
    name = tok[len(pre):]
    # Lint 6.3: tokens with no jersey number can end in a position code.
    if not any(ch.isdigit() for ch in name) and name[-2:] in POSITION_CODES:
        name = name[:-2]
    name = "".join(ch for ch in name if not ch.isdigit())
    for suf in NAME_SUFFIXES:
        if name.endswith(suf):
            name = name[: len(name) - len(suf)]
            break
    return name.lower() or None


def thread_keys(text):
    """Keys for every Capitalised Capitalised pair in original-case text."""
    out = set()
    for m in NAME_PAIR.finditer(text or ""):
        last = re.sub(r"[^a-z]", "", m.group(2).lower())
        if last:
            out.add(m.group(1).lower() + last)
    return out


def thread_text(post):
    comments = post.get("top_comments") or []
    bodies = [c.get("body", "") for c in comments if isinstance(c, dict)]
    return " . ".join([post.get("title") or "", post.get("selftext") or ""] + bodies)


def build_mention_index(posts, wanted_keys):
    """Map key -> sorted list of thread dates (dated threads only)."""
    index = {}
    for post in posts:
        date = post.get("created_date") or ""
        if not date:
            continue
        for key in thread_keys(thread_text(post)) & wanted_keys:
            index.setdefault(key, []).append(date)
    for key in index:
        index[key].sort()
    return index


def mention_count_asof(index, key, slate_date):
    """Dated threads strictly before the slate that name the player."""
    return sum(1 for d in index.get(key, ()) if d < slate_date)


def tier(count):
    if count is None:
        return None
    if count == 0:
        return "ZERO"
    if count < 3:
        return "LO"
    if count < 8:
        return "MID"
    return "HI"


def shadow_row(leg, index, harvest_freeze):
    """One schema row for a leg dict with l, s, d, g, cls, side, mk, tip, a, b, m, w."""
    is_prop = str(leg.get("mk", "")).startswith("player")
    key = player_key(leg["l"], leg["g"]) if is_prop else None
    count = mention_count_asof(index, key, min(leg["d"], harvest_freeze_next(harvest_freeze))) if key else None
    return {
        "schema": SCHEMA,
        "leg": leg["l"],
        "sport": leg.get("s"),
        "slate": leg.get("d"),
        "game": leg.get("g"),
        "cls": leg.get("cls"),
        "side": leg.get("side"),
        "family": leg.get("mk"),
        "decision_ts_epoch": (leg["tip"] - 1800) if leg.get("tip") else None,
        "ask": leg.get("a"),
        "bid": leg.get("b"),
        "mid": leg.get("m"),
        "width_c": leg.get("w"),
        "player_key": key,
        "mention_count_asof": count,
        "mention_tier": tier(count),
        "harvest_freeze": harvest_freeze,
        "cov_shift": 0.0,
        "p_shadow": leg.get("m"),
        "outcome": None,
    }


def harvest_freeze_next(harvest_freeze):
    """Exclusive upper bound for thread dates: the day after the freeze date.

    ISO dates compare as strings, so appending a high character gives a bound
    that admits the freeze date itself and nothing later.
    """
    return harvest_freeze + "~"


def digit_free_tokens(legs):
    """Lint report: player tokens with no digit (position-code candidates)."""
    out = set()
    for leg in legs:
        parts = leg["l"].split(":")[0].split("-")
        if len(parts) >= 3 and str(leg.get("mk", "")).startswith("player"):
            if not any(ch.isdigit() for ch in parts[2]):
                out.add(parts[2])
    return sorted(out)


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def _self_test():
    assert player_key("KXNBAAST-26DEC03UTAPOR-UTAKGEORGE3-8:no", "26DEC03UTAPOR") == "kgeorge"
    assert player_key("KXNBAPTS-26DEC20LACDEN-LACBINGRAMSF-15:yes", "26DEC20LACDEN") == "bingram"
    assert player_key("KXNHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-1:yes", "26DEC03WSHEDM") == "cmcdavid"
    assert player_key("KXNCAAMBTOTAL-26DEC03CPCSN-195:no", "26DEC03CPCSN") is None
    assert "scurry" in thread_keys("Why Stephen Curry breaks the model")
    assert "sgilgeousalexander" in thread_keys("Usage of Shai Gilgeous-Alexander this year")
    assert "dfox" in thread_keys("De'Aaron Fox on-off splits")
    assert tier(0) == "ZERO" and tier(2) == "LO" and tier(7) == "MID" and tier(8) == "HI"
    idx = {"kgeorge": ["2026-11-01", "2026-12-10"]}
    assert mention_count_asof(idx, "kgeorge", "2026-12-10") == 1
    assert mention_count_asof(idx, "kgeorge", "2026-12-11") == 2
    assert mention_count_asof(idx, "nobody", "2026-12-11") == 0
    row = shadow_row(
        {"l": "KXNBAAST-26DEC27UTAPOR-UTAKGEORGE3-8:no", "s": "nba", "d": "2026-12-27",
         "g": "26DEC27UTAPOR", "cls": "no_ceiling", "side": "no", "mk": "player_assists",
         "tip": 1798400000, "a": 0.94, "b": 0.92, "m": 0.93, "w": 2},
        idx, "2026-12-26")
    assert row["mention_count_asof"] == 2 and row["mention_tier"] == "LO"
    assert row["cov_shift"] == 0.0 and row["p_shadow"] == 0.93 and row["outcome"] is None
    return "ok"


def main(argv):
    if len(argv) == 2 and argv[1] == "--self-test":
        print(_self_test())
        return 0
    if len(argv) != 4:
        print("usage: cla967_harvest_cov_shadow.py POSTS.jsonl LEGS.jsonl HARVEST_FREEZE_DATE", file=sys.stderr)
        return 2
    posts_path, legs_path, freeze = argv[1], argv[2], argv[3]
    legs = list(read_jsonl(legs_path))
    wanted = set()
    for leg in legs:
        if str(leg.get("mk", "")).startswith("player"):
            key = player_key(leg["l"], leg["g"])
            if key:
                wanted.add(key)
    posts = (p for p in read_jsonl(posts_path) if (p.get("created_date") or "") <= freeze)
    index = build_mention_index(posts, wanted)
    lint = digit_free_tokens(legs)
    if lint:
        print("digit-free player tokens: " + ", ".join(lint), file=sys.stderr)
    for leg in legs:
        print(json.dumps(shadow_row(leg, index, freeze), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
