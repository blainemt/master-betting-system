import datetime as dt, hashlib, importlib.util, os, sys
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
def load(name,rel):
 s=importlib.util.spec_from_file_location(name,ROOT/rel)
 m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
w=load("gb203_weekly","scripts/weekly_full_backup.py")
d=load("gb203_daily","research/ops/daily_brief.py")

def make(tmp):
 tag="master-betting-2026-12-29-full"
 base=tag+".tar.zst"
 parts=[b"abc",b"def"]
 h=lambda b:hashlib.sha256(b).hexdigest()
 for i,b in enumerate(parts):(tmp/f"{base}.part-{i:02d}").write_bytes(b)
 (tmp/(base+".sha256")).write_text(h(b"".join(parts))+"  "+base+"\n")
 (tmp/(base+".parts.sha256")).write_text("".join(h(b)+f"  {base}.part-{i:02d}\n" for i,b in enumerate(parts)))
 (tmp/(tag+".BACKUP_MANIFEST.txt")).write_text("mode: full\nin_tar_dbs:\n  ./data/master.db\nsidecars:\n  ./data/snapshots.db  x\n")
 return tag,base

def test_weekly_verification(tmp_path):
 tag,base=make(tmp_path)
 r=w.verify(tmp_path,tag)
 assert r["status"]=="verified_pending_drive_upload"
 (tmp_path/(base+".part-01")).write_bytes(b"bad")
 with pytest.raises(RuntimeError,match="checksum mismatch"):w.verify(tmp_path,tag)

def test_skipped_database_is_not_complete(tmp_path):
 tag,_=make(tmp_path)
 (tmp_path/(tag+".BACKUP_MANIFEST.txt")).write_text("mode: full\nin_tar_dbs:\n  ./data/master.db\nsidecars:\n  (none)\nskipped_dbs:\n  ./data/snapshots.db\n")
 with pytest.raises(RuntimeError,match="mandatory database"):w.verify(tmp_path,tag)

def test_daily_brief_filters_internal_ops(tmp_path):
 rep=tmp_path/"research/claude_architect/reports";rep.mkdir(parents=True)
 p=rep/"a.md";p.write_text("# Research A\n\n## Summary\nThe NBA model improved main-line accuracy.\nDisk is 90% full.\n")
 now=dt.datetime(2026,12,30,7,40,tzinfo=d.PT)
 t=dt.datetime(2026,12,29,12,tzinfo=d.PT).timestamp();os.utime(p,(t,t))
 (tmp_path/"BLAINE_STANDING_ORDERS.md").write_text("## >>> CURRENT ACTIVE RULES — READ FIRST\n- Use dollars.\n# old\n- old rule\n")
 out=tmp_path/"out"
 text=d.generate(tmp_path,now=now,out=out)
 assert "NBA model improved" in text and "Disk" not in text and "$2.50" in text
 assert "old rule" not in (out/"jetpost/current_rules.md").read_text()
 d.generate(tmp_path,now=now,out=out,refresh=True)
 assert (out/"briefs/latest.md").read_text()==text
