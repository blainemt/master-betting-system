"""Live hard constraint for v2: exclude alt lines that contradict the model's main-line lean.

This is only a filter. The full selector in research/creative/side_first_selector.py remains shadow-only.
"""
import glob
import json
import math
import os
import re
import statistics
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

MON = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
PROP = {
    "PTS": "player_points", "REB": "player_rebounds", "AST": "player_assists",
    "3PT": "player_threes", "PRA": "player_points_rebounds_assists",
    "SOG": "player_shots_on_goal", "GOAL": "player_goals",
}


def num(x):
    try:
        if x is None or isinstance(x, bool):
            return None
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(w for w in re.sub(r"[^a-z ]", " ", s).split() if w not in ("jr", "sr", "ii", "iii", "iv"))


def parse(l):
    p = str(l.get("ticker") or l.get("market_ticker") or "").split("-")
    if len(p) < 2:
        return None
    s = p[0].upper().replace("PROT", "")
    kind = None
    if "PROT" in p[0].upper() or l.get("kind") == "prot_prop" or len(p) >= 4:
        kind = "prop"
    elif s.endswith("TEAMTOTAL"):
        kind = "teamtotal"
    elif s.endswith("TOTAL"):
        kind = "total"
    elif s.endswith("SPREAD"):
        kind = "spread"
    if kind is None:
        return None
    subj = ""
    if kind == "prop":
        subj = p[2] if len(p) > 2 else ""
    elif kind in ("spread", "teamtotal"):
        subj = re.sub(r"[-+]?\d+(\.\d+)?$", "", p[2]) if len(p) > 2 else ""
    from research.live_snipe.period_model import parse_period
    return {"kind": kind, "series": s, "game": p[1], "subject": subj, "group": (s, p[1], subj), "parts": p, "period": parse_period(s)}


def strike(m):
    k = num(m.get("floor_strike"))
    if k is not None:
        return k
    if num(m.get("line")) is not None:
        return num(m.get("line"))
    info = parse(m)
    if not info:
        return None
    p = info["parts"]
    if info["kind"] == "prop":
        n = num(p[3]) if len(p) > 3 else num(m.get("rung"))
        return n - 0.5 if n is not None else None
    tail = p[2] if len(p) > 2 else ""
    mt = re.search(r"(\d+(?:\.\d+)?)$", tail)
    return float(mt.group(1)) - 0.5 if mt else None


def midpoint(m):
    b, a = num(m.get("yes_bid_dollars", m.get("yes_bid"))), num(m.get("yes_ask_dollars", m.get("yes_ask")))
    if b is None or a is None:
        side_a, side_b = num(m.get("side_ask")), num(m.get("side_bid"))
        if side_a is None or side_b is None:
            return None
        if m.get("side") == "yes":
            a, b = side_a, side_b
        elif m.get("side") == "no":
            a, b = 1 - side_b, 1 - side_a
        else:
            return None
    if a > 1 or b > 1:
        a, b = a / 100.0, b / 100.0
    if not (0 <= b <= a <= 1) or (a == 0 and b == 0):
        return None
    return (a + b) / 2


def sport_of(info):
    s = info["series"][2:]
    for prefix, sport in (("NCAAWB", "ncaawb"), ("NCAAMB", "ncaab"), ("NCAAB", "ncaab"),
                          ("NCAAF", "ncaaf"), ("NBA", "nba"), ("NHL", "nhl"),
                          ("NFL", "nfl"), ("MLB", "mlb")):
        if s.startswith(prefix):
            return sport
    return ""


def date_of(info, slate=None):
    g = info["game"]
    try:
        return "20%02d-%02d-%02d" % (int(g[:2]), MON[g[2:5]], int(g[5:7]))
    except (KeyError, ValueError):
        return slate


def decision(side, line, main, lean):
    """Return a rejection reason, or None when the leg follows the main-line lean."""
    side = str(side or "").lower()
    if lean == "over":
        if side == "yes" and line < main:
            return None
    elif lean == "under":
        if side == "no" and line > main:
            return None
    else:
        return "side-first: no directional lean on main line %.1f" % main
    allowed = "YES below" if lean == "over" else "NO above"
    return "side-first: model leans %s on main line %.1f; %s %.1f rejected (allowed: %s %.1f)" % (
        lean, main, side.upper(), line, allowed, main)


