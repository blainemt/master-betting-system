"""BP-95: red-team placer fixes RT-20261230-01/-02/-03 and the H33 shared-leg cap.

No network and no real orders: quote loops run on in-memory mocks, and the Dec 30
near-duplicate replay reads data/real_kalshi_combos.jsonl read-only.
  python3 -m pytest -q tests/test_bp95_redteam_fixes.py
"""
import itertools
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "live_snipe"))

from scripts import requote_loop as rq  # noqa: E402
from scripts import bp95_wave_guards as g95  # noqa: E402
from research.live_snipe import fast_parlay_placer as fp  # noqa: E402


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def leg(t, ask=0.95, model_p=0.93, side="yes"):
    return {"ticker": t, "side": side, "side_ask": ask, "model_p": model_p}


def quote(qid, fill_mult):
    return {"id": qid, "status": "open", "no_bid_dollars": str(round(1 - 1 / float(fill_mult), 6))}


LEGS = [leg("KXNBAPTSPROT-26DEC30G%d-P%d-5" % (i, i)) for i in range(63)]
FAIR = rq.posted_multiplier(LEGS)


def allin_ratio(fill_mult, fair=FAIR):
    return rq.quote_allin_mult(quote("x", fill_mult), 2.5) / fair


def run(first, later, stake=2.5):
    clock = Clock()
    opened = []

    def request(method, path, body=None):
        return 204, {}

    def open_round(legs):
        n = len(opened)
        opened.append(list(legs))
        mults = later[n] if n < len(later) else []
        return {"rfq_id": "rfq%d" % (n + 2), "quotes": [quote("q%d_%d" % (n, i), m) for i, m in enumerate(mults)],
                "legs": list(legs), "market_ticker": "M%d" % n}

    first_round = {"rfq_id": "rfq1", "quotes": [quote("q1_%d" % i, m) for i, m in enumerate(first)],
                   "legs": LEGS}
    out = rq.requote_loop(legs=LEGS, first_round=first_round, request=request, open_round=open_round,
                          clock=clock, start=0.0, shorten_check=False, stake=stake)
    return out, opened


# ------------------------------------------------------------ RT-20261230-03

def test_prefee_085_but_allin_below_does_not_early_accept():
    pre = 0.89 * FAIR
    assert 0.85 <= pre / FAIR
    assert allin_ratio(pre) < 0.85
    out, opened = run([pre], [[0.5 * FAIR], [0.5 * FAIR]])
    assert out["requote_stop_reason"] != "early_accept_fill_fair"
    assert out["requote_rounds"] == 3
    assert len(opened) == 2
    # best-effort: the best quote seen is still returned
    assert out["best"] is not None


def test_allin_at_or_above_085_early_accepts():
    good = 0.97 * FAIR
    assert allin_ratio(good) >= 0.85
    out, opened = run([good], [[FAIR]])
    assert out["requote_rounds"] == 1
    assert out["requote_stop_reason"] == "early_accept_fill_fair"
    assert opened == []
    assert out["requote_attempts"][0]["allin_fill_over_fair"] == pytest.approx(allin_ratio(good), abs=1e-3)


def test_best_quote_ranking_uses_allin_ratio():
    # Same legs/fair: higher all-in payout ranks first.
    a = rq.best_quote([quote("lo", 5.0), quote("hi", 6.0)], 7.0)
    assert a["quote"]["id"] == "hi"
    assert a["allin_fill_over_fair"] == pytest.approx(rq.quote_allin_mult(quote("hi", 6.0)) / 7.0)
    e_lo = dict(rq.quote_metrics(quote("lo", 5.0), 7.0), quote=quote("lo", 5.0))
    e_hi = dict(rq.quote_metrics(quote("hi", 6.0), 7.0), quote=quote("hi", 6.0))
    assert rq.is_better(e_hi, e_lo) and not rq.is_better(e_lo, e_hi)


