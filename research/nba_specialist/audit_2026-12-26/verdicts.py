#!/usr/bin/env python3
"""KEEP / DROP / SWAP verdicts for Dec 26 NBA candidate legs (read-only inputs)."""
import json, os, collections
HERE=os.path.dirname(os.path.abspath(__file__)); DATE='2026-12-26'
FLD=HERE+f'/../forward_logger/logs/{DATE}/'
A=json.load(open(HERE+'/audit_legs.json'))
LAD=[json.loads(x) for x in open(FLD+'ladder.jsonl')]
INJ=[json.loads(x) for x in open(FLD+'injuries.jsonl')]
off={r['player_norm']:r['status'] for r in INJ if r['source']=='nba_official_pdf'}
TIPPED={'26DEC26CHAATL':'CHA@ATL','26DEC26PORWAS':'POR@WSH'}
LBL={'player_points':'PTS','player_rebounds':'REB','player_assists':'AST','player_threes':'3PT'}
CTX={'DET':'DET without Cade Cunningham + Jalen Duren (OUT): usage/rebound share up for DET starters',
     'CHI':'CHI without Patrick Williams (OUT, flipped DTD->OUT at 11:15) + Jalen Smith; Caleb Wilson/Essengue probable',
     'ORL':'ORL without Banchero + Franz Wagner (OUT): usage up for Bane/Suggs/Vucevic/Carter/da Silva',
     'TOR':'TOR without Kawhi + Barnes (OUT); Poeltl + Battle Q',
     'DAL':'DAL without Kyrie, P.J. Washington, Lively (OUT); Lawal doubtful',
     'PHX':'PHX without Brooks, Mark Williams (OUT); Gillespie Q',
     'LAC':'LAC without Beal + Garland (OUT); MEM -9.5 road favorite: blowout/garbage-time risk',
     'MEM':'MEM -9.5 favorite: blowout risk trims starter minutes (helps NO, hurts YES)',
     'UTAH':'UTAH Markkanen + Nurkic Q (both expected starters)',
     'IND':'IND without Haliburton (long-term OUT)','NO':'NO healthy core; Mathurin/Matkovic cleared','BKN':'BKN without Traore'}
def legname(r):
    return f"{r['player']} {LBL.get(r['market'],r['market'])} {r['threshold']}+ {r['side'].upper()}"
def alt_rung(r):
    best=None
    for x in LAD:
        if x['player']!=r['player'] or x['market']!=r['market'] or x['side']!='no' or x['ask'] is None: continue
        if x['threshold']<=(r['threshold'] or 0) or not (0.85<=x['ask']<=0.95): continue
        if x['raw_model_p'] is None or abs(x['raw_model_p']-x['ask'])>0.10: continue
        if x['hist_miss_rate'] is None or x['hist_miss_rate']>0.10: continue
        if best is None or x['threshold']<best['threshold']: best=x
    if not best: return None
    cal=f", cal {best['cal_p']:.2f}" if best['cal_p'] is not None else ''
    return f"{LBL.get(best['market'])} {best['threshold']}+ NO @ {best['ask']:.2f} (raw {best['raw_model_p']:.2f}{cal}, hist miss {best['hist_miss_rate']:.0%})"
