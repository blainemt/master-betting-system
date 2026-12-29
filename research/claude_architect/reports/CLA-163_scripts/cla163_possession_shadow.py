"""CLA-163 possession-length / transition shadow logger (prototype).

NEVER EXECUTED: Python is refused in the research runner that wrote this file.
Before first use, run `golden_check()` on data/raw/nba_v2/summary and confirm the
values in the report (section 10.3). Reads JSON summaries only. Opens no SQLite
file. Writes only under research/freebuff_runs/cla163/shadow/. Nothing reads its
output for a betting decision.
"""
import glob
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

K_POSS, K_PTS, K_FGA = 300.0, 100.0, 80.0   # NBA shrinkage weights (NCAAB: 150 possessions)
TRANSITION_SECONDS = 8                      # NBA rule; NCAAB uses 10
MIN_GAMES = 5


def _clock_seconds(play):
    txt = (play.get("clock") or {}).get("displayValue") or "0:00"
    parts = txt.split(":")
    try:
        return float(parts[0]) * 60 + float(parts[1]) if len(parts) == 2 else float(parts[0])
    except ValueError:
        return 0.0


def elapsed(play):
    period = (play.get("period") or {}).get("number") or 1
    c = _clock_seconds(play)
    return (period - 1) * 720 + 720 - c if period <= 4 else 2880 + (period - 5) * 300 + 300 - c


def period_start(period):
    return (period - 1) * 720 if period <= 4 else 2880 + (period - 5) * 300


def classify(play):
    """S shot, F free throw, T turnover, O off. rebound, D player def. rebound, d team def. rebound."""
    t = (play.get("type") or {}).get("text") or ""
    if "Free Throw" in t:
        return "F"
    if play.get("shootingPlay"):
        return "S"
    if "Turnover" in t or t == "Traveling":
        return "T"
    if t == "Offensive Rebound":
        return "O"
    if t == "Defensive Rebound":
        return "d" if "team rebound" in (play.get("text") or "") else "D"
    return None


def reconstruct(summary):
    """Return (team_agg, player_agg) for one game. team_agg[team_id] has n, sec, timed, tr, pts."""
    team = defaultdict(lambda: dict(n=0, sec=0.0, timed=0, tr=0, tr_pts=0, pts=0))
    player = defaultdict(lambda: dict(team=None, fga=0, pts=0, tr_fga=0, tr_pts=0))
    cur = None  # open possession

    def close(p):
        if p is None:
            return
        a = team[p["team"]]
        a["n"] += 1
        a["pts"] += p["pts"]
        length = p["last"] - p["start"]
        if 0 <= length <= 60:
            a["sec"] += length
            a["timed"] += 1
        if p["tr"]:
            a["tr"] += 1
            a["tr_pts"] += p["pts"]

    last_kind, last_time, last_period = "-", 0.0, 0
    for play in summary.get("plays") or []:
        k = classify(play)
        tid = (play.get("team") or {}).get("id")
        if k is None or tid is None:
            continue
        t = elapsed(play)
        period = (play.get("period") or {}).get("number") or 1
        scored = bool(play.get("scoringPlay"))
        if cur is None or period != last_period or tid != cur["team"]:
            close(cur)
            if period != last_period:
                st, start = "P", period_start(period)
            elif k == "D":
                st, start = "D", t
            elif k == "d":
                st, start = "d", t
            elif last_kind == "L":
                st, start = "L", last_time
            elif last_kind == "M":
                st, start = "M", last_time
            else:
                st, start = "X", last_time
            cur = dict(team=tid, st=st, start=start, first=None, last=t, pts=0, tr=False)
        if cur["first"] is None and k in ("S", "F", "T"):
            cur["first"] = t - cur["start"]
            cur["tr"] = cur["st"] in ("D", "L") and 0 <= cur["first"] <= TRANSITION_SECONDS
        if k in ("S", "F"):
            value = (1 if k == "F" else (play.get("scoreValue") or 0)) if scored else 0
            cur["pts"] += value
            parts = play.get("participants") or []
            aid = ((parts[0].get("athlete") or {}).get("id")) if parts else None
            if aid is not None:
                pa = player[aid]
                pa["team"] = tid
                pa["fga"] += 1 if k == "S" else 0
                pa["pts"] += value
                if cur["tr"]:
                    pa["tr_fga"] += 1 if k == "S" else 0
                    pa["tr_pts"] += value
        cur["last"] = t
        if k in ("S", "F"):
            last_kind = "M" if scored else "m"
        elif k == "T":
            last_kind = "L" if "steals" in (play.get("text") or "") else "T"
        else:
            last_kind = k
        last_time, last_period = t, period
    close(cur)
    return dict(team), dict(player)


