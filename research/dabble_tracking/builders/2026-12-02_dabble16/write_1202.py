import json,math,os
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
ROOT=Path('/workspace/master-betting'); D=ROOT/'research/dabble_tracking'
d=json.load(open('pick.json')); LTC=json.load(open('legtype_check.json')); pick=sorted(d['pick'],key=lambda x:(x['start_ts'],x['short'],-x['p_est']))
assert len(pick)==16
part=json.load(open('participation.json')); nhl={o['player']:o for o in json.load(open('nhl_assist_model.json'))}
for x in pick:
    s=datetime.fromisoformat(x['start_utc'].replace('Z','+00:00'))
    assert s>now+timedelta(minutes=10) and s.astimezone(PT).date()==now.date(), x['player']
    ok=part[x['player']]['played_team_last'] if x['league']=='nba' else nhl[x['player']]['played_last']
    assert ok, x['player']
board_t=datetime.fromtimestamp(os.path.getmtime('raw_nba.json'),PT)
inj={lg:json.load(open(f'inj_{lg}.json')).get('timestamp') for lg in ('nba','nhl','nfl')}
sid='2026-12-02_dabble16_'+now.strftime('%H%M')
LBL={'three-made':'3-pointers made','assists':'assists','rebounds':'rebounds'}
legs=[]
for x in pick:
    lastchk=(f"played team's last game ({part[x['player']]['team_last_game_utc']} UTC) per ESPN gamelog" if x['league']=='nba' else f"played team's last game ({nhl[x['player']]['team_last_game']}) per NHL box score")
    legs.append(dict(player=x['player'],team=x['team'],position=x['pos'],league=x['league'],market='PROP:player_'+x['stat'],dabble_raw_type=x['raw_type'],stat=x['stat'],stat_label=LBL.get(x['raw_type'],x['raw_type']),line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',game=x['game'],event_id=x['espn_event'],start_utc=x['start_utc'],start_pt=x['start_pt'],
      model_p=x['model_p'],model_label=x['model_src'],gap_model_minus_dabble=x['gap'],dabble_novig_p=x['novig'],p_est=x['p_est'],p_est_rule='mean of model P(side) and Dabble public-board two-sided no-vig',probability_label='unvalidated_diagnostic',
      dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],overround=x['overround'],
      dabble_board=dict(status='on (public api.dabble.com feed)',fetched_at=board_t.isoformat(),price_last_changed=x['updated'],fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id'],detail='Public feed line; US app availability of this side and multiplier UNVERIFIED'),
      injury_at_delivery=x['injury'],injury_comment=x['injury_comment'],injury_source=f"ESPN {x['league'].upper()} injuries {inj.get(x['league'])}, ESPN roster, {lastchk}",app_multiplier=None,shield=None,app_offer=None,family=x['family']))
joint=math.prod(l['p_est'] for l in legs); jn=math.prod(l['dabble_novig_p'] for l in legs); jm=math.prod(l['model_p'] for l in legs)
alts=[dict(player=a['player'],team=a['team'],league=a['league'],stat=a['stat'],stat_label=LBL.get(a['raw_type'],a['raw_type']),line=a['line'],side='less' if a['side']=='under' else 'more',p_est=a['p_est'],model_p=a['model_p'],novig=a['novig'],game=a['game'],start_pt=a['start_pt'],start_utc=a['start_utc'],app_multiplier=None) for a in [a for a in d['alts'] if a['player']!='Pavel Dorofeyev'][:6]]
slip=dict(slip_id=sid,date=now.date().isoformat(),title='Dec 2 Dabble 16 — 10 NBA 3-pointers + 6 NHL assists Less 0.5 (public-feed lines; app side unverified)',size=16,mode='hedge',cohort='delivered',sport='multi',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),board_fetched_at=board_t.isoformat(),injury_fetched_at=inj,
  probability_status='UNVALIDATED vs real Dabble app; p_est = mean(model, market no-vig). NBA model = raw production pmf (not calibrated); NHL assist model walk-forward calibrated.',
  app_multiplier_product=None,app_payout_rule='Product of per-side modifiers only; total payout also needs app base payout and current terms.',
  joint_p_est_independent=round(joint,6),dabble_novig_joint_independent=round(jn,6),joint_model_only_independent=round(jm,6),alternates=alts,excluded_counts=d['excluded'],
  method='Fresh Dabble public board (api.dabble.com) ~11:00 AM PT; main markets only (NBA pts/reb/ast/combos/3PM; NHL SOG/points/assists; NFL yds/rec/ATD-yes); ESPN pregame state + start >10 min away; ESPN roster/injury Active and played in team last game; required a model cross-check; p_est=mean(model, two-sided no-vig); dropped model 8+ pts above or 5+ pts below market; max 2 per game, 2 per team, 1 per player.',
  limitations=['No verified app-side observation for any leg: Blaine must confirm each side/line is offered in the Dabble app and read the multiplier.','NBA model = raw production pmf (uncalibrated); NHL assist model is a shrunk Poisson/zero-rate blend from 2026-27 box scores (thru Dec 1). Estimates are diagnostics, not validated probabilities.','Independence product ignores same-game correlation (7 games carry 2 legs).','Two market types only: 10 NBA 3-pointers-made legs and 6 NHL assists Less 0.5 legs. Legs within each market type share model risk, so their misses are not independent; the independent joint probability is a diagnostic only.','NBA threes More 0.5 is 0-3 cumulative (n<30, not flagged); today has 2 such legs (Burries, Risacher). Dylan Harper excluded: did not play SA last game (Nov 30).','Lines move; re-check in app before placing.'],
  leg_type_check=LTC,
  legs=legs,games=list(dict.fromkeys(l['game'] for l in legs)))
with (D/'slips'/(sid+'.json')).open('x') as f: json.dump(slip,f,indent=1); f.write('\n')
M=[f'# Dabble 16 — Dec 2',f'Built {now:%-I:%M %p} PT; board {board_t:%-I:%M %p} PT; not placed. Public-feed lines; confirm each side/line/multiplier in the app.','']
for l in legs: M.append(f"- {l['player']} ({l['team']}) — {l['side'].title()} {l['line']:g} {l['stat_label']}, est {l['p_est']:.1%} (model {l['model_p']:.1%}, market {l['dabble_novig_p']:.1%}) · {l['game']} {l['start_pt']} · feed decimal {l['dabble_decimal_at_delivery']}")
M+=['',f'Joint (independent): {joint:.3%} (market-only {jn:.3%}, model-only {jm:.3%})','','Backups (replace within the same game/team caps):']
for a in alts: M.append(f"- {a['player']} ({a['team']}) — {a['side'].title()} {a['line']:g} {a['stat_label']}, est {a['p_est']:.1%} · {a['game']} {a['start_pt']}")
M+=['']+LTC['md_lines']
(D/'slips'/(sid+'.md')).open('x').write('\n'.join(M)+'\n')
with open(D/'picks_log.jsonl','a') as f:
    for i,l in enumerate(legs,1):
        f.write(json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=None,line_source='api.dabble.com public feed (proxy; app side unverified)',model_p=l['model_p'],market_novig_p=l['dabble_novig_p'],p_est=l['p_est']))+'\n')
print(sid); print('\n'.join(M))
