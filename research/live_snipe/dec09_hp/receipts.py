"""copy placed_Q*.json into data/real_bets/dec08_*_receipt.json and append LEDGER rows (idempotent)."""
import json,glob,os,math
D='/workspace/master-betting/research/live_snipe/dec08_hp'; RB='/workspace/master-betting/data/real_bets'; LED='/workspace/master-betting/research/bankroll_scaling/LEDGER.md'
led=open(LED).read()
def pol(l):
    a=float(l.get('side_ask') or l['ask']); lg=l['sport']; sd=l['side']
    if lg=='nba': return a*0.973 if sd=='yes' else a-0.015
    if lg=='nhl': return a-0.105 if (sd=='no' and a>=0.90) else a-0.015
    return a
rows=[]
for f in sorted(glob.glob(D+'/placed_*.json')):
    p=json.load(open(f)); tag=p['tag']; oid=p['order_id']
    mf=p.get('model_floor'); tm=p.get('target_multiple'); L=p['legs']
    name=f"dec08_{tag}_{int(round((mf or 0)*100))}pct_{tm}x" if tag!='QDa' else 'dec08_QDa_mistake_2leg'
    out=os.path.join(RB,name+'_receipt.json')
    m=p['filled_allin_mult']; pj=math.prod(pol(l) for l in L); a1=math.prod(max(0.01,float(l.get('side_ask') or l['ask'])-0.01) for l in L)
    pg=max(__import__('collections').Counter(l['game'] for l in L).values())
    gl=__import__('collections').Counter(l['game'] for l in L); nmg=sum(1 for v in gl.values() if v>=2); pjD=pj/(1.5**nmg)
    nhl90=sum(1 for l in L if 'KXNHLPTS' in str(l.get('ticker')) and l.get('side')=='no' and float(l.get('side_ask') or l['ask'])>=0.90)
    p['evs_dec03']=dict(same_game_band=dict(legs_per_game_max=max(gl.values()),legs_per_game_min=min(gl.values()),games=len(gl),games_over_6_legs=sum(1 for v in gl.values() if v>6),D1p5_per_multi_leg_game_joint=pjD,D1p5_ev=pjD*m,note='crude: policy joint divided by 1.5 per game with >=2 legs'),nhl_points_no_ge_090_legs=nhl90,outside_nhl_090_rule=bool(nhl90),policy_joint=pj,joint_ask_minus_001=a1,ev_policy=pj*m,ev_ask_minus_001=a1*m,max_legs_one_game=pg,outside_risk_gate=any(float(l.get('side_ask') or l['ask'])<0.825 for l in L))
    p['forced_attempt']=any(l['sport']=='cbb' for l in L); p['uncalibrated_ncaab_paper_model']=any(l['sport']=='cbb' for l in L); p['cell']=f"{tm}x@{int(round((mf or 0)*100))}%"; p['cell_credit']=bool(tm and m>=0.70*float(tm)); p['label_dec04']=('forced_attempt; NCAAB legs from UNCALIBRATED paper model' if p['uncalibrated_ncaab_paper_model'] else 'calibrated pro legs (cal_blend_v1)')+('' if p['cell_credit'] else '; under_target (no cell credit)')
    json.dump(p,open(out,'w'),indent=1,default=str)
    if oid not in led:
        rows.append(f"- {tag} {oid} [{p['cell']}; {p['label_dec04']}]: floor {mf} target {tm}x, {len(L)} legs ({dict(__import__('collections').Counter(l['sport'] for l in L))}), {m}x filled ({p.get('filled_pct_of_posted')} of posted {p.get('posted_mult')}), stake ${p['stake_allin']}, pays ${p['contracts']}; joint policy {pj:.5f} / ask-.01 {a1:.5f}; EV policy {pj*m:.3f}; max legs one game {pg}; outside risk gate (ask<.825): {p['evs_dec03']['outside_risk_gate']}; cash after {p.get('cash_after')}"+(" ; MISTAKE: 2-leg 1.35x mislabeled 80%/250x, not a ladder attempt" if tag=='QDa' else '') + (" ; placed by the 10:04 routine (separate placer), 15 NHL NO legs at ask>=.90 violate policy; counted separately, outside the NHL 0.90 rule" if tag=='Bd' else ''))
    print(name, oid)
if rows:
    open(LED,'a').write("\n## 2026-12-08 Dec 8 floor-test tickets (Bet Placer, dec08_hp; forced attempts, NCAAB legs uncalibrated paper model, corrected EV < 1)\n"+"\n".join(rows)+"\n")
