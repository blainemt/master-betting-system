"""Write frozen v6 Dec 3 slip from pick_v6.json; supersede 1315_v3; append picks_log."""
import json,math,os
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
ROOT=Path('/workspace/master-betting'); D=ROOT/'research/dabble_tracking'
d=json.load(open('pick_v6.json')); LTC=json.load(open('legtype_check.json')); NO=json.load(open(D/'app_not_offered.json'))
pick=sorted(d['pick'],key=lambda x:(x['start_ts'],x['short'],-x['p_est'])); assert len(pick)==16 and len({x['player'] for x in pick})==16
assert len({(x['league'],x['team'],x['stat']) for x in pick})==16
for x in pick:
    s=datetime.fromisoformat(x['start_utc'].replace('Z','+00:00')); assert s>now+timedelta(minutes=10) and s.astimezone(PT).date()==now.date(),x['player']
board_t=datetime.fromtimestamp(os.path.getmtime('raw_nba.json'),PT)
inj={lg:json.load(open(f'inj_{lg}.json')).get('timestamp') for lg in ('nba','nhl')}
OLD='2026-12-03_dabble16_1441_v5'; sid=f"2026-12-03_dabble16_{now:%H%M}_v6"
LBL={'three-made':'3-pointers made','assists':'assists','rebounds':'rebounds','points':'points','shots':'shots on goal','assists_points_rebounds':'points+rebounds+assists'}
APP='feed-only, unverified in app'
LIKELY='feed-only, unverified in app; NHL points Less 0.5 is unverified-and-likely-missing until Blaine confirms a Less side is offered'
def avail(x):
    return LIKELY if x.get('likely_missing') else APP
def leg(x):
    pa=x['part']; chk=(f"played team's last game ({pa.get('team_last_game_utc')} UTC) per ESPN gamelog" if x['league']=='nba' else f"played team's last game ({pa.get('team_last_game')}) per NHL box score")
    return dict(player=x['player'],team=x['team'],position=x['pos'],league=x['league'],market='PROP:player_'+x['stat'],dabble_raw_type=x['raw_type'],stat=x['stat'],stat_label=LBL.get(x['raw_type'],x['raw_type']),line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',game=x['game'],event_id=x['espn_event'],start_utc=x['start_utc'],start_pt=x['start_pt'],
      model_p=x['model_p'],model_label=x['model_src'],gap_model_minus_dabble=x['gap'],dabble_novig_p=x['novig'],p_est=x['p_est'],p_est_rule='mean of model P(side) and Dabble public-board two-sided no-vig',probability_label='unvalidated_diagnostic',
      dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],overround=x['overround'],
      app_availability=avail(x),app_offer_verified=False,feed_lopsided_hint=x['lopsided'],nhl_points_less_05_likely_missing=bool(x.get('likely_missing')),
      dabble_board=dict(status='on (public api.dabble.com feed)',fetched_at=board_t.isoformat(),price_last_changed=x['updated'],fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id'],detail='Public feed line; US app availability of this side and multiplier UNVERIFIED'+('; this type (NHL points Less 0.5) is unverified-and-likely-missing after Lauzon had no Less side in the app' if x.get('likely_missing') else '')),
      injury_at_delivery=x['injury'],injury_comment=x['injury_comment'],injury_source=f"ESPN {x['league'].upper()} injuries {inj.get(x['league'])}, ESPN roster, {chk}",app_multiplier=None,shield=None,app_offer=None,family=x['family'])
legs=[leg(x) for x in pick]
joint=math.prod(l['p_est'] for l in legs); jn=math.prod(l['dabble_novig_p'] for l in legs); jm=math.prod(l['model_p'] for l in legs)
alts=[]
for a in d['alts'][:6]:
    alts.append(dict(player=a['player'],team=a['team'],league=a['league'],stat=a['stat'],stat_label=LBL.get(a['raw_type'],a['raw_type']),line=a['line'],side='less' if a['side']=='under' else 'more',p_est=a['p_est'],model_p=a['model_p'],novig=a['novig'],game=a['game'],start_pt=a['start_pt'],start_utc=a['start_utc'],app_availability=avail(a),nhl_points_less_05_likely_missing=bool(a.get('likely_missing')),replaces=a['replaces'],conflicts_with=a.get('conflicts_with') or [],app_multiplier=None))
