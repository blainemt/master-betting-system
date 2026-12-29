import json,math
from collections import Counter
T=json.load(open('transfers.jsonl'.replace('.jsonl','.jsonl'))) if False else [json.loads(l) for l in open('transfers.jsonl')]
rows=[]; summ={}
for tag,label in (('A14','safe90stack_14leg'),('BIG44','big44_44leg')):
    r=json.load(open(f'placed_{tag}.json')); suf=r['mve'].split('-')[-1]
    for l in r['legs']: l['injury_status_at_entry']=l.pop('injury_at_entry',l['injury'])
    r.update(ticket=tag,label=label,transfer=T,user_ask="Blaine ~2:05 PM PT Nov 30: 'I added $10'; standing: 'Place as you see fit to build my account and don't place anything less than $1'",
        model_1inN=round(1/r['model_joint'],1),exp_miss=round(sum(1-l['model_p'] for l in r['legs']),3),paid_1inN=round(r['stake_allin']/r['contracts']**1 * r['contracts']/r['stake_allin']*0+ r['contracts']/r['stake_allin'],2),
        exclusions='NBA only. Excluded games: SAS@MIL, BOS@DAL, DEN@DET, NO@SAC (injury changes after the 6:11 PM PT Nov 29 model file). NFL CAR@TB excluded (v4 research-paper; 30d NFL 80-90 band 67.1% vs 84.8% predicted). NHL: no modeled leg >=80% (goals/assists unmodeled). Dropped Anthony Davis, Walker Kessler (DTD in diagnostic feed), Quentin Grimes (finger splint, 16-pt gap).')
    fn=f'/workspace/master-betting/data/real_bets/kalshi_nov30_{label}_{suf}.json'; json.dump(r,open(fn,'w'),indent=1,default=str)
    rows.append(dict(ts_pt=r['ts_pt'],source='nov30_tonight',ticket=tag,order_id=r['order_id'],market_ticker=r['mve'],n_legs=r['n_legs'],contracts=r['contracts'],fill_yes_price=r['fill_yes_price'],fee=r['fee'],stake_allin=r['stake_allin'],payout_if_win=r['payout_if_win'],posted_mult=r['posted_mult'],quoted_mult=round(1/float(1-float(r['chosen_quote']['no_bid_dollars'])),2),filled_allin_mult=r['filled_allin_mult'],allin_pct_of_posted=r['allin_pct_of_posted'],filled_pct_of_posted=r['filled_pct_of_posted'],model_joint=r['model_joint'],model_1inN=r['model_1inN'],exp_miss=r['exp_miss'],model_EV_filled=r['model_EV_filled'],legs=[l['ticker'] for l in r['legs']],games=dict(Counter(l['game'] for l in r['legs'])),fill_time_utc=r['fill_time_utc'],receipt=fn.split('master-betting/')[1],calibration='UNCALIBRATED / NOT 90/90'))
    weak=sorted(r['legs'],key=lambda l:l['model_p'])[:5]
    summ[tag]=dict(order=r['order_id'],ticker=r['mve'],games=dict(Counter(l['game'] for l in r['legs'])),weak=[(l['leg'],l['market'][5:],l['line'],l['live_ask'],l['model_p']) for l in weak],contracts=r['contracts'],yes=r['fill_yes_price'],fee=r['fee'],cost=r['cost'],allin=r['stake_allin'],payout=r['payout_if_win'],mult=r['filled_allin_mult'],posted=r['posted_mult'],pct_fill=r['filled_pct_of_posted'],pct_allin=r['allin_pct_of_posted'],model1in=r['model_1inN'],paid1in=round(r['contracts']/r['stake_allin'],2),expmiss=r['exp_miss'],ev=r['model_EV_filled'],fill_utc=r['fill_time_utc'],file=fn)
with open('/workspace/master-betting/data/real_kalshi_combos.jsonl','a') as f:
    for x in rows: f.write(json.dumps(x,default=str)+'\n')
for k,v in summ.items(): print(k,json.dumps(v,default=str))
