from datetime import datetime,timezone,timedelta
from research.dabble_tracking.app_offers import offered
from research.dabble_tracking.mainline_markets import allowed
def test_offer_requires_exact_recent_app_side():
    now=datetime.now(timezone.utc)
    r={'league':'nba','player':'Jabari Walker','stat':'double_double','selection':'under','line':.5,'start_utc':(now+timedelta(hours=2)).isoformat()}
    o=dict(r,source='app_screenshot',offered=True,observed_at=now.isoformat(),app_multiplier=.6)
    assert offered(r,[],now) is None
    assert offered(r,[o],now)['app_multiplier']==.6
    assert offered(r,[dict(o,offered=False)],now) is None
    assert offered(r,[dict(o,selection='over')],now) is None
    assert offered(r,[dict(o,line=1.5)],now) is None
    assert offered(r,[dict(o,start_utc=(now+timedelta(hours=3)).isoformat())],now) is None
    assert offered(r,[dict(o,observed_at=(now-timedelta(minutes=16)).isoformat())],now) is None
    assert offered(r,[dict(o,observed_at=None)],now) is None
    assert offered(r,[dict(o,source='public_board')],now) is None
    assert offered(r,[o,dict(o,offered=False)],now) is None
    assert allowed('nba','double_double','full_game')
    print('Exact-side app gate: positive, hidden, stale, wrong-event, line and side checks passed.')
