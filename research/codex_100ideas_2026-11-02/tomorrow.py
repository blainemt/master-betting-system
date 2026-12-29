"""Public GET-only schedule and market discovery. All receipts stay here."""
from lab import *
import urllib.request
import urllib.error
import sys
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

SPORT_PATH = dict(nba='basketball/nba',nhl='hockey/nhl',nfl='football/nfl',cfb='football/college-football')
SERIES = ['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL',
          'KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL',
          'KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL','KXNFLTEAMTOTAL',
          'KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL','KXNCAAFTEAMTOTAL',
          'KXMVECROSSCATEGORY']
BASE='https://api.elections.kalshi.com/trade-api/v2/'


def get(name,url):
    folder=OUT/'sources'
    folder.mkdir(exist_ok=True)
    if '--refresh' not in sys.argv and (folder/(name+'.json')).exists() and (folder/(name+'.receipt.json')).exists():
        return json.loads((folder/(name+'.json')).read_text()),json.loads((folder/(name+'.receipt.json')).read_text())
    receipt=dict(name=name,url=url,fetched_at=datetime.now(timezone.utc).isoformat(),method='GET',authenticated=False)
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Local model research; public GET','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=25) as response:
            body=response.read();receipt['status']=response.status
        data=json.loads(body)
        path=folder/(name+'.json')
        path.write_bytes(body)
        receipt.update(path=str(path.relative_to(OUT)),sha256=hashlib.sha256(body).hexdigest())
    except (urllib.error.URLError,ValueError,TimeoutError) as e:
        receipt['error']=str(e);data={}
    (folder/(name+'.receipt.json')).write_text(json.dumps(receipt,indent=2)+'\n')
    return data,receipt


