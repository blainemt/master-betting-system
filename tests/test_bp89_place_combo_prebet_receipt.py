"""BP-89: automatic pre-bet audit and immutable receipt before any Kalshi API call."""
import json
import os
import stat
from pathlib import Path

import pytest

import test_place_combo as tp
from test_place_combo import _cos101_isolate_legacy_lower_oos  # noqa: F401
from research.live_snipe import preplacement_gate as gate
from research.preflight import prebet_audit as pa
from scripts import place_combo as pc


def legs(protected=True, **extra):
    out = []
    for i in (1, 2):
        item = tp._leg(i, p=0.95, ask=0.80, team="BOS", tip=tp.TIP, **extra)
        if protected:
            item["prot_available"] = True
        out.append(item)
    return out


def run(tmp_path, *, ticket_legs=None, client=None, explicit=True, **kw):
    ticket_legs = legs() if ticket_legs is None else ticket_legs
    client = tp.MockClient(responses=[
        (200, {"market_ticker": "KXMVE-TEST"}),
        (201, {"id": "rfq-live"}),
        (200, {"ok": True}),
    ]) if client is None else client
    args = dict(
        ticket_id="BP89", placer="tests/test_bp89_place_combo_prebet_receipt.py",
        posted_mult=1.0 / 0.64,
        quote=tp._quote("rfq-live", 0.64, 8.0, qid="q-live"),
        now=tp.FRESH, alt_ladder_params=tp.W1_PARAMS,
        client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "refusals.jsonl",
        forecast_out={}, fresh_out=[], forecast_fetched_at=tp.FC_AT,
        combo_row=tp._full_receipt_row(pc.apply_protected_picks_default(ticket_legs)[0], ticket_id="BP89", mve="KXMVE-TEST"),
        cash_before=10.0, combos_path=tmp_path / "combos.jsonl",
    )
    if explicit:
        args["prebet_receipt_dir"] = tmp_path / "prebet"
    args.update(kw)
    return pc.place_combo(ticket_legs, **args), client


def test_reexports_gate_hooks():
    assert pc.audit_ticket_prebet is gate.audit_ticket_prebet
    assert pc.write_prebet_receipt is gate.write_prebet_receipt


def test_audit_and_immutable_receipt_precede_every_api_call(tmp_path, monkeypatch):
    events = []
    real_audit = pc.audit_ticket_prebet
    real_write = pc.write_prebet_receipt
    receipt_dir = tmp_path / "prebet"

    def audit(*args, **kwargs):
        events.append("audit")
        return real_audit(*args, **kwargs)

    def write(*args, **kwargs):
        events.append("write")
        return real_write(*args, **kwargs)

    monkeypatch.setattr(pc, "audit_ticket_prebet", audit)
    monkeypatch.setattr(pc, "write_prebet_receipt", write)

    class CheckingClient(tp.MockClient):
        def req(self, method, path, body=None):
            assert events == ["audit", "write"]
            files = list(receipt_dir.glob("*/*.json"))
            assert len(files) == 1
            rec = json.loads(files[0].read_text())
            assert rec["ticket_id"] == "BP89"
            assert not (files[0].stat().st_mode & 0o222)
            return super().req(method, path, body)

    client = CheckingClient(responses=[
        (200, {"market_ticker": "KXMVE-TEST"}),
        (201, {"id": "rfq-live"}),
        (200, {"ok": True}),
    ])
    res, _ = run(tmp_path, client=client)
    assert res.decision == "accepted", (res.reasons, res.notes)
    assert client.write_methods() == ["POST", "POST", "PUT"]

    path = Path(res.prebet_receipt_path)
    assert path.is_file() and path.is_relative_to(receipt_dir)
    rec = json.loads(path.read_text())
    assert rec["schema"] == pa.RECEIPT_SCHEMA
    assert rec["immutable"] is True
    assert rec["ticket_id"] == "BP89"
    assert [l["ticker"] for l in rec["ticket_snapshot"]["legs"]] == [
        l["ticker"].replace("KXNBAPTS-", "KXNBAPTSPROT-", 1) for l in legs()]
    assert pc.verify_prebet_receipt(path)["ok"]
    assert res.prebet_audit["verdict"] == rec["verdict"]
    assert res.prebet_audit["verdict"] in ("PASS", "FLAG", "UNVERIFIED")
    assert res.prebet_audit["allowed"] is True
    assert res.to_dict()["prebet_receipt_path"] == str(path)
    assert res.to_dict()["prebet_audit"] == res.prebet_audit

    row = json.loads((tmp_path / "combos.jsonl").read_text().splitlines()[-1])
    assert row["prebet_receipt_path"] == str(path)
    assert row["prebet_audit"] == res.prebet_audit


