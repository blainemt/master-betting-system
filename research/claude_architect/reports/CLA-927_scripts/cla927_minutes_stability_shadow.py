"""CLA-927 minutes-stability shadow row (prototype).

NEVER EXECUTED. This file was written on 2026-12-30 as a port of the inline
jq programs in PROGRAMS.md (same folder). python3 needed approval in the
runner that produced CLA-927, so neither this module nor its unittest class
has been run. Treat every function as a specification until someone runs the
tests and compares the outputs with the jq extracts (s1_2526.jsonl,
p927.jsonl, t927.jsonl, b927.jsonl).

Scope and safety
----------------
* Research / shadow only. The row this module emits is log-only: p_shift is
  always 0.0, stake_delta_usd is always 0.0 and blocks is always []. Nothing
  here may change a probability, a stake, a ticket or a rung.
* Standard library only. No database, no network, no file writes. The caller
  supplies plain Python lists and dicts.
* NBA only (the one sport with minutes-rotation data and Kalshi player legs
  on disk). shadow_row raises ValueError for any other sport.
* As-of rule: every history argument must contain only games dated strictly
  before the slate date of the leg. This module cannot check that; the caller
  must.

Known differences from the jq
-----------------------------
* own_window returns own_hist_rate as the leg's own win rate on BOTH sides.
  The jq field `hs` in b927 passes is a win rate for NO legs and a miss rate
  for YES legs (PROGRAMS.md, defect 6). No reported cell depends on the YES
  value.
* The audit-note definitions below are this port's reading of the note
  names. The CLA-927 report is the authority if the two disagree.
"""

from datetime import datetime, timezone
from math import sqrt
import unittest

SCHEMA = "cla927_minutes_stability_shadow_v1"

# Frozen thresholds (CLA-161 section 3 and 11; unchanged in CLA-927).
VS_MIN_GAMES = 5          # pn >= 5
VS_MIN_START_SHARE = 0.5  # psr >= 0.5
VS_MIN_SD = 6.0           # pmsd >= 6.0
DEEP_ROT_CUT = 9.6        # team mean count of 10+ minute players
STCHG_GAME_CUT = 0.89     # mean starter changes per game, both teams
STAR_MIN_MINUTES = 28.0   # last-10 minutes mean for "star" floor notes
STABLE_SD_CUT = 3.5       # pmsd under this is "stable"
TIGHT_ASK_MIN = 0.90      # TIGHT_OWN_WINDOW is logged only at ask 90c+
WINDOW_PLAYER = 10        # appearances for pn / psr / pmm / pmsd
WINDOW_TEAM = 10          # team games for bench state
WINDOW_TEAM_MIN = 5
WINDOW_OWN = 12           # prior games for the own-window rung depth
MIN_HIST = 8              # prior games needed before depth classes are set
SHRINK_WEIGHT = 8.0       # pseudo-games at the mid

NOTE_VS_NO = "VS_NO_SHADOW"
NOTE_TIGHT = "TIGHT_OWN_WINDOW"
NOTE_STABLE_STAR = "STABLE_STAR_FLOOR_AT_WINDOW_LOW"
NOTE_DEEP_ROT = "DEEP_ROT_LOG"
NOTE_STCHG = "STCHG_GAME_LOG"

GAME_MARKETS = ("total", "spread", "alt_total", "alt_spread")

# Constants that every row carries. Do not parameterise these.
P_SHIFT = 0.0
STAKE_DELTA_USD = 0.0


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _mean(values):
    values = list(values)
    if not values:
        return None
    return sum(values) / float(len(values))


def _sample_sd(values):
    values = list(values)
    n = len(values)
    if n < 2:
        return None
    m = sum(values) / float(n)
    return sqrt(sum((v - m) * (v - m) for v in values) / float(n - 1))


def _jaccard(a, b):
    a = set(a)
    b = set(b)
    union = a | b
    if not union:
        return None
    return len(a & b) / float(len(union))