def test_allin_ratio_falls_back_to_fee_gap_when_uncomputable():
    e = {"fill_over_fair": 0.89, "fair_mult": None, "quote": {}}
    assert rq.allin_fill_over_fair(e) == pytest.approx(0.84)


def test_dec30_early_accepts_replay_allin():
    """The 9 Dec 30 early accepts with all-in fill_to_fair < 0.85 must not stop at round 1."""
    path = ROOT / "data" / "real_kalshi_combos.jsonl"
    if not path.is_file():
        pytest.skip("combos ledger not present")
    bad = checked = 0
    for line in path.open():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("slate_date") != "2026-12-30" or r.get("event") != "combo_fill" or not r.get("placed"):
            continue
        if r.get("requote_stop_reason") != "early_accept_fill_fair" or (r.get("fill_to_fair") or 1) >= 0.85:
            continue
        c = r.get("chosen_quote_summary") or {}
        e = {"quote": r.get("chosen_quote") or {}, "fair_mult": c.get("fair_mult"),
             "fill_over_fair": c.get("fill_over_fair")}
        ratio = rq.allin_fill_over_fair(e, r.get("stake"))
        checked += 1
        bad += ratio >= 0.85
    assert checked == 9
    assert bad == 0


# ------------------------------------------------------------ RT-20261230-02

def _dec30_fills():
    path = ROOT / "data" / "real_kalshi_combos.jsonl"
    fills = {}
    if path.is_file():
        for line in path.open():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("slate_date") == "2026-12-30" and r.get("event") == "combo_fill" and r.get("placed"):
                fills[r["tag"]] = r
    return fills


def test_near_duplicate_guard_catches_all_25_dec30_pairs():
    fills = _dec30_fills()
    if not fills:
        pytest.skip("no Dec 30 fills")
    near = caught = exact_pairs = 0
    for ta, tb in itertools.combinations(sorted(fills, key=lambda t: fills[t]["ts_pt"]), 2):
        a, b = fills[ta], fills[tb]
        A, B = set(fp.combo_leg_set(a["legs"])), set(fp.combo_leg_set(b["legs"]))
        if len(A & B) / min(len(A), len(B)) < 0.80:
            continue
        if A == B:
            exact_pairs += 1
            continue
        near += 1
        reg = fp.ComboRegistry({"tickers": {}, "leg_sets": {fp.combo_leg_set(a["legs"]): ta},
                                "fill_ids": {}, "order_ids": {}})
        hit = reg.check_near_duplicate(tb, b["legs"])
        caught += bool(hit and hit["ticket"] == ta)
    assert exact_pairs == 4
    assert near == 25
    assert caught == 25


def test_near_duplicate_across_wave_rungs_and_threshold():
    base = [leg("T%d" % i) for i in range(10)]
    reg = fp.ComboRegistry()
    reg.mark_bought("W_50X", "MT1", base)
    eight = base[:8] + [leg("X1"), leg("X2")]          # 8/10 of smaller = 0.80
    seven = base[:7] + [leg("X1"), leg("X2"), leg("X3")]  # 0.70
    hit = reg.check_near_duplicate("W_100X", eight)
    assert hit and hit["ticket"] == "W_50X" and hit["by"] == "run_bought"
    assert reg.check_near_duplicate("W_250X", seven) is None
    # read-only: does not claim
    assert reg.check_legs("W_100X", eight) is None


def test_near_duplicate_same_day_ledger_rows():
    base = [leg("L%d" % i) for i in range(5)]
    led = {"tickers": {}, "leg_sets": {fp.combo_leg_set(base): "EARLIER_TODAY"}, "fill_ids": {}, "order_ids": {}}
    reg = fp.ComboRegistry(led)
    hit = reg.check_near_duplicate("NEW", base[:4] + [leg("Z")])
    assert hit and hit["by"] == "ledger_same_day" and hit["overlap"] == pytest.approx(0.8)
    assert reg.check_near_duplicate("EARLIER_TODAY", base) is None  # itself


# ------------------------------------------------------------ H33 shared-leg cap

