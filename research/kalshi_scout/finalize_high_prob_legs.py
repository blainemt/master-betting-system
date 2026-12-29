import json,collections,datetime as dt
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
b=json.load(open('/tmp/built.json'));L=b['legs'];U=b['unver']
for l in L:
    t=dt.datetime.fromisoformat(l['tip_time_pt']); l['tonight_dec02_pt']=(t.date()==dt.date(2026,12,2))
L.sort(key=lambda l:(l['tip_time_pt'],l['game_key'][1],l['market_type'],-l['ask']))
for l in U: l['tip_time_pt']=None
def cnt(rows,keys): 
    c=collections.Counter(tuple(r[k] for k in keys) for r in rows)
    return {'|'.join(map(str,k)):v for k,v in sorted(c.items())}
tips=[l['tip_time_pt'] for l in L]
summ=dict(
 fetched_at_pt=dt.datetime.fromisoformat(b['raw_fetch']).astimezone(PT).isoformat(),
 fetched_at_utc=b['raw_fetch'],
 source='Kalshi public API https://api.elections.kalshi.com/trade-api/v2 (/events?status=open paged, then /markets?series_ticker=...&status=open paged); tip times from ESPN site.api scoreboards (nba, nhl, mens/womens college basketball, nfl)',
 filter='ask for the side in [0.80,0.97] inclusive; market status active; game state pre per ESPN and tip time > fetch time; event date 26DEC02 or 26DEC03; NO ask = yes_no_ask verified against 1 - YES bid (no_ask_dollars from API)',
 tight_definition='tight=true when side ask - side bid <= 0.02 and bid > 0',
 n_legs=len(L),n_legs_tonight_dec02_pt=sum(l['tonight_dec02_pt'] for l in L),n_tight=sum(l['tight'] for l in L),
 n_games=len({tuple(l['game_key']) for l in L}),
 tip_time_range_pt=[min(tips),max(tips)],
 by_sport=cnt(L,['sport']),by_market_type=cnt(L,['market_type']),by_side=cnt(L,['side']),
 by_sport_type_side=cnt(L,['sport','market_type','side']),by_sport_tight=cnt(L,['sport','tight']),
 unverified_tip_section=dict(n_legs=len(U),note='Sports/leagues with no ESPN-matched tip time (tennis, soccer, esports, other leagues, volleyball, eSoccer). Games may already be in progress; NOT verified untipped. Use only after checking start time. Kalshi kalshi_expected_end_pt is an expected end time, not tip time.',
   by_sport_type=cnt(U,['sport','market_type']),by_series_top=dict(collections.Counter(u['series'] for u in U).most_common(25))),
 not_covered='Tennis, soccer, esports, other foreign basketball/hockey leagues, volleyball: no tip-time source wired, listed only in legs_unverified_tip. MLB/WNBA: no markets today. Games already tipped/in progress (ESPN state != pre) excluded. Prices change fast; re-pull asks before placing.')
json.dump(dict(summary=summ,legs=L,legs_unverified_tip=U),open('/workspace/master-betting/research/kalshi_scout/high_prob_legs_dec02.json','w'),indent=1)
print(json.dumps({k:summ[k] for k in ('n_legs','n_legs_tonight_dec02_pt','n_tight','n_games','tip_time_range_pt','by_sport','by_market_type','by_side','by_sport_tight')},indent=1))
print(summ['unverified_tip_section']['n_legs'])
