"""Build snapshots, fit live_gauss_nba_tt_v1 params per PREREG_live_gauss_v1.md, run dev split.
Usage: nice -n 5 python3 build_fit.py   (writes params.json, results/fit_summary.json, results/dev_split.json)
Reads only data/raw/nba_v2/summary/*.json (ESPN NBA PBP). No Kalshi data, no DB access.
"""
import glob
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
CUTOFF_UTC = datetime(2026, 12, 23, 8, 0, 0, tzinfo=timezone.utc)  # 2026-12-23 00:00 PT; last full day = 2026-12-22 PT
HOLDOUT_FRAC = 0.15
REG_PERIODS, QUARTER_S, REG_S, OT_S = 4, 720, 2880, 300


def utc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def clock_s(txt):
    txt = str(txt)
    if ":" in txt:
        m, s = txt.split(":", 1)
        return int(m) * 60 + float(s)
    return float(txt)


def elapsed(period, cs):
    """Game seconds elapsed at (period, clock)."""
    if period <= REG_PERIODS:
        return (period - 1) * QUARTER_S + (QUARTER_S - cs)
    return REG_S + (period - REG_PERIODS - 1) * OT_S + (OT_S - cs)


def load_game(f):
    d = json.load(open(f))
    comp = d["header"]["competitions"][0]
    if not comp["status"]["type"].get("completed"):
        return None, "not_completed"
    plays = d.get("plays") or []
    if len(plays) < 50:
        return None, "no_pbp"
    side = {c["homeAway"]: c for c in comp["competitors"]}
    fh, fa = int(side["home"]["score"]), int(side["away"]["score"])
    neutral = bool(comp.get("neutralSite"))
    wc = [p.get("wallclock") for p in plays if p.get("wallclock")]
    end = utc(max(wc)) if wc else None
    if end is None:
        return None, "no_wallclock"
    if end >= CUTOFF_UTC:
        return None, "after_cutoff"
    ev = []
    for p in plays:
        try:
            per = int(p["period"]["number"])
            cs = clock_s(p["clock"]["displayValue"])
            ev.append((elapsed(per, cs), per, int(p["homeScore"]), int(p["awayScore"])))
        except Exception:
            continue
    ev.sort(key=lambda x: x[0])  # stable: keeps feed order within the same clock
    if not ev:
        return None, "no_pbp"
    last = ev[-1]
    nper = max(e[1] for e in ev)
    if (last[2], last[3]) != (fh, fa):
        return None, "pbp_final_mismatch"
    if nper < REG_PERIODS:
        return None, "incomplete_periods"
    return {
        "id": Path(f).stem,
        "start": comp.get("date"),
        "end": end.isoformat(),
        "neutral": neutral,
        "final": (fh, fa),
        "nper": nper,
        "ev": ev,
    }, None


def score_at(ev, tau):
    """Score after all plays with elapsed <= tau."""
    h = a = 0
    for e in ev:
        if e[0] <= tau + 1e-9:
            h, a = e[2], e[3]
        else:
            break
    return h, a


