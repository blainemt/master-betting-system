import sys,json,math,numpy as np,itertools
sys.dont_write_bytecode=True;sys.path.insert(0,'/workspace/master-betting')
from models.sport_priors.team_scores import score_samples
from scipy.optimize import milp,Bounds,LinearConstraint
art=json.load(open('/workspace/master-betting/research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'))
F=json.load(open('game_forecasts.json'))
R=[r for r in json.load(open('scored.json')) if r['eligible']]
S={}
def ind(r):
    mk=r['sport']+':'+r['event_id']
    if mk not in S:S[mk]=score_samples([F[mk]['home_mean'],F[mk]['away_mean']],art[r['sport']])
    s=S[mk];h,a=r['game'].split(' @ ')[1],r['game'].split(' @ ')[0];L=r['line'] or 0;m=r['market']
    if m=='TOTAL':return s.sum(1)>L
    if m=='TEAM_TOTAL':return s[:,0 if r['team']==h else 1]>L
    d=s[:,0]-s[:,1]
    if r['team']==a:d=-d
    return d>(L if m=='SPREAD' else 0)
V=[ind(r).astype(float) for r in R]
n=len(R);bad=[];pairinfo={}
for i,j in itertools.combinations(range(n),2):
    if R[i]['event_id']!=R[j]['event_id']:continue
    c=np.corrcoef(V[i],V[j])[0,1]
    pairinfo[(i,j)]=c
    if R[i]['kind']=='PROP' or R[j]['kind']=='PROP' or not (abs(c)<=0.10 and R[i]['market']!=R[j]['market']):bad.append((i,j))
games=sorted({r['event_id'] for r in R})
def solve(posted,maxper=2):
    c=-np.array([math.log(r['p']) for r in R])
    A=[];lo=[];hi=[]
    A.append([math.log(r['price']) for r in R]);lo.append(-np.inf);hi.append(-math.log(posted))
    for g in games:A.append([1 if r['event_id']==g else 0 for r in R]);lo.append(0);hi.append(maxper)
    for i,j in bad:row=[0]*n;row[i]=row[j]=1;A.append(row);lo.append(0);hi.append(1)
    res=milp(c,constraints=LinearConstraint(np.array(A),lo,hi),integrality=np.ones(n),bounds=Bounds(0,1))
    if res.x is None:return None
    sel=[i for i in range(n) if res.x[i]>.5]
    return sel
out={}
for tag,posted in (('A50',float(sys.argv[1])),('B100',float(sys.argv[2])),('C150',float(sys.argv[3]))):
    sel=solve(posted)
    if sel is None:print(tag,'INFEASIBLE');continue
    pa=math.prod(R[i]['price'] for i in sel);pm=math.prod(R[i]['p'] for i in sel)
    print(f'== {tag} posted {1/pa:.1f}x legs {len(sel)} model-joint {pm:.4f}')
    for i in sorted(sel,key=lambda i:R[i]['tip_pt']):
        pr=[round(pairinfo.get((min(i,j),max(i,j))),3) for j in sel if j!=i and R[j]['event_id']==R[i]['event_id']]
        print('  ',R[i]['tip_pt'][11:16],R[i]['game'],'|',R[i]['leg'],R[i]['price'],round(R[i]['p'],3),'corr',pr)
    legs=[dict(R[i]) for i in sel]
    for l in legs:l.pop('rej',None);l.pop('forecast',None);l['player']=l.get('player') or l['team']
    out[tag]=dict(prod_ask=pa,model_joint_naive=pm,legs=legs)
json.dump(out,open('selection.json','w'),indent=1)
