"""Write frozen v2 Dec 3 slip from pick_v2.json; supersede the 1058 slip; append picks_log; no per-game/team cap."""
import json,math,os
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
ROOT=Path('/workspace/master-betting'); D=ROOT/'research/dabble_tracking'
d=json.load(open('pick_v2.json')); LTC=json.load(open('legtype_check.json')); NO=json.load(open(D/'app_not_offered.json'))
pick=sorted(d['pick'],key=lambda x:(x['start_ts'],x['short'],-x['p_est'])); assert len(pick)==16 and len({x['player'] for x in pick})==16
for x in pick:
    s=datetime.fromisoformat(x['start_utc'].replace('Z','+00:00')); assert s>now+timedelta(minutes=10) and s.astimezone(PT).date()==now.date(),x['player']
board_t=datetime.fromtimestamp(os.path.getmtime('raw_nba.json'),PT)
inj={lg:json.load(open(f'inj_{lg}.json')).get('timestamp') for lg in ('nba','nhl')}
OLD='2026-12-03_dabble16_1058'; sid=f"2026-12-03_dabble16_{now:%H%M}_v2"
LBL={'three-made':'3-pointers made','assists':'assists','rebounds':'rebounds','points':'points','shots':'shots on goal','assists_points_rebounds':'points+rebounds+assists'}
APP='feed-only, unverified in app'
def leg(x):
    pa=x['part']; chk=(f"played team's last game ({pa.get('team_last_game_utc')} UTC) per ESPN gamelog" if x['league']=='nba' else f"played team's last game ({pa.get('team_last_game')}) per NHL box score")
    return dict(player=x['player'],team=x['team'],position=x['pos'],league=x['league'],market='PROP:player_'+x['stat'],dabble_raw_type=x['raw_type'],stat=x['stat'],stat_label=LBL.get(x['raw_type'],x['raw_type']),line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',game=x['game'],event_id=x['espn_event'],start_utc=x['start_utc'],start_pt=x['start_pt'],
      model_p=x['model_p'],model_label=x['model_src'],gap_model_minus_dabble=x['gap'],dabble_novig_p=x['novig'],p_est=x['p_est'],p_est_rule='mean of model P(side) and Dabble public-board two-sided no-vig',probability_label='unvalidated_diagnostic',
      dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],overround=x['overround'],
      app_availability=APP,app_offer_verified=False,feed_lopsided_hint=x['lopsided'],
      dabble_board=dict(status='on (public api.dabble.com feed)',fetched_at=board_t.isoformat(),price_last_changed=x['updated'],fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id'],detail='Public feed line; US app availability of this side and multiplier UNVERIFIED'),
      injury_at_delivery=x['injury'],injury_comment=x['injury_comment'],injury_source=f"ESPN {x['league'].upper()} injuries {inj.get(x['league'])}, ESPN roster, {chk}",app_multiplier=None,shield=None,app_offer=None,family=x['family'])
legs=[leg(x) for x in pick]
joint=math.prod(l['p_est'] for l in legs); jn=math.prod(l['dabble_novig_p'] for l in legs); jm=math.prod(l['model_p'] for l in legs)
alts=[dict(player=a['player'],team=a['team'],league=a['league'],stat=a['stat'],stat_label=LBL.get(a['raw_type'],a['raw_type']),line=a['line'],side='less' if a['side']=='under' else 'more',p_est=a['p_est'],model_p=a['model_p'],novig=a['novig'],game=a['game'],start_pt=a['start_pt'],start_utc=a['start_utc'],app_availability=APP,app_multiplier=None) for a in d['alts'][:6]]
n80=sum(l['model_p']>=0.80 for l in legs)
known=[dict(player=e['player'],team=e['team'],market='NHL assists',side='Less',line=0.5,status='confirmed not offered in app',source=e['source']) for e in NO['entries'] if e['player']]
mdl=[l for l in LTC['md_lines'] if not l.startswith('Today is 16/16')]
LTC=dict(LTC,md_lines=mdl)
nl=[f"{l['player']} ({l['team']})" for l in legs]
slip=dict(slip_id=sid,date=now.date().isoformat(),title='Dec 3 Dabble 16 v2 — no per-game cap; NHL assists Less 0.5 removed (app does not offer it); all legs feed-only, unverified in app',size=16,mode='hedge',cohort='delivered',sport='multi',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),board_fetched_at=board_t.isoformat(),injury_fetched_at=inj,
  supersedes=OLD,revision_reason='Blaine app check Dec 3: app offers no Less side on NHL assists 0.5 (14 players checked incl. Tolvanen); per-game/per-team caps removed per Blaine.',
  probability_status='UNVALIDATED vs real Dabble app; p_est = mean(model, market no-vig). NBA/NHL points/SOG models = raw production pmf (not calibrated).',
  app_availability_summary='No leg has app offer verification (feed-only, unverified in app).',known_not_offered_excluded=known,known_not_offered_source='research/dabble_tracking/app_not_offered.json',
  app_multiplier_product=None,app_payout_rule='Product of per-side modifiers only; total payout also needs app base payout and current terms.',
  joint_p_est_independent=round(joint,6),dabble_novig_joint_independent=round(jn,6),joint_model_only_independent=round(jm,6),legs_model_ge_80=n80,alternates=alts,excluded_counts=d['excluded'],
  method='Fresh Dabble public board (api.dabble.com) and ESPN rosters/injuries refetched ~12:55 PM PT; NO per-game or per-team cap, 1 per player; markets limited to those with a production model pmf (NBA pts/reb/ast/PRA/3PM, NHL points/SOG); NHL assists Less 0.5 excluded for everyone (app_not_offered.json, whole type default-excluded); ESPN pregame state + start >10 min away; ESPN roster/injury Active and played in team last game; p_est=mean(model, two-sided no-vig); dropped model 8+ pts above or 5+ pts below market; ranked model>=80% first, then non-lopsided feed legs, then p_est.',
  limitations=['No app-side verification for any leg: all are feed-only, unverified in app. Blaine must confirm each side/line/multiplier.','Only one leg has model >= 80% (Lauzon); it is flagged feed-lopsided (opposite side priced >=4.0 decimal), so its app offer is the least certain. Every other leg is in the 67-76% range.','NHL points/SOG and NBA models are raw production pmfs, never calibrated or graded by this tracker; the walk-forward calibrated NHL assist model is no longer used because the app does not offer that side.','Legs are heavily same-type/same-game correlated (mostly NHL points Less); independent joint is only a diagnostic.','Not modelled (no model pmf): NHL saves, NHL goals, blocks, NBA PR/PA/AR combos, steals/blocks, NFL props, CBB (no ESPN roster check built).','Lines move; re-check in app before placing.'],
  leg_type_check=LTC,legs=legs,games=list(dict.fromkeys(l['game'] for l in legs)))
