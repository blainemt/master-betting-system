"""Scores PREREG.md (committed first). A: NBA rebounds artifact-r NB, UNCUT vs CUT(-0.009). B: NHL points Poisson, UNCUT vs CUT(-0.03).
Outputs results.json / results.txt. Bootstrap: game-clustered, B=2000, seed 20261203, one rng stream in script order."""
import sys, os, json, numpy as np, pandas as pd
from scipy.stats import poisson
D=os.path.dirname(os.path.abspath(__file__)); R='/workspace/master-betting'
sys.path.insert(0,f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04'); sys.path.insert(0,R)
from mixlib import art_r, nsf, solve
from models.harness import norm_name
rng=np.random.default_rng(20261203); B=2000
LOG=[]
def pr(*a):
    s=' '.join(str(x) for x in a); print(s); LOG.append(s)
CUT_A=0.009; CUT_B=0.03
# ---------------- legs
def build_A(A):
    rr=art_r('player_rebounds'); A=A.copy(); A['r']=A.line.map(rr); A=A[A.r.notna()].copy()
    A['mu']=solve(A.line.values,A.p.values,A.r.values,0,1); parts=[]
    for off in range(1,7):
        t=A.copy(); t['k']=np.floor(t.line)+1-off; t=t[t.k>=1].copy(); t['pm']=nsf(t.k.values,t.mu.values,t.r.values); parts.append(t)
    L=pd.concat(parts); L=L[L.pm.between(.5,.999,inclusive='neither')].copy(); L['pc']=L.pm-CUT_A; L['grp']=np.where(L.line<5,'low','high'); return L,A
def psolve(line,p):
    k=np.floor(line)+1; lo=np.full(len(k),1e-4); hi=np.full(len(k),12.0)
    for _ in range(50):
        m=(lo+hi)/2; up=poisson.sf(k-1,m)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def build_B(N):
    N=N.copy(); N['mu']=psolve(N.line.values,N.p.values); parts=[]
    for k in (1,2):
        t=N[np.floor(N.line)+1>=k].copy(); t['k']=k; t['pm']=poisson.sf(k-1,t.mu.values); parts.append(t)
    L=pd.concat(parts); L=L[L.pm.between(.5,.999,inclusive='neither')].copy(); L['pc']=L.pm-CUT_B; L['grp']=np.where(L.line<1,'l05','l15'); return L,N
def outcomes(L,tag,zero):
    """y for treatment: b=played only, a=scratches as losses. zero = statuses counted as 0 in (a)."""
    L=L.copy(); L['hit']=(L.y_val>=L.k).astype(float)
    if tag=='b': L['y']=np.where(L.astat=='ok',L.hit,np.nan)
    else: L['y']=np.where(L.astat=='ok',L.hit,np.where(L.astat.isin(zero),0.0,np.nan))
    return L[L.y.notna()].copy()
# ---------------- generic per-game sufficient statistics and bootstrap
def gamefeat(L,specs):
    """specs: dict name -> (mask array, pcol). Columns n|e|y|p per spec; plus Brier/LL sums on all legs and on uncut p>=.8 legs."""
    y=L.y.values; cols={}
    for nm,(m,pc) in specs.items():
        p=L[pc].values; cols[f'n|{nm}']=m.astype(float); cols[f'e|{nm}']=m*(y-p); cols[f'y|{nm}']=m*y; cols[f'p|{nm}']=m*p
    for a,pc in [('unc','pm'),('cut','pc')]:
        p=L[pc].clip(1e-9,1-1e-9).values; sq=(p-y)**2; ll=-(y*np.log(p)+(1-y)*np.log(1-p))
        cols[f'sq|{a}']=sq; cols[f'll|{a}']=ll
        m8=(L.pm>=.8).values; cols[f'sq8|{a}']=m8*sq; cols[f'll8|{a}']=m8*ll
    cols['nU']=np.ones(len(L)); cols['n8']=(L.pm>=.8).values.astype(float)
    df=pd.DataFrame(cols); df['gid']=L.gid.values; return df.groupby('gid').sum()
def pval(bs): return min(1.0,(2*min((bs>=0).sum(),(bs<=0).sum())+1)/(B+1))
class Boot:
    def __init__(s,G):
        s.G=G; s.ci={c:i for i,c in enumerate(G.columns)}; s.tot=G.sum().values; n=len(G)
        idx=rng.integers(n,size=(B,n)); M=G.values; s.S=np.stack([M[idx[i]].sum(0) for i in range(B)]).T if n>0 else None
    def ratio(s,num,den):
        d=s.tot[s.ci[den]]
        if d<1: return None
        pt=s.tot[s.ci[num]]/d; bs=s.S[s.ci[num]]/np.maximum(s.S[s.ci[den]],1e-12); ok=s.S[s.ci[den]]>0; bs=bs[ok]
        return dict(pt=float(pt),lo=float(np.percentile(bs,2.5)),hi=float(np.percentile(bs,97.5)),p=float(pval(bs)))
    def diff(s,a,b,den):
        pt=(s.tot[s.ci[a]]-s.tot[s.ci[b]])/s.tot[s.ci[den]]; bs=(s.S[s.ci[a]]-s.S[s.ci[b]])/np.maximum(s.S[s.ci[den]],1e-12)
        return dict(pt=float(pt),lo=float(np.percentile(bs,2.5)),hi=float(np.percentile(bs,97.5)),p=float(pval(bs)))
    def gap(s,nm):
        n=s.tot[s.ci[f'n|{nm}']]
        if n<1: return None
        r=s.ratio(f'e|{nm}',f'n|{nm}'); r.update(n=int(n),games=int((s.G[f'n|{nm}']>0).sum()),hit=float(s.tot[s.ci[f'y|{nm}']]/n),p_mean=float(s.tot[s.ci[f'p|{nm}']]/n)); return r
def holm(items):
    order=sorted(range(len(items)),key=lambda i:items[i][1]); prev=0; out={}
    for rank,i in enumerate(order): prev=max(prev,min(1,(len(items)-rank)*items[i][1])); out[items[i][0]]=dict(p_raw=items[i][1],p_holm=prev)
    return out
def fmt(g): return 'n/a' if g is None else f"n={g['n']:5d} g={g['games']:3d} p={g['p_mean']:.4f} hit={g['hit']:.4f} gap={g['pt']*100:+.2f} [{g['lo']*100:+.2f},{g['hi']*100:+.2f}]"
BANDS={'80-90':(.8,.9),'90-95':(.9,.95),'95+':(.95,1.01)}
RES={}
# ================= A
Araw=pd.read_pickle(f'{D}/anchors_reb.pkl'); LA,AA=build_A(Araw[Araw.astat.isin(['ok','dnp','min0'])])
pr('A anchors',len(AA),'legs',len(LA),'(status counts of all reb anchors:',Araw.astat.value_counts().to_dict(),')')
RA={}
for tag in ['b','a']:
    L=outcomes(LA,tag,['dnp','min0']).reset_index(drop=True); specs={}
    for g in ['low','high','all']:
        gm=(L.grp==g).values if g!='all' else np.ones(len(L),bool)
        specs[f'unc|{g}|own']=(gm&(L.pm>=.8).values,'pm'); specs[f'cut|{g}|own']=(gm&(L.pc>=.8).values,'pc'); specs[f'cutm|{g}|matched']=(gm&(L.pm>=.8).values,'pc')
        for bn,(lo,hi) in BANDS.items():
            specs[f'unc|{g}|{bn}']=(gm&(L.pm>=lo).values&(L.pm<hi).values,'pm'); specs[f'cut|{g}|{bn}']=(gm&(L.pc>=lo).values&(L.pc<hi).values,'pc')
    bt=Boot(gamefeat(L,specs)); r=dict(nU=int(bt.tot[bt.ci['nU']]),games=int(L.gid.nunique()),n_anchor_players=int(L.groupby(['gid','player']).ngroups))
    for a in ['unc','cut']:
        r[f'brier_{a}']=float(bt.tot[bt.ci[f'sq|{a}']]/r['nU']); r[f'll_{a}']=float(bt.tot[bt.ci[f'll|{a}']]/r['nU'])
    r['dBrier']=bt.diff('sq|cut','sq|unc','nU'); r['dLL']=bt.diff('ll|cut','ll|unc','nU')
    n8=bt.tot[bt.ci['n8']]; r['n8']=int(n8); r['dBrier_p80']=bt.diff('sq8|cut','sq8|unc','n8'); r['dLL_p80']=bt.diff('ll8|cut','ll8|unc','n8')
    r['gaps']={nm:bt.gap(nm) for nm in specs}
    fam=[('unc_low',r['gaps']['unc|low|own']),('unc_high',r['gaps']['unc|high|own']),('cut_low',r['gaps']['cut|low|own']),('cut_high',r['gaps']['cut|high|own'])]
    r['holm']=holm([(k,v['p']) for k,v in fam if v]+[('dBrier',r['dBrier']['p']),('dLL',r['dLL']['p'])])
    pr(f'\n==== A treatment ({tag})  U legs {r["nU"]} games {r["games"]} anchors {r["n_anchor_players"]}')
    pr(f' Brier unc {r["brier_unc"]:.5f} cut {r["brier_cut"]:.5f} d={r["dBrier"]["pt"]*1e4:+.2f}e-4 [{r["dBrier"]["lo"]*1e4:+.2f},{r["dBrier"]["hi"]*1e4:+.2f}]  | LL unc {r["ll_unc"]:.5f} cut {r["ll_cut"]:.5f} d={r["dLL"]["pt"]*1e4:+.2f}e-4 [{r["dLL"]["lo"]*1e4:+.2f},{r["dLL"]["hi"]*1e4:+.2f}]')
    pr(f' on uncut p>=.80 legs (n={r["n8"]}): dBrier {r["dBrier_p80"]["pt"]*1e4:+.2f}e-4 [{r["dBrier_p80"]["lo"]*1e4:+.2f},{r["dBrier_p80"]["hi"]*1e4:+.2f}], dLL {r["dLL_p80"]["pt"]*1e4:+.2f}e-4 [{r["dLL_p80"]["lo"]*1e4:+.2f},{r["dLL_p80"]["hi"]*1e4:+.2f}]')
    for g in ['low','high','all']:
        for nm in ['unc|%s|own','cut|%s|own','cutm|%s|matched']: pr(f'  {nm%g:22s}',fmt(r['gaps'][nm%g]))
        for bn in BANDS:
            for a in ['unc','cut']: pr(f'     {a}|{g}|{bn:6s}',fmt(r['gaps'][f'{a}|{g}|{bn}']))
    pr(' Holm (A family):',{k:(round(v['p_raw'],4),round(v['p_holm'],4)) for k,v in r['holm'].items()})
    RA[tag]=r
# decision A (b)
r=RA['b']; gu,gh=r['gaps']['unc|low|own'],r['gaps']['unc|high|own']; cl,ch=r['gaps']['cut|low|own'],r['gaps']['cut|high|own']
keep=bool(abs(cl['pt'])<=.005 and abs(ch['pt'])<=.005 and r['dBrier']['pt']<0 and r['dLL']['pt']<0)
unneeded=bool(abs(gu['pt'])<=.005 and abs(gh['pt'])<=.005)
short=bool(gu['games']<150 or gh['games']<150)
verdict='KEEP' if keep else ('UNNEEDED' if unneeded else 'REJECT/INDETERMINATE')
RES['A_decision']=dict(keep=keep,unneeded=unneeded,groups_lt150_games=short,verdict=verdict,
    ci_supported_keep=bool(keep and r['holm']['dBrier']['p_holm']<.05 and r['holm']['dLL']['p_holm']<.05))
pr('DECISION A (b):',RES['A_decision']); RES['A']=RA
# ================= B
Nraw=pd.read_pickle(f'{D}/anchors_nhl.pkl'); LB,NB=build_B(Nraw[Nraw.astat.isin(['ok','dnp','min0','absent'])])
pr('\nB anchors',len(NB),'legs',len(LB),'(status counts:',Nraw.astat.value_counts().to_dict(),')')
RB={}
for tag in ['b','a']:
    L=outcomes(LB,tag,['dnp','min0','absent']).reset_index(drop=True); specs={}
    for g in ['all','l05','l15']:
        gm=(L.grp=='l05' if g=='l05' else L.grp=='l15' if g=='l15' else L.grp.notna()).values
        m80=gm&(L.pm>=.8).values; m70=gm&(L.pm>=.7).values&(L.pm<.8).values; m7p=gm&(L.pm>=.7).values
        for nm,m in [('S80',m80),('S70',m70),('S70p',m7p)]: specs[f'unc|{g}|{nm}']=(m,'pm'); specs[f'cutm|{g}|{nm}']=(m,'pc')
        specs[f'cut|{g}|C80']=(gm&(L.pc>=.8).values,'pc'); specs[f'cut|{g}|C70']=(gm&(L.pc>=.7).values&(L.pc<.8).values,'pc'); specs[f'cut|{g}|C70p']=(gm&(L.pc>=.7).values,'pc')
    bt=Boot(gamefeat(L,specs)); r=dict(nU=int(bt.tot[bt.ci['nU']]),games=int(L.gid.nunique()))
    for a in ['unc','cut']: r[f'brier_{a}']=float(bt.tot[bt.ci[f'sq|{a}']]/r['nU']); r[f'll_{a}']=float(bt.tot[bt.ci[f'll|{a}']]/r['nU'])
    r['dBrier']=bt.diff('sq|cut','sq|unc','nU'); r['dLL']=bt.diff('ll|cut','ll|unc','nU')
    r['gaps']={nm:bt.gap(nm) for nm in specs}
    fam=[(k,r['gaps'][f'{k[:3]}|all|{k[4:]}']) for k in ['unc|S80','unc|S70','unc|S70p','cutm|S80','cutm|S70','cutm|S70p']] if False else []
    items=[]
    for lab,nm in [('unc_S80','unc|all|S80'),('unc_S70','unc|all|S70'),('unc_S70p','unc|all|S70p'),('cutm_S80','cutm|all|S80'),('cutm_S70','cutm|all|S70'),('cutm_S70p','cutm|all|S70p')]:
        if r['gaps'][nm]: items.append((lab,r['gaps'][nm]['p']))
    items+= [('dBrier',r['dBrier']['p']),('dLL',r['dLL']['p'])]; r['holm']=holm(items)
    pr(f'\n==== B treatment ({tag}) U legs {r["nU"]} games {r["games"]}')
    pr(f' Brier unc {r["brier_unc"]:.5f} cut {r["brier_cut"]:.5f} d={r["dBrier"]["pt"]*1e4:+.2f}e-4 [{r["dBrier"]["lo"]*1e4:+.2f},{r["dBrier"]["hi"]*1e4:+.2f}] | LL unc {r["ll_unc"]:.5f} cut {r["ll_cut"]:.5f} d={r["dLL"]["pt"]*1e4:+.2f}e-4 [{r["dLL"]["lo"]*1e4:+.2f},{r["dLL"]["hi"]*1e4:+.2f}]')
    for g in ['all','l05','l15']:
        for nm in ['S80','S70','S70p']:
            pr(f'  {g:4s} unc  {nm:5s}',fmt(r['gaps'][f'unc|{g}|{nm}'])); pr(f'  {g:4s} cutm {nm:5s}',fmt(r['gaps'][f'cutm|{g}|{nm}']))
        for nm in ['C80','C70','C70p']: pr(f'  {g:4s} cut  {nm:5s}',fmt(r['gaps'][f'cut|{g}|{nm}']))
    pr(' Holm (B family):',{k:(round(v['p_raw'],4),round(v['p_holm'],4)) for k,v in r['holm'].items()})
    RB[tag]=r
r=RB['b']; g7=r['gaps']['unc|all|S70p']; c7=r['gaps']['cutm|all|S70p']
n7=g7['n'] if g7 else 0
if n7<300: v='TOO SHORT (descriptive only)'
else:
    v='KILL' if abs(g7['pt'])<=.01 else ('KEEP' if (abs(c7['pt'])<=.01 and r['dBrier']['pt']<0) else 'REJECT/INDETERMINATE')
RES['B_decision']=dict(n_S70p=n7,games_S70p=g7['games'] if g7 else 0,uncut_gap=g7['pt'] if g7 else None,cut_gap=c7['pt'] if c7 else None,verdict=v)
pr('DECISION B (b):',RES['B_decision']); RES['B']=RB
# ================= A2 (POST HOC, exploratory; added after seeing (b)/(a)): NBA 'absent from completed box' (n=79, all genuine absences, none name mismatches) counted as losses too
A2raw=pd.read_pickle(f'{D}/anchors_reb2.pkl'); A2raw['astat']=A2raw.astat2; LA2,AA2=build_A(A2raw[A2raw.astat.isin(['ok','dnp','min0','absent'])])
L=outcomes(LA2,'a',['dnp','min0','absent']).reset_index(drop=True); specs={}
for g in ['low','high','all']:
    gm=(L.grp==g).values if g!='all' else np.ones(len(L),bool)
    specs[f'unc|{g}|own']=(gm&(L.pm>=.8).values,'pm'); specs[f'cut|{g}|own']=(gm&(L.pc>=.8).values,'pc'); specs[f'cutm|{g}|matched']=(gm&(L.pm>=.8).values,'pc')
bt=Boot(gamefeat(L,specs)); r=dict(nU=int(bt.tot[bt.ci['nU']]),games=int(L.gid.nunique()))
for a in ['unc','cut']: r[f'brier_{a}']=float(bt.tot[bt.ci[f'sq|{a}']]/r['nU']); r[f'll_{a}']=float(bt.tot[bt.ci[f'll|{a}']]/r['nU'])
r['dBrier']=bt.diff('sq|cut','sq|unc','nU'); r['dLL']=bt.diff('ll|cut','ll|unc','nU'); r['gaps']={nm:bt.gap(nm) for nm in specs}
pr(f'\n==== A2 POST-HOC (a2: dnp+min0+absent as losses) U legs {r["nU"]} games {r["games"]}')
pr(f' Brier unc {r["brier_unc"]:.5f} cut {r["brier_cut"]:.5f} d={r["dBrier"]["pt"]*1e4:+.2f}e-4 [{r["dBrier"]["lo"]*1e4:+.2f},{r["dBrier"]["hi"]*1e4:+.2f}] | LL d={r["dLL"]["pt"]*1e4:+.2f}e-4 [{r["dLL"]["lo"]*1e4:+.2f},{r["dLL"]["hi"]*1e4:+.2f}]')
for g in ['low','high','all']:
    for nm in ['unc|%s|own','cut|%s|own','cutm|%s|matched']: pr(f'  {nm%g:22s}',fmt(r['gaps'][nm%g]))
RES['A2_posthoc']=r
json.dump(RES,open(f'{D}/results_core.json','w'),indent=1,default=float)
open(f'{D}/results_core.txt','w').write('\n'.join(LOG))
# stash legs for the Kalshi step
pd.to_pickle(dict(AA=AA,AA2=AA2,NB=NB),f'{D}/anchors_with_mu.pkl')
