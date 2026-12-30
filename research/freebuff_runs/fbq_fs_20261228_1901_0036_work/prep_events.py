#!/usr/bin/env python3
"""FBQ-FS-20261228-1901-0036 in_game_live_markets - event score mapping (read-only derived inputs)."""
import os, re, json, glob
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261228_1901_0036_work")
K = os.path.join(ROOT, "research/freebuff_runs/xres2136_work/kalshi_ingame.parquet")
M = os.path.join(ROOT, "research/freebuff_runs/xres2136_work/matches.parquet")
GS = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261228_1901_0034_work/inputs/game_scores.parquet")
ET = ZoneInfo("America/New_York")

def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())

def tokens(s):
    return {t for t in re.findall(r"[a-z0-9]+", str(s).lower()) if len(t) >= 4}

def name_match(a, b):
    na, nb = norm(a), norm(b)
    if na == nb or na.startswith(nb) or nb.startswith(na):
        return True
    common = tokens(a) & tokens(b)
    return any(len(t) >= 5 for t in common) or len(common) >= 2

def to_et_date(ts):
    x = pd.Timestamp(str(ts))
    if x.tzinfo is None:
        x = x.tz_localize("UTC")
    return x.tz_convert(ET).strftime("%Y-%m-%d")

# ---- event list & team codes from kalshi_ingame
k = pd.read_parquet(K, columns=["league", "et_date", "event_id", "teams", "side_k", "odds_outcome", "market", "commence"])
ev = k.drop_duplicates("event_id")[["event_id", "league", "et_date", "commence", "teams"]].copy()
t = k[k.market.isin(["h2h", "spreads"]) & (~k.side_k.isin(["Over", "Under"]))][["league", "side_k", "odds_outcome"]].drop_duplicates()
cmap = {}
for (lg, code), g in t.groupby(["league", "side_k"]):
    cmap.setdefault(lg, {})[code] = g.odds_outcome.value_counts().idxmax()

m = pd.read_parquet(M).drop_duplicates("event_id")[["event_id", "home", "away"]]
ev = ev.merge(m, on="event_id", how="left")
print("events", len(ev), "missing match names", ev.home.isna().sum())

def split_codes(r):
    d = cmap.get(r.league, {})
    s = str(r.teams)
    if not isinstance(r.home, str) or not isinstance(r.away, str):
        return None, None
    for i in range(1, len(s)):
        a, b = s[:i], s[i:]
        if a in d and b in d:
            if name_match(d[a], r.away) and name_match(d[b], r.home):
                return a, b
            if name_match(d[b], r.away) and name_match(d[a], r.home):
                return b, a
    return None, None

codes = [split_codes(r) for r in ev.itertuples(index=False)]
ev["home_code"] = [c[0] for c in codes]
ev["away_code"] = [c[1] for c in codes]
print("code split missing", ev.home_code.isna().sum(), ev[ev.home_code.isna()].groupby("league").size().to_dict())

# ---- pro score table from derived game_scores (already ET date)
gs = pd.read_parquet(GS)
alias = {
    "nba": {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"},
    "nfl": {"JAC": "JAX", "WAS": "WSH", "LA": "LAR"},
    "nhl": {},
}
idx = {}
for r in gs.itertuples(index=False):
    idx[(str(r.sport).lower(), str(r.date_et)[:10], r.home_code, r.away_code)] = (float(r.home_score), float(r.away_score))

def lookup_pro(lg, date, hc, ac):
    al = alias.get(lg, {})
    h2, a2 = al.get(hc, hc), al.get(ac, ac)
    for off in (0, 1, -1):
        d = (pd.Timestamp(date) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
        for pair in ((hc, ac), (h2, a2), (ac, hc), (a2, h2)):
            key = (lg, d, pair[0], pair[1])
            if key in idx:
                return idx[key] + (d, off)
    return (np.nan, np.nan, None, None)

rec = []
for r in ev.itertuples(index=False):
    if pd.isna(r.home_code) or r.league not in ("nba", "nfl", "nhl"):
        rec.append((np.nan, np.nan, None, None))
        continue
    rec.append(lookup_pro(r.league, r.et_date, r.home_code, r.away_code))
ev[["home_score", "away_score", "score_date", "score_off"]] = pd.DataFrame(rec, index=ev.index)
ev["score_src"] = np.where(ev.home_score.notna(), "game_scores", None)
print("pro scores matched", ev.home_score.notna().sum(), "by league", ev[ev.home_score.notna()].groupby("league").size().to_dict())
print("offset counts among matched", ev.score_off.value_counts(dropna=False).to_dict())
print("missing pro by league", ev[(ev.home_score.isna()) & (ev.home_code.notna())].groupby("league").size().to_dict())

# ---- capture finals (NCAAB + fallback) streaming JSONL
need_ids = set(ev.loc[ev.home_score.isna(), "event_id"])
if len(need_ids):
    cap_finals = []
    for p in sorted(glob.glob(os.path.join(ROOT, "research/live_game/capture/2026-12-*.jsonl"))):
        with open(p) as fh:
            for line in fh:
                if '"is_final":true' not in line and '"is_final": true' not in line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("is_final") and d.get("home_score") is not None and d.get("away_score") is not None:
                    cap_finals.append(d)
    cap = pd.DataFrame([{
        "league": d.get("league"), "et_date": to_et_date(d.get("start_utc")),
        "home": d.get("home"), "away": d.get("away"), "home_abbr": d.get("home_abbr"), "away_abbr": d.get("away_abbr"),
        "home_score": float(d.get("home_score")), "away_score": float(d.get("away_score")),
        "cap_event_id": str(d.get("event_id")),
    } for d in cap_finals])
    print("capture finals", len(cap), cap.groupby("league").size().to_dict())
else:
    cap = pd.DataFrame()

def match_cap(lg, date, home, away):
    c = cap[cap.league == lg]
    if len(c) == 0:
        return None
    for off in (0, 1, -1):
        d = (pd.Timestamp(date) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
        cd = c[c.et_date == d]
        if len(cd) == 0:
            continue
        hits = []
        for r in cd.itertuples(index=False):
            if name_match(r.home, home) and name_match(r.away, away):
                hits.append((r.home_score, r.away_score, r.et_date, off, True))
            elif name_match(r.away, home) and name_match(r.home, away):
                hits.append((r.away_score, r.home_score, r.et_date, off, True))
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            return None
    return None

miss_before = ev.home_score.isna().sum()
for i, r in ev[ev.home_score.isna()].iterrows():
    if not isinstance(r.home, str):
        continue
    hit = match_cap(r.league, r.et_date, r.home, r.away)
    if hit is not None:
        hs, as_, sd, off, _ = hit
        ev.at[i, "home_score"] = hs
        ev.at[i, "away_score"] = as_
        ev.at[i, "score_date"] = sd
        ev.at[i, "score_off"] = off
        ev.at[i, "score_src"] = "capture_final"
print("after capture fallback missing", ev.home_score.isna().sum(), "filled", miss_before - ev.home_score.isna().sum())
print("missing final by league", ev[ev.home_score.isna()].groupby("league").size().to_dict())
print("scores by league", ev[ev.home_score.notna()].groupby("league").size().to_dict())
ev.to_parquet(os.path.join(WORK, "event_scores.parquet"), index=False)
print("wrote event_scores.parquet", len(ev))
