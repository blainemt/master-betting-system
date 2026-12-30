from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/mandatory_model_gate.py')
s=p.read_text()
loader = '''
# GB-198: optional extra leg filters from research/bulletproof (JSON preferred, else the .md).
EXTRA_FILTER_JSON = REPO / "research/bulletproof/leg_filters_2026-12-30.json"
EXTRA_FILTER_MD = REPO / "research/bulletproof/leg_filters_2026-12-30.md"
_FILTER_KEYS = {
    "exclude_series", "exclude_tickers", "exclude_players", "exclude_sports", "exclude_teams",
    "min_model_p", "min_side_ask", "min_projected_minutes", "props_only", "game_lines_only",
    "max_model_age_h", "allowed_sports",
}


def _filters_from_md(text: str) -> dict:
    import re as _re
    m = _re.search(r"\`\`\`json\\s*(\\{.*?\\})\\s*\`\`\`", text, _re.S)
    if m:
        return json.loads(m.group(1))
    out: dict = {}
    for raw in text.splitlines():
        line = raw.strip().lstrip("-* ").strip()
        mm = _re.match(r"\`?([a-z_]+)\`?\\s*[:=]\\s*(.+)$", line)
        if not mm or mm.group(1) not in _FILTER_KEYS:
            continue
        k, v = mm.group(1), mm.group(2).strip().strip("\`")
        if k in ("min_model_p", "min_side_ask", "min_projected_minutes", "max_model_age_h"):
            out[k] = float(v.rstrip("%")) / (100.0 if v.endswith("%") else 1.0)
        elif k in ("props_only", "game_lines_only"):
            out[k] = v.lower() in ("1", "true", "yes", "on")
        else:
            out[k] = [x.strip().strip("\`'\\"") for x in v.strip("[]").split(",") if x.strip()]
    return out


def load_extra_filters() -> dict:
    """Returns {"present": bool, "ok": bool, "filters": dict, "source": str|None, "why": str}.
    A present but unreadable filter file fails closed (ok=False)."""
    for path, kind in ((EXTRA_FILTER_JSON, "json"), (EXTRA_FILTER_MD, "md")):
        if not path.exists():
            continue
        try:
            text = path.read_text()
            f = json.loads(text) if kind == "json" else _filters_from_md(text)
            if not isinstance(f, dict):
                raise ValueError("filters must be an object")
            f = {k: v for k, v in f.items() if k in _FILTER_KEYS}
            return {"present": True, "ok": True, "filters": f, "source": str(path.relative_to(REPO)), "why": ""}
        except Exception as ex:
            return {"present": True, "ok": False, "filters": {}, "source": str(path), "why": str(ex)[:200]}
    return {"present": False, "ok": True, "filters": {}, "source": None, "why": "no extra filter file"}


def extra_filter_reasons(leg: Mapping[str, Any], info: dict, extra: dict) -> list:
    if not extra.get("present"):
        return []
    if not extra.get("ok"):
        return ["extra_filters_unreadable (%s)" % extra.get("why")]
    f = extra.get("filters") or {}
    reasons = []
    ser = series_of(leg)
    tk = str(leg.get("ticker") or leg.get("market_ticker") or "")
    sport = sport_of(leg)
    player = norm(leg.get("player") or "")
    up = lambda xs: {str(x).upper() for x in (xs or [])}
    if ser.upper() in up(f.get("exclude_series")):
        reasons.append("extra_filter exclude_series %s" % ser)
    if tk.upper() in up(f.get("exclude_tickers")):
        reasons.append("extra_filter exclude_ticker")
    if player and player in {norm(x) for x in (f.get("exclude_players") or [])}:
        reasons.append("extra_filter exclude_player")
    if sport.upper() in up(f.get("exclude_sports")):
        reasons.append("extra_filter exclude_sport %s" % sport)
    if f.get("allowed_sports") and sport.upper() not in up(f.get("allowed_sports")):
        reasons.append("extra_filter sport %s not allowed" % sport)
    if f.get("exclude_teams") and any(str(t).upper() in tk.upper().split("-")[-1] for t in f["exclude_teams"]):
        reasons.append("extra_filter exclude_team")
    mp = info.get("model_p")
    if f.get("min_model_p") is not None and mp is not None and mp < float(f["min_model_p"]) - 1e-9:
        reasons.append("extra_filter model_p %.4f < %.4f" % (mp, float(f["min_model_p"])))
    ask = info.get("side_ask")
    if f.get("min_side_ask") is not None and ask is not None and ask < float(f["min_side_ask"]) - 1e-9:
        reasons.append("extra_filter side_ask %.4f < %.4f" % (ask, float(f["min_side_ask"])))
    pm = info.get("projected_minutes")
    if f.get("min_projected_minutes") is not None and info.get("is_prop") and pm is not None \\
            and pm < float(f["min_projected_minutes"]):
        reasons.append("extra_filter projected_minutes %.1f < %.1f" % (pm, float(f["min_projected_minutes"])))
    if f.get("props_only") and not info.get("is_prop"):
        reasons.append("extra_filter props_only")
    if f.get("game_lines_only") and info.get("is_prop"):
        reasons.append("extra_filter game_lines_only")
    return reasons

'''
anchor = "def check_leg("
assert s.count(anchor)==1
s = s.replace(anchor, loader.lstrip("\n") + "\n" + anchor, 1)
old = "    return {\"ok\": not reasons, \"reasons\": reasons, **info}\n"
new = "    reasons.extend(extra_filter_reasons(leg, info, extra or load_extra_filters()))\n    return {\"ok\": not reasons, \"reasons\": reasons, **info}\n"
assert s.count(old)==1
s = s.replace(old, new, 1)
s = s.replace("max_model_age_h: float = MAX_MODEL_AGE_H) -> dict:", "max_model_age_h: float = MAX_MODEL_AGE_H,\n              extra: Optional[dict] = None) -> dict:", 1)
p.write_text(s); print('filters added')
