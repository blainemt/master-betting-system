#!/usr/bin/env python3
"""CLA-153 prototype: PP1 unit labels for the NHL shadow log.

UNEXECUTED. Python was refused in the session that wrote this file, so only the
jq programs in README.md produced the report numbers. Run `--selftest` first; its
golden values were worked out by hand from the same rules the jq build uses.

Shadow only. This module reads JSON files and writes JSON lines. It opens no
database, places nothing and is not imported by production code.

Two sources of a PP1 unit:
  1. realised units from ESPN summaries (power-play ice time per skater), used to
     label "promoted last game", "demoted last game" and so on;
  2. a projected unit parsed from a saved DailyFaceoff line-combination page.
     The page field names below are NOT verified (the archive is gzipped and could
     not be opened); the parser searches the embedded JSON for a first power-play
     group and returns None when it finds nothing.
"""
import argparse
import gzip
import json
import re
import sys

MIN_TEAM_PP_SEC = 120      # a unit is defined only if the team had 2+ minutes of PP time
UNIT_SIZE = 5
BASE_WINDOW = 5            # games before the previous game
MIN_BASE_GAMES = 3


def name_key(name):
    return re.sub(r"[^a-z]", "", name.lower())


def _sec(mmss):
    if not mmss or ":" not in str(mmss):
        return 0
    m, s = str(mmss).split(":")[:2]
    return int(m) * 60 + int(s)


def parse_espn_summary(doc):
    """Return [{team, sk:[{k,name,d,toi,pp,g,a,s}]}] for one ESPN NHL summary."""
    out = []
    for side in doc.get("boxscore", {}).get("players", []):
        sk = []
        for grp in side.get("statistics", []):
            if grp.get("name") == "goalies":
                continue
            keys = grp.get("keys", [])
            ix = {k: keys.index(k) for k in
                  ("timeOnIce", "powerPlayTimeOnIce", "goals", "assists", "shotsTotal") if k in keys}
            for ath in grp.get("athletes", []):
                st = ath.get("stats") or []
                if not st:
                    continue
                toi = _sec(st[ix["timeOnIce"]])
                if toi <= 0:
                    continue
                sk.append({"k": name_key(ath["athlete"]["displayName"]),
                           "name": ath["athlete"]["displayName"],
                           "d": grp.get("name") == "defenses",
                           "toi": toi, "pp": _sec(st[ix["powerPlayTimeOnIce"]]),
                           "g": int(st[ix["goals"]] or 0), "a": int(st[ix["assists"]] or 0),
                           "s": int(st[ix["shotsTotal"]] or 0)})
        out.append({"team": side["team"]["abbreviation"], "sk": sk})
    return out


def team_pp_sec(sk):
    return sum(p["pp"] for p in sk) / 5.0


def unit(sk):
    if team_pp_sec(sk) < MIN_TEAM_PP_SEC:
        return None
    return [p["k"] for p in sorted(sk, key=lambda p: (-p["pp"], -p["toi"]))[:UNIT_SIZE]]


def _agg(games):
    acc = {}
    for g in games:
        for p in g["sk"]:
            a = acc.setdefault(p["k"], {"pp": 0, "n": 0})
            a["pp"] += p["pp"]
            a["n"] += 1
    return acc


