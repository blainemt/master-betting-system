#!/usr/bin/env python3
"""grow.py - keep the idea tree growing and getting more accurate. No network, no paid API.

  python3 grow.py                      list the most promising leaves to branch next (default --top 12)
  python3 grow.py --json               same, machine-readable
  python3 grow.py --add FILE.json      append child nodes from a JSON list (ids, depth, parent checks done here)
  python3 grow.py --record ID --status won|lost|inconclusive|testing --evidence supported|partly|hint \
                  --result "..." [--source PATH] [--sibling "..."] [--feeds yes|no]
  python3 grow.py --render             rewrite TREE.md from tree.jsonl
  python3 grow.py --check              validate ids, parents, depths

tree.jsonl is the source of truth. Nodes are never deleted; results are appended to each node's history.
"""
import argparse, collections, datetime, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.join(HERE, 'tree.jsonl')
MD = os.path.join(HERE, 'TREE.md')
STATUSES = {'untested', 'testing', 'won', 'lost', 'inconclusive'}
EVIDENCE = {'supported', 'partly', 'hint'}

def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')

def load():
    return [json.loads(l) for l in open(TREE) if l.strip()]

def save(nodes):
    tmp = TREE + '.tmp'
    with open(tmp, 'w') as f:
        for n in nodes: f.write(json.dumps(n) + '\n')
    os.replace(tmp, TREE)

def index(nodes):
    byid = {n['id']: n for n in nodes}
    kids = collections.defaultdict(list)
    for n in nodes:
        if n.get('parent'): kids[n['parent']].append(n['id'])
    return byid, kids

def leaves(nodes):
    _, kids = index(nodes)
    return [n for n in nodes if not kids.get(n['id']) and n['kind'] != 'goal']

def topic_of(n, byid):
    cur = n
    while cur.get('parent') and byid[cur['parent']]['kind'] != 'goal':
        cur = byid[cur['parent']]
    return cur['id']

