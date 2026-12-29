import re, json, sys, html
h=open(sys.argv[1],errors='ignore').read()
heads=[(m.start(),m.group(1),m.group(2)) for m in re.finditer(r'([A-Z][A-Za-z\. ]+ at [A-Z][A-Za-z\. ]+)\s*(?:<[^>]+>\s*)*(\d+:\d\d [AP]M ET)',h)]
def cells(seg):
    seg=re.sub(r'<script.*?</script>|<style.*?</style>','',seg,flags=re.S)
    seg=re.sub(r'</t[dh]>','\x00',seg); seg=re.sub(r'<[^>]+>',' ',seg)
    out=[]
    for c in seg.split('\x00'):
        c=html.unescape(re.sub(r'\s+',' ',c.replace('\xa0',' '))).strip()
        out.append(c)
    return [c for c in out if c!='']
LAB=['Games','Goals/Gm','PP Opp/Gm','Penl/Gm','PIM/Gm','Minor penalties/gm','Home Win %','OT/SO Games','Penl Diff.*','% PP Opp for Home']
res={}
for k,(pos,g,t) in enumerate(heads):
    end=heads[k+1][0] if k+1<len(heads) else len(h)
    c=cells(h[pos:end])
    try:
        i=next(x for x,y in enumerate(c) if y.endswith('REFEREES'))
    except StopIteration: continue
    n1,n2=c[i+1],c[i+2]
    # sometimes empty cells filtered; names are first two items with '#'
    names=[x for x in c[i+1:i+8] if '#' in x][:2]
    try:
        li=next(x for x,y in enumerate(c) if y.endswith('LINESPERSONS'))
        lines=[re.sub(r'\s*#\d+','',n) for n in [x for x in c[li+1:li+6] if '#' in x][:2]]
    except StopIteration: lines=[]
    d={'linespersons':lines,'away_home':g,'time_et':t,'referees':[re.sub(r'\s*#\d+','',n) for n in names]}
    stats={}
    for lab in LAB:
        try:
            j=c.index(lab,i)
        except StopIteration: continue
        v=c[j+1:j+5]
        stats[lab]=v
    d['stats_raw']=stats
    res[g]=d
print(json.dumps(res,indent=1))