def run():
    tasks=[(sport+'_2026-11-03',f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261103&limit=1000'+('&groups=80' if sport=='cfb' else '')) for sport,path in SPORT_PATH.items()]
    tasks += [('series_'+s,BASE+'series/'+s) for s in SERIES]
    tasks += [('cross_category_collection',BASE+'multivariate_event_collections/KXMVECROSSCATEGORY-R')]
    tasks += [('markets_'+s,BASE+'markets?status=open&limit=100&series_ticker='+s) for s in [
        'KXNBAGAME','KXNHLGAME','KXNBASPREAD','KXNHLSPREAD','KXNBATOTAL','KXNHLTOTAL',
        'KXNBATEAMTOTAL','KXNHLTEAMTOTAL','KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL','KXNCAAFTEAMTOTAL']]
    manifests=[];data={}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for name,result in zip([x[0] for x in tasks],pool.map(lambda x:get(*x),tasks)):
            data[name]=result[0];manifests.append(result[1])
            print(name,result[1].get('status'),result[1].get('error',''),flush=True)
    schedule=[]
    PT=ZoneInfo('America/Los_Angeles')
    for sport in SPORT_PATH:
        for e in data.get(sport+'_2026-11-03',{}).get('events',[]):
            start=stamp(e.get('date'))
            if start is None or start.astimezone(PT).date().isoformat()!='2026-11-03':
                continue
            c=e['competitions'][0]
            sides={r['homeAway']:r['team'] for r in c['competitors']}
            schedule.append(dict(sport=sport,event=str(e['id']),home=sides['home']['displayName'],
                away=sides['away']['displayName'],home_abbr=sides['home']['abbreviation'],
                away_abbr=sides['away']['abbreviation'],start_utc=start.isoformat(),
                start_pt=start.astimezone(PT).strftime('%-I:%M %p PT'),state=e.get('status',{}).get('type',{}).get('state'),
                source=f'https://site.api.espn.com/apis/site/v2/sports/{SPORT_PATH[sport]}/scoreboard?dates=20261103'))
    collection=data.get('cross_category_collection',{}).get('multivariate_contract',{})
    associated={r['ticker']:r for r in collection.get('associated_events',[])}
    series=[]
    for s in SERIES:
        d=data.get('series_'+s,{}).get('series')
        series.append(dict(requested=s,exists=bool(d),title=(d or {}).get('title'),
            frequency=(d or {}).get('frequency'),fee_type=(d or {}).get('fee_type'),
            fee_multiplier=(d or {}).get('fee_multiplier'),
            settlement_sources=(d or {}).get('settlement_sources'),
            # Discovery of a standalone series is not proof that an arbitrary
            # market/side mix is currently eligible for a cross-category RFQ.
            cross_category_listed_event_count=sum(k.startswith(s+'-') for k in associated),
            cross_category_combo_eligibility='Listed event membership available; exact market-side mix still needs its own RFQ'))
    candidates=[]
    for name,d in data.items():
        if not name.startswith('markets_'):
            continue
        for r in d.get('markets',[]):
            if '26NOV03' in r.get('ticker',''):
                candidates.append(dict(series=name.removeprefix('markets_'),ticker=r['ticker'],event=r.get('event_ticker'),
                    title=r.get('title'),subtitle=r.get('yes_sub_title'),status=r.get('status'),
                    yes_ask_dollars=r.get('yes_ask_dollars'),no_ask_dollars=r.get('no_ask_dollars'),
                    listed_for_cross_category=r.get('event_ticker') in associated,
                    event_combination_rules={k:v for k,v in associated.get(r.get('event_ticker'),{}).items() if k in {'is_yes_only','size_max'}},
                    quote_for_discovery_only=True,model_certification=False))
    save('tomorrow_sources_manifest.json',manifests)
    save('tomorrow_schedule.json',sorted(schedule,key=lambda r:r['start_utc']))
    save('game_series_inventory.json',series)
    save('tomorrow_game_markets.json',candidates)
    save('cross_category_eligibility.json',dict(collection=collection.get('collection_ticker'),
        listed_events=len(associated),discovered_nov3_markets=len(candidates),
        listed_discovered_markets=sum(r['listed_for_cross_category'] for r in candidates),
        raw_collection_constraints={k:v for k,v in collection.items() if k not in {'associated_events','associated_event_tickers'}},
        retrieved_membership_not_price=True,RFQ_requested=False,order_created=False,
        pagination='Market discovery is bounded to the first 100 open markets per series; it is not a find-all claim.'))
    save('tomorrow_plan.json',dict(date_PT='2026-11-03',status='PAPER_ONLY_NO_QUALIFIED_REAL_BETS',
        stake=0,recommended_real_bets=[],schedule_games=len(schedule),games_by_sport=dict(__import__('collections').Counter(r['sport'] for r in schedule)),
        kalshi=dict(target_net_gross_multiple=[250,1000],normal_lines=True,
            mix_game_lines_when='Independently calibrated exact-strike game-line cell beats props and actual mixed-combo RFQ is available',
            require=['fresh normal-line quotes','current official injury and lineup receipts','validated selected-side p and uncertainty',
                     'held-out joint calibration for same-game stacks','actual RFQ all-in price within 250-1000x band after fees','positive lower edge and risk budget'],
            weaker_legs='Never add a lower-quality leg solely to meet a multiplier target'),
        dabble=dict(picks=16,player_once=True,max_points_props_per_team=1,touchdown_side='More only',
            date_scope='today in PT',sort='group by game in tip-off order PT',
            require='fresh actual Dabble board and entry-specific payout table; all availability and confidence gates',
            no_qualified_slip_action='Output fewer qualified candidates as a watchlist; do not label it a 16-pick slip'),
        times_PT=[
            ['09:00','Verify schedule, official reports, roster IDs, game-line and team-total coverage; freeze version and feature receipt.'],
            ['12:00','Capture actual Dabble board and two-sided normal-line books; classify unsupported cells and record NO_BET reasons.'],
            ['T-60 minutes','Refresh starters and restrictions; compute raw and incumbent probabilities at exact offered lines.'],
            ['T-15 minutes','Require current quotes, true combo eligibility and RFQ all-in price; review paper tickets only.'],
            ['Live checkpoints','Paper only until synchronized quote/state receipts and held-out live calibration exist.'],
            ['After finals','Append research grades, CLV and near-miss attribution; preserve frozen user lists and real-bet receipts.']],
        live_trading_authorization=False))


if __name__=='__main__':
    run()
