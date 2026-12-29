"""CoS-070 regression: closed_loop_harness Stage 3 must ignore RETRACTED / SMOKE-ONLY findings and
retire ledger entries that are no longer verified findings (downgraded / removed / retracted / smoke-only).

All tests use tmp_path; the live MASTER_FINDINGS.md / state.json are only read, never written.
"""
import copy
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import closed_loop_harness as h  # noqa: E402

LIVE_FINDINGS = os.path.join(ROOT, "research", "freebuff_runs", "MASTER_FINDINGS.md")
LIVE_STATE = os.path.join(ROOT, "research", "closed_loop", "state.json")


@pytest.fixture
def harness(tmp_path, monkeypatch):
    findings = tmp_path / "MASTER_FINDINGS.md"
    (tmp_path / "scripts").mkdir()
    (tmp_path / "research" / "model_researcher").mkdir(parents=True)
    monkeypatch.setattr(h, "FINDINGS", str(findings))
    monkeypatch.setattr(h, "ROOT", str(tmp_path))  # audit_overrides() walks ROOT/research/model_researcher

    def write(text):
        findings.write_text(text)

    return write


def section(sid, verdict="**EDGE** (EDGE=True, DEPLOYABLE_FIX=False)", header_suffix=""):
    return "## %s verified summary (2026-12-23)%s\n1. **Verdict:** %s\n2. Details.\n\n" % (sid, header_suffix, verdict)


# ---------------------------------------------------------------- parse_findings
@pytest.mark.parametrize("stamp", [
    "**[RETRACTED by SLQ-040 on 2026-12-24: sign-inversion bug.]**",
    "[RETRACTED]",
    "**RETRACTED**",
    "(retracted)",
    "`Retracted`",
])
def test_retracted_header_stamp_excluded(harness, stamp):
    harness(section("FBQ-900")
            + "FBQ-402 (2026-12-23): VERDICT EDGE (EDGE=True, DEPLOYABLE_FIX=False). %s\n\n" % stamp)
    found = h.parse_findings()
    assert "FBQ-900" in found and found["FBQ-900"]["edge"] is True
    assert "FBQ-402" not in found


@pytest.mark.parametrize("stamp", ["SMOKE-ONLY", "SMOKE ONLY", "SMOKE_ONLY", "smoke-only", "**Smoke Only**"])
def test_smoke_only_header_stamp_excluded(harness, stamp):
    harness(section("FBQ-351", header_suffix=" — INCOMPLETE / %s" % stamp)
            + section("FBQ-352", verdict="**DEPLOYABLE FIX** (EDGE=True, DEPLOYABLE_FIX=True)"))
    found = h.parse_findings()
    assert "FBQ-351" not in found
    assert found["FBQ-352"]["deployable_fix"] is True


def test_stamp_on_own_verdict_line_excluded(harness):
    harness("## FBQ-351 audit summary (2026-12-23)\n"
            "1. **Verdict:** **INCOMPLETE / SMOKE-ONLY** (smoke=True). Script prints `EDGE` (`EDGE=True`, "
            "`DEPLOYABLE_FIX=False`) — **not a certified new edge**.\n\n"
            "## FBQ-700 verified summary\n1. **Verdict:** **EDGE** (EDGE=True). Later **retracted** by audit.\n\n")
    found = h.parse_findings()
    assert "FBQ-351" not in found
    assert "FBQ-700" not in found


def test_other_study_retraction_mention_does_not_exclude(harness):
    # A valid study whose verdict line discusses another study's retraction / smoke run stays active.
    harness("## FBQ-460 verified summary (2026-12-24)\n"
            "1. **Verdict:** **EDGE** (EDGE=True, DEPLOYABLE_FIX=True) — confirms FBQ-402 was RETRACTED and "
            "FBQ-351 was SMOKE-ONLY; this study is independent.\n\n"
            "## FBQ-461 verified summary (2026-12-24)\n"
            "1. **Verdict:** **NO EDGE / FBQ-402 RETRACTED** — reproduced FBQ-402 panel.\n"
            "2. Nothing here.\n\n"
            "## FBQ-462 verified summary (2026-12-24)\n"
            "1. **Verdict:** **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True).\n"
            "3. Smoke stream ROI is reported for comparison only; smoke=True runs excluded.\n\n")
    found = h.parse_findings()
    assert "FBQ-460" in found and found["FBQ-460"]["edge"] is True
    assert "FBQ-461" not in found  # NO EDGE
    assert "FBQ-462" in found and found["FBQ-462"]["deployable_fix"] is True


def test_plain_valid_findings_unchanged(harness):
    harness(section("FBQ-100") + section("FBQ-101", verdict="**DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True)")
            + section("FBQ-102", verdict="**NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)"))
    found = h.parse_findings()
    assert list(found) == ["FBQ-100", "FBQ-101"]


# ---------------------------------------------------------------- stage3_ledger
def _entry(stage="UNWIRED", df=True, edge=True):
    return {"stage": stage, "history": [{"stage": stage, "at_pt": "x", "note": "first seen"}],
            "title": "t", "deployable_fix": df, "edge": edge, "zero_live_wiring_noted": False,
            "findings_lines": [1], "script_refs": []}


