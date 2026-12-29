"""CLA-160 shadow features: bench depth and roster continuity.

NOT EXECUTED. Python is refused in the Claude Architect parallel runner, so this
file was written but never run. Every number in the CLA-160 report came from the
jq programs in README.md. Treat this as a specification to be tested before use.

Read-only by design: it takes already-loaded rows and returns dicts. It opens no
database, places no order and writes no file.
"""

from __future__ import annotations

from typing import Iterable, Optional

COMP_MARGIN = 12        # a competitive game is decided by <= 12 points
NBA_DEEP_BENCH = 0.38   # team bench_share_comp threshold, flag A
NBA_STAR_MIN = 30.0     # player prior mean minutes, flag A
NCAAB_HI_CONT = 0.22    # both teams' roster continuity, flag B
D1_PRIOR_MIN = 3000     # prior-season minutes below this: not a usable D1 id

MIN_HISTORY = {"ncaab": (3, 2), "nba": (5, 3)}  # (all games, competitive games)


def team_game_row(players: Iterable[tuple], margin: float, d1_both: bool = True) -> dict:
    """One finished game for one team.

    players: (is_starter, minutes) per player with a box line.
    margin:  final margin, either sign.
    d1_both: NCAAB only; False when either side is not Division I.
    """
    players = list(players)
    tm = sum(m for _, m in players)
    bm = sum(m for s, m in players if not s)
    return {
        "bm": bm,
        "tm": tm,
        "n10": sum(1 for _, m in players if m >= 10),
        "comp": bool(d1_both) and abs(margin) <= COMP_MARGIN,
    }


def bench_state(prior_rows: list, sport: str) -> dict:
    """As-of bench depth from games strictly before the prediction time.

    The caller is responsible for the cut: pass only rows whose game date is
    earlier than the game being predicted.
    """
    min_all, min_comp = MIN_HISTORY[sport]
    comp = [r for r in prior_rows if r["comp"]]
    out = {
        "bench_games": len(prior_rows),
        "bench_comp_games": len(comp),
        "bench_share_raw": None,   # biased +5.2 pp in NCAAB; do not use as an input
        "bench_share_comp": None,
        "n10_comp": None,
    }
    tm_all = sum(r["tm"] for r in prior_rows)
    if len(prior_rows) >= min_all and tm_all > 0:
        out["bench_share_raw"] = sum(r["bm"] for r in prior_rows) / tm_all
    tm_comp = sum(r["tm"] for r in comp)
    if len(comp) >= min_comp and tm_comp > 0:
        out["bench_share_comp"] = sum(r["bm"] for r in comp) / tm_comp
        out["n10_comp"] = sum(r["n10"] for r in comp) / len(comp)
    return out


def continuity_asof(versions: list, prior_minutes: dict, team_id: str, cutoff_iso: str):
    """Roster continuity from data/cbb/roster_continuity_snapshots.json.

    versions:      the parsed JSON array ({"fetched_at", "sha256", "teams"}).
    prior_minutes: team_id -> prior_minutes from roster_continuity_2027.csv.
    cutoff_iso:    Eastern game date + "T15:00" (10:00 ET, compared as UTC text).

    Returns (value, fetched_at) or (None, None). Skips the all-zero receipt of
    2026-12-03T06Z by requiring the values to sum to more than 1.
    """
    if prior_minutes.get(team_id, 0) < D1_PRIOR_MIN:
        return None, None
    usable = [
        v for v in versions
        if sum(v["teams"].values()) > 1 and v["fetched_at"] < cutoff_iso
    ]
    if not usable:
        return None, None
    latest = max(usable, key=lambda v: v["fetched_at"])
    return latest["teams"].get(team_id), latest["fetched_at"]


