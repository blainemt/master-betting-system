import json,re,collections,math,statistics as st
STEP={'KXNBAPTS':5,'KXNBAREB':2,'KXNBAAST':2,'KXNBA3PT':1,'KXNHLPTS':1,'KXNHLGOAL':1}
LOWYES={'KXNBA3PT':1,'KXNBAREB':2,'KXNBAAST':2,'KXNHLPTS':1,'KXNHLGOAL':1}   # lowest rung YES legs
MON={'OCT':10,'NOV':11,'DEC':12}
def gdate(t):
    m=re.search(r'-(\d\d)([A-Z]{3})(\d\d)',t)
    if not m or m.group(2) not in MON: return '0000'
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{m.group(3)}"
def thr(t):
    m=re.search(r'-(\d+)$',t); return int(m.group(1)) if m else None
def est_next(a,k): return min(0.99,1-k*(1-a))
def load():
    d=json.load(open('graded_legs_prelim.json'))
    T=[]
    for t in d['tickets']:
        legs=[]
        for l in t['legs']:
            try: act=float(l['val'])
            except: act=None
            legs.append(dict(ticker=l['ticker'],side=l['side'],ask=l['ask'],model_p=l['model_p'],outcome=l['outcome'],series=l['series'],act=act,thr=thr(l['ticker']),date=gdate(l['ticker'])))
        T.append(dict(ref=t['ref'],tag=t['tag'],legs=legs,date=max(x['date'] for x in legs) if legs else None,src='hist'))
    # dec10
    G=json.load(open('dec10_graded.json'))
    for tag,rows in G.items():
        legs=[]
        for r in rows:
            o=r.get('state2') or r['state']
            legs.append(dict(ticker=r['ticker'],side=r['side'],ask=r['ask'],model_p=r['model_p'],outcome=o if o!='open' else 'unfinalized',series=r['series'],act=r.get('actual_box'),thr=r['thr'],date='2026-12-10',live=r.get('game_status')=='STATUS_IN_PROGRESS'))
        T.append(dict(ref='dec10_'+tag,tag=tag,legs=legs,date='2026-12-10',src='dec10'))
    return T
def apply_rule(l,rule,k):
    """return (outcome, ask) of leg after rule, or None if dropped"""
    s=l['series']
    if rule in('A1','A2','A1B','A2B') and l['side']=='no' and s in STEP and l['act'] is not None:
        n=1 if rule.startswith('A1') else 2
        nt=l['thr']+n*STEP[s]
        a=l['ask']
        for _ in range(n): a=est_next(a,k)
        out='hit' if l['act']<nt else 'miss'
        return out,a
    if rule in('A1B','A2B','B') and l['side']=='yes' and s in LOWYES and l['thr']<=LOWYES[s]:
        return None
    return l['outcome'],l['ask']
def ticket_eval(t,rule,k=0.4):
    legs=t['legs']; new=[]
    for l in legs:
        if l['ask'] is None: return None
        r=apply_rule(l,rule,k)
        if r is None: continue
        o=l['outcome'] if (r[0]==l['outcome'] or l['act'] is None) else r[0]
        new.append((o,r[1]))
    return new
def summarize(T,rule,k=0.4,label=''):
    n=0;lost=0;saved=0;mult_b=[];mult_a=[]; unfin=0
    for t in T:
        if any(l['ask'] is None for l in t['legs']): continue
        if any(l['outcome'] in('unfinalized',) for l in t['legs']) : 
            # still evaluate misses known
            pass
        base=[(l['outcome'],l['ask']) for l in t['legs']]
        new=ticket_eval(t,rule,k)
        if new is None: continue
        n+=1
        bm=sum(1 for o,a in base if o=='miss'); nm=sum(1 for o,a in new if o=='miss')
        open_=sum(1 for o,a in new if o=='unfinalized')
        if bm>0:
            lost+=1
            if nm==0: saved+=1
        mb=1/math.prod(a for o,a in base); ma=1/math.prod(a for o,a in new)
        mult_b.append(mb);mult_a.append(ma)
    return dict(rule=rule,k=k,tickets=n,lost=lost,saved_known=saved,med_mult_before=round(st.median(mult_b),1),med_mult_after=round(st.median(mult_a),1),ratio=round(st.median([a/b for a,b in zip(mult_a,mult_b)]),3))
if __name__=='__main__':
    T=load()
    hist=[t for t in T if t['src']=='hist' and t['date'] and t['date']>='2026-12-01']
    # only tickets fully finalized
    full=[t for t in hist if all(l['outcome'] in('hit','miss','void') for l in t['legs'])]
    print('hist tickets',len(hist),'fully final',len(full), 'date range',min(t['date'] for t in hist),max(t['date'] for t in hist))
    for name,S in [('all hist',full),('Dec1-4',[t for t in full if t['date']<='2026-12-04']),('Dec8-9',[t for t in full if t['date']>='2026-12-08'])]:
        print(name,len(S))
        for rule in ['A1','A2','B','A1B','A2B']:
            for k in ([0.4] if rule=='B' else [0.3,0.4,0.5]):
                print('  ',summarize(S,rule,k))
