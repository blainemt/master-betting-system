#!/usr/bin/env python3
"""Synthetic fixture tests; never writes to Data Guardian's raw directory."""
import csv, json, tempfile, unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate_paid_snapshots import SOURCES,validate_partition,sha256,compare_baseline
from normalize_paid_snapshots import normalize_file,asof_join,LEAGUES,companion_csv

class PaidSnapshotTests(unittest.TestCase):
    def test_all_sources_and_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            reports=[]
            for source in SOURCES:
                d=root/source/"2026-12-26"; d.mkdir(parents=True)
                f=d/"team.csv"
                f.write_text("team,rating,games\nNYK,4.5,28\n",encoding="utf-8")
                league=LEAGUES[source][0]
                m=dict(source=source,date="2026-12-26",captured_at_utc="2026-12-26T16:55:00Z",
                       captured_at_pt="2026-12-26T08:55:00-08:00",
                       files=[dict(path="team.csv",dataset="team",url="https://example.com/data",
                                   row_count=1,sha256=sha256(f),season="2026-27",filters={"league":league})])
                (d/"manifest.json").write_text(json.dumps(m))
                r=validate_partition(root,source,"2026-12-26")
                self.assertEqual(r["status"],"valid",r)
                reports.append(r)
                team="NY" if league=="NBA" else "NYK"
                cross=[dict(source=source,league=league,entity_type="team",vendor_entity_id="",
                            vendor_name=team,team=team,canonical_id="team1",valid_from="2026-01-01",valid_to="")]
                rows=normalize_file(source,"2026-12-26",r["files"][0],cross)
                self.assertTrue(rows)
                target=dict(target_date="2026-12-27",league=league,entity_type="team",canonical_id="team1",
                            start_utc="2026-12-28T00:00:00Z")
                self.assertEqual(len(asof_join(rows,[target])),len(rows))
                same=dict(target,target_date="2026-12-26",start_utc="2026-12-27T00:00:00Z")
                self.assertEqual(asof_join(rows,[same]),[])
                early=dict(target,decision_ts="2026-12-26T16:00:00Z")
                self.assertEqual(asof_join(rows,[early]),[])
                f.write_text("team,rating,games\nNYK,9.5,28\n",encoding="utf-8")
                bad=validate_partition(root,source,"2026-12-26")
                self.assertEqual(bad["status"],"invalid")
                self.assertTrue(compare_baseline({"partitions":[bad]},{"partitions":[r]}))

    def test_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(validate_partition(tmp,"kenpom","2026-12-26")["status"],"missing")

    def test_bball_index_companion(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            c=d/"lebron_2026-12-26.csv"; j=d/"lebron_raw.json"
            c.write_text("rank,team,player,player_url,season,LEBRON\n1,SAS,Victor Wembanyama,/nba/player/PXCM86?season=2026-27,2026-27,+8.58\n")
            j.write_text(json.dumps([[1,"SAS","Victor Wembanyama"]]))
            def entry(f):
                return dict(path=f.name,absolute_path=str(f),dataset=f.stem,filters={},season="2026-27",
                            captured_at_utc="2026-12-26T17:21:00Z",vendor_asof=None,sha256=sha256(f),model_version=None)
            ce,je=entry(c),entry(j)
            self.assertEqual(companion_csv("bball_index","2026-12-26",je,[ce,je]),c.name)
            rows=normalize_file("bball_index","2026-12-26",ce,[])
            self.assertEqual(rows[0]["vendor_entity_id"],"PXCM86")
            self.assertEqual(rows[0]["team"],"SA")
            self.assertEqual(rows[0]["dataset"],"lebron")
            j.write_text(json.dumps([[1,"DAL","Other Player"]]))
            with self.assertRaises(ValueError):
                companion_csv("bball_index","2026-12-26",je,[ce,je])

if __name__=="__main__":
    unittest.main()
