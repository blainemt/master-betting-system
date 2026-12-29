#!/usr/bin/env python3
"""CLA-218 prototype: NFL-02 directional overthrows vs underthrows (SHADOW ONLY).

Research prototype. Reads nflverse play-by-play CSV(.gz) files and, optionally, a
charted miss-direction label file. Writes as-of quarterback features, a shadow
JSONL for the parlay builder / Dabble 16-leg builder / pre-bet audit, and a
chronological walk-forward evaluation. It never opens a database, never calls a
trading API and never changes a leg probability (PROMOTED is a constant False).

Three information tiers, best first:
  charted   - a label file marks each aimed pass over / under / wide / accurate
              (catalog NFL-02 definition). None exists on disk today.
  text      - the official play description says "overthrown" / "underthrown".
              11 plays in 2023-2026, so informational counts only.
  twin_only - no direction labels. A play-level "touch twin" is computed instead:
              incompletions nobody touched (long/wide-like) versus incompletions a
              defender got a hand on plus interceptions (short/inside-like).
              The twin is NOT a measured direction and its fidelity is unverified.

Usage:
  python3 overthrow_underthrow.py build    --pbp A.csv.gz B.csv.gz --out feats.jsonl
  python3 overthrow_underthrow.py shadow   --pbp ... --games nfl_games.csv --out shadow.jsonl
  python3 overthrow_underthrow.py backtest --pbp ... --legs legs_all.jsonl --out wf.json
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

SCHEMA_VERSION = "cla218.nfl02.v2"  # v2 adds starter_source, prev_game_qb_id, starter_changed
PROMOTED = False  # hard constant: this prototype may not move a probability

DIR_BUCKETS = ("short", "inter", "deep")       # 0-9, 10-19, 20+ air yards
SHRINK_K = {"short": 100.0, "inter": 60.0, "deep": 40.0}  # prior attempts per bucket
WINDOW_GAMES = 10       # quarterback's last N qualifying games
MIN_GAME_ATT = 10       # a game qualifies with this many aimed attempts
MIN_WINDOW_ATT = 150    # below this the row is NO_HISTORY and every feature is null
MIN_CHARTED_ATT = 60    # labelled aimed attempts in the window to call the tier charted
HIT_K = 30.0            # shrink for the under-pressure (qb_hit) miss rate
FLAG_PCT = (0.10, 0.90)  # as-of percentile cuts for the informational profile flags
MIN_FLAG_HISTORY = 200  # prior team-games needed before a profile flag can be set

MISS_LABELS = ("over", "under", "wide", "accurate", "throwaway", "batted", "drop", "unknown")
STATUSES = ("OK_CHARTED", "OK_TWIN_ONLY", "NO_HISTORY", "NO_PRIOR_GAME")
STARTER_SOURCES = ("listed", "prev_game", "none")
TIERS = ("charted", "text", "twin_only", "none")

PBP_COLS = [
    "game_id", "play_id", "season", "week", "game_date", "posteam", "desc", "play_type",
    "sack", "qb_spike", "two_point_attempt", "complete_pass", "incomplete_pass",
    "interception", "qb_hit", "air_yards", "passer_player_id", "passer_player_name",
    "pass_defense_1_player_id",
]

_RE_OVER = re.compile(r"\boverthr(?:own|ew|ows?)\b", re.I)
_RE_UNDER = re.compile(r"\bunderthr(?:own|ew|ows?)\b", re.I)
_RE_AWAY = re.compile(r"\bthrown away\b|\bthrows? (?:it |the ball )?away\b", re.I)


# --------------------------------------------------------------------------- #
# Play-level primitives
# --------------------------------------------------------------------------- #
def depth_bucket(air_yards):
    """Air-yard bucket. behind: < 0, short: 0-9, inter: 10-19, deep: 20+. NaN -> None."""
    if air_yards is None:
        return None
    try:
        a = float(air_yards)
    except (TypeError, ValueError):
        return None
    if math.isnan(a):
        return None
    if a < 0:
        return "behind"
    if a < 10:
        return "short"
    if a < 20:
        return "inter"
    return "deep"


def text_label(desc):
    """Direction stated in the official play description, else None."""
    if not isinstance(desc, str) or not desc:
        return None
    if _RE_OVER.search(desc):
        return "over"
    if _RE_UNDER.search(desc):
        return "under"
    if _RE_AWAY.search(desc):
        return "throwaway"
    return None


def touch_class(complete, interception, pd_credit, qb_hit):
    """Proxy class of an aimed pass from fields that exist in every season.

    comp          completed
    int           intercepted (the ball reached a defender)
    inc_reach     incomplete, a defender is credited with a pass defensed
    inc_hit       incomplete, quarterback hit as he threw, nobody touched it
    inc_untouched incomplete, no defender touched it, quarterback not hit
    """
    if int(complete or 0) == 1:
        return "comp"
    if int(interception or 0) == 1:
        return "int"
    if bool(pd_credit):
        return "inc_reach"
    if int(qb_hit or 0) == 1:
        return "inc_hit"
    return "inc_untouched"


def load_pbp(paths):
    """Aimed pass attempts (no sacks, spikes, two-point tries, penalties) from nflverse files.

    Later files win on duplicate (game_id, play_id), so list the freshest file last.
    """
    frames = []
    for p in paths:
        head = pd.read_csv(p, nrows=0)
        use = [c for c in PBP_COLS if c in head.columns]
        d = pd.read_csv(p, usecols=use, low_memory=False)
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d = d.drop_duplicates(subset=["game_id", "play_id"], keep="last")
    for c in ("sack", "qb_spike", "two_point_attempt", "complete_pass", "incomplete_pass",
              "interception", "qb_hit"):
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0).astype(int)
    d = d[(d["play_type"] == "pass") & (d["sack"] == 0) & (d["qb_spike"] == 0)
          & (d["two_point_attempt"] == 0) & d["passer_player_id"].notna()
          & d["posteam"].notna()]
    d = d[(d["complete_pass"] + d["incomplete_pass"] + d["interception"]) >= 1]
    return d.reset_index(drop=True)


def load_direction_labels(path):
    """Charted label file (contract in the report, section 6).

    Required columns: game_id, play_id, miss_dir, provider, captured_at_utc.
    One row per charted AIMED pass, accurate passes included (miss_dir = accurate),
    so that the labelled denominator is known.
    """
    lab = pd.read_csv(path, dtype={"game_id": str})
    need = {"game_id", "play_id", "miss_dir", "provider", "captured_at_utc"}
    missing = need - set(lab.columns)
    if missing:
        raise ValueError(f"label file lacks columns: {sorted(missing)}")
    bad = sorted(set(lab["miss_dir"].astype(str)) - set(MISS_LABELS))
    if bad:
        raise ValueError(f"unknown miss_dir values: {bad}")
    if lab.duplicated(["game_id", "play_id"]).any():
        raise ValueError("duplicate (game_id, play_id) in label file")
    lab["play_id"] = lab["play_id"].astype(int)
    return lab


def build_play_table(pbp, labels=None):
    """Add bucket, touch class, text label and (if supplied) charted label to each play."""
    d = pbp.copy()
    d["t"] = d["season"].astype(int) * 100 + d["week"].astype(int)
    d["bucket"] = [depth_bucket(a) for a in d["air_yards"]]
    pdc = d["pass_defense_1_player_id"].notna() if "pass_defense_1_player_id" in d else False
    d["touch"] = [touch_class(c, i, p, h) for c, i, p, h in
                  zip(d["complete_pass"], d["interception"], pdc, d["qb_hit"])]
    d["text_dir"] = [text_label(x) for x in d["desc"]] if "desc" in d else None
    d["chart_dir"] = None
    if labels is not None and len(labels):
        m = labels.set_index(["game_id", "play_id"])["miss_dir"].to_dict()
        d["chart_dir"] = [m.get((g, int(p))) for g, p in zip(d["game_id"], d["play_id"])]
    return d


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #
def _count_cols():
    cols = ["att", "hit_att", "hit_miss", "text_over", "text_under", "text_away"]
    for b in DIR_BUCKETS:
        cols += [f"a_{b}", f"u_{b}", f"r_{b}", f"lab_{b}", f"over_{b}", f"under_{b}"]
    return cols


def qb_game_counts(plays):
    """One row per (passer, game) with the counts every feature is built from."""
    d = plays
    out = pd.DataFrame({
        "passer_player_id": d["passer_player_id"], "game_id": d["game_id"],
        "season": d["season"].astype(int), "week": d["week"].astype(int), "t": d["t"],
        "posteam": d["posteam"],
        "att": 1,
        "hit_att": (d["qb_hit"] == 1).astype(int),
        "hit_miss": ((d["qb_hit"] == 1) & (d["touch"] != "comp")).astype(int),
        "text_over": (d["text_dir"] == "over").astype(int),
        "text_under": (d["text_dir"] == "under").astype(int),
        "text_away": (d["text_dir"] == "throwaway").astype(int),
    })
    for b in DIR_BUCKETS:
        inb = d["bucket"] == b
        out[f"a_{b}"] = inb.astype(int)
        out[f"u_{b}"] = (inb & (d["touch"] == "inc_untouched")).astype(int)
        out[f"r_{b}"] = (inb & d["touch"].isin(["inc_reach", "int"])).astype(int)
        lab = inb & d["chart_dir"].notna() & ~d["chart_dir"].isin(["throwaway", "batted", "unknown"])
        out[f"lab_{b}"] = lab.astype(int)
        out[f"over_{b}"] = (lab & (d["chart_dir"] == "over")).astype(int)
        out[f"under_{b}"] = (lab & (d["chart_dir"] == "under")).astype(int)
    keys = ["passer_player_id", "game_id", "season", "week", "t", "posteam"]
    return out.groupby(keys, as_index=False)[_count_cols()].sum()


def team_games(qbg):
    """One row per team-game: primary passer and the expected starter (previous game's primary)."""
    idx = qbg.groupby(["game_id", "posteam"])["att"].idxmax()
    tg = qbg.loc[idx, ["game_id", "posteam", "season", "week", "t", "passer_player_id"]]
    tg = tg.rename(columns={"passer_player_id": "qb"}).sort_values(["posteam", "t"])
    tg["eqb"] = tg.groupby("posteam")["qb"].shift(1)
    return tg.reset_index(drop=True)


def league_priors_asof(qbg):
    """League rates from games strictly before each week code t (expanding, no look-ahead).

    Returns {t: {rate name: value or None}} for every t in the data plus a "_final" entry
    (all data) for scoring an upcoming slate.
    """
    cols = _count_cols()
    by_t = qbg.groupby("t")[cols].sum().sort_index()
    cum = by_t.cumsum()
    prior = cum.shift(1)

    def rates(row):
        if row is None or row.isna().all() or row["att"] <= 0:
            return None
        r = {}
        tot = sum(row[f"a_{b}"] for b in DIR_BUCKETS)
        for b in DIR_BUCKETS:
            a = row[f"a_{b}"]
            r[f"mu_u_{b}"] = (row[f"u_{b}"] / a) if a > 0 else None
            r[f"mu_r_{b}"] = (row[f"r_{b}"] / a) if a > 0 else None
            r[f"w_{b}"] = (a / tot) if tot > 0 else None
            la = row[f"lab_{b}"]
            r[f"mu_over_{b}"] = (row[f"over_{b}"] / la) if la >= 200 else None
            r[f"mu_under_{b}"] = (row[f"under_{b}"] / la) if la >= 200 else None
        r["mu_hit_miss"] = (row["hit_miss"] / row["hit_att"]) if row["hit_att"] > 0 else None
        r["n_att"] = float(row["att"])
        return r

    out = {int(t): rates(prior.loc[t]) for t in by_t.index}
    out["_final"] = rates(cum.iloc[-1]) if len(cum) else None
    return out


def _shrunk(x, n, mu, k):
    if mu is None:
        return None
    return (x + k * mu) / (n + k)


def window_features(qb_hist, t0, season0, prior):
    """Features for one quarterback as of week code t0 (uses games with t < t0 only).

    qb_hist: that passer's rows of qb_game_counts(). prior: league_priors_asof()[t0].
    Returns a dict; every feature is None when the window has under MIN_WINDOW_ATT attempts.
    """
    base = {"natt": 0, "n_games": 0, "direction_tier": "none"}
    names = ["hit_share", "hit_miss_rate", "dir_all", "over_minus_under_all"]
    for b in DIR_BUCKETS:
        names += [f"a_{b}", f"ou_{b}", f"ur_{b}", f"dir_{b}", f"lab_{b}",
                  f"over_rate_{b}", f"under_rate_{b}", f"over_minus_under_{b}"]
    names += ["text_over_n", "text_under_n", "text_throwaway_n"]
    for n in names:
        base[n] = None
    if qb_hist is None or len(qb_hist) == 0 or prior is None:
        return base
    h = qb_hist[(qb_hist["t"] < t0) & (qb_hist["season"] >= season0 - 1)
                & (qb_hist["att"] >= MIN_GAME_ATT)].sort_values("t").tail(WINDOW_GAMES)
    s = h[_count_cols()].sum()
    A = float(s["att"])
    base["natt"] = int(A)
    base["n_games"] = int(len(h))
    if A < MIN_WINDOW_ATT:
        return base
    base["direction_tier"] = "twin_only"
    base["hit_share"] = s["hit_att"] / A
    base["hit_miss_rate"] = _shrunk(s["hit_miss"], s["hit_att"], prior.get("mu_hit_miss"), HIT_K)
    base["text_over_n"] = int(s["text_over"])
    base["text_under_n"] = int(s["text_under"])
    base["text_throwaway_n"] = int(s["text_away"])
    if base["text_over_n"] + base["text_under_n"] > 0:
        base["direction_tier"] = "text"
    dir_all, w_all, omu_all, w_omu = 0.0, 0.0, 0.0, 0.0
    lab_total = 0.0
    for b in DIR_BUCKETS:
        a, k = float(s[f"a_{b}"]), SHRINK_K[b]
        mu_u, mu_r, w = prior.get(f"mu_u_{b}"), prior.get(f"mu_r_{b}"), prior.get(f"w_{b}")
        base[f"a_{b}"] = int(a)
        ou = _shrunk(s[f"u_{b}"], a, mu_u, k)
        ur = _shrunk(s[f"r_{b}"], a, mu_r, k)
        base[f"ou_{b}"], base[f"ur_{b}"] = ou, ur
        if ou and ur and mu_u and mu_r:
            # log relative-risk contrast: > 0 misses are relatively more untouched
            # (long/wide-like), < 0 relatively more reached or intercepted (short-like)
            d = math.log(ou / mu_u) - math.log(ur / mu_r)
            base[f"dir_{b}"] = d
            if w:
                dir_all += w * d
                w_all += w
        la = float(s[f"lab_{b}"])
        lab_total += la
        base[f"lab_{b}"] = int(la)
        mo, mn = prior.get(f"mu_over_{b}"), prior.get(f"mu_under_{b}")
        if la > 0 and mo is not None and mn is not None:
            o = _shrunk(s[f"over_{b}"], la, mo, k)
            n_ = _shrunk(s[f"under_{b}"], la, mn, k)
            base[f"over_rate_{b}"], base[f"under_rate_{b}"] = o, n_
            base[f"over_minus_under_{b}"] = o - n_
            if w:
                omu_all += w * (o - n_)
                w_omu += w
    base["dir_all"] = (dir_all / w_all) if w_all > 0 else None
    if lab_total >= MIN_CHARTED_ATT and w_omu > 0:
        base["direction_tier"] = "charted"
        base["over_minus_under_all"] = omu_all / w_omu
    else:
        for b in DIR_BUCKETS:  # too few labels: do not publish a charted rate
            base[f"over_rate_{b}"] = base[f"under_rate_{b}"] = base[f"over_minus_under_{b}"] = None
    return base


def asof_features(qbg, tg=None, priors=None):
    """As-of features for every team-game in the data (expected starter's window)."""
    tg = team_games(qbg) if tg is None else tg
    priors = league_priors_asof(qbg) if priors is None else priors
    hist = {pid: g for pid, g in qbg.groupby("passer_player_id")}
    rows = []
    for r in tg.itertuples(index=False):
        f = {"game_id": r.game_id, "team": r.posteam, "season": int(r.season),
             "week": int(r.week), "t": int(r.t),
             "expected_qb_id": (None if pd.isna(r.eqb) else r.eqb),
             "actual_qb_id": r.qb}
        if pd.isna(r.eqb):
            f.update(window_features(None, r.t, r.season, None))
        else:
            f.update(window_features(hist.get(r.eqb), int(r.t), int(r.season), priors.get(int(r.t))))
        rows.append(f)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Shadow output
# --------------------------------------------------------------------------- #
SHADOW_FIELDS = {
    "schema_version": str, "generated_at_utc": str, "sport": str, "game_id": str,
    "season": int, "week": int, "team": str, "opponent": (str, type(None)),
    "espn_event_id": (str, type(None)), "away_team": (str, type(None)),
    "home_team": (str, type(None)), "kalshi_teams": (str, type(None)),
    "gameday": (str, type(None)), "gametime_et": (str, type(None)),
    "kickoff_utc": (str, type(None)),
    "expected_qb_id": (str, type(None)), "expected_qb_name": (str, type(None)),
    "starter_source": str, "prev_game_qb_id": (str, type(None)),
    "starter_changed": (bool, type(None)),
    "asof_through_week_code": (int, type(None)), "status": str, "direction_tier": str,
    "window_attempts": int, "window_games": int, "features": dict, "flags": list,
    "applies_to": list, "promoted": bool, "action": str, "leg_adjust_pp": float,
    "max_stake_change_usd": float, "notes": str,
}
FEATURE_KEYS = (
    ["hit_share", "hit_miss_rate", "dir_all", "over_minus_under_all",
     "text_over_n", "text_under_n", "text_throwaway_n"]
    + [f"{p}_{b}" for b in DIR_BUCKETS
       for p in ("a", "ou", "ur", "dir", "lab", "over_rate", "under_rate", "over_minus_under")]
)
APPLIES_TO = ["qb_pass_yards", "qb_completions", "qb_interceptions", "qb_longest_completion",
              "wr_te_receptions", "wr_te_rec_yards", "wr_te_longest_reception"]


def _clean(v):
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else round(float(v), 5)
    return v


KALSHI_TEAM = {"JAX": "JAC", "LA": "LAR"}  # nflverse -> Kalshi codes that differ (per CLA-128)


def _game_keys(game):
    """Join keys the consumers already use: ESPN event id and the Kalshi away+home team string."""
    g = game or {}

    def s(v):
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return None
        return str(int(v)) if isinstance(v, (float, np.floating, np.integer)) else str(v)

    away, home = s(g.get("away_team")), s(g.get("home_team"))
    kal = (KALSHI_TEAM.get(away, away) + KALSHI_TEAM.get(home, home)) if away and home else None
    ko = kickoff_utc(s(g.get("gameday")), s(g.get("gametime")))
    return {"espn_event_id": s(g.get("espn")), "away_team": away, "home_team": home,
            "kalshi_teams": kal, "gameday": s(g.get("gameday")), "gametime_et": s(g.get("gametime")),
            "kickoff_utc": ko.strftime("%Y-%m-%dT%H:%M:%SZ") if ko else None}


def kickoff_utc(gameday, gametime_et):
    """nflverse gameday + gametime (US Eastern) as an aware UTC datetime, else None."""
    try:
        from datetime import datetime, timezone
        from zoneinfo import ZoneInfo
        d = datetime.strptime(f"{gameday} {gametime_et}", "%Y-%m-%d %H:%M")
        return d.replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
    except Exception:
        return None


def make_shadow_row(feat, generated_at_utc, opponent=None, qb_name=None,
                    asof_through=None, flag_cuts=None, game=None,
                    starter_source=None, prev_game_qb_id=None):
    """Turn one as-of feature dict into a shadow row. Never sets an action.

    expected_qb_id is the quarterback the features describe. starter_source says where that
    name came from: "listed" (the schedule file names a starter for a game not yet kicked
    off) or "prev_game" (the team's previous primary passer). prev_game_qb_id keeps the
    previous primary passer so a consumer can see a quarterback change.
    """
    tier = feat.get("direction_tier", "none")
    eqb = feat.get("expected_qb_id")
    if eqb is not None and not isinstance(eqb, str):   # NaN from a DataFrame round trip
        eqb = None
    if prev_game_qb_id is not None and not isinstance(prev_game_qb_id, str):
        prev_game_qb_id = None
    if starter_source is None:
        starter_source = "prev_game" if eqb is not None else "none"
    if eqb is None:
        starter_source = "none"
    if starter_source == "prev_game" and prev_game_qb_id is None:
        prev_game_qb_id = eqb
    starter_changed = (None if eqb is None or prev_game_qb_id is None
                       else bool(eqb != prev_game_qb_id))
    feat = dict(feat, expected_qb_id=eqb)
    if eqb is None:
        status = "NO_PRIOR_GAME"
    elif tier == "none":
        status = "NO_HISTORY"
    elif tier == "charted":
        status = "OK_CHARTED"
    else:
        status = "OK_TWIN_ONLY"
    flags = []
    d = feat.get("dir_deep")
    if flag_cuts and d is not None:
        lo, hi = flag_cuts
        if lo is not None and d <= lo:
            flags.append("TWIN_SHORT_MISS_PROFILE_DEEP")
        if hi is not None and d >= hi:
            flags.append("TWIN_LONG_MISS_PROFILE_DEEP")
    if status == "OK_CHARTED":
        o = feat.get("over_minus_under_deep")
        if o is not None:
            flags.append("CHARTED_OVER_LEAN_DEEP" if o > 0 else "CHARTED_UNDER_LEAN_DEEP")
    row = {
        "schema_version": SCHEMA_VERSION, "generated_at_utc": generated_at_utc, "sport": "NFL",
        "game_id": str(feat["game_id"]), "season": int(feat["season"]), "week": int(feat["week"]),
        "team": str(feat["team"]), "opponent": opponent, **_game_keys(game),
        "expected_qb_id": feat.get("expected_qb_id"), "expected_qb_name": qb_name,
        "starter_source": starter_source, "prev_game_qb_id": prev_game_qb_id,
        "starter_changed": starter_changed,
        "asof_through_week_code": asof_through, "status": status, "direction_tier": tier,
        "window_attempts": int(feat.get("natt") or 0), "window_games": int(feat.get("n_games") or 0),
        "features": {k: _clean(feat.get(k)) for k in FEATURE_KEYS},
        "flags": flags, "applies_to": list(APPLIES_TO),
        "promoted": PROMOTED, "action": "NONE", "leg_adjust_pp": 0.0,
        "max_stake_change_usd": 0.0,
        "notes": ("shadow only; twin is not a measured miss direction" if tier != "charted"
                  else "shadow only; charted labels present, not yet validated"),
    }
    validate_shadow_row(row)
    return row


def validate_shadow_row(row):
    """Raise ValueError unless the row honours the schema and the shadow-only invariants."""
    for k, typ in SHADOW_FIELDS.items():
        if k not in row:
            raise ValueError(f"missing field {k}")
        if not isinstance(row[k], typ) or (typ is int and isinstance(row[k], bool)):
            raise ValueError(f"field {k} has type {type(row[k]).__name__}")
    extra = set(row) - set(SHADOW_FIELDS)
    if extra:
        raise ValueError(f"unexpected fields {sorted(extra)}")
    if row["schema_version"] != SCHEMA_VERSION or row["sport"] != "NFL":
        raise ValueError("wrong schema_version or sport")
    if row["status"] not in STATUSES or row["direction_tier"] not in TIERS:
        raise ValueError("unknown status or tier")
    if row["starter_source"] not in STARTER_SOURCES:
        raise ValueError("unknown starter_source")
    if (row["starter_source"] == "none") != (row["expected_qb_id"] is None):
        raise ValueError("starter_source none must go with a null expected_qb_id")
    if set(row["features"]) != set(FEATURE_KEYS):
        raise ValueError("feature keys differ from FEATURE_KEYS")
    if row["promoted"] is not False or row["action"] != "NONE":
        raise ValueError("prototype rows must be promoted=false, action=NONE")
    if row["leg_adjust_pp"] != 0.0 or row["max_stake_change_usd"] != 0.0:
        raise ValueError("prototype rows may not adjust a probability or a stake")
    if row["direction_tier"] != "charted":
        for b in DIR_BUCKETS:
            if row["features"][f"over_rate_{b}"] is not None:
                raise ValueError("charted rates published without the charted tier")
    if row["status"] in ("NO_HISTORY", "NO_PRIOR_GAME") and row["flags"]:
        raise ValueError("flags set on a row with no history")
    return True


def expanding_flag_cuts(feats, t0):
    """10th/90th percentile of dir_deep over team-games strictly before t0."""
    v = feats.loc[(feats["t"] < t0) & feats["dir_deep"].notna(), "dir_deep"].astype(float)
    if len(v) < MIN_FLAG_HISTORY:
        return (None, None)
    return (float(np.quantile(v, FLAG_PCT[0])), float(np.quantile(v, FLAG_PCT[1])))


def upcoming_shadow(qbg, feats, games_csv, generated_at_utc, names=None):
    """Shadow rows for scheduled games that are not yet in the play-by-play."""
    g = pd.read_csv(games_csv, low_memory=False)
    last_t = int(qbg["t"].max())
    season = last_t // 100
    g = g[(g["season"] == season) & (g["game_type"] == "REG")]
    done = set(qbg["game_id"])
    g = g[~g["game_id"].isin(done)]
    if not len(g):
        return []
    nxt = int(g["week"].min())
    g = g[g["week"] == nxt]
    t0 = season * 100 + nxt
    prior = league_priors_asof(qbg)["_final"]
    tg = team_games(qbg)
    last = tg.sort_values("t").groupby("posteam").tail(1).set_index("posteam")
    hist = {pid: x for pid, x in qbg.groupby("passer_player_id")}
    cuts = expanding_flag_cuts(feats, t0)
    rows = []
    from datetime import datetime, timezone
    gen = datetime.strptime(generated_at_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    for r in g.itertuples(index=False):
        ko = kickoff_utc(getattr(r, "gameday", None), getattr(r, "gametime", None))
        if ko is not None and ko <= gen:
            continue  # already kicked off: a pre-game row would be misleading
        for team, opp, side in ((r.home_team, r.away_team, "home"),
                                (r.away_team, r.home_team, "away")):
            prev = last["qb"].get(team)
            prev = prev if isinstance(prev, str) and prev else None
            # A starter named in the schedule file for a game that has not kicked off is
            # pre-game information; it replaces the previous-game rule when present.
            listed = getattr(r, f"{side}_qb_id", None)
            listed = listed if isinstance(listed, str) and listed else None
            eqb = listed or prev
            src = "listed" if listed else ("prev_game" if prev else "none")
            f = {"game_id": r.game_id, "team": team, "season": season, "week": nxt, "t": t0,
                 "expected_qb_id": eqb}
            f.update(window_features(hist.get(eqb) if eqb else None, t0, season, prior if eqb else None))
            team_last = int(last["t"].get(team)) if team in last.index else None
            name = (names or {}).get(eqb)
            if name is None and listed:
                nm = getattr(r, f"{side}_qb_name", None)
                name = nm if isinstance(nm, str) and nm else None
            rows.append(make_shadow_row(f, generated_at_utc, opponent=opp,
                                        qb_name=name, asof_through=team_last,
                                        flag_cuts=cuts, game=r._asdict(),
                                        starter_source=src, prev_game_qb_id=prev))
    return rows


# --------------------------------------------------------------------------- #
# Consumer side: how the parlay builder, the Dabble builder and the pre-bet audit read the file
# --------------------------------------------------------------------------- #
_RE_KALSHI_GAME = re.compile(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?([A-Z]+)$")  # as prebet_audit._lookup_game_state
GAME_SERIES = ("KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME")        # both teams' rows are returned
PASSING_GAME_SERIES = ("KXNFLPASSYDS", "KXNFLPASSCOMP", "KXNFLPASSINT", "KXNFLPASSTDS",
                       "KXNFLRECYDS", "KXNFLREC")                # families the feature bears on
ESPN_TEAM = {"WSH": "WAS", "LAR": "LA"}  # ESPN -> nflverse codes that differ (not checked on a live NFL slip)
CONTEXT_KEYS = ("schema_version", "generated_at_utc", "game_id", "team", "kickoff_utc",
                "expected_qb_id", "expected_qb_name", "starter_source", "starter_changed",
                "status", "direction_tier", "flags", "promoted", "action", "leg_adjust_pp",
                "max_stake_change_usd")
AUDIT_STATUS_CAP = "PASS"   # strongest audit status this feed may produce while PROMOTED is False


def load_shadow(path):
    """Read a shadow JSONL file. Every row is validated; one bad row rejects the whole file."""
    rows = []
    with open(path) as fh:
        for line in fh:
            if line.strip():
                r = json.loads(line)
                validate_shadow_row(r)
                rows.append(r)
    return rows


def index_shadow(rows):
    """Index rows by the three keys the consumers already hold."""
    idx = {"kalshi": {}, "espn": {}, "game_team": {}}
    for r in rows:
        idx["game_team"][(r["game_id"], r["team"])] = r
        if r["kalshi_teams"]:
            idx["kalshi"].setdefault(r["kalshi_teams"], {})[KALSHI_TEAM.get(r["team"], r["team"])] = r
        if r["espn_event_id"]:
            idx["espn"].setdefault(r["espn_event_id"], {})[r["team"]] = r
    return idx


def row_is_pregame(row, now_utc):
    """True when now_utc (ISO, Z) is at or after the row was built and before its kickoff."""
    from datetime import datetime
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    try:
        now = datetime.strptime(now_utc, fmt)
        return (datetime.strptime(row["generated_at_utc"], fmt) <= now
                < datetime.strptime(row["kickoff_utc"], fmt))
    except (TypeError, ValueError):
        return False


def _context(rows, scope, series, now_utc, applies=None):
    base = series[:-4] if series.endswith("PROT") else series
    out = {"feed": "nfl02_direction", "sport": "NFL", "scope": scope,
           "series": series, "is_prot": series.endswith("PROT"),
           "applies": (base in PASSING_GAME_SERIES) if applies is None else bool(applies),
           "audit_status_cap": AUDIT_STATUS_CAP, "teams": []}
    for r in rows:
        c = {k: r[k] for k in CONTEXT_KEYS}
        c["pregame"] = row_is_pregame(r, now_utc) if now_utc else None
        out["teams"].append(c)
    return out


def kalshi_leg_context(ticker, idx, now_utc=None):
    """Read-only context for one Kalshi NFL leg ticker, else None.

    Player props (KXNFL<STAT>[PROT]-<yymmmdd><AWAY><HOME>-<TEAM><PLAYER>-<line>) return the
    player's team row; spread, total and moneyline legs return both teams. The caller may log
    the result on the ticket or the audit receipt. It carries nothing that can change a leg.
    """
    parts = str(ticker).split("-")
    if len(parts) < 2 or not parts[0].startswith("KXNFL"):
        return None
    m = _RE_KALSHI_GAME.match(parts[1])
    by_team = idx["kalshi"].get(m.group(1)) if m else None
    if not by_team:
        return None
    tok = parts[2] if len(parts) > 2 else ""
    hits = sorted((c for c in by_team if tok.startswith(c)), key=len, reverse=True)
    if parts[0] in GAME_SERIES or not hits:
        return _context([by_team[c] for c in sorted(by_team)], "game", parts[0], now_utc)
    return _context([by_team[hits[0]]], "player_team", parts[0], now_utc)


DABBLE_PASSING_STATS = ("pass_yds", "receptions", "reception_yds")  # stat names seen on graded NFL slips


def dabble_leg_context(event_id, team, idx, stat=None, now_utc=None):
    """Read-only context for one Dabble leg keyed by ESPN event id and team code, else None."""
    by_team = idx["espn"].get(str(event_id))
    if not by_team:
        return None
    r = by_team.get(ESPN_TEAM.get(team, team))
    if not r:
        return None
    return _context([r], "player_team", "DABBLE", now_utc, applies=stat in DABBLE_PASSING_STATS)


def tag_legs(legs, feats):
    """Post-mortem: attach the as-of twin and its profile flag to graded legs.

    legs: DataFrame with game_id and team. The flag uses percentile cuts from team-games
    strictly before the leg's week, the same rule the shadow file uses.
    """
    cols = ["game_id", "team", "t", "expected_qb_id", "actual_qb_id", "direction_tier",
            "dir_deep", "ur_deep", "ou_deep", "dir_all"]
    j = legs.merge(feats[cols], on=["game_id", "team"], how="left")
    cuts, flag = {}, []
    for t, d in zip(j["t"], j["dir_deep"]):
        if pd.isna(t) or pd.isna(d):
            flag.append("no_twin")
            continue
        t = int(t)
        if t not in cuts:
            cuts[t] = expanding_flag_cuts(feats, t)
        lo, hi = cuts[t]
        flag.append("short_miss" if lo is not None and d <= lo
                    else "long_miss" if hi is not None and d >= hi else "unflagged")
    j["nfl02_flag"] = flag
    return j


# --------------------------------------------------------------------------- #
# Walk-forward evaluation
# --------------------------------------------------------------------------- #
def leg_family(cls):
    if "floor" in cls or cls == "p20|yes1":
        return "YES floors"
    if "ceil" in cls or cls.startswith("int") or cls == "p40|no2":
        return "NO ceilings"
    return "Right tail (not 90% legs)"


def _tercile(v, c1, c2):
    return np.where(v < c1, 0, np.where(v < c2, 1, 2))


def walk_forward(legs, feature, control="inacc", folds=(2024, 2025, 2026), shrink=200.0,
                 min_train=200):
    """Season-by-season additive-shift test of one feature on top of a control.

    legs: DataFrame with cls, s, w, y, <feature>, <control>. For test season S the model is
    fitted on seasons < S only: class base rate p0, a shrunk tercile shift for the control
    (-> pc), then a shrunk tercile shift of the residual for the feature (-> pf).
    """
    out = []
    L = legs[legs[feature].notna() & legs[control].notna()]
    for cls, G in L.groupby("cls"):
        for S in folds:
            tr, te = G[G["s"] < S], G[G["s"] == S]
            if len(te) == 0 or len(tr) < min_train:
                continue
            ytr = tr["y"].to_numpy(float)
            p0 = (ytr.sum() + 1.0) / (len(tr) + 2.0)
            c1, c2 = np.quantile(tr[control], [1 / 3, 2 / 3])
            cb_tr = _tercile(tr[control].to_numpy(float), c1, c2)
            cb_te = _tercile(te[control].to_numpy(float), c1, c2)
            sc = np.array([(ytr[cb_tr == b] - p0).sum() / ((cb_tr == b).sum() + shrink) for b in range(3)])
            pc_tr = np.clip(p0 + sc[cb_tr], 0.001, 0.999)
            pc_te = np.clip(p0 + sc[cb_te], 0.001, 0.999)
            f1, f2 = np.quantile(tr[feature], [1 / 3, 2 / 3])
            fb_tr = _tercile(tr[feature].to_numpy(float), f1, f2)
            fb_te = _tercile(te[feature].to_numpy(float), f1, f2)
            sf = np.array([(ytr[fb_tr == b] - pc_tr[fb_tr == b]).sum() / ((fb_tr == b).sum() + shrink)
                           for b in range(3)])
            pf_te = np.clip(pc_te + sf[fb_te], 0.001, 0.999)
            out.append(pd.DataFrame({"cls": cls, "fam": leg_family(cls), "s": S,
                                     "k": te["s"].to_numpy() * 100 + te["w"].to_numpy(),
                                     "y": te["y"].to_numpy(float), "p0": p0, "pc": pc_te,
                                     "pf": pf_te, "fb": fb_te}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def _cluster_se(d, k):
    """Standard error of mean(d) with clusters k (season-week)."""
    n, m = len(d), d.mean()
    g = pd.DataFrame({"d": d, "k": k}).groupby("k")["d"].agg(["sum", "count"])
    c = len(g)
    if c < 2:
        return float("nan")
    return float(np.sqrt(((g["sum"] - g["count"] * m) ** 2).sum() * c / (c - 1)) / n)


def summarize(rows):
    """Hit rate, mean prediction, Brier, clustered Brier change, tercile contrast, 90%+ table."""
    if not len(rows):
        return {"n": 0}
    y, pc, pf = rows["y"].to_numpy(), rows["pc"].to_numpy(), rows["pf"].to_numpy()
    d = (y - pf) ** 2 - (y - pc) ** 2
    se = _cluster_se(d, rows["k"].to_numpy())
    res = y - pc
    hi, lo = rows["fb"].to_numpy() == 2, rows["fb"].to_numpy() == 0
    con = res[hi].mean() - res[lo].mean() if hi.any() and lo.any() else float("nan")
    infl = np.where(hi, (res - res[hi].mean()) / max(hi.sum(), 1),
                    np.where(lo, -(res - res[lo].mean()) / max(lo.sum(), 1), 0.0))
    ck = pd.Series(infl).groupby(rows["k"].to_numpy()).sum()
    c = len(ck)
    se_con = float(np.sqrt((ck ** 2).sum() * c / (c - 1))) if c > 1 else float("nan")

    def rel(p, lo_p):
        m = p >= lo_p
        return {"n": int(m.sum()), "pred": round(float(p[m].mean()), 4) if m.any() else None,
                "hit": round(float(y[m].mean()), 4) if m.any() else None}

    fold = rows.assign(d=d).groupby("s")["d"].sum()
    return {
        "n": int(len(rows)), "clusters": int(rows["k"].nunique()), "hit": round(float(y.mean()), 4),
        "pred_control": round(float(pc.mean()), 4), "pred_feature": round(float(pf.mean()), 4),
        "brier_p0": round(float(((y - rows["p0"].to_numpy()) ** 2).mean()), 5),
        "brier_control": round(float(((y - pc) ** 2).mean()), 5),
        "brier_feature": round(float(((y - pf) ** 2).mean()), 5),
        "d_brier": round(float(d.mean()), 5),
        "d_brier_lo": round(float(d.mean() - 1.96 * se), 5),
        "d_brier_hi": round(float(d.mean() + 1.96 * se), 5),
        "folds_better": int((fold < 0).sum()), "folds": int(len(fold)),
        "resid_top_minus_bottom_tercile": round(float(con), 4),
        "contrast_lo": round(float(con - 1.96 * se_con), 4),
        "contrast_hi": round(float(con + 1.96 * se_con), 4),
        "ge90_control": rel(pc, 0.90), "ge90_feature": rel(pf, 0.90),
        "ge95_control": rel(pc, 0.95), "ge95_feature": rel(pf, 0.95),
    }


def load_cla128_legs(path, min_season=2023):
    """Flatten the CLA-128 leg file (one JSON object per line; rows whose mk starts with _ are meta)."""
    rows = []
    with open(path) as fh:
        for line in fh:
            if '"mk":"_' in line:
                continue
            r = json.loads(line)
            if r.get("s", 0) < min_season:
                continue
            f = r.get("f") or {}
            rows.append({"cls": f"{r['mk']}|{r['ty']}", "s": r["s"], "w": r["w"], "y": r["y"],
                         "game_id": r["g"], "team": r["tm"], "pid": r["pid"], "pos": r["pos"],
                         "inacc": f.get("inacc"), "adot": f.get("adot"), "eqb128": f.get("eqb")})
    return pd.DataFrame(rows)


def block_persistence(qbg, feature_buckets=("deep", "inter", "short"), block=WINDOW_GAMES):
    """Descriptive: correlation of a quarterback's raw rate in one 10-game block with the next."""
    out = {}
    q = qbg[qbg["att"] >= MIN_GAME_ATT].sort_values(["passer_player_id", "t"])
    pairs = {f"{p}_{b}": [] for b in feature_buckets for p in ("u", "r")}
    pairs["inc_all"] = []
    for _, g in q.groupby("passer_player_id"):
        nb = len(g) // block
        blocks = [g.iloc[i * block:(i + 1) * block][_count_cols()].sum() for i in range(nb)]
        for i in range(nb - 1):
            x, z = blocks[i], blocks[i + 1]
            for b in feature_buckets:
                if x[f"a_{b}"] >= 20 and z[f"a_{b}"] >= 20:
                    pairs[f"u_{b}"].append((x[f"u_{b}"] / x[f"a_{b}"], z[f"u_{b}"] / z[f"a_{b}"]))
                    pairs[f"r_{b}"].append((x[f"r_{b}"] / x[f"a_{b}"], z[f"r_{b}"] / z[f"a_{b}"]))
            ax = sum(x[f"a_{b}"] for b in DIR_BUCKETS)
            az = sum(z[f"a_{b}"] for b in DIR_BUCKETS)
            if ax and az:
                pairs["inc_all"].append((sum(x[f"u_{b}"] + x[f"r_{b}"] for b in DIR_BUCKETS) / ax,
                                         sum(z[f"u_{b}"] + z[f"r_{b}"] for b in DIR_BUCKETS) / az))
    for k, v in pairs.items():
        if len(v) >= 10:
            a = np.array(v)
            out[k] = {"pairs": len(v), "r": round(float(np.corrcoef(a[:, 0], a[:, 1])[0, 1]), 3)}
    return out


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _prep(args):
    labels = load_direction_labels(args.labels) if getattr(args, "labels", None) else None
    plays = build_play_table(load_pbp(args.pbp), labels)
    qbg = qb_game_counts(plays)
    return plays, qbg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "shadow", "backtest"):
        s = sub.add_parser(name)
        s.add_argument("--pbp", nargs="+", required=True)
        s.add_argument("--labels")
        s.add_argument("--out", required=True)
        if name == "shadow":
            s.add_argument("--games", required=True)
            s.add_argument("--generated-at", required=True, help="UTC ISO timestamp to stamp rows with")
        if name == "backtest":
            s.add_argument("--legs", required=True)
    a = ap.parse_args(argv)
    plays, qbg = _prep(a)
    feats = asof_features(qbg)
    if a.cmd == "build":
        feats.to_json(a.out, orient="records", lines=True)
        print(json.dumps({"team_games": len(feats), "with_features": int(feats["dir_deep"].notna().sum()),
                          "tiers": feats["direction_tier"].value_counts().to_dict()}))
    elif a.cmd == "shadow":
        names = plays.groupby("passer_player_id")["passer_player_name"].agg(lambda s: s.dropna().iloc[-1] if s.notna().any() else None).to_dict()
        rows = upcoming_shadow(qbg, feats, a.games, a.generated_at, names)
        with open(a.out, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        print(json.dumps({"rows": len(rows), "status": pd.Series([r["status"] for r in rows]).value_counts().to_dict()}))
    else:
        legs = load_cla128_legs(a.legs)
        m = legs.merge(feats, on=["game_id", "team"], how="inner", suffixes=("", "_f"))
        res = {"legs_loaded": int(len(legs)), "legs_joined": int(len(m)),
               "legs_with_twin": int(m["dir_deep"].notna().sum()), "features": {}}
        for ft in ("ou_deep", "ur_deep", "dir_deep", "dir_all"):
            rows = walk_forward(m, ft)
            block = {"pooled": summarize(rows)}
            if len(rows):
                for fam, g in rows.groupby("fam"):
                    block[fam] = summarize(g)
                block["by_class"] = {c: summarize(g) for c, g in rows.groupby("cls")}
            res["features"][ft] = block
        res["persistence"] = block_persistence(qbg)
        Path(a.out).write_text(json.dumps(res, indent=1))
        print(json.dumps({k: v for k, v in res.items() if k != "features"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