@pytest.mark.parametrize("kind", ["unprotected", "injury"])
def test_blocking_audit_records_receipt_and_prevents_orders(tmp_path, kind):
    # Disable the optional earlier gate to ensure the audit itself fails closed.
    if kind == "unprotected":
        ticket_legs = legs(protected=False)
        kw = {}
        check = "prot_mandatory_yes_player_prop"
    else:
        ticket_legs = legs(player="Test Player")
        kw = {"prebet_audit_kwargs": {"injury_index": {"nba": {
            "reported_at": tp.FRESH.isoformat(), "source": "test",
            "players": {"test player": "out"}}}}}
        check = "player_availability"
    res, client = run(tmp_path, ticket_legs=ticket_legs, preplacement_gate=False, **kw)
    assert res.allowed is False and res.placed is False
    assert res.decision == "refuse"
    assert client.calls == []
    assert any(r.startswith("prebet_audit:" + check) for r in res.reasons), (res.reasons, res.notes)
    rec = json.loads(Path(res.prebet_receipt_path).read_text())
    assert rec["verdict"] == "BLOCK"
    assert res.prebet_audit["verdict"] == "BLOCK"
    assert res.prebet_audit["allowed"] is False
    assert not (tmp_path / "combos.jsonl").exists()


def test_audit_exception_fails_closed_and_is_recorded(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("audit unavailable")
    monkeypatch.setattr(pc, "audit_ticket_prebet", boom)
    res, client = run(tmp_path)
    assert not res.placed and not res.allowed
    assert client.calls == []
    assert any(r.startswith("prebet_audit:error:") for r in res.reasons)
    rec = json.loads(Path(res.prebet_receipt_path).read_text())
    assert rec["verdict"] == "BLOCK"
    assert "audit unavailable" in rec["blocks"][0]["detail"]


@pytest.mark.parametrize("mode", ["raise", "error"])
def test_receipt_write_failure_prevents_orders(tmp_path, monkeypatch, mode):
    def fail(*args, **kwargs):
        if mode == "raise":
            raise OSError("disk full")
        return {"written": False, "error": "existing snapshot hash mismatch"}
    monkeypatch.setattr(pc, "write_prebet_receipt", fail)
    res, client = run(tmp_path)
    assert not res.placed and not res.allowed
    assert client.calls == []
    assert any(r.startswith("prebet_audit:receipt_error:") for r in res.reasons)


def test_second_write_preserves_immutable_receipt(tmp_path):
    res, _ = run(tmp_path)
    assert res.placed, (res.reasons, res.notes)
    path = Path(res.prebet_receipt_path)
    original = path.read_bytes()
    inode = path.stat().st_ino
    rec = json.loads(original)

    again = pc.write_prebet_receipt(rec, tmp_path / "prebet")
    assert again["written"] is False and again["already_existed"] is True
    assert Path(again["path"]) == path
    assert path.read_bytes() == original
    assert path.stat().st_ino == inode
    assert not (path.stat().st_mode & 0o222)

    changed = dict(rec, ticket_id="BP89_CHANGED")
    other = pc.write_prebet_receipt(changed, tmp_path / "prebet")
    assert other["written"] is True and Path(other["path"]) != path
    assert path.read_bytes() == original

    # A tampered existing snapshot is never overwritten, and placement stops.
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    tampered = dict(rec, verdict="TAMPERED")
    path.write_text(json.dumps(tampered))
    tampered_bytes = path.read_bytes()
    conflict = pc.write_prebet_receipt(rec, tmp_path / "prebet")
    assert conflict["written"] is False and "error" in conflict
    assert path.read_bytes() == tampered_bytes


def test_tampered_receipt_blocks_repeated_placement(tmp_path):
    first, _ = run(tmp_path, live=False, dry_run=True, our_rfq_id="rfq-live")
    assert first.allowed, (first.reasons, first.notes)
    path = Path(first.prebet_receipt_path)
    rec = json.loads(path.read_text())
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    rec["verdict"] = "TAMPERED"
    path.write_text(json.dumps(rec))
    before = path.read_bytes()
    second, client = run(tmp_path, live=False, dry_run=True, our_rfq_id="rfq-live")
    assert not second.allowed
    assert client.calls == []
    assert any("receipt_error" in r for r in second.reasons)
    assert path.read_bytes() == before


def test_pytest_without_explicit_dir_writes_only_to_temp(tmp_path):
    default = pc.REPO_ROOT / "research" / "preflight" / "receipts"

    def listing():
        if not default.exists():
            return None
        return sorted((str(p.relative_to(default)), p.stat().st_size, p.stat().st_mtime_ns)
                      for p in default.rglob("*"))

    before = listing()
    res, _ = run(tmp_path, explicit=False)
    assert res.placed, (res.reasons, res.notes)
    path = Path(res.prebet_receipt_path).resolve()
    assert path.is_file()
    assert not path.is_relative_to(pc.REPO_ROOT.resolve())
    assert listing() == before


@pytest.mark.parametrize("verdict", ["PASS", "FLAG", "UNVERIFIED"])
def test_nonblocking_verdicts_allow_placement(tmp_path, monkeypatch, verdict):
    real = pc.audit_ticket_prebet

    def audit(*args, **kwargs):
        rec = real(*args, **kwargs)
        rec["verdict"] = verdict
        return rec

    monkeypatch.setattr(pc, "audit_ticket_prebet", audit)
    res, _ = run(tmp_path)
    assert res.placed, (res.reasons, res.notes)
    assert res.prebet_audit["verdict"] == verdict
