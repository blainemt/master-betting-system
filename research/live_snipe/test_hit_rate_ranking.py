import json
from pathlib import Path

import pytest

from research.live_snipe import ordered_ladder as ol


def leg(t, p, ask):
    return {"ticker": t, "side": "yes", "side_ask": ask, "model_p": p}


def test_rank_off_keeps_edge_first_and_on_prefers_agreement():
    disagree, agree = leg("A", .94, .85), leg("B", .93, .93)
    assert ol.rank(disagree, {}) < ol.rank(agree, {})
    on = {"hit_rate_ranking": True}
    assert ol.rank(agree, on) < ol.rank(disagree, on)


@pytest.mark.parametrize("on,want", [(False, "R1"), (True, "R2")])
def test_maximum_rung_choice_without_losing_legs(monkeypatch, on, want):
    pool = [leg("R1", .90, .86), leg("R2", .94, .93), leg("X", .90, .90)]
    unit = {"R1": "p", "R2": "p", "X": "x"}
    monkeypatch.setattr(ol, "eligible", lambda c, cfg, floor=None: list(c))
    monkeypatch.setattr(ol.v, "game", lambda l: "g")
    monkeypatch.setattr(ol.v, "_true_max_compatible",
                        lambda sel, l, cfg: all(unit[o["ticker"]] != unit[l["ticker"]] for o in sel))
    out = ol.maximum(pool, {"hit_rate_ranking": on})
    assert {l["ticker"] for l in out} == {want, "X"}


def test_live_config_is_valid_and_floors_unchanged():
    cfg = json.loads((Path(ol.__file__).parent / "leg_policy_v2.json").read_text())
    assert cfg["hit_rate_ranking"] is True
    assert (cfg["floor"], cfg["max_ask"]) == (.85, .95)
