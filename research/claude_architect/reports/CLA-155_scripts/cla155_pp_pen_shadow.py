#!/usr/bin/env python3
"""CLA-155 prototype: as-of NHL penalty / power-play value twin and shadow rows.

STATUS: research prototype, NOT executed in the research runner (Python is
refused there). Run `python3 cla155_pp_pen_shadow.py --selftest` first; the
golden values come from the jq build in this folder (pf155.jsonl).

Reads only JSON lines produced by the jq programs in README.md:
  tg155.jsonl  one row per game: per-player counts and team power-play totals
Writes shadow rows to stdout. Opens no database, places nothing, sets no stake.

Usage:
  python3 cla155_pp_pen_shadow.py --selftest
  python3 cla155_pp_pen_shadow.py --games tg155.jsonl --asof 2026-12-27 \
      --slate slate.json > pp_pen_shadow_2026-12-27.jsonl
slate.json: [{"gid": ..., "home": "EDM", "away": "ANA",
              "players": [{"pid": 8478402, "name": "...", "team": "EDM", "pos": "F"}]}]
"""
import argparse
import json
import sys
from collections import defaultdict

# Shrinkage constants (identical to the jq build)
K_PLAYER_PP = 8        # pseudo-games for power-play points and usage
K_PLAYER_PEN = 10      # pseudo-games for penalties taken / drawn
K_TEAM_GAMES = 10      # pseudo-games for team seconds and penalty counts
K_TEAM_SEC = 3000      # pseudo-seconds for team conversion rates
# Cold-start league defaults (used until the running league sample is large enough)
DEF_PPS, DEF_PPC, DEF_PEN = 290.0, 0.0021, 3.2
DEF_POS = {"F": {"ppp": 0.11, "pt": 0.17, "pd": 0.17}, "D": {"ppp": 0.07, "pt": 0.17, "pd": 0.17}}

# Shadow thresholds (report section 9). None of these gates anything.
S1_OPP_PEN_MAX = 2.92      # Dabble Less leg, opponent takes few penalties
S2_PP_RATE_MIN = 0.35      # YES 1+ point floor, heavy power-play producer
MIN_PRIOR_GAMES = 10


def pp_rate(ppp, n, league_pos_mean):
    """As-of power-play points per game, shrunk to the position mean."""
    return (ppp + K_PLAYER_PP * league_pos_mean) / (n + K_PLAYER_PP)


def pen_rate(count, n, league_pos_mean):
    return (count + K_PLAYER_PEN * league_pos_mean) / (n + K_PLAYER_PEN)


def matchup_multiplier(own_pps, opp_pks, opp_pkc, league_ppc):
    """Expected power-play seconds over own average, times opponent kill rate over league."""
    xsec = (own_pps + opp_pks) / 2.0
    return xsec / own_pps * (opp_pkc / league_ppc)


class State:
    """Running sums. A game enters the sums only after every game of its date is scored."""

    def __init__(self):
        self.pl = defaultdict(lambda: defaultdict(float))
        self.tm = defaultdict(lambda: defaultdict(float))
        self.lg = defaultdict(float)
        self.lp = {"F": defaultdict(float), "D": defaultdict(float)}

    def league(self):
        lg = self.lg
        lps = lg["pps"] / lg["tg"] if lg["tg"] >= 60 else DEF_PPS
        lpc = lg["ppg"] / lg["pps"] if lg["pps"] >= 20000 else DEF_PPC
        lpen = lg["pen"] / lg["tg"] if lg["tg"] >= 60 else DEF_PEN
        return lps, lpc, lpen

    def pos_mean(self, pos, field):
        lp = self.lp[pos]
        return lp[field] / lp["n"] if lp["n"] >= 300 else DEF_POS[pos][field]

    def team(self, t):
        lps, lpc, lpen = self.league()
        T = self.tm[t]
        n = T["n"]
        return {
            "n": n,
            "pps": (T["pps"] + K_TEAM_GAMES * lps) / (n + K_TEAM_GAMES),
            "pks": (T["pks"] + K_TEAM_GAMES * lps) / (n + K_TEAM_GAMES),
            "ppc": (T["ppg"] + K_TEAM_SEC * lpc) / (T["pps"] + K_TEAM_SEC),
            "pkc": (T["pkg"] + K_TEAM_SEC * lpc) / (T["pks"] + K_TEAM_SEC),
            "pen": (T["pen"] + K_TEAM_GAMES * lpen) / (n + K_TEAM_GAMES),
            "drw": (T["drw"] + K_TEAM_GAMES * lpen) / (n + K_TEAM_GAMES),
        }

    def add_game(self, g):
        T = g["T"]
        for side, opp in (("h", "a"), ("a", "h")):
            tm = self.tm[g[side]]
            tm["n"] += 1
            tm["pps"] += T["pp_" + side]
            tm["pks"] += T["pp_" + opp]
            tm["ppg"] += T["ppg_" + side]
            tm["pkg"] += T["ppg_" + opp]
            tm["pen"] += T["pen_" + side]
            tm["drw"] += T["pen_" + opp]
        self.lg["tg"] += 2
        self.lg["pps"] += T["pp_h"] + T["pp_a"]
        self.lg["ppg"] += T["ppg_h"] + T["ppg_a"]
        self.lg["pen"] += T["pen_h"] + T["pen_a"]
        for p in g["P"]:
            if p["pos"] == "G":
                continue
            pos = "D" if p["pos"] == "D" else "F"
            c = self.pl[p["p"]]
            c["n"] += 1
            c["ppp"] += p["ppg"] + p["ppas"]
            c["pt"] += p["pt"]
            c["pd"] += p["pd"]
            lp = self.lp[pos]
            lp["n"] += 1
            lp["ppp"] += p["ppg"] + p["ppas"]
            lp["pt"] += p["pt"]
            lp["pd"] += p["pd"]