def slate_date(summary):
    """Pacific calendar date of tip (UTC minus 8 hours)."""
    raw = summary["header"]["competitions"][0]["date"][:16] + ":00+00:00"
    return (datetime.fromisoformat(raw).astimezone(timezone.utc) - timedelta(hours=8)).date().isoformat()


def shrink(num, den, k, league):
    return (num + k * league) / (den + k)


def asof_state(team_games, before):
    """team_games: list of dict(sd, t, n, sec, timed, tr, on, osec, otimed, otr). Strictly earlier dates only."""
    rows = [r for r in team_games if r["sd"] < before]
    assert all(r["sd"] < before for r in rows), "leak guard"
    if not rows:
        return None
    lg_tr = sum(r["tr"] for r in rows) / sum(r["n"] for r in rows)
    lg_apl = sum(r["sec"] for r in rows) / sum(r["timed"] for r in rows)
    by = defaultdict(list)
    for r in rows:
        by[r["t"]].append(r)
    teams = {}
    for t, g in by.items():
        teams[t] = dict(
            g=len(g),
            tr_o=shrink(sum(r["tr"] for r in g), sum(r["n"] for r in g), K_POSS, lg_tr),
            tr_d=shrink(sum(r["otr"] for r in g), sum(r["on"] for r in g), K_POSS, lg_tr),
            apl_o=shrink(sum(r["sec"] for r in g), sum(r["timed"] for r in g), K_POSS, lg_apl),
            apl_d=shrink(sum(r["osec"] for r in g), sum(r["otimed"] for r in g), K_POSS, lg_apl),
        )
    return dict(league=dict(tr=lg_tr, apl=lg_apl), teams=teams, max_sd=max(r["sd"] for r in rows))


def matchup(state, s, o):
    a, b, lg = state["teams"][s], state["teams"][o], state["league"]
    tr_exp_s = a["tr_o"] * b["tr_d"] / lg["tr"]
    tr_exp_o = b["tr_o"] * a["tr_d"] / lg["tr"]
    apl_exp_s = a["apl_o"] + b["apl_d"] - lg["apl"]
    apl_exp_o = b["apl_o"] + a["apl_d"] - lg["apl"]
    return dict(tr_exp=tr_exp_s, apl_exp=apl_exp_s, tr_g=tr_exp_s + tr_exp_o,
                apl_g=(apl_exp_s + apl_exp_o) / 2,
                tr_gap=abs(a["tr_o"] - b["tr_o"]), apl_gap=abs(a["apl_o"] - b["apl_o"]))


def nba_flags(state, s, o):
    ranked = sorted(state["teams"], key=lambda t: -state["teams"][t]["tr_d"])
    rank = ranked.index(o) + 1
    thin = min(state["teams"][s]["g"], state["teams"][o]["g"]) < MIN_GAMES
    return dict(nba_pts_opp_transition_hi=rank <= 10, nba_pts_opp_transition_lo=rank >= 21,
                ncaab_no_over_low_transition=None, thin_history=thin), rank


def ncaab_low_transition(tr_sum_today, tr_sum_earlier_games):
    """True when today's tr_sum is under the 33rd percentile of lined D1 games on earlier dates."""
    hist = sorted(tr_sum_earlier_games)
    if len(hist) < 150:
        return None
    return tr_sum_today < hist[len(hist) // 3]


def assert_protected(leg):
    """Standing rule: every Kalshi YES player prop is a Protected Pick."""
    if leg["engine"].startswith("kalshi") and leg["side"] == "yes" and leg["market"].startswith("player_"):
        assert "PROT" in leg["leg_key"], "YES player prop without *PROT: " + leg["leg_key"]


def write_rows(rows, day, name, root="research/freebuff_runs/cla163/shadow"):
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, f"{name}_{day.replace('-', '')}.jsonl"), "a") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def golden_check(folder="data/raw/nba_v2/summary"):
    """Expected on the 344 summaries of 2026-12-26: possessions 99.14, transition share 0.1587, length 14.46 s."""
    n = tr = sec = timed = games = 0
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(path) as fh:
            summary = json.load(fh)
        if len(summary.get("plays") or []) <= 100:
            continue
        team, _ = reconstruct(summary)
        scores = {c["team"]["id"]: int(c["score"]) for c in summary["header"]["competitions"][0]["competitors"]}
        for tid, a in team.items():
            assert a["pts"] == scores[tid], (path, tid)
            n, tr, sec, timed = n + a["n"], tr + a["tr"], sec + a["sec"], timed + a["timed"]
        games += 1
    return dict(games=games, poss_per_team_game=n / (2 * games), tr_share=tr / n, apl=sec / timed)


if __name__ == "__main__":
    print(json.dumps(golden_check(), indent=2))
