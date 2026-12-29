# Oct 30: draft two $1.50 Kalshi pregame combos (NOT placed). Rules from combo_rules_2026-10-30 descriptive evidence:
# Model>=93% (93-97 band hit 93.6%, 97+ 98.2%; 90-93 band only 84.2%), injury_soft_ok, game not started,
# incumbent eligibility kept (exp min>=28 NBA, |spread|<=10.5), assist floors only if >=93%, one leg/player,
# K1 = Model>=88% ranked by Model, one leg per game, 8 legs. K2 = Model>=88% ranked by Model/ask, max 2 per game, 12 legs. Kalshi ask is NOT a model input.
import json,math,sys
from datetime import datetime,timezone
src=sys.argv[1] if len(sys.argv)>1 else '/workspace/master-betting/research/loop_runs/preview_2026-10-30/preview.json'
d=json.load(open(src)); now=datetime.now(timezone.utc)
def ok(r,floor=.93):
    if r['model']<floor or not r.get('injury_soft_ok') or r.get('injury_blocked'): return False
    if datetime.fromisoformat(r['start_utc'])<=now: return False
    if r.get('league')=='nba' and (r.get('emin') or 0)<28: return False
    if r.get('spread') is not None and abs(r['spread'])>10.5: return False
    if r.get('stat')=='assists' and r['model']<.93: return False
    if not r.get('yes_ask') or r['yes_ask']>=.99: return False
    return True
pool=sorted([r for r in d['rows'] if ok(r)],key=lambda r:-r['model'])
pool88=sorted([r for r in d['rows'] if ok(r,.88)],key=lambda r:-(r['model']/r['yes_ask']))
def build(per_game,maxn,pool=pool):
    legs=[];pl=set();g={}
    for r in pool:
        if r['player'] in pl or g.get(r['event_id'],0)>=per_game: continue
        legs.append(r);pl.add(r['player']);g[r['event_id']]=g.get(r['event_id'],0)+1
        if len(legs)>=maxn: break
    pa=math.prod(r['yes_ask'] for r in legs); jm=math.prod(r['model'] for r in legs)
    return dict(n=len(legs),prod_ask=pa,posted_mult=1/pa,min_accept_mult=0.8/pa,joint_model=jm,stake=1.50,
        payout_at_posted=1.5/pa,legs=[dict(ticker=r['ticker'],event='-'.join(r['ticker'].split('-')[:2]),side='yes',player=r['player'],game=r['game'],start_pt=r['start_pt'],leg=r['strike'],model=round(r['model'],4),book_nb=r.get('book_nb'),ask=r['yes_ask'],emin=r.get('emin'),spread=r.get('spread'),quote_fetched_at=r['fetched_at']) for r in legs])
out=dict(built_at=now.isoformat(),source=src,pool=len(pool),K1=build(1,8,sorted(pool88,key=lambda r:-r['model'])),K2=build(2,12,pool88))
json.dump(out,open('/workspace/master-betting/research/live_snipe/oct30/combos_draft.json','w'),indent=1)
for k in ('K1','K2'):
    c=out[k];print(f"{k}: {c['n']} legs posted {c['posted_mult']:.2f}x joint Model {c['joint_model']*100:.1f}% payout ${c['payout_at_posted']:.2f}")
    for l in c['legs']: print('  ',l['game'],l['start_pt'],l['player'],l['leg'],f"{l['model']*100:.1f}%",f"{l['ask']*100:.0f}c")
print('pool',len(pool))