# --------------------------------------------------------------------------
# S1: minutes and starters from substitution plays
# --------------------------------------------------------------------------

def clock_seconds(clock):
    """Seconds left in the period from an ESPN clock string.

    "7:27" -> 447, "38.2" -> 38.2, "0.0" -> 0.0, anything unparseable -> 0.
    """
    text = str(clock)
    if ":" in text:
        parts = text.split(":")
        try:
            return float(parts[0]) * 60.0 + float(parts[1])
        except (ValueError, IndexError):
            return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def period_start(period):
    """Elapsed game seconds at the start of a period (12-minute quarters,
    5-minute overtimes)."""
    if period > 4:
        return 2880 + (period - 5) * 300
    return (period - 1) * 720


def elapsed_seconds(period, clock):
    """Elapsed game seconds at a play."""
    length = 300 if period > 4 else 720
    return period_start(period) + length - clock_seconds(clock)


def rebuild_minutes(plays):
    """Rebuild on-court seconds and a starter flag for every player.

    plays: list of dicts in game order with keys
        p   period number (int)
        c   clock string
        t   play type text ("Substitution" for substitutions)
        tm  team id of the play (may be None)
        ath list of athlete ids; on a substitution ath[0] enters and
            ath[1] leaves

    Returns (game_seconds, players) where players is a list of dicts
    {id, tm, st, sec, ns}: st is 1 for a starter, sec is seconds on court,
    ns is the number of substitution events for that player.

    Rules (identical to the jq S1 program):
    * A player whose first event is "leaving" was on court from tip if that
      event is in period 1 or he appears in any non-substitution play in
      period 1 (starter). Otherwise he entered silently at the start of the
      period of that event (not a starter).
    * "Entering" while already on: he left silently at the start of the
      current period; credit up to that point and restart the stint.
    * "Leaving" while off: he entered silently at the start of the current
      period; credit from there.
    * Still on at the end: credit to the final horn.
    * A player with no substitution event and 3 or more plays as the first
      athlete is credited the whole game as a starter.
    """
    max_period = max([pl["p"] for pl in plays]) if plays else 4
    game_seconds = 2880 + (max_period - 4) * 300 if max_period > 4 else 2880

    events = {}        # athlete id -> list of (index, kind, T, period, team)
    order = []         # athlete ids in first-seen order (reporting only)
    q1_seen = set()    # athletes in any non-substitution play of period 1
    first_ath = {}     # athlete id -> [count as first athlete, last team]

    for index, play in enumerate(plays):
        ath = play.get("ath") or []
        if play.get("t") == "Substitution":
            if len(ath) != 2:
                continue
            when = elapsed_seconds(play["p"], play["c"])
            for athlete, kind in ((ath[0], 1), (ath[1], 0)):
                if athlete not in events:
                    events[athlete] = []
                    order.append(athlete)
                events[athlete].append(
                    (index, kind, when, play["p"], play.get("tm")))
            continue
        if play["p"] == 1:
            for athlete in ath:
                q1_seen.add(athlete)
        if ath and play.get("tm") is not None:
            entry = first_ath.setdefault(ath[0], [0, None])
            entry[0] += 1
            entry[1] = play["tm"]

    players = []
    for athlete in order:
        evs = sorted(events[athlete], key=lambda e: e[0])
        _, kind0, _, period0, team0 = evs[0]
        if kind0 == 0:
            if period0 == 1 or athlete in q1_seen:
                on, t0, starter = True, 0.0, 1
            else:
                on, t0, starter = True, float(period_start(period0)), 0
        else:
            on, t0, starter = False, 0.0, 0
        sec = 0.0
        for _, kind, when, period, _ in evs:
            if kind == 1:
                if on:
                    sec += max(period_start(period) - t0, 0.0)
                    t0 = when
                else:
                    on = True
                    t0 = when
            else:
                if on:
                    sec += when - t0
                    on = False
                else:
                    sec += when - period_start(period)
        if on:
            sec += game_seconds - t0
        players.append({"id": athlete, "tm": team0, "st": starter,
                        "sec": sec, "ns": len(evs)})

    for athlete, (count, team) in first_ath.items():
        if count > 2 and athlete not in events:
            players.append({"id": athlete, "tm": team, "st": 1,
                            "sec": float(game_seconds), "ns": 0})

    return game_seconds, players