def build_state(games, asof):
    """Fold every game dated strictly before `asof` into the state."""
    st = State()
    for g in sorted(games, key=lambda r: (r["d"], r["id"])):
        if g["d"] < asof:
            st.add_game(g)
    return st


def shadow_rows(st, slate, asof):
    lps, lpc, lpen = st.league()
    for game in slate:
        H, A = st.team(game["home"]), st.team(game["away"])
        yield {
            "schema": "cla155.pp_pen_shadow.v1", "kind": "game", "asof": asof, "gid": game["gid"],
            "home": game["home"], "away": game["away"],
            "exp_penalties": round((H["pen"] + A["drw"]) / 2 + (A["pen"] + H["drw"]) / 2, 3),
            "exp_pp_seconds": round((H["pps"] + A["pks"]) / 2 + (A["pps"] + H["pks"]) / 2, 1),
            "acted_on": False,
        }
        for p in game.get("players", []):
            pos = "D" if p.get("pos") == "D" else "F"
            own, opp = (H, A) if p["team"] == game["home"] else (A, H)
            c = st.pl[p["pid"]]
            rate = pp_rate(c["ppp"], c["n"], st.pos_mean(pos, "ppp"))
            M = matchup_multiplier(own["pps"], opp["pks"], opp["pkc"], lpc)
            ok = c["n"] >= MIN_PRIOR_GAMES and own["n"] >= MIN_PRIOR_GAMES and opp["n"] >= MIN_PRIOR_GAMES
            yield {
                "schema": "cla155.pp_pen_shadow.v1", "kind": "player", "asof": asof, "gid": game["gid"],
                "pid": p["pid"], "name": p.get("name"), "team": p["team"], "pos": pos,
                "prior_games": int(c["n"]), "eligible": ok,
                "pp_rate": round(rate, 4), "pp_matchup_mult": round(M, 4), "pp_exp_points": round(rate * M, 4),
                "pen_taken_rate": round(pen_rate(c["pt"], c["n"], st.pos_mean(pos, "pt")), 4),
                "pen_drawn_rate": round(pen_rate(c["pd"], c["n"], st.pos_mean(pos, "pd")), 4),
                "opp_pen_rate": round(opp["pen"], 3),
                "flag_s1_dabble_less_low_pen_opp": bool(ok and opp["pen"] < S1_OPP_PEN_MAX),
                "flag_s2_yes_floor_pp_producer": bool(ok and rate >= S2_PP_RATE_MIN),
                "acted_on": False, "stake_usd": 0,
            }


def post_mortem_tag(side, threshold, points, pp_points):
    """PP_DRIVEN: a lost NO leg that wins once power-play points are removed."""
    if side != "no" or points < threshold:
        return None
    return "PP_DRIVEN" if (points - pp_points) < threshold else "EVEN_STRENGTH"


def selftest():
    # Golden values: Connor McDavid, game 2026020583 (Dec 20), from pf155.jsonl.
    r = pp_rate(31, 38, 0.124325)
    assert abs(r - 0.69553) < 2e-4, r
    own_pps = 312.675
    M = matchup_multiplier(own_pps, 2 * 311.8423 - own_pps, 1.1869627 * 0.002043, 0.002043)
    assert abs(M - 1.18380) < 2e-3, M
    assert abs(r * M - 0.82337) < 2e-3, r * M
    assert post_mortem_tag("no", 2, 2, 1) == "PP_DRIVEN"
    assert post_mortem_tag("no", 2, 3, 1) == "EVEN_STRENGTH"
    assert post_mortem_tag("no", 2, 1, 1) is None
    st = State()
    assert st.league() == (DEF_PPS, DEF_PPC, DEF_PEN)
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--games")
    ap.add_argument("--slate")
    ap.add_argument("--asof")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.games and a.slate and a.asof):
        ap.error("--games, --slate and --asof are required")
    with open(a.games) as fh:
        games = [json.loads(line) for line in fh if line.strip()]
    with open(a.slate) as fh:
        slate = json.load(fh)
    st = build_state(games, a.asof)
    for row in shadow_rows(st, slate, a.asof):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
