#!/usr/bin/env python3
"""Task 1 part 4: effect of the cal gap on tonight's 2 HP tickets (read-only; no ticket changes). Reproduces stored cal EV = cal_joint*filled_allin_mult."""
import json, numpy as np
D='/workspace/master-betting/research/live_snipe/dec02_hp/'
fo=json.load(open(D+'family_offsets.json')); nhl_key=[k for k in fo if k.startswith('nhl')]; print('family_offsets nhl keys:',nhl_key,{k:{a:round(b,4) for a,b in fo[k].items()} for k in nhl_key})
OFF=fo[nhl_key[0]]['off']   # mean(y-ask-fee) per Blindspots? check
HIT_ASK=-0.0467; CAL_HIT=0.0341  # from t1_reproduce.py: mean(y-ask), mean(cal_p-y), Nov6-29 NHL pts YES ask .50-.94
for tag in ('Ab','Bb'):
    d=json.load(open(D+f'placed_{tag}.json')); L=d['legs']; M=d['filled_allin_mult'] if 'filled_allin_mult' in d else None
    nh=[l for l in L if l['market']=='KXNHLPTS']; nb=[l for l in L if l['market']!='KXNHLPTS']
    print(f'\n== {tag}: {len(L)} legs ({len(nh)} NHL points YES, {len(nb)} NBA); mult {M}; stored cal EV {d["cal_EV_filled"]}, model EV {d["EV_model_p_at_fill"]}')
    cal=np.prod([l['cal_use'] for l in L]); mod=np.prod([l['model_p'] for l in L]); ask=np.prod([l['live_ask'] for l in L])
    print(f'  check: cal_joint*mult={cal*M:.4f} (stored {d["cal_EV_filled"]}); model_joint*mult={mod*M:.4f}; ask_joint*mult={ask*M:.4f}')
    print('  NHL legs: ask / model / cal / cal-ask / model-ask:',[(l['live_ask'],round(l['model_p'],3),round(l['cal_p'],3),round(l['cal_p']-l['live_ask'],3),round(l['model_p']-l['live_ask'],3)) for l in nh])
    print(f'  mean NHL cal-ask {np.mean([l["cal_p"]-l["live_ask"] for l in nh]):+.4f}  mean model-ask {np.mean([l["model_p"]-l["live_ask"] for l in nh]):+.4f}')
    def ev(f): return np.prod([f(l) if l['market']=='KXNHLPTS' else l['cal_use'] for l in L])*M
    sc={'stored cal_p':lambda l:l['cal_p'],
        'NHL = raw model_p':lambda l:l['model_p'],
        'NHL = cal_p - 3.41pt (observed mean cal-hit)':lambda l:l['cal_p']-CAL_HIT,
        'NHL = ask - 4.67pt (observed mean ask-hit, no fee)':lambda l:l['live_ask']-0.0467,
        'NHL = min(cal_p, ask-4.67pt)':lambda l:min(l['cal_p'],l['live_ask']-0.0467),
        'NHL = ask + family off (family_offsets.json)':lambda l:l['live_ask']+OFF}
    for k,f in sc.items(): print(f'  EV {k:55s} {ev(f):.3f}')
