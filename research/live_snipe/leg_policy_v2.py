"""Leg policy v2 for fast_parlay_placer (PROPOSED; built on BP-92 commit f997903f1).

Every surviving leg gets a calibrated probability. It is written to model_p (original kept in
raw_model_p, source in cal_source) so BP-92's floor, swaps and inversion rebuild all use it.
The estimate is anchored on the market midpoint: the unprotected twin contract for *PROT props.
The in-house model and sportsbook consensus are required inputs and small modifiers.

Coverage by leg type (anything else is excluded):
  NBA props PTS/REB/AST/3PT/PRA  twin mid + 14% in-house model (capped 1pp), half-shrunk recalibration
  NBA props STL/BLK/STOCK/2D/3D  excluded (no in-house model)
  NHL props PTS/SOG              twin mid (fitted model weight 0); in-house model still required
  NFL props                      excluded (88% hit on 90%+ model legs; forecast gate not passed)
  Moneyline                      mid blended 60/40 with direct consensus; veto beyond 4pp
  Spread NO, team/game totals    mid; derived book estimate used only as an 8pp sanity veto
"""
import glob, json, math, re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DERIVED = ("derived", "margin_model", "normal_shift")


def load_cfg(path=None):
    return json.loads(Path(path or HERE / "leg_policy_v2.json").read_text())


