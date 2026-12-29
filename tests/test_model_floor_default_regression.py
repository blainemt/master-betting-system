"""Regression test: a DRY pp4 receipt must not get a model construction floor the env never set.

Finding: research/blindspots/2026-12-09_model-floor-default-085-mislabels-fallback-tickets.md
(Blindspots pass 90). Commit 612a54d46 (Dec 9 2026, 12:06 AM PT) made
research/live_snipe/dec08_hp/leg_log_fields.py ticket_model_floor() return 0.85 when MODEL_FLOOR is unset, so pp3/pp4
receipts labelled fallback tickets (legs the model never priced) as construction_floor_0.85 for the exp157 floor-tier
scorer. bdccf4659 (12:24 AM PT) reverted the default to None (ask_floor logged separately).

What this checks, with the REAL leg_fields() / ticket_model_floor() from leg_log_fields.py and the REAL exp157 v2
scorer (research/strategy_lab/exp157_floor_tier_score_v2.py):
  * MODEL_FLOOR unset  -> ticket lands in construction_floor_MISSING, not construction_floor_0.85.
  * MODEL_FLOOR=0.85   -> positive control: ticket lands in construction_floor_0.85.

Safety: pp4.py is never imported (it reads sys.argv, imports the Kalshi client kq from /tmp and calls ESPN at module
level). Its receipt dict (pp4.py line ~187) is rebuilt here from fw_pool.json with the same leg-field helpers.
No network, no placement, no DB, no repo writes: the scorer's input paths are pointed at pytest tmp_path and run()
is called (main(), which writes the scorer's result files, is never called).
"""
import importlib.util
import json
import socket
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
HP = ROOT / "research" / "live_snipe" / "dec08_hp"
LEG_LOG_FIELDS = HP / "leg_log_fields.py"
SLATE_OF = HP / "slate_of.py"
FW_POOL = HP / "fw_pool.json"
EXP157_V2 = ROOT / "research" / "strategy_lab" / "exp157_floor_tier_score_v2.py"
FINDING = "research/blindspots/2026-12-09_model-floor-default-085-mislabels-fallback-tickets.md"
MISSING = "construction_floor_MISSING"
TIER_085 = "construction_floor_0.85"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def _blocked(*a, **k):
        raise RuntimeError("network disabled in test_model_floor_default_regression")
    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.setattr(socket.socket, "connect", _blocked)


def _pick_fw1_like(pool):
    """FW1-shaped selection: 39 market_fallback + 3 model legs (the ticket type the finding is about)."""
    def pick(pred, n):
        out, seen = [], set()
        for l in pool:
            if pred(l) and l["t"] not in seen:
                seen.add(l["t"])
                out.append(dict(l))
        return out[:n]
    fb = pick(lambda l: l.get("src") == "market_fallback", 39)
    model = pick(lambda l: str(l.get("src") or "").startswith("model"), 3)
    assert len(fb) == 39 and len(model) == 3, "fw_pool.json no longer has the expected FW1-like mix"
    return fb + model


def _pp4_style_dry_receipt(llf, slate_of, sel, tag):
    """Mirror of the pp4.py receipt dict (leg dict + **leg_fields(c), ticket model_floor=ticket_model_floor()),
    as a DRY / paper receipt: no order_id from Kalshi, paper=True."""
    legs = [dict(sport=c["lg"], ticker=c["t"], ev=c["ev"], game=c["game"], side=c["side"], ask=c["ask"],
                 p=c["pre"], p_source=c["src"], leg=c["sub"], market=c["ser"], **llf.leg_fields(c)) for c in sel]
    return dict(
        tag=tag, ts_pt="2026-12-09T05:00:00-08:00", source=llf.script_name("pp4.py"), dry=True, paper=True,
        order_id="DRY-" + tag, ticker="KXMVEDRY-" + tag, mve="KXMVEDRY-" + tag,
        target_multiple=500, slate_date=slate_of.receipt_slate([c["t"] for c in sel], "2026-12-08"),
        market_fallback=any(c["src"] == "market_fallback" for c in sel),
        legs=legs, pool_file=str(FW_POOL), model_floor=llf.ticket_model_floor(),
    )