n80=sum(l['model_p']>=0.80 for l in legs)
n05=sum(l.get('nhl_points_less_05_likely_missing') for l in legs)
known=[]
for e in NO['entries']:
    if e.get('status') in ('confirmed_not_offered','confirmed_label_mismatch') and e.get('player'):
        known.append(dict(player=e['player'],team=e.get('team'),market=f"NHL {e['market']}",side=e.get('side'),line=e.get('line'),status=e['status'],app_label=e.get('app_label'),source=e['source']))
mdl=[l for l in LTC['md_lines'] if not l.startswith('Today is 16/16')]
LTC=dict(LTC,md_lines=mdl)
slip=dict(slip_id=sid,date=now.date().isoformat(),title='Dec 3 Dabble 16 v6 — exactly 16; Carolina back; Nikishin assists (not points); McBain pts Less 0.5 missing in app; Trenin and Tre Johnson DTD; all legs feed-only, unverified',size=16,mode='hedge',cohort='delivered',sport='multi',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),board_fetched_at=board_t.isoformat(),injury_fetched_at=inj,
  supersedes=OLD,revision_reason='Blaine 2:50 PM PT: Carolina lines are back; McBain pts Less 0.5 missing in app; Tre Johnson and Trenin DTD. Eichel pts Less 1.5 did not pass the model-vs-market gap filter. Replaced by v6.',
  same_team_same_stat_rule='At most one leg per team per stat type on a slip (More/Less does not matter). Cross-stat same-team legs are allowed. No per-game cap.',
  probability_status='UNVALIDATED vs real Dabble app; p_est = mean(model, market no-vig). NBA/NHL points/SOG models = raw production pmf (not calibrated).',
  app_availability_summary='No leg has app offer verification (feed-only, unverified in app). NHL points Less 0.5 legs are additionally flagged unverified-and-likely-missing. Slavin and Nikishin public-feed points lines are excluded as a label mismatch (app shows assists).',
  known_not_offered_excluded=known,known_not_offered_source='research/dabble_tracking/app_not_offered.json',
  app_multiplier_product=None,app_payout_rule='Product of per-side modifiers only; total payout also needs app base payout and current terms.',
  joint_p_est_independent=round(joint,6),dabble_novig_joint_independent=round(jn,6),joint_model_only_independent=round(jm,6),legs_model_ge_80=n80,nhl_points_less_05_count=n05,alternates=alts,excluded_counts=d['excluded'],
  method='Fresh Dabble public board (api.dabble.com) and ESPN rosters/injuries refetched ~2:51 PM PT; Carolina back; Slavin/Nikishin taken only as assists; McBain pts Less 0.5 excluded as verified-missing; Trenin and Tre Johnson dropped as DTD; NO per-game cap; at most one leg per team per stat type (Blaine Dec 3 ~1:20 PM PT); 1 per player; markets with a production model pmf (NBA pts/reb/ast/PRA/3PM, NHL points/SOG); exclusions from app_not_offered.json (NHL assists Less 0.5 whole type; Lauzon points Less 0.5; Slavin/Nikishin points as label mismatch); other NHL points Less 0.5 deprioritized by a 5-pt p_est penalty vs NBA props, NHL SOG, and NHL points Less 1.5 or More; ESPN pregame + start >10 min away; Active and played team last game; p_est=mean(model, two-sided no-vig); dropped model 8+ pts above or 5+ pts below market; ranked model>=80% first, then adjusted p_est, then non-lopsided.',
  limitations=['No app-side verification for any leg. Blaine must confirm each side/line/multiplier.','Jeremy Lauzon (VGK) points Less 0.5 is confirmed not offered. Remaining NHL points Less 0.5 legs are unverified-and-likely-missing. Jaccob Slavin and Alexander Nikishin public-feed points lines are excluded: the app labels them as assists.','No leg has model >= 80%. Models are raw uncalibrated production pmfs.','Same-team same-stat stacks are not allowed; same-game cross-team or cross-stat stacks remain and are correlated. Independent joint is only a diagnostic.','Lines move; re-check in app before placing.'],
  leg_type_check=LTC,legs=legs,games=list(dict.fromkeys(l['game'] for l in legs)))
with (D/'slips'/(sid+'.json')).open('x') as f: json.dump(slip,f,indent=1); f.write('\n')
def tag(l):
    t=' · **feed-only, unverified in app**'
    if l.get('nhl_points_less_05_likely_missing'): t+=' · **NHL points Less 0.5, unverified-and-likely-missing**'
    if l.get('feed_lopsided_hint'): t+=' · feed-lopsided hint'
    return t