def _f(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _ts(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return t if t.tzinfo else None
    except ValueError:
        return None


def _lg(p):
    p = min(max(p, 0.01), 0.99)
    return math.log(p / (1 - p))


def _ex(z):
    return 1 / (1 + math.exp(-z))


def parts(l):
    p = str(l.get("ticker") or l.get("market_ticker") or "").split("-")
    return p + [""] * (4 - len(p)) if len(p) < 4 else p


def is_prop(l):
    return "PROT" in parts(l)[0]


def game(l):
    s, g = parts(l)[:2]
    return s[2:5] + "|" + g


def _period_of(l):
    from research.live_snipe.period_model import parse_period
    return parse_period(parts(l)[0]) or "FG"


def _leg_team_code(l):
    x = parts(l)[2]
    m = re.match(r"^([A-Z]+)", x)
    return m.group(1) if m else ""


def multi_leg_per_game_enabled(cfg=None):
    if cfg is None:
        return True
    return bool(cfg.get("multi_leg_per_game", True))


def unit(l, cfg=None):
    """Distinct market unit for a leg (GB-214 multi-leg-per-game)."""
    s, g, x = parts(l)[:3]
    su = s.upper()
    if not multi_leg_per_game_enabled(cfg):
        if "PROT" in su:
            return ("player", game(l), x)
        if su.endswith("TOTAL"):
            return ("total", game(l))
        return ("side", game(l))
    per = _period_of(l)
    if "PROT" in su:
        return ("prop", game(l), x, su)
    if su.endswith("TEAMTOTAL"):
        return ("team_total", game(l), _leg_team_code(l), per)
    if su.endswith("TOTAL"):
        return ("game_total", game(l), per)
    if su.endswith("SPREAD"):
        return ("spread", game(l), _leg_team_code(l), per)
    return ("moneyline", game(l), per)


def _sport(l):
    s0 = parts(l)[0].upper()
    if "NCAAWB" in s0:
        return "NCAAWB"
    sp = l.get("sport")
    aliases = {"NCAAB": "NCAAB", "NCAAMB": "NCAAB", "CBB": "NCAAB"}
    if sp:
        return aliases.get(sp, sp)
    for tok in ("NCAAMB", "NCAAB", "CBB"):
        if s0.startswith("KX" + tok):
            return "NCAAB"
    return parts(l)[0][2:5]


def twin_ticker(t):
    s, rest = t.split("-", 1)
    return s.replace("PROT", "", 1) + "-" + rest


def day_token(d):
    y, m, dd = d.split("-")
    return y[2:] + MON[int(m) - 1] + dd


def twin_mid(twin, cfg):
    tb, ta = (_f((twin or {}).get("yes_bid_dollars")) or 0), (_f((twin or {}).get("yes_ask_dollars")) or 0)
    return (ta + tb) / 2 if 0 < tb < ta < 1 and ta - tb <= cfg["max_twin_spread"] + 1e-9 else None


def calibrated_p(l, twin, cfg):
    """Returns (p or None, source, vetoes)."""
    ask, bid = _f(l.get("side_ask")) or 0.0, _f(l.get("side_bid")) or 0.0
    sport = _sport(l)
    raw = _f(l.get("raw_model_p")) if "raw_model_p" in l else _f(l.get("model_p"))
    why = []
    ref, src = (ask + bid) / 2, "mid"
    if is_prop(l):
        tm = twin_mid(twin, cfg)
        if tm:
            ref, src = tm, "twin_mid"
            if ask - ref > cfg["max_prot_premium"] + 1e-9:
                why.append("PROT ask %.1fc over twin mid" % (100 * (ask - ref)))
        else:
            ref, src = ref - cfg["prot_fallback_haircut"], "prot_mid_haircut"
        if raw is None:
            if cfg["prop_mode"] == "require_model":
                return None, None, why + ["no in-house model_p"]
        else:
            w = cfg["model_weight"].get(sport, 0.0)
            sh = _ex(_lg(ref) + w * (_lg(raw) - _lg(ref))) - ref
            ref += max(-cfg["max_model_shift"], min(cfg["max_model_shift"], sh))
            src += "+model"
    else:
        sp = _f(l.get("sharp_p"))
        if sp is None:
            from research.live_snipe.period_model import is_live_period_series
            if is_live_period_series(parts(l)[0]) and raw is not None:
                if abs(raw - ref) > cfg["max_derived_gap"]:
                    why.append("period model disagrees by %.0fpp" % (100 * abs(raw - ref)))
                src += "+period_model"
            elif cfg["team_mode"] == "require_sharp":
                return None, None, why + ["no sportsbook cross-check"]
        elif any(k in str(l.get("sharp_source") or "") for k in DERIVED):
            if abs(sp - ref) > cfg["max_derived_gap"]:
                why.append("derived book estimate disagrees by %.0fpp" % (100 * abs(sp - ref)))
            src += "+derived_check"
        else:
            if abs(sp - ref) > cfg["max_direct_gap"]:
                why.append("book disagrees by %.0fpp" % (100 * abs(sp - ref)))
            w = cfg["direct_sharp_weight"]
            ref = (1 - w) * ref + w * sp
            src += "+book"
    rc = cfg["recalibration"].get(sport)
    if rc and ref >= 0.8:
        ref = (1 - rc["shrink"]) * ref + rc["shrink"] * _ex(rc["a"] + rc["b"] * _lg(ref))
    return round(min(ref, cfg["p_cap"]), 4), "v2:" + src, why


def _player_no(l):
    if str(l.get("side") or "").lower() != "no":
        return None
    p = str(l.get("ticker") or l.get("market_ticker") or "").split("-")
    if len(p) != 4:
        return None
    k = _f(p[3])
    if k is None:
        return None
    return ("no_ceiling", p[0].replace("PROT", ""), p[1], p[2]), k


def tighter_no_ceiling(l, usage):
        # True when a safer (higher) NO ceiling for the same player and stat was already used.
    info = _player_no(l)
    if not info or not usage:
        return False
    k, line = info
    if l.get("exposure_capped"):
        return True
    if usage.get(k) is not None and usage[k] > line:
        return True
    # Wave usage stores individual selections as ((ticker, side), count).
    for key, count in usage.items():
        if count and isinstance(key, tuple) and len(key) == 2 and str(key[1]).lower() == "no" and isinstance(key[0], str):
            other = _player_no({"ticker": key[0], "side": "no"})
            if other and other[0] == k and other[1] > line:
                return True
    return False


def ladder_family(label):
    """Ladder a ticket belongs to: its label without the tier suffix and any retry/top-up
    suffix, e.g. D30_AM_500X, D30_AM_500X_RETRY1 and D30_AM_500X_TOPUP1 -> D30_AM."""
    import re
    s = str(label or "").strip().upper()
    s = re.sub(r"(_(RETRY|TOPUP|R)\d*)+$", "", s)
    s = re.sub(r"_\d+(\.\d+)?X$", "", s)
    return s


def prior_usage(bets_dir, slate, ladder_label=None):
    """Player exposure and NO contracts already used for this slate, including tickets
    bought the day before (Dec 28 evening tickets carried Dec 29 legs).

    ladder_label: the --label of the ladder being placed. NO contracts held only by other
    tiers of that same ladder are not counted as "already on another ticket": legs may be
    reused across tiers of one ladder (standing rule), and a retry of an unfilled tier must
    rebuild with the full eligible leg set (Dec 30 AM retry dropped 12-13 NO spread/total
    legs because sibling tiers of the same ladder had filled). NO contracts held by any
    other ladder still count. Player exposure caps are unchanged."""
    from datetime import timedelta
    use, tok = {}, day_token(slate)
    prev = (datetime.fromisoformat(slate) - timedelta(days=1)).date().isoformat()
    for f in glob.glob(str(Path(bets_dir) / (slate + "_*.json"))) + glob.glob(str(Path(bets_dir) / (prev + "_*.json"))):
        try:
            d = json.loads(Path(f).read_text())
        except (OSError, ValueError):
            continue
        legs = [l for l in (d.get("legs") or []) if isinstance(l, dict) and parts(l)[1].startswith(tok)] if isinstance(d, dict) else []
        ticket = str((d.get("ticket") or d.get("ticket_id") or Path(f).stem.split("_", 1)[-1])) if isinstance(d, dict) else Path(f).stem
        same_ladder = bool(ladder_label) and ladder_family(ticket) == ladder_family(ladder_label) and ladder_family(ladder_label) != ""
        for u in {unit(l) for l in legs if is_prop(l)}:
            use[u] = use.get(u, 0) + 1
        for l in legs:
            if str(l.get("side")).lower() == "no":
                k_no = ("no", "-".join(parts(l)[:3]))
                if same_ladder:
                    use.setdefault(("same_ladder_no",) + k_no[1:], 1)
                    if k_no not in use:
                        use.setdefault("_same_ladder_only", set()).add(k_no)
                else:
                    use[k_no] = 1
                    use.get("_same_ladder_only", set()).discard(k_no)
                ceiling = _player_no(l)
                if ceiling:
                    ck, line = ceiling
                    use[ck] = max(line, use.get(ck, line))
    use.pop("_same_ladder_only", None)
    return use


def _is_college_line(l):
    from research.live_snipe.college_game_lines import college_sport
    return college_sport(l) is not None and not is_prop(l)


def _college_model_screen(l, cfg, now):
    """NCAAB/NCAAF game lines: the in-house game-line model is the required cross-check."""
    from research.live_snipe import college_game_lines as cg
    from research.live_snipe import mandatory_model_gate as mmg
    m, err = cg.model(l, now=now, max_age_h=mmg.MAX_MODEL_AGE_H)
    if err:
        return None, [err]
    mp, gen, src = m["model_p"], m["generated"], m["source"]
    # Preserve a more conservative recorded in-house value, if the leg already carries one.
    probe = dict(l)
    probe.pop("cal_source", None)
    rec, rec_gen, rec_src, _ = mmg.recorded_model(probe)
    rec = cg.prob(rec)
    if "raw_model_p" in l and str(l.get("cal_source") or "").startswith("v2"):
        rec = cg.prob(l.get("raw_model_p"))
    if rec is not None and rec < mp:
        mp, gen, src = rec, rec_gen, rec_src or src
    why = []
    floor = max(0.85, float(cfg.get("fallback_floor") or 0.85))
    ask_floor = 0.85
    if cfg.get("_explicit_ticket_floor"):
        floor = float(cfg["_explicit_ticket_floor"])
        ask_floor = float(cfg.get("min_ask") or floor)
    ask, bid = _f(l.get("side_ask")) or 0.0, _f(l.get("side_bid")) or 0.0
    if ask < ask_floor - 1e-9:
        why.append("ask %.2f < %.2f" % (ask, ask_floor))
    if mp < floor - 1e-9:
        why.append("game model_p %.4f < floor %.2f" % (mp, floor))
    if mp < ask - 1e-9:
        why.append("game model_p %.4f < side_ask %.4f" % (mp, ask))
    age_s = _f(l.get("sharp_age_min")) or 0.0
    if l.get("sharp_p") is not None:
        sp = cg.prob(l.get("sharp_p"))
        if sp is None:
            why.append("invalid sportsbook probability")
        elif sp <= 0.5:
            why.append("sportsbook contradicts side (%.4f)" % sp)
    d = dict(l)
    d.update(model_p=mp, raw_model_p=mp, model_generated=gen, model_source=src)
    if l.get("prob_source") in ("sharp", "market", "market_fallback", "NO_MODEL_P"):
        d["prob_source"] = "model"
    d["v2_cross_check"] = {"type": "game_line_model", "model_p": m["model_p"],
                           "generated": m["generated"], "source": m["source"]}
    use_book = l.get("sharp_p") is not None and age_s <= cfg["max_sharp_age_min"]
    out_p = min(mp, cfg["p_cap"])
    if out_p < mp < 1.0 and abs(out_p - ask) < 1e-6:
        # Keep the actual model value rather than making a capped value look like an ask fallback.
        out_p = mp
    source = "v2:game_line_model" + ("+book_check" if use_book else "")
    return (d, out_p, source), why


def veto_nhl_ast_no_enabled(cfg):
    return bool((cfg or {}).get("veto_nhl_ast_no", True))


def _is_nhl_ast_no(l):
    if _sport(l) != "NHL":
        return False
    if str(l.get("side") or "").strip().lower() != "no":
        return False
    return parts(l)[0].upper().startswith("KXNHLAST")


def veto_ncaab_total_yes_enabled(cfg):
    return bool((cfg or {}).get("veto_ncaab_total_yes", True))


def _is_ncaab_total_yes(l):
    if _sport(l) != "NCAAB":
        return False
    if str(l.get("side") or "").strip().lower() != "yes":
        return False
    s0 = parts(l)[0].upper()
    return "TOTAL" in s0


def screen(legs, cfg, slate, twins, now=None, prior=None):
    now = now or datetime.now(timezone.utc)
    prior = prior or {}
    kept, dropped = [], []
    seen = set()
    for l in legs:
        if (l.get("ticker"), l.get("side")) in seen:
            continue
        seen.add((l.get("ticker"), l.get("side")))
        why, s = [], parts(l)
        sport = _sport(l)
        ask, bid = _f(l.get("side_ask")) or 0, _f(l.get("side_bid")) or 0
        if sport not in cfg["allowed_sports"]:
            why.append("sport %s not allowed" % sport)
        if cfg["same_day_only"] and not s[1].startswith(day_token(slate)):
            why.append("not on slate date")
        st = _ts(l.get("sharp_commence_utc") or l.get("game_tip_utc"))
        if l.get("phase") == "live" and cfg["pregame_only"]:
            why.append("in-game leg")
        elif st is None:
            if cfg["require_real_start_time"]:
                why.append("no verified start time")
        elif (st - now).total_seconds() < 60 * cfg["min_minutes_before_start"]:
            why.append("started or imminent")
        if not cfg["min_ask"] - 1e-9 <= ask <= cfg["max_ask"] + 1e-9:
            why.append("ask %.2f outside band" % ask)
        if veto_ncaab_total_yes_enabled(cfg) and _is_ncaab_total_yes(l):
            why.append("NCAAB total YES vetoed (structural -2.7pp to -5.9pp drag)")
        if veto_nhl_ast_no_enabled(cfg) and _is_nhl_ast_no(l):
            why.append("NHL AST NO vetoed (84.6% hit at 91.6% ask, -7.0pp drag)")
        twin = twins.get(twin_ticker(l["ticker"])) if is_prop(l) else None
        lim = cfg["max_prot_spread_with_twin"] if twin_mid(twin, cfg) else cfg["max_spread"]
        if bid <= 0 or ask - bid > lim + 1e-9:
            why.append("spread %.2f too wide" % (ask - bid))
        if is_prop(l):
            if sport in cfg["blocked_prop_sports"]:
                why.append("%s props blocked (uncalibrated)" % sport)
            if str(l.get("injury_status") or "").strip().lower() in cfg["veto_injury_status"]:
                why.append("injury status %s" % l.get("injury_status"))
            for fld, lim in (("model_generated", cfg["max_model_age_h"]), ("injury_fetched_at", cfg["max_injury_age_h"])):
                if l.get("raw_model_p", l.get("model_p")) is None:
                    break
                if fld == "injury_fetched_at" and sport not in cfg["injury_feed_sports"]:
                    continue  # NHL forecasts have no injury feed
                t = _ts(l.get(fld))
                if t is None:
                    why.append("missing " + fld)
                elif (now - t).total_seconds() > lim * 3600:
                    why.append("stale %s (%.0fh)" % (fld, (now - t).total_seconds() / 3600))
            exposure_only = False
            if prior.get(unit(l), 0) >= cfg["max_tickets_per_player_per_day"]:
                why.append("player daily exposure cap")
                exposure_only = True
        elif (_f(l.get("sharp_age_min")) or 0) > cfg["max_sharp_age_min"] and not _is_college_line(l):
            why.append("stale sportsbook line")
        if tighter_no_ceiling(l, prior):
            why.append("tighter NO ceiling on a previously used player; switch players")
        # GB-213 policy (Grok Bot, Dec 30 9:13 AM PT): model-qualified NO legs may be reused
        # across ladders (standing ladder rule 10); every gate still applies.
        if (not cfg.get("allow_no_reuse_across_ladders", True)
                and str(l.get("side") or "").lower() == "no" and prior.get(("no", "-".join(s[:3])))):
            why.append("NO contract already on another ticket")
        college = None
        if _is_college_line(l):
            college, w2 = _college_model_screen(l, cfg, now)
            p, src = (college[1], college[2]) if college else (None, None)
        else:
            p, src, w2 = calibrated_p(l, twin, cfg)
        why += w2
        if why or p is None:
            if (p is not None and why == ["player daily exposure cap"]
                    and "_exposure_sink" in cfg):
                extra = dict(college[0]) if college else dict(l)
                extra.setdefault("raw_model_p", l.get("model_p"))
                extra.update(model_p=p, cal_p=p, cal_source=src, cal_version=cfg["version"])
                cfg["_exposure_sink"].append(extra)
            dropped.append({"ticker": l.get("ticker"), "side": l.get("side"), "title": l.get("title"),
                            "reasons": why, "stage": "leg_policy_v2"})
            continue
        d = dict(college[0]) if college else dict(l)
        d.setdefault("raw_model_p", l.get("model_p"))
        d.update(model_p=p, cal_p=p, cal_source=src, cal_version=cfg["version"])
        kept.append(d)
    return kept, dropped


def fill_ratio(posted, cfg):
    c = cfg["fill_curve"]
    x = math.log(max(posted, 1.0))
    if x <= math.log(c[0][0]):
        return c[0][1]
    for (a, fa), (b, fb) in zip(c, c[1:]):
        if x <= math.log(b):
            return fa + (fb - fa) * (x - math.log(a)) / (math.log(b) - math.log(a))
    return c[-1][1]


def posted_target(tier, cfg):
    if not cfg["aim_for_fill"]:
        return tier
    x = tier
    for _ in range(40):
        x = 0.5 * x + 0.5 * tier / fill_ratio(x, cfg)
    return x


def liquidity_preference_enabled(cfg):
    return bool((cfg or {}).get("liquidity_preference", True))


def _is_zero_liquidity(l):
    """True only when Kalshi explicitly reports zero volume AND zero/missing open interest."""
    v = _f(l.get("volume"))
    oi = _f(l.get("open_interest"))
    if v is None and oi is None:
        return False
    return (v is None or v <= 0.0) and (oi is None or oi <= 0.0)


def _liquidity_penalty(l, cfg=None):
    """Conservative preference against zero-volume/zero-OI ghost books (-3.6pp pre / -6.6pp holdout drag)
    and wider spreads within the allowed cap. Never drops a leg; only shifts selection preference."""
    if not liquidity_preference_enabled(cfg):
        return 0.0
    c = cfg or {}
    pen = 0.0
    if _is_zero_liquidity(l):
        pen += float(c.get("zero_vol_penalty", 0.015))
    sp = _f(l.get("spread"))
    if sp is None:
        a, b = _f(l.get("side_ask")), _f(l.get("side_bid"))
        if a is not None and b is not None:
            sp = max(0.0, a - b)
    if sp is not None and sp > 0.02 + 1e-9:
        pen += float(c.get("wide_spread_tie_penalty", 0.0015)) * (sp - 0.02) / 0.02
    return pen


def _cost(l, pen, cfg=None):
    return (pen + _liquidity_penalty(l, cfg) - math.log(l["model_p"])) / -math.log(l["side_ask"])


def sweet_spot_enabled(cfg):
    return bool((cfg or {}).get("sweet_spot_preference", True))


def main_conviction(l, cfg=None):
    """Directional conviction on the main line. Missing or rejected directions get no bonus."""
    if not (cfg or {}).get("main_conviction_ranking", True):
        return 0.0
    sf = l.get("side_first")
    if isinstance(sf, dict):
        if sf.get("status") != "aligned":
            return 0.0
        c = _f(sf.get("main_conviction"))
        return min(0.5, max(0.0, c)) if c is not None else 0.0
    # A moneyline is itself a main market; use the in-house model that passed the gate.
    p = parts(l)
    if p[0].upper().endswith("GAME"):
        mg = l.get("model_gate")
        if isinstance(mg, dict) and mg.get("ok") is True:
            mp = _f(mg.get("model_p"))
            if mp is not None:
                return min(0.5, max(0.0, mp - 0.5))
    return 0.0



# GB-210 Round 3 decision (a): real-alt leg-type ranking adjustments, confirmed intervals only.
# Ranking only. Eligibility (87% floor, 0.95 max ask, side-first, model gate, vetoes) is untouched.
ALT_LEGTYPE_EDGE_PATH = HERE / "alt_legtype_edge.json"
_ALT_LEGTYPE_CACHE: dict = {}


def alt_legtype_ranking_enabled(cfg):
    return bool((cfg or {}).get("alt_legtype_ranking", True))


def _alt_legtype_adjustments():
    """Confirmed adjustments from alt_legtype_edge.json: NCAAB total penalty (every tier) and
    NBA spread boost (top-10% confidence tier). Falls back to the recorded values if unreadable."""
    if "adj" in _ALT_LEGTYPE_CACHE:
        return _ALT_LEGTYPE_CACHE["adj"]
    ncaab_pen, nba_boost = -0.03, 0.0297
    try:
        doc = json.loads(ALT_LEGTYPE_EDGE_PATH.read_text())
        pens = []
        for t in doc.get("leg_types") or []:
            adj = _f(t.get("ranking_adjustment"))
            if adj is None:
                continue
            if t.get("sport") == "NCAAB" and t.get("market") == "TOTAL" and t.get("label") == "PENALTY" and adj < 0:
                pens.append(adj)
            if (t.get("sport") == "NBA" and t.get("market") == "SPREAD" and str(t.get("coverage")) == "10%"
                    and t.get("label") == "BOOST" and adj > 0):
                nba_boost = min(0.03, adj)
        if pens:
            # Every tier carried a confirmed penalty; apply the full capped proposal penalty (-0.03).
            ncaab_pen = max(-0.03, min(pens))
    except Exception:
        pass
    _ALT_LEGTYPE_CACHE["adj"] = {"ncaab_total_penalty": ncaab_pen, "nba_spread_top10_boost": nba_boost}
    return _ALT_LEGTYPE_CACHE["adj"]


def _is_ncaab_game_total(l):
    return parts(l)[0].upper() == "KXNCAAMBTOTAL"


def _is_nba_spread(l):
    return parts(l)[0].upper() == "KXNBASPREAD"


def _alt_confidence(l):
    mg = l.get("model_gate")
    if isinstance(mg, dict) and mg.get("ok") is True and _f(mg.get("model_p")) is not None:
        return _f(mg.get("model_p"))
    return _f(l.get("model_p"))


def alt_legtype_prepare(cands, cfg):
    """Mark NBA spread legs in the top-10% confidence tier of this board's NBA spread candidates.
    Confidence = in-house gate model_p (fallback leg model_p). Needs at least 3 NBA spread legs."""
    legs = list(cands or [])
    for l in legs:
        if isinstance(l, dict):
            l.pop("_alt_legtype_top10", None)
    if not alt_legtype_ranking_enabled(cfg):
        return
    nba = [l for l in legs if isinstance(l, dict) and _is_nba_spread(l) and _alt_confidence(l) is not None]
    if len(nba) < 3:
        return
    k = max(1, int(math.ceil(0.10 * len(nba) - 1e-9)))
    order = sorted(nba, key=lambda l: (-_alt_confidence(l), str(l.get("ticker")), str(l.get("side"))))
    cut = _alt_confidence(order[k - 1])
    for l in nba:
        if _alt_confidence(l) >= cut - 1e-12:
            l["_alt_legtype_top10"] = True


def alt_legtype_adjustment(l, cfg):
    if not alt_legtype_ranking_enabled(cfg):
        return 0.0
    adj = _alt_legtype_adjustments()
    if _is_ncaab_game_total(l):
        return float(adj["ncaab_total_penalty"])
    if _is_nba_spread(l) and l.get("_alt_legtype_top10") is True:
        return float(adj["nba_spread_top10_boost"])
    return 0.0


def sweet_spot_score(l, cfg):
    p, ask = float(l["model_p"]), float(l["side_ask"])
    mg = l.get("model_gate")
    inhouse = _f(mg.get("model_p")) if isinstance(mg, dict) and mg.get("ok") is True else None
    edge = p - ask
    ranked_p = (p + inhouse) / 2.0 if inhouse is not None else p
    ranked_edge = ranked_p - ask
    epr = ranked_edge / max(1.0 - ask, 0.01)
    payout = -math.log(ask)
    efficiency = payout / max(-math.log(min(max(ranked_p, 0.000001), 0.999999)), 0.005)
    conviction = main_conviction(l, cfg)
    liquidity = _liquidity_penalty(l, cfg)
    score = (2.0 * edge + 2.0 * ranked_edge
             + 0.25 * max(-1.0, min(1.0, epr))
             + 0.12 * min(efficiency, 4.0)
             + 0.50 * payout
             + float(cfg.get("main_conviction_weight", 0.2)) * conviction
             - 5.0 * liquidity)
    # Ranking by edge otherwise favors legs whose probability sharply disagrees with sportsbooks.
    # Keep such legs available as last resort, matching the existing prebet audit's 7 pp flag.
    sharp = None
    for f in ("sharp_no_vig_p", "sharp_p"):
        v = _f(l.get(f))
        if v is not None and 0.0 < v < 1.0:
            sharp = v
            break
    cal = next((v for v in (_f(l.get(f)) for f in
                ("p_cal", "cal_p", "model_p_cal", "alt_ladder_cal_p", "calibrated_p")) if v is not None), p)
    sharp_disagreement = sharp is not None and abs(cal - sharp) > 0.07 + 1e-12
    if sharp_disagreement:
        score -= 5.0
    legtype_adj = alt_legtype_adjustment(l, cfg)
    score += legtype_adj
    lo = float(cfg.get("sweet_spot_min", 0.85))
    hi = float(cfg.get("sweet_spot_max", 0.92))
    return {
        "sharp_disagreement": sharp_disagreement,
        "preferred_band": lo - 1e-9 <= ask <= hi + 1e-9,
        "model_edge": round(edge, 4),
        "inhouse_edge": round(inhouse - ask, 4) if inhouse is not None else None,
        "value_per_risk": round(epr, 4),
        "main_conviction": round(conviction, 4),
        "alt_legtype_adjustment": round(legtype_adj, 4),
        "score": round(score, 6),
    }


def sweet_spot_eligible(l, cfg, floor=None):
    p, ask = _f(l.get("model_p")), _f(l.get("side_ask"))
    if p is None or ask is None or not (0.0 < p <= 1.0 and 0.0 < ask < 1.0):
        return False
    if floor is None:
        floor = float(cfg.get("floor", 0.85))
    ask_floor = float(cfg.get("min_ask", 0.85))
    max_ask = min(0.95, float(cfg.get("max_ask", 0.95)))
    if p < floor - 1e-9 or ask < ask_floor - 1e-9 or ask > max_ask + 1e-9:
        return False
    mg = l.get("model_gate")
    if mg is not None:
        if not isinstance(mg, dict) or mg.get("ok") is not True:
            return False
        mp = _f(mg.get("model_p"))
        gf = _f(cfg.get("_model_gate_floor"))
        if gf is None:
            gf = floor
        if mp is None or mp < gf - 1e-9 or mp < ask - 1e-9:
            return False
    sf = l.get("side_first")
    if isinstance(sf, dict) and cfg.get("side_first_gate", True):
        if sf.get("status") == "rejected":
            return False
        if sf.get("status") == "aligned":
            lean, side = sf.get("lean"), str(l.get("side") or "").lower()
            main, line = _f(sf.get("main_line")), _f(sf.get("line"))
            if lean == "over" and not (side == "yes" and (main is None or line is None or line < main)):
                return False
            if lean == "under" and not (side == "no" and (main is None or line is None or line > main)):
                return False
            if lean not in ("over", "under"):
                return False
    if veto_ncaab_total_yes_enabled(cfg) and _is_ncaab_total_yes(l):
        return False
    if veto_nhl_ast_no_enabled(cfg) and _is_nhl_ast_no(l):
        return False
    return True


def _build_sweet(groups, target, cfg, fill, floor=None):
    eligible = {}
    for u, legs in groups.items():
        kept = [l for l in legs if sweet_spot_eligible(l, cfg, floor)]
        if kept:
            eligible[u] = kept
    scores = {}
    for legs in eligible.values():
        for l in legs:
            scores[id(l)] = sweet_spot_score(l, cfg)

    def rank(l):
        sc = scores[id(l)]
        return (1 if sc.get("sharp_disagreement") else 0, 0 if sc["preferred_band"] else 1,
                -sc["score"], str(l["ticker"]), str(l.get("side")))

    # One best-value qualifying rung per player / game line.
    one = [min(legs, key=rank) for legs in eligible.values()]
    one.sort(key=rank)
    sel, m = fill(one)
    reached = m >= target and len(sel) >= 2

    if not reached:
        # Capacity fallback: only other rungs that already passed the same floors.
        trials = [(sel, m)]
        by_unit = eligible
        improved = list(sel)
        current = m
        for i in reversed(range(len(improved))):
            if current >= target and len(improved) >= 2:
                break
            cur = improved[i]
            alt = min(by_unit.get(unit(cur), [cur]), key=lambda l: (l["side_ask"], rank(l)))
            if alt["side_ask"] >= cur["side_ask"] - 1e-9:
                continue
            rest = improved[:i] + improved[i + 1:]
            if any(_conflicts(rest[:j + 1], alt) for j in range(len(rest))):
                continue
            improved[i] = alt
            current = math.prod(1.0 / l["side_ask"] for l in improved)
        trials.append((improved, current))
        lowest = [min(legs, key=lambda l: (l["side_ask"], rank(l))) for legs in eligible.values()]
        for order in (sorted(lowest, key=rank), sorted(lowest, key=lambda l: (l["side_ask"], rank(l)))):
            trials.append(fill(order))
        sel, m = max(trials, key=lambda x: (
            x[1] >= target and len(x[0]) >= 2,
            sum(scores[id(l)]["score"] for l in x[0]) / max(1, len(x[0]))
                if x[1] >= target and len(x[0]) >= 2 else x[1]))

    out = []
    for l in sel:
        d = dict(l)
        d["sweet_spot"] = dict(scores[id(l)])
        out.append(d)
    return out


def _leg_strike(z):
    v = _f(z.get("floor_strike"))
    if v is not None:
        return v
    v = _f(z.get("line"))
    if v is not None:
        return v
    m = re.search(r"(\d+(?:\.\d+)?)$", parts(z)[2])
    return float(m.group(1)) - 0.5 if m else None


def _kind_norm(z):
    s = parts(z)[0].upper()
    if "PROT" in s:
        return "prop"
    if s.endswith("TEAMTOTAL"):
        return "team_total"
    if s.endswith("TOTAL"):
        return "game_total"
    if s.endswith("SPREAD"):
        return "spread"
    return "moneyline"


def _prop_stat(z):
    s = parts(z)[0].upper().replace("PROT", "")
    for pref in ("KXNCAAF", "KXNCAAMB", "KXNCAAB", "KXNBA", "KXNHL", "KXNFL", "KXMLB"):
        if s.startswith(pref):
            return s[len(pref):]
    return s


def _conflicts(sel, l):
    """GB-214: Block ONLY logical conflicts and opposite-lean same-game pairs."""
    g_l = game(l)
    tk_l = l.get("ticker") or l.get("market_ticker")
    sd_l = str(l.get("side") or "").lower()
    kd_l = _kind_norm(l)
    tm_l = _leg_team_code(l)
    per_l = _period_of(l)
    st_l = _leg_strike(l)

    same_game = [o for o in sel if game(o) == g_l]
    for o in same_game:
        tk_o = o.get("ticker") or o.get("market_ticker")
        sd_o = str(o.get("side") or "").lower()
        if tk_l and tk_o and tk_l == tk_o:
            return True

        kd_o = _kind_norm(o)
        tm_o = _leg_team_code(o)
        per_o = _period_of(o)
        st_o = _leg_strike(o)

        if kd_l == "prop" and kd_o == "prop" and parts(l)[2] == parts(o)[2]:
            ps_l, ps_o = _prop_stat(l), _prop_stat(o)
            if ps_l == ps_o:
                return True
            if (ps_l == "PRA" and ps_o in ("PTS", "REB", "AST")) or (ps_o == "PRA" and ps_l in ("PTS", "REB", "AST")):
                return True

        if per_l == per_o:
            if kd_l == "moneyline" and kd_o == "moneyline" and sd_l == "yes" and sd_o == "yes" and tm_l != tm_o:
                return True
            if kd_l == "spread" and kd_o == "spread" and sd_l == "yes" and sd_o == "yes" and tm_l != tm_o:
                return True
            if ((kd_l == "spread" and sd_l == "yes" and kd_o == "moneyline" and sd_o == "yes" and tm_l != tm_o)
                    or (kd_o == "spread" and sd_o == "yes" and kd_l == "moneyline" and sd_l == "yes" and tm_l != tm_o)):
                return True
            if kd_l == kd_o and tm_l == tm_o and sd_l != sd_o and st_l is not None and st_o is not None:
                y_line = st_l if sd_l == "yes" else st_o
                n_line = st_l if sd_l == "no" else st_o
                if y_line >= n_line:
                    return True

        # GB-216 (Blaine, Dec 30 2026 4:36 PM PT): teammates' props are distinct markets and may
        # share a ticket with each other and with game/team totals. A total and a player prop
        # are correlated but never logically contradictory, so those correlation blocks are gone.
        for a, b, ka, kb, sa, sb, ta, tb, pa, pb in (
            (o, l, kd_o, kd_l, sd_o, sd_l, tm_o, tm_l, per_o, per_l),
            (l, o, kd_l, kd_o, sd_l, sd_o, tm_l, tm_o, per_l, per_o),
        ):
            if pa == pb and ka == "game_total" and kb == "team_total" and sa != sb:
                return True
            if pa == pb and ka in ("moneyline", "spread") and sa == "yes" and kb == "team_total" and sb == "no" and ta and ta == tb:
                return True

    if kd_l in ("game_total", "team_total") and sd_l == "no":
        grp = [o for o in same_game if _period_of(o) == per_l and str(o.get("side") or "").lower() == "no"
               and _kind_norm(o) in ("game_total", "team_total")] + [l]
        has_gt = any(_kind_norm(x) == "game_total" for x in grp)
        tt_teams = {_leg_team_code(x) for x in grp if _kind_norm(x) == "team_total" and _leg_team_code(x)}
        if has_gt and len(tt_teams) >= 2:
            return True

    return False


def build(cands, target, cfg, used=None, shared_cap=2, leg_cap=None, floor=None):
    used = used or {}
    if not (cfg or {}).get("_alt_legtype_prepared"):
        alt_legtype_prepare(cands, cfg)
    groups = {}
    for l in cands:
        if tighter_no_ceiling(l, used):
            continue
        if shared_cap and used.get((l["ticker"], l["side"]), 0) >= shared_cap:
            continue
        if cfg.get("no_reuse_once") and l.get("side") == "no" and used.get((l["ticker"], "no")):
            continue
        if shared_cap and is_prop(l) and used.get(unit(l), 0) >= shared_cap:
            continue
        groups.setdefault(unit(l), []).append(l)
    pen, best = cfg["per_leg_penalty"], None

    def fill(order):
        sel, m, g = [], 1.0, {}
        for l in order:
            if leg_cap and len(sel) >= leg_cap:
                break
            k = game(l)
            if g.get(k, 0) >= cfg["max_legs_per_game"] or _conflicts(sel, l):
                continue
            sel.append(l)
            g[k] = g.get(k, 0) + 1
            m /= l["side_ask"]
            if m >= target and len(sel) >= 2:
                break
        return sel, m

    if sweet_spot_enabled(cfg):
        return _build_sweet(groups, target, cfg, fill, floor=floor)

    for i in range(26):
        lvl = 0.85 + 0.005 * i
        for w in (0.1, 0.3):
            one = [min(v, key=lambda l: (abs(l["model_p"] - lvl) + w * (l["side_ask"] - l["model_p"]) + _liquidity_penalty(l, cfg), l["ticker"])) for v in groups.values()]
            one.sort(key=lambda l: (_cost(l, pen, cfg), l["ticker"]))
            sel, m = fill(one)
            key = (m >= target, sum(math.log(l["model_p"]) - pen - _liquidity_penalty(l, cfg) for l in sel) if m >= target else m)
            if best is None or key > best[0]:
                best = (key, sel)
    return [dict(l) for l in best[1]]


def enrich(legs, slate, repo):
    """Attach freshness and probability inputs inside the placer, so hand-built pools that
    stripped them (Dec 28 CONV and EVE) are still scored and stale forecasts are replaced."""
    from research.live_snipe import prewarm_pool as pw
    models = pw.load_models([datetime.fromisoformat(slate).date()])
    from research.live_snipe.college_game_lines import StartTimes, college_sport
    college_starts = StartTimes(Path(repo))
    ref, starts = {}, {}
    for name in ("data/prewarm_pool/latest_pool.json", "data/prewarm_pool/all_rungs/latest_pool.json"):
        try:
            doc = json.loads((Path(repo) / name).read_text())
        except (OSError, ValueError):
            continue
        gen = _ts(doc.get("generated_pt"))
        if gen is None:
            continue
        lag = max(0.0, (datetime.now(timezone.utc) - gen).total_seconds() / 60)
        for r in doc.get("legs") or []:
            if r.get("sharp_commence_utc"):
                starts[game(r)] = r["sharp_commence_utc"]
            if _f(r.get("sharp_p")) is not None:
                ref[(r.get("ticker"), r.get("side"))] = dict(
                    sharp_p=r["sharp_p"], sharp_source=r.get("sharp_source"),
                    sharp_age_min=round((_f(r.get("sharp_age_min")) or 0) + lag, 1))
    out = []
    for l in legs:
        d, p = dict(l), parts(l)
        if "raw_model_p" in d:
            d["model_p"] = d.pop("raw_model_p")
        if not d.get("sharp_commence_utc") and game(d) in starts:
            d["sharp_commence_utc"] = starts[game(d)]
        ser = p[0].upper()
        if (ser.startswith("KXNCAAMB") or ser.startswith("KXNCAAF")) and not d.get("sharp_commence_utc"):
            info = college_starts.get(d)
            if info:
                if not d.get("game_tip_utc"):
                    d["game_tip_utc"] = info["start"]
                    d["start_source"] = info["source"]
                if info.get("state") in ("in", "post"):
                    d["phase"] = "live"
        r = ref.get((d.get("ticker"), d.get("side")))
        if r and (_f(d.get("sharp_p")) is None or not d.get("sharp_source")):
            d.update(r)
        if is_prop(d):
            d["series"] = p[0]
            d["sport"] = _sport(d)
            d["player"] = d.get("player") or str(d.get("title") or "").split(":")[0].strip()
            if d.get("rung") is None and p[3].isdigit():
                d["rung"] = float(p[3])
            mp = pw.model_prob_for_prop(d, models)
            if mp:
                d.update(mp)
        out.append(d)
    return out


def capacity(cands, cfg, floor):
    """Largest log-multiple one ticket can reach from distinct units at this floor."""
    lo = {}
    for l in cands:
        if l["model_p"] >= floor - 1e-9:
            lo[unit(l)] = max(lo.get(unit(l), 0.0), -math.log(l["side_ask"]))
    per = {}
    for u, x in lo.items():
        per.setdefault(u[1], []).append(x)
    return sum(sum(sorted(v, reverse=True)[:cfg["max_legs_per_game"]]) for v in per.values())


TIE_PRICE_TOL = 0.02


def no_high_tiebreak_enabled(cfg):
    return bool(cfg.get("no_high_tiebreak", True))


def _tie_ctx(l, cfg):
    ctx = (cfg.get("_tiebreak_context") or {}).get((l.get("ticker"), l.get("side"))) or {}
    d = dict(ctx)
    d.update({k: v for k, v in l.items() if v is not None})
    # The latest forecast, which the mandatory gate also uses, decides minutes and role.
    d.update(ctx)
    return d


def minutes_risk(l, cfg=None):
    """Reasons a prop player's minutes are less secure. Used only to break ties."""
    d = _tie_ctx(l, cfg or {})
    why = []
    def yes(v):
        if isinstance(v, str):
            return v.strip().lower() in ("1", "true", "yes", "high")
        return bool(v)
    role = str(d.get("role") or d.get("player_role") or "").strip().lower()
    if yes(d.get("low_role")) or role in ("low", "low_role", "low-role", "limited", "fringe", "deep bench"):
        why.append("low_role")
    if role in ("bench", "bench player", "reserve", "sixth man") or yes(d.get("bench")) \
            or d.get("pregame_starter") is False or d.get("starter") is False or d.get("is_starter") is False:
        why.append("bench")
    if any(yes(d.get(k)) for k in ("foul_risk", "foul_trouble", "foul_trouble_risk")):
        why.append("foul_risk")
    if any(yes(d.get(k)) for k in ("blowout_high", "blowout_risk")):
        why.append("blowout_risk")
    else:
        bp, bs = _f(d.get("blowout_prob")), _f(d.get("blowout_spread"))
        if (bp is not None and bp >= 0.5) or (bs is not None and abs(bs) >= 10):
            why.append("blowout_risk")
    pm = _f(d.get("projected_minutes"))
    sport = _sport(l)
    if pm is not None and ((sport == "NBA" and pm < 28) or (sport == "NHL" and pm < 15)):
        why.append("projected_minutes_below_starter")
    return why


def _prop_alt_shape(l, cfg=None):
    if not is_prop(l):
        return None
    d = _tie_ctx(l, cfg or {})
    ask = _f(l.get("side_ask"))
    if ask is None or ask < 0.85 - 1e-9:
        return None
    p = parts(l)
    k = _f(p[3]) if p[3] else None
    thr = k - 0.5 if k is not None else _f(l.get("floor_strike"))
    if thr is None:
        return None
    ref = _f(d.get("main_line"))
    if ref is None:
        ref = _f(d.get("model_mean"))
    side = str(l.get("side") or "").lower()
    if side == "yes" and (ref is None or thr < ref):
        return "YES_low"
    if side == "no" and (ref is None or thr > ref):
        return "NO_high"
    return None


def _tie_gate_ok(l, cfg, fl=0.85):
    """A tie-break participant must already have passed the mandatory model gate."""
    floor = max(0.85, _f(cfg.get("min_ask")) or 0.0)
    ask = _f(l.get("side_ask"))
    if ask is None or ask < floor - 1e-9:
        return False
    cal = _f(l.get("model_p"))
    if cal is None or cal < max(0.85, fl) - 1e-9:
        return False
    mg = l.get("model_gate")
    if mg is not None:
        if not isinstance(mg, dict) or mg.get("ok") is not True:
            return False
        mp = _f(mg.get("model_p"))
    elif cfg.get("_tiebreak_require_gate"):
        return False
    else:
        mp = _f(l.get("raw_model_p")) if l.get("raw_model_p") is not None else cal
    if mp is None or mp < max(0.85, _f(cfg.get("_tiebreak_gate_floor")) or 0.85) - 1e-9 or mp < ask - 1e-9:
        return False
    d = _tie_ctx(l, cfg)
    if str(d.get("injury_status") or "").strip().lower() in (cfg.get("veto_injury_status") or []):
        return False
    if is_prop(l) and _sport(l) == "NBA":
        pm = _f(d.get("projected_minutes"))
        if pm is None or pm < 25.0:
            return False
    return True


def apply_no_high_tiebreak(sel, cands, cfg, used=None, shared_cap=2, fl=0.85, want=None):
    """Replace a selected YES-low prop on a minutes-risk player with an eligible, similarly priced NO-high prop.
    Only candidates already admitted by the normal pipeline are considered."""
    if not no_high_tiebreak_enabled(cfg):
        return sel, 0
    used = used or {}
    out = list(sel)
    changes = 0
    for i, cur in enumerate(out):
        if _prop_alt_shape(cur, cfg) != "YES_low" or not minutes_risk(cur, cfg) or not _tie_gate_ok(cur, cfg, fl):
            continue
        rest = out[:i] + out[i + 1:]
        opts = []
        for c in cands:
            if _prop_alt_shape(c, cfg) != "NO_high" or _sport(c) != _sport(cur):
                continue
            if tighter_no_ceiling(c, used):
                continue
            diff = abs(float(c["side_ask"]) - float(cur["side_ask"]))
            if diff > TIE_PRICE_TOL + 1e-9 or not _tie_gate_ok(c, cfg, fl):
                continue
            if any(unit(o) == unit(c) or o.get("ticker") == c.get("ticker") for o in rest):
                continue
            if shared_cap and (used.get((c["ticker"], c["side"]), 0) >= shared_cap or used.get(unit(c), 0) >= shared_cap):
                continue
            if cfg.get("no_reuse_once") and used.get((c["ticker"], "no")):
                continue
            g = game(c)
            if sum(1 for o in rest if game(o) == g) >= cfg["max_legs_per_game"]:
                continue
            if _conflicts(rest, c):
                continue
            trial = out[:i] + [dict(c)] + out[i + 1:]
            if want:
                old_m = math.prod(1 / l["side_ask"] for l in out)
                new_m = math.prod(1 / l["side_ask"] for l in trial)
                if old_m >= want and new_m < want:
                    continue
                minimum = want * (cfg.get("min_build_ratio") or 0)
                if old_m >= minimum and new_m < minimum:
                    continue
            # Same player first, then closest price, then existing model probability.
            opts.append(((unit(c) != unit(cur), round(diff, 6), -float(c["model_p"]), str(c["ticker"])), c))
        if opts:
            best = min(opts, key=lambda x: x[0])[1]
            new = dict(best)
            new["tiebreak_replaced"] = "%s:%s" % (cur.get("ticker"), cur.get("side"))
            out[i] = new
            changes += 1
    return out, changes


def _max_top_tier(cands, tier, want, cfg, used, cap, fl, current, previous):
    """GB-214: build the top tier from every qualifying leg; standing ladders allow leg reuse
    across tiers. Only individual-leg gates, per-game limits and pairwise conflicts restrict it."""
    def key(ls):
        return tuple(sorted((str(l.get("ticker")), str(l.get("side"))) for l in ls))

    def mult(ls):
        return math.prod(1.0 / float(l["side_ask"]) for l in ls)

    def eligible(l):
        p, ask = _f(l.get("model_p")), _f(l.get("side_ask"))
        floor = max(0.85, float(fl or cfg.get("floor", 0.85)))
        if p is None or ask is None or p < floor - 1e-9:
            return False
        if not (max(0.85, float(cfg.get("min_ask", 0.85))) - 1e-9 <= ask <= min(0.95, float(cfg.get("max_ask", 0.95))) + 1e-9):
            return False
        if tighter_no_ceiling(l, used):
            return False
        if sweet_spot_enabled(cfg) and not sweet_spot_eligible(l, cfg, fl):
            return False
        mg = l.get("model_gate")
        if mg is not None and (not isinstance(mg, dict) or mg.get("ok") is not True):
            return False
        sf = l.get("side_first")
        if isinstance(sf, dict) and sf.get("status") == "rejected":
            return False
        return True

    pool = [l for l in cands if eligible(l)]

    def add(sel, l):
        if cap and len(sel) >= cap:
            return False
        if any(unit(o) == unit(l) or o.get("ticker") == l.get("ticker") for o in sel):
            return False
        if sum(1 for o in sel if game(o) == game(l)) >= cfg["max_legs_per_game"]:
            return False
        if _conflicts(sel, l):
            return False
        sel.append(l)
        return True

    def score(l):
        try:
            sc = sweet_spot_score(l, cfg)
            return (1 if sc.get("sharp_disagreement") else 0, -sc["score"], str(l["ticker"]))
        except (KeyError, TypeError, ValueError):
            return (1, 0.0, str(l["ticker"]))

    ranked = sorted(pool, key=score)
    lowest = sorted(pool, key=lambda l: (float(l["side_ask"]), str(l["ticker"])))
    degrees = {id(l): sum(1 for o in pool if o is not l and game(o) == game(l)
                          and (unit(o) == unit(l) or _conflicts([o], l))) for l in pool}
    flexible = sorted(ranked, key=lambda l: degrees[id(l)])
    orders = [ranked, lowest, flexible,
              sorted(ranked, key=lambda l: 0 if is_prop(l) else 1),
              sorted(ranked, key=lambda l: 0 if _kind_norm(l) == "game_total" else 1)]

    # Prefer staying within the tier's target: a stop applies only when the current ticket
    # already has at least as many legs as every lower tier.
    lower_max = max((len(x) for x in previous.values()), default=0)
    trials = []

    def valid(ls):
        sel = []
        for l in ls:
            add(sel, l)
        return len(sel) == len(ls)

    if valid(current):
        trials.append(list(current))
    seeds = [[]] + [list(x) for x in [current] + list(previous.values()) if x and valid(x)
                    and all(eligible(l) for l in x)]
    for seed in seeds:
        for order in orders:
            sel = list(seed)
            for l in order:
                if cap and len(sel) >= cap:
                    break
                if len(sel) >= max(2, lower_max) and mult(sel) >= want:
                    break
                add(sel, l)
            trials.append(sel)

    # Use the lowest-priced qualifying rung of each selected market to raise the multiple.
    by_unit = {}
    for l in lowest:
        by_unit.setdefault(unit(l), []).append(l)
    for base in list(trials):
        if mult(base) >= want:
            continue
        improved = list(base)
        for i, cur in enumerate(improved):
            for alt in by_unit.get(unit(cur), []):
                if float(alt["side_ask"]) >= float(cur["side_ask"]) - 1e-9:
                    break
                trial = improved[:i] + [alt] + improved[i + 1:]
                if valid(trial):
                    improved = trial
                    break
            if mult(improved) >= want:
                break
        trials.append(improved)

    seen = {key(x) for x in previous.values()}
    # If the fullest set duplicates a lower tier, try an alternate qualifying rung first.
    for base in list(trials):
        if key(base) not in seen:
            continue
        found = False
        for i, cur in enumerate(base):
            for alt in by_unit.get(unit(cur), []):
                if alt.get("ticker") == cur.get("ticker") and alt.get("side") == cur.get("side"):
                    continue
                trial = base[:i] + [alt] + base[i + 1:]
                if key(trial) not in seen and valid(trial):
                    trials.append(trial)
                    found = True
                    break
            if found:
                break
        if not found and len(base) > max(2, lower_max):
            worst = max(range(len(base)), key=lambda i: float(base[i]["side_ask"]))
            trials.append(base[:worst] + base[worst + 1:])

    if not trials:
        return []

    def preference(x):
        m = mult(x)
        reached = m >= want and len(x) >= 2
        return (
            key(x) not in seen,
            len(x) >= lower_max,
            len(x) if not reached else lower_max,
            reached,
            -abs(math.log(max(m, 1e-9) / want)) if reached else m,
            len(x),
        )
    return [dict(l) for l in max(trials, key=preference)]


def _event_of_leg(l):
    return str(l.get("event_ticker") or "-".join(str(l.get("ticker") or l.get("market_ticker") or "").split("-")[:2]))


def _true_max_compatible(sel, l, cfg):
    """Add any nonconflicting leg, limited only by Kalshi's per-event collection rules."""
    tk = l.get("ticker") or l.get("market_ticker")
    limits = cfg.get("_kalshi_event_limits")
    ev = _event_of_leg(l)
    if any((o.get("ticker") or o.get("market_ticker")) == tk for o in sel):
        return False
    # Kalshi rejects alternate rungs of the same market as duplicated_legs.
    if any(unit(o) == unit(l) for o in sel):
        return False
    if limits is not None and ev in limits:
        e = limits[ev]
        mx = e.get("size_max")
        if mx is not None and int(mx) > 0 and sum(1 for o in sel if _event_of_leg(o) == ev) >= int(mx):
            return False
        if e.get("is_yes_only") and str(l.get("side")).lower() != "yes":
            return False
    elif any(unit(o) == unit(l) for o in sel):
        # No collection metadata: retain one rung per market unit.
        return False
    return not _conflicts(sel, l)


def true_max_combo_ok(legs, cfg):
    for i, l in enumerate(legs):
        if not str(l.get("cal_source") or "").startswith("v2:"):
            return False
        if not _true_max_compatible(legs[:i], l, cfg):
            return False
    mx = cfg.get("_kalshi_size_max")
    return not mx or len(legs) <= int(mx)


def _true_max_tier(cands, cfg, used, cap, fl, previous):
    from research.live_snipe import forward_recal, side_first_gate as sfg
    from research.live_snipe.ncaaf_admission import ncaaf_problem

    floor = max(0.85, float(fl or 0.85))
    pool = []
    for l in cands:
        p, ask = _f(l.get("model_p")), _f(l.get("side_ask"))
        if p is None or ask is None or p < floor - 1e-9:
            continue
        if not (.85 - 1e-9 <= ask <= min(.95, float(cfg.get("max_ask", .95))) + 1e-9):
            continue
        if ask < float(cfg.get("min_ask", .85)) - 1e-9:
            continue
        mg = l.get("model_gate")
        if mg is not None:
            if not isinstance(mg, dict) or mg.get("ok") is not True:
                continue
            rp = _f(mg.get("recal_p"))
            if rp is not None and (rp < floor - 1e-9 or rp + 1e-9 < ask + forward_recal.fee_per_contract(ask)):
                continue
        if sweet_spot_enabled(cfg) and not sweet_spot_eligible(l, cfg, floor):
            continue
        sf = l.get("side_first")
        if isinstance(sf, dict) and sf.get("status") == "rejected":
            continue
        if cfg.get("_true_max_strict"):
            if sfg.parse(l) and (not isinstance(sf, dict) or sf.get("status") != "aligned"):
                continue
            if is_prop(l) and "PROT" not in str(l.get("ticker") or "").split("-")[0].upper():
                continue
        sh = _f(l.get("sharp_p"))
        if cfg.get("_true_max_strict") and sh is not None:
            cp = _f(l.get("cal_p"))
            if abs((cp if cp is not None else p) - sh) > .07 + 1e-12:
                continue
        if tighter_no_ceiling(l, used) or ncaaf_problem(l):
            continue
        pool.append(l)

    def low(l):
        return (float(l["side_ask"]), str(l.get("ticker")))

    lowest = sorted(pool, key=low)
    degrees = {}
    for i, l in enumerate(pool):
        degrees[i] = sum(1 for j, o in enumerate(pool) if i != j and game(o) == game(l)
                         and not _true_max_compatible([o], l, cfg))
    idx = {id(l): i for i, l in enumerate(pool)}
    flexible = sorted(pool, key=lambda l: (degrees[idx[id(l)]], low(l)))

    # First select one rung for every compatible market unit, then add any further
    # alternate rungs that Kalshi permits within the same event.
    def fill(order):
        sel = []
        units = set()
        for l in order:
            if cap and len(sel) >= cap:
                return sel
            if unit(l) not in units and _true_max_compatible(sel, l, cfg):
                sel.append(l)
                units.add(unit(l))
        return sel

    orders = [
        lowest, flexible,
        sorted(lowest, key=lambda l: 0 if _kind_norm(l) == "game_total" else 1),
        sorted(lowest, key=lambda l: 0 if is_prop(l) else 1),
        sorted(lowest, key=lambda l: 0 if _kind_norm(l) in ("moneyline", "spread") else 1),
    ]
    trials = [fill(o) for o in orders]
    prev = {tuple(sorted((str(l.get("ticker")), str(l.get("side"))) for l in x)) for x in previous.values()}

    def pref(x):
        k = tuple(sorted((str(l.get("ticker")), str(l.get("side"))) for l in x))
        return (len(x), k not in prev, math.prod(1.0 / float(l["side_ask"]) for l in x))

    return [dict(l) for l in max(trials, key=pref)]


def build_ladder(cands, ladder, cfg, shared_cap=2, leg_caps=None):
    if cfg.get("ordered_ladder", False) and cfg.get("true_max_1000", False):
        from research.live_snipe import ordered_ladder
        cfg["_ordered_lower_caps"] = {float(k): c for k, c in (leg_caps or {}).items() if float(k) != 1000.0}
        try:
            alt_legtype_prepare(list(cands) + list(cfg.get("_tiebreak_extra") or []), cfg)
            return ordered_ladder.build(cands, ladder, cfg, floor=cfg["floor"])
        finally:
            cfg.pop("_ordered_lower_caps", None)
    # Lowest tier first. BP-92 rejects fills under half the tag, so on a thin slate filling
    # the lower tiers beats shrinking every tier below that cutoff.
    used, rungs, info = {}, {}, {}
    alt_legtype_prepare(list(cands) + list(cfg.get("_tiebreak_extra") or []), cfg)
    cfg["_alt_legtype_prepared"] = True
    for tier in sorted(ladder):
        want = posted_target(tier, cfg)
        cap = (leg_caps or {}).get(tier)
        for fl in (cfg["floor"], cfg["fallback_floor"]):
            sel = build([l for l in cands if l["model_p"] >= fl - 1e-9], want, cfg, used, shared_cap, cap, floor=fl)
            pm = math.prod(1 / l["side_ask"] for l in sel)
            if pm >= want and len(sel) >= 2:
                break
        tie_changes = 0
        if no_high_tiebreak_enabled(cfg) and sel:
            tie_cands = [l for l in list(cands) + list(cfg.get("_tiebreak_extra") or [])
                         if l["model_p"] >= fl - 1e-9]
            if sweet_spot_enabled(cfg):
                tie_cands = [l for l in tie_cands if sweet_spot_eligible(l, cfg, fl)]
                # Preserve NO-high tie-breaks, using the best-value rung of each replacement player.
                chosen = {}
                for l in tie_cands:
                    sc = sweet_spot_score(l, cfg)
                    key = (1 if sc.get("sharp_disagreement") else 0, 0 if sc["preferred_band"] else 1,
                           -sc["score"], str(l["ticker"]))
                    u = unit(l)
                    if _prop_alt_shape(l, cfg) != "NO_high" or not _tie_gate_ok(l, cfg, fl):
                        continue
                    if u not in chosen or key < chosen[u][0]:
                        chosen[u] = (key, l)
                tie_cands = []
                for _, l in chosen.values():
                    d = dict(l)
                    d["sweet_spot"] = sweet_spot_score(l, cfg)
                    tie_cands.append(d)
            sel, tie_changes = apply_no_high_tiebreak(sel, tie_cands, cfg, used, shared_cap, fl, want)
            if tie_changes:
                pm = math.prod(1 / l["side_ask"] for l in sel)
        maximized = False
        if float(tier) == 1000.0 and cfg.get("true_max_1000", False):
            before_n = len(sel)
            sel = _true_max_tier(list(cands), cfg, used, cap, cfg["floor"], rungs)
            pm = math.prod(1 / l["side_ask"] for l in sel)
            maximized = True
        elif float(tier) == 1000.0 and (pm < want or len(sel) < max((len(x) for x in rungs.values()), default=0)):
            before_n = len(sel)
            best = _max_top_tier(list(cands), tier, want, cfg, used, cap, fl, sel, rungs)
            if best and len(best) >= max((len(x) for x in rungs.values()), default=0):
                sel = best
                pm = math.prod(1 / l["side_ask"] for l in sel)
                maximized = True
            elif best and len(best) > len(sel):
                sel = best
                pm = math.prod(1 / l["side_ask"] for l in sel)
                maximized = True
        for l in (sel if pm >= want * cfg.get("min_build_ratio", 0) else []):
            for k in ((l["ticker"], l["side"]),) + ((unit(l),) if is_prop(l) else ()):
                used[k] = used.get(k, 0) + 1
        rungs[tier] = sel
        info[tier] = {"prob_floor_used": fl, "prob_floor_note": "v2 calibrated floor %.2f" % fl,
                      "posted_target": round(want, 1), "target_met": pm >= want,
                      "est_win_p": round(math.prod(l["model_p"] for l in sel), 6) if sel else None,
                      "est_fill_mult": round(pm * fill_ratio(pm, cfg), 1) if sel else None}
        if tie_changes:
            info[tier]["no_high_tiebreak_changes"] = tie_changes
        if maximized:
            info[tier]["max_qualifying_legs"] = {"before": before_n, "after": len(sel),
                                                  "note": "top tier reuses qualifying legs across tiers"}
    cfg.pop("_alt_legtype_prepared", None)
    return rungs, info


def combo_ok(legs, cfg):
    for i, l in enumerate(legs):
        if _conflicts(legs[:i], l) or not str(l.get("cal_source") or "").startswith("v2:"):
            return False
    u, g = set(), {}
    for l in legs:
        if unit(l) in u:
            return False
        u.add(unit(l))
        g[game(l)] = g.get(game(l), 0) + 1
    return max(g.values(), default=0) <= cfg["max_legs_per_game"]
