#!/usr/bin/env python3
"""CLA-197 shadow prototype. NOT EXECUTED in the research runner (python is refused there).

Reads CSV / JSON / JSONL files only. Writes only under --out. No network, no database,
no orders, no production imports. The executed reference is the jq in README.md.

Two shadow outputs:
  1. nhl_no_pts_low_ixg_shadow.jsonl  - ranking note for NHL NO points ceilings at 90c+
  2. handle_claims_shadow.jsonl       - gradable pre-game probability claims from X posts
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

IXG60_CUT = 0.591      # prior-season individual xG per 60, all situations; fixed on Dec 3-6, 2026
MIN_GP = 20
MIN_ASK = 0.90
MAX_WIDTH = 0.05
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
MIN_CLAIMS_FOR_TRIAGE = 10

SIM_RE = re.compile(r"(?P<p>\d{1,2}(?:\.\d+)?)\s?% of (?:our |the |them)?(?:sims)?", re.I)
MKT_RE = re.compile(r"market has (?:it|him|her|them) at (?P<p>\d{1,2}(?:\.\d+)?)\s?%", re.I)
LINE_RE = re.compile(r"(?P<side>over|under)\s+(?P<line>\d+(?:\.\d+)?)\s+(?P<stat>[a-z ]+?)\s+in\b", re.I)


def norm_name(name):
    """Letters-only lowercase key; drops a parenthesised position such as '(D)'."""
    return re.sub(r"[^a-z]", "", re.sub(r"\(.*?\)", "", name.lower()))


def load_moneypuck_ixg60(path, min_gp=MIN_GP):
    """Prior-season file only. Returns {name_key: ixg60}; duplicate names are removed."""
    out, dup = {}, set()
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            if row["situation"] != "all":
                continue
            gp = float(row["games_played"])
            toi = float(row["icetime"])
            if gp < min_gp or toi <= 0:
                continue
            key = norm_name(row["name"])
            if key in out:
                dup.add(key)
            out[key] = float(row["I_F_xGoals"]) / toi * 3600.0
    for key in dup:
        out.pop(key, None)
    return out


def flag_leg(leg, ixg_prior):
    """leg: tracker row with market, side, player, ask, bid, leg, logged_at, tip.
    Returns a shadow row, or None when the leg is outside the universe."""
    if leg.get("market") != "player_points" or leg.get("side") != "no":
        return None
    ask, bid = leg.get("ask"), leg.get("bid")
    if ask is None or bid is None or ask < MIN_ASK or (ask - bid) >= MAX_WIDTH:
        return None
    if leg.get("logged_at") and leg.get("tip") and not leg["logged_at"] < leg["tip"]:
        return None  # quote taken at or after game start
    val = ixg_prior.get(norm_name(leg.get("player", "")))
    return {
        "slate_date": (leg.get("tip") or "")[:10],
        "leg": leg.get("leg"),
        "player": leg.get("player"),
        "team": leg.get("team"),
        "threshold": leg.get("threshold"),
        "logged_at": leg.get("logged_at"),
        "tip": leg.get("tip"),
        "ask": ask,
        "bid": bid,
        "mid": round((ask + bid) / 2.0, 4),
        "ixg60_prior": None if val is None else round(val, 4),
        "flag": None if val is None else bool(val < IXG60_CUT),
        "cut": IXG60_CUT,
        "result": None,
        "on_ticket": False,
    }


def last_pregame_rows(rows):
    """Keep the latest row per leg logged strictly before game start."""
    best = {}
    for row in rows:
        if not (row.get("logged_at") and row.get("tip") and row["logged_at"] < row["tip"]):
            continue
        cur = best.get(row["leg"])
        if cur is None or row["logged_at"] > cur["logged_at"]:
            best[row["leg"]] = row
    return list(best.values())


def extract_claims(text):
    """Very small extractor for 'X% of our sims ... market has it at Y%'. Returns a list of dicts.
    Anything it cannot parse is left for a human; it never invents a line or a player."""
    claims = []
    for sent in re.split(r"(?<=[.!?])\s+", text or ""):
        sim = SIM_RE.search(sent)
        if not sim or "sims" not in sent.lower():
            continue
        mkt = MKT_RE.search(text)
        line = LINE_RE.search(sent)
        claims.append({
            "claim_p": float(sim.group("p")) / 100.0,
            "market_p_post": float(mkt.group("p")) / 100.0 if mkt else None,
            "side": line.group("side").upper() if line else None,
            "line": float(line.group("line")) if line else None,
            "stat": line.group("stat").strip() if line else None,
            "raw": sent.strip(),
        })
    return claims


def claim_passes_gate(claim, n_prior_claims_by_handle):
    """Claims gate from the report, section 9.2."""
    return (
        claim.get("sport") in CORE_SPORTS
        and claim.get("claim_p") is not None
        and claim.get("pre_game") is True
        and n_prior_claims_by_handle >= MIN_CLAIMS_FOR_TRIAGE
    )


def selftest():
    ixg = {"lowshot": 0.40, "sniper": 1.10}
    base = {"market": "player_points", "side": "no", "ask": 0.93, "bid": 0.91, "leg": "X:no",
            "logged_at": "2026-12-26T10:00:00-08:00", "tip": "2026-12-26T16:00:00-08:00", "threshold": 2}
    assert flag_leg(dict(base, player="Low Shot"), ixg)["flag"] is True
    assert flag_leg(dict(base, player="Sniper"), ixg)["flag"] is False
    assert flag_leg(dict(base, player="Nobody"), ixg)["flag"] is None
    assert flag_leg(dict(base, player="Low Shot", side="yes"), ixg) is None
    assert flag_leg(dict(base, player="Low Shot", ask=0.89), ixg) is None
    assert flag_leg(dict(base, player="Low Shot", bid=0.86), ixg) is None
    assert flag_leg(dict(base, player="Low Shot", logged_at="2026-12-26T17:00:00-08:00"), ixg) is None
    assert norm_name("Elias Pettersson (D)") == "eliaspettersson"
    rows = last_pregame_rows([
        dict(base, logged_at="2026-12-26T09:00:00-08:00"),
        dict(base, logged_at="2026-12-26T15:00:00-08:00"),
        dict(base, logged_at="2026-12-26T18:00:00-08:00"),
    ])
    assert len(rows) == 1 and rows[0]["logged_at"].startswith("2026-12-26T15")
    got = extract_claims("Emanuel Wilson goes over 48.5 rushing yards in 71% of our sims. The market has it at 50%.")
    assert got and abs(got[0]["claim_p"] - 0.71) < 1e-9 and got[0]["line"] == 48.5 and got[0]["side"] == "OVER"
    assert extract_claims("NHL standings") == []
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--moneypuck-prior", help="finished prior-season moneypuck_skaters_YYYY.csv")
    ap.add_argument("--tracker-rows", help="JSONL of tracker rows for one slate (already filtered to NHL points)")
    ap.add_argument("--out", help="output directory for shadow JSONL")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0
    if not (args.moneypuck_prior and args.tracker_rows and args.out):
        ap.error("need --moneypuck-prior, --tracker-rows and --out (or --selftest)")
    ixg = load_moneypuck_ixg60(args.moneypuck_prior)
    with open(args.tracker_rows) as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(out_dir / "nhl_no_pts_low_ixg_shadow.jsonl", "a") as fh:
        for row in last_pregame_rows(rows):
            shadow = flag_leg(row, ixg)
            if shadow is not None:
                shadow["source_file"] = Path(args.moneypuck_prior).name
                fh.write(json.dumps(shadow) + "\n")
                n += 1
    print(f"wrote {n} shadow rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