def shadow_flags(
    sport: str,
    market: str,
    side: str,
    bench_share_comp: Optional[float],
    player_mean_min: Optional[float],
    cont_a: Optional[float],
    cont_b: Optional[float],
) -> dict:
    """Two shadow booleans. Neither blocks, re-prices or re-sizes a leg."""
    flag_a = (
        sport == "nba"
        and side == "yes"
        and market in ("player_points", "player_rebounds")
        and bench_share_comp is not None
        and bench_share_comp >= NBA_DEEP_BENCH
        and player_mean_min is not None
        and player_mean_min >= NBA_STAR_MIN
    )
    flag_b = (
        sport == "ncaab"
        and side == "yes"
        and market == "total"
        and cont_a is not None
        and cont_b is not None
        and min(cont_a, cont_b) >= NCAAB_HI_CONT
    )
    return {
        "flag_nba_deep_bench_star_floor": bool(flag_a),
        "flag_ncaab_hi_continuity_pair_yes_over": bool(flag_b),
    }


def shadow_row(leg: dict, team_state: dict, opp_state: dict, cont: tuple, opp_cont: tuple) -> dict:
    """Assemble one shadow-output row (report section 8.3). `leg` supplies the
    identifying and quote fields; settlement fields are filled at grading."""
    flags = shadow_flags(
        leg["sport"], leg["market"], leg["side"],
        team_state.get("bench_share_comp"), leg.get("player_mean_min"),
        cont[0], opp_cont[0],
    )
    row = {k: leg.get(k) for k in (
        "ts_utc", "sport", "event_id", "leg_ticker", "book", "market", "side", "rung",
        "is_prot", "player", "team_id", "opp_team_id", "tip_utc",
        "ask", "bid", "mid", "model_p", "player_mean_min", "feature_asof_utc",
    )}
    row.update(team_state)
    row["opp_bench_share_comp"] = opp_state.get("bench_share_comp")
    row["roster_continuity"], row["continuity_version_ts"] = cont
    row["opp_roster_continuity"] = opp_cont[0]
    row.update(flags)
    row.update({
        "shadow_only": True, "placed": False, "stake_usd": 0.0,
        "result": None, "actual": None, "settled_ts": None, "grade_source": None,
    })
    return row


def _self_test() -> None:
    """Golden values taken from the report's definitions, not from a run."""
    g1 = team_game_row([(True, 30)] * 5 + [(False, 10)] * 5, margin=6)      # bench 50/200
    g2 = team_game_row([(True, 34)] * 5 + [(False, 6)] * 5, margin=-9)      # bench 30/200
    g3 = team_game_row([(True, 20)] * 5 + [(False, 20)] * 5, margin=31)     # blowout
    st = bench_state([g1, g2, g3], "ncaab")
    assert abs(st["bench_share_comp"] - 80 / 400) < 1e-9
    assert abs(st["bench_share_raw"] - 180 / 600) < 1e-9
    assert st["n10_comp"] == 7.5
    versions = [
        # a third team keeps each real version's sum above 1, as in the 727-team file
        {"fetched_at": "2026-11-04T04:32:48+00:00", "sha256": "a", "teams": {"2": 0.35, "5": 0.10, "8": 0.90}},
        {"fetched_at": "2026-12-03T06:00:00+00:00", "sha256": "z", "teams": {"2": 0.0, "5": 0.0, "8": 0.0}},
        {"fetched_at": "2026-12-04T13:00:00+00:00", "sha256": "b", "teams": {"2": 0.36, "5": 0.19, "8": 0.90}},
    ]
    pm = {"2": 7675.0, "5": 6475.0, "1": 200.0}
    assert continuity_asof(versions, pm, "2", "2026-11-03T15:00") == (None, None)
    assert continuity_asof(versions, pm, "2", "2026-12-03T15:00")[0] == 0.35   # zero receipt skipped
    assert continuity_asof(versions, pm, "5", "2026-12-05T15:00")[0] == 0.19
    assert continuity_asof(versions, pm, "1", "2026-12-05T15:00") == (None, None)
    f = shadow_flags("nba", "player_points", "yes", 0.40, 33.0, None, None)
    assert f["flag_nba_deep_bench_star_floor"] and not f["flag_ncaab_hi_continuity_pair_yes_over"]
    f = shadow_flags("ncaab", "total", "yes", None, None, 0.25, 0.22)
    assert f["flag_ncaab_hi_continuity_pair_yes_over"]
    f = shadow_flags("ncaab", "total", "no", None, None, 0.25, 0.22)
    assert not f["flag_ncaab_hi_continuity_pair_yes_over"]


if __name__ == "__main__":
    _self_test()
    print("self-test passed")
