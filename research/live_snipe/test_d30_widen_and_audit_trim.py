import json
from research.live_snipe import fast_parlay_placer as fp


def setup_pool(tmp_path, monkeypatch):
    base = tmp_path / "data" / "prewarm_pool"
    base.mkdir(parents=True)
    monkeypatch.setattr(fp, "REPO_ROOT", tmp_path)
    (base / "placer_compat_pool.json").write_text(json.dumps(
        {"generated_pt": "2026-12-30T15:00:00-08:00", "legs": [{"ticker": "A", "side": "yes"}]}))
    for r in (100, 1000):
        (base / f"rung_{r}X.json").write_text(json.dumps(
            {"generated_pt": "2026-12-30T15:00:00-08:00", "legs": []}))
    return base


def test_matching_generated_rungs_use_full_pool_and_keep_tiers(tmp_path, monkeypatch):
    base = setup_pool(tmp_path, monkeypatch)
    got = fp.canonical_prewarm_pool([f"1000={base}/rung_1000X.json", f"100={base}/rung_100X.json"])
    assert got == (str(base / "placer_compat_pool.json"), "100,1000")


def test_custom_or_mismatched_rungs_are_unchanged(tmp_path, monkeypatch):
    base = setup_pool(tmp_path, monkeypatch)
    custom = tmp_path / "rung_100X.json"
    custom.write_text((base / "rung_100X.json").read_text())
    assert fp.canonical_prewarm_pool([f"100={custom}"]) is None
    (base / "rung_100X.json").write_text(json.dumps({"generated_pt": "older", "legs": []}))
    assert fp.canonical_prewarm_pool([f"100={base}/rung_100X.json"]) is None


def audit(tmp_path, blocks, ok=True):
    p = tmp_path / "receipt.json"
    p.write_text(json.dumps({"blocks": blocks}))
    return {"verdict": "BLOCK", "receipt_ok": ok, "receipt_path": str(p), "n_blocks": len(blocks)}


def test_only_identified_sharp_disagreement_is_removed(tmp_path):
    ticket = {"legs": [{"ticker": "A"}, {"ticker": "B"}, {"ticker": "C"}]}
    sharp = {"check": "sharp_disagreement_gt_7pp", "leg_index": 1, "ticker": "B"}
    assert fp.sharp_blocked_indices(ticket, audit(tmp_path, [sharp])) == {1}
    assert fp.sharp_blocked_indices(ticket, audit(tmp_path, [sharp, {"check": "audit_error"}])) == set()
    assert fp.sharp_blocked_indices(ticket, audit(tmp_path, [dict(sharp, ticker="C")])) == set()
    assert fp.sharp_blocked_indices(ticket, audit(tmp_path, [sharp], ok=False)) == set()
