import csv,collections,itertools,math,json
def f(x):
    try: return float(x)
    except: return None
PS={}
for x in csv.DictReader(open('pair_stats.csv')):
    if x['grp']=='kalshi': PS[x['key']]=x
def usable(x): return x and int(x['n'])>=100 and int(x['n_clusters'])>=10 and x['phi_lo'] not in('','nan') and x['phi_hi'] not in('','nan')
STRUCT_REL={'same_player_ladder_nested','same_player_same_stat_opp_side_nested','game_total_pair','same_team_ml_spread','opposite_teams_ml_spread'}
def relate(a,b):
    ka,kb=a['kind'],b['kind']
    if ka=='prop' and kb=='prop':
        if a['player']==b['player'] and a['player']: return 'same_player_diff_stat' if a['family']!=b['family'] else 'same_player_same_stat_opp_side_nested' if a['side']!=b['side'] else 'same_player_ladder_nested'
        ta,tb=a['team_side'],b['team_side']
        if ta and tb: return 'teammates' if ta==tb else 'opponents'
        return None
    if ka!='prop' and kb!='prop':
        if 'total' in(ka,kb): return 'game_total_vs_line' if ka!=kb else 'game_total_pair'
        ta,tb=a['team_side'],b['team_side']
        if ta and tb: return 'same_team_ml_spread' if ta==tb else 'opposite_teams_ml_spread'
    return None
T={x['ticket_id']:x for x in csv.DictReader(open('tickets.csv'))}
legs=collections.defaultdict(list)
for x in csv.DictReader(open('ticket_legs.csv')): legs[x['ticket_id']].append(x)
def pj(x):
    for k in ('cal_p','model_p','price'):
        v=f(x[k])
        if v: return min(max(v,0.01),0.995),k
    return None,None
out=[]
for tid,L in legs.items():
    ps=[pj(x) for x in L]; known=[p for p in ps if p[0]]
    naive=1.0
    for p,_ in known: naive*=p
    lr_mid=lr_lo=lr_hi=1.0; flags=[]; npairs=0; nused=0; nstruct=0; neg=0; pos=0
    bygame=collections.defaultdict(list)
    for x,(p,_) in zip(L,ps): bygame[x['game']].append((x,p))
    for g,v in bygame.items():
        for (a,pa),(b,pb) in itertools.combinations(v,2):
            if pa is None or pb is None: continue
            rel=relate(a,b)
            if rel is None: continue
            la,lb=sorted([f"{a['family']}_{a['side']}",f"{b['family']}_{b['side']}"])
            key=f"{a['sport']}|{rel}|{la}+{lb}"
            npairs+=1
            s=PS.get(key)
            if rel in STRUCT_REL: nstruct+=1; flags.append(f'STRUCTURAL {key}')
            if not usable(s): continue
            nused+=1
            scale=math.sqrt((1-pa)*(1-pb)/(pa*pb))
            def ratio(phi): return min(max(1+phi*scale,0.3),2.0)
            lo,hi,mid=float(s['phi_lo']),float(s['phi_hi']),float(s['phi'])
            lr_mid*=ratio(mid); lr_lo*=ratio(lo); lr_hi*=ratio(hi)
            if hi<0 and mid<=-0.05: neg+=1; flags.append(f'NEG {key} phi={mid:.2f}')
            if lo>0: pos+=1
    out.append(dict(ticket_id=tid,tag=T[tid]['tag'],placed=T[tid]['placed'][:16],n_legs=len(L),n_legs_with_p=len(known),settled=T[tid]['settled'],won=T[tid]['won'],
        naive_joint_cal=naive,adj_joint_mid=naive*lr_mid,adj_joint_lo=naive*min(lr_lo,lr_hi,lr_mid),adj_joint_hi=naive*max(lr_lo,lr_hi,lr_mid),ratio_mid=lr_mid,
        n_same_game_pairs=npairs,n_pairs_with_estimate=nused,n_structural_pairs=nstruct,n_neg_pairs=neg,n_pos_pairs=pos,
        builder_ask_joint=T[tid]['ask_joint'],builder_cal_joint=T[tid]['cal_joint'],builder_model_joint=T[tid]['model_joint'],
        legs_graded=sum(1 for x in L if x['hit']!=''),legs_missed=sum(1 for x in L if x['hit']=='0'),flags='; '.join(sorted(set(flags)))[:400]))
cols=list(out[0])
with open('ticket_joint.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=cols); w.writeheader()
    for r in out: w.writerow({k:(round(v,6) if isinstance(v,float) else v) for k,v in r.items()})
print(len(out))
fl=[r for r in out if r['n_neg_pairs'] or r['n_structural_pairs'] or r['ratio_mid']<0.95 or r['ratio_mid']>1.05]
print('tickets',len(out),'with same-game pairs',sum(1 for r in out if r['n_same_game_pairs']),'flagged',len(fl))
import statistics
print('ratio_mid distribution',sorted(round(r['ratio_mid'],3) for r in out)[::6])
print('tickets with neg pairs',sum(1 for r in out if r['n_neg_pairs']),'with structural',sum(1 for r in out if r['n_structural_pairs']))
for r in sorted(out,key=lambda r:r['ratio_mid'])[:6]+sorted(out,key=lambda r:-r['ratio_mid'])[:4]:
    print(r['tag'],r['placed'],r['n_legs'],'naive',round(r['naive_joint_cal'],6),'adj',round(r['adj_joint_mid'],6),f"[{r['adj_joint_lo']:.6f},{r['adj_joint_hi']:.6f}]",'ratio',round(r['ratio_mid'],3),'pairs',r['n_same_game_pairs'],r['n_pairs_with_estimate'],'neg',r['n_neg_pairs'],'struct',r['n_structural_pairs'],'won',r['won'],'missed',r['legs_missed'],'/',r['legs_graded'])
# realized vs expected misses
tm=sum(r['legs_missed'] for r in out if r['settled']=='True'); 
print('settled tickets',sum(1 for r in out if r['settled']=='True'),'won',sum(1 for r in out if r['won']=='True'),'graded legs',sum(r['legs_graded'] for r in out),'missed',sum(r['legs_missed'] for r in out))
