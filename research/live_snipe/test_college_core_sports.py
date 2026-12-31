import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from research.live_snipe import college_game_lines as cg
from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import game_line_model as glm
from research.live_snipe import leg_policy_v2 as v
from research.live_snipe import mandatory_model_gate as mmg
from research.live_snipe import prewarm_pool as pw

NOW = datetime(2026, 12, 30, 12, 30, tzinfo=timezone.utc)
TIP = "2026-12-30T20:00:00Z"
RULES = dict(min_price=0.85, max_price=0.99, max_spread=0.08)


def market(t, no=True):
    ya, yb = (0.11, 0.10) if no else (0.90, 0.89)
    return {"ticker": t, "event_ticker": "-".join(t.split("-")[:2]), "status": "active",
            "yes_ask_dollars": str(ya), "yes_bid_dollars": str(yb),
            "no_ask_dollars": str(round(1-yb, 2)), "no_bid_dollars": str(round(1-ya, 2)),
            "rules_secondary": "", "yes_sub_title": "Team", 
            "floor_strike": (120.5 if "SPREAD" not in t and t.split("-")[0].endswith(("TOTAL",)) else
                             10.5 if "SPREAD" in t else None)}


TOTAL = "KXNCAAMBTOTAL-26DEC30DUKEUNC-121"
SPREAD = "KXNCAAMBSPREAD-26DEC30DUKEUNC-UNC11"
MONEY = "KXNCAAMBGAME-26DEC30KANSKU-KANS"
FOOTBALL = "KXNCAAFSPREAD-26DEC30LOUAUB-LOU11"


@pytest.fixture
def models(monkeypatch):
    state = {"value": {"model_p": 0.94, "generated": (NOW-timedelta(hours=1)).isoformat(),
                       "source": "test_in_house_model"}}
    monkeypatch.setattr(glm, "game_model_lookup", lambda l: state["value"])
    return state


def candidate(t=SPREAD, side="no", **kw):
    l = fp.refresh_leg({"ticker": t, "side": side}, market(t, no=side == "no"))
    l["game_tip_utc"] = TIP
    l.update(kw)
    return l


@pytest.mark.parametrize("t,side", [(TOTAL, "no"), (SPREAD, "no"), (MONEY, "yes"), (FOOTBALL, "no")])
def test_v2_college_lines_use_in_house_model(models, t, side):
    k, d = v.screen([candidate(t, side)], v.load_cfg(), "2026-12-30", {}, NOW)
    assert not d and len(k) == 1
    assert k[0]["raw_model_p"] == 0.94
    assert k[0]["cal_source"] == "v2:game_line_model"
    g = mmg.gate_legs(k, floor=0.85, now=NOW, log=False)
    assert len(g["kept"]) == 1


@pytest.mark.parametrize("value,extra,reason", [
    (None, {}, "no in-house game model_p"),
    (None, {"model_p": 0.97, "model_generated": NOW.isoformat()}, "no in-house game model_p"),
    ("missing", {"sharp_p": 0.90, "sharp_source": "odds_api_h2h"}, "no in-house game model_p"),
    (0.84, {}, "< floor 0.85"),
    (0.88, {}, "< side_ask"),
    (0.95, {"model_p": 0.86, "model_generated": NOW.isoformat()}, "< side_ask"),
    (0.95, {"sharp_p": 0.40, "sharp_source": "odds_api_h2h"}, "sportsbook contradicts side"),
    (0.95, {"sharp_p": float("nan"), "sharp_source": "odds_api_h2h"}, "invalid sportsbook probability"),
    ("stale", {}, "stale in-house game model"),
])
def test_v2_college_lines_fail_closed(models, value, extra, reason):
    if value is None or value == "missing":
        models["value"] = None
    elif value == "stale":
        models["value"] = dict(models["value"], generated=(NOW-timedelta(hours=30)).isoformat())
    else:
        models["value"] = dict(models["value"], model_p=value)
    k, d = v.screen([candidate(**extra)], v.load_cfg(), "2026-12-30", {}, NOW)
    assert not k and len(d) == 1
    assert any(reason in w for w in d[0]["reasons"]), d


