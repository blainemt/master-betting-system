import json
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
import numpy as np
from numpy.polynomial.hermite_e import hermegauss
from scipy.special import ndtr, ndtri
from score_priced import save, losses

B=2000
RHO=json.loads(Path('research/quant_models_2026-11-30/results/joint_copula.json').read_text())['rho_C1']
RHO_LEAGUE=json.loads(Path('research/quant_models_2026-11-30/results/joint_copula.json').read_text())['rho_C2']
gh,gw=hermegauss(60); gw=gw/gw.sum()
def number(x):
    try:
        v=float(x); return v if np.isfinite(v) else None
    except (ValueError,TypeError): return None

def main():
    placements={}; settlements={}; counts=Counter()
    with open('data/real_kalshi_combos.jsonl') as f:
        for line in f:
            x=json.loads(line)
            if x.get('event')=='settlement':
                dt=str(x.get('settled_time',''))[:10]; grade=str(x.get('graded_at',''))[:10]
                if not dt or dt>='2026-11-28' or grade=='2026-11-29': continue
                if x.get('won') in (True,False): settlements[x.get('ref_id')]=x
            else:
                date=str(x.get('placed_at',''))[:10]
                if '2026-10-21'<=date<='2026-11-27' and x.get('id'): placements[x['id']]=x
    tickets=[]
    for key,x in placements.items():
        date=x['placed_at'][:10]; part='eval' if date>='2026-11-22' else 'burn_in'; counts[part+'_placements']+=1
        s=settlements.get(key)
        if not s: counts[part+'_no_eligible_settlement']+=1; continue
        counts[part+'_settled']+=1
        cost=number(x.get('cost')); fee=number(x.get('fees')); payout=number(x.get('max_payout'))
        if cost is None or fee is None or payout is None or cost+fee<=0 or payout/(cost+fee)<=1:
            counts[part+'_missing_filled_odds']+=1; continue
        path=x.get('legs_file')
        if not path or not Path(path).is_file(): counts[part+'_missing_legs_file']+=1; continue
        legs=json.loads(Path(path).read_text())
        if not isinstance(legs,list) or not legs: counts[part+'_invalid_legs']+=1; continue
        qs=[]; asks=[]; games=[]; sports=[]
        for leg in legs:
            ask=number(leg.get('ask_now',leg.get('price')))
            model=number(leg.get('model_p',leg.get('p')))
            game=leg.get('event_id') or leg.get('game')
            if ask is None or not 0<ask<1 or not game: continue
            sport=str(leg.get('sport','')).lower(); market=str(leg.get('market','')).upper(); kind=str(leg.get('kind','')).upper()
            prop=kind!='GAME' and market not in ('SPREAD','TOTAL')
            w=.13 if sport=='nba' and prop else .35 if sport=='nhl' and prop else 0
            q=ask if model is None or model>=.95 or model<0 else w*model+(1-w)*ask
            qs.append(q); asks.append(ask); games.append(str(game)); sports.append(sport)
        coverage=len(qs)/len(legs)
        if coverage<.8: counts[part+'_below_80pct_usable']+=1; continue
        if coverage<1: counts[part+'_partial_cannot_form_joint_without_imputation']+=1; continue
        groups=defaultdict(list)
        for game,q,a,sport in zip(games,qs,asks,sports): groups[(game,sport)].append((q,a))
        prob_i=float(np.prod(qs)); prob_c=1.0
        joint={label+'_'+model:1. for label in ['ask','rprod'] for model in ['I','C1','C2','P']}
        pair_ok=True
        for (_,sport),v in groups.items():
            for idx,label in [(0,'rprod'),(1,'ask')]:
                a=np.array([z[idx] for z in v]); joint[label+'_I']*=float(np.prod(a))
                for model,r in [('C1',RHO),('C2',RHO_LEAGUE.get(sport,{}).get('rho') or 0)]:
                    z=(ndtri(a)[:,None]-np.sqrt(r)*gh)/np.sqrt(1-r); joint[label+'_'+model]*=float(gw@np.prod(ndtr(z),axis=0))
                if len(a)>2: pair_ok=False
                elif len(a)==2:
                    j=a[0]*a[1]+RHO*np.sqrt(a[0]*(1-a[0])*a[1]*(1-a[1])); joint[label+'_P']*=float(np.clip(j,max(0,a.sum()-1),min(a)))
                else: joint[label+'_P']*=float(a[0])
        if not pair_ok: joint['ask_P']=joint['rprod_P']=None
        prob_c=joint['rprod_C1']
        tickets.append({'id':key,'placed_at':x['placed_at'],'part':part,'y':int(s['won']),'odds':payout/(cost+fee),'p_I':prob_i,'p_C':prob_c,'n_legs':len(qs),'primary_game':games[0],'joint':joint})
        counts[part+'_eligible']+=1
    tickets.sort(key=lambda t:(t['placed_at'],t['id']))
    def path(rows,mode):
        w=100.; peak=w; maxdd=0.; placed=0; skipped=0; stake_total=0.
        for t in rows:
            if mode=='flat': stake=1. if w>=1 else 0.
            else:
                p=t['p_I'] if mode=='independent' else t['p_C']; odds=t['odds']; full=max(0,(p*odds-1)/(odds-1)); raw=min(.25*full,.01)*w
                stake=min(w,max(1.,round(raw,2))) if raw>=1 and w>=1 else 0.
            if stake: placed+=1; stake_total+=stake
            else: skipped+=1
            w=w-stake+t['y']*stake*t['odds']; peak=max(peak,w); maxdd=max(maxdd,(peak-w)/peak)
        return {'ending_wealth':w,'roi_on_initial_wealth':(w-100)/100,'max_drawdown_fraction':maxdd,'n_placed':placed,'n_skipped':skipped,'ruined':w<1,'total_staked':stake_total}
    result={'counts':dict(counts),'n_ask':sum(t['n_legs'] for t in tickets if t['part']=='eval'),'rho_locked':RHO,'eligibility':'Filled odds = max_payout/(cost+fees); legal placement and settlement timestamps before Nov 28; grade records dated Nov 29 excluded conservatively; ask_now else price, p as aligned model when present; game identity required; complete leg prices required because no imputation is allowed.','tickets':tickets}
    for part in ['eval','burn_in']:
        rows=[t for t in tickets if t['part']==part]; n=len(rows)
        out={'n_tickets':n,'paths':{mode:path(rows,mode) for mode in ['flat','independent','correlated']}}
        if n>=10:
            gr=defaultdict(list)
            for i,t in enumerate(rows): gr[t['primary_game']].append(i)
            groups=list(gr.values()); rng=np.random.default_rng(20261134); sims=[]
            for _ in range(B):
                ids=rng.integers(len(groups),size=len(groups)); chosen=sorted(j for i in ids for j in groups[i]); sample=[rows[j] for j in chosen]
                w=[path(sample,mode)['ending_wealth'] for mode in ['flat','independent','correlated']]
                sims.append(w+[w[2]-w[1],w[2]-w[0],w[1]-w[0]])
            v=np.array(sims); out['bootstrap_95']={name:np.quantile(v[:,j],[.025,.975]).tolist() for j,name in enumerate(['wealth_flat','wealth_independent','wealth_correlated','correlated_minus_independent','correlated_minus_flat','independent_minus_flat'])}
            out['bootstrap_95'].update({name+'_roi':(np.array(ci)/100).tolist() for name,ci in list(out['bootstrap_95'].items()) if 'minus' in name})
            out['bootstrap_95'].update({name+'_roi':((np.array(ci)-100)/100).tolist() for name,ci in list(out['bootstrap_95'].items()) if name.startswith('wealth_')})
            passed=all(out['bootstrap_95'][k][0]>0 for k in ['correlated_minus_independent','correlated_minus_flat'])
            out['status']='survived' if passed else 'failed'
        else: out['status']='non-evidence'; out['reason']='Fewer than 10 settled and fully usable tickets.'
        result[part]=out
    result['paper_trial']={'status':'not_run','reason':'Optional secondary path; not mixed into real path.'}
    save('kelly',result)
if __name__=='__main__': main()
