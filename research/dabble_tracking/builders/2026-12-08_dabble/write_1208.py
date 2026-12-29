import json,math,os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
d=json.load(open('pick_1208.json')); board_t=datetime.fromtimestamp(os.path.getmtime('raw_nba.json'),PT)
LBL={'blocked-shots':'blocked shots','steals':'steals','blocks':'blocks','goals':'goals','points_rebounds_assists':'points+rebounds+assists','three-made':'3-pointers made','assists':'assists','rebounds':'rebounds','points':'points','shots':'shots on goal','assists_points_rebounds':'points+rebounds+assists'}
NOTE='feed-only, unverified in app'
log=[]
for nm in 'AB':
    P=sorted(d[nm],key=lambda x:(x['league']!='nhl',x['start_ts'],x['short'],-x['p_est'])); assert len({(x['league'],x['team'],x['stat']) for x in P})==len(P)
    for x in P: assert datetime.fromisoformat(x['start_utc'].replace('Z','+00:00'))>now, x['player']
    sid=f"2026-12-08_dabble{nm}_{now:%H%M}"
    legs=[dict(player=x['player'],team=x['team'],position=x['pos'],league=x['league'],market='PROP:player_'+x['stat'],dabble_raw_type=x['raw_type'],stat=x['stat'],stat_label=LBL.get(x['raw_type'],x['raw_type']),line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',game=x['game'],event_id=x['espn_event'],start_utc=x['start_utc'],start_pt=x['start_pt'],
        basis=x['basis'],model_p=x['model_p'],model_label=x['model_src'],dabble_novig_p=x['novig'],gap_model_minus_dabble=x['gap'],p_est=x['p_est'],probability_label='unvalidated_diagnostic',dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],
        app_availability=NOTE+('; NHL points Less 0.5 unverified-and-likely-missing' if x['likely_missing'] else ''),app_offer_verified=False,nhl_points_less_05_likely_missing=x['likely_missing'],injury_at_delivery=x['injury'],participation=x['part'],app_multiplier=None,
        dabble_board=dict(fetched_at=board_t.isoformat(),fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id'])) for x in P]
    alts=[dict(player=a['player'],team=a['team'],league=a['league'],stat=a['stat'],line=a['line'],side='less' if a['side']=='under' else 'more',p_est=a['p_est'],model_p=a['model_p'],start_pt=a['start_pt'],game=a['game'],replaces=a['replaces'][0],nhl_points_less_05_likely_missing=a['likely_missing'],app_availability=NOTE) for a in d['alts'+nm]]
    j=math.prod(l['p_est'] for l in legs)
    slip=dict(slip_id=sid,date='2026-12-08',title=f'Dec 8 Dabble slip {nm} ({len(legs)} legs; {"highest" if nm=="A" else "next-best"} p_est; feed-only, unverified in app)',size=len(legs),mode='hedge',cohort='delivered',sport='multi',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),board_fetched_at=board_t.isoformat(),
      paired_slip=f"2026-12-08_dabble{'B' if nm=='A' else 'A'}_{now:%H%M}",joint_p_est_independent=round(j,6),alternates=alts,excluded_counts=d['excluded'],
      method='Fresh api.dabble.com public board + ESPN scoreboard/rosters/injuries ~3:45 PM PT; models: NBA (nba_2026-12-08 pmf) and NHL points/SOG (nhl_2026-12-08 pmf); NFL MNF skipped (no NFL model file for Dec 8); NCAAB skipped (no NCAAB model). app_not_offered.json exclusions (NHL assists Less 0.5 type, McBain, Lauzon, etc.); NHL points Less 0.5 ranked with a 5-pt penalty; 1 leg per player across both slips; 1 per team per stat within a slip; no per-game cap; dropped model 8+ pts above or 5+ below market; ESPN active, off injury report, played team last game; games not started. ESPN/Dabble start tolerance widened to 20 min (Dabble lists MIA@IND 4:15 and CHA@TOR 4:45 vs ESPN 4:00/4:30).',
      limitations=['No leg verified in app; confirm each side/line/multiplier.','No leg has model >= 80%; models are raw uncalibrated pmfs.','Legs correlate within games; independent joint is a diagnostic only.'],legs=legs,games=list(dict.fromkeys(l['game'] for l in legs)))
    with (D/'slips'/(sid+'.json')).open('x') as f: json.dump(slip,f,indent=1); f.write('\n')
    M=[f'# Dabble slip {nm} — Dec 8',f'Built {now:%-I:%M %p} PT; board {board_t:%-I:%M %p} PT; not placed. All legs feed-only, unverified in app. {len(legs)} legs. Joint (independent) {j:.3%}.','']
    for l in legs: M.append(f"- {l['player']} ({l['team']}) — {l['side'].title()} {l['line']:g} {l['stat_label']}, {('est %.1f%% (model %.1f%%, no-vig %.1f%%)'%(l['p_est']*100,l['model_p']*100,l['dabble_novig_p']*100)) if l['model_p'] is not None else ('no-vig %.1f%% (no model)'%(l['dabble_novig_p']*100))} · {l['game']} {l['start_pt']}"+(' · **NHL points Less 0.5, likely missing**' if l['nhl_points_less_05_likely_missing'] else ''))
    M+=['','Backups:']+[f"- {a['player']} ({a['team']}) — {a['side'].title()} {a['line']:g} {a['stat']}, {('est %.1f%%'%(a['p_est']*100))}{(' model %.1f%%'%(a['model_p']*100)) if a['model_p'] is not None else ' (no-vig only)'} · {a['start_pt']} · replaces {a['replaces']}" for a in alts]
    M+=['','Skipped: no NFL games today; no-model legs use no-vig only.']
    (D/'slips'/(sid+'.md')).open('x').write('\n'.join(M)+'\n')
    for i,l in enumerate(legs,1): log.append(json.dumps(dict(frozen_at=now.isoformat(),slip_id=sid,leg=i,sport=l['league'],game=l['game'],start_pt=l['start_pt'],start_utc=l['start_utc'],player=l['player'],team=l['team'],market=l['stat'],side=l['side'],line=l['line'],multiplier=None,line_source='api.dabble.com public feed (feed-only, unverified in app)',model_p=l['model_p'],market_novig_p=l['dabble_novig_p'],p_est=l['p_est'])))
    print(sid,len(legs))
open(D/'picks_log.jsonl','a').write('\n'.join(log)+'\n')