# --------------------------------------------------------------------------
# player and team state (as-of; caller passes prior games only)
# --------------------------------------------------------------------------

def player_state(history_rows):
    """Minutes stability over the last 10 appearances.

    history_rows: prior appearances in date order, each {"min": float,
    "st": 0 or 1}. Returns {pn, psr, pmm, pmsd}; pmsd is the sample SD and is
    None with fewer than two games.
    """
    window = list(history_rows)[-WINDOW_PLAYER:]
    minutes = [float(r["min"]) for r in window]
    starts = [1.0 if r.get("st") else 0.0 for r in window]
    return {
        "pn": len(window),
        "psr": _mean(starts),
        "pmm": _mean(minutes),
        "pmsd": _sample_sd(minutes),
    }


def flag_vol_starter(state):
    """Volatile-minutes starter: pn >= 5, psr >= 0.5, pmsd >= 6.0."""
    if state is None:
        return False
    pn = state.get("pn") or 0
    psr = state.get("psr")
    pmsd = state.get("pmsd")
    if psr is None or pmsd is None:
        return False
    return (pn >= VS_MIN_GAMES and psr >= VS_MIN_START_SHARE
            and pmsd >= VS_MIN_SD)


def team_state(team_games):
    """Bench state over the team's last 10 games (needs 5).

    team_games: prior team games in date order, each
        {"mar": final margin, "players": [{"id", "st", "min"}, ...]}

    Returns None with fewer than 5 games, else {n, bsd, bmm, bsdnb, n10m,
    n10sd, jac, stchg}:
        bsd    sample SD of bench (non-starter) minutes
        bmm    mean bench minutes
        bsdnb  the same SD over games decided by under 15 (needs 4)
        n10m   mean count of players with 10+ minutes; n10sd its SD
        jac    mean Jaccard overlap of consecutive 10+ minute sets
        stchg  mean number of starters not in the previous starting five
    """
    games = list(team_games)
    if len(games) < WINDOW_TEAM_MIN:
        return None
    window = games[-WINDOW_TEAM:]
    rows = []
    for game in window:
        players = game.get("players") or []
        rows.append({
            "bm": sum(float(p["min"]) for p in players if not p.get("st")),
            "s10": set(p["id"] for p in players if float(p["min"]) > 9.99),
            "s5": set(p["id"] for p in players if p.get("st")),
            "mar": game.get("mar"),
        })
    bench = [r["bm"] for r in rows]
    non_blowout = [r["bm"] for r in rows
                   if r["mar"] is not None and abs(r["mar"]) < 15]
    counts = [float(len(r["s10"])) for r in rows]
    overlaps = []
    changes = []
    for j in range(1, len(rows)):
        value = _jaccard(rows[j]["s10"], rows[j - 1]["s10"])
        if value is not None:
            overlaps.append(value)
        changes.append(float(len(rows[j]["s5"] - rows[j - 1]["s5"])))
    return {
        "n": len(rows),
        "bsd": _sample_sd(bench),
        "bmm": _mean(bench),
        "bsdnb": _sample_sd(non_blowout) if len(non_blowout) > 3 else None,
        "n10m": _mean(counts),
        "n10sd": _sample_sd(counts),
        "jac": _mean(overlaps),
        "stchg": _mean(changes),
    }


# --------------------------------------------------------------------------
# own-window rung depth
# --------------------------------------------------------------------------

