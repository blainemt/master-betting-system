# After fills: write leg files + append receipts to data/real_kalshi_combos.jsonl (schema of b29 receipts), once per tag.
import json,math,os,re,datetime
ROOT='/workspace/master-betting'; import sys
G=json.load(open(sys.argv[1] if len(sys.argv)>1 else ROOT+'/research/live_snipe/c1/placed.json'))
META={'C1_alt_500x':('kalshi_C1_alt_500x_20261029','data/real_bets/kalshi_C1_alt_500x_2026-10-29_legs.json',ROOT+'/research/live_snipe/c1/legs_C1.json',
        'Alt-everything: alt prop floors + alt game lines (YES/NO sides), every leg Model >= 81% (tier >=80% only), pregame, injury-gated, NBA 28+ min. Authorized [pt317u] + 12:31-12:36 PM PT clarifications.'),
      'C2_nhl_nogoal':('kalshi_C2_nhl_nogoal_20261029','data/real_bets/kalshi_C2_nhl_nogoal_2026-10-29_legs.json',ROOT+'/research/live_snipe/c2/legs_C2.json',
        'NHL anytime-goal NO legs, Model (book no-vig P(no goal), >=2 books) >= 75%, <=4/game, <=2/team, pregame, injury-gated. Authorized [pt317u] + 12:32 PM PT.'),
      'C3_massive':('kalshi_C3_massive_20261029','data/real_bets/kalshi_C3_massive_2026-10-29_legs.json',ROOT+'/research/live_snipe/c3/legs_C3.json',
        'Massive: alt prop floors + alt game lines + NHL no-goal NO legs, every leg Model >= 80%, NBA floors NB-cross-checked >= 75%, no NHL Over-total in games with no-goal legs, pregame, injury-gated. Authorized [pt330u].')}
existing={json.loads(l).get('id') for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()}
PT=datetime.timezone(datetime.timedelta(hours=-7))
for tag,rec in G.items():
    if 'order_id' not in rec: continue
    rid,lf,src,note=META[tag]
    if rid in existing: print('already logged',rid); continue
    L=json.load(open(src)); legs=[]
    for r in L:
        k=re.search(r'-(\d+)$',r['ticker'])
        legs.append(dict(ticker=r['ticker'],event=r['event'],side=r.get('side','yes'),who=r.get('player') or r.get('who'),desc=r['desc'],game=r['game'],league=r['league'],
                         strike=(k.group(1)+'+') if (k and r.get('kind','prop')=='prop') else None,yes_ask=r['ask'],model=r['model'],honest=r.get('honest',r.get('cal')),hit_prob=r['model']))
    json.dump(dict(tag=tag,legs=legs),open(ROOT+'/'+lf,'w'),indent=1)
    placed=datetime.datetime.fromisoformat(rec['placed_at'].replace('Z','+00:00')).astimezone(PT).isoformat()
    entry=dict(id=rid,owner='Blaine',tag='real:kalshi_combo',source='c3_place' if tag=='C3_massive' else 'c1_place',venue='Kalshi',mode='mve_rfq',size=len(legs),multiplier=rec['mult'],prod_ask=rec['prod_ask'],
               yes_price=rec['yes_price'],stake=round(rec['stake'],4),cost=round(rec['cost'],4),fees=rec['fees'],contracts=rec['contracts'],max_payout=rec['contracts'],placed_at=placed,
               order_id=rec['order_id'],rfq_id=rec['rfq'],market_ticker=rec['market'],balance_after=rec['balance_after'],in_game=False,
               joint_model=math.prod(l['model'] for l in legs),joint_honest=math.prod(l['honest'] for l in legs),note=note,legs_file=lf)
    open(ROOT+'/data/real_kalshi_combos.jsonl','a').write(json.dumps(entry)+'\n'); print('logged',rid,entry['multiplier'],entry['stake'],entry['max_payout'])
