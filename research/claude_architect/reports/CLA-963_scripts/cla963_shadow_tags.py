#!/usr/bin/env python3
"""CLA-963 shadow tagger (UNEXECUTED prototype).

Research only. Reads JSONL files given on the command line and writes JSONL under --out.
It opens no database, places no order, sends no RFQ and imports no production module.
python3 is refused in the Claude Architect runner, so this file was desk-written against
the jq programs in README.md and has never been run. Run --selftest first.

Outputs
  nhl_no2_pts_position_shadow.jsonl   S963-1: NHL NO 2+ points legs tagged by position, with the
                                      as-of shot-rate twin of prior-season ixG/60 logged beside it
  handle_content_shadow.jsonl         S963-2: NBA legs with as-of streak fields and the streak read
                                      as a probability

Neither output may change a ticket, a gate, a stake or a leg probability.
"""
import argparse
import json
import os
import sys

K_POS = {"D": 0.06425, "F": 0.13517}   # prior-season ixG/60 per current SOG/60, fitted on 127 players
IXG_CUT = 0.591                        # CLA-197 frozen cut
MIN_GP = 8
MIN_ASK = 0.90
MAX_WIDTH = 0.05
SEAL = "2026-12-27"                    # results on or after this date stay null until Blaine opens them


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def twin_ixg60(prior_games, pos):
    """prior_games: rows dated strictly before the leg date, each with toi (seconds) and sog."""
    toi = sum(g["toi"] for g in prior_games)
    if len(prior_games) < MIN_GP or toi <= 0 or pos not in K_POS:
        return None
    return K_POS[pos] * 3600.0 * sum(g["sog"] for g in prior_games) / toi


def tag_nhl_leg(leg, pos, prior_games, mp_ixg60=None):
    """leg: dict with leg, series, side, thr, ask, bid, slate_date. Returns None when out of universe."""
    if leg.get("series") != "KXNHLPTS" or leg.get("side") != "no" or leg.get("thr") != 2:
        return None
    if leg["ask"] < MIN_ASK or leg["ask"] - leg["bid"] >= MAX_WIDTH:
        return None
    tw = twin_ixg60(prior_games, pos)
    return {
        "slate_date": leg["slate_date"],
        "leg": leg["leg"],
        "pos": pos,
        "ask": leg["ask"],
        "bid": leg["bid"],
        "mid": round((leg["ask"] + leg["bid"]) / 2.0, 4),
        "tag_defence": None if pos is None else pos == "D",
        "twin_ixg60": None if tw is None else round(tw, 4),
        "twin_low": None if tw is None else tw < IXG_CUT,
        "prior_gp": len(prior_games),
        "mp_ixg60_prior": mp_ixg60,
        "mp_low": None if mp_ixg60 is None else mp_ixg60 < IXG_CUT,
        "result": None,
    }


def streak_fields(leg, prior_stats):
    """prior_stats: the leg's stat in the player's prior games this season, most recent first."""
    if leg["side"] == "yes":
        hits = [v >= leg["thr"] for v in prior_stats]
    else:
        hits = [v < leg["thr"] for v in prior_stats]
    streak = next((i for i, h in enumerate(hits) if not h), len(hits))
    l10 = sum(hits[:10]) if len(hits) >= 10 else None
    claim = None if l10 is None else (l10 + 1) / 12.0
    mid = leg.get("mid")
    weak = None
    if l10 is not None and mid is not None and 0.90 <= mid < 0.98 and leg.get("width", 1.0) <= 0.05:
        weak = l10 <= 8
    return {
        "slate_date": leg["slate_date"],
        "leg": leg["leg"],
        "side": leg["side"],
        "thr": leg["thr"],
        "mid": mid,
        "prior_gp": len(hits),
        "streak": streak,
        "l10": l10,
        "claim_p": None if claim is None else round(claim, 4),
        "claim_minus_mid": None if claim is None or mid is None else round(claim - mid, 4),
        "weak_l10": weak,
        "prot": "PROT-" in leg["leg"],
        "result": None,
    }


def brier(rows, key):
    xs = [(r["y"] - r[key]) ** 2 for r in rows if r.get("y") is not None and r.get(key) is not None]
    return None if not xs else sum(xs) / len(xs)


