import json,math,os
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); R='/workspace/master-betting'
F=json.load(open('final.json')); L=sorted(F['legs'],key=lambda l:(l['start_utc'],l['game']))
jp=math.prod(l['p_est'] for l in L); jm=math.prod(l['market_p'] for l in L); jd=math.prod(l['dabble_novig_p'] for l in L)
mp=math.prod(l['inferred_multiplier'] for l in L)
pay=json.load(open(R+'/data/dabble_payouts.json'))['hedge']['16']
doc=dict(slip_id='2026-11-13_delivered16',date='2026-11-13',title='Nov 13 Dabble 16 — speculative max-hit slip (all sports pooled)',size=16,mode='hedge',
 cohort='delivered',replaces_slip_id=None,speculative=True,placed_status='NOT placed by assistant — Blaine places if he chooses',
 delivered_at=datetime.now(PT).isoformat(),board_fetched_at=F['board_fetched_at'],
 probability_status='SPECULATIVE / UNCERTIFIED. cal_blend_v1 live=False; no certified registry rows. 10 of 16 legs are market-only (no model pmf for NHL goals, NBA steals, CFB pass TDs). p_est = mean(model, market_mean) for model legs, else market_mean (Dabble-only legs -1pt). Joint = independence product.',
 joint_p_est_independent=round(jp,6),market_implied_joint_independent=round(jm,6),dabble_novig_joint_independent=round(jd,6),
 payout_table_hedge16=pay,payout_implied_p_standard=1/pay['0'],inferred_multiplier_product=mp,inferred_full_hit_payout=round(pay['0']*mp,2),
 method='research/live_snipe/nov13_dabble16/{fetch,fetch_aux,cands,pool,select16,nhl_check,nba_check,finalize,write_slip}.py; today-PT pregame Dabble main-line props (NBA, NHL, CFB, CBB pooled; no NFL today); model legs need gap<8pt vs Dabble no-vig and Kalshi mid (rule d239536d) and model>=market-5; market-only legs need Kalshi/Dabble agreement <8pt where both exist; ESPN-injury clean; NO excluded (new Outs after model build); <=2 legs/game (other team+stat), NHL <=3/game <=2/team; greedy by p_est. Manual: Quenton Jackson (IND DTD teammates, 4/8 recent) -> Bridges; Katin Houser (Less 1.5 pass TD hit 3/8 recent, market-only) dropped; Jasen Lopez (market-only More) -> Brook Lopez (model+Kalshi).',
 limitations=[
  'Dabble app shields almost certainly apply: board prices imply inferred ~0.5x on the six NHL Less 0.5 goals legs and 0.6-0.7x on the rest (low-confidence inferred bands); if multiplicative, full-hit payout is ~%.1fx not %dx. Ask Blaine for a betslip screenshot.'%(pay['0']*mp,pay['0']),
  'Six NHL legs from only two games (3 per game): Less-goals legs are positively correlated with each other (low-scoring game helps all), so independence product slightly understates; a blowout/high-scoring game hurts all three.',
  'NHL lineups/goalies unconfirmed at build (morning skate); Schaefer (12 GP of 23) and Gatcomb/Dowd/Sasson are depth forwards — scratch = void (slip drops to 15 legs, 2500x table).',
  'ESPN DTD teammates can raise usage: IND Nesmith/McConnell (vs Bridges opp), SA Fox/Vassell (Harper), MIA Klay/Larsson (Mitchell), ORL da Silva/Cain (Bane), OKC Ajay Mitchell. Recheck ~30 min before 4 PM PT.',
  'Davion Mitchell Less 2.5 threes hit only 4/8 in recent games despite model 67%; Brook Lopez model is 7.2-7.8pt above markets (just under the 8pt rule).',
  'CFB Isaac Wilson pass TDs is market-only from a single book (Dabble); no ESPN CFB injury feed available.'],
 legs=L)
p=R+'/research/dabble_tracking/slips/2026-11-13_delivered16'
assert not os.path.exists(p+'.json')
json.dump(doc,open(p+'.json','w'),indent=1)
md=[f"# {doc['title']}",f"Delivered {doc['delivered_at']} · board {doc['board_fetched_at']} · NOT placed by assistant","",doc['probability_status'],""]
g=None
for l in L:
    if l['game']!=g:
        g=l['game']; md+=["",f"**{g} — {l['start_pt']}** (ESPN {l['event_id']})"]
    mo='model(spec) %.0f%%'%(100*l['model_p']) if l['model_p'] is not None else 'market-only'
    k=' · Kalshi %.1f%%'%(100*l['kalshi_mid_p']) if l['kalshi_mid_p'] is not None else ''
    md.append(f"- {l['player']} ({l['team'] or 'Colorado'}) {l['side'].title()} {l['line']:g} {l['market'].split('player_')[1]} — Dabble no-vig {100*l['dabble_novig_p']:.1f}%{k} · {mo} · est {100*l['p_est']:.1f}% · Dabble {l['dabble_decimal_at_delivery']} (inferred {l['inferred_multiplier']}x, unverified)")
md+=["",f"Joint est (independence, SPECULATIVE): {100*jp:.3f}% · market-only joint {100*jm:.3f}% · Dabble-no-vig joint {100*jd:.3f}%",
     f"Payout: 16-pick hedge {pay['0']}x full hit (payout-implied {100/pay['0']:.2f}%); inferred shields would cut to ~{pay['0']*mp:.1f}x (unverified).","","Limitations:"]+["- "+x for x in doc['limitations']]
open(p+'.md','w').write('\n'.join(md)+'\n'); print(p)