def signed(v):
    if v is None or not math.isfinite(v):
        return None
    return "over" if v > 0 else "under" if v < 0 else "neutral"


class Context:
    def __init__(self, repo, slate, markets=None, fetch=None):
        self.repo = Path(repo)
        self.slate = slate
        self.fetch = fetch
        self.cache = {}
        self.groups = {}
        self.loaded = set()
        self.errors = []
        self.stats = {"checked": 0, "aligned": 0, "rejected": 0, "missing": 0, "moneyline_or_other": 0}
        self.add((markets or {}).values(), priority=1)

    def add(self, markets, priority=1):
        for m in markets:
            if not isinstance(m, dict) or not m.get("ticker"):
                continue
            info = parse(m)
            if not info:
                continue
            mid, k = midpoint(m), strike(m)
            if mid is None or k is None:
                continue
            g = self.groups.setdefault(info["group"], {})
            # Prefer the unprotected contract at equal freshness.
            rank = (priority, 0 if "PROT" in str(m["ticker"]).split("-")[0] else 1)
            old = g.get(k)
            if old is None or rank >= old[0]:
                g[k] = (rank, mid)

    def read(self, key, fn, default=None):
        if key not in self.cache:
            try:
                self.cache[key] = fn()
            except Exception as e:
                self.errors.append("%s: %s" % (key, type(e).__name__))
                self.cache[key] = default
        return self.cache[key]

    def json(self, path):
        path = Path(path)
        return self.read(str(path), lambda: json.loads(path.read_text()), {})

    def preload(self, legs):
        series = set()
        for l in legs:
            info = parse(l)
            if info and info["series"] not in self.loaded:
                series.add(info["series"])
        if not series:
            return

        def load(s):
            rows = []
            for suffix in ("", "PROT"):
                name = s + suffix + ".json"
                for folder in ("research/creative/work/shadow_markets", "research/creative/work/dec30"):
                    p = self.repo / folder / name
                    try:
                        age = time.time() - p.stat().st_mtime
                        if folder.endswith("dec30") and self.slate != "2026-12-30":
                            continue
                        if age <= 36 * 3600:
                            d = json.loads(p.read_text())
                            if isinstance(d, list):
                                rows.extend(d)
                                break
                    except (OSError, ValueError):
                        pass
            live, err = [], None
            if self.fetch:
                try:
                    cursor = ""
                    for _ in range(20):
                        path = "/trade-api/v2/markets?series_ticker=%s&status=open&limit=1000" % quote(s)
                        if cursor:
                            path += "&cursor=" + quote(cursor, safe="")
                        status, body = self.fetch("GET", path, None)
                        if status != 200 or not isinstance(body, dict):
                            err = "HTTP %s" % status
                            break
                        live.extend(body.get("markets") or [])
                        cursor = body.get("cursor")
                        if not cursor:
                            break
                except Exception as e:
                    err = type(e).__name__
            return s, rows, live, err

        with ThreadPoolExecutor(max_workers=min(8, len(series))) as ex:
            for s, rows, live, err in ex.map(load, sorted(series)):
                self.add(rows, priority=0)
                self.add(live, priority=2)
                self.loaded.add(s)
                if err:
                    self.errors.append("%s markets: %s" % (s, err))

    def main_line(self, l, info):
        k = num(l.get("main_line"))
        if k is not None:
            return k, "leg.main_line"
        self.preload([l])
        g = self.groups.get(info["group"]) or {}
        if g:
            k = min(g, key=lambda x: (abs(g[x][1] - 0.5), x))
            if abs(g[k][1] - 0.5) <= 0.25:
                return k, "kalshi_ladder"
        return None, None

    def prop(self, l, info, main, date, sport):
        def load():
            files = [p for p in glob.glob(str(self.repo / "data/predictions" / ("%s_%s*.json" % (sport, date))))
                     if not p.endswith(".provenance.json")]
            if not files:
                return {}
            d = json.loads(Path(max(files, key=os.path.getmtime)).read_text())
            return {norm(v.get("display") or k): v for k, v in (d.get("players") or {}).items() if isinstance(v, dict)}

        player = l.get("player") or str(l.get("yes_sub_title") or l.get("title") or "").split(":")[0]
        players = self.read(("players", sport, date), load, {})
        p = players.get(norm(player)) or {}
        suffix = info["series"][2:]
        for prefix in ("NCAAF", "NCAAMB", "NCAAB", "NBA", "NHL", "NFL", "MLB"):
            if suffix.startswith(prefix):
                suffix = suffix[len(prefix):]
                break
        markets = p.get("markets") or {}
        m = markets.get(PROP.get(suffix, "")) or {}
        if suffix == "SOG" and not m:
            m = next((v for k, v in markets.items() if "shot" in k), {}) or {}
        pmf = m.get("pmf")
        if isinstance(pmf, list) and pmf:
            try:
                total = sum(float(x) for x in pmf)
                over = sum(float(x) for i, x in enumerate(pmf) if i > main)
                under = sum(float(x) for i, x in enumerate(pmf) if i < main)
                if total > 0:
                    return signed(over - under), (num(m.get("mean")) if m.get("mean") is not None else
                                                   sum(i * float(x) for i, x in enumerate(pmf)) / total), "predictions_pmf"
            except (TypeError, ValueError):
                pass
        mean = num(m.get("mean"))
        if mean is None and suffix == "PRA":
            vals = [num((markets.get(k) or {}).get("mean")) for k in ("player_points", "player_rebounds", "player_assists")]
            if all(v is not None for v in vals):
                mean = sum(vals)
        source = "predictions_mean"
        if mean is None:
            mean = num(l.get("model_mean"))
            source = "leg.model_mean"
        return (signed(mean - main) if mean is not None else None), mean, source

    def team_projection(self, info, date, sport):
        samples, value, source = [], None, None
        t = info["subject"]
        if sport == "ncaab":
            em = self.json(self.repo / "research/ncaab/capture/event_game_map.json")
            e = em.get(info["game"]) if isinstance(em, dict) else None
            if not e:
                return None, None

            def load():
                import pandas as pd
                fs = sorted(glob.glob(str(self.repo / "research/ncaab/capture/forecasts/forecast_*.parquet")))
                if not fs:
                    return {}
                df = pd.read_parquet(fs[-1], columns=["game_id", "mean_total", "mean_margin"])
                return {str(r.game_id): (r.mean_total, r.mean_margin) for r in df.itertuples()}

            row = self.read(("ncaab",), load, {}).get(str(e.get("game_id")))
            if not row:
                return None, None
            total, margin = num(row[0]), num(row[1])
            period = info.get("period")
            if period:
                from research.live_snipe.period_model import period_scale
                sc = period_scale("NCAAB", period)
                if not sc:
                    return None, None
                eh = (total + margin) / 2.0 if (total is not None and margin is not None) else None
                ea = (total - margin) / 2.0 if (total is not None and margin is not None) else None
                if eh is not None and ea is not None:
                    total = eh * sc[0] + ea * sc[1]
                    margin = eh * sc[0] - ea * sc[1]
            code = info["game"][7:]
            home = code.endswith(t) and not code.startswith(t)
            if info["kind"] == "total":
                value = total
            elif info["kind"] == "spread" and margin is not None:
                value = margin if home else -margin
            elif info["kind"] == "teamtotal" and margin is not None and total is not None:
                value = (total + margin) / 2 if home else (total - margin) / 2
            return value, ("ncaab_forecast_" + period if period else "ncaab_forecast")

        lg = "cfb" if sport == "ncaaf" else sport
        d = self.json(self.repo / "data/model_gate_cache" / ("gamelines_%s_%s.json" % (lg, date)))
        g = (d.get("games") or {}).get(info["game"][7:]) if isinstance(d, dict) else None
        if not g:
            return None, None

        period = info.get("period")
        sc = None
        if period:
            from research.live_snipe.period_model import period_scale
            sc = period_scale(sport, period)
            if not sc:
                return None, None

        def make():
            out = []
            for row in g.get("samples") or []:
                h, a = float(row[0]), float(row[1])
                if sc:
                    h, a = h * sc[0], a * sc[1]
                if info["kind"] == "total":
                    out.append(h + a)
                elif t == (g.get("home") or {}).get("kalshi"):
                    out.append(h - a if info["kind"] == "spread" else h)
                elif t == (g.get("away") or {}).get("kalshi"):
                    out.append(a - h if info["kind"] == "spread" else a)
            return out

        samples = self.read(("samples", sport, date, info["group"]), make, [])
        if samples:
            return sorted(samples), ("gameline_sim_" + period if period else "gameline_sim")
        h, a = num(g.get("home_mean")), num(g.get("away_mean"))
        if h is not None and a is not None:
            if sc:
                h, a = h * sc[0], a * sc[1]
            if info["kind"] == "total":
                value = h + a
            elif t == (g.get("home") or {}).get("kalshi"):
                value = h - a if info["kind"] == "spread" else h
            elif t == (g.get("away") or {}).get("kalshi"):
                value = a - h if info["kind"] == "spread" else a
        return value, ("gameline_mean_" + period if period else "gameline_mean")

    def evaluate(self, l):
        info = parse(l)
        if not info:
            return None, None
        main, main_source = self.main_line(l, info)
        line = strike(l)
        date, sport = date_of(info, self.slate), sport_of(info)
        if main is None and line is not None:
            # Lopsided games can list the near-even spread on the opposing team.
            if info["kind"] == "spread":
                choices = []
                for group, g in self.groups.items():
                    if (group[0] == info["group"][0] and group[1] == info["group"][1]
                            and group[2] != info["group"][2]):
                        for k, (_, mid) in g.items():
                            if abs(mid - .5) <= .25:
                                choices.append((abs(mid - .5), -float(k)))
                if choices:
                    main = min(choices)[1]
                    main_source = "kalshi_opposite_spread"
            # If neither side lists a near-even line, use the in-house model's
            # projected center. The selected alt must still be on that model's side.
            if main is None:
                if info["kind"] == "prop":
                    _, projection, _ = self.prop(l, info, line, date, sport)
                else:
                    projection, _ = self.team_projection(info, date, sport)
                if isinstance(projection, list):
                    projection = statistics.median(projection) if projection else None
                main = num(projection)
                if main is not None:
                    main_source = "model_center_no_even_market_line"
                # The center itself cannot express a direction; handle this case directly.
                if main is not None:
                    explicit = str(l.get("model_main_lean") or "").lower()
                    if explicit in ("over", "under"):
                        lean = explicit
                    else:
                        side = str(l.get("side") or "").lower()
                        if main < line:
                            lean = "under"
                        elif main > line:
                            lean = "over"
                        else:
                            lean = "neutral"
                        # Only the direction relative to the model center is needed below.
                    why = decision(l.get("side"), line, main, lean)
                    return why, {"status": "rejected" if why else "aligned", "lean": lean,
                                 "main_line": main, "line": line, "projection": num(projection),
                                 "source": "inhouse_model_center", "main_source": main_source}
        if main is None or line is None:
            return None, {"status": "missing", "missing": "main_line" if main is None else "line"}
        lean = str(l.get("model_main_lean") or "").lower()
        if lean in ("over", "under"):
            projection, source = None, "leg.model_main_lean"
        elif info["kind"] == "prop":
            lean, projection, source = self.prop(l, info, main, date, sport)
        else:
            projection, source = self.team_projection(info, date, sport)
            if isinstance(projection, list):
                over = sum(1 for x in projection if x > main)
                under = sum(1 for x in projection if x < main)
                lean = signed(over - under)
                projection = statistics.median(projection)
            else:
                lean = signed(projection - main) if projection is not None else None
        if lean is None:
            return None, {"status": "missing", "missing": "model_projection", "main_line": main}
        why = decision(l.get("side"), line, main, lean)
        return why, {"status": "rejected" if why else "aligned", "lean": lean, "main_line": main,
                     "line": line, "projection": projection, "source": source, "main_source": main_source}

    def conviction(self, l, detail):
        """Main-line model probability oriented to this leg. Ranking only; never changes the gate."""
        info = parse(l)
        if not info or not detail or detail.get("status") != "aligned":
            return None
        main = num(detail.get("main_line"))
        side = str(l.get("side") or "").lower()
        if main is None or side not in ("yes", "no"):
            return None
        date, sport = date_of(info, self.slate), sport_of(info)
        over, source = None, None
        if info["kind"] == "prop":
            player = l.get("player") or str(l.get("yes_sub_title") or l.get("title") or "").split(":")[0]
            players = self.cache.get(("players", sport, date))
            if players is None:
                self.prop(l, info, main, date, sport)
                players = self.cache.get(("players", sport, date)) or {}
            p = players.get(norm(player)) or {}
            suffix = info["series"][2:]
            for prefix in ("NCAAF", "NCAAMB", "NCAAB", "NBA", "NHL", "NFL", "MLB"):
                if suffix.startswith(prefix):
                    suffix = suffix[len(prefix):]
                    break
            markets = p.get("markets") or {}
            m = markets.get(PROP.get(suffix, "")) or {}
            if suffix == "SOG" and not m:
                m = next((v for k, v in markets.items() if "shot" in k), {}) or {}
            pmf = m.get("pmf")
            if isinstance(pmf, list) and pmf:
                vals = [float(x) for x in pmf]
                o = sum(x for i, x in enumerate(vals) if i > main)
                u = sum(x for i, x in enumerate(vals) if i < main)
                if o + u > 0 and all(math.isfinite(x) and x >= 0 for x in vals):
                    over, source = o / (o + u), "predictions_pmf"
            elif m.get("quantiles"):
                from research.live_snipe.prewarm_pool import _quantile_gt
                over = num(_quantile_gt(m["quantiles"], main))
                source = "predictions_quantiles"
        elif sport == "ncaab":
            from research.live_snipe import game_line_model as glm

            def load():
                return glm.ncaab_game_model_lookup(dict(l, side="yes", floor_strike=main, line=main))
            key = ("conviction_ncaab", info["group"], main, l.get("ticker") if not info["subject"] else "")
            m = self.cache.get(key)
            if key not in self.cache:
                m = load()
                self.cache[key] = m
            if m:
                over, source = num(m.get("model_p")), "ncaab_calibrated_forecast"
        else:
            projection, source = self.team_projection(info, date, sport)
            if isinstance(projection, list):
                o = sum(1 for x in projection if x > main)
                u = sum(1 for x in projection if x < main)
                if o + u:
                    over = o / (o + u)
                source = "gameline_sim"
        if over is None:
            explicit = num(l.get("model_p_main"))
            if explicit is not None and 0 <= explicit <= 1:
                over, source = explicit, "leg.model_p_main"
        if over is None or not 0 <= over <= 1:
            return {"main_conviction": 0.0, "conviction_source": "unavailable"}
        selected = over if side == "yes" else 1.0 - over
        g = self.groups.get(info["group"]) or {}
        market = g[main][1] if main in g else None
        market_side = (market if side == "yes" else 1.0 - market) if market is not None else None
        return {
            "model_p_main_over": round(over, 4),
            "model_p_main_side": round(selected, 4),
            "main_conviction": round(max(0.0, selected - 0.5), 4),
            "market_p_main_side": round(market_side, 4) if market_side is not None else None,
            "main_line_edge": round(selected - market_side, 4) if market_side is not None else None,
            "conviction_source": source,
        }

    def filter(self, legs):
        self.preload(legs)
        kept, dropped = [], []
        for l in legs:
            why, detail = self.evaluate(l)
            if detail is None:
                self.stats["moneyline_or_other"] += 1
                kept.append(l)
                continue
            if detail["status"] == "missing":
                self.stats["missing"] += 1
                kept.append(l)
                continue
            self.stats["checked"] += 1
            d = dict(l)
            d["side_first"] = detail
            if not why:
                # Annotation only. A missing distribution gives no ranking bonus.
                if not hasattr(self, "_conviction_cache"):
                    self._conviction_cache = {}
                inf = parse(l)
                ck = (inf["group"] if inf else None, l.get("side"), detail.get("main_line"),
                      norm(l.get("player") or str(l.get("yes_sub_title") or l.get("title") or "").split(":")[0]),
                      l.get("model_p_main"))
                if ck not in self._conviction_cache:
                    try:
                        self._conviction_cache[ck] = self.conviction(l, detail)
                    except Exception:
                        self._conviction_cache[ck] = {"main_conviction": 0.0, "conviction_source": "unavailable"}
                extra = self._conviction_cache[ck]
                if extra:
                    d["side_first"] = dict(detail, **extra)
            if why:
                self.stats["rejected"] += 1
                dropped.append({"ticker": l.get("ticker"), "side": l.get("side"), "title": l.get("title"),
                                "reasons": [why], "stage": "side_first", "side_first": detail})
            else:
                self.stats["aligned"] += 1
                kept.append(d)
        return kept, dropped


def enabled(cfg):
    return bool(cfg.get("side_first_gate", True))