def label_team_game(history, dressed):
    """history: the team's earlier games, oldest first, each {"sk": [...]}.
    dressed: tonight's dressed skaters [{k, d}] (from the lineup; no ice time needed).
    Returns {k: class} plus the vacated and promoted keys. Classes:
    NA, UPV, UPL, INCV, STAY, DNL, RET, NONE (see report section 3)."""
    i = len(history)
    last_game = next((g for g in reversed(history) if team_pp_sec(g["sk"]) >= MIN_TEAM_PP_SEC), None)
    lu = unit(last_game["sk"]) if last_game else None
    base_games = history[max(0, i - 1 - BASE_WINDOW):max(0, i - 1)]
    roll = _agg(history[max(0, i - BASE_WINDOW):i])
    bu = None
    if len(base_games) >= MIN_BASE_GAMES:
        ba = _agg(base_games)
        bu = [k for k, _ in sorted(ba.items(), key=lambda kv: -kv[1]["pp"])[:UNIT_SIZE]]
    dk = [p["k"] for p in dressed]
    vac = [k for k in (lu or []) if k not in dk]
    last_pos = {p["k"]: p["d"] for p in (last_game["sk"] if last_game else [])}
    prev_keys = {p["k"] for p in history[-1]["sk"]} if history else set()
    promoted = []
    for v in vac:
        cands = [p for p in dressed
                 if p["d"] == last_pos.get(v) and p["k"] not in lu and p["k"] not in promoted]
        if cands:
            best = max(cands, key=lambda p: roll.get(p["k"], {"pp": 0})["pp"] / max(roll.get(p["k"], {"n": 1})["n"], 1))
            promoted.append(best["k"])
    labels = {}
    for p in dressed:
        k = p["k"]
        if lu is None or bu is None:
            c = "NA"
        elif k in promoted:
            c = "UPV"
        elif k in lu and k not in bu:
            c = "UPL"
        elif k in lu and vac:
            c = "INCV"
        elif k in lu:
            c = "STAY"
        elif k in bu and k in prev_keys:
            c = "DNL"
        elif k in bu:
            c = "RET"
        else:
            c = "NONE"
        labels[k] = c
    return {"labels": labels, "last_unit": lu, "base_unit": bu, "vacated": vac, "promoted": promoted}


def parse_dfo_projected_pp1(path):
    """Best-effort parse of a saved DailyFaceoff line-combination page.
    Field names are unverified. Returns a list of player names or None."""
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as fh:
        html = fh.read()
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return None
    found = []

    def walk(node):
        if isinstance(node, dict):
            tags = " ".join(str(v) for v in node.values() if isinstance(v, str)).lower()
            if "name" in node and (re.search(r"\bpp1\b", tags) or "1st power" in tags):
                found.append(str(node["name"]))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(json.loads(m.group(1)))
    return found or None


def shadow_row(slate_date, team, event_id, player, cls, info, unit_source, unit_stamp_utc, tip_utc):
    return {"schema": "cla153_pp1_shadow_v1", "slate_date": slate_date, "team": team,
            "event_id": event_id, "player": player, "player_key": name_key(player),
            "pp1_class": cls, "in_last_unit": name_key(player) in (info["last_unit"] or []),
            "in_base_unit": name_key(player) in (info["base_unit"] or []),
            "vacated": info["vacated"], "promoted": info["promoted"],
            "unit_source": unit_source, "unit_stamp_utc": unit_stamp_utc, "tip_utc": tip_utc,
            "pregame_ok": bool(unit_stamp_utc and tip_utc and unit_stamp_utc < tip_utc),
            "applied": False}


def _selftest():
    def game(pp):
        return {"sk": [{"k": k, "d": False, "toi": 900, "pp": v} for k, v in pp.items()]}
    base = {"a": 200, "b": 200, "c": 200, "d": 200, "e": 200, "f": 40, "g": 40, "h": 40}
    prev = {"a": 200, "b": 200, "c": 200, "d": 200, "e": 40, "f": 200, "g": 40, "h": 40}
    hist = [game(base) for _ in range(5)] + [game(prev)]
    dressed = [{"k": k, "d": False} for k in "bcdefgh"]
    got = label_team_game(hist, dressed)
    want = {"b": "INCV", "c": "INCV", "d": "INCV", "e": "UPV", "f": "UPL", "g": "NONE", "h": "NONE"}
    assert got["labels"] == want, got["labels"]
    assert got["vacated"] == ["a"] and got["promoted"] == ["e"], got
    assert sorted(got["last_unit"]) == ["a", "b", "c", "d", "f"]
    assert sorted(got["base_unit"]) == ["a", "b", "c", "d", "e"]
    full = label_team_game(hist, [{"k": k, "d": False} for k in "abcdefgh"])["labels"]
    assert full["e"] == "DNL" and full["f"] == "UPL" and full["a"] == "STAY", full
    assert label_team_game(hist[:2], dressed)["labels"]["b"] == "NA"
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dfo-page", help="saved DailyFaceoff page (.html or .html.gz) to probe")
    args = ap.parse_args()
    if args.selftest:
        _selftest()
    elif args.dfo_page:
        json.dump(parse_dfo_projected_pp1(args.dfo_page), sys.stdout)
    else:
        ap.print_help()
