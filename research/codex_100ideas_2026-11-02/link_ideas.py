"""Trace exact catalogue mechanisms to supporting tests, without counting twice."""
from lab import *
from collections import Counter

def run():
    ideas=json.loads((OUT/'ideas.json').read_text())
    links={}
    def link(theme,mechanism,target,experiment,status):
        ident=f'I{(theme-1)*50+(mechanism-1)*5+target:04d}'
        links.setdefault(ident,dict(status=status,experiments=[]))['experiments'].append(experiment)
    # Theme 27's ten specifically authored calibration mechanisms.
    for mechanism,experiment in enumerate(['C05','C06','C07','C08','C09','C23','C26','C12','C19/C20','C21'],1):
        for target in [1,2,3]:
            link(27,mechanism,target,experiment,'TESTED_OOS_NO_PROMOTION')
        link(27,mechanism,4,experiment,'BLOCKED_NO_CFB_REAL_LINES')
    for mechanism,experiment in enumerate(['S06','S07','S08','S17','S12/S16','S29','S30/S40','S33/S35','S34','all retention rules'],1):
        for target in [1,2,3]:
            link(41,mechanism,target,experiment,'TESTED_SELECTION_NO_PROMOTION')
    for mechanism,experiment in [(3,'G02'),(4,'G12'),(6,'G06')]:
        for target in [1,2,3]:
            link(32,mechanism,target,experiment,'TESTED_OOS_NO_PROMOTION')
    for mechanism,experiment in [(2,'G01 joint residual covariance'),(3,'G02'),(7,'integer push conditioning'),(8,'G03')]:
        for target in [1,2,3]:
            link(33,mechanism,target,experiment,'TESTED_OOS_NO_PROMOTION')
    for mechanism in [1,2,3,4,10]:
        for target in [1,3]:
            link(40,mechanism,target,'exact-ticker forensics / fixed-size replay','FORENSIC_OR_ALLOCATION_EVIDENCE')
    for r in ideas:
        if r['id'] in links:
            r['status']=links[r['id']]['status']
            r['supporting_experiments']=links[r['id']]['experiments']
    save('ideas.json',ideas)
    rank=sorted(ideas,key=lambda r:(-r['priority'],-r['impact'],r['id']))
    table_csv('ranking.csv',[dict(rank=i+1,**r) for i,r in enumerate(rank)])
    doc=(OUT/'IDEAS.md').read_text().splitlines()
    for i,line in enumerate(doc):
        if line.startswith('- **I'):
            ident=line[4:9]
            if ident in links:
                doc[i]+=' **Study:** '+links[ident]['status']+' ('+', '.join(links[ident]['experiments'])+').'
    (OUT/'IDEAS.md').write_text('\n'.join(doc).rstrip()+'\n')
    save('idea_test_links.json',dict(
        note='Links identify supporting mechanism/task evidence. One experiment can inform several sport-scoped ideas; these links do not increase the reported test count.',
        linked_scopes=len(links),statuses=dict(Counter(r['status'] for r in links.values())),links=links))

if __name__=='__main__':
    run()
