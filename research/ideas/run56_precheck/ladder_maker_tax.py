# Ideas Bot run 56: honest per-rung EV = PCT(posted) x prod(hit/ask) using the receipts fill curve (36 fills) and Exp 145 pass-arm hit/ask.
import json, numpy as np
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl')]
f=[r for r in rows if isinstance(r.get('filled_pct_of_posted'),(int,float)) and isinstance(r.get('posted_mult'),(int,float))]
lp=np.log([r['posted_mult'] for r in f]); y=np.log([r['filled_pct_of_posted'] for r in f]); b=np.polyfit(lp,y,1)
print('fills',len(f),'log PCT = %.3f + %.3f log posted'%(b[1],b[0]))
c=json.load(open('research/strategy_lab/exp145_idea181_results.json'))['cells']['0.70-0.85|ALL']['pass_']
ha=c['hit']/c['mean_ask']; ask=c['mean_ask']
print('Exp145 pass arm .70-.85: hit %.3f ask %.3f hit/ask %.4f'%(c['hit'],ask,ha))
out=[]
for M in [50,100,250,500,750,1000]:
    lP=(np.log(M)-b[1])/(1+b[0]); P=np.exp(lP); pct=M/P; n=lP/np.log(1/ask); prod=ha**n
    pwin=prod*ask**n
    out.append(dict(real=M,posted=P,pct=pct,legs=n,prod_hit_over_ask=prod,EV=pct*prod,p_win=pwin))
    print('real %5dx posted %6.0f PCT %.3f legs@%.3f %.1f prod(hit/ask) %.3f EV/$ %.3f P(win) %.5f'%(M,P,pct,ask,n,prod,pct*prod,pwin))
print('daily six-rung ladder expected return per $6: %.2f'%sum(o['EV'] for o in out))
# rolling: three ~10x stages, PCT from fills with posted<=10
small=[r['filled_pct_of_posted'] for r in f if r['posted_mult']<=10]; print('fills posted<=10:',len(small),small)
json.dump(dict(fit=list(b),pass_arm=dict(hit=c['hit'],ask=ask),rungs=out),open('research/ideas/run56_precheck/ladder_maker_tax.json','w'),indent=1)
