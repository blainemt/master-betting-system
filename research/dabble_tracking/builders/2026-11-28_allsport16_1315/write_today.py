"""Write a pregame allowed-market slip from select.py's fresh board output."""
import json, math, os, sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path('/workspace/master-betting'); sys.path.insert(0, str(ROOT))
from research.dabble_tracking.mainline_markets import RAW
from research.dabble_tracking.app_offers import load_offers, offered
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
d=json.load(open('pick.json')); pick=sorted(d['pick'],key=lambda x:(x['start_ts'],x['short'],-x['novig']))
observations=load_offers()
if len(pick)!=16: raise SystemExit(f'Need 16 selections; found {len(pick)}')
games=Counter(); teams=Counter(); players=set(); pts=set()
sb={lg:json.load(open(f'sb_{lg}.json')) for lg in ('nba','nhl','nfl','cfb')}
for x in pick:
    x['app_offer']=None; x['app_multiplier']=None
    if x['raw_type'] not in RAW.get(x['league'],{}) or RAW[x['league']][x['raw_type']][0]!=x['stat']: raise SystemExit('Disallowed market')
    start=datetime.fromisoformat(x['start_utc'].replace('Z','+00:00'))
    if start <= now+timedelta(minutes=10) or start.astimezone(PT).date()!=now.date(): raise SystemExit('Started or too near start: '+x['game'])
    event=next((e for e in sb[x['league']]['events'] if e['id']==x['espn_event']),None)
    if not event or event['status']['type']['state']!='pre': raise SystemExit('ESPN event not pregame')
    games[x['espn_event']]+=1; teams[(x['league'],x['team'])]+=1
    if x['player'] in players or games[x['espn_event']]>4 or teams[(x['league'],x['team'])]>3: raise SystemExit('Player, game or team cap exceeded')
    players.add(x['player'])
    if x['league']=='nba' and x['family']=='pts':
        if x['team'] in pts: raise SystemExit('Multiple points props for team')
        pts.add(x['team'])
    if x['gap'] is not None and x['gap']>=.08: raise SystemExit('Model gap exclusion')
board_t=datetime.fromtimestamp(os.path.getmtime('raw_nfl.json'),PT); sid='2026-11-28_allsport16_spec_'+now.strftime('%H%M')
inj={lg:json.load(open(f'inj_{lg}.json')).get('timestamp') for lg in ('nba','nhl','nfl')}
legs=[]
for x in pick:
    legs.append(dict(player=x['player'],team=x['team'],position=x['pos'],league=x['league'],market='PROP:player_'+x['stat'],dabble_raw_type=x['raw_type'],stat=x['stat'],stat_label=x['raw_type'],line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',game=x['game'],event_id=x['espn_event'],start_utc=x['start_utc'],start_pt=x['start_pt'],model_p=x['model_p'],model_label=x.get('model_src') or 'none',gap_model_minus_dabble=x['gap'],dabble_novig_p=x['novig'],p_est=x['novig'],p_est_rule='unvalidated two-sided Dabble no-vig proxy; not calibrated',probability_label='unvalidated_diagnostic',dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],overround=x['overround'],dabble_board=dict(status='on',fetched_at=board_t.isoformat(),price_last_changed=x['updated'],fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id'],detail='Public reference; app availability and multiplier unverified'),injury_at_delivery=x['injury'],injury_comment=x['injury_comment'],injury_source=f"ESPN {x['league'].upper()} injuries {inj.get(x['league'])} and roster",app_multiplier=x.get('app_multiplier'),shield=(x['app_multiplier'] < 1 if isinstance(x.get('app_multiplier'), (int,float)) and not isinstance(x.get('app_multiplier'),bool) else None),app_offer=x.get('app_offer'),family=x['family']))
