#!/usr/bin/env python3
import json, math, sys, tempfile, unittest
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_crosswalks import parse_number,player_name,compact,pro_team
from validate_paid_snapshots import validate_partition,sha256,check_csv_schema
from as_of_join_helper import asof_join,slate_date_et

class CrosswalkTests(unittest.TestCase):
    def test_parsing(self):
        self.assertEqual(parse_number("53.9%"),53.9)
        self.assertEqual(parse_number("+11.3"),11.3)
        self.assertEqual(parse_number("-5.4%"),-5.4)
        for v in ("","…","...","-","NULL","NA"):
            self.assertTrue(math.isnan(parse_number(v)))
        with self.assertRaises(ValueError): parse_number("unexpected")
        self.assertEqual(player_name("Nikola Jokić"),"nikola jokic")
        self.assertEqual(player_name("Trey Murphy III"),"trey murphy")
        self.assertEqual(player_name("De'Aaron Fox Jr."),"deaaron fox")
        self.assertEqual(compact("Tristan da Silva"),compact("Tristan daSilva"))
        self.assertEqual(pro_team("NBA","New York"),"NY")
        self.assertEqual(pro_team("NHL","T.B"),"TBL")
        self.assertEqual(pro_team("NFL","BLT"),"BAL")

    def test_guardian_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); day="2026-12-27"
            d=root/"kenpom"/day; d.mkdir(parents=True)
            f=d/"defense27.csv"
            header="Season,TeamName,eFGPct,RankeFGPct,TOPct,RankTOPct,ORPct,RankORPct,FTRate,RankFTRate"
            f.write_text(header+"\n2027,Duke,50,1,10,1,30,1,20,1\n")
            m=dict(source="kenpom",snapshot_date=day,captured_at_utc=day+"T14:15:00+00:00",
                   captured_at_pt=day+"T06:15:00-08:00",file_count=1,total_data_rows=1,
                   files=[dict(file=f.name,bytes=f.stat().st_size,data_rows=1,sha256=sha256(f))])
            def save():
                (d/"manifest.json").write_text(json.dumps(m))
                (root/f"manifest_{day}.json").write_text(json.dumps(dict(snapshot_date=day,sources={"kenpom":m})))
            save()
            r=validate_partition(root,"kenpom",day)
            self.assertEqual(r["status"],"valid",r)
            self.assertEqual(r["files"][0]["row_count"],1)
            m["files"][0]["data_rows"]=2; m["total_data_rows"]=2; save()
            self.assertEqual(validate_partition(root,"kenpom",day)["status"],"invalid")
            m["files"][0]["data_rows"]=1; m["total_data_rows"]=1; save()
            (root/f"manifest_{day}.json").write_text(json.dumps(dict(snapshot_date=day,sources={})))
            self.assertEqual(validate_partition(root,"kenpom",day)["status"],"invalid")
            f.write_text("Season,TeamName\n2027,Duke\n")
            self.assertTrue(check_csv_schema("kenpom",f.name,f)[1])

    def test_strict_asof(self):
        def feat(day,value,cid="1"):
            nxt=(pd.Timestamp(day)+pd.Timedelta(days=1)).date().isoformat()
            return dict(as_of_date=day,captured_at_utc=day+"T17:25:38+00:00",source="kenpom",
                        dataset="summary",league="NCAAB",entity_type="team",canonical_id=cid,
                        mapping_status="mapped",qualifies_for_target_date_ge=nxt,v_value=value)
        f=pd.DataFrame([feat("2026-12-26",1.0),feat("2026-12-27",2.0),feat("2026-12-28",3.0,"2")])
        def target(event,start,cid="1",**kw):
            return dict(event_id=event,league="NCAAB",entity_type="team",canonical_id=cid,start_utc=start,**kw)
        t=pd.DataFrame([
            target("same","2026-12-27T00:00:00Z"),
            target("next","2026-12-28T00:00:00Z"),
            target("later","2026-12-28T00:00:00Z",slate_date="2026-12-27"),
            target("third","2026-12-29T00:00:00Z"),
            target("removed","2026-12-30T00:00:00Z"),
            target("unknown","2026-12-28T00:00:00Z",cid=None)])
        r=asof_join(f,t)
        self.assertEqual(r.paid_joined.tolist(),[False,True,True,True,False,False])
        self.assertEqual(r.loc[r.paid_joined,"paid_v_value"].tolist(),[1.0,1.0,2.0])
        early=asof_join(f,t.iloc[[1]],decision_ts="2026-12-26T17:00:00Z")
        self.assertFalse(early.paid_joined.any())
        self.assertEqual(slate_date_et("2026-12-27T05:30:00Z"),"2026-12-26")
        with self.assertRaises(ValueError):
            asof_join(f,pd.DataFrame([target("bad","2026-12-27T05:30:00Z",slate_date="2026-12-27")]))

if __name__=="__main__":
    unittest.main()
