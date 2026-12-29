import io
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
import feeds
from feeds.parsers import parse
from recorder.direct_lines import parse_games
from recorder.http import Client
from recorder.sources import Sources
from recorder.storage import connect

class FreeFeedFixes(unittest.TestCase):
    def test_fanduel_public_parameters_and_redaction(self):
        with patch.dict('os.environ', FD_PUBLIC_KEY='public-config'):
            url=feeds.urls('FanDuel','nba')[0]
        q=parse_qs(urlsplit(url).query)
        self.assertEqual(q['_ak'],['public-config'])
        self.assertEqual(q['customPageId'],['nba'])
        self.assertNotIn('public-config',feeds.public_url(url))

    def test_pinnacle_missing_participant_ids(self):
        game=dict(id=1,type='matchup',participants=[dict(name='Home',alignment='home'),dict(name='Away',alignment='away')],startTime='2026-10-21T23:00:00Z')
        prop=dict(id=2,type='special',special={'description':'Player Total Points'},parent=game,participants=[{'name':'Over'}],startTime=game['startTime'])
        markets=[dict(matchupId=1,type='moneyline',prices=[dict(designation='home',price=-110)]),dict(matchupId=2,prices=[dict(designation='over',points=20.5,price=-110)])]
        self.assertEqual(parse_games('Pinnacle',[game,prop],'nba',markets)[0]['selection'],'home')
        self.assertEqual(parse('Pinnacle',[game,prop],'nba',markets)[0]['player'],'Player')
        self.assertEqual(parse('Pinnacle',[dict(prop,id=None)],'nba',markets),[])

    def test_64mb_bound_and_larger_than_old_cap(self):
        for size,ok in ((22*1024*1024,True),(64*1024*1024,True),(64*1024*1024+1,False)):
            client=Client(opener=lambda *a,**k:io.BytesIO(b' ' * size))
            if ok:self.assertEqual(len(client._open('https://example.test/feed')),size)
            else:
                with self.assertRaisesRegex(ValueError,'too large'):client._open('https://example.test/feed')

    def test_403_persists_backoff_without_retry(self):
        c=connect(':memory:');opened=[]
        def opener(req,timeout):
            opened.append(req.full_url)
            if req.full_url.endswith('robots.txt'):return io.BytesIO(b'')
            raise HTTPError(req.full_url,403,'blocked',{},None)
        client=Client(opener=opener,sleep=lambda _:None,backoff=c)
        with self.assertRaises(HTTPError):client.get('https://example.test/feed')
        other=Client(opener=opener,backoff=c)
        with self.assertRaisesRegex(RuntimeError,'backoff'):other.get('https://example.test/other')
        self.assertEqual(len(opened),2);c.close()

    def test_rotowire_expected_confirmed_and_bench_exclusion(self):
        now=datetime(2026,10,21,18,tzinfo=timezone.utc)
        e=dict(event_id='g',home='Home',away='Away',home_abbr='H',away_abbr='A',start_utc='2026-10-21T23:00:00Z')
        body='<main data-gamedate="2026-10-21"><div class="lineup is-nba" data-lnum="1"><div class="lineup__time">7:00 PM ET</div><div class="lineup__abbr">A</div><div class="lineup__abbr">H</div>'
        for side,state in [('visit','expected'),('home','confirmed')]:
            body+=f'<ul class="lineup__list is-{side}"><li class="lineup__status is-{state}"></li>'
            body+=''.join(f'<li class="lineup__player"><a title="{side} Player {i}" href="/basketball/player/p-{i}">P</a></li>' for i in range(5))
            body+='<li class="lineup__title is-middle">MAY NOT PLAY</li><li><a title="Bench" href="/basketball/player/bench">Bench</a></li></ul>'
        class Fake:
            def get(self,url):return body.encode()
        c=connect(':memory:');s=Sources(c,Fake(),now,'T-2h')
        self.assertEqual(s.nba_lineups([e]),10)
        rows=c.execute('SELECT status,player FROM lineup_snapshot').fetchall()
        self.assertEqual([r['status'] for r in rows],['projected']*5+['confirmed']*5)
        self.assertFalse(any(r['player']=='Bench' for r in rows))
        with self.assertRaises(RuntimeError):s.nba_lineups([dict(e,start_utc='2026-10-22T23:00:00Z')])
        c.close()