out=[]
for r in A:
    lad='now_ask' in r
    ask=r.get('now_ask') if lad else r.get('filled_side_ask_at_placement') or r.get('pool_ask')
    raw=r.get('now_raw_model_p'); cl,cp,cf=r.get('now_cal_p'),r.get('pool_cal'),r.get('filled_cal_at_placement')
    g=TIPPED.get(r['game'],r['game'])
    reasons,verdict,swap=[], 'KEEP',''
    gaps={'raw':(raw-ask) if raw is not None and ask is not None else None,
          'cal_logger':(cl-ask) if cl is not None and ask is not None else None,
          'cal_pool':(cp-ask) if cp is not None and ask is not None else None}
    big=[k for k,v in gaps.items() if v is not None and abs(v)>0.10]
    soft=[]
    if 'cal_pool' in big and gaps['cal_logger'] is not None and abs(gaps['cal_logger'])<=0.05 and 'raw' not in big:
        big.remove('cal_pool'); soft.append('cal_pool')
    ost=off.get((r['player'] or '').lower().replace('.','').replace("'",''), None)
    if ost is None:
        for k,vv in off.items():
            if k.split()[-1:]==(r['player'] or '').lower().split()[-1:] and k[:3]==(r['player'] or '').lower()[:3]: ost=vv
    if r['game'] in TIPPED:
        verdict='N/A (tipped)'; reasons.append(f'{g} tipped before audit; no pregame action possible')
    else:
        if ost in ('OUT','DOUBTFUL'):
            verdict='DROP'; reasons.append(f'player {ost} on 12:45 PM PT official report')
        elif ost=='QUESTIONABLE':
            reasons.append('player QUESTIONABLE (official 12:45 PM PT): DNP settles scalar; recheck ~3:45 PM PT report')
        if big:
            verdict='DROP'; reasons.append('>10-pt model-vs-market gap ('+', '.join(f"{k} {gaps[k]*100:+.0f}" for k in big)+' pts)')
            if r['side']=='no' and r['market'] in LBL:
                s=alt_rung(r)
                if s: verdict='SWAP'; swap=s
        if soft: reasons.append(f"pool family-shrink cal {cp:.2f} {gaps['cal_pool']*100:+.0f} vs ask but logger cal {cl:.2f} agrees ({gaps['cal_logger']*100:+.0f}); method difference")
        if r.get('now_flag_drop_lowalt_yes_miss15'):
            verdict='DROP'; reasons.append(f"low-alt-YES drop flag (hist miss {r['now_hist_miss_rate']:.0%}, n={r['now_hist_n']})")
        if lad and r.get('now_bid') is not None and ask is not None and ask-r['now_bid']>=0.10:
            verdict='DROP'; reasons.append(f"wide quote (bid {r['now_bid']:.2f}/ask {ask:.2f})")
        cur=cl if cl is not None else (cp if cp is not None else cf)
        if cur is not None and cur<0.80 and verdict=='KEEP':
            verdict='DROP'; reasons.append(f'current cal p {cur:.3f} under 80% leg floor')
        if r['team'] in CTX: reasons.append(CTX[r['team']])
        pim=r.get('now_p_if_mate_out')
        if r.get('now_has_qdtd_teammate') and pim:
            vals={k:v for k,v in (pim.items() if isinstance(pim,dict) else [('mate',pim)]) if isinstance(v,(int,float))}
            if vals:
                mk,mv=min(vals.items(),key=lambda kv:kv[1]); rec_w=f"if {mk} sits: p {mv:.2f}"
                reasons.append(rec_w)
                if verdict=='KEEP' and ask is not None and mv<ask-0.05: reasons.append('WATCH: leg loses edge if mate ruled out')
        if r.get('now_flag_trap_miss_gt15'): reasons.append(f"trap flag hist miss {r['now_hist_miss_rate']:.0%} (n={r['now_hist_n']})")
        if r.get('now_model_below_ask'): reasons.append('model_below_ask')
    rec=dict(r); rec.update({'game_n':g,'leg':legname(r),'ask_used':ask,'gaps':gaps,'big_gap':bool(big),'big_gap_sources':big,
        'official_status':ost,'verdict':verdict,'swap_to':swap,'reasons':'; '.join(reasons),'on_ladder':lad})
    out.append(rec)
json.dump(out,open(HERE+'/audit_legs_verdicts.json','w'),indent=1)
print(collections.Counter(r['verdict'] for r in out))
print('pool',collections.Counter(r['verdict'] for r in out if r['in_pool']))
print('filled',collections.Counter(r['verdict'] for r in out if r['filled_tickets']))
print(collections.Counter((r['game_n'],r['verdict']) for r in out))
print('big gaps',sum(r['big_gap'] for r in out))
for r in out:
    if r['verdict'] in ('DROP','SWAP') or r['big_gap']:
        print('|',r['verdict'],r['game_n'],r['leg'],'ask',r['ask_used'],'raw',r.get('now_raw_model_p'),'cl',r.get('now_cal_p'),'cp',r.get('pool_cal'),'h',r.get('now_hist_miss_rate'),r.get('now_hist_n'),'F:',r['filled_tickets'],'| swap:',r['swap_to'],'|',r['reasons'][:230])
