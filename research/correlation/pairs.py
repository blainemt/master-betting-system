"""Step C helpers: pair generation + clustered-bootstrap stats. Run: python3 pairs.py"""
import csv,random,math,collections,itertools,json
import numpy as np
random.seed(20261208); np.random.seed(20261208)
def f(x):
    try: return float(x)
    except: return None
L=list(csv.DictReader(open('legs.csv')))
for x in L:
    x['hit']=int(x['hit']); x['price']=f(x['price']); x['model_p']=f(x['model_p']); x['cal_p']=f(x['cal_p'])
    x['grp']='dabble' if x['source']=='dabble' else ('legacy' if x['source']=='legacy' else 'kalshi')
    x['label']=f"{x['family']}_{x['side']}"
    x['pid']=x['player']
# dedupe rungs: one per (grp,game,player,family,side) -- price nearest .85 ; ladders kept separately
by=collections.defaultdict(list)
for x in L: by[(x['grp'],x['game'],x['player'],x['family'],x['side'])].append(x)
one=[]; ladders=[]
for k,v in by.items():
    if k[2]=='' : one+=v; continue
    if len(v)>1: ladders.append(v)
    one.append(min(v,key=lambda x:(abs((x['price'] if x['price'] is not None else .85)-.85),str(x['line']))))
# drop dabble events with >2 team labels
tl=collections.defaultdict(set)
for x in one:
    if x['grp']=='dabble' and x['team']: tl[x['game']].add(x['team'])
bad={g for g,s in tl.items() if len(s)>2}
def relate(a,b):
    ka,kb=a['kind'],b['kind']
    if ka=='prop' and kb=='prop':
        if a['player']==b['player'] and a['player']!='' : return 'same_player_diff_stat' if a['family']!=b['family'] else 'same_player_same_stat_opp_side_nested'
        ta,tb=a['team_side'],b['team_side']
        if ta and tb: return 'teammates' if ta==tb else 'opponents'
        return None
    if ka!='prop' and kb!='prop':
        if 'total' in(ka,kb): return 'game_total_vs_line' if ka!=kb else 'game_total_pair'
        ta,tb=a['team_side'],b['team_side']
        if ta and tb: return 'same_team_ml_spread' if ta==tb else 'opposite_teams_ml_spread'
        return None
    return None
def rows_for(a,b,rel,cl,ctrl=False):
    la,lb=sorted([a['label'],b['label']])
    if a['label']!=la: a,b=b,a
    return dict(sport=a['sport'],grp=a['grp'],rel=('CONTROL:' if ctrl else '')+rel,la=la,lb=lb,key=f"{a['sport']}|{('CONTROL:' if ctrl else '')+rel}|{la}+{lb}",cluster=cl,
        date=max(a['date'],b['date']),a=a['hit'],b=b['hit'],pa=a['price'],pb=b['price'],ma=a['model_p'],mb=b['model_p'],fa=a['family'],fb=b['family'],sa=a['side'],sb=b['side'],ta=a['team_side'])
P=[]
games=collections.defaultdict(list)
for x in one: games[(x['grp'],x['game'])].append(x)
for (g,gm),v in games.items():
    if gm in bad: continue
    for a,b in itertools.combinations(v,2):
        rel=relate(a,b)
        if rel is None: continue
        P.append(rows_for(a,b,rel,gm))
# ladder pairs (same player same stat, different rungs)
for v in ladders:
    for a,b in itertools.combinations(v,2):
        if a['line']==b['line']: continue
        P.append(rows_for(a,b,'same_player_ladder_nested',a['game']))
# controls: same grp, sport, date, same label combos, different games
idx=collections.defaultdict(list)
for x in one:
    if x['game'] in bad: continue
    idx[(x['grp'],x['sport'],x['date'],x['label'])].append(x)
keys=collections.Counter((p['grp'],p['sport'],p['la'],p['lb']) for p in P if not p['rel'].startswith('same_player_ladder'))
for (g,sp,la,lb),n in keys.items():
    dates=sorted({k[2] for k in idx if k[0]==g and k[1]==sp})
    for d in dates:
        A=idx.get((g,sp,d,la),[]); B=idx.get((g,sp,d,lb),[])
        if not A or not B: continue
        tries=min(60,len(A)*len(B)); got=0; k=0
        while got<tries and k<tries*5:
            k+=1; a=random.choice(A); b=random.choice(B)
            if a['game']==b['game']: continue
            P.append(rows_for(a,b,'unrelated_same_date_diff_game',d,ctrl=False)); got+=1
# note: control rel = unrelated_same_date_diff_game (cluster = date)
for p in P:
    if p['rel']=='unrelated_same_date_diff_game': p['key']=f"{p['sport']}|unrelated_ctrl|{p['la']}+{p['lb']}"
import pickle; pickle.dump(P,open('pairs.pkl','wb'))
print(len(P),collections.Counter(p['rel'] for p in P))
