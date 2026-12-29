exec(open('sets4.py').read().replace("c['model_p']>=0.65 and c['ask']<=c['model_p']+0.10","c['model_p']>=0.60 and c['ask']<=c['model_p']+0.12").split('S={}')[0])
S={}
for tg in (1300,1700): S[f'B1_s{tg}']=trim(soft,tg)
for tg in (1500,2000): S[f'B2_h{tg}']=trim(hard,tg)
b1=json.load(open('sets.json'))
for k,s in S.items(): print(k,len(s),round(pm(s)),'min',min(c['ask'] for c in s),'m80',sum(c['model_p']>=0.8 for c in s),'ov',len({c['t'] for c in s}&set(b1['B1_soft_947'])),{gm:sum(c['game']==gm for c in s) for gm in ('MINSAC','LACGSW','LVCLE')})
json.dump({k:[c['t'] for c in v] for k,v in S.items()},open('sets.json','w'))
json.dump(b1,open('sets_round1.json','w'))