def test_downgraded_and_removed_entries_retired(harness):
    harness(section("FBQ-100")
            + section("FBQ-335", verdict="**NO EDGE — DOWNGRADED** (`EDGE=False`, `DEPLOYABLE_FIX=False`)"))
    state = {"ledger": {"FBQ-100": _entry(), "FBQ-335": _entry(), "FBQ-336": _entry(),
                        "FBQ-337": _entry(stage="SHADOW_PAPER")}}
    led = h.stage3_ledger(state)
    assert led["FBQ-100"]["stage"] == "UNWIRED" and led["FBQ-100"]["edge"] is True
    for sid in ("FBQ-335", "FBQ-336", "FBQ-337"):
        assert led[sid]["stage"] == "RETIRED", sid
        assert led[sid]["edge"] is False and led[sid]["deployable_fix"] is False
        assert led[sid]["history"][-1]["stage"] == "RETIRED"
        assert "MASTER_FINDINGS" in led[sid]["history"][-1]["note"]
    assert led["FBQ-337"]["stage_before_retire"] == "SHADOW_PAPER"


def test_retracted_and_smoke_entries_retired_from_state(harness):
    harness("FBQ-402 (2026-12-23): VERDICT EDGE (EDGE=True, DEPLOYABLE_FIX=False). **[RETRACTED by SLQ-040]**\n\n"
            + section("FBQ-351", header_suffix=" — INCOMPLETE / SMOKE-ONLY")
            + section("FBQ-100"))
    state = {"ledger": {"FBQ-402": _entry(df=False), "FBQ-351": _entry(df=False), "FBQ-100": _entry()}}
    led = h.stage3_ledger(state)
    assert led["FBQ-402"]["stage"] == "RETIRED" and led["FBQ-402"]["edge"] is False
    assert led["FBQ-351"]["stage"] == "RETIRED" and led["FBQ-351"]["edge"] is False
    assert led["FBQ-100"]["stage"] == "UNWIRED"


def test_retire_is_idempotent_and_keeps_audit_retirements(harness):
    harness(section("FBQ-100"))
    state = {"ledger": {"FBQ-335": _entry(),
                        "FBQ-399": dict(_entry(stage="RETIRED"), later_audit={"verdict": "KILL"})}}
    led = h.stage3_ledger(state)
    n = len(led["FBQ-335"]["history"])
    h.stage3_ledger(state)
    assert len(led["FBQ-335"]["history"]) == n  # no duplicate RETIRED events
    assert led["FBQ-399"]["stage"] == "RETIRED" and len(led["FBQ-399"]["history"]) == 1


def test_audit_retired_entry_still_in_findings_not_revived(harness):
    harness(section("FBQ-399"))
    state = {"ledger": {"FBQ-399": _entry(stage="RETIRED")}}
    led = h.stage3_ledger(state)
    assert led["FBQ-399"]["stage"] == "RETIRED"


def test_reappearing_finding_restored_to_prior_stage(harness):
    harness(section("FBQ-100"))
    state = {"ledger": {"FBQ-337": _entry(stage="SHADOW_PAPER")}}
    led = h.stage3_ledger(state)
    assert led["FBQ-337"]["stage"] == "RETIRED"
    harness(section("FBQ-100") + section("FBQ-337"))
    led = h.stage3_ledger(state)
    assert led["FBQ-337"]["stage"] == "SHADOW_PAPER"
    assert "retired_reason" not in led["FBQ-337"]


def test_live_deployed_absent_not_auto_retired(harness):
    harness(section("FBQ-100"))
    state = {"ledger": {"FBQ-800": _entry(stage="LIVE_DEPLOYED")}}
    led = h.stage3_ledger(state)
    assert led["FBQ-800"]["stage"] == "LIVE_DEPLOYED"


def test_explicit_set_stage_wins_over_reconcile(harness):
    harness(section("FBQ-100"))
    state = {"ledger": {}}
    led = h.stage3_ledger(state, ("FBQ-850", "SHADOW_PAPER"), "manual")
    assert led["FBQ-850"]["stage"] == "SHADOW_PAPER"


# ---------------------------------------------------------------- live data, read-only
@pytest.mark.skipif(not (os.path.exists(LIVE_FINDINGS) and os.path.exists(LIVE_STATE)), reason="live files absent")
def test_live_findings_readonly_fbq_cases():
    before_state = open(LIVE_STATE, "rb").read()
    found = h.parse_findings()
    assert "FBQ-402" not in found, "retracted FBQ-402 still parsed as a candidate"
    assert "FBQ-351" not in found, "smoke-only FBQ-351 still parsed as a candidate"
    state = json.loads(before_state)
    led = h.stage3_ledger(copy.deepcopy(state))
    for sid in ("FBQ-402", "FBQ-351", "FBQ-335", "FBQ-336"):
        if sid in led:
            assert not (led[sid]["stage"] == "UNWIRED"), sid
    # valid active findings are preserved (unless a later audit retired them)
    for sid in found:
        prev = state["ledger"].get(sid, {}).get("stage")
        assert led[sid]["stage"] != "RETIRED" or prev == "RETIRED" or "later_audit" in led[sid], sid
    assert open(LIVE_STATE, "rb").read() == before_state  # nothing written
