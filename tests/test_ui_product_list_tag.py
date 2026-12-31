"""Regression: ledger rows with a list `tag` (shared-position close/correction rows) crashed
ui_product.placed_bets() -> HTTP 500 on :8787 home (Dec 31 2026, Issues ask-jkvqob)."""
import json, importlib


def test_placed_bets_accepts_list_tag(tmp_path, monkeypatch):
    import ui_product as u
    rows = [
        {"id": "a", "tag": "D30_MAX_100X", "stake": 1.0, "placed_at": "2026-12-30T15:30:00"},
        {"id": "b", "tag": ["D30_MAX_100X", "D30_MAX_500X", "D30_MAX_1000X"], "stake": 0.5,
         "placed_at": "2026-12-30T20:00:00", "kind": "cash_out"},
        {"id": "c", "legs_file": "x/kalshi_D29_AM_50X_legs.json", "stake": 2.0, "placed_at": "2026-12-29T09:00:00"},
    ]
    (tmp_path / "real_kalshi_combos.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    monkeypatch.setattr(u, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(u, "ROOT", tmp_path)
    out = u.placed_bets()
    names = {r["id"]: r["name"] for r in out}
    assert names["b"] == "D30_MAX_100X+D30_MAX_500X+D30_MAX_1000X"
    assert names["a"] == "D30_MAX_100X"
    assert names["c"] == "D29_AM_50X"
