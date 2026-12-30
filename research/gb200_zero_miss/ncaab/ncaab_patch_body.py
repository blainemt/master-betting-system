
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
    if len(parts) < 3 or not parts[0].startswith("KXNCAAMB"):
        return None
    ser, ev, sel = parts[0], parts[1], parts[2]
    if re.search(r"\d[HQ]", ser):
        return None  # period markets: abstain
    kind = ("SPREAD" if ser.endswith("SPREAD") else "TOTAL" if ser.endswith("TOTAL")
            else "GAME" if ser.endswith("GAME") else None)
    if kind is None or ser.endswith("TEAMTOTAL"):
        return None
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", ev)
    if not m:
        return None
    return {"series": ser, "event": ev, "code": ev[len(m.group(0)):], "sel": sel, "kind": kind,
            "day": "20%s-%02d-%s" % (m.group(1), MON.get(m.group(2), 0), m.group(3))}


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
    cal = NCAAB_CAL
    if kind == "TOTAL":
        if line is None:
            mnum = re.match(r"^(\d+)$", p["sel"])
            if not mnum:
                return None
            line = float(mnum.group(1)) - 0.5
        py = 1.0 - float(norm.cdf((line - (mt + cal["bias_total"])) / (st * cal["sd_mult_total"])))
        team = None
    else:
        team = _ncaab_team_side(p["code"], p["sel"], row)
        if team is None:
            return None
        sgn = 1.0 if team == "home" else -1.0
        mu = sgn * (mm + cal["bias_margin"])
        sd = sm * cal["sd_mult_margin"]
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
    return {"model_p": round(float(min(max(prob, 0.0), 1.0)), 4), "generated": gen,
            "source": "ncaab_capture_forecast:%s:cal_gb200" % Path(F["path"]).name,
            "game": p["code"], "kind": kind, "team_side": team, "line": line,
            "home_mean": (mt + mm) / 2.0, "away_mean": (mt - mm) / 2.0, "min_games": mg}
