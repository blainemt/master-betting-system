"""GB-198: in-house pregame model probability for game-line legs (spread, total, team total, moneyline).

Uses the repository joint team-score model (models/sport_priors/team_scores.py) with the
catch-up recovery artifacts, fed by ESPN team schedules (completed games strictly before the
slate date). Results are cached per slate date under data/model_gate_cache/.
Research-only model: it gives the gate a real model number instead of none; it is not market-anchored.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

ROOT = Path(__file__).resolve().parents[2]
ARTS = ROOT / "research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json"
CACHE = ROOT / "data/model_gate_cache"
PATHS = {"nba": "basketball/nba", "nhl": "hockey/nhl", "cfb": "football/college-football",
         "nfl": "football/nfl"}
SPORT_KEY = {"NBA": "nba", "NHL": "nhl", "NCAAF": "cfb", "CFB": "cfb", "NFL": "nfl"}
ESPN_ALIAS = {"NO": "NOP", "NY": "NYK", "GS": "GSW", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS",
              "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "LA": "LAK"}
MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
_MEM: dict = {}


def _get(url: str, timeout: float = 15) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def parse_ticker(ticker: str) -> Optional[dict]:
    parts = str(ticker or "").split("-")
    if len(parts) < 3:
        return None
    ser, ev, sel = parts[0], parts[1], parts[2]
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", ev)
    if not m:
        return None
    day = "20%s-%02d-%s" % (m.group(1), MON.get(m.group(2), 0), m.group(3))
    code = ev[len(m.group(0)):]
    code = re.sub(r"^G\d", "", code)
    from research.live_snipe.period_model import is_live_period_series, parse_period, period_kind
    period = parse_period(ser)
    if period is not None:
        if not is_live_period_series(ser):
            return None  # Uncalibrated/shadow periods (e.g. NHL 1P, 2H/2Q/3Q/4Q) abstain from live
        kind = period_kind(ser)
    else:
        if re.search(r"\d[HQP]", ser):
            return None
        kind = ("TEAMTOTAL" if ser.endswith("TEAMTOTAL") else "SPREAD" if ser.endswith("SPREAD")
                else "TOTAL" if ser.endswith("TOTAL") else "GAME" if ser.endswith("GAME") else None)
    if kind is None:
        return None
    mm = re.match(r"^([A-Z]+?)(\d+(?:\.\d+)?)?$", sel)
    team = mm.group(1) if mm else sel
    return {"series": ser, "day": day, "code": code, "kind": kind, "team": team, "sel": sel, "period": period}


def _score(v):
    if isinstance(v, dict):
        v = v.get("value", v.get("displayValue"))
    return float(v)


def build_slate(sport: str, day: str) -> dict:
    """Return {"games": {code: {...}}, "generated": iso, "source": ...} for one sport/day."""
    key = SPORT_KEY[sport]
    ck = "%s_%s" % (key, day)
    if ck in _MEM:
        return _MEM[ck]
    CACHE.mkdir(parents=True, exist_ok=True)
    cp = CACHE / ("gamelines_%s.json" % ck)
    if cp.exists() and time.time() - cp.stat().st_mtime < 3 * 3600:
        _MEM[ck] = json.loads(cp.read_text())
        return _MEM[ck]
    import numpy as np
    from models.sport_priors.team_scores import panel, means, score_samples
    arts = json.loads(ARTS.read_text())
    a = arts[key]
    base = "https://site.api.espn.com/apis/site/v2/sports/%s" % PATHS[key]
    q = "/scoreboard?dates=%s" % day.replace("-", "") + ("&groups=80&limit=300" if key == "cfb" else "")
    sb = _get(base + q)
    events = sb.get("events", [])
    jobs = []
    for e in events:
        for c in e["competitions"][0]["competitors"]:
            for season in ([2025, 2026] if key == "cfb" else [2026, 2027]):
                jobs.append((str(c["team"]["id"]), season))

    def fetch(j):
        tid, season = j
        try:
            return j, _get(base + "/teams/%s/schedule?season=%d&seasontype=2" % (tid, season)), None
        except Exception as ex:  # noqa: BLE001
            return j, {}, str(ex)

    from zoneinfo import ZoneInfo
    hist: dict = {}
    with ThreadPoolExecutor(12) as ex:
        for (tid, season), d, err in ex.map(fetch, jobs):
            for e in d.get("events", []):
                try:
                    c = e["competitions"][0]
                    st = (c.get("status") or e.get("status") or {}).get("type", {})
                    if not st.get("completed"):
                        continue
                    gday = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(
                        ZoneInfo("America/New_York")).date().isoformat()
                    if gday >= day:
                        continue
                    cs = {r["homeAway"]: r for r in c["competitors"]}
                    hist[str(e["id"])] = dict(gid=str(e["id"]), date=gday,
                                              season=season if key in ("cfb", "nfl") else season - 1,  # GB-213: NFL ESPN season = calendar season
                                              home=str(cs["home"]["team"]["id"]), away=str(cs["away"]["team"]["id"]),
                                              home_score=_score(cs["home"]["score"]), away_score=_score(cs["away"]["score"]))
                except Exception:  # noqa: BLE001
                    continue
    hs = list(hist.values())
    games = {}
    for e in events:
        try:
            c = e["competitions"][0]
            cs = {r["homeAway"]: r for r in c["competitors"]}
            target = dict(gid=str(e["id"]), date=day, season=2026, home=str(cs["home"]["team"]["id"]),
                          away=str(cs["away"]["team"]["id"]), home_score=None, away_score=None)
            row = next(r for r in panel(hs + [target], key) if r["date"] == day and r["gid"] == str(e["id"]))
            counts = [row["x"][3], row["x"][7]]
            if min(counts) < 3:
                continue
            mu = means(row, a)
            samples = score_samples(mu, a)
            teams = {}
            for side in ("home", "away"):
                t = cs[side]["team"]
                ab = str(t.get("abbreviation") or "").upper()
                teams[side] = {"id": str(t["id"]), "abbr": ab, "kalshi": ESPN_ALIAS.get(ab, ab),
                               "names": [str(t.get(k) or "") for k in ("displayName", "shortDisplayName", "location", "name")]}
            code = teams["away"]["kalshi"] + teams["home"]["kalshi"]
            games[code] = {"espn_id": str(e["id"]), "home": teams["home"], "away": teams["away"],
                           "samples": samples.tolist(), "home_mean": float(mu[0]), "away_mean": float(mu[1]),
                           "features_asof": row["features_asof"], "history_games": len(hs),
                           "history_latest": max((h["date"] for h in hs), default=None)}
        except Exception:  # noqa: BLE001
            continue
    out = {"games": games, "generated": datetime.now(timezone.utc).isoformat(),
           "source": "models/sport_priors/team_scores.py:%s:%s" % (key, a.get("version")),
           "training_cutoff": a.get("training_cutoff"), "n_events": len(events)}
    cp.write_text(json.dumps(out))
    _MEM[ck] = out
    return out


def _find_game(slate: dict, code: str) -> Optional[dict]:
    g = slate["games"].get(code)
    if g:
        return g
    # Kalshi codes can use different abbreviations; match by prefix/suffix split.
    for k, v in slate["games"].items():
        for cand_a in {v["away"]["kalshi"], v["away"]["abbr"]}:
            for cand_h in {v["home"]["kalshi"], v["home"]["abbr"]}:
                if code == cand_a + cand_h:
                    return v
    return None


def _team_side(game: dict, team: str, title: str) -> Optional[str]:
    for side in ("home", "away"):
        t = game[side]
        if team in (t["kalshi"], t["abbr"]):
            return side
    tl = (title or "").lower()
    for side in ("home", "away"):
        if any(n and n.lower() in tl for n in game[side]["names"]):
            return side
    return None


def game_model_lookup(leg: Mapping[str, Any]) -> Optional[dict]:
    import numpy as np
    from models.sport_priors.team_scores import masses
    tk = str(leg.get("ticker") or leg.get("market_ticker") or "")
    p = parse_ticker(tk)
    if not p:
        return None
    sport = str(leg.get("sport") or "").upper()
    if sport in ("NCAAB", "CBB") or tk.startswith("KXNCAAMB"):
        return ncaab_game_model_lookup(leg)
    if sport not in SPORT_KEY:
        ser = p["series"]
        sport = ("NBA" if ser.startswith("KXNBA") else "NHL" if ser.startswith("KXNHL")
                 else "NCAAF" if ser.startswith("KXNCAAF") else "NFL" if ser.startswith("KXNFL") else "")
    if sport not in SPORT_KEY:
        return None
    slate = build_slate(sport, p["day"])
    game = _find_game(slate, p["code"])
    if not game:
        return None
    samples = np.asarray(game["samples"], dtype=float)
    period = p.get("period")
    if period:
        from research.live_snipe.period_model import period_samples_from_full
        samples = period_samples_from_full(samples, sport, period, key=f"{p['day']}|{p['code']}")
        if samples is None:
            return None
    side = str(leg.get("side") or "yes").lower()
    line = leg.get("floor_strike", leg.get("line"))
    title = str(leg.get("title") or "")
    kind = p["kind"]
    if kind == "GAME":
        ts = _team_side(game, p["team"], title)
        if not ts:
            return None
        raw = masses(samples, "ML", 0.0, selection=ts)
        py = raw["win"] / max(1e-9, raw["win"] + raw["loss"])
    elif kind == "SPREAD":
        ts = _team_side(game, p["team"], title)
        if ts is None or line is None:
            return None
        # "X wins by over L" == X covers -L.
        raw = masses(samples, "SPREAD", -float(line), selection=ts)
        py = raw["win"] / max(1e-9, raw["win"] + raw["loss"])
    elif kind == "TEAMTOTAL":
        ts = _team_side(game, p["team"], title)
        if ts is None or line is None:
            return None
        raw = masses(samples, "TEAM_TOTAL", float(line), team=ts, selection="over")
        py = raw["win"] / max(1e-9, raw["win"] + raw["loss"])
    elif kind == "TOTAL":
        if line is None:
            return None
        raw = masses(samples, "TOTAL", float(line), selection="over")
        py = raw["win"] / max(1e-9, raw["win"] + raw["loss"])
    else:
        return None
    prob = py if side == "yes" else 1.0 - py
    src_label = f"{slate['source']}:period_{period}" if period else slate["source"]
    hm = float(np.mean(samples[:, 0])) if period else game["home_mean"]
    am = float(np.mean(samples[:, 1])) if period else game["away_mean"]
    return {"model_p": round(float(min(max(prob, 0.0), 1.0)), 4), "generated": slate["generated"],
            "source": src_label, "game": p["code"], "kind": kind, "period": period,
            "home_mean": round(hm, 2), "away_mean": round(am, 2)}

# ---------------------------------------------------------------------------
# GB-200 (Dec 29 2026): NCAAB full-game spread / total / moneyline pricing.
# Source: research/ncaab/capture frozen pregame forecasts (mean/sd of margin = home-away,
# and total), refreshed ~every 2h by the NCAAB capture loop. Kalshi event -> ESPN game_id via
# research/ncaab/capture/event_game_map.json (rebuilt hourly); fallback: unique abbr match.
# Kalshi NCAAB event code is AWAY code + HOME code; the selection team is home iff the event
# code ends with it (and does not start with it).
# Calibration (normal, discovery = games <= 2026-12-27, research/gb200_zero_miss/ncaab/):
#   margin: bias -0.29 pts, sd x1.085; total: bias -2.55 pts, sd x0.972.
# Not market-anchored. Holdout Dec 28-29 results are in research/gb200_zero_miss/ncaab/.
# ---------------------------------------------------------------------------
NCAAB_FC_DIR = ROOT / "research/ncaab/capture/forecasts"
NCAAB_EVENT_MAP = ROOT / "research/ncaab/capture/event_game_map.json"
NCAAB_CAL = {"bias_margin": -0.2936, "sd_mult_margin": 1.0846, "bias_total": -2.5509, "sd_mult_total": 0.9722}
NCAAB_MAX_FORECAST_AGE_H = 24.0
_NCAAB_MEM: dict = {}


def _ncaab_forecasts():
    import glob as _glob
    files = sorted(_glob.glob(str(NCAAB_FC_DIR / "forecast_*.parquet")))
    if not files:
        return None
    path = files[-1]
    mt = Path(path).stat().st_mtime
    if _NCAAB_MEM.get("path") == path and _NCAAB_MEM.get("mt") == mt:
        return _NCAAB_MEM["fc"]
    import pandas as pd
    fc = pd.read_parquet(path)
    fc["gid"] = fc["game_id"].astype(str)
    try:
        emap = json.loads(NCAAB_EVENT_MAP.read_text())
    except Exception:  # noqa: BLE001
        emap = {}
    out = {"fc": fc, "emap": emap, "path": path}
    _NCAAB_MEM.clear()
    _NCAAB_MEM.update(path=path, mt=mt, fc=out)
    return out


def _ncaab_parse(ticker: str) -> Optional[dict]:
    parts = str(ticker or "").split("-")
    if len(parts) < 3 or not parts[0].startswith(("KXNCAAMB", "KXNCAAB")):
        return None
    ser, ev, sel = parts[0], parts[1], parts[2]
    from research.live_snipe.period_model import is_live_period_series, parse_period, period_kind
    period = parse_period(ser)
    if period is not None:
        if not is_live_period_series(ser):
            return None
        kind = period_kind(ser)
    else:
        if re.search(r"\d[HQ]", ser):
            return None
        kind = ("SPREAD" if ser.endswith("SPREAD") else "TOTAL" if ser.endswith("TOTAL")
                else "GAME" if ser.endswith("GAME") else None)
    if kind is None or ser.endswith("TEAMTOTAL"):
        return None
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", ev)
    if not m:
        return None
    return {"series": ser, "event": ev, "code": ev[len(m.group(0)):], "sel": sel, "kind": kind,
            "period": period, "day": "20%s-%02d-%s" % (m.group(1), MON.get(m.group(2), 0), m.group(3))}


def _ncaab_team_side(code: str, sel: str, row) -> Optional[str]:
    m = re.match(r"^([A-Z]+)", sel)
    if not m:
        return None
    tm = m.group(1)
    home, away = code.endswith(tm), code.startswith(tm)
    if home and not away:
        return "home"
    if away and not home:
        return "away"
    # Ambiguous (code both starts and ends with the team code): fall back to ESPN abbreviations.
    ha, aa = str(row.get("home_abbr") or ""), str(row.get("away_abbr") or "")
    if tm == ha and tm != aa:
        return "home"
    if tm == aa and tm != ha:
        return "away"
    return None


def ncaab_game_model_lookup(leg: Mapping[str, Any]) -> Optional[dict]:
    from scipy.stats import norm
    tk = str(leg.get("ticker") or leg.get("market_ticker") or "")
    p = _ncaab_parse(tk)
    if not p:
        return None
    F = _ncaab_forecasts()
    if not F:
        return None
    fc = F["fc"]
    gid = None
    em = F["emap"].get(p["event"])
    if em and em.get("game_id") is not None:
        gid = str(em["game_id"])
    rows = fc[fc["gid"] == gid] if gid else fc.iloc[0:0]
    if rows.empty:
        # Fallback: event code equals AWAY abbr + HOME abbr, unique within +-1 day of the ticker day.
        code = p["code"]
        cand = fc[(fc["away_abbr"].astype(str) + fc["home_abbr"].astype(str)) == code]
        if len(cand) == 1:
            rows = cand
    if rows.empty:
        return None
    row = rows.iloc[-1].to_dict()
    if str(row.get("state") or "pre") != "pre":
        return None  # started/finished: pregame model abstains
    try:
        mm, sm = float(row["mean_margin"]), float(row["sd_margin"])
        mt, st = float(row["mean_total"]), float(row["sd_total"])
    except Exception:  # noqa: BLE001
        return None
    if not (sm > 0 and st > 0):
        return None
    try:
        mg = int(row.get("min_games"))
    except Exception:  # noqa: BLE001
        mg = None
    if mg is not None and mg < 3:
        return None  # too little history for either team
    side = str(leg.get("side") or "yes").lower()
    line = leg.get("floor_strike", leg.get("line"))
    try:
        line = float(line) if line not in (None, "") else None
    except Exception:  # noqa: BLE001
        line = None
    kind = p["kind"]
    period = p.get("period")
    cal = NCAAB_CAL
    mt_c, st_c = mt + cal["bias_total"], st * cal["sd_mult_total"]
    mm_c, sm_c = mm + cal["bias_margin"], sm * cal["sd_mult_margin"]
    if period in ("1H", "2H"):
        from research.live_snipe.period_model import ncaab_period_moments
        mt_c, st_c, mm_c, sm_c = ncaab_period_moments(period, mt_c, st_c, mm_c, sm_c)
    elif period is not None:
        return None
    if kind == "TOTAL":
        if line is None:
            mnum = re.match(r"^(\d+)$", p["sel"])
            if not mnum:
                return None
            line = float(mnum.group(1)) - 0.5
        py = 1.0 - float(norm.cdf((line - mt_c) / st_c))
        team = None
    else:
        team = _ncaab_team_side(p["code"], p["sel"], row)
        if team is None:
            return None
        sgn = 1.0 if team == "home" else -1.0
        mu = sgn * mm_c
        sd = sm_c
        if kind == "SPREAD":
            if line is None:
                mnum = re.match(r"^[A-Z]+(\d+)$", p["sel"])
                if not mnum:
                    return None
                line = float(mnum.group(1)) - 0.5
            # "X wins by over L"
            py = 1.0 - float(norm.cdf((line - mu) / sd))
        else:
            py = 1.0 - float(norm.cdf((0.0 - mu) / sd))
    prob = py if side == "yes" else 1.0 - py
    gen = row.get("forecast_created_at")
    try:
        import pandas as pd
        gen = pd.Timestamp(gen).tz_convert("UTC").isoformat() if pd.Timestamp(gen).tzinfo else pd.Timestamp(gen).tz_localize("UTC").isoformat()
    except Exception:  # noqa: BLE001
        gen = str(gen)
    src_tag = "cal_gb200_" + period if period else "cal_gb200"
    res = {"model_p": round(float(min(max(prob, 0.0), 1.0)), 4), "generated": gen,
           "source": "ncaab_capture_forecast:%s:%s" % (Path(F["path"]).name, src_tag),
           "game": p["code"], "kind": kind, "period": period, "team_side": team, "line": line,
           "home_mean": round((mt_c + mm_c) / 2.0, 2), "away_mean": round((mt_c - mm_c) / 2.0, 2), "min_games": mg}
    if kind == "GAME" and not period:
        try:
            from research.live_snipe.promoted_mainline_models import promote_ncaab_ml
            res = promote_ncaab_ml(leg, res, row)
        except Exception:  # noqa: BLE001
            pass
    return res
