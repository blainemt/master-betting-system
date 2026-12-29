"""Ensure paper capture enforces chronology, identity, and no silent overwrite."""
import datetime as dt,json
import pytest
import capture_nhl_forward as c

def test_attach_checks_chronology_and_exact_ticker(tmp_path,monkeypatch):
    assert c.team_codes('SJS')=={'SJS','SJ'} and c.team_codes('NYI')=={'NYI'}
    monkeypatch.setattr(c,'O',tmp_path)
    now=dt.datetime.now(dt.timezone.utc);start=now+dt.timedelta(hours=2);date=start.astimezone(c.PT).strftime('%y%b%d').upper();ticker=f'KXNHLTOTAL-{date}AAABBB-6'
    forecast={'generated_utc':(now-dt.timedelta(seconds=30)).isoformat(),'game_start_utc':start.isoformat(),'game_id':'synthetic','away':{'abbrev':'AAA'},'home':{'abbrev':'BBB'},'predictions':{'total|over|5.5':{'raw_p':.51,'served_p':.51}}}
    quotes=[{'ticker':ticker,'market':'total','selection':'over','line':5.5,'side':'yes','ask':.47,'bid':.45,'ask_size':3,'observed_at_utc':(now-dt.timedelta(seconds=10)).isoformat()}]
    fp=tmp_path/'forecast.json';qp=tmp_path/'quotes.json';fp.write_text(json.dumps(forecast));qp.write_text(json.dumps(quotes));c.attach(fp,qp)
    files=list(tmp_path.glob('capture_synthetic_*.json'));assert len(files)==1
    x=json.loads(files[0].read_text());assert x['records'][0]['quote']['ask']==.47 and x['records'][0]['forecast']['served_p']==.51
    with pytest.raises(FileExistsError):c.dump_new(files[0],{})
    quotes[0]['ticker']=ticker.replace('AAABBB','OTHER');qp.write_text(json.dumps(quotes))
    with pytest.raises(ValueError,match='identity'):c.attach(fp,qp)
    quotes[0]['ticker']=ticker;quotes[0]['observed_at_utc']=(now-dt.timedelta(seconds=40)).isoformat();qp.write_text(json.dumps(quotes))
    with pytest.raises(ValueError,match='timestamp'):c.attach(fp,qp)