def test_v2_college_supporting_sportsbook_and_sport_list(models):
    cfg = v.load_cfg()
    assert cfg["allowed_sports"] == ["NBA", "NFL", "NHL", "NCAAB", "NCAAF"]
    l = candidate(FOOTBALL, sharp_p=0.91, sharp_source="odds_api_h2h", sharp_age_min=5)
    k, d = v.screen([l], cfg, "2026-12-30", {}, NOW)
    assert not d and k[0]["cal_source"] == "v2:game_line_model+book_check"
    mlb = candidate("KXMLBGAME-26DEC30NYYBOS-NYY", "yes")
    k, d = v.screen([mlb], cfg, "2026-12-30", {}, NOW)
    assert not k and "sport MLB not allowed" in d[0]["reasons"]


def test_ncaab_total_watch_log_and_mandatory_gate(models, monkeypatch, tmp_path):
    log = tmp_path / "watch.jsonl"
    monkeypatch.setattr(fp, "WATCH_LOG_PATH", log)
    l = candidate(TOTAL)
    kept, dropped = fp.apply_standing_rules([l], **RULES)
    assert not dropped and kept[0]["watch_item"] is True
    rows = [json.loads(x) for x in log.read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["ticker"] == TOTAL and "83.3%" in rows[0]["reason"]

    assert mmg.gate_legs(kept, floor=0.85, now=NOW, log=False)["kept"]
    for value in (None, {"model_p": 0.80, "generated": NOW.isoformat(), "source": "test"},
                  {"model_p": 0.88, "generated": NOW.isoformat(), "source": "test"}):
        models["value"] = value
        g = mmg.gate_legs(kept, floor=0.85, now=NOW, log=False)
        assert not g["kept"] and len(g["rejected"]) == 1

    # Other sports keep their existing tail-total rules; YES totals remain unsupported.
    other = candidate("KXNCAAFTOTAL-26DEC30LOUAUB-121")
    assert any("no vetted extreme-tail rule" in p for p in fp.standing_rule_problems(other, **RULES))
    yes = candidate(TOTAL, "yes")
    assert any("not a supported YES" in p for p in fp.standing_rule_problems(yes, **RULES))


def test_prewarm_default_main_and_all_rungs_include_college(models, monkeypatch, tmp_path):
    markets = {}
    for t in (TOTAL, SPREAD, FOOTBALL, "KXNCAAWBGAME-26DEC30UCONNSC-UCONN", "KXEPLGAME-26DEC30ARSCHE-ARS"):
        markets.setdefault(t.split("-")[0], []).append(market(t, no=t.split("-")[0].endswith(("TOTAL", "SPREAD"))))

    def fake(method, path, body=None):
        assert method == "GET"
        if "multivariate_event_collections" in path:
            return 200, {"multivariate_contract": {"associated_event_tickers": [
                m["event_ticker"] for ms in markets.values() for m in ms]}}
        from urllib.parse import urlparse, parse_qs
        se = parse_qs(urlparse(path).query)["series_ticker"][0]
        return 200, {"markets": markets.get(se, [])}

    monkeypatch.setattr(pw, "now_pt", lambda: NOW.astimezone(pw.PT))
    monkeypatch.setattr(pw, "load_models", lambda dates: {})
    monkeypatch.setattr(pw, "load_sharp_payloads", lambda *a, **k: ({}, {}))
    monkeypatch.setattr(cg.StartTimes, "get", lambda self, l: {"start": TIP, "state": "pre", "source": "test"})

    for all_rungs in (False, True):
        out = tmp_path / ("all" if all_rungs else "main")
        args = SimpleNamespace(date="2026-12-30", include_next_day=False, req=fake, include_ncaab=True,
                               workers=2, min_price=0.85, max_price=0.99, max_spread=0.08, out_dir=str(out),
                               odds_max_age_min=20, no_odds_fetch=True, min_best_p=0.70, all_rungs=all_rungs)
        pw.run(args)
        for name in ("latest_pool.json", "placer_compat_pool.json"):
            legs = json.loads((out/name).read_text())["legs"]
            got = {l["ticker"] for l in legs if l["side"] == "no" or l["ticker"] != FOOTBALL}
            assert {TOTAL, SPREAD, FOOTBALL} <= got
            assert not any(t.startswith(("KXNCAAWB", "KXEPL")) for t in got)
            assert all(l.get("model_p") == 0.94 and l.get("game_tip_utc") == TIP
                       for l in legs if l["ticker"] in (TOTAL, SPREAD, FOOTBALL))

    scan = pw.scan_markets(pw.GetOnly(fake), ["26DEC30"])
    assert set(scan["series"]) == {"KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAFSPREAD"}

    captured = {}
    def capture(args):
        captured["include"] = args.include_ncaab
        return {"generated_pt": "", "date_tokens": [], "total_s": 0, "markets_scanned": 0, "pool_legs": 0,
                "pool_by_type": {}, "pool_by_sport": {}, "pool_by_phase": {}, "structured_prob_legs": 0,
                "no_model_p_legs": 0, "prob_source_counts": {}, "placer_compatible_legs": 0,
                "kalshi_get_calls": 0, "kalshi_non_get_calls": 0, "rungs": {}}
    monkeypatch.setattr(pw, "run", capture)
    pw.main([])
    assert captured["include"] is True
    pw.main(["--exclude-ncaab"])
    assert captured["include"] is False


def test_verified_college_start_times(tmp_path):
    mp = tmp_path/"research/ncaab/capture"
    mp.mkdir(parents=True)
    (mp/"event_game_map.json").write_text(json.dumps({
        "26DEC30DUKEUNC": {"start_utc": "2026-12-30 20:00:00+00:00"}}))
    sb = tmp_path/"research/availability/snapshots/2026-12-29"
    sb.mkdir(parents=True)
    (sb/"ncaaf_tmrw_sb_1605PT.json").write_text(json.dumps({"events": [{
        "id": "1", "date": "2026-12-31T00:30Z", "status": {"type": {"state": "pre"}},
        "competitions": [{"competitors": [
            {"homeAway": "away", "team": {"abbreviation": "MIA"}},
            {"homeAway": "home", "team": {"abbreviation": "UTAH"}},
            ], "status": {"type": {"state": "pre"}}}]}]}))
    st = cg.StartTimes(tmp_path)
    assert st.get({"ticker": SPREAD})["start"] == "2026-12-30T20:00:00+00:00"
    assert st.get({"ticker": "KXNCAAFSPREAD-26DEC30MIAUTAH-MIA17"})["start"] == "2026-12-31T00:30:00+00:00"
    assert st.get({"ticker": FOOTBALL}) is None

@pytest.mark.parametrize("ticker", [SPREAD, FOOTBALL])
def test_college_high_model_probability_is_not_price_proxy(models, ticker):
    from research.preflight import prebet_audit
    models["value"] = dict(models["value"], model_p=0.9889)
    l = candidate(ticker, side_ask=0.98, side_bid=0.97)
    cfg_98 = dict(v.load_cfg(), max_ask=0.98)
    k, d = v.screen([l], cfg_98, "2026-12-30", {}, NOW)
    assert not d and len(k) == 1
    assert k[0]["cal_p"] == 0.9889
    assert prebet_audit.is_price_proxy_leg(k[0]) == (False, "")
    assert mmg.gate_legs(k, floor=0.85, now=NOW, log=False)["kept"]
    fallback = dict(k[0], market_fallback=True)
    assert prebet_audit.is_price_proxy_leg(fallback)[0] is True
