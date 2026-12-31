"""GB-216: NBA steals, blocks, steals+blocks and double-double forecasts.

Walk-forward check (research/gb216, train through 2025-26 + Oct 2026, test Nov 10-Dec 27 2026,
holdout from Dec 28 untouched), players with a prior history:
  steals 1+  model >= 85%: n=44  pred 0.8800 actual 0.8864
  blocks 1+  model >= 85%: n=25  pred 0.9183 actual 0.9200
  stocks 1+  model >= 85%: n=536 pred 0.8889 actual 0.8731 (1.6pp high; shrunk 25% toward the base rate)
  double-double YES >= 85%: n=28 pred 0.9185 actual 0.9286
Mean = 0.5 * last-10 average + 0.5 * last-30 average (prior games only), scaled by
projected minutes / recent minutes when the slate forecast carries projected minutes.
Negative binomial pmf with dispersion fitted on training rows.
Writes data/predictions/rare/nba_rare_<date>.json (separate folder so the newest-file
lookup for the main forecasts never picks it up).
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "predictions" / "rare"
ALPHA = {"player_steals": 0.129, "player_blocks": 0.183, "player_stocks": 0.117}
SHRINK = {"player_stocks": 0.25}
MAX_K = 15


def _nb_pmf(mu: float, alpha: float, n: int = MAX_K) -> list:
    mu = max(float(mu), 1e-4)
    if alpha <= 1e-6:
        out = [math.exp(-mu)]
        for k in range(1, n):
            out.append(out[-1] * mu / k)
    else:
        r = 1.0 / alpha
        p = r / (r + mu)
        out = [p ** r]
        for k in range(1, n):
            out.append(out[-1] * (k - 1 + r) / k * (1 - p))
    s = sum(out)
    return [x / s for x in out] if s > 0 else out


def _history():
    import duckdb
    import pandas as pd
    df = duckdb.connect().sql("""
        select game_date, athlete_id, athlete_display_name, minutes, points, rebounds, assists, steals, blocks
        from read_parquet('%s', union_by_name=true)
        where season >= 2025 and coalesce(did_not_play, false) = false and minutes > 0
    """ % (ROOT / "data/lake/sport=nba/table=player_box/**/*.parquet")).df()
    df["game_date"] = pd.to_datetime(df["game_date"])
    df["stocks"] = df["steals"] + df["blocks"]
    df["dd"] = ((df[["points", "rebounds", "assists", "steals", "blocks"]] >= 10).sum(axis=1) >= 2).astype(float)
    return df.sort_values(["athlete_id", "game_date"])


def build(day: str) -> dict:
    import pandas as pd
    df = _history()
    cutoff = pd.Timestamp(day)
    df = df[df.game_date < cutoff]
    # Slate players and projected minutes from the newest main forecast for that date.
    import glob
    import os
    files = [f for f in glob.glob(str(ROOT / "data/predictions" / ("nba_%s*.json" % day)))
             if not f.endswith(".provenance.json")]
    slate = {}
    if files:
        d = json.loads(Path(max(files, key=os.path.getmtime)).read_text())
        for k, p in (d.get("players") or {}).items():
            if isinstance(p, dict):
                slate[str(p.get("athlete_id") or "")] = p
    players = {}
    base_stocks = float(df.stocks.mean())
    for aid, g in df.groupby("athlete_id"):
        if len(g) < 5:
            continue
        last10, last30 = g.tail(10), g.tail(30)
        if len(last10) < 3:
            continue
        rec_min = float(last10.minutes.mean())
        sp = slate.get(str(aid))
        scale = 1.0
        proj = None
        if sp is not None:
            proj = sp.get("projected_minutes")
            status = str(sp.get("injury_status") or "").lower()
            if status == "out":
                continue
        if proj and rec_min > 0:
            scale = max(0.3, min(1.5, float(proj) / rec_min))
        mk = {}
        for stat, col in (("player_steals", "steals"), ("player_blocks", "blocks"), ("player_stocks", "stocks")):
            mu = 0.5 * float(last10[col].mean()) + 0.5 * float(last30[col].mean())
            mu *= scale
            if stat in SHRINK:
                mu = (1 - SHRINK[stat]) * mu + SHRINK[stat] * base_stocks
            mk[stat] = {"mean": round(mu, 4), "pmf": [round(x, 6) for x in _nb_pmf(mu, ALPHA[stat])],
                        "family": "gb216_nb_rolling"}
        # Blend recent form with the player's longer history and a weak prior so a short
        # streak cannot produce a 0/1 probability.
        recent = 0.5 * float(last10.dd.mean()) + 0.5 * float(last30.dd.mean())
        longer = float(g.tail(80).dd.mean())
        pdd = 0.6 * recent + 0.4 * longer
        pdd = (pdd * len(g) + 0.08 * 10) / (len(g) + 10)
        mk["player_double_double"] = {"mean": round(pdd, 4), "p_yes": round(pdd, 4), "family": "gb216_rolling_rate"}
        name = str(g.athlete_display_name.iloc[-1])
        import re as _re
        import unicodedata as _ud
        key = "".join(c for c in _ud.normalize("NFKD", name) if not _ud.combining(c))
        key = _re.sub(r"[.'’]", "", key.lower()).replace("-", " ")
        key = _re.sub(r"(jr|sr|ii|iii|iv)", "", key)
        players[" ".join(key.split())] = {"display": name, "athlete_id": str(aid), "games": int(len(g)),
                                 "recent_minutes": round(rec_min, 2), "minutes_scale": round(scale, 3),
                                 "markets": mk}
    return {"generated": datetime.now(timezone.utc).isoformat(), "league": "nba", "date": day,
            "model_version": "gb216-rare-nb", "players": players}


def write(day: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / ("nba_rare_%s.json" % day)
    p.write_text(json.dumps(build(day)))
    return p


_CACHE: dict = {}


def lookup(day: str) -> dict:
    """player display name (lower) -> record, or {} when no sidecar exists."""
    p = OUT_DIR / ("nba_rare_%s.json" % day)
    try:
        mt = p.stat().st_mtime
    except OSError:
        return {}
    hit = _CACHE.get(day)
    if hit and hit[0] == mt:
        return hit[1]
    try:
        d = json.loads(p.read_text())
    except (OSError, ValueError):
        return {}
    idx = {k: dict(v, _generated=d.get("generated")) for k, v in (d.get("players") or {}).items()}
    _CACHE[day] = (mt, idx)
    return idx


if __name__ == "__main__":
    import sys
    for d in sys.argv[1:]:
        print(write(d))
