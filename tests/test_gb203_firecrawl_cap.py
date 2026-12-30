import ast, importlib.util, io, json, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def fc(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("gb203_fc", ROOT/"research/firecrawl_sources/fc_common.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.CREDIT_DB = str(tmp_path/"credits.db")
    m.BAL_CACHE = str(tmp_path/"balance.json")
    monkeypatch.setattr(m, "day_pt", lambda *a: "2026-12-29")
    monkeypatch.setattr(m, "floor_ok", lambda est=0: True)
    monkeypatch.setattr(m, "budget", lambda: 5000.0)
    monkeypatch.setattr(m, "_key", lambda: "test-key")
    return m

def add(fc, credits, day="2026-12-10"):
    with fc.cdb() as c:
        c.execute("insert into credit_log values(?,?,?,?,?,?,?,?)", ("t", day, "x", "/scrape", credits, credits, 1, ""))

class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): self.close()

def test_cycle_boundaries(fc):
    assert fc.cycle_start("2026-12-08") == "2026-11-09"
    assert fc.cycle_start("2026-12-09") == "2026-12-09"
    assert fc.cycle_start("2027-01-01") == "2026-12-09"
    add(fc, 1000, "2026-12-08")
    add(fc, 10, "2026-12-09")
    assert fc.spent_cycle() == 10

def test_shared_post_records_actual_and_blocks(fc, monkeypatch):
    calls = []
    def fake(req, timeout=0):
        calls.append(req)
        return Resp(json.dumps({"success": True, "creditsUsed": 2}).encode())
    monkeypatch.setattr(fc.urllib.request, "urlopen", fake)
    assert fc._post("/scrape", {"url": "https://example.com"}, "test", 3)["success"]
    assert fc.spent_cycle() == 2
    add(fc, 44997)
    with pytest.raises(fc.BudgetExceeded):
        fc._post("/scrape", {"url": "https://example.com"}, "test", 2)
    assert len(calls) == 1

def test_direct_guard_and_failed_request(fc):
    add(fc, 44998)
    fc.guarded_direct("t", 1, lambda: {"success": True, "data": {"metadata": {"creditsUsed": 1}}})
    def fail(): raise RuntimeError("network")
    with pytest.raises(RuntimeError):
        fc.guarded_direct("t", 1, fail)
    assert fc.spent_cycle() == 45000
    called = []
    with pytest.raises(fc.BudgetExceeded):
        fc.guarded_direct("t", 1, lambda: called.append(1))
    assert not called

CALLERS = [
 "research/discovery/podcast_alpha/bulk_transcript_miner.py",
 "research/discovery/podcast_alpha/harvest_podcasts.py",
 "research/line_movement/shadow_logger/shadow_logger.py",
 "research/discovery/scribd_docs/harvest_scribd.py",
 "research/scout/ncaab_injury_scrape.py",
]

@pytest.mark.parametrize("rel", CALLERS)
def test_direct_callers_resolve_shared_guard(fc, rel, monkeypatch):
    import os
    p = ROOT/rel
    tree = ast.parse(p.read_text())
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "_fcs" for t in node.targets):
            loc = eval(compile(ast.Expression(node.value.args[1]), str(p), "eval"), {"os": os, "__file__": str(p)})
            found.append(os.path.normpath(loc))
    assert found == [str(ROOT/"research/firecrawl_sources/fc_common.py")]
    monkeypatch.delitem(sys.modules, "_master_betting_fc_common", raising=False)
    shared = fc.direct_guard(str(p))
    try:
        assert Path(shared.__file__).resolve() == ROOT/"research/firecrawl_sources/fc_common.py"
    finally:
        sys.modules.pop("_master_betting_fc_common", None)
    assert "guarded_direct" in p.read_text()
