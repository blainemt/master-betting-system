"""Replay test for pp_pct_logging.patch (LOG-ONLY; Issues Bot, Dec 9 2026).

Offline: applies the patch to temp copies of pp3.py/pp4.py (HEAD versions), then
  A. behavior unchanged: extracts the quote-selection statements (candidate filter + chosen=...) from the
     original and patched source via ast, runs both on every saved Dec 8 FW/FX RFQ quote round in
     research/live_snipe/dec08_hp/rfq_quotes.jsonl (old and new), and checks the same quote is chosen.
     Also checks the patch adds no return/exit/DELETE/accept/continue/break statements.
  B. logging: executes the patched pre-accept logging block with the saved quote as `chosen`, and checks
     the logged pct_of_posted_allin equals the receipt's pct_of_posted (placed_<TAG>.json), which uses
     contracts/stake_allin over the unrounded posted = 1/prod(leg asks).
No network, no Kalshi calls, nothing in the repo is modified.
usage: python3 research/issues_bot/pp_quote_floor/test_pct_logging.py
"""
import ast, json, math, os, shutil, subprocess, sys, tempfile
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PATCH = os.path.join(HERE, 'pp_pct_logging.patch')
HP = os.path.join(REPO, 'research', 'live_snipe', 'dec08_hp')
PLACERS = ['research/live_snipe/dec08_hp/pp3.py', 'research/live_snipe/dec08_hp/pp4.py']
TAGS = ['FW1', 'FW2', 'FW3', 'FX1', 'FX2', 'FX3']


def head_copy(tmp):
    for f in PLACERS:
        os.makedirs(os.path.dirname(os.path.join(tmp, 'orig', f)), exist_ok=True)
        os.makedirs(os.path.dirname(os.path.join(tmp, 'new', f)), exist_ok=True)
        src = subprocess.run(['git', 'show', 'HEAD:' + f], cwd=REPO, check=True, capture_output=True).stdout
        open(os.path.join(tmp, 'orig', f), 'wb').write(src)
        open(os.path.join(tmp, 'new', f), 'wb').write(src)
    subprocess.run(['git', 'apply', PATCH], cwd=os.path.join(tmp, 'new'), check=True)


def selection_src(path):
    """source of the candidate filter line and the chosen= line inside the quote loop."""
    lines = open(path).read().splitlines()
    sel = [l.strip() for l in lines if l.strip().startswith('ok=[c for c in Q if') or 'chosen=max(ok,key=' in l]
    assert len(sel) == 2, (path, sel)
    return '\n'.join(sel)


def pre_accept_block(path):
    """source of the LOG-ONLY try/except block immediately before the accept PUT."""
    src = open(path).read()
    i = src.index('try:  # LOG-ONLY')
    j = src.index("x=chosen['x']; st,resp=kq.req('PUT'")
    return src[i:j]


def control_flow_counts(path):
    t = ast.parse(open(path).read())
    c = dict(exit=0, delete=0, accept=0, ret=0)
    for n in ast.walk(t):
        if isinstance(n, (ast.Return,)): c['ret'] += 1
        if isinstance(n, ast.Call):
            s = ast.unparse(n)
            if s.startswith('sys.exit'): c['exit'] += 1
            if "'DELETE'" in s: c['delete'] += 1
            if '/accept' in s: c['accept'] += 1
    return c


def main():
    tmp = tempfile.mkdtemp(prefix='pppct_')
    fails = []
    head_copy(tmp)
    # ---- A. selection unchanged
    rounds = []
    for line in open(os.path.join(HP, 'rfq_quotes.jsonl')):
        r = json.loads(line)
        if r.get('tag', '')[:2] in ('FW', 'FX') and r.get('all_quotes'):
            rounds.append(r)
    print('A. quote selection, original vs patched (%d saved FW/FX quote rounds)' % len(rounds))
    for f in PLACERS:
        name = os.path.basename(f)
        so = selection_src(os.path.join(tmp, 'orig', f)); sn = selection_src(os.path.join(tmp, 'new', f))
        if so != sn: fails.append(f'{name}: selection statements differ')
        same = 0
        for r in rounds:
            Q = [dict(id=i, allin=q['allin'], mult=q['allin_mult']) for i, q in enumerate(r['all_quotes'])]
            res = []
            for s in (so, sn):
                g = dict(Q=Q, ok=[], chosen=None, MINALLIN=float(r.get('min_allin_mult') or 1), posted=r['posted_mult'],
                         os=SimpleNamespace(environ={}), float=float, time=SimpleNamespace(time=lambda: 1e12), t0=0)
                # the chosen= line is guarded by `if ok and time...:`; run the filter, then pick like the code does
                exec(s.splitlines()[0], g)
                if g['ok']:
                    exec(s.splitlines()[1].split(':', 1)[1].replace('break', 'pass').strip(), g)
                res.append(None if g['chosen'] is None else g['chosen']['id'])
            same += res[0] == res[1]
        co, cn = control_flow_counts(os.path.join(tmp, 'orig', f)), control_flow_counts(os.path.join(tmp, 'new', f))
        if co != cn: fails.append(f'{name}: control-flow statement counts differ {co} vs {cn}')
        print(f'  {name}: selection source identical={so == sn}; same chosen quote in {same}/{len(rounds)} rounds; '
              f'exit/DELETE/accept/return counts orig={co} patched={cn}')
        if same != len(rounds): fails.append(f'{name}: chosen quote changed in some round')

    # ---- B. logged all-in pct vs receipt
    print('B. logged pct_of_posted_allin (patched pre-accept block) vs receipt pct_of_posted')
    recs = {t: json.load(open(os.path.join(HP, f'placed_{t}.json'))) for t in TAGS}
    acc = {}
    for r in rounds:
        if r.get('accepted') and r['tag'] in TAGS: acc[r['tag']] = r
    for f in PLACERS:
        name = os.path.basename(f)
        blk = pre_accept_block(os.path.join(tmp, 'new', f))
        cwd = os.getcwd(); os.chdir(tmp)
        try:
            for t in TAGS:
                rec = recs[t]; log = acc[t]
                posted = 1 / math.prod(l['ask'] for l in rec['legs'])           # unrounded, as in the placer
                allin_mult = rec['contracts'] / rec['stake_allin']               # exact all-in filled multiple
                y = rec['fill_yes_price']
                chosen = dict(mult=allin_mult, y=y, allin=rec['stake_allin'], pct=(1 / y) / posted)
                g = dict(json=json, TAG=t, rid='replay', mt='replay', posted=posted, chosen=chosen,
                         now=lambda: 'replay', round=round)
                exec(blk, g)
                rows = [json.loads(x) for x in open(os.path.join(tmp, 'rfq_quotes.jsonl'))]
                last = rows[-1]
                logged = last['pct_of_posted_allin']; want = rec['pct_of_posted']
                ok = last.get('event') == 'pre_accept' and logged is not None and abs(logged - want) < 1e-9
                if not ok: fails.append(f'{name}/{t}: logged {logged} vs receipt {want}')
                if name == 'pp3.py':
                    old_logged = max(log['all_quotes'], key=lambda q: q['allin_mult'])['pct_of_posted']
                    print(f'  {t}: logged all-in {logged} | receipt {want} | old log pct (pre-fee, 3dp) {old_logged} | {"OK" if ok else "MISMATCH"}')
        finally:
            os.chdir(cwd)
    shutil.rmtree(tmp)
    print('FAIL' if fails else 'PASS: selection unchanged on all saved rounds; logged all-in pct matches receipts')
    for x in fails: print(' -', x)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
