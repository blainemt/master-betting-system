#!/usr/bin/env python3
import json, collections
HERE='/workspace/master-betting/research/nba_specialist/audit_2026-12-26/'
FLD=HERE+'../forward_logger/logs/2026-12-26/'
V=json.load(open(HERE+'audit_legs_verdicts.json'))
print('BIG GAPS')
for r in V:
    if r['big_gap']: print(r['verdict'],r['game_n'],r['leg'],'ask',r['ask_used'],'raw',r.get('now_raw_model_p'),'cl',r.get('now_cal_p'),'cp',r.get('pool_cal'),'h',r.get('now_hist_miss_rate'),r.get('now_hist_n'),'hm',r.get('now_hist_mean'),'pm',r.get('pred_1245_mean'),'min',r.get('now_proj_min'),'st',r.get('now_starter_status'),'F',r['filled_tickets'],'SW',r['swap_to'])
rs=collections.Counter()
for r in V:
    if r['verdict']=='DROP':
        x=r['reasons']
        rs['gap' if '>10-pt' in x else 'lowalt' if 'low-alt' in x else 'wide' if 'wide' in x else 'floor' if 'floor' in x else 'official OUT' if 'official report' in x else 'other']+=1
print('drop reasons',rs)
print('filled DROP/SWAP legs:')
for r in V:
    if r['filled_tickets'] and r['verdict'] in('DROP','SWAP'): print(' ',r['verdict'],r['game_n'],r['leg'],r['ask_used'],r.get('now_cal_p'),r['filled_tickets'].count(',')+1,'tix')
print('official OUT/Q in candidates', [(r['leg'],r['official_status']) for r in V if r['official_status'] and r['verdict']!='N/A (tipped)'])
print('watch', [r['leg'] for r in V if 'WATCH' in r['reasons']])
L=[json.loads(x) for x in open(FLD+'ladder.jsonl')]
print('bands',collections.Counter(r['price_band'] for r in L), 'sides',collections.Counter(r['side'] for r in L))
print('lowalt',sum(bool(r['is_low_alt_yes']) for r in L),'flag',sum(bool(r['flag_drop_lowalt_yes_miss15']) for r in L), collections.Counter(r['game'] for r in L if r['flag_drop_lowalt_yes_miss15']))
print('blend40',sum(bool(r.get('blend40_used_hist')) for r in L),'mba',sum(bool(r['model_below_ask']) for r in L),'rba',sum(bool(r['raw_below_ask']) for r in L),'trap',sum(bool(r['flag_trap_miss_gt15']) for r in L))
print('cal nonnull',sum(r['cal_p'] is not None for r in L),'unmodeled',collections.Counter(r['unmodeled_reason'] for r in L))
g=[r for r in L if r['raw_model_p'] is not None and r['ask'] is not None and abs(r['raw_model_p']-r['ask'])>0.10]
print('raw gap>10',len(g),'above',sum(r['raw_model_p']>r['ask'] for r in g))
g2=[r for r in L if r['cal_p'] is not None and r['ask'] is not None and abs(r['cal_p']-r['ask'])>0.10]
print('cal gap>10',len(g2),[(r['player'],r['market'],r['threshold'],r['side'],r['ask'],r['bid'],r['cal_p']) for r in g2[:10]])
print('qdtd legs',sum(bool(r['has_qdtd_teammate']) for r in L))
C=[json.loads(x) for x in open(FLD+'cond_proj.jsonl')]
print('cond mates',collections.Counter(c.get('mate') or c.get('teammate') for c in C))
print(list(C[0].keys()))
for mate in set(c.get('mate') or c.get('teammate') for c in C):
    top=sorted([c for c in C if (c.get('mate') or c.get('teammate'))==mate and c.get('market')=='player_points'],key=lambda c:-(c['mean_if_out']-c['mean_base']))[:4]
    print(mate,[(c['player'],round(c['mean_base'],1),round(c['mean_if_out'],1)) for c in top])
