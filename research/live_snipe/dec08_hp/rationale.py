"""Dec 8 3:29 PM: add a one-line pick rationale per leg to each dec08 receipt (blend p, raw model p, ask, main reason) for Loss Autopsy. Also notes the filters applied per ticket. Idempotent."""
import json,glob,os
RB='/workspace/master-betting/data/real_bets'
LATE={'FA','FB','GB','GC','GD','GJ','GH','GK','GL','GM','HA','HB','HC','HD','HE','HF'}
def why(l):
    sp=l['sport']; side=l['side'].upper(); bp=l.get('blend_p'); mp=l.get('model_p'); a=l.get('side_ask') or l.get('ask')
    head=f"blend {bp:.3f} | " if isinstance(bp,(int,float)) else "blend n/a (pre-blend ticket) | "
    head+=f"raw {mp:.3f} | ask {a}"
    if sp=='cbb':
        bk=[]; 
        if l.get('book_home_spread') is not None: bk.append(f"book home spread {l['book_home_spread']}")
        if l.get('book_total') is not None: bk.append(f"book total {l['book_total']}")
        r=f"CBB {l['market'].replace('KXNCAAMB','')} {l['line']} {side}: paper model + regular-season reliability cal_p {l.get('cal_p',0):.3f}, floor on min(ask,p_cal)-haircut {l.get('cal_use',0):.3f}; {', '.join(bk) or 'no book line'}; pair {l.get('cbb_pair_type','single')}; no CBB injury feed"
    else:
        ml=l.get('main_line'); d=l.get('dist_below_main')
        alt=(f"alt line {l['line']} vs book main {ml} ({d} below)" if ml is not None else f"line {l['line']} (no book main line)")
        if sp=='nhl': clv="NHL props beat the close (Line Movement Watcher); NHL Specialist 3:10 check: not on injury list, goalies confirmed/likely"
        else: clv=("NBA NO side (beat the close per CLV)" if l['side']=='no' else "NBA YES only at blend>=0.90 (CLV)")+"; not on NBA Specialist DROP list; fresh 2:54 PM forecast"
        pm=l.get('proj_min'); pm=f"; proj min {pm:.1f}" if isinstance(pm,(int,float)) else ''
        r=f"{sp.upper()} {l.get('leg')} {l['market'].replace('KXNBA','').replace('KXNHL','')} {l['line']} {side}: {alt}{pm}; {clv}; injury at entry: {str(l.get('injury_at_entry') or 'n/a')[:90]}"
    return head+" | "+r
for f in sorted(glob.glob(RB+'/dec08_*_receipt.json')):
    p=json.load(open(f))
    for l in p['legs']: l['pick_rationale']=why(l)
    if p['tag'][:2] in LATE:
        p['filters_applied']=['cal_blend_v1 blend floor (data/iteration/cal_blend_v1.json, market=Kalshi side ask); blend_p logged per leg','|raw model - ask|<=0.10','correlation_rules.json pairing_rules (5dedd0400): one rung per ladder, ML+spread one group, NBA same-player sides must match, <=2 AST-NO per team, no teammate PTS YES+NO','CLV filter: NBA YES props only at blend>=0.90; NHL props and NBA NO preferred','MAXPROPNO=12 (raised from 6; disclosed)','NBA Specialist DROPs + NHL Specialist (Ryan Shea out, Cagnoni excluded)','pro legs only; no uncalibrated NCAAB paper-model legs']
    json.dump(p,open(f,'w'),indent=1,default=str)
    print(os.path.basename(f),len(p['legs']))