def own_window(stat_history, strike, side, mid=None):
    """How the leg would have done in the player's own recent games.

    stat_history: the stat in the player's prior games, in date order.
    strike: Kalshi strike ("25+" is 25). YES wins at stat >= strike, NO wins
        at stat < strike.
    side: "yes" or "no".
    mid: the leg-side mid (0..1), used only to shrink own_hist_rate.

    Returns {n_hist, win12, n12, depth_class, own_hist_rate}.
        win12 / n12   wins in the last 12 prior games (n12 = games available)
        depth_class   "deep" = all won, "one" = all but one, "tight"
                      otherwise; None with fewer than 8 prior games
        own_hist_rate (wins over all prior games + 8 * mid) / (n + 8);
                      None when mid is None or there are under 8 games
    """
    if side not in ("yes", "no"):
        raise ValueError("side must be yes or no")
    history = [float(v) for v in stat_history]

    def wins(values):
        if side == "no":
            return sum(1 for v in values if v < strike)
        return sum(1 for v in values if v >= strike)

    last = history[-WINDOW_OWN:]
    n12 = len(last)
    win12 = wins(last)
    n_hist = len(history)
    depth = None
    rate = None
    if n_hist >= MIN_HIST:
        if win12 == n12:
            depth = "deep"
        elif win12 == n12 - 1:
            depth = "one"
        else:
            depth = "tight"
        if mid is not None:
            rate = (wins(history) + SHRINK_WEIGHT * float(mid)) / (
                n_hist + SHRINK_WEIGHT)
    return {"n_hist": n_hist, "win12": win12, "n12": n12,
            "depth_class": depth, "own_hist_rate": rate}


# --------------------------------------------------------------------------
# shadow row
# --------------------------------------------------------------------------

def shadow_row(slate_date, leg_key, sport, market, side, strike, ask, mid,
               width, player_id, team_id, player_history, stat_history,
               team_games, stchg_game=None, built_ts=None):
    """Build one log-only shadow row.

    player_history, stat_history and team_games must hold prior games only.
    player_history / stat_history may be None for a game-level leg.
    stchg_game is the mean of the two teams' stchg, or None.

    The row never carries a probability shift, a stake change or a block.
    """
    if sport != "NBA":
        raise ValueError("CLA-927 shadow rows are NBA only")

    state = player_state(player_history) if player_history else {
        "pn": 0, "psr": None, "pmm": None, "pmsd": None}
    vol = flag_vol_starter(state)
    if stat_history is not None and strike is not None and side in (
            "yes", "no"):
        own = own_window(stat_history, strike, side, mid)
    else:
        own = {"n_hist": 0, "win12": None, "n12": None,
               "depth_class": None, "own_hist_rate": None}
    team = team_state(team_games) if team_games else None
    n10m = team["n10m"] if team else None
    deep_rot = bool(n10m is not None and n10m >= DEEP_ROT_CUT)

    notes = []
    is_player_leg = player_id is not None
    if is_player_leg and side == "no" and vol:
        notes.append(NOTE_VS_NO)
    if (is_player_leg and own["depth_class"] == "tight"
            and ask is not None and ask >= TIGHT_ASK_MIN):
        notes.append(NOTE_TIGHT)
    if (is_player_leg and side == "yes"
            and state["psr"] is not None
            and state["psr"] >= VS_MIN_START_SHARE
            and state["pmm"] is not None
            and state["pmm"] >= STAR_MIN_MINUTES
            and state["pmsd"] is not None
            and state["pmsd"] < STABLE_SD_CUT
            and own["depth_class"] == "deep"
            and stat_history
            and strike >= min(stat_history[-WINDOW_OWN:])):
        # The strike sits exactly at the window low. For a stable-minutes
        # star that rung hit 93.1% against 95.2% for volatile-minutes stars
        # (CLA-927 section 5.4): stable minutes do not make it safer.
        # Information only.
        notes.append(NOTE_STABLE_STAR)
    if is_player_leg and side == "yes" and deep_rot:
        notes.append(NOTE_DEEP_ROT)
    if (market in GAME_MARKETS and stchg_game is not None
            and stchg_game >= STCHG_GAME_CUT):
        notes.append(NOTE_STCHG)

    if built_ts is None:
        built_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {
        "schema": SCHEMA,
        "built_ts": built_ts,
        "slate_date": slate_date,
        "leg_key": leg_key,
        "sport": sport,
        "market": market,
        "side": side,
        "strike": strike,
        "ask": ask,
        "mid": mid,
        "width": width,
        "player_id": player_id,
        "team_id": team_id,
        "n_hist": own["n_hist"],
        "pn": state["pn"],
        "psr": state["psr"],
        "pmm": state["pmm"],
        "pmsd": state["pmsd"],
        "flag_vol_starter": bool(vol),
        "win12": own["win12"],
        "n12": own["n12"],
        "depth_class": own["depth_class"],
        "own_hist_rate": own["own_hist_rate"],
        "team_bsd": team["bsd"] if team else None,
        "team_n10m": n10m,
        "team_jac": team["jac"] if team else None,
        "team_stchg": team["stchg"] if team else None,
        "flag_deep_rot": deep_rot,
        "stchg_game": stchg_game,
        "audit_notes": notes,
        "p_shift": P_SHIFT,
        "stake_delta_usd": STAKE_DELTA_USD,
        "blocks": [],
    }