def build_nhl(legs, box_rows):
    by_player = {}
    pos_of = {}
    for g in box_rows:
        by_player.setdefault(g["id"], []).append(g)
        pos_of[g["id"]] = g["pos"]
    out = []
    for leg in legs:
        pid = leg.get("player_id")
        prior = [g for g in by_player.get(pid, []) if g["d"] < leg["slate_date"]]
        row = tag_nhl_leg(leg, pos_of.get(pid), prior, leg.get("mp_ixg60_prior"))
        if row is not None:
            out.append(row)
    return out


def build_nba(legs, game_rows, stat_key):
    by_player = {}
    for g in game_rows:
        by_player.setdefault(g["id"], []).append(g)
    out = []
    for leg in legs:
        prior = [g for g in by_player.get(leg["player_id"], []) if g["d"] < leg["slate_date"]]
        prior.sort(key=lambda g: g["d"], reverse=True)
        out.append(streak_fields(leg, [g[stat_key[leg["stat"]]] for g in prior]))
    return out


def write_jsonl(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    os.replace(tmp, path)


def selftest():
    games = [{"toi": 1200, "sog": 2}] * 8                       # 2 shots per 20 min = 6 SOG/60
    assert abs(twin_ixg60(games, "D") - 0.06425 * 6.0) < 1e-9   # 0.3855 for a defenceman
    assert abs(twin_ixg60(games, "F") - 0.13517 * 6.0) < 1e-9   # 0.8110 for a forward
    assert twin_ixg60(games[:7], "D") is None                   # under 8 games
    leg = {"series": "KXNHLPTS", "side": "no", "thr": 2, "ask": 0.93, "bid": 0.91,
           "slate_date": "2026-12-20", "leg": "KXNHLPTS-X-2:no"}
    low = [{"toi": 1200, "sog": 1}] * 8                         # 3 SOG/60 -> 0.1928 for D
    row = tag_nhl_leg(leg, "D", low)
    assert row["tag_defence"] is True and row["twin_low"] is True
    fwd = tag_nhl_leg(leg, "F", games)                          # forward at 6 SOG/60 is above the cut
    assert fwd["tag_defence"] is False and fwd["twin_low"] is False
    assert tag_nhl_leg(dict(leg, ask=0.89), "D", low) is None   # under the 90c floor
    assert tag_nhl_leg(dict(leg, bid=0.87), "D", low) is None   # 6c wide
    assert tag_nhl_leg(dict(leg, thr=3), "D", low) is None      # 2+ only
    nba = {"side": "no", "thr": 5, "mid": 0.93, "width": 0.02,
           "slate_date": "2026-12-20", "leg": "KXNBAREB-X-5:no"}
    s = streak_fields(nba, [3, 4, 2, 4, 1, 3, 6, 2, 2, 3, 4])
    assert s["streak"] == 6 and s["l10"] == 9 and s["weak_l10"] is False
    assert abs(s["claim_p"] - 10 / 12.0) < 1e-4
    s2 = streak_fields(nba, [6, 4, 2, 4, 1, 3, 6, 2, 2, 3])
    assert s2["streak"] == 0 and s2["l10"] == 8 and s2["weak_l10"] is True
    assert streak_fields(dict(nba, leg="KXNBAREBPROT-X-5:yes", side="yes"), [5] * 10)["prot"] is True
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--nhl-legs")
    ap.add_argument("--nhl-box")
    ap.add_argument("--nba-legs")
    ap.add_argument("--nba-games")
    ap.add_argument("--out", default="research/shadow")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if a.nhl_legs and a.nhl_box:
        rows = build_nhl(read_jsonl(a.nhl_legs), read_jsonl(a.nhl_box))
        write_jsonl(os.path.join(a.out, "nhl_no2_pts_position_shadow.jsonl"), rows)
    if a.nba_legs and a.nba_games:
        keys = {"points": "pts", "rebounds": "reb", "assists": "ast"}
        rows = build_nba(read_jsonl(a.nba_legs), read_jsonl(a.nba_games), keys)
        write_jsonl(os.path.join(a.out, "handle_content_shadow.jsonl"), rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
