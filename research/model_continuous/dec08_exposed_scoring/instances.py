import json,collections
T=['BAa','BBa','BCb','BFa','BGa','CBa','CCa','DAa','HAa','QBa','FX1','FX2','FX3']
R='/workspace/master-betting/'
def load():
    out=[]
    for t in T:
        d=json.load(open(R+'research/live_snipe/dec08_hp/placed_%s.json'%t))
        if isinstance(d,list): d=d[0]
        for x in d['legs']:
            out.append((t,x))
    return out
if __name__=='__main__':
    I=load()
    print(len(I))
    c=collections.Counter()
    for t,x in I:
        ser=x['ticker'].split('-')[0]; ps=x.get('p_source')
        c[(ser,ps,x['side'])]+=1
    for k,v in sorted(c.items(),key=str): print(k,v)