M=[f'# Dabble 16 v6 — Dec 3',f'Built {now:%-I:%M %p} PT; board {board_t:%-I:%M %p} PT; not placed. Supersedes {OLD}. Confirm each side/line/multiplier in the app.','',
 'Rule (Blaine, ~1:20 PM PT): at most one leg per team per stat type (More/Less does not matter). Cross-stat same-team legs are allowed. No per-game cap.','',
 'Known exclusions: Jack McBain (UTA) points Less 0.5 (verified missing in the app); Jeremy Lauzon (VGK) points Less 0.5 (not offered); NHL assists Less 0.5 excluded except Slavin/Nikishin (app shows those as assists). Tre Johnson (WSH) and Yakov Trenin (MIN) dropped as DTD. Jack Eichel pts Less 1.5 and Jaccob Slavin assists Less 0.5 did not pass the model-vs-market gap filter (model 8+ points above the market). Remaining NHL points Less 0.5 legs are unverified-and-likely-missing and were used only as needed to fill 16.','']
for l in legs:
    M.append(f"- {l['player']} ({l['team']}) — {l['side'].title()} {l['line']:g} {l['stat_label']}, est {l['p_est']:.1%} (model {l['model_p']:.1%}, market {l['dabble_novig_p']:.1%}) · {l['game']} {l['start_pt']} · feed {l['dabble_decimal_at_delivery']}/{l['dabble_opp_decimal_at_delivery']}"+tag(l))
M+=['',f'NHL points Less 0.5 legs: {n05} of 16. Legs with model >= 80%: {n80}. Joint (independent): {joint:.3%} (market-only {jn:.3%}, model-only {jm:.3%})','','Backups (swap in only for a listed leg; do not swap two backups that conflict):']
for a in alts:
    extra=' · **NHL points Less 0.5, unverified-and-likely-missing**' if a.get('nhl_points_less_05_likely_missing') else ' · feed-only, unverified in app'
    conf=f"; cannot also swap in {', '.join(a['conflicts_with'])}" if a.get('conflicts_with') else ''
    M.append(f"- {a['player']} ({a['team']}) — {a['side'].title()} {a['line']:g} {a['stat_label']}, est {a['p_est']:.1%} (model {a['model_p']:.1%}) · {a['game']} {a['start_pt']}{extra} · replaces: {', '.join(a['replaces'])}{conf}")
M+=['']+LTC['md_lines']
(D/'slips'/(sid+'.md')).open('x').write('\n'.join(M)+'\n')
with open(D/'picks_log.jsonl') as f: lines=f.read().splitlines()
new=[]
for ln in lines:
    r=json.loads(ln)
    if r.get('slip_id')==OLD: r.update(superseded=True,superseded_by=sid)
    new.append(json.dumps(r))
for i,l in enumerate(legs,1):
    new.append(json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=None,line_source='api.dabble.com public feed (proxy; feed-only, unverified in app)',app_availability='unverified'+('; nhl points less 0.5 likely-missing' if l.get('nhl_points_less_05_likely_missing') else ''),model_p=l['model_p'],market_novig_p=l['dabble_novig_p'],p_est=l['p_est'],supersedes=OLD)))
(D/'picks_log.jsonl').write_text('\n'.join(new)+'\n')
fp=D/'slips'/(OLD+'.json'); o=json.load(open(fp))
o.update(cohort='archived_revision',superseded=True,superseded_by=sid,superseded_at=now.isoformat(),exclude_from_grading=True,superseded_reason='Blaine app rule Dec 3 ~1:20 PM PT: at most one leg per team per stat. v3 had three MIN points, two MIA threes, and two SEA shots. Also Slavin/Nikishin feed points are a label mismatch. Replaced by v6. Not graded (exclude_from_grading).')
json.dump(o,open(fp,'w'),indent=1); open(fp,'a').write('\n')
open(D/'slips'/(OLD+'.md'),'a').write(f"\n## SUPERSEDED\nSuperseded at {now:%-I:%M %p} PT Dec 3 by {sid}: Blaine's app rule is at most one leg per team per stat type, and Slavin/Nikishin feed points lines are assists in the app. This slip is kept for the record and is excluded from nightly grading.\n")
print(sid); print('\n'.join(M))
