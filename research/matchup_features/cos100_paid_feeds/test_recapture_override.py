#!/usr/bin/env python3
"""Tests for the narrowly scoped Dec 30 Basketball Index recapture."""
import csv, json, shutil, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import validate_paid_snapshots as v
import build_crosswalks as b

DAY="2026-12-30"

class RecaptureOverrideTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.original=self.root/"bball_index"/DAY
        self.recapture=self.root/"bball_index"/(DAY+"_recapture")
        self.write(self.original,"bball_index",DAY,broken=True)
        self.write(self.recapture,"bball_index",DAY,recapture=True)
        self.aggregate=self.root/f"manifest_{DAY}.json"
        self.aggregate.write_text(json.dumps(dict(snapshot_date=DAY,sources={
            "bball_index":json.loads((self.original/"manifest.json").read_text())})))

    def write(self,d,source,day,broken=False,recapture=False):
        d.mkdir(parents=True,exist_ok=True)
        if source=="bball_index":
            f=d/f"lebron_{day}.csv"
            header=json.loads(v.SCHEMA_PATH.read_text())["bball_index"]["lebron"]
            if broken:
                f.write_text("RK,TEAM,PLAYER,LEBRON\n1,SAS,Victor Wembanyama,+8.64 100%\n")
            else:
                row={h:"" for h in header}
                row.update(team="SAS",player="Victor Wembanyama",LEBRON="+8.64")
                row["player_url"]="https://www.bball-index.com/nba/player/PXCM86"
                with open(f,"w",newline="") as out:
                    w=csv.DictWriter(out,fieldnames=header); w.writeheader(); w.writerow(row)
        else:
            f=d/"generic.txt"
            f.write_text("fixture\n")
        dt=datetime.fromisoformat(day+"T15:21:35+00:00")
        m=dict(source=source,snapshot_date=day,captured_at_utc=dt.isoformat(),
               captured_at_pt=dt.astimezone(v.PT).isoformat(),total_data_rows=1,file_count=1,
               files=[dict(file=f.name,source_url="https://example.com/data",bytes=f.stat().st_size,
                           data_rows=1,sha256=v.sha256(f))])
        if recapture:
            m.update(recapture_of=f"{source}/{day}",captured_at_et=dt.astimezone(v.ET).isoformat())
        (d/"manifest.json").write_text(json.dumps(m))

    def edit(self,**changes):
        p=self.recapture/"manifest.json"
        m=json.loads(p.read_text()); m.update(changes); p.write_text(json.dumps(m))

    def check(self):
        return v.validate_partition(self.root,"bball_index",DAY)

    def test_selects_recapture_and_preserves_raw_files(self):
        before={str(p):p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        r=self.check()
        self.assertEqual(r["status"],"valid",r)
        self.assertEqual(r["path"],str(self.recapture))
        self.assertEqual(r["overrides_path"],str(self.original))
        self.assertEqual(Path(r["files"][0]["path"]).name,f"lebron_{DAY}.csv")
        self.assertEqual(Path(r["files"][0]["absolute_path"]).parent,self.recapture.resolve())
        self.assertEqual(r["files"][0]["captured_at_utc"],"2026-12-30T15:21:35+00:00")
        self.assertEqual(before,{str(p):p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_other_sources_and_dates_use_default_directories(self):
        for source,day in [("pff",DAY),("kenpom",DAY),("bball_index","2026-12-29"),("bball_index","2026-12-31")]:
            with self.subTest(source=source,day=day):
                d=self.root/source/day
                self.write(d,source,day)
                if day==DAY:
                    a=json.loads(self.aggregate.read_text())
                    a["sources"][source]=json.loads((d/"manifest.json").read_text())
                    self.aggregate.write_text(json.dumps(a))
                self.write(self.root/source/(day+"_recapture"),source,day,recapture=True)
                r=v.validate_partition(self.root,source,day)
                self.assertEqual(r["status"],"valid",r)
                self.assertEqual(r["path"],str(d))
                self.assertNotIn("overrides_path",r)

    def test_missing_recapture_does_not_fall_back(self):
        self.write(self.original,"bball_index",DAY)
        shutil.rmtree(self.recapture)
        r=self.check()
        self.assertEqual(r["status"],"missing")
        self.assertEqual(r["path"],str(self.recapture))

    def test_rejects_capture_on_different_et_date(self):
        # Dec 30 22:00 PT is already Dec 31 in Eastern Time.
        dt=datetime.fromisoformat("2026-12-31T06:00:00+00:00")
        self.edit(captured_at_utc=dt.isoformat(),captured_at_pt=dt.astimezone(v.PT).isoformat(),
                  captured_at_et=dt.astimezone(v.ET).isoformat())
        r=self.check()
        self.assertEqual(r["status"],"invalid")
        self.assertTrue(any("ET date partition" in e for e in r["errors"]))

    def test_rejects_wrong_file_level_capture_date(self):
        m=json.loads((self.recapture/"manifest.json").read_text())
        dt=datetime.fromisoformat("2026-12-29T15:21:35+00:00")
        m["files"][0].update(captured_at_utc=dt.isoformat(),captured_at_pt=dt.astimezone(v.PT).isoformat())
        self.edit(files=m["files"])
        r=self.check()
        self.assertEqual(r["status"],"invalid")
        self.assertIn("entry 0: capture time does not fall on the ET date partition",r["errors"])

    def test_rejects_inconsistent_et_timestamp_and_provenance(self):
        original=(self.recapture/"manifest.json").read_text()
        for changes in [
            dict(captured_at_et="2026-12-30T10:22:35-05:00"),
            dict(captured_at_et="2026-12-30T07:21:35-08:00"),
            dict(captured_at_et=None),
            dict(recapture_of="bball_index/2026-12-29"),
            dict(snapshot_date="2026-12-29"),
        ]:
            with self.subTest(changes=changes):
                (self.recapture/"manifest.json").write_text(original)
                self.edit(**changes)
                self.assertEqual(self.check()["status"],"invalid")

    def test_rejects_tampering_and_aggregate_mismatch(self):
        f=self.recapture/f"lebron_{DAY}.csv"
        f.write_text(f.read_text().replace("+8.64","+7.64"))
        r=self.check()
        self.assertEqual(r["status"],"invalid")
        self.assertTrue(any("SHA256 mismatch" in e for e in r["errors"]))
        a=json.loads(self.aggregate.read_text())
        a["sources"]["bball_index"]["file_count"]=99
        self.aggregate.write_text(json.dumps(a))
        self.assertIn("aggregate and per-source manifests differ",self.check()["errors"])

    def test_rejects_symlink_recapture(self):
        moved=self.root/"moved"
        self.recapture.rename(moved)
        self.recapture.symlink_to(moved,target_is_directory=True)
        r=self.check()
        self.assertEqual(r["status"],"invalid")
        self.assertIn("recapture directory must not be a symlink",r["errors"])

    def test_builder_uses_recapture(self):
        # Stop at reference loading, after validation, without reading real data or writing output.
        class Validated(Exception): pass
        with patch.object(b,"SOURCES",("bball_index",)), patch.object(b,"load_nba",side_effect=Validated):
            with self.assertRaises(Validated):
                b.build(DAY,self.root,dry_run=True)
            shutil.rmtree(self.recapture)
            with self.assertRaisesRegex(ValueError,"snapshot validation failed"):
                b.build(DAY,self.root,dry_run=True)

if __name__=="__main__":
    unittest.main()
