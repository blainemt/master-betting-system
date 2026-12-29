import json
from engine.nhl_prop_supply import fetch

class Fake:
    def __init__(self):self.urls=[]
    def json(self,url):
        self.urls.append(url)
        if '/series?' in url:return {'series':[{'ticker':'KXNHLSOG','title':'NHL shots'}]}
        return {'events':[]}

def test_public_supply_cached_once(tmp_path):
    client=Fake()
    a=fetch('2026-10-29',[],None,tmp_path,client)
    assert a['verified_prop_series']==['KXNHLSOG'] and not a['rows']
    assert len(client.urls)==2
    assert fetch('2026-10-29',[],None,tmp_path,client)==a
    assert len(client.urls)==2
    assert all('/series?' in u or '/events?' in u for u in client.urls)

def test_failure_is_cached(tmp_path):
    class Broken:
        def json(self,url):raise RuntimeError('source on HTTP backoff')
    result=fetch('2026-10-29',[],None,tmp_path,Broken())
    assert 'backoff' in result['error']
    assert fetch('2026-10-29',[],None,tmp_path,Fake())==result


def test_only_one_plus_sog_is_admitted(tmp_path, monkeypatch):
    import engine.nhl_prop_supply as supply
    monkeypatch.setattr(supply,'match_event',lambda ke,events: events[0])
    class Props:
        def json(self,url):
            if '/series?' in url:return {'series':[{'ticker':'KXNHLSOG','title':'NHL shots'}]}
            return {'events':[{'markets':[dict(ticker=f'SOG-{n}',status='active',yes_sub_title=f'Test Player: {n}+',floor_strike=n-.5,yes_ask=90) for n in (1,2,3)]}]}
    event=dict(event_id='test',start_utc='2026-10-30T00:00:00+00:00')
    result=fetch('2026-10-29',[event],None,tmp_path,Props())
    assert [r['threshold'] for r in result['rows']]==[1]
    assert result['rows'][0]['event_id']=='test'
    assert result['rows'][0]['yes_ask']==.9
