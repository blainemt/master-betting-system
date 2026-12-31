import pickle, numpy as np, json, sys
sys.path.insert(0,'/workspace/master-betting')
from research.live_snipe import period_model as pm
G=pickle.load(open('/workspace/gb216/period_games.pkl','rb'))
PER={'NBA':{'1H':[0,1],'2H':[2,3],'1Q':[0],'2Q':[1],'3Q':[2],'4Q':[3]},'CBB':{'1H':[0],'2H':[1]}}
NS=3000
rng=np.random.default_rng(7)
res={}
SDM=float(sys.argv[1]) if len(sys.argv)>1 else 1.0
for sp in ('NBA','CBB'):
    g=sorted([x for x in G[sp] if x['spread'] is not None and x['total'] is not None and not x['ot']], key=lambda x:x['d'])
    n=len(g); cut=int(n*0.6); tr,te=g[:cut],g[cut:]
    FH=np.array([x['hs'] for x in tr]); FA=np.array([x['as_'] for x in tr])
    eh=np.array([(x['total']-x['spread'])/2 for x in tr]); ea=np.array([(x['total']+x['spread'])/2 for x in tr])
    rh=FH-eh; ra=FA-ea
    for per, idx in PER[sp].items():
        H=np.array([sum(x['h'][i] for i in idx) for x in tr]); A=np.array([sum(x['a'][i] for i in idx) for x in tr])
        mu_h=H.sum()/FH.sum(); mu_a=A.sum()/FA.sum()
        sh=H/np.maximum(FH,1); sa=A/np.maximum(FA,1)
        sd=float(np.sqrt(0.5*(np.var(sh)+np.var(sa))))*SDM; rho=float(np.corrcoef(sh,sa)[0,1])
        # full game samples: expected + bootstrap residuals
        preds=[];acts=[];kinds=[]
        for j,x in enumerate(te):
            e_h=(x['total']-x['spread'])/2; e_a=(x['total']+x['spread'])/2
            bi=rng.integers(0,len(tr),NS)
            full=np.column_stack([np.maximum(0,e_h+rh[bi]), np.maximum(0,e_a+ra[bi])])
            r2=np.random.default_rng(j)
            cov=np.array([[sd*sd, rho*sd*sd],[rho*sd*sd, sd*sd]])
            s=np.clip(r2.multivariate_normal([mu_h,mu_a],cov,size=NS),0.05,0.95)
            hp=full[:,0]*s[:,0]; ap=full[:,1]*s[:,1]
            pt=hp+ap; mrg=hp-ap
            at=sum(x['h'][i] for i in idx)+sum(x['a'][i] for i in idx); am=sum(x['h'][i] for i in idx)-sum(x['a'][i] for i in idx)
            et=np.mean(pt)
            for L in np.arange(np.floor(et)-30.5, et+30.5, 1):
                po=np.mean(pt>L); preds += [po,1-po]; acts += [at>L, at<L]; kinds += ['total','total']
            for L in np.arange(-30.5,30.5,1):
                for sgn in (1,-1):
                    pc=np.mean(sgn*mrg>L)
                    preds.append(pc); acts.append(sgn*am>L); kinds.append('spread')
        preds=np.array(preds); acts=np.array(acts,float); kinds=np.array(kinds)
        b={}
        for lo,hi in ((0.85,0.90),(0.90,0.95),(0.85,0.95)):
            for kd in ('total','spread','all'):
                m=(preds>=lo)&(preds<hi)&((kinds==kd) if kd!='all' else True)
                if m.sum(): b[f'{lo}-{hi} {kd}']=(int(m.sum()), round(float(preds[m].mean()),4), round(float(acts[m].mean()),4))
        res[f'{sp} {per}']=dict(mu_h=round(mu_h,4),mu_a=round(mu_a,4),sd=round(sd,4),rho=round(rho,4),bands=b)
        print(sp,per,{k:v for k,v in res[f'{sp} {per}'].items() if k!='bands'})
        for k,v in b.items(): print('   ',k,v)
json.dump(res,open('/workspace/gb216/period_share_eval.json','w'),indent=1)
