import json
import subprocess

import pytest

from research.bankroll import stake_schedule as ss
from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import mandatory_model_gate as mg
from research.live_snipe import preplacement_gate as pg
from research.live_snipe import leg_policy_v2 as v2
from scripts import place_combo as pc
from scripts import requote_loop as rq


FLOORS = ("min_price", "prob_floor", "prob_floor_fallback", "model_gate_floor")


def ledger(tmp_path, rows):
    p = tmp_path / "ledger.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return p


def fill(i, ts="2026-12-29T12:00:00-08:00", **kw):
    return dict(event="combo_fill", order_id=f"o{i}", market_ticker=f"KX{i}", stake=2.5, ts_pt=ts, **kw)


def settled(i, **kw):
    d = dict(event="settlement", order_id=f"o{i}", market_ticker=f"KX{i}", won=True, payout=625.0)
    d.update(kw)
    return d


@pytest.mark.parametrize("count,expected", [
    (0, 2.5), (1, 5), (3, 5), (4, 10), (6, 10), (7, 25), (9, 25),
    (10, 50), (12, 50), (13, 100), (20, 100),
])
def test_stake_steps(count, expected):
    from datetime import datetime
    assert ss.stake(count, datetime(2026, 12, 30, 23, 59, tzinfo=ss.PT)) == expected


def test_only_qualifying_real_wins_count(tmp_path):
    rows = []
    for i in range(7):
        rows.append(fill(i, ts="2026-12-29T07:59:00Z" if i == 0 else "2026-12-29T08:01:00Z"))
    rows += [
        settled(0),                         # Dec 28 in Pacific time
        settled(1), settled(1),             # duplicate settlement counts once
        settled(2, payout=624.9),           # below 250x
        settled(3, won=False),
        dict(event="leg_grades", order_id="o4", won=True, payout=625),
        fill(8, mode="paper"), settled(8, mode="paper"),
        settled(5, order_id=None),          # joined by ticker
    ]
    assert ss.wins(ledger(tmp_path, rows)) == 2