def snapshots(g):
    """One snapshot per game-minute: regulation minutes (t = 2880..60) and OT minutes (t = 300..60).
    R_i = points to the END OF THE CURRENT SEGMENT (end of regulation, or end of that OT)."""
    ev, out = g["ev"], []
    segs = [(0, REG_S, 1, REG_S)] + [
        (REG_S + OT_S * k, REG_S + OT_S * (k + 1), REG_PERIODS + 1 + k, OT_S)
        for k in range(g["nper"] - REG_PERIODS)
    ]
    for start, end, per0, length in segs:
        he, ae = score_at(ev, end)
        for t in range(length, 0, -60):
            tau = end - t
            h, a = score_at(ev, tau)
            if per0 > REG_PERIODS:
                per = per0
                clock = t
            else:
                per = min(REG_PERIODS, int(tau // QUARTER_S) + 1)
                clock = per * QUARTER_S - tau
            out.append({
                "t": t,
                "period": per,
                "clock_sec": clock,
                "home_score": h,
                "away_score": a,
                "Rh": he - h,
                "Ra": ae - a,
                "seg": "reg" if per0 <= REG_PERIODS else "ot",
            })
    return out


def fit(snaps):
    st2 = sum(s["t"] ** 2 for s in snaps)
    r = sum(s["t"] * (s["Rh"] + s["Ra"]) for s in snaps) / (2 * st2)
    h = sum(s["t"] * (s["Rh"] - s["Ra"]) / 2 for s in snaps) / st2
    eh = [s["Rh"] - (r + h) * s["t"] for s in snaps]
    ea = [s["Ra"] - (r - h) * s["t"] for s in snaps]
    a = sum(s["t"] * (x * x + y * y) for s, x, y in zip(snaps, eh, ea)) / (2 * st2)
    rho = sum(x * y for x, y in zip(eh, ea)) / math.sqrt(
        sum(x * x for x in eh) * sum(y * y for y in ea)
    )
    n = len(snaps)
    mh = sum(s["Rh"] for s in snaps) / n
    ma = sum(s["Ra"] for s in snaps) / n
    raw = sum((s["Rh"] - mh) * (s["Ra"] - ma) for s in snaps) / math.sqrt(
        sum((s["Rh"] - mh) ** 2 for s in snaps) * sum((s["Ra"] - ma) ** 2 for s in snaps)
    )
    return {
        "r": r,
        "home_offset": h,
        "a": a,
        "rho": rho,
        "raw_corr_R_home_R_away_diagnostic": raw,
        "n_snapshots": n,
    }


def main():
    files = sorted(glob.glob(str(REPO / "data/raw/nba_v2/summary/*.json")))
    games, skipped = [], {}
    for f in files:
        try:
            g, why = load_game(f)
        except Exception:
            g, why = None, "parse_error"
        if g is None:
            skipped[why] = skipped.get(why, 0) + 1
        else:
            games.append(g)
    games.sort(key=lambda g: (g["end"], g["id"]))
    if len(games) < 100:
        print("too few usable games", len(games), skipped)
        sys.exit(2)
    for g in games:
        g["snaps"] = snapshots(g)
    n_hold = int(round(len(games) * HOLDOUT_FRAC))
    dev_train, hold = games[:-n_hold], games[-n_hold:]
    allsn = [s for g in games for s in g["snaps"]]
    full = fit(allsn)
    devfit = fit([s for g in dev_train for s in g["snaps"]])
    regonly = fit([s for s in allsn if s["seg"] == "reg"])
    otonly = fit([s for s in allsn if s["seg"] == "ot"]) if any(s["seg"] == "ot" for s in allsn) else None
    params = {
        "rule_id": "live_gauss_nba_tt_v1",
        "r": full["r"],
        "home_offset": full["home_offset"],
        "a": full["a"],
        "rho": full["rho"],
        "units": "r, home_offset: points per team per second; a: points^2 per team per second; rho: residual corr(R_home, R_away)",
        "training": {
            "source": "data/raw/nba_v2/summary/*.json (ESPN NBA PBP)",
            "games": len(games),
            "snapshots": full["n_snapshots"],
            "cutoff_end_before_utc": CUTOFF_UTC.isoformat().replace("+00:00", "Z"),
            "cutoff_note": "games whose last play wallclock is before 2026-12-23 00:00 PT (last full day = 2026-12-22 PT)",
            "first_game_end_utc": games[0]["end"],
            "last_game_end_utc": games[-1]["end"],
            "game_ids_sha256": hashlib.sha256(",".join(g["id"] for g in games).encode()).hexdigest(),
        },
    }
    (HERE / "params.json").write_text(json.dumps(params, indent=2) + "\n")
    (HERE / "results").mkdir(exist_ok=True)
    summary = {
        "full_fit": full,
        "dev_train_fit": devfit,
        "regulation_only_fit_diagnostic": regonly,
        "ot_only_fit_diagnostic": otonly,
        "skipped": skipped,
        "n_files": len(files),
        "n_games": len(games),
        "n_dev_train_games": len(dev_train),
        "n_holdout_games": len(hold),
        "dev_train_last_end_utc": dev_train[-1]["end"],
        "holdout_first_end_utc": hold[0]["end"],
        "holdout_last_end_utc": hold[-1]["end"],
        "mean_home_final": sum(g["final"][0] for g in games) / len(games),
        "mean_away_final": sum(g["final"][1] for g in games) / len(games),
        "home_win_rate": sum(g["final"][0] > g["final"][1] for g in games) / len(games),
        "neutral_site_games": sum(g["neutral"] for g in games),
        "ot_games": sum(g["nper"] > REG_PERIODS for g in games),
    }
    (HERE / "results/fit_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    json.dump(
        {"dev_train": [g["id"] for g in dev_train], "holdout": [g["id"] for g in hold]},
        open(HERE / "results/dev_split.json", "w"),
    )
    print(json.dumps(summary, indent=2))
    return games, dev_train, hold, devfit


if __name__ == "__main__":
    main()