def _score_isolated(exp, receipt_path, tmp_path):
    """Run exp157 v2 run() with every input path isolated to tmp_path plus our one DRY receipt."""
    empty = tmp_path / "empty_inputs"
    exp.JSONL = empty / "real_kalshi_combos.jsonl"
    exp.META_JSONL = empty / "ticket_meta.jsonl"
    exp.SNIPE = empty / "live_snipe"
    exp.REAL_BETS = empty / "real_bets"
    exp.EXTRA_RECEIPTS[:] = [receipt_path]
    out, cov, window_tix = exp.run()
    recs, _ = exp.load_receipts()
    tickets = [exp.ticket_status(r) for r in exp.join_rows([], recs)]
    return out, cov, tickets


def _buckets(exp, tickets):
    import numpy as np
    tables = exp.group_and_score(tickets, np.random.default_rng(exp.SEED))
    return {k: tables[k]["n_in_group"] for k in tables if k.startswith("construction_floor_")}


def _build_and_score(monkeypatch, tmp_path, model_floor_env):
    monkeypatch.delenv("MODEL_FLOOR", raising=False)
    monkeypatch.delenv("ASK_FLOOR", raising=False)
    monkeypatch.delenv("SLATE_DATE", raising=False)
    if model_floor_env is not None:
        monkeypatch.setenv("MODEL_FLOOR", model_floor_env)
    llf = _load("cm_leg_log_fields", LEG_LOG_FIELDS)
    slate_of = _load("cm_slate_of", SLATE_OF)
    exp = _load("cm_exp157_v2", EXP157_V2)
    pool = json.loads(FW_POOL.read_text())["legs"]
    sel = _pick_fw1_like(pool)
    tag = "DRYREG_unset" if model_floor_env is None else "DRYREG_env" + model_floor_env.replace(".", "")
    rec = _pp4_style_dry_receipt(llf, slate_of, sel, tag)
    path = tmp_path / f"dry_receipt_{tag}.json"
    path.write_text(json.dumps(rec, default=str))
    out, cov, tickets = _score_isolated(exp, path, tmp_path)
    assert len(tickets) == 1, f"expected exactly the one DRY receipt, got {len(tickets)}"
    return rec, out, cov, tickets, _buckets(exp, tickets)


# State of HEAD at write time (Dec 9 2026 ~5 AM PT): ticket_model_floor() returns None when MODEL_FLOOR is unset
# (reverted in bdccf4659), so the regression case is a plain test and passes. If a later commit restores the 0.85
# default, add to the regression case only:
#   pytest.mark.xfail(strict=True, reason="leg_log_fields.ticket_model_floor() defaults to 0.85 with MODEL_FLOOR unset
#   (research/blindspots/2026-12-09_model-floor-default-085-mislabels-fallback-tickets.md)")
# so it flips to a failure (XPASS strict) once the default is reverted again.
#
# Caveat: exp157 v2 marks this FW1-like receipt unscoreable (missing_cal_or_ask: market_fallback legs carry no cal), and
# run() builds its published ticket_tables from scoreable tickets only, so those tables show 0 for it. The assertions
# below use the scorer's own ticket_status() (construction floor read) + group_and_score() (bucket assignment) on the
# ticket, and run()'s coverage counters, which count unscoreable tickets too. exp157 v2.3 treats raw/none cal_source
# legs as scoreable; it is not used here because its v2.2 provenance rule (tier only if >= 80% of legs are model-priced)
# would send the positive control (env 0.85 on a fallback-heavy ticket) to MISSING as well.


def test_model_floor_unset_lands_in_missing(monkeypatch, tmp_path):
    rec, out, cov, tickets, buckets = _build_and_score(monkeypatch, tmp_path, None)
    assert rec["model_floor"] is None, f"receipt model_floor={rec['model_floor']!r} with MODEL_FLOOR unset"
    assert all(l.get("model_floor") is None for l in rec["legs"])
    t = tickets[0]
    assert t["model_floor"] is None
    assert buckets[MISSING] == 1, buckets
    assert buckets[TIER_085] == 0, buckets
    # scorer coverage (counts unscoreable tickets too) agrees: floor missing, none with a construction floor
    assert cov["n_missing_construction_floor"] == 1 and cov["n_with_construction_floor"] == 0, cov


def test_model_floor_env_085_positive_control(monkeypatch, tmp_path):
    rec, out, cov, tickets, buckets = _build_and_score(monkeypatch, tmp_path, "0.85")
    assert rec["model_floor"] == 0.85
    t = tickets[0]
    assert t["model_floor"] == 0.85
    assert buckets[TIER_085] == 1, buckets
    assert buckets[MISSING] == 0, buckets