def test_h33_caps_leg_at_two_rungs_unless_edge():
    shared = leg("S", ask=0.90, model_p=0.90)
    edge = leg("E", ask=0.85, model_p=0.92)
    rungs = {t: [dict(shared), dict(edge), leg("U%g" % t), leg("V%g" % t)] for t in (50.0, 100.0, 250.0)}
    out, rep = g95.h33_enforce(rungs)
    on = lambda t: [x for x in out[t] if x["ticker"] == "S"]
    assert on(50.0) and on(100.0) and not on(250.0)
    assert all(any(x["ticker"] == "E" for x in out[t]) for t in out)  # edge 7pp exempt
    assert rep["cap"] == 2 and rep["edge_exemption"] == 0.05
    assert rep["dropped"][0]["ticker"] == "S"


def test_h33_never_trims_below_two_legs():
    s1, s2 = leg("S1"), leg("S2")
    rungs = {50.0: [s1, s2], 100.0: [s1, s2], 250.0: [dict(s1), dict(s2)]}
    out, rep = g95.h33_enforce(rungs)
    assert len(out[250.0]) == 2
    assert rep["unresolved_min_legs"]


def test_shared_previous_trigger_thresholds():
    prev = [leg("P%d" % i) for i in range(10)]
    hi = prev[:8] + [leg("N1"), leg("N2")]
    assert g95.needs_diversify(hi, prev, 10.5, 10.0)["trigger"] is True
    assert g95.needs_diversify(hi, prev, 12.0, 10.0)["trigger"] is False   # payout differs > 10%
    assert g95.needs_diversify(prev[:7] + [leg("N1")], prev, 10.0, 10.0)["trigger"] is False


# ------------------------------------------------------------ RT-20261230-01

def test_relabel_rounds_down_to_clean_tag():
    lf = g95.label_fields(500, 1.44)
    assert lf["label_original"] == "500X" and lf["label_adjusted"] == "1X" and lf["relabeled"]
    assert g95.label_fields(50, 5.63)["label_adjusted"] == "5X"
    assert g95.label_fields(1000, 35.43)["label_adjusted"] == "25X"
    keep = g95.label_fields(50, 55.0)
    assert keep["label_adjusted"] == "50X" and not keep["relabeled"]


def test_unresolved_inversion_skips_higher_rung():
    lower = [{"ticket": "50X", "legs": [leg("A"), leg("B")], "allin": 12.0, "label_adjusted": "10X"}]
    cand = {"legs": [leg("C"), leg("D")], "allin": 9.0, "label_adjusted": "5X", "relabeled": True}
    assert g95.rung_skip_reason(cand, lower) == "unresolved_inversion"
    cand2 = dict(cand, allin=15.0, inversion_unresolved=True)
    assert g95.rung_skip_reason(cand2, lower) == "unresolved_inversion"
    ok = dict(cand, allin=15.0)
    assert g95.rung_skip_reason(ok, lower) is None


def test_duplicate_after_relabel_only_identical_combo():
    legs = [leg("A"), leg("B"), leg("C")]
    lower = [{"ticket": "50X", "legs": legs, "allin": 1.5, "label_adjusted": "1X"}]
    same = {"legs": list(legs), "allin": 1.5, "label_adjusted": "1X", "relabeled": True}
    assert g95.rung_skip_reason(same, lower) == "duplicate_after_relabel"
    distinct = {"legs": [leg("D"), leg("E")], "allin": 1.6, "label_adjusted": "1X", "relabeled": True}
    assert g95.rung_skip_reason(distinct, lower) is None
    not_relabeled = dict(same, relabeled=False)
    # identical combos are still caught by the existing exact duplicate guard
    assert g95.rung_skip_reason(not_relabeled, lower) is None


def test_place_combo_has_unresolved_inversion_skip():
    src = (ROOT / "scripts" / "place_combo.py").read_text()
    assert "skip_unresolved_inversion" in src
    assert src.index("skip_unresolved_inversion") < src.index("# live accept")
