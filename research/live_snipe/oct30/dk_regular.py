# DK REGULAR-LINE parlay: main lines where OUR calibrated score beats the sportsbook no-vig. Only leg types whose edge held
# out of sample (moreless_2026-10-30: NBA threes Less 60-70 band hit 69.7% vs 65.0% Model; NBA assists Less 71.4% vs 64.3%).
# Raw model-minus-book gap must be <15pp (big gaps were mostly model error). One per game, up to 4 legs, rank by calibrated.
import json,math,sys
src=sys.argv[1]; a=json.load(open(src))
c=[r for r in a if r.get('injury_soft_ok') and r.get('rankable') and r['league']=='nba' and r['side']=='under' and r['stat'] in ('threes','assists')
   and r.get('book_no_vig') and r.get('calibrated') and r.get('gap') is not None and r['gap']<.15 and r['calibrated']>=r['book_no_vig']+.04]
c.sort(key=lambda r:-r['calibrated'])
legs=[];g=set()
for r in c:
    if r['event_id'] in g: continue
    legs.append(r);g.add(r['event_id'])
    if len(legs)==4: break
for r in c[:12]: print('cand',r['game'],r['player'],r['stat'],r['line'],'cal %.1f nv %.1f gap %.1f'%(r['calibrated']*100,r['book_no_vig']*100,r['gap']*100))
jm=math.prod(r['calibrated'] for r in legs); jn=math.prod(r['book_no_vig'] for r in legs)
out=dict(legs=[dict(player=r['player'],game=r['game'],start_pt=r['start_pt'],pick='Under/Less',line=r['line'],stat=r['stat'],calibrated=r['calibrated'],book_no_vig=r['book_no_vig'],raw=r['model'],gap=r['gap'],book_age_min=r.get('book_age_minutes')) for r in legs],joint_model=jm,joint_book_nv=jn,fair_mult_at_nv=1/jn,stake=2.5)
json.dump(out,open('dk_regular.json','w'),indent=1)
print('PARLAY',len(legs),'joint model %.1f%% fair mult at no-vig %.1fx'%(jm*100,1/jn))
for l in out['legs']: print('  ',l['game'],l['start_pt'],l['player'],'U',l['line'],l['stat'],'cal %.1f nv %.1f'%(l['calibrated']*100,l['book_no_vig']*100))
