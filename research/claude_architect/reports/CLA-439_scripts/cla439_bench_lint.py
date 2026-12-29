#!/usr/bin/env python3
"""CLA-439 bench lint: shadow-only flags for NBA YES floors on deep-bench teams.

NEVER EXECUTED in the CLA-439 session (python3 was refused). Run `--selftest` first.
Reads a stage-A team-game JSONL (CLA-250 schema: ab, slate, qok, comp, bm, tm,
pl = [[id, started, minutes, name], ...]) and a candidate-leg JSONL (tk, side, ask,
player_id); writes cla439.bench_lint.v1 rows to stdout.

LOG ONLY: it never blocks, resizes or reorders a ticket, and never touches Protected
Picks. When BENCH_DEEP_SUB96_YES fires, the suggestion is to switch player (a 96c+
leg or a non-deep-team player), never a tighter rung.
"""
import argparse
import json
import math
import sys
from datetime import date, datetime, timezone

DEEP, THIN, MIN_COMP, MAX_AGE = 0.38, 0.33, 3, 3
PROP_SERIES = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA")
KAL2ESPN = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def team_state(rows_by_team, ab, slate):
    hist = [r for r in rows_by_team.get(ab, []) if r["slate"] < slate and r.get("qok")]
    comp = [r for r in hist if r.get("comp")]
    if len(comp) < MIN_COMP:
        return {"bshc": None, "ngc": len(comp), "last": None, "age_days": None}
    bshc = sum(r["bm"] for r in comp) / sum(r["tm"] for r in comp)
    last = max(r["slate"] for r in hist)
    age = (date.fromisoformat(slate) - date.fromisoformat(last)).days
    return {"bshc": round(bshc, 4), "ngc": len(comp), "last": last, "age_days": age}


def player_window(player_hist, pid, slate):
    games = sorted(g for g in player_hist.get(pid, []) if g[0] < slate and g[1] is not None)[-10:]
    if len(games) < 3:
        return None
    mins = [g[1] for g in games]
    mm = sum(mins) / len(mins)
    sd = math.sqrt(sum((m - mm) ** 2 for m in mins) / (len(mins) - 1))
    return {"n": len(games), "mm": round(mm, 1), "sd": round(sd, 2),
            "sr": sum(g[2] for g in games) / len(games)}


def tercile(bshc):
    if bshc is None:
        return "na"
    if bshc >= DEEP:
        return "deep"
    return "thin" if bshc < THIN else "mid"


def lint_leg(leg, rows_by_team, player_hist, slate, generated_at=None):
    series = leg["tk"].split("-")[0]
    is_prop = series.replace("PROT", "").startswith(PROP_SERIES)
    row = {"schema": "cla439.bench_lint.v1", "generated_at": generated_at, "slate": slate,
           "ticket_label": leg.get("label"), "tk": leg["tk"], "side": leg.get("side", "yes"),
           "ask": leg.get("ask"), "prot": "PROT" in series, "flags": [],
           "action": "LOG_ONLY", "suggestion": None}
    if not is_prop:
        return row
    raw = leg["tk"].split("-")[2][:3]
    ab = KAL2ESPN.get(raw, raw)
    ts = team_state(rows_by_team, ab, slate)
    pid = leg.get("player_id")
    pw = player_window(player_hist, pid, slate) if pid else None
    row.update({"team": ab, "team_bshc": ts["bshc"], "team_ngc": ts["ngc"],
                "team_state_last_box": ts["last"], "team_state_age_days": ts["age_days"],
                "bench_tercile": tercile(ts["bshc"]), "player_id": pid, "pw": pw,
                "star": bool(pw and pw["mm"] >= 30)})
    if ts["bshc"] is None:
        row["flags"].append("NO_TEAM_STATE")
        return row
    if ts["age_days"] > MAX_AGE:
        row["flags"].append("STALE_TEAM_STATE")
    ask = leg.get("ask")
    if (ts["bshc"] >= DEEP and row["side"] == "yes" and ask is not None
            and 0.90 <= ask < 0.96 and ts["age_days"] <= MAX_AGE):
        row["flags"].append("BENCH_DEEP_SUB96_YES")
        row["suggestion"] = "switch_player_96c_plus_or_non_deep"
    return row


def index_team_games(rows):
    by_team, phist = {}, {}
    for r in rows:
        by_team.setdefault(r["ab"], []).append(r)
        for p in r.get("pl", []):
            pid, started, minutes = p[0], p[1], p[2]
            phist.setdefault(pid, []).append((r["slate"], minutes, started))
    return by_team, phist


def selftest():
    rows = [{"ab": "AAA", "slate": "2026-12-0%d" % i, "qok": True, "comp": True, "bm": 96, "tm": 240,
             "pl": [["p1", 1, 34, "X Player"]]} for i in range(1, 5)]
    by_team, ph = index_team_games(rows)
    leg = {"tk": "KXNBAPTSPROT-26DEC06AAABBB-AAAXPLAYER1-20", "side": "yes", "ask": 0.93,
           "player_id": "p1"}
    out = lint_leg(leg, by_team, ph, "2026-12-06")
    assert out["team_bshc"] == 0.4 and out["bench_tercile"] == "deep", out
    assert out["flags"] == ["BENCH_DEEP_SUB96_YES"] and out["action"] == "LOG_ONLY", out
    assert out["pw"]["mm"] == 34.0 and out["star"] and out["prot"], out
    assert lint_leg(dict(leg, ask=0.97), by_team, ph, "2026-12-06")["flags"] == []
    assert lint_leg(dict(leg, side="no"), by_team, ph, "2026-12-06")["flags"] == []
    stale = lint_leg(leg, by_team, ph, "2026-12-20")
    assert stale["flags"] == ["STALE_TEAM_STATE"], stale
    assert lint_leg(leg, by_team, ph, "2026-12-03")["flags"] == ["NO_TEAM_STATE"]
    game = lint_leg({"tk": "KXNBATOTAL-26DEC06AAABBB-230", "side": "no", "ask": 0.9},
                    by_team, ph, "2026-12-06")
    assert game["flags"] == [] and "team" not in game
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--team-games")
    ap.add_argument("--legs")
    ap.add_argument("--slate")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    by_team, ph = index_team_games(load_jsonl(a.team_games))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for leg in load_jsonl(a.legs):
        sys.stdout.write(json.dumps(lint_leg(leg, by_team, ph, a.slate, now)) + "\n")


if __name__ == "__main__":
    main()
