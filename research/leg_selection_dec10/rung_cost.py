import json,re,glob,collections,statistics as st
ROOT='/workspace/master-betting/research/live_snipe/'
STEP={'KXNBAPTS':5,'KXNBAREB':2,'KXNBAAST':2,'KXNBA3PT':1,'KXNHLPTS':1,'KXNHLGOAL':1}
pairs=[];seen=set()
def legs_of(f):
    d=json.load(open(f))
    L=d['legs'] if isinstance(d,dict) and 'legs' in d else d.get('cands',[]) if isinstance(d,dict) else d
    return [l for l in L if isinstance(l,dict) and 't' in l and 'side' in l and l.get('ask')]
files=glob.glob(ROOT+'dec*_hp/fw_pool*.json')+glob.glob(ROOT+'dec*_hp/pool*.json')+glob.glob(ROOT+'dec10_hp/fun_candidates.json')
byday=collections.defaultdict(dict)
for f in files:
    try: L=legs_of(f)
    except Exception as e: continue
    for l in L:
        m=re.match(r'^(KX[A-Z0-9]+)-(\w+)-(\w+?)-(\d+)$',l['t'])
        if not m or m.group(1) not in STEP: continue
        key=(m.group(1),m.group(2),m.group(3),l['side'])
        byday[key][int(m.group(4))]=(l.get('ask'),l.get('pre'),f.split('/')[-2])
n=0
for key,rungs in byday.items():
    s=STEP[key[0]]
    for t,(a,p,src) in rungs.items():
        if t+s in rungs and key[3]=='no':
            a2,p2,_=rungs[t+s]
            if a and a2: pairs.append((key[0],t,a,a2,p,p2))
print(len(byday),len(pairs))
for ser in STEP:
    pp=[x for x in pairs if x[0]==ser]
    if pp: print(ser,len(pp),'mean ask',round(st.mean(x[2] for x in pp),3),'-> next',round(st.mean(x[3] for x in pp),3),'mean ratio a/a2',round(st.mean(x[2]/x[3] for x in pp),3))
json.dump(pairs,open('rung_pairs.json','w'))
