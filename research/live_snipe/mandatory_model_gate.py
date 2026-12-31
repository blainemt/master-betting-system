#!/usr/bin/env python3
"""Mandatory shared pre-placement model gate (GB-198, Dec 29 2026).

Every placement path must call this before an RFQ is accepted. A leg passes only if:

1. it has an in-house model probability for its side. Market-anchored values (leg policy
   v2 cal_source 'v2:*', sharp/consensus prices) are NOT a model probability; for v2 legs
   the original in-house value (raw_model_p) is used. For props the probability is
   recomputed from the newest forecast file when possible;
2. that model probability is fresh (forecast generated within max_model_age_h);
3. model_p >= floor (default 0.85; caller may pass the ticket floor, e.g. 0.80);
4. model_p >= side_ask (model at least as confident as the price paid);
5. player props: starter or solid rotation role (NBA projected_minutes >= 25; NHL
   even-strength line f1-f3 or pair d1-d2), and no NBA blowout flag on YES props;
6. player props: latest injury snapshot fresh and player not out/doubtful/questionable/
   day-to-day/GTD/IR/suspended;
7. player props: no trade/waiver/signing/call-up/assignment in the last 7 days, and the
   trade feed is fresh.

Rejected legs are returned with reasons and appended to
research/live_snipe/gate_logs/model_gate_rejections.jsonl.

Local reads only, except refresh_trades (public GET of CBS transactions). No orders.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

ROOT = Path(__file__).resolve().parents[2]
PT = timezone(timedelta(hours=-8))
LOG_PATH = ROOT / "research" / "live_snipe" / "gate_logs" / "model_gate_rejections.jsonl"
TRADE_DIR = ROOT / "data" / "trade_feed"
GATE_VERSION = "mandatory_model_gate_v1"

DEFAULT_FLOOR = 0.85
# GB-228 (N-20261230-02): one canonical in-house probability per leg. After a leg passes, the gate
# stamps model_p = forward-recalibrated in-house probability (recal_p; the in-house model_p when
# recalibration is inactive), so build, acceptance and grading all read the same number.
CANONICAL_VERSION = "canonical_inhouse_recal_v1"
CANONICAL_FLAG_ENV = "MB_CANONICAL_P"


class ModelGateRejected(RuntimeError):
    """require_all_legs refusal. .rejected lists the failing legs; raised before any order is sent."""

    def __init__(self, msg: str, rejected=None):
        super().__init__(msg)
        self.rejected = list(rejected or [])


def canonical_enabled() -> bool:
    return str(os.environ.get(CANONICAL_FLAG_ENV, "1")).strip().lower() not in ("0", "off", "false", "no")


def stamp_canonical(leg: dict, v: Mapping[str, Any]) -> dict:
    """Write the canonical probability onto a leg that passed the gate. Originals are preserved."""
    mp = _f(v.get("model_p"))
    if mp is None:
        return leg
    rp = _f(v.get("recal_p"))
    cp = rp if rp is not None else mp
    if leg.get("canonical_version") != CANONICAL_VERSION:
        leg["pre_canonical"] = {k: leg.get(k) for k in ("model_p", "prob_source", "model_source",
                                                         "model_generated", "cal_p", "p_cal", "cal_source")
                                if k in leg}
    leg.update(
        canonical_version=CANONICAL_VERSION,
        canonical_p=round(cp, 6),
        canonical_model_p=round(mp, 6),
        canonical_model_source=v.get("model_source"),
        canonical_model_generated=v.get("model_generated"),
        canonical_recal_curve=v.get("recal_curve"),
        canonical_p_source="%s|%s" % (v.get("model_source"),
                                      ("forward_recal:%s" % v.get("recal_curve")) if rp is not None
                                      else "forward_recal:%s" % (v.get("forward_recal") or "inactive")),
        model_p=round(cp, 6),
        prob_source="model",
    )
    if "cal_p" in leg or "p_cal" in leg:
        # v2 market-anchored value: ranking cross-check and prebet sharp audit input only.
        leg["cal_p_role"] = "v2_market_anchored_cross_check_not_canonical"
    return leg
import contextvars as _contextvars
TICKET_GATE_FLOOR = _contextvars.ContextVar("ticket_gate_floor", default=None)
MAX_MODEL_AGE_H = 24.0
MAX_INJURY_AGE_H = 6.0
MAX_TRADE_FEED_AGE_H = 24.0
TRADE_LOOKBACK_DAYS = 7
NBA_MIN_PROJECTED_MINUTES = 25.0
NHL_SOLID_GROUPS = {"f1", "f2", "f3", "d1", "d2"}
BAD_INJURY = re.compile(r"\b(out|doubtful|questionable|day[- ]to[- ]day|dtd|gtd|game[- ]time decision|"
                        r"injured reserve|ir|suspend\w*|inactive)\b", re.I)
OK_INJURY = {"", "not listed", "active", "available", "probable", "none"}
PROP_SERIES = re.compile(r"PROT|PTS|REB|AST|3PT|PRA|STL|BLK|2D|3D|GOAL|SOG|SHOT|PASSYDS|RECYDS|RSHYDS|REC|PASSTDS")


def norm(s: Any) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z ]", " ", s.lower())
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return " ".join(s.split())


def _f(x) -> Optional[float]:
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _ts(s) -> Optional[datetime]:
    if not s:
        return None
    s = str(s)
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=PT)
    return t


def series_of(leg: Mapping[str, Any]) -> str:
    return str(leg.get("series") or leg.get("ticker") or leg.get("market_ticker") or "").split("-")[0]


def sport_of(leg: Mapping[str, Any]) -> str:
    s = str(leg.get("sport") or "").upper()
    ser = series_of(leg)
    if not s:
        for k, v in (("KXNCAAMB", "NCAAB"), ("KXNCAAWB", "NCAAB"), ("KXNCAAB", "NCAAB"), ("KXNCAAF", "NCAAF"),
                     ("KXNHL", "NHL"), ("KXNBA", "NBA"), ("KXNFL", "NFL"), ("KXMLB", "MLB")):
            if ser.startswith(k):
                s = v
                break
    return {"CBB": "NCAAB", "CFB": "NCAAF"}.get(s, s)


def is_prop(leg: Mapping[str, Any]) -> bool:
    if leg.get("player"):
        return True
    ser = series_of(leg)
    return bool(PROP_SERIES.search(ser[2:])) and not re.search(r"(GAME|SPREAD|TOTAL)$", ser)


def side_of(leg: Mapping[str, Any]) -> str:
    return str(leg.get("side") or "yes").lower()


def side_ask_of(leg: Mapping[str, Any]) -> Optional[float]:
    a = _f(leg.get("side_ask"))
    if a is not None:
        return a
    return _f(leg.get("yes_ask")) if side_of(leg) == "yes" else _f(leg.get("no_ask"))


def leg_date(leg: Mapping[str, Any]) -> Optional[str]:
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(leg.get("event_ticker") or leg.get("ticker") or ""))
    if not m:
        return None
    months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    try:
        return "%04d-%02d-%02d" % (2000 + int(m.group(1)), months.index(m.group(2)) + 1, int(m.group(3)))
    except ValueError:
        return None


_MODEL_CACHE: dict = {}


def _latest_prediction(sport: str, day: str) -> Optional[dict]:
    key = (sport, day)
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]
    files = [f for f in glob.glob(str(ROOT / "data" / "predictions" / ("%s_%s*.json" % (sport.lower(), day))))
             if not f.endswith(".provenance.json")]
    best = None
    for f in files:
        try:
            d = json.loads(Path(f).read_text())
        except (OSError, ValueError):
            continue
        g = _ts(d.get("generated"))
        if g is None or not d.get("players"):
            continue
        if best is None or g > best[0]:
            best = (g, f, d)
    out = None
    if best:
        players = best[2].get("players") or {}
        idx = {norm(p.get("display") or k): p for k, p in players.items()} if isinstance(players, dict) else {}
        out = {"path": os.path.relpath(best[1], ROOT), "generated": best[0], "players": idx}
    _MODEL_CACHE[key] = out
    return out


def _pmf_ge(pmf, rung: float) -> Optional[float]:
    if not pmf:
        return None
    k = int(math.ceil(rung - 1e-9))
    if k <= 0:
        return 1.0
    if k >= len(pmf):
        return 0.0
    return float(sum(pmf[k:]))


def prop_model_lookup(leg: Mapping[str, Any]) -> Optional[dict]:
    try:
        from research.live_snipe.prewarm_pool import PROP_STAT
    except Exception:
        return None
    sport = sport_of(leg).lower()
    day = leg_date(leg)
    if not day:
        return None
    mdl = _latest_prediction(sport, day)
    if not mdl:
        if sport != "nba":
            return None
        mdl = {"generated": None, "players": {}, "path": ""}
    body = series_of(leg)[2:]
    for p in ("NCAAF", "NCAAMB", "NBA", "NHL", "NFL", "MLB"):
        if body.startswith(p):
            body = body[len(p):]
            break
    stat = body.replace("PROT", "")
    mk = PROP_STAT.get(stat) or {"STOCK": "player_stocks"}.get(stat)
    player = leg.get("player") or str(leg.get("title") or "").replace("NO:", "").split(":")[0]
    if sport == "nba" and (stat in ("STL", "BLK", "STOCK") or stat in ("2D", "3D")):
        # GB-216 rare-stat sidecar (steals, blocks, stocks, double-double).
        try:
            from research.live_snipe import rare_prop_model as rpm
            rp = rpm.lookup(day).get(norm(player))
        except Exception:  # noqa: BLE001
            rp = None
        if rp and stat == "2D":
            py = (rp.get("markets") or {}).get("player_double_double", {}).get("p_yes")
            if py is None:
                return None
            val = float(py) if side_of(leg) == "yes" else 1.0 - float(py)
            return {"model_p": round(min(max(val, 0.0), 1.0), 4), "generated": mdl["generated"] or rp.get("_generated"),
                    "source": "data/predictions/rare/nba_rare_%s.json" % day, "player_rec": rp}
        if rp and mk:
            m = (rp.get("markets") or {}).get(mk)
            rung = _f(leg.get("rung"))
            if rung is None:
                rung = _f(str(leg.get("ticker") or "").split("-")[-1])
            if m and rung is not None and m.get("pmf"):
                yes = _pmf_ge(m["pmf"], rung)
                val = yes if side_of(leg) == "yes" else 1.0 - yes
                return {"model_p": round(min(max(val, 0.0), 1.0), 4), "generated": mdl["generated"] or rp.get("_generated"),
                        "source": "data/predictions/rare/nba_rare_%s.json" % day, "player_rec": rp}
    if not mk:
        return None
    p = mdl["players"].get(norm(player))
    if not p:
        return None
    m = (p.get("markets") or {}).get(mk)
    rung = _f(leg.get("rung"))
    if rung is None:
        rung = _f(str(leg.get("ticker") or "").split("-")[-1])
    if not m or rung is None or not m.get("pmf"):
        return None
    yes = _pmf_ge(m["pmf"], rung)
    if yes is None:
        return None
    val = yes if side_of(leg) == "yes" else 1.0 - yes
    out = {"model_p": round(min(max(val, 0.0), 1.0), 4), "generated": mdl["generated"], "source": mdl["path"],
           "player_rec": p}
    if sport == "nba":
        try:
            from research.live_snipe.promoted_mainline_models import promote_nba_prop
            out = promote_nba_prop(leg, out, mk)
        except Exception:  # noqa: BLE001
            pass
    return out


def recorded_model(leg: Mapping[str, Any]) -> tuple:
    # GB-228: a leg already stamped by this gate carries its in-house pre-recalibration value.
    # Re-gating uses that value (never the recalibrated model_p again: no double recalibration).
    if leg.get("canonical_version") == CANONICAL_VERSION and _f(leg.get("canonical_model_p")) is not None:
        return (_f(leg.get("canonical_model_p")), leg.get("canonical_model_generated"),
                leg.get("canonical_model_source"), "canonical_inhouse_model")
    cal = str(leg.get("cal_source") or "")
    if cal.startswith("v2"):
        raw = _f(leg.get("raw_model_p"))
        return raw, leg.get("model_generated"), leg.get("model_source"), "v2_market_anchored_used_raw_model"
    src = str(leg.get("prob_source") or "")
    msrc = str(leg.get("model_source") or "").strip().lower()
    _non_model = ("live_market_price", "market_price", "market", "kalshi_mid", "mid", "sharp", "market_fallback", "no_model_p")
    if msrc in _non_model:
        return None, None, None, "non_model_source_rejected:" + msrc
    if src in ("sharp", "market", "market_fallback", "NO_MODEL_P") and not leg.get("model_source"):
        return None, None, None, "market_or_sharp_price_not_model"
    mp = _f(leg.get("model_p"))
    if mp is None:
        mp = _f(leg.get("p_cal"))
    return mp, leg.get("model_generated"), leg.get("model_source"), ""


def load_injuries(now: datetime) -> dict:
    out = {}
    for sport in ("nba", "nhl", "ncaab", "nfl", "ncaaf"):
        files = sorted(glob.glob(str(ROOT / "research" / "availability" / "snapshots" / "*" / ("%s_inj_*.json" % sport))),
                       key=os.path.getmtime)
        files = [f for f in files if os.path.getmtime(f) <= now.timestamp() + 60] or files
        if not files:
            out[sport] = {"ok": False, "why": "no snapshot", "players": {}}
            continue
        f = files[-1]
        try:
            d = json.loads(Path(f).read_text())
        except (OSError, ValueError):
            out[sport] = {"ok": False, "why": "unreadable snapshot", "players": {}}
            continue
        t = _ts(d.get("timestamp")) or datetime.fromtimestamp(os.path.getmtime(f), timezone.utc)
        players = {}
        for team in d.get("injuries") or []:
            for i in team.get("injuries") or []:
                nm = norm((i.get("athlete") or {}).get("displayName"))
                if nm:
                    players[nm] = str(i.get("status") or "")
        age = (now - t).total_seconds() / 3600
        out[sport] = {"ok": age <= MAX_INJURY_AGE_H, "age_h": round(age, 2), "players": players,
                      "file": os.path.relpath(f, ROOT), "why": "" if age <= MAX_INJURY_AGE_H else "stale injury snapshot"}
    return out


def refresh_trades() -> Optional[Path]:
    import urllib.request
    from bs4 import BeautifulSoup
    res = {}
    for sp in ("nba", "nhl", "nfl"):
        try:
            req = urllib.request.Request("https://www.cbssports.com/%s/transactions/" % sp,
                                         headers={"User-Agent": "Mozilla/5.0"})
            html = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
        except Exception:
            continue
        s = BeautifulSoup(html, "html.parser")
        rows, day = [], None
        for el in s.find_all(["h4", "table"]):
            if el.name == "h4":
                day = el.get_text(" ", strip=True)
                continue
            for tr in el.select("tr"):
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
                if len(cells) >= 3 and cells[0] != "Team":
                    rows.append({"date": day, "team": cells[0], "player": cells[1], "transaction": cells[2]})
        res[sp] = rows
    if not res:
        return None
    TRADE_DIR.mkdir(parents=True, exist_ok=True)
    p = TRADE_DIR / ("cbs_transactions_%s.json" % datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    p.write_text(json.dumps({"fetched_at": datetime.now(timezone.utc).isoformat(), "sports": res}))
    return p


def load_trades(now: datetime, allow_refresh: bool = False) -> dict:
    files = sorted(glob.glob(str(TRADE_DIR / "cbs_transactions_*.json")), key=os.path.getmtime)
    if allow_refresh:
        newest_age = (now.timestamp() - os.path.getmtime(files[-1])) / 3600 if files else 1e9
        if newest_age > 6:
            try:
                refresh_trades()
            except Exception:
                pass
            files = sorted(glob.glob(str(TRADE_DIR / "cbs_transactions_*.json")), key=os.path.getmtime)
    if not files:
        files = sorted(glob.glob(str(ROOT / "research" / "live_snipe" / "dec29_*" / "cbs_transactions.json")),
                       key=os.path.getmtime)
    if not files:
        return {"ok": False, "why": "no trade feed", "players": {}}
    f = files[-1]
    try:
        d = json.loads(Path(f).read_text())
    except (OSError, ValueError):
        return {"ok": False, "why": "unreadable trade feed", "players": {}}
    t = _ts(d.get("fetched_at")) or datetime.fromtimestamp(os.path.getmtime(f), timezone.utc)
    sports = d.get("sports") or {k: v for k, v in d.items() if isinstance(v, list)}
    players: dict = {}
    for sp, rows in sports.items():
        for r in rows or []:
            parts = str(r.get("player") or "").split()
            nm = norm(" ".join(parts[len(parts) // 2:])) if len(parts) >= 2 else norm(" ".join(parts))
            try:
                dt = datetime.strptime(str(r.get("date")), "%A, %B %d, %Y").replace(tzinfo=PT)
            except (TypeError, ValueError):
                dt = None
            players.setdefault(sp.lower(), {}).setdefault(nm, []).append(
                {"date": dt, "transaction": r.get("transaction"), "team": r.get("team")})
    age = (now - t).total_seconds() / 3600
    return {"ok": age <= MAX_TRADE_FEED_AGE_H, "age_h": round(age, 2), "players": players,
            "file": os.path.relpath(f, ROOT), "why": "" if age <= MAX_TRADE_FEED_AGE_H else "stale trade feed"}


_NHL_LINES: Optional[list] = None


def nhl_role(player: str) -> Optional[str]:
    global _NHL_LINES
    if _NHL_LINES is None:
        db = ROOT / "data" / "lineups.db"
        _NHL_LINES = []
        if db.exists():
            try:
                c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
                _NHL_LINES = c.execute("select name, groupIdentifier, snapshot_day from dfo_lines "
                                       "where categoryIdentifier='ev'").fetchall()
                c.close()
            except sqlite3.Error:
                _NHL_LINES = []
    want = norm(player)
    days = sorted({r[2] for r in _NHL_LINES}, reverse=True)
    for d in days[:3]:
        for nm, grp, sd in _NHL_LINES:
            if sd == d and norm(nm) == want:
                return grp
    return None


# GB-198: optional extra leg filters from research/bulletproof (JSON preferred, else the .md).
EXTRA_FILTER_JSON = ROOT / "research/bulletproof/leg_filters_2026-12-30.json"
EXTRA_FILTER_MD = ROOT / "research/bulletproof/leg_filters_2026-12-30.md"
_FILTER_KEYS = {
    "exclude_series", "exclude_tickers", "exclude_players", "exclude_sports", "exclude_teams",
    "min_model_p", "min_side_ask", "min_projected_minutes", "props_only", "game_lines_only",
    "max_model_age_h", "allowed_sports",
}


def _filters_from_md(text: str) -> dict:
    import re as _re
    m = _re.search(r"```json\s*(\{.*?\})\s*```", text, _re.S)
    if m:
        return json.loads(m.group(1))
    out: dict = {}
    for raw in text.splitlines():
        line = raw.strip().lstrip("-* ").strip()
        mm = _re.match(r"`?([a-z_]+)`?\s*[:=]\s*(.+)$", line)
        if not mm or mm.group(1) not in _FILTER_KEYS:
            continue
        k, v = mm.group(1), mm.group(2).strip().strip("`")
        if k in ("min_model_p", "min_side_ask", "min_projected_minutes", "max_model_age_h"):
            out[k] = float(v.rstrip("%")) / (100.0 if v.endswith("%") else 1.0)
        elif k in ("props_only", "game_lines_only"):
            out[k] = v.lower() in ("1", "true", "yes", "on")
        else:
            out[k] = [x.strip().strip("`'\"") for x in v.strip("[]").split(",") if x.strip()]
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
            return {"present": True, "ok": True, "filters": f, "source": str(path.relative_to(ROOT)), "why": ""}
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
    if f.get("min_projected_minutes") is not None and info.get("is_prop") and pm is not None \
            and pm < float(f["min_projected_minutes"]):
        reasons.append("extra_filter projected_minutes %.1f < %.1f" % (pm, float(f["min_projected_minutes"])))
    if f.get("props_only") and not info.get("is_prop"):
        reasons.append("extra_filter props_only")
    if f.get("game_lines_only") and info.get("is_prop"):
        reasons.append("extra_filter game_lines_only")
    return reasons


def check_leg(leg: Mapping[str, Any], *, floor: float, now: datetime, injuries: dict, trades: dict,
              max_model_age_h: float = MAX_MODEL_AGE_H,
              extra: Optional[dict] = None, live_override: Optional[dict] = None) -> dict:
    reasons = []
    info: dict = {"ticker": leg.get("ticker") or leg.get("market_ticker"), "side": side_of(leg),
                  "sport": sport_of(leg), "player": leg.get("player")}
    ask = side_ask_of(leg)
    info["side_ask"] = ask
    prop = is_prop(leg)
    info["is_prop"] = prop

    if live_override is not None:
        mp, gen, src = live_override.get("model_p"), live_override.get("generated"), live_override.get("source")
        info["model_note"] = "live_state_model"
        info["game_state"] = "in"
        info.update(live_override.get("info") or {})
        reasons.extend(live_override.get("reasons") or [])
        if mp is not None:
            mp = _f(mp)
            if mp is None or not 0.0 <= mp <= 1.0:
                reasons.append("invalid_live_model_p")
                mp = None
    else:
        mp, gen, src, note = recorded_model(leg)
        if note:
            info["model_note"] = note
    lookup = prop_model_lookup(leg) if prop else None
    _is_ncaab_ml = (not prop) and series_of(leg).upper() == "KXNCAAMBGAME"
    if live_override is None and not prop and (mp is None or _is_ncaab_ml):
        # GB-198 / GB-209: game lines get an in-house model probability (and NCAAB ML gets promoted ens_res when enabled).
        try:
            from research.live_snipe.game_line_model import game_model_lookup
            gl = game_model_lookup(leg)
        except Exception as exc:  # noqa: BLE001
            gl = None
            info["game_model_error"] = "%s: %s" % (type(exc).__name__, exc)
        if gl is not None and (mp is None or "gb209_ncaab_ml_ens_v1" in str(gl.get("source") or "")):
            mp, gen, src = gl["model_p"], gl["generated"], gl["source"]
            info["model_note"] = "game_line_model"
    if live_override is None and lookup is not None:
        g_rec = _ts(gen)
        if mp is None or g_rec is None or lookup["generated"] >= g_rec or str(leg.get("cal_source") or "").startswith("v2"):
            mp, gen, src = lookup["model_p"], lookup["generated"].isoformat(), lookup["source"]
            info["model_note"] = "recomputed_from_latest_forecast"
    info.update(model_p=mp, model_generated=str(gen) if gen else None, model_source=src)
    if mp is None:
        reasons.append("no_model_p")
    else:
        g = _ts(gen)
        if g is None:
            reasons.append("model_undated")
        else:
            age = (now - g).total_seconds() / 3600
            info["model_age_h"] = round(age, 2)
            if age > max_model_age_h:
                reasons.append("stale_model (%.1fh old)" % age)
        if mp < floor - 1e-9:
            reasons.append("model_p %.4f < floor %.2f" % (mp, floor))
        if ask is None:
            reasons.append("no_side_ask")
        elif mp < ask - 1e-9:
            reasons.append("model_p %.4f < side_ask %.4f" % (mp, ask))
        # GB-211: forward-results recalibration (MB_FORWARD_RECAL, default ON). Adds reasons only:
        # recal_p = min(model_p, forward curve) must be >= floor and >= side_ask + Kalshi fee.
        # Missing/unreadable artifact or flag off -> current behavior unchanged.
        try:
            from research.live_snipe import forward_recal as _fr
            _rr, _ri = _fr.gate_reasons(mp, ask, floor, leg)
            info.update(_ri)
            reasons.extend(_rr)
        except Exception as exc:  # noqa: BLE001
            info["forward_recal"] = "error: %s: %s" % (type(exc).__name__, exc)
        # GB-228 (N-20261230-01): pregame projection sanity vs the market main line, all sports.
        if live_override is None:
            try:
                from research.live_snipe import projection_sanity as _ps
                _pr, _pi = _ps.check(leg)
                info.update(_pi)
                reasons.extend(_pr)
            except Exception as exc:  # noqa: BLE001
                info["projection_sanity"] = "error: %s: %s" % (type(exc).__name__, exc)

    if prop:
        sport = sport_of(leg).lower()
        player = leg.get("player") or str(leg.get("title") or "").replace("NO:", "").split(":")[0]
        if sport == "nba":
            pm = _f(leg.get("projected_minutes"))
            rec = (lookup or {}).get("player_rec") or {}
            if rec.get("projected_minutes") is not None:
                pm = _f(rec.get("projected_minutes"))
            info["projected_minutes"] = pm
            if pm is None:
                reasons.append("no_projected_minutes")
            elif pm < NBA_MIN_PROJECTED_MINUTES:
                reasons.append("projected_minutes %.1f < %.0f" % (pm, NBA_MIN_PROJECTED_MINUTES))
            if rec.get("blowout_high") is True and side_of(leg) == "yes":
                reasons.append("blowout_risk")
        elif sport == "nhl":
            grp = nhl_role(player)
            info["nhl_line"] = grp
            if grp is None:
                reasons.append("nhl_role_unknown")
            elif grp not in NHL_SOLID_GROUPS:
                reasons.append("nhl_role_low_minutes (%s)" % grp)
        else:
            reasons.append("prop_role_check_unavailable_for_%s" % (sport or "unknown"))
        inj = injuries.get(sport) or {"ok": False, "why": "no injury snapshot", "players": {}}
        if not inj.get("ok"):
            reasons.append("injury_feed_unavailable_or_stale (%s)" % inj.get("why"))
        st = (inj.get("players") or {}).get(norm(player))
        info["injury_status"] = st
        if st and st.strip().lower() not in OK_INJURY and BAD_INJURY.search(st):
            reasons.append("injury_status %s" % st)
        rec_status = str(leg.get("injury_status") or "")
        if rec_status and rec_status.strip().lower() not in OK_INJURY and BAD_INJURY.search(rec_status):
            reasons.append("injury_status %s (leg record)" % rec_status)
        if not trades.get("ok"):
            reasons.append("trade_feed_unavailable_or_stale (%s)" % trades.get("why"))
        moves = ((trades.get("players") or {}).get(sport) or {}).get(norm(player)) or []
        for mv in moves:
            # GB-198: a re-signing/extension keeps the player on the same team and role.
            if re.search(r"re-?sign|extension|exercis", str(mv.get("transaction") or ""), re.I) and \
                    not re.search(r"trade|waiv", str(mv.get("transaction") or ""), re.I):
                continue
            if mv["date"] is None or 0 <= (now - mv["date"]).days <= TRADE_LOOKBACK_DAYS:
                reasons.append("recent_transaction: %s (%s)" % (
                    mv["transaction"], mv["date"].date() if mv["date"] else "?"))
                break
    reasons.extend(extra_filter_reasons(leg, info, extra or load_extra_filters()))
    return {"ok": not reasons, "reasons": reasons, **info}


def _live_override(leg: Mapping[str, Any], g: dict, ctx, *, floor: float, now: datetime,
                   max_model_age_h: float, injuries: dict) -> dict:
    from research.live_snipe import live_gate_model as live
    side = str(leg.get("side") or "").lower()
    if side not in ("yes", "no"):
        raise ValueError("invalid contract side")
    status = leg.get("market_status")
    if status is not None and str(status).lower() not in ("active", "open"):
        raise ValueError("market is %s" % status)
    checked = dict(leg, ticker=leg.get("ticker") or leg.get("market_ticker"))
    reasons = []
    ask = side_ask_of(leg)
    if ask is None or not 0.0 < ask <= 1.0:
        reasons.append("invalid_side_ask")
    if is_prop(checked):
        p, generated, source, info = live.prop_probability(ctx, checked, g, injuries)
        gen = _ts(generated)
        if gen is None:
            reasons.append("model_undated")
        elif (now - gen).total_seconds() < -300:
            reasons.append("live prop forecast timestamp is in the future")
    else:
        f = ctx.forecast(g)
        p, confirmation, source, needs_confirmation = live.game_probabilities(checked, g, f)
        generated, info = g["observed_at"], {}
        info["live_confirmation_p"] = confirmation
        if needs_confirmation:
            c = _f(confirmation)
            if c is None or not 0.0 <= c <= 1.0:
                reasons.append("no live state confirmation")
            elif c < 0.80:
                reasons.append("live state %.3f" % c)
    if f_age_bad(g):
        reasons.append("live game state stale")
    # The live forecast timestamp must itself be recent. Prop overrides retain the
    # underlying forecast timestamp so the normal freshness check still applies.
    if not is_prop(checked):
        observed = _ts(generated)
        if observed is None or abs((datetime.now(timezone.utc) - observed).total_seconds()) > live.MAX_LIVE_AGE_S:
            reasons.append("live game state stale")
    return {"model_p": p, "generated": generated, "source": source, "info": info, "reasons": reasons}


def f_age_bad(g: dict) -> bool:
    import time
    from research.live_snipe import live_gate_model as live
    return time.monotonic() - float(g["fetched"]) > live.MAX_LIVE_AGE_S


def gate_legs(legs: Iterable[Mapping[str, Any]], *, floor: float = DEFAULT_FLOOR, ticket: str = "",
              path: str = "", now: Optional[datetime] = None, log: bool = True,
              allow_trade_refresh: bool = False, max_model_age_h: float = MAX_MODEL_AGE_H,
              live_routing: bool = False) -> dict:
    now = now or datetime.now(timezone.utc)
    legs = [dict(l) for l in legs or []]
    injuries = load_injuries(now)
    trades = load_trades(now, allow_refresh=allow_trade_refresh)
    extra = load_extra_filters()
    if extra.get("ok") and (extra.get("filters") or {}).get("max_model_age_h") is not None:
        max_model_age_h = min(max_model_age_h, float(extra["filters"]["max_model_age_h"]))
    kept, rejected = [], []
    live_ctx = None
    if live_routing:
        from research.live_snipe import live_gate_model
        live_ctx = live_gate_model.Context(now)
        live_ctx.prefetch(legs)
    for l in legs:
        try:
            override = None
            checked = l
            if live_ctx is not None:
                g = live_ctx.resolve(l)
                if g["state"] == "in":
                    override = _live_override(l, g, live_ctx, floor=floor, now=now,
                                              max_model_age_h=max_model_age_h, injuries=injuries)
                    if override.get("info", {}).get("player"):
                        checked = dict(l, player=override["info"]["player"])
                elif g["state"] != "pre":
                    raise ValueError("unknown game state")
            v = check_leg(checked, floor=floor, now=now, injuries=injuries, trades=trades,
                          max_model_age_h=max_model_age_h, extra=extra,
                          **({"live_override": override} if override is not None else {}))
        except Exception as exc:
            v = {"ok": False, "reasons": ["gate_error: %s: %s" % (type(exc).__name__, exc)],
                 "ticker": l.get("ticker"), "side": side_of(l)}
        if v["ok"]:
            l["model_gate"] = {"version": GATE_VERSION, "ok": True, "model_p": v.get("model_p")}
            if v.get("recal_p") is not None:
                l["model_gate"]["recal_p"] = v.get("recal_p")
            if v.get("model_note") == "live_state_model":
                l["model_gate"].update(source=v.get("model_source"), game_state="in")
            if canonical_enabled():
                l["model_gate"]["canonical_version"] = CANONICAL_VERSION
                stamp_canonical(l, v)
            kept.append(l)
        else:
            rejected.append(v)
    summary = {"gate": GATE_VERSION, "ticket": ticket, "path": path, "floor": floor,
               "checked_at_utc": now.isoformat(), "n_legs": len(legs), "kept": len(kept),
               "rejected": len(rejected),
               "extra_filters": {k: extra.get(k) for k in ("present", "ok", "source", "why")}
                                | {"filters": extra.get("filters")},
               "injury_feeds": {k: {kk: vv for kk, vv in v.items() if kk != "players"} for k, v in injuries.items()},
               "trade_feed": {k: v for k, v in trades.items() if k != "players"}}
    if log and rejected:
        try:
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG_PATH, "a") as fh:
                for v in rejected:
                    fh.write(json.dumps({"ts_utc": now.isoformat(), "ticket": ticket, "path": path,
                                         "floor": floor, **v}, default=str) + "\n")
        except OSError:
            pass
    return {"kept": kept, "rejected": rejected, "summary": summary}


def require_all_legs(legs, **kw) -> dict:
    res = gate_legs(legs, **kw)
    if not res["kept"] and not res["rejected"]:
        raise RuntimeError("mandatory model gate: no legs supplied; refusing")
    if res["rejected"]:
        raise ModelGateRejected("mandatory model gate rejected %d/%d legs: %s" % (
            len(res["rejected"]), len(res["kept"]) + len(res["rejected"]),
            json.dumps([{k: r.get(k) for k in ("ticker", "side", "reasons")} for r in res["rejected"]])[:1500]),
            rejected=[{k: r.get(k) for k in ("ticker", "side", "reasons")} for r in res["rejected"]])
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Dry-run the mandatory model gate on a legs/receipt JSON file.")
    ap.add_argument("file")
    ap.add_argument("--floor", type=float, default=DEFAULT_FLOOR)
    ap.add_argument("--now", default=None)
    ap.add_argument("--refresh-trades", action="store_true")
    a = ap.parse_args()
    d = json.loads(Path(a.file).read_text())
    legs = d.get("legs") if isinstance(d, dict) else d
    now = _ts(a.now) if a.now else None
    res = gate_legs(legs, floor=a.floor, ticket=Path(a.file).name, path="cli", now=now, log=False,
                    allow_trade_refresh=a.refresh_trades)
    print(json.dumps(res["summary"], indent=1, default=str))
    for r in res["rejected"][:200]:
        print("REJECT", r.get("ticker"), r.get("side"), r["reasons"])