def score(n, nodes, byid, kids):
    s, why = 0.0, []
    st = n['status']
    base = {'won': 3.0, 'testing': 2.5, 'untested': 2.0, 'inconclusive': 1.5, 'lost': 0.5}[st]
    s += base; why.append('status ' + st)
    ev = n.get('evidence', 'hint')
    s += {'supported': 1.0, 'partly': 0.5, 'hint': 0.0}[ev]
    if st == 'lost':
        if n.get('sibling_angle'):
            s += 2.0; why.append('lost but suggests a sibling angle')
        else:
            why.append('lost, no sibling angle yet')
    if n.get('feeds_build'):
        s += 1.0; why.append('feeds a ticket build')
    p = byid.get(n.get('parent'))
    if p and p['status'] in ('won', 'testing') and p.get('evidence') in ('supported', 'partly'):
        s += 0.5; why.append('parent ' + p['id'] + ' is promising')
    t = topic_of(n, byid)
    size = collections.Counter(topic_of(x, byid) for x in nodes if x['kind'] != 'goal')
    if size and size[t] <= sorted(size.values())[len(size) // 3]:
        s += 0.5; why.append('topic ' + t + ' is thin')
    if n['depth'] >= 5: s -= 0.5
    return round(s, 2), why

def cmd_list(args):
    nodes = load(); byid, kids = index(nodes)
    rows = []
    for n in leaves(nodes):
        sc, why = score(n, nodes, byid, kids)
        sug = []
        if n['status'] == 'lost' and n.get('sibling_angle'):
            sug.append('add sibling: ' + n['sibling_angle'])
        if n['status'] in ('untested', 'testing'):
            sug.append('test: ' + n['test'])
        if n['status'] in ('won', 'testing', 'inconclusive'):
            sug.append('branch deeper: vary leg type, player signal, live state, correlation, timing or pricing')
        if n['status'] == 'lost' and not n.get('sibling_angle'):
            sug.append('name a sibling angle or leave it')
        rows.append(dict(id=n['id'], depth=n['depth'], title=n['title'], status=n['status'],
                         evidence=n.get('evidence'), score=sc, reasons=why, suggest=sug))
    rows.sort(key=lambda r: (-r['score'], r['id']))
    rows = rows[:args.top]
    if args.json:
        print(json.dumps(rows, indent=1)); return
    print(str(len(leaves(nodes))) + ' open leaves; top ' + str(len(rows)) + ' to branch next:')
    for r in rows:
        print('- ' + r['id'] + ' (d' + str(r['depth']) + ', ' + r['status'] + ', ' + str(r['evidence']) + ', score ' + str(r['score']) + '): ' + r['title'])
        for s in r['suggest']: print('    ' + s)

def next_child_id(pid, kids):
    used = {k.split('.')[-1] for k in kids.get(pid, [])}
    i = 1
    while str(i) in used: i += 1
    return pid + '.' + str(i)

def cmd_add(args):
    nodes = load(); byid, kids = index(nodes)
    new = json.load(open(args.add))
    if isinstance(new, dict): new = [new]
    added = []
    for c in new:
        pid = c.get('parent')
        if pid not in byid: sys.exit('unknown parent ' + str(pid))
        cid = c.get('id') or next_child_id(pid, kids)
        if cid in byid: sys.exit('duplicate id ' + cid)
        if c.get('status', 'untested') not in STATUSES: sys.exit('bad status')
        if c.get('evidence', 'hint') not in EVIDENCE: sys.exit('bad evidence')
        for req in ('title', 'idea', 'why', 'test'):
            if not c.get(req): sys.exit(cid + ': missing ' + req + ' (every node must be concrete and testable)')
        n = dict(id=cid, parent=pid, depth=byid[pid]['depth'] + 1, kind=c.get('kind', 'idea'),
                 title=c['title'], idea=c['idea'], why=c['why'], test=c['test'],
                 status=c.get('status', 'untested'), evidence=c.get('evidence', 'hint'),
                 result=c.get('result', ''), sources=c.get('sources', []), feeds_build=bool(c.get('feeds_build', False)),
                 sibling_angle=c.get('sibling_angle', ''), metric=c.get('metric'), anchor=c.get('anchor'),
                 open=True, created=now(), updated=now(), history=[])
        nodes.append(n); byid[cid] = n; kids[pid].append(cid); added.append(cid)
    save(nodes); render(nodes)
    print('added ' + ', '.join(added))

def cmd_record(args):
    nodes = load(); byid, _ = index(nodes)
    n = byid.get(args.record)
    if not n: sys.exit('unknown id')
    n.setdefault('history', []).append(dict(at=now(), status=n['status'], evidence=n.get('evidence'), result=n.get('result')))
    if args.status:
        if args.status not in STATUSES: sys.exit('bad status')
        n['status'] = args.status
    if args.evidence:
        if args.evidence not in EVIDENCE: sys.exit('bad evidence')
        n['evidence'] = args.evidence
    if args.result is not None: n['result'] = args.result
    if args.source and args.source not in n['sources']: n['sources'].append(args.source)
    if args.sibling is not None: n['sibling_angle'] = args.sibling
    if args.feeds: n['feeds_build'] = args.feeds == 'yes'
    n['updated'] = now()
    save(nodes); render(nodes)
    print('recorded ' + n['id'] + ' ' + n['status'] + ' ' + str(n.get('evidence')))

def check(nodes):
    byid, kids = index(nodes); errs = []
    if len(byid) != len(nodes): errs.append('duplicate ids')
    for n in nodes:
        if n['parent'] is None:
            if n['depth'] != 0: errs.append(n['id'] + ' root depth')
            continue
        p = byid.get(n['parent'])
        if not p: errs.append(n['id'] + ' missing parent ' + str(n['parent'])); continue
        if n['depth'] != p['depth'] + 1: errs.append(n['id'] + ' depth mismatch')
        if n['status'] not in STATUSES: errs.append(n['id'] + ' bad status')
    return errs

def sortkey(x):
    return [int(p) if p.isdigit() else 0 for p in x.replace('T', '').split('.')]

def render(nodes=None):
    nodes = nodes or load(); byid, kids = index(nodes)
    mark = {'supported': '\u25cf', 'partly': '\u25d0', 'hint': '\u25cb'}
    cnt = collections.Counter(n['depth'] for n in nodes)
    ev = collections.Counter(n.get('evidence') for n in nodes)
    st = collections.Counter(n['status'] for n in nodes)
    L = ['# Idea tree (internal working tool)', '',
         'Center: **Hit big parlays for a lot of money**. Source of truth: tree.jsonl. Regenerate with python3 grow.py --render.', '',
         'Nodes: ' + str(len(nodes)) + '. By depth: ' + ', '.join('d' + str(d) + '=' + str(cnt[d]) for d in sorted(cnt)) + '. '
         'Evidence: \u25cf supported ' + str(ev['supported']) + ', \u25d0 partly ' + str(ev['partly']) + ', \u25cb hint ' + str(ev['hint']) + '. '
         'Status: ' + ', '.join(k + ' ' + str(v) for k, v in sorted(st.items())) + '. \u2605 = feeds a ticket build.', '']
    def walk(i, ind):
        n = byid[i]
        star = ' \u2605' if n.get('feeds_build') else ''
        L.append('  ' * ind + '- ' + mark.get(n.get('evidence'), '\u25cb') + ' **' + n['id'] + '** ' + n['title'] + ' [' + n['status'] + ']' + star)
        if n.get('result'): L.append('  ' * ind + '  - result: ' + n['result'])
        if n.get('sibling_angle'): L.append('  ' * ind + '  - sibling angle: ' + n['sibling_angle'])
        for k in sorted(kids.get(i, []), key=sortkey):
            walk(k, ind + 1)
    for r in [n['id'] for n in nodes if n['parent'] is None]: walk(r, 0)
    L += ['', 'Every leaf stays open: a leaf with no children can always get new children (grow.py --add).', '']
    open(MD, 'w').write('\n'.join(L))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--top', type=int, default=12)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--add'); ap.add_argument('--record')
    ap.add_argument('--status'); ap.add_argument('--evidence'); ap.add_argument('--result')
    ap.add_argument('--source'); ap.add_argument('--sibling'); ap.add_argument('--feeds', choices=['yes', 'no'])
    ap.add_argument('--render', action='store_true'); ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.add: return cmd_add(a)
    if a.record: return cmd_record(a)
    if a.render: render(); print('wrote TREE.md'); return
    if a.check:
        e = check(load()); print('ok' if not e else '\n'.join(e)); sys.exit(1 if e else 0)
    cmd_list(a)

if __name__ == '__main__':
    main()
