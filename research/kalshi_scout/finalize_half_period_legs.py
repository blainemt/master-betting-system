import json,collections,datetime as dt
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
b=json.load(open('/tmp/hp/built_half.json'));R=b['rows']
mk=collections.defaultdict(list)
for r in R: mk[r['ticker']].append(r)
for t,v in mk.items():
    e=any(x['in_80_97'] for x in v)
    for x in v: x['market_either_side_in_80_97']=e
R.sort(key=lambda r:(r['tip_time_pt'],r['game_key'][1],r['series'],r['ticker'],r['side']))
def cnt(rows,keys,flt=lambda r:True):
    c=collections.Counter('|'.join(str(r[k]) for k in keys) for r in rows if flt(r)); return dict(sorted(c.items()))
sr=b['series_report']
# college matrix incl zeros
col={}
for sp in('NCAAMB','NCAAWB'):
    for per in('1H','2H'):
        for typ,suf in(('winner',''),('winner_alt_series','WINNER'),('total','TOTAL'),('spread','SPREAD'),('team_total','TEAMTOTAL')):
            s=f'KX{sp}{per}{suf}'; rows=[r for r in R if r['series']==s]
            col[f'{sp}|{per}|{typ}']=dict(series=s,exists=s in sr,open_markets_all_games=sr.get(s,{}).get('open_markets'),
              legs_untipped_window=len(rows),yes_no_sides=len(rows),markets=len({r['ticker'] for r in rows}),games=len({tuple(r['game_key']) for r in rows}),
              in_80_97_sides=sum(r['in_80_97'] for r in rows),tight_sides=sum(r['tight'] for r in rows))
tips=[r['tip_time_pt'] for r in R]
srep={}
for s,v in sr.items():
    srep[s]=dict(v,untipped_window_markets=len({r['ticker'] for r in R if r['series']==s}))
summ=dict(fetched_at_pt=dt.datetime.fromisoformat(b['fetched']).astimezone(PT).isoformat(),fetched_at_utc=b['fetched'],
 source='Kalshi public API /markets?series_ticker=<series>&status=open (read-only, no orders) + ESPN site.api scoreboards for tip time (nba, nhl, mens/womens college basketball)',
 scope='Series matching KX{NBA|NCAAMB|NCAAWB|NHL}{1H|2H|1Q..4Q|1P..3P}{WINNER|SPREAD|TOTAL|TEAMTOTAL|BTTS|(bare=winner)}. Games ESPN state=pre and tip>fetch, tip date Dec 2 or Dec 3 PT. Every market gives two rows (YES and NO side), any ask price.',
 definitions=dict(in_80_97='this side ask in [0.80,0.97]; market_either_side_in_80_97 = either side',tight='side spread (ask-bid)<=0.02 and bid>0',
   no_ask='NO ask = 1 - YES bid, checked against API no_ask_dollars (mismatches: %d)'%b['stats'].get('no_ask_mismatch',0),ask_size='YES ask size = yes_ask_size_fp; NO ask size = yes_bid_size_fp (YES bid depth is what you hit when buying NO)',
   period='1H/2H halves, Q1-Q4 quarters, P1-P3 NHL periods',market_type='winner=period winner; btts=both teams score (zero open)'),
 n_rows=len(R),n_markets=len(mk),n_games=len({tuple(r['game_key']) for r in R}),n_rows_in_80_97=sum(r['in_80_97'] for r in R),n_rows_tight=sum(r['tight'] for r in R),
 n_rows_tonight_dec02_pt=sum(bool(r['tonight_dec02_pt']) for r in R),n_rows_tomorrow_dec03_pt=sum(bool(r['tomorrow_dec03_pt']) for r in R),
 tip_time_range_pt=[min(tips),max(tips)],
 by_sport=cnt(R,['sport']),by_sport_period=cnt(R,['sport','period']),by_sport_period_type=cnt(R,['sport','period','market_type']),by_side=cnt(R,['side']),
 by_sport_period_type_side=cnt(R,['sport','period','market_type','side']),
 in_80_97_by_sport_period_type_side=cnt(R,['sport','period','market_type','side'],lambda r:r['in_80_97']),
 tight_by_sport_period_type_side=cnt(R,['sport','period','market_type','side'],lambda r:r['tight']),
 college_basketball_1H_2H_breakdown=col,
 college_note='NCAAMB/NCAAWB 2H series (KXNCAAMB2H*, KXNCAAWB2H*) exist but have ZERO open markets right now (second-half markets appear to list only around halftime). NCAAWB 1H winner/spread/total are open. 1H/2H team total series exist in the API for both but 0 open markets. NCAAMB/NCAAWB quarter series: only NCAAWB 1Q/2Q/3Q/4Q (+spread/total) exist, all zero open; no NCAAMB quarter series exist.',
 series_report=srep,
 stats=b['stats'],
 caveats=['Prices move fast; re-pull right before quoting.','Tipped/in-progress games excluded via ESPN state (1,551 markets dropped) plus 108 markets with tip outside Dec2-3 PT.','Quarter markets (Q1-Q4) NBA included too. NBA Q/H winner series come as KXNBA1H/KXNBA1Q style (KXNBA1HWINNER duplicates have 0 open).','settled_markets_sampled is capped at 3000 per series (count_is_lower_bound true when capped).'])
json.dump(dict(summary=summ,legs=R),open('half_period_legs.json','w'),indent=1)
print(json.dumps({k:summ[k] for k in('n_rows','n_markets','n_games','n_rows_in_80_97','n_rows_tight','n_rows_tonight_dec02_pt','n_rows_tomorrow_dec03_pt','tip_time_range_pt','by_sport','by_sport_period','by_side')},indent=1))
print(json.dumps({k:v for k,v in col.items() if v['exists']},indent=0))
