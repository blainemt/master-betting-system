"""Score the frozen R1464 NBA game-winner candidate on 2026-27 DK closes.

Read-only DB access. Paper only. Register the look before calling main().
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from models.nba_situ.geo import CITY, HOME, miles  # noqa: E402

SAMPLE_ID = "NBA-R1464-2026-27-DK-CLOSE-HOME-WIN"
FAMILY_ID = "nba|game_winner|elo_form_rest_travel_oppadj"
LEDGER = ROOT / "research/codex_manager/look_ledger/NBA_GAMEWIN_R1464_202627_LOOK.jsonl"
NAME_TO_ABBR = {
    "Atlanta Hawks": "ATL",
    "Boston Celtics": "BOS",
    "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA",
    "Chicago Bulls": "CHI",
    "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL",
    "Denver Nuggets": "DEN",
    "Detroit Pistons": "DET",
    "Golden State Warriors": "GS",
    "Houston Rockets": "HOU",
    "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC",
    "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA",
    "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO",
    "New York Knicks": "NY",
    "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL",
    "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR",
    "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR",
    "Utah Jazz": "UTAH",
    "Washington Wizards": "WSH",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def connect_ro(path: Path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)


def american_to_implied(a: float) -> float:
    return 100.0 / (a + 100.0) if a > 0 else -a / (-a + 100.0)


def holm(ps):
    result = [1.0] * len(ps)
    cur = 0.0
    for rank, i in enumerate(sorted(range(len(ps)), key=lambda k: ps[k])):
        cur = max(cur, min(1.0, (len(ps) - rank) * ps[i]))
        result[i] = cur
    return result


def scores(y, p):
    p = np.clip(np.asarray(p), 1e-9, 1e-9 and 1 or 1)  # placeholder, fixed below
    p = np.clip(np.asarray(p), 1e-9, 1 - 1e-9)
    y = np.asarray(y)
    return {
        "log_loss": float(np.mean(-y * np.log(p) - (1 - y) * np.log(1 - p))),
        "brier": float(np.mean((p - y) ** 2)),
    }


def bootstrap(d, rng, n, quantile):
    mean = float(np.mean(d))
    sims = np.empty(n)
    for i in range(n):
        sims[i] = np.mean(d[rng.integers(0, len(d), len(d))])
    p = float((1 + np.sum(np.abs(sims - mean) >= abs(mean))) / (n + 1))
    return mean, np.quantile(sims, [quantile, 1 - quantile]).tolist(), p


def load_venue_index():
    """ESPN scoreboard cache: event id -> (city, neutral, start_utc)."""
    out = {}
    sbdir = ROOT / "data/raw/nba_v2/scoreboard"
    if not sbdir.is_dir():
        return out
    for path in sorted(sbdir.glob("2026-*.json")):
        try:
            obj = json.loads(path.read_text())
        except Exception:
            continue
        for ev in obj.get("events") or []:
            eid = str(ev.get("id") or "")
            comps = ev.get("competitions") or [{}]
            c = comps[0] if comps else {}
            venue = c.get("venue") or {}
            city = (venue.get("address") or {}).get("city")
            start = c.get("startDate") or ev.get("date")
            out[eid] = {
                "city": city,
                "neutral": bool(c.get("neutralSite")),
                "start_utc": start,
            }
    return out


def resolve_city(team_abbr: str, venue_city: str | None, home_abbr: str, neutral: bool) -> str:
    if venue_city:
        if team_abbr == "LAC" and venue_city == "Los Angeles" and not neutral:
            return HOME["LAC"]
        if venue_city in CITY:
            return venue_city
    if not neutral:
        return HOME[team_abbr]
    # Neutral with unknown/unmapped venue: still use scheduled home city as location.
    return HOME[home_abbr]


def load_closes_and_results():
    con = connect_ro(ROOT / "data/game_lines.db")
    con.row_factory = sqlite3.Row
    events = {
        r["event_key"]: dict(r)
        for r in con.execute("SELECT * FROM game_events WHERE sport='NBA'")
    }
    results = {
        r["event_key"]: dict(r)
        for r in con.execute(
            "SELECT * FROM game_results WHERE sport='NBA' AND home_score IS NOT NULL AND away_score IS NOT NULL"
        )
    }
    rows = list(
        con.execute(
            """
            SELECT event_key, home, away, game_date, home_price, away_price, notes, fetched_at, is_close, closing_status
            FROM game_lines
            WHERE sport='NBA' AND market='moneyline'
              AND home_price IS NOT NULL AND away_price IS NOT NULL
            """
        )
    )
    con.close()
    best = {}
    for r in rows:
        try:
            notes = json.loads(r["notes"] or "{}")
        except Exception:
            notes = {}
        pri = 1 if notes.get("espn_field") == "close" else 0
        fa = r["fetched_at"] or ""
        cur = best.get(r["event_key"])
        if cur is None or (pri, fa) > (cur[0], cur[1]):
            best[r["event_key"]] = (pri, fa, dict(r), notes)
    closes = {}
    for ek, (pri, fa, r, notes) in best.items():
        res = results.get(ek)
        if not res:
            continue
        hs, aws = float(res["home_score"]), float(res["away_score"])
        if hs == aws:
            continue
        ev = events.get(ek, {})
        hp, ap = float(r["home_price"]), float(r["away_price"])
        ph = american_to_implied(hp) / (american_to_implied(hp) + american_to_implied(ap))
        closes[ek] = {
            "event_key": ek,
            "gid": str(ev.get("source_event_id") or ek),
            "date": r["game_date"],
            "home_name": r["home"],
            "away_name": r["away"],
            "home": NAME_TO_ABBR[r["home"]],
            "away": NAME_TO_ABBR[r["away"]],
            "y": 1 if hs > aws else 0,
            "home_score": hs,
            "away_score": aws,
            "dk_p_home": ph,
            "espn_close_field": pri == 1,
            "start_utc": notes.get("start_utc"),
            "fetched_at": fa,
            "closing_status": r["closing_status"],
        }
    return closes, events, results


def build_202627_team_games(events, results, venues):
    """Team-game rows for 2026-27 (Oct 21+), plus reuse of pickle Oct 20 openers later."""
    rows = []
    for ev in events.values():
        ek = ev["event_key"]
        res = results.get(ek)
        if not res:
            continue
        hs, aws = res["home_score"], res["away_score"]
        if hs is None or aws is None or hs == aws:
            continue
        date = ev["game_date"]
        if date < "2026-10-21":
            continue
        home = NAME_TO_ABBR[ev["home"]]
        away = NAME_TO_ABBR[ev["away"]]
        gid = str(ev["source_event_id"])
        info = venues.get(gid, {})
        neutral = int(bool(info.get("neutral")))
        home_city = resolve_city(home, info.get("city"), home, bool(neutral))
        away_city = home_city  # both teams play at the same venue
        rows.append(
            {
                "gid": gid,
                "event_key": ek,
                "date": date,
                "season": 2026,
                "team": home,
                "opp": away,
                "home": 1,
                "neutral": neutral,
                "city": home_city,
                "pts": float(hs),
                "opp_pts": float(aws),
            }
        )
        rows.append(
            {
                "gid": gid,
                "event_key": ek,
                "date": date,
                "season": 2026,
                "team": away,
                "opp": home,
                "home": 0,
                "neutral": neutral,
                "city": away_city,
                "pts": float(aws),
                "opp_pts": float(hs),
            }
        )
    return pd.DataFrame(rows)


def attach_rest_travel(hist_season, new_rows):
    """Compute rest/b2b/travel within season 2026, including pickle Oct 20 games as priors."""
    prior = hist_season[hist_season.season == 2026][
        ["gid", "team", "date", "city", "home", "neutral", "pts", "opp_pts", "opp"]
    ].copy()
    prior["source"] = "pkl"
    new = new_rows.copy()
    new["source"] = "gl"
    both = pd.concat([prior, new], ignore_index=True)
    both["date"] = both["date"].astype(str)
    both = both.sort_values(["team", "date", "gid"])
    rest_days = []
    b2b = []
    travel = []
    prev_city = []
    for team, g in both.groupby("team", sort=False):
        last_date = None
        last_city = None
        for r in g.itertuples():
            if last_date is None:
                rest_days.append(np.nan)
                b2b.append(0)
                travel.append(np.nan)
                prev_city.append(None)
            else:
                gap = (pd.Timestamp(r.date) - pd.Timestamp(last_date)).days
                rd = gap - 1
                rest_days.append(float(rd))
                b2b.append(int(rd == 0))
                if last_city in CITY and r.city in CITY:
                    travel.append(float(miles(last_city, r.city)))
                else:
                    travel.append(np.nan)
                prev_city.append(last_city)
            last_date = r.date
            last_city = r.city
    both = both.copy()
    both["rest_days"] = rest_days
    both["b2b"] = b2b
    both["travel_miles"] = travel
    both["prev_city"] = prev_city
    return both


def combined_team_games():
    pkl = pd.read_pickle(ROOT / "data/nba_factors/team_games.pkl")
    pkl = pkl.copy()
    pkl["date"] = pkl["date"].astype(str)
    # Historical archive used by R1462-R1464, plus the two 2026-10-20 openers already in the pickle.
    hist = pkl[pkl.date <= "2026-10-20"].copy()
    closes, events, results = load_closes_and_results()
    venues = load_venue_index()
    new = build_202627_team_games(events, results, venues)
    both = attach_rest_travel(hist, new)
    # For feature construction we need the historical rows (all seasons) plus 2026-27 new rows.
    hist_keep = hist[
        [
            "gid",
            "team",
            "date",
            "season",
            "home",
            "neutral",
            "city",
            "pts",
            "opp_pts",
            "opp",
            "rest_days",
            "b2b",
            "travel_miles",
        ]
    ].copy()
    hist_keep["event_key"] = None
    hist_keep["source"] = "pkl"
    new_keep = both[both.source == "gl"][
        [
            "gid",
            "team",
            "date",
            "season",
            "home",
            "neutral",
            "city",
            "pts",
            "opp_pts",
            "opp",
            "rest_days",
            "b2b",
            "travel_miles",
            "event_key",
            "source",
        ]
    ].copy()
    # Also replace 2026 season rows in hist with rest-adjusted combined 2026 pkl rows (Oct 20 unchanged).
    df = pd.concat([hist_keep, new_keep], ignore_index=True)
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    return df, closes, venues


def make_features(df):
    """Frozen R1464 feature constructor, date window extended through 2026-27."""
    df = df[(df.date >= "2023-10-24") & (df.date <= "2026-12-04")].copy()
    # Import the R1462 helper only to share holm/scores if needed; features are inlined from R1464.
    neutral = df.neutral.eq(1)
    nominal = neutral & df.team.eq(df.groupby("gid").team.transform("min"))
    home_mask = (df.home.eq(1) & ~neutral) | nominal
    homes = df[home_mask].copy()
    away = df[~home_mask][["gid", "team", "rest_days", "b2b", "travel_miles"]].rename(
        columns={
            "team": "away_team",
            "rest_days": "away_rest",
            "b2b": "away_b2b",
            "travel_miles": "away_travel",
        }
    )
    games = homes.merge(away, on="gid", validate="one_to_one").sort_values(["date", "gid"])
    if games.gid.duplicated().any():
        raise ValueError("duplicate gid after home/away merge")
    # event_key from the home row if present
    elo = collections.defaultdict(lambda: 1500.0)
    form = collections.defaultdict(lambda: collections.deque(maxlen=20))
    rows = []
    season = None
    by_prelim = []
    for date, day in games.groupby("date", sort=True):
        s = int(day.season.iloc[0])
        if day.season.nunique() != 1:
            raise ValueError(f"multiple seasons on {date}")
        if season is not None and s != season:
            for team in elo:
                elo[team] = 1500 + 0.75 * (elo[team] - 1500)
        season = s
        changes = collections.defaultdict(float)
        updates = []
        for r in day.itertuples():
            h, a = r.team, r.away_team
            edge = 0 if r.neutral else 65
            ep = float(expit(math.log(10) * (elo[h] - elo[a] + edge) / 400))
            # R1462 feature vector plus R1464 opponent-adjusted form appended later
            def rest(v):
                return 4.0 if pd.isna(v) else float(np.clip(v, 0, 7))

            def trav(v):
                return 0.0 if pd.isna(v) else float(v) / 1000

            def avg10(t, maxlen_note=10):
                # R1462 used form maxlen 10 for the unadjusted trailing-form feature.
                # R1464 inherited those inputs and added a separate 20-game adjusted form.
                # We keep a 10-game unadjusted deque? No: R1464 make_features only appends
                # the adjusted 20-game form and copies the rest of x from R1462's
                # features_and_labels, which has its own maxlen=10 form.
                # Here we compute both: unadj 10 from a dedicated deque, adj 20 from `form`.
                pass

            x_rest = [
                (elo[h] - elo[a]) / 100,
                None,  # placeholder for 10-game unadjusted form, filled below
                rest(r.rest_days),
                rest(r.away_rest),
                int(r.b2b),
                int(r.away_b2b),
                trav(r.travel_miles),
                trav(r.away_travel),
                int(pd.isna(r.travel_miles)),
                int(pd.isna(r.away_travel)),
                int(r.neutral),
            ]
            y = int(r.pts > r.opp_pts)
            if r.pts == r.opp_pts:
                raise ValueError(f"tie in features {r.gid}")
            adj = sum(form[h]) / (len(form[h]) + 5) - sum(form[a]) / (len(form[a]) + 5)
            rows.append(
                {
                    "gid": str(r.gid),
                    "event_key": getattr(r, "event_key", None),
                    "date": date,
                    "season": s,
                    "y": y,
                    "elo": ep,
                    "x_rest": x_rest,
                    "adj_form": adj,
                    "home_team": h,
                    "away_team": a,
                }
            )
            margin = float(r.pts - r.opp_pts)
            updates.append((h, margin + (elo[a] - 1500) / 28 - edge / 28))
            updates.append((a, -margin + (elo[h] - 1500) / 28 + edge / 28))
            d = 20 * (y - ep)
            changes[h] += d
            changes[a] -= d
            by_prelim.append((h, a, margin))
        for t, d in changes.items():
            elo[t] += d
        for t, value in updates:
            form[t].append(value)
    return rows, games


# The above make_features is incomplete because R1462 unadjusted form is a separate maxlen=10
# deque updated with raw margins. Implement a complete version used by main().


def make_features_r1464(df):
    df = df[(df.date >= "2023-10-24") & (df.date <= "2026-12-04")].copy()
    df["gid"] = df["gid"].astype(str)
    neutral = df.neutral.eq(1)
    nominal = neutral & df.team.eq(df.groupby("gid").team.transform("min"))
    home_mask = (df.home.eq(1) & ~neutral) | nominal
    homes = df[home_mask].copy()
    away = df[~home_mask][["gid", "team", "rest_days", "b2b", "travel_miles"]].rename(
        columns={
            "team": "away_team",
            "rest_days": "away_rest",
            "b2b": "away_b2b",
            "travel_miles": "away_travel",
        }
    )
    games = homes.merge(away, on="gid", validate="one_to_one").sort_values(["date", "gid"])
    if games.gid.duplicated().any():
        raise ValueError("duplicate gid")
    elo = collections.defaultdict(lambda: 1500.0)
    form10 = collections.defaultdict(lambda: collections.deque(maxlen=10))
    form20 = collections.defaultdict(lambda: collections.deque(maxlen=20))
    rows = []
    season = None

    def rest(v):
        return 4.0 if pd.isna(v) else float(np.clip(v, 0, 7))

    def trav(v):
        return 0.0 if pd.isna(v) else float(v) / 1000

    def avg(dq):
        return sum(dq) / (len(dq) + 5)

    for date, day in games.groupby("date", sort=True):
        s = int(day.season.iloc[0])
        if day.season.nunique() != 1:
            raise ValueError(f"multiple seasons on {date}")
        if season is not None and s != season:
            for team in elo:
                elo[team] = 1500 + 0.75 * (elo[team] - 1500)
        season = s
        changes = collections.defaultdict(float)
        updates20 = []
        updates10 = []
        for r in day.itertuples():
            h, a = r.team, r.away_team
            edge = 0 if r.neutral else 65
            ep = float(expit(math.log(10) * (elo[h] - elo[a] + edge) / 400))
            x = [
                (elo[h] - elo[a]) / 100,
                avg(form10[h]) - avg(form10[a]),
                rest(r.rest_days),
                rest(r.away_rest),
                int(r.b2b),
                int(r.away_b2b),
                trav(r.travel_miles),
                trav(r.away_travel),
                int(pd.isna(r.travel_miles)),
                int(pd.isna(r.away_travel)),
                int(r.neutral),
                avg(form20[h]) - avg(form20[a]),
            ]
            y = int(r.pts > r.opp_pts)
            if r.pts == r.opp_pts or not np.isfinite([*x, r.pts, r.opp_pts]).all():
                raise ValueError(f"invalid game {r.gid}")
            rows.append(
                {
                    "gid": str(r.gid),
                    "event_key": getattr(r, "event_key", None),
                    "date": str(date),
                    "season": s,
                    "y": y,
                    "elo": ep,
                    "x": x,
                    "home_team": h,
                    "away_team": a,
                }
            )
            margin = float(r.pts - r.opp_pts)
            updates20.append((h, margin + (elo[a] - 1500) / 28 - edge / 28))
            updates20.append((a, -margin + (elo[h] - 1500) / 28 + edge / 28))
            updates10.append((h, margin))
            updates10.append((a, -margin))
            d = 20 * (y - ep)
            changes[h] += d
            changes[a] -= d
        for t, d in changes.items():
            elo[t] += d
        for t, value in updates20:
            form20[t].append(value)
        for t, value in updates10:
            form10[t].append(value)
    return rows


def register_look():
    prereg = HERE / "PREREG.md"
    rec = {
        "family": FAMILY_ID,
        "family_note": "NBA game-winner family already has 18 historical looks (R1462-R1479); this is the one authorized remaining look, on the unexposed 2026-27 DK-close sample, then the family is CLOSED.",
        "look_index": 1,
        "sample_look_index": 1,
        "family_looks_before": 18,
        "max_looks_per_family": 3,
        "note": "Registered before scoring. Frozen R1464 candidate, no new features, coefficients refit only on earlier dates. Do not open another NBA game-winner window after this look.",
        "prereg_path": str(prereg.relative_to(ROOT)),
        "prereg_sha256": sha256_file(prereg),
        "registered_at_utc": datetime.now(timezone.utc).isoformat(),
        "sample_id": SAMPLE_ID,
        "status": "REGISTERED_BEFORE_SCORE",
    }
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    if LEDGER.exists() and "REGISTERED_BEFORE_SCORE" in LEDGER.read_text():
        print(f"look already registered in {LEDGER}")
        return rec
    with LEDGER.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print("registered", LEDGER)
    return rec


def main():
    df, closes, venues = combined_team_games()
    rows = make_features_r1464(df)
    x = np.array([r["x"] for r in rows])
    y = np.array([r["y"] for r in rows])
    dates = np.array([r["date"] for r in rows])
    predicted = []
    for date in sorted(set(dates)):
        tr = np.flatnonzero(dates < date)
        te = np.flatnonzero(dates == date)
        if len(tr) < 500:
            continue
        mod = make_pipeline(
            StandardScaler(),
            LogisticRegression(C=1, max_iter=1000, solver="lbfgs"),
        )
        mod.fit(x[tr], y[tr])
        for i, p in zip(te, mod.predict_proba(x[te])[:, 1]):
            rec = {
                "gid": rows[i]["gid"],
                "event_key": rows[i]["event_key"],
                "date": date,
                "season": rows[i]["season"],
                "y": int(y[i]),
                "elo": rows[i]["elo"],
                "candidate": float(p),
                "home_team": rows[i]["home_team"],
                "away_team": rows[i]["away_team"],
            }
            predicted.append(rec)
    pred = pd.DataFrame(predicted)
    # Score only 2026-27 games that have a de-vigged DK close and a decided result.
    close_df = pd.DataFrame(closes.values())
    scored = pred.merge(close_df, on="gid", how="inner", suffixes=("", "_c"))
    if scored.empty:
        # try event_key merge if gid missed
        close_df2 = close_df.rename(columns={"gid": "close_gid"})
        scored = pred.merge(close_df2, left_on="event_key", right_on="event_key", how="inner")
    # Keep regular-season 2026-27 (from Oct 21, or any close in the 310-game sample).
    scored = scored[scored.date >= "2026-10-21"].copy()
    # Frozen R1464 orients neutral sites toward the alphabetically first team
    # (same as the historical constructor). DK closes are quoted on the
    # scheduled home. Flip model/Elo/label to the listed-home side so the
    # market comparison is like-for-like. Regular home games are unchanged.
    if "home" in scored.columns:
        flip = scored.home_team != scored.home
        if flip.any():
            scored.loc[flip, "candidate"] = 1.0 - scored.loc[flip, "candidate"]
            scored.loc[flip, "elo"] = 1.0 - scored.loc[flip, "elo"]
            scored.loc[flip, "y"] = 1 - scored.loc[flip, "y"]
            # keep listed-home names in the output
            scored.loc[flip, "home_team"] = scored.loc[flip, "home"]
            scored.loc[flip, "away_team"] = scored.loc[flip, "away"]
    if "y_c" in scored.columns:
        mismatch = scored[scored.y != scored.y_c]
        if len(mismatch):
            raise ValueError(f"label mismatch on {len(mismatch)} games: {mismatch.gid.tolist()}")
    n = len(scored)
    if n < 200:
        raise ValueError(f"too few scored games: {n}; close n={len(close_df)} pred n={len(pred)}")
    yy = scored.y.to_numpy()
    pc = scored.candidate.to_numpy()
    pe = scored.elo.to_numpy()
    pm = scored.dk_p_home.to_numpy()
    sc_c, sc_e, sc_m = scores(yy, pc), scores(yy, pe), scores(yy, pm)

    def loss_pair(p):
        p = np.clip(p, 1e-9, 1 - 1e-9)
        return -yy * np.log(p) - (1 - yy) * np.log(1 - p), (p - yy) ** 2

    lc, bc = loss_pair(pc)
    le, be = loss_pair(pe)
    lm, bm = loss_pair(pm)
    rng = np.random.default_rng(202627)
    # Holm over the two declared primary comparisons (log loss vs Elo, log loss vs DK).
    # Intervals use Bonferroni 1-0.05/2 percentile limits.
    out = {}
    raw_ps = []
    for name, d in [
        ("candidate_minus_elo_log_loss", lc - le),
        ("candidate_minus_dk_log_loss", lc - lm),
    ]:
        mean, ci, p = bootstrap(d, rng, 10000, 0.05 / (2 * 2))
        out[name] = {"difference": mean, "simultaneous95_bonferroni": ci}
        raw_ps.append(p)
    adj = holm(raw_ps)
    for entry, p in zip(out.values(), adj):
        entry["holm_p_2_tests"] = p
        entry["raw_bootstrap_p"] = None  # filled below
    for entry, p in zip(out.values(), raw_ps):
        entry["raw_bootstrap_p"] = p

    # Descriptive Brier diffs, not in the Holm family.
    brier_desc = {}
    rng2 = np.random.default_rng(202627 + 1)
    for name, d in [
        ("candidate_minus_elo_brier", bc - be),
        ("candidate_minus_dk_brier", bc - bm),
    ]:
        mean, ci, p = bootstrap(d, rng2, 10000, 0.025)
        brier_desc[name] = {"difference": mean, "ci95_descriptive": ci, "raw_bootstrap_p": p}

    delta = np.abs(pc - pm)
    disagree = delta >= 0.05
    disagree_hit = None
    if disagree.any():
        # When model and market disagree by >=5pp, candidate hit rate on the home-win label,
        # and also whether the side the candidate prefers won.
        prefer_home = pc >= 0.5
        model_side_hit = ((prefer_home & (yy == 1)) | (~prefer_home & (yy == 0)))[disagree]
        disagree_hit = {
            "n": int(disagree.sum()),
            "candidate_home_hit_rate": float(yy[disagree].mean()),
            "candidate_mean_p": float(pc[disagree].mean()),
            "dk_mean_p": float(pm[disagree].mean()),
            "candidate_preferred_side_hit_rate": float(model_side_hit.mean()),
        }

    dk_ll_close_field = int(scored.espn_close_field.sum()) if "espn_close_field" in scored.columns else None
    result = {
        "scope": "frozen R1464 candidate scored on unexposed 2026-27 DK-close sample; NBA game-winner family CLOSED after this look",
        "sample_id": SAMPLE_ID,
        "family_id": FAMILY_ID,
        "n_games": int(n),
        "n_espn_close_field": dk_ll_close_field,
        "date_min": str(scored.date.min()),
        "date_max": str(scored.date.max()),
        "scores": {"candidate": sc_c, "elo": sc_e, "dk_close": sc_m},
        "comparisons": out,
        "brier_descriptive": brier_desc,
        "disagreement_ge_5pp": disagree_hit,
        "promotion": "NO",
        "pass_bar": "candidate minus DK log loss < 0 with CI excluding 0 after Holm",
        "passed": bool(
            out["candidate_minus_dk_log_loss"]["difference"] < 0
            and out["candidate_minus_dk_log_loss"]["simultaneous95_bonferroni"][1] < 0
        ),
        "market_benchmark_blindspots": {"n": 310, "log_loss": 0.59929, "brier": 0.20728},
        "bootstrap_games": 10000,
        "seed": 202627,
        "closing_status_note": "game_lines closing_status is retrospective_close_timing_unverified; close timing is a separate check",
        "paper_roi": "unavailable: no Kalshi NBA game-line asks joined",
    }
    # Calibration descriptive
    pp = np.r_[pc, 1 - pc]
    target = np.r_[yy, 1 - yy]
    bins = {}
    for lo, hi in [(0.7, 0.8), (0.8, 0.9)]:
        m = (pp >= lo) & (pp < hi)
        bins[f"{lo}-{hi}"] = {
            "n": int(m.sum()),
            "mean_p": float(pp[m].mean()) if m.any() else None,
            "hits": int(target[m].sum()),
            "hit_rate": float(target[m].mean()) if m.any() else None,
        }
    result["calibration_descriptive"] = bins

    scored_out = scored[
        [
            c
            for c in [
                "gid",
                "event_key",
                "date",
                "home_team",
                "away_team",
                "y",
                "elo",
                "candidate",
                "dk_p_home",
                "espn_close_field",
            ]
            if c in scored.columns
        ]
    ].copy()
    scored_out.to_csv(HERE / "predictions.csv", index=False)
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")

    scored_rec = {
        "comparisons": out,
        "brier_descriptive": brier_desc,
        "look_index": 1,
        "n_games": int(n),
        "note": "Family CLOSED. No further NBA game-winner historical replays or new windows.",
        "report": str((HERE / "REPORT.md").relative_to(ROOT)),
        "results_sha256": sha256_file(HERE / "results.json"),
        "sample_id": SAMPLE_ID,
        "family": FAMILY_ID,
        "scores": result["scores"],
        "passed": result["passed"],
        "status": "SCORED_AND_FAMILY_CLOSED",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    with LEDGER.open("a") as f:
        f.write(json.dumps(scored_rec) + "\n")
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--register-only":
        register_look()
    else:
        register_look()
        main()
