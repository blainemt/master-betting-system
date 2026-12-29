#!/usr/bin/env python3
"""CLA-476 shadow tagger for NHL legs: MoneyPuck / Evolving Hockey style features.

UNEXECUTED PROTOTYPE. Python was refused in the parallel runner on 2026-12-27, so
this file has not been run. The jq programs in README.md are the reference
implementation; check this port against legs476.jsonl / f476.jsonl before use.

Research only. It never places orders, sends RFQs, opens a database or edits
production code. It reads a candidate pool JSON plus two prior-season CSV
caches and writes one shadow JSONL row per NHL player leg. Output is log-only:
`action` is always "log_only".

Features (all leak-free: prior completed season, or games before the leg date):
  ppt_prior    power-play minutes per game, prior season (MoneyPuck pptoi / gp / 60)
  ixg60_prior  individual xG per 60, prior season, situation "all"
  pts60_prior  points per 60, prior season
  Rows with fewer than 20 prior-season games get null features and no flag.

Flags (shadow only, none is a veto):
  NHL_LOWIXG_NO90  KXNHLPTS NO, ask in [0.90, 0.98], width < 0.05, ixg60_prior < 0.591
                   (CLA-197 lead; CLA-476 passed winners 187/196 vs ask 93.4)
  NHL_PP_HI_NO     any NHL NO ceiling with ppt_prior >= 2.901
  NHL_PP_LO_NO     any NHL NO ceiling with ppt_prior < 1.912
Shadow probability: p = sigmoid(logit(mid) + B_PPT * (ppt_prior - PPT_MU) / PPT_SD)
  with B_PPT = 0.13 (universe fit on mid, Dec 3-21), PPT_MU = 2.142, PPT_SD = 1.044.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from datetime import datetime, timezone

B_PPT = 0.13
PPT_MU = 2.142
PPT_SD = 1.044
PPT_LO = 1.912
PPT_HI = 2.901
IXG_LO = 0.591
MIN_GP = 20
K2N = {"LA": "LAK", "SJ": "SJS", "TB": "TBL", "NJ": "NJD"}
N2K = {v: k for k, v in K2N.items()}
NHL_CODES = {
    "ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM", "FLA",
    "LAK", "MIN", "MTL", "NJD", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SEA", "SJS",
    "STL", "TBL", "TOR", "UTA", "VAN", "VGK", "WPG", "WSH",
}


def letters(s: str) -> str:
    return re.sub(r"[^a-z]", "", (s or "").lower())


def logit(p: float) -> float:
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def split_game(code: str) -> list[str]:
    """'26DEC08SEASJ' -> ['SEA', 'SJS'] in NHL codes; 3+rest first, then 2+rest."""
    body = code[7:]
    for cut in (3, 2):
        a, b = body[:cut], body[cut:]
        na, nb = K2N.get(a, a), K2N.get(b, b)
        if na in NHL_CODES and nb in NHL_CODES:
            return [na, nb]
    return []


def parse_player(ticker: str):
    """'KXNHLPTS-26DEC08SEASJ-SJMCELEBRINI71-3' -> (team, initial, surname, threshold)."""
    parts = ticker.split("-")
    if len(parts) != 4 or not re.fullmatch(r"[A-Z]+[0-9]+", parts[2]):
        return None
    teams = split_game(parts[1])
    tok = re.sub(r"[0-9]+$", "", parts[2])
    for t in teams:
        k = N2K.get(t, t)
        if tok.startswith(k):
            rest = tok[len(k):].lower()
            return t, rest[:1], rest[1:], int(parts[3])
    return None


def load_skaters(path: str) -> dict:
    """MoneyPuck skater CSV (prior season), situation 'all'. Key: (team, letters name)."""
    out: dict = {}
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("situation") != "all":
                continue
            out[(r["team"], letters(r["name"]))] = r
    return out


def load_pptoi(path: str) -> dict:
    """CLA-068 style feat.jsonl rows -> (team, letters name) -> prior-season mp block."""
    out: dict = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("mp") is None:
                continue
            key = (r["T"], letters(r["nm"]))
            out.setdefault(key, r["mp"])
    return out


def find_player(table: dict, team: str, ini: str, sur: str):
    """Current-team match first (the jq join keys feat.jsonl on the 2026-27 team).
    The prior-season MoneyPuck CSV lists the prior-season team, so traded players
    fall back to a unique name-only match (the jq join used the name only for mp25)."""
    hits = [k for k in table if k[0] == team and k[1].startswith(ini) and k[1].endswith(sur)]
    if len(hits) == 1:
        return table[hits[0]]
    if not hits:
        names = {k[1] for k in table if k[1].startswith(ini) and k[1].endswith(sur)}
        if len(names) == 1:
            name = names.pop()
            rows = [k for k in table if k[1] == name]
            return table[rows[-1]]
    return None


def features(mp: dict | None, sk: dict | None) -> dict:
    f = {"ppt_prior": None, "pts60_prior": None, "ixg60_prior": None}
    if mp and mp.get("gp", 0) >= MIN_GP and mp.get("toi", 0) > 0:
        f["ppt_prior"] = mp["pptoi"] / mp["gp"] / 60
        f["pts60_prior"] = mp["pts"] / (mp["toi"] / 3600)
    if sk and float(sk.get("games_played", 0)) >= MIN_GP and float(sk.get("icetime", 0)) > 0:
        f["ixg60_prior"] = float(sk["I_F_xGoals"]) / (float(sk["icetime"]) / 3600)
    return f


def tag(leg: dict, f: dict) -> dict:
    side = (leg.get("side") or "yes").lower()
    ser = leg["ticker"].split("-")[0]
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = (ask + bid) / 2 if ask is not None and bid is not None else ask
    width = (ask - bid) if ask is not None and bid is not None else None
    flags = []
    is_ceiling_no = side == "no" and ser in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST")
    if is_ceiling_no and f["ppt_prior"] is not None:
        if f["ppt_prior"] >= PPT_HI:
            flags.append("NHL_PP_HI_NO")
        elif f["ppt_prior"] < PPT_LO:
            flags.append("NHL_PP_LO_NO")
    if (ser == "KXNHLPTS" and side == "no" and ask is not None and 0.90 <= ask <= 0.98
            and width is not None and width < 0.05
            and f["ixg60_prior"] is not None and f["ixg60_prior"] < IXG_LO):
        flags.append("NHL_LOWIXG_NO90")
    shift = None
    p_shadow = None
    if is_ceiling_no and f["ppt_prior"] is not None and mid is not None:
        shift = B_PPT * (f["ppt_prior"] - PPT_MU) / PPT_SD
        p_shadow = sigmoid(logit(mid) + shift)
    return {"flags": flags, "mid": mid, "width": width, "logodds_shift": shift, "p_shadow": p_shadow}


def run(pool_path: str, mp_path: str, feat_path: str, out_path: str) -> int:
    pool = json.load(open(pool_path))
    legs = pool["legs"] if isinstance(pool, dict) else pool
    sk = load_skaters(mp_path)
    pp = load_pptoi(feat_path)
    now = datetime.now(timezone.utc).isoformat()
    n = 0
    with open(out_path, "a") as out:
        for leg in legs:
            if isinstance(leg, str):
                leg = {"ticker": leg}
            if not leg.get("ticker", "").startswith("KXNHL"):
                continue
            pl = parse_player(leg["ticker"])
            if pl is None:
                continue
            team, ini, sur, th = pl
            f = features(find_player(pp, team, ini, sur), find_player(sk, team, ini, sur))
            t = tag(leg, f)
            row = {
                "schema": "cla476_nhl_handle_shadow_v1", "ts_utc": now,
                "leg_ticker": leg["ticker"], "side": (leg.get("side") or "yes").lower(),
                "series": leg["ticker"].split("-")[0], "team": team, "threshold": th,
                "ask": leg.get("ask"), "bid": leg.get("bid"), **f, **t,
                "action": "log_only",
            }
            out.write(json.dumps(row) + "\n")
            n += 1
    return n


def selftest() -> None:
    assert split_game("26DEC08SEASJ") == ["SEA", "SJS"]
    assert split_game("26DEC21STLFLA") == ["STL", "FLA"]
    assert parse_player("KXNHLPTS-26DEC08SEASJ-SJMCELEBRINI71-3") == ("SJS", "m", "celebrini", 3)
    assert parse_player("KXNHLTOTAL-26DEC21STLFLA-5") is None
    f = {"ppt_prior": 3.2, "pts60_prior": 2.9, "ixg60_prior": 1.1}
    t = tag({"ticker": "KXNHLPTS-26DEC08SEASJ-SJMCELEBRINI71-3", "side": "no", "ask": 0.92, "bid": 0.90}, f)
    assert t["flags"] == ["NHL_PP_HI_NO"] and t["p_shadow"] > 0.91
    f2 = {"ppt_prior": 0.4, "pts60_prior": 1.0, "ixg60_prior": 0.40}
    t2 = tag({"ticker": "KXNHLPTS-26DEC08SEASJ-SJCGRAF51-2", "side": "no", "ask": 0.93, "bid": 0.91}, f2)
    assert t2["flags"] == ["NHL_PP_LO_NO", "NHL_LOWIXG_NO90"]
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool")
    ap.add_argument("--moneypuck-skaters", help="prior-season MoneyPuck skater CSV")
    ap.add_argument("--feat", help="CLA-068 feat.jsonl (prior-season PP TOI)")
    ap.add_argument("--out", default="research/claude_architect/reports/CLA-476_scripts/shadow_rows.jsonl")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        sys.exit(0)
    print(run(a.pool, a.moneypuck_skaters, a.feat, a.out))