# --------------------------------------------------------------------------
# tests (synthetic fixtures; NOT RUN)
# --------------------------------------------------------------------------

def _sub(period, clock, team, entering, leaving):
    return {"p": period, "c": clock, "t": "Substitution", "tm": team,
            "ath": [entering, leaving]}


def _play(period, clock, team, athletes, kind="Jump Shot"):
    return {"p": period, "c": clock, "t": kind, "tm": team,
            "ath": list(athletes)}


class Cla927ShadowTests(unittest.TestCase):

    def _by_id(self, players):
        return dict((p["id"], p) for p in players)

    def test_clock_and_period(self):
        self.assertEqual(clock_seconds("7:27"), 447.0)
        self.assertAlmostEqual(clock_seconds("38.2"), 38.2)
        self.assertEqual(clock_seconds("0.0"), 0.0)
        self.assertEqual(clock_seconds("bad"), 0.0)
        self.assertEqual(period_start(1), 0)
        self.assertEqual(period_start(4), 2160)
        self.assertEqual(period_start(5), 2880)
        self.assertEqual(period_start(6), 3180)
        self.assertEqual(elapsed_seconds(1, "6:00"), 360.0)
        self.assertEqual(elapsed_seconds(5, "5:00"), 2880.0)

    def test_basic_starter_and_bench(self):
        plays = [
            _play(1, "12:00", "1", ["a", "x"], kind="Jumpball"),
            _sub(1, "6:00", "1", "b", "a"),    # T = 360
            _sub(2, "12:00", "1", "a", "b"),   # T = 720
            {"p": 4, "c": "0.0", "t": "End Game", "tm": None, "ath": []},
        ]
        total, players = rebuild_minutes(plays)
        self.assertEqual(total, 2880)
        got = self._by_id(players)
        self.assertEqual(sorted(got), ["a", "b"])
        self.assertEqual(got["a"]["st"], 1)
        self.assertAlmostEqual(got["a"]["sec"], 360 + (2880 - 720))
        self.assertEqual(got["b"]["st"], 0)
        self.assertAlmostEqual(got["b"]["sec"], 360.0)

    def test_silent_period_boundaries(self):
        plays = [
            _sub(1, "3:00", "1", "e", "f"),    # T = 540; f started
            _sub(2, "10:00", "1", "d", "c"),   # T = 840; c entered at 720
            _sub(3, "8:00", "1", "e", "g"),    # T = 1680; e left at 1440,
                                               # g entered at 1440
            {"p": 4, "c": "0.0", "t": "End Game", "tm": None, "ath": []},
        ]
        total, players = rebuild_minutes(plays)
        got = self._by_id(players)
        self.assertEqual(got["f"]["st"], 1)
        self.assertAlmostEqual(got["f"]["sec"], 540.0)
        self.assertEqual(got["c"]["st"], 0)
        self.assertAlmostEqual(got["c"]["sec"], 120.0)
        self.assertAlmostEqual(got["d"]["sec"], 2880 - 840.0)
        self.assertEqual(got["e"]["st"], 0)
        self.assertAlmostEqual(got["e"]["sec"], (1440 - 540) + (2880 - 1680))
        self.assertEqual(got["g"]["st"], 0)
        self.assertAlmostEqual(got["g"]["sec"], 240.0)

    def test_late_first_exit_with_q1_play_is_starter(self):
        plays = [
            _play(1, "11:00", "1", ["s"]),
            _sub(3, "6:00", "1", "r", "s"),    # T = 1440 + 360 = 1800
        ]
        _, players = rebuild_minutes(plays)
        got = self._by_id(players)
        self.assertEqual(got["s"]["st"], 1)
        self.assertAlmostEqual(got["s"]["sec"], 1800.0)

    def test_player_with_no_substitution(self):
        plays = [
            _play(1, "11:00", "1", ["h"]),
            _play(2, "11:00", "1", ["h"]),
            _play(3, "11:00", "1", ["h"]),
            _play(3, "10:00", "1", ["k"]),     # only one play: ignored
        ]
        total, players = rebuild_minutes(plays)
        got = self._by_id(players)
        self.assertEqual(sorted(got), ["h"])
        self.assertEqual(got["h"]["st"], 1)
        self.assertEqual(got["h"]["ns"], 0)
        self.assertAlmostEqual(got["h"]["sec"], float(total))

    def test_overtime_length(self):
        plays = [_play(5, "5:00", "1", ["a"])]
        total, _ = rebuild_minutes(plays)
        self.assertEqual(total, 3180)

    def test_player_state_and_flag(self):
        stable = [{"min": 30, "st": 1}] * 5 + [{"min": 20, "st": 1}] * 5
        state = player_state(stable)
        self.assertEqual(state["pn"], 10)
        self.assertAlmostEqual(state["psr"], 1.0)
        self.assertAlmostEqual(state["pmm"], 25.0)
        self.assertAlmostEqual(state["pmsd"], sqrt(250.0 / 9.0))
        self.assertFalse(flag_vol_starter(state))

        volatile = [{"min": 34, "st": 1}] * 5 + [{"min": 20, "st": 1}] * 5
        state = player_state(volatile)
        self.assertAlmostEqual(state["pmsd"], sqrt(490.0 / 9.0))
        self.assertTrue(flag_vol_starter(state))

        bench = [{"min": 34, "st": 0}] * 5 + [{"min": 20, "st": 0}] * 5
        self.assertFalse(flag_vol_starter(player_state(bench)))

        short = [{"min": 34, "st": 1}, {"min": 20, "st": 1}] * 2
        self.assertFalse(flag_vol_starter(player_state(short)))

    def test_player_state_uses_last_ten(self):
        rows = [{"min": 5, "st": 0}] * 3 + [{"min": 30, "st": 1}] * 10
        state = player_state(rows)
        self.assertEqual(state["pn"], 10)
        self.assertAlmostEqual(state["pmm"], 30.0)
        self.assertAlmostEqual(state["pmsd"], 0.0)

    def test_team_state(self):
        def game(margin):
            starters = [{"id": "s%d" % i, "st": 1, "min": 30}
                        for i in range(5)]
            bench = [{"id": "b%d" % i, "st": 0, "min": 20}
                     for i in range(3)]
            deep = [{"id": "z0", "st": 0, "min": 0}]
            return {"mar": margin, "players": starters + bench + deep}

        self.assertIsNone(team_state([game(3)] * 4))
        state = team_state([game(3)] * 5)
        self.assertEqual(state["n"], 5)
        self.assertAlmostEqual(state["bmm"], 60.0)
        self.assertAlmostEqual(state["bsd"], 0.0)
        self.assertAlmostEqual(state["bsdnb"], 0.0)
        self.assertAlmostEqual(state["n10m"], 8.0)
        self.assertAlmostEqual(state["jac"], 1.0)
        self.assertAlmostEqual(state["stchg"], 0.0)

        blowouts = team_state([game(25)] * 5)
        self.assertIsNone(blowouts["bsdnb"])

    def test_own_window(self):
        history = [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32]
        deep = own_window(history, 33, "no", mid=0.9)
        self.assertEqual((deep["win12"], deep["n12"]), (12, 12))
        self.assertEqual(deep["depth_class"], "deep")
        self.assertAlmostEqual(deep["own_hist_rate"], (12 + 7.2) / 20.0)

        self.assertEqual(own_window(history, 32, "no")["depth_class"], "one")
        tight = own_window(history, 25, "no")
        self.assertEqual(tight["win12"], 8)
        self.assertEqual(tight["depth_class"], "tight")
        self.assertIsNone(tight["own_hist_rate"])

        self.assertEqual(own_window(history, 10, "yes")["depth_class"],
                         "deep")
        self.assertEqual(own_window(history, 11, "yes")["depth_class"],
                         "one")
        self.assertEqual(own_window(history, 15, "yes")["depth_class"],
                         "tight")

        few = own_window(history[:5], 33, "no", mid=0.9)
        self.assertEqual(few["n_hist"], 5)
        self.assertIsNone(few["depth_class"])
        self.assertIsNone(few["own_hist_rate"])

    def test_shadow_row_is_log_only(self):
        minutes = [{"min": 34, "st": 1}] * 5 + [{"min": 20, "st": 1}] * 5
        stats = [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32]
        row = shadow_row(
            slate_date="2026-12-20", leg_key="KXNBAPTS-X-25:no",
            sport="NBA", market="player_points", side="no", strike=25,
            ask=0.90, mid=0.89, width=0.02, player_id="p1", team_id="t1",
            player_history=minutes, stat_history=stats, team_games=None,
            built_ts="2026-12-20T18:00:00Z")
        self.assertEqual(row["schema"], SCHEMA)
        self.assertTrue(row["flag_vol_starter"])
        self.assertEqual(row["depth_class"], "tight")
        self.assertIn(NOTE_VS_NO, row["audit_notes"])
        self.assertIn(NOTE_TIGHT, row["audit_notes"])
        self.assertEqual(row["p_shift"], 0.0)
        self.assertEqual(row["stake_delta_usd"], 0.0)
        self.assertEqual(row["blocks"], [])
        self.assertIsNone(row["team_bsd"])
        self.assertFalse(row["flag_deep_rot"])

    def test_shadow_row_rejects_other_sports(self):
        with self.assertRaises(ValueError):
            shadow_row(
                slate_date="2026-12-20", leg_key="x", sport="SOCCER",
                market="total", side="no", strike=3, ask=0.9, mid=0.9,
                width=0.02, player_id=None, team_id=None,
                player_history=None, stat_history=None, team_games=None)

    def test_game_leg_logs_starter_changes(self):
        row = shadow_row(
            slate_date="2026-12-20", leg_key="KXNBATOTAL-X-200:yes",
            sport="NBA", market="total", side="yes", strike=200, ask=0.9,
            mid=0.89, width=0.02, player_id=None, team_id=None,
            player_history=None, stat_history=None, team_games=None,
            stchg_game=1.0, built_ts="2026-12-20T18:00:00Z")
        self.assertEqual(row["audit_notes"], [NOTE_STCHG])
        self.assertIsNone(row["depth_class"])
        self.assertEqual(row["p_shift"], 0.0)
        self.assertEqual(row["blocks"], [])


if __name__ == "__main__":
    unittest.main()
