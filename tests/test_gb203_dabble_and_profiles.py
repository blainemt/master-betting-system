import json, sys
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"research/dabble_tracking"))
from research.dabble_tracking import build_dabble16_v2 as b
from research.ops import sync_bot_profiles as profiles

def leg(i):
    nhl=i%2==0
    return dict(player=f"Player {i}",team=f"T{i}",league="nhl" if nhl else "nba",
                stat="points" if nhl else "rebounds",side="more" if i%2 else "less",
                line=4.5,est_multiplier=.8,model_p=.7,market_fair_p=.7,espn_event=f"G{i}",
                short=f"G{i}",p_est=.7,start_ts=0,dabble_raw_type="rebounds")

def test_dabble_requires_exactly_16(tmp_path):
    legs=[leg(i) for i in range(16)]
    assert b.constraint_violations(legs)==[]
    b.write_outputs(tmp_path,"ok",{"legs":legs,"backups":[]},"ok")
    for n in (15,17):
        with pytest.raises(ValueError):
            b.write_outputs(tmp_path,"bad",{"legs":[leg(i) for i in range(n)]},"bad")
    with pytest.raises(ValueError):
        b.validate_slip_output({"legs":legs,"backups":[legs[0]]})
    b.write_outputs(tmp_path,"none",{"legs":[],"no_slip_reason":"board unavailable"},"none")

def test_dabble_buffer_reaches_20():
    legs=[leg(i) for i in range(16)]
    pool=legs+[leg(i) for i in range(16,25)]
    backups=b.ensure_pick_buffer(legs,[],pool)
    assert len(backups)==4
    b.validate_slip_output({"legs":legs,"backups":backups})
    for x in backups:
        assert x["replaces_players"]

def test_profiles_idempotent_and_preserve_other_bots(tmp_path):
    for name in ("Dabble Picks","Daymaker","Polisher · Retired","Pessimist"):
        d=tmp_path/name;d.mkdir()
        (d/"profile.json").write_text(json.dumps({"name":name,"description":"Use Codex for heavy work.","title":"x"}))
    n,c=profiles.sync(tmp_path,True)
    assert n==2
    assert profiles.sync(tmp_path,True)[1]==[]
    d=json.loads((tmp_path/"Dabble Picks/profile.json").read_text())
    assert "exactly 16 legs" in d["description"] and "Use Codex" not in d["description"]
    assert d["title"]=="x"
    assert json.loads((tmp_path/"Daymaker/profile.json").read_text())["description"]=="Use Codex for heavy work."
