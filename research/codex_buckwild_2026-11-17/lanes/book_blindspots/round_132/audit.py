#!/usr/bin/env python3
"""Preregistered historical box-source audit; never reads current season."""
import os
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import concurrent.futures
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import requests

D = Path(__file__).resolve().parent
P = "research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_132/PREREG.md"
assert subprocess.check_output(["git", "show", "51efb173f:" + P]) == (D / "PREREG.md").read_bytes()
base = Path("research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50")
seasons = ["2024-25", "2025-26"]
frames = {}
sample = []
rng = np.random.default_rng(1322026)
for season in seasons:
    f = pd.read_parquet(base / ("game_logs_" + season + ".parquet"),
                        columns=["game_id", "player_id", "team", "season", "minutes", "pts"])
    assert f.season.eq(season).all()
    f["gid"] = f.game_id.astype(str).str.zfill(10)
    f = f[f.gid.str.fullmatch(r"002\d{7}")].copy()
    ids = sorted(f.gid.unique())
    assert len(ids) >= 20
    chosen = sorted(rng.choice(ids, size=20, replace=False).tolist())
    sample.extend((season, x) for x in chosen)
    frames[season] = f[f.gid.isin(chosen)].copy()
(D / "sample.json").write_text(json.dumps(sample, indent=2) + "\n")

def fetch(item):
    season, gid = item
    url = "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_" + gid + ".json"
    start = datetime.now(timezone.utc).isoformat()
    try:
        r = requests.get(url, timeout=12)
        raw, status, error = r.content, r.status_code, None
    except requests.RequestException as e:
        raw, status, error = b"", None, type(e).__name__
    return {"season": season, "gid": gid, "url": url, "started_utc": start,
            "ended_utc": datetime.now(timezone.utc).isoformat(),
            "status": status, "error": error, "sha256": hashlib.sha256(raw).hexdigest(),
            "response_hex": raw.hex()}

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    receipts = list(pool.map(fetch, sample))
with gzip.open(D / "receipts.json.gz", "wt", encoding="utf8") as out:
    json.dump(receipts, out, separators=(",", ":"))

def seconds(v):
    if not isinstance(v, str):
        raise ValueError("missing official minutes")
    m = re.fullmatch(r"PT(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", v)
    if not m or not (m.group(1) or m.group(2)):
        raise ValueError("unrecognized official minutes")
    return 60 * int(m.group(1) or 0) + float(m.group(2) or 0)

games, exclusions = [], []
for receipt in receipts:
    season, gid = receipt["season"], receipt["gid"]
    if receipt["status"] != 200:
        exclusions.append({"season": season, "gid": gid, "reason": "http_or_network",
                           "status": receipt["status"], "error": receipt["error"]})
        continue
    try:
        game = json.loads(bytes.fromhex(receipt["response_hex"]))["game"]
        if str(game["gameId"]) != gid or game["gameStatus"] != 3:
            raise ValueError("ID or final status")
        teams = [game["homeTeam"], game["awayTeam"]]
        if any(not t["players"] for t in teams):
            raise ValueError("empty team")
        official = {}
        for team in teams:
            for player in team["players"]:
                pid = int(player["personId"])
                if pid in official:
                    raise ValueError("duplicate official ID")
                official[pid] = (seconds(player["statistics"]["minutes"]),
                                 player["statistics"].get("points"), team.get("teamTricode"))
        src = frames[season].query("gid == @gid").copy()
        src["pid"] = pd.to_numeric(src.player_id, errors="raise").astype(int)
        if src.pid.duplicated().any():
            raise ValueError("duplicate source ID")
        src = src.set_index("pid")
        c = dict(season=season, gid=gid, official_roster=len(official),
                 official_appearance=0, official_short=0, short_missing=0,
                 omitted=0, false_positive=0, source_absent_official=0,
                 matched_positive=0, low30=0, high30=0, team_mismatch=0)
        for pid, (secs, pts, team) in official.items():
            sv = float(src.loc[pid, "minutes"]) if pid in src.index else 0.
            src_positive = math.isfinite(sv) and sv > 0
            off_positive = secs > 0
            c["official_appearance"] += off_positive
            c["omitted"] += off_positive and not src_positive
            c["false_positive"] += not off_positive and src_positive
            c["official_short"] += 0 < secs < 60
            c["short_missing"] += 0 < secs < 60 and not src_positive
            if pid in src.index and team and str(src.loc[pid, "team"]) not in (team, "SAN" if team == "SAS" else team):
                c["team_mismatch"] += 1
            if off_positive and src_positive:
                c["matched_positive"] += 1
                c["low30"] += secs >= 1800 and sv < 30
                c["high30"] += secs < 1800 and sv >= 30
        for pid, row in src.iterrows():
            sv = float(row["minutes"])
            c["source_absent_official"] += pid not in official and math.isfinite(sv) and sv > 0
        games.append(c)
    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as e:
        exclusions.append({"season": season, "gid": gid, "reason": str(e)[:200]})

def adj(ps, by=False):
    m = len(ps); order = np.argsort(ps); q = np.ones(m); tail = 1.
    h = sum(1 / k for k in range(1, m + 1)) if by else 1.
    for rank in range(m-1, -1, -1):
        i = order[rank]; tail = min(tail, ps[i] * m * h / (rank + 1)); q[i] = tail
    return q.tolist()

def inference(rows, a, b, denominator, index):
    s = np.array([g[a] - g[b] for g in rows], dtype=float)
    n = np.array([g[denominator] for g in rows], dtype=float)
    if n.sum() == 0:
        return {"p": None, "ci": None}
    r = np.random.default_rng(132100 + index)
    picks = r.integers(0, len(s), size=(10000, len(s)))
    numer, denom = s[picks].sum(axis=1), n[picks].sum(axis=1)
    valid = denom > 0
    ci = np.quantile(numer[valid] / denom[valid], [.025, .975]).tolist()
    if not np.any(s):
        return {"p": None, "ci": ci}
    r = np.random.default_rng(132500 + index)
    exceed = 0
    for _ in range(80):
        signs = r.choice([-1., 1.], size=(250, len(s)))
        exceed += int((np.abs(signs @ s) >= abs(s.sum()) - 1e-12).sum())
    return {"p": (exceed+1)/20001, "ci": ci}

counts = {s: sum(g["season"] == s for g in games) for s in seasons}
results = {"sample": sample, "valid_games": counts, "games": games,
           "exclusions": exclusions, "status": "SCORED" if min(counts.values()) >= 10 else "UNTESTABLE"}
if results["status"] == "SCORED":
    tests = [inference(games, "omitted", "false_positive", "official_roster", 0),
             inference(games, "low30", "high30", "matched_positive", 1)]
    ps = [(x["p"] if x["p"] is not None else 1.) for x in tests] + [1.] * 5
    actual = sum(x["p"] is not None for x in tests)
    results.update(tests=tests, p=ps, bh=adj(ps), by=adj(ps, True),
                   cumulative_lower_bound=433539+actual,
                   bonferroni_sensitivity=[min(1, p*(433539+actual)) for p in ps[:2]])
(D / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
print(json.dumps({"status": results["status"], "valid_games": counts,
                  "exclusions": exclusions}, indent=2))