joint=math.prod(l['p_est'] for l in legs)
mults=[l['app_multiplier'] for l in legs]
multiplier_product=math.prod(mults) if all(isinstance(m,(int,float)) and not isinstance(m,bool) and m>0 for m in mults) else None
alts=[dict(player=a['player'],team=a['team'],league=a['league'],stat=a['stat'],stat_label=a['raw_type'],line=a['line'],side='less' if a['side']=='under' else 'more',novig=a['novig'],game=a['game'],start_pt=a['start_pt'],app_multiplier=a.get('app_multiplier')) for a in d['alts'][:4]]
slip=dict(slip_id=sid,date=now.date().isoformat(),title='Nov 28 Dabble 16 — SPECULATIVE all-sport main lines (NBA/NHL/NFL/CFB pool), app side unverified',size=16,mode='hedge',cohort='delivered',sport='multi',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),board_fetched_at=board_t.isoformat(),injury_fetched_at=inj,probability_status='UNVALIDATED: two-sided market no-vig, not calibrated; see each leg for model cross-check coverage.',app_multiplier_product=multiplier_product,app_payout_rule='Product of per-side modifiers only; total payout also needs the app base payout and current terms.',joint_p_est_independent=round(joint,6),dabble_novig_joint_independent=round(joint,6),alternates=alts,excluded_counts=d['excluded'],method='Fresh Dabble board; allowed full-game markets; ESPN pregame and roster/injury checks, start >10 minutes away; all-sport pool of main lines (NBA pts/reb/ast/combos/3PM, NHL shots/points/assists/goals More, NFL+CFB yards/receptions/ATD More); rank by two-sided no-vig; drop model 8+ pts above market or 5+ pts below; max 3/team, 4/game, 1/player, 1 NBA points-family prop/team.',limitations=['Market no-vig estimates are unvalidated; model cross-checks are unavailable for some markets.', 'Independence product ignores same-game dependence (same-team assists-Less legs are positively correlated, so true joint is likely somewhat higher).', 'All 16 picks are NHL 0.5 assists Less because they had the highest no-vig prices of any sport (best NBA 67.8%, CFB 63.8%, NFL 54.6%); none has a production-model cross-check.', 'No verified app-side observation (screenshot) exists for any leg; Blaine must confirm each side is selectable. NHL lineups/scratches not confirmed beyond ESPN injury report.', 'App observations are time-sensitive; unknown multipliers prevent payout calculation.'],legs=legs,games=list(dict.fromkeys(l['game'] for l in legs)))
out=ROOT/'research/dabble_tracking/slips'
with (out/(sid+'.json')).open('x') as f: json.dump(slip,f,indent=1); f.write('\n')
L=[f'# Dabble 16 — {now:%b %d}',f'Built {now:%-I:%M %p} PT; board {board_t:%-I:%M %p} PT; not placed.','','SPECULATIVE: app availability unverified; unvalidated market no-vig estimates.','']
for l in legs: L.append(f"- {l['player']} ({l['team']}) — {l['side'].title()} {l['line']:g} {l['stat_label']}, {l['p_est']:.1%} · {l['game']} {l['start_pt']} · app multiplier {str(l['app_multiplier'])+'x'+(' shield' if l['shield'] else '') if l['app_multiplier'] is not None else 'unknown'}")
L+=['',f'Joint estimate assuming independence: {joint:.2%}; same-game dependence is not modeled.',f'App multiplier product: {multiplier_product if multiplier_product is not None else "unknown"}; final payout also depends on the app base payout and terms.','','Backups (check team and game caps for the replaced leg):']
for a in alts: L.append(f"- {a['player']} ({a['team']}) — {a['side'].title()} {a['line']:g} {a['stat_label']}, {a['novig']:.1%} · {a['game']} {a['start_pt']} · app multiplier {str(a['app_multiplier'])+'x'+(' shield' if a['app_multiplier'] < 1 else '') if isinstance(a['app_multiplier'],(int,float)) else 'unknown'}")
with (out/(sid+'.md')).open('x') as f: f.write('\n'.join(L)+'\n')
print(sid); print('\n'.join(L))
