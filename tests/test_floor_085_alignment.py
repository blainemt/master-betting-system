"""Blaine, Dec 30 2026 8:34 AM PT: inclusive 85% per-leg floor."""
import inspect
from datetime import datetime, timedelta, timezone

import pytest

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import mandatory_model_gate as mg
from research.live_snipe import news_latency_shadow as shadow
from research.live_snipe import news_latency_trigger as trigger
from research.live_snipe import preplacement_gate as pg
from research.live_snipe import prewarm_pool as pw
from scripts import requote_loop as rq


@pytest.fixture
def placer_floor(monkeypatch):
    monkeypatch.setattr(fp, "default_ticket_stake", lambda: 2.5)
    return fp.build_parser().parse_args(["--pool", "x"])


def mock_gate(monkeypatch):
    calls = []

    def gate(legs, *, floor=mg.DEFAULT_FLOOR, **kw):
        calls.append((floor, [l["ticker"] for l in legs]))
        kept = [l for l in legs if l["model_p"] >= floor]
        return {"kept": kept, "passed": kept, "rejected": []}

    monkeypatch.setattr(mg, "gate_legs", gate)
    return calls


def test_module_defaults_match_placer(placer_floor):
    a = placer_floor
    assert [a.min_price, a.prob_floor, a.prob_floor_fallback, a.model_gate_floor] == [0.85] * 4
    floors = {
        "prewarm": pw.LEG_FLOOR,
        "requote": rq.DEFAULT_PROB_FLOOR,
        "requote function": inspect.signature(rq.choose_prob_floor).parameters["floor"].default,
        "requote fallback": rq.FALLBACK_PROB_FLOOR,
        "requote function fallback": inspect.signature(rq.choose_prob_floor).parameters["fallback"].default,
        "news shadow": shadow.FLOOR,
        "news dry run": inspect.signature(trigger.run_dry_run).parameters["floor"].default,
        "model gate": mg.DEFAULT_FLOOR,
        "preplacement model": pg.DEFAULT_MODEL_FLOOR,
        "preplacement ask": pg.DEFAULT_ASK_FLOOR,
    }
    assert floors == {k: a.model_gate_floor for k in floors}
    assert shadow.MAX_ASK == 0.95
    assert inspect.signature(trigger.run_dry_run).parameters["max_ask"].default == 0.95


@pytest.mark.parametrize("yes_ask,no_ask,prob,accepted", [
    (0.85, 0.85, 0.85, True),
    (0.86, 0.86, 0.86, True),
    (0.87, 0.87, 0.90, True),
    (0.849, 0.85, 0.90, False),
    (0.85, 0.849, 0.90, False),
    (0.85, 0.85, 0.849, False),
    (0.90, 0.90, 0.89, False),  # model_p must still cover the ask
    (0.95, 0.95, 0.97, True),
    (0.951, 0.951, 0.97, False),
])
def test_prewarm_tiebreak_boundaries(yes_ask, no_ask, prob, accepted):
    now = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)
    series = "KXNBAPTSPROT"
    tk = series + "-26DEC31HOUGSW-HOUASENGUN28-6"
    yes = {"kind": "prot_prop", "side": "yes", "sport": "NBA", "side_ask": yes_ask}
    market = {
        "ticker": tk, "status": "active", "title": "Alperen Sengun: 6+ points",
        "no_ask_dollars": str(no_ask), "no_bid_dollars": str(round(no_ask - 0.01, 3)),
        "rules_secondary": fp.PROTECTED_RULE_TEXT,
    }
    with pytest.MonkeyPatch.context() as m:
        m.setattr(pw, "model_prob_for_prop", lambda leg, models: {
            "model_mean": 4.0, "model_p": prob, "projected_minutes": 34,
        })
        out = pw.no_high_tiebreak_candidates({series: [market]}, [yes], {}, now)
    assert bool(out) is accepted


@pytest.mark.parametrize("prob,accepted", [(0.849, False), (0.85, True), (0.86, True), (0.87, True)])
def test_requote_fallback_boundary(prob, accepted):
    legs = [{"ticker": "A", "side": "yes", "model_p": prob}]
    ch = rq.choose_prob_floor(legs, lambda ls: bool(ls))
    assert bool(ch["legs"]) is accepted
    if accepted:
        assert ch["prob_floor_used"] == 0.85


ASKS = [(0.849, False), (0.85, True), (0.86, True), (0.87, True), (0.95, True), (0.951, False)]


@pytest.mark.parametrize("ask,accepted", ASKS)
def test_news_shadow_boundary(monkeypatch, ask, accepted):
    calls = mock_gate(monkeypatch)
    tk = "KXNBAPTSPROT-26DEC31HOUGSW-HOUTEAMMATE1-6"
    leg = {
        "ticker": tk, "side": "yes", "player": "Teammate", "side_ask": ask, "model_p": 0.97,
        "start_utc": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
    }
    monkeypatch.setattr(shadow, "latest_snapshot", lambda: {})
    monkeypatch.setattr(shadow, "load_pool", lambda: {(tk, "yes"): leg})
    out = shadow.evaluate_shocks([{"sport": "nba", "team_abbr": "HOU", "player": "Injured"}], [])
    assert bool(out) is accepted
    assert [c[0] for c in calls] == ([0.85] if accepted else [])


@pytest.mark.parametrize("ask,accepted", ASKS)
def test_news_dry_run_boundary(monkeypatch, tmp_path, ask, accepted):
    calls = mock_gate(monkeypatch)
    tk = "KXNBAPTSPROT-26DEC31HOUGSW-HOUTEAMMATE1-6"
    monkeypatch.setattr(trigger, "load_recent_out_news", lambda **kw: [
        {"team_abbr": "HOU", "player": "Injured"}
    ])
    monkeypatch.setattr(trigger, "load_board_legs", lambda: [
        {"ticker": tk, "side": "yes", "player": "Teammate", "ask": ask, "model_p": 0.85}
    ])
    monkeypatch.setattr(trigger, "KALSHI_BRONZE", tmp_path / "absent")
    out = trigger.run_dry_run()
    assert len(out["top_candidates"]) == int(accepted)
    assert [c[0] for c in calls] == ([0.85] if accepted else [])
    override = trigger.run_dry_run(floor=0.90)
    assert override["top_candidates"] == []