def test_subprocess_schedule_and_fallback(tmp_path, monkeypatch):
    rows = ledger(tmp_path, [fill(1), settled(1)])
    out = subprocess.run([ss.sys.executable, ss.__file__, str(rows)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == {"wins_since_dec29": 1, "stake_per_ticket": ss.stake(1)}

    monkeypatch.setattr(ss, "DEFAULT_PATH", rows)
    ss._cache.clear()
    calls = []

    def fake_run(*a, **kw):
        calls.append(a)
        return subprocess.CompletedProcess(a, 0, stdout='{"wins_since_dec29":1,"stake_per_ticket":5.0}\n', stderr="")

    monkeypatch.setattr(ss.subprocess, "run", fake_run)
    assert ss.default_stake() == 5.0
    assert ss.default_stake() == 5.0
    assert len(calls) == 1
    ss._cache.clear()

    def fail(*a, **kw):
        raise subprocess.CalledProcessError(1, "stake_schedule")

    monkeypatch.setattr(ss.subprocess, "run", fail)
    assert ss.default_stake() == ss.fallback_stake()
    ss._cache.clear()
    monkeypatch.setattr(ss, "DEFAULT_PATH", tmp_path / "missing")
    assert ss.default_stake() == ss.fallback_stake()
    ss._cache.clear()


def test_defaults_and_explicit_values(monkeypatch):
    monkeypatch.setattr(ss, "default_stake", lambda: 10.0)
    a = fp.build_parser().parse_args(["--pool", "x"])
    assert a.stake == 10.0
    assert [getattr(a, k) for k in FLOORS] == [0.85] * 4
    assert a.leg_policy == "v2"
    assert a.min_fill_ratio == 0.0
    b = fp.build_parser().parse_args(["--pool", "x", "--stake", "1", "--min-fill-ratio", "0.7"])
    assert b.stake == 1.0 and b.min_fill_ratio == 0.7

    sent = []
    def request(method, path, body):
        sent.append(body)
        return 201, {"id": "rfq"}
    rq.create_rfq(request, "KXMVE-TEST")
    rq.create_rfq(request, "KXMVE-TEST", 1.0)
    assert [x["target_cost_centi_cents"] for x in sent] == [100000, 10000]
    assert pg.scheduled_stake_cap() == 10.0


@pytest.mark.parametrize("flag", ["--prob-floor", "--model-gate-floor"])
@pytest.mark.parametrize("value", [0.80, 0.90])
def test_explicit_ticket_floor(flag, value):
    a = fp.build_parser().parse_args(["--pool", "x", flag, str(value)])
    assert [getattr(a, k) for k in FLOORS] == [value] * 4


def test_separate_explicit_floor_is_preserved():
    a = fp.build_parser().parse_args(["--pool", "x", "--prob-floor", "0.80", "--min-price", "0.92"])
    assert a.min_price == 0.92 and a.prob_floor == 0.80 and a.model_gate_floor == 0.80


def test_kq_default_ticket_and_environment(monkeypatch):
    from research.live_snipe import kq
    seen = []

    def request(method, path, body=None):
        assert method == "GET"
        if "/rfqs/" in path:
            return 200, {"rfq": {"market_ticker": "KXMVE-TEST"}}
        if path.endswith("KXMVE-TEST"):
            return 200, {"market": {"mve_selected_legs": [{"market_ticker": "KXTEST", "side": "yes"}]}}
        return 200, {"market": {"yes_ask_dollars": "0.86"}}

    monkeypatch.setattr(kq, "_GB198_ORIG_REQ", request)
    monkeypatch.setattr(mg, "require_all_legs", lambda legs, **kw: seen.append(kw["floor"]))
    monkeypatch.delenv("GB198_KQ_GATE_FLOOR", raising=False)
    path = "/trade-api/v2/communications/rfqs/r/quotes/q/accept"
    kq._gb198_gate_accept(path)
    token = mg.TICKET_GATE_FLOOR.set(0.80)
    try:
        kq._gb198_gate_accept(path)
        monkeypatch.setenv("GB198_KQ_GATE_FLOOR", "0.90")
        kq._gb198_gate_accept(path)
    finally:
        mg.TICKET_GATE_FLOOR.reset(token)
    assert seen == [0.85, 0.80, 0.90]
    assert mg.DEFAULT_FLOOR == 0.85
    assert v2.load_cfg()["floor"] == 0.85


from tests.test_cos101_oos_tier_and_fill_floor import positive_lower_oos  # noqa: E402,F401


def test_combo_stake_and_fill_logging(tmp_path, monkeypatch, positive_lower_oos):
    import tests.test_cos101_oos_tier_and_fill_floor as t
    monkeypatch.setattr(pc, "default_ticket_stake", lambda: 2.5)
    default = t.run_ladder(tmp_path, 0.40, target_cost_centi_cents=None)
    explicit = t.run_ladder(tmp_path, 0.40, target_cost_centi_cents=None, stake=1.0)
    strict = t.run_ladder(tmp_path, 0.40, min_fill_fair=0.60)
    for res in (default, explicit):
        assert not t.has(res, "fill_fair_below_min"), (res.reasons, res.notes)
        assert any(n.startswith("fill ratio COS101: fill/fair=") for n in res.notes), res.notes
    assert t.has(strict, "fill_fair_below_min"), (strict.reasons, strict.notes)
    assert default.to_dict() != {} 
    return_values = (default, explicit)
    assert not any("max_stake_override_requires" in str(r) for r in return_values[0].reasons)


def test_combo_cli_overrides():
    p = pc.build_arg_parser()
    a = p.parse_args(["--legs-json", "x.json"])
    assert a.stake is None and a.min_fill_fair == 0.0 and a.min_target_ratio == 0.0
    b = p.parse_args(["--legs-json", "x.json", "--stake", "1", "--min-fill-ratio", "0.6", "--min-target-ratio", "0.5"])
    assert b.stake == 1 and b.min_fill_fair == 0.6 and b.min_target_ratio == 0.5