with (D/'slips'/(sid+'.json')).open('x') as f: json.dump(slip,f,indent=1); f.write('\n')
M=[f'# Dabble 16 v2 — Dec 3',f'Built {now:%-I:%M %p} PT; board {board_t:%-I:%M %p} PT; not placed. Supersedes {OLD}. ALL legs: feed-only, unverified in app (confirm side/line/multiplier in app).','',
 'Known NOT offered in app (Blaine, Dec 3): NHL assists Less 0.5 for Rodrigues, Greig, Ritchie, Eklund, Sharangovich, Klapka, Colton, Sourdif, Ovechkin, Hyry, McBain, Crouse, Trenin, **Tolvanen (confirmed not offered)**. Whole NHL assists Less 0.5 type is excluded by default.','','No per-game or per-team cap (Blaine); 1 per player.','']
for l in legs: M.append(f"- {l['player']} ({l['team']}) — {l['side'].title()} {l['line']:g} {l['stat_label']}, est {l['p_est']:.1%} (model {l['model_p']:.1%}, market {l['dabble_novig_p']:.1%}) · {l['game']} {l['start_pt']} · feed {l['dabble_decimal_at_delivery']}/{l['dabble_opp_decimal_at_delivery']} · **feed-only, unverified in app**"+(' · feed-lopsided hint' if l['feed_lopsided_hint'] else ''))
M+=['',f'Legs with model >= 80%: {n80}. Joint (independent): {joint:.3%} (market-only {jn:.3%}, model-only {jm:.3%})','','Backups (all feed-only, unverified in app; no per-game cap):']
for a in alts: M.append(f"- {a['player']} ({a['team']}) — {a['side'].title()} {a['line']:g} {a['stat_label']}, est {a['p_est']:.1%} (model {a['model_p']:.1%}) · {a['game']} {a['start_pt']}")
M+=['']+LTC['md_lines']+['','Note: historical NHL assists Less 0.5 results above were feed-only legs; the app does not offer that side, so that type is no longer built.']
(D/'slips'/(sid+'.md')).open('x').write('\n'.join(M)+'\n')
with open(D/'picks_log.jsonl') as f: lines=f.read().splitlines()
new=[]
for ln in lines:
    r=json.loads(ln)
    if r.get('slip_id')==OLD: r.update(superseded=True,superseded_by=sid)
    new.append(json.dumps(r))
for i,l in enumerate(legs,1):
    new.append(json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=None,line_source='api.dabble.com public feed (proxy; feed-only, unverified in app)',app_availability='unverified',model_p=l['model_p'],market_novig_p=l['dabble_novig_p'],p_est=l['p_est'],supersedes=OLD)))
(D/'picks_log.jsonl').write_text('\n'.join(new)+'\n')
# supersede old slip (keep file)
fp=D/'slips'/(OLD+'.json'); o=json.load(open(fp))
o.update(cohort='archived_revision',superseded=True,superseded_by=sid,superseded_at=now.isoformat(),exclude_from_grading=True,superseded_reason='Blaine app check Dec 3: app offers no Less side on NHL assists 0.5 (all 16 legs were that type). Replaced by v2. Not graded by nightly grader (exclude_from_grading) so results are not double counted.')
json.dump(o,open(fp,'w'),indent=1); open(fp,'a').write('\n')
open(D/'slips'/(OLD+'.md'),'a').write(f"\n## SUPERSEDED\nSuperseded at {now:%-I:%M %p} PT Dec 3 by {sid}: Blaine's app check shows the app offers no Less side on NHL assists 0.5 (all 16 legs of this slip). This slip is kept for the record and is excluded from nightly grading.\n")
print(sid); print('\n'.join(M))
