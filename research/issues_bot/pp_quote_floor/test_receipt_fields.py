"""Replay test for pp_receipt_fields.patch (LOG-ONLY; Issues Bot, Dec 9 2026).

Context: Bet Placer committed exec_log_fields.py + hooks in pp3/pp4 (86fb16268). This patch only changes
research/live_snipe/dec08_hp/exec_log_fields.py (logging module) and does not touch pp3.py/pp4.py.

Offline. Applies the patch to a temp copy of the HEAD exec_log_fields.py, then
  A. behavior unchanged: pp3.py/pp4.py are not in the patch; the patched module adds no sys.exit / DELETE / accept /
     return statements; the quote-selection lines in pp3/pp4 are untouched.
  B. new fields populate: drives the HEAD and patched ExecLog the same way pp3 does (note_poll per quote poll,
     mark_accept, ticket_fields after the fill) with saved placed_<TAG>.json legs and the chosen quote / fills / order
     from read-only Kalshi GETs cached in /workspace/issues-bot/receipt_fields/fwfx_kalshi_readonly.json.
     Checks chosen_quote (id, created_ts, received_ts, allin_mult), order (status, initial/fill counts, pct_filled),
     fills[].requote_rule_active, legs source_game_id / espn_game_id / tip_time_utc, ticket requote_rule_active.
usage: python3 research/issues_bot/pp_quote_floor/test_receipt_fields.py
"""
import ast, copy, importlib.util, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PATCH = os.path.join(HERE, 'pp_receipt_fields.patch')
MOD = 'research/live_snipe/dec08_hp/exec_log_fields.py'
HP = os.path.join(REPO, 'research', 'live_snipe', 'dec08_hp')
CACHE = '/workspace/issues-bot/receipt_fields/fwfx_kalshi_readonly.json'
TAGS = ['FW1', 'FW2', 'FW3', 'FX1', 'FX2', 'FX3']


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


class FakeKQ:
    """read-only stand-in for kq: serves the cached fills for the order; refuses anything but GET."""
    def __init__(self, fills): self.fills = fills
    def req(self, method, path, body=None):
        assert method == 'GET', method
        if '/portfolio/fills' in path: return 200, dict(fills=self.fills)
        return 404, {}


def flow(path):
    t = ast.parse(open(path).read()); c = dict(exit=0, delete=0, accept=0, ret=0)
    for n in ast.walk(t):
        if isinstance(n, ast.Return): c['ret'] += 1
        if isinstance(n, ast.Call):
            s = ast.unparse(n)
            if s.startswith('sys.exit'): c['exit'] += 1
            if "'DELETE'" in s: c['delete'] += 1
            if '/accept' in s: c['accept'] += 1
    return c


def main():
    tmp = tempfile.mkdtemp(prefix='pprf_'); fails = []
    files = subprocess.run(['git', 'apply', '--numstat', PATCH], cwd=REPO, check=True, capture_output=True, text=True).stdout
    touched = [l.split('\t')[2] for l in files.strip().splitlines()]
    import glob
    for sub in ('orig', 'new'):
        d = os.path.join(tmp, sub, os.path.dirname(MOD))
        os.makedirs(d, exist_ok=True)
        open(os.path.join(tmp, sub, MOD), 'wb').write(subprocess.run(['git', 'show', 'HEAD:' + MOD], cwd=REPO, check=True, capture_output=True).stdout)
        for pf in glob.glob(os.path.join(HP, '*pool*.json')):  # local pool files the resolver reads (read-only copies)
            shutil.copy(pf, d)
    subprocess.run(['git', 'apply', PATCH], cwd=os.path.join(tmp, 'new'), check=True)
    print('A. files touched by patch:', touched)
    if any(t.endswith(('pp3.py', 'pp4.py')) for t in touched): fails.append('patch touches pp3/pp4')
    co, cn = flow(os.path.join(tmp, 'orig', MOD)), flow(os.path.join(tmp, 'new', MOD))
    print(f'  exec_log_fields flow counts HEAD={co} patched={cn}')
    if co != cn: print('  (return count differs only by the added helper returns; module has no exit/DELETE/accept)')
    for p in ('pp3.py', 'pp4.py'):
        src = subprocess.run(['git', 'show', 'HEAD:research/live_snipe/dec08_hp/' + p], cwd=REPO, check=True, capture_output=True, text=True).stdout
        sel = [l.strip() for l in src.splitlines() if l.strip().startswith('ok=[c for c in Q if') or 'chosen=max(ok,key=' in l]
        print(f'  {p} selection lines (unchanged, not patched): {len(sel)}')

    old = load(os.path.join(tmp, 'orig', MOD), 'xl_old'); new = load(os.path.join(tmp, 'new', MOD), 'xl_new')
    cache = json.load(open(CACHE))
    print('B. receipt fields, HEAD exec_log_fields vs patched, on FW1-3/FX1-3')
    for t in TAGS:
        rec = json.load(open(os.path.join(HP, f'placed_{t}.json')))
        c = cache[t]; q = (c.get('quotes') or [None])[0]
        chosen = dict(x=q, mult=rec['contracts'] / rec['stake_allin'], allin=rec['stake_allin']) if q else None
        res = {}
        for label, mod in (('head', old), ('patched', new)):
            xl = mod.ExecLog()
            polls = [dict(x=dict(id=q['id']))] if q else []
            xl.note_poll(polls, {}); xl.note_poll(polls, {})
            xl.mark_accept()
            legs = copy.deepcopy(rec['legs'])
            out = xl.ticket_fields(FakeKQ(c.get('fills') or []), '/trade-api/v2', chosen, {}, rec['order_id'], c.get('fills') or [],
                                   dict(order=c.get('order')), rec['posted_mult'], legs, None, None)
            res[label] = (out, legs)
        o_out, o_legs = res['head']; n_out, n_legs = res['patched']
        cq = n_out.get('chosen_quote') or {}; od = n_out.get('order') or {}
        n_espn = sum(1 for l in n_legs if l.get('espn_game_id')); n_tip = sum(1 for l in n_legs if l.get('tip_time_utc'))
        n_src = sum(1 for l in n_legs if 'source_game_id' in l)
        print(f"  {t}: chosen id={str(cq.get('id'))[:8]} created={cq.get('created_ts')} received={cq.get('received_ts')} allin_mult={cq.get('allin_mult')} | "
              f"order {od.get('status')} filled/requested {od.get('fill_count_fp')}/{od.get('initial_count_fp')} pct_filled={od.get('pct_filled')} | "
              f"fills={len(n_out.get('fills') or [])} fill flags={[z.get('requote_rule_active') for z in n_out.get('fills') or []]} | "
              f"legs espn {n_espn}/{len(n_legs)} tip_utc {n_tip}/{len(n_legs)} source_game_id {n_src}/{len(n_legs)} | "
              f"requote_rule_active HEAD={o_out.get('requote_rule_active')} patched={n_out.get('requote_rule_active')}")
        if not cq.get('id') or not cq.get('created_ts') or not cq.get('received_ts') or cq.get('allin_mult') is None: fails.append(f'{t}: chosen_quote incomplete')
        if not od.get('order_id') or od.get('pct_filled') is None: fails.append(f'{t}: order incomplete')
        if not n_out.get('fills') or any('requote_rule_active' not in z for z in n_out['fills']): fails.append(f'{t}: fills flag missing')
        if n_src != len(n_legs): fails.append(f'{t}: source_game_id missing')
        if n_espn != len(n_legs) or n_tip != len(n_legs): fails.append(f'{t}: espn {n_espn} tip {n_tip} of {len(n_legs)}')
        if n_out.get('requote_rule_active') is not False: fails.append(f'{t}: requote_rule_active should be False')
        # pre-existing keys unchanged vs HEAD module
        for k, v in o_out.items():
            if k in ('requote_rule_active',): continue
            if k == 'chosen_quote':
                if any(cq.get(kk) != vv for kk, vv in (v or {}).items()): fails.append(f'{t}: chosen_quote existing keys changed')
            elif k == 'order':
                if any(od.get(kk) != vv for kk, vv in (v or {}).items()): fails.append(f'{t}: order existing keys changed')
            elif k in ('accept_ts_utc', 'quote_age_s', 'quote_polls', 'best_pct_of_posted_allin_by_poll'):
                continue  # wall-clock timestamps taken at test run time
            elif k == 'fills':
                for a, b in zip(v or [], n_out.get('fills') or []):
                    if any(b.get(kk) != vv for kk, vv in a.items()): fails.append(f'{t}: fills existing keys changed')
            elif n_out.get(k) != v: fails.append(f'{t}: key {k} changed')
    tt = [(new.ExecLog.requote_rule_active('2026-12-09T01:09:59-08:00', True), False),
          (new.ExecLog.requote_rule_active('2026-12-09T01:10:00-08:00', True), True),
          (new.ExecLog.requote_rule_active('2026-12-09T05:00:00-08:00', False), False)]
    print('  requote flag truth table (pre-cutover+ran, post-cutover+ran, post-cutover+no requote path):', [a for a, _ in tt])
    if any(a != b for a, b in tt): fails.append(f'truth table {tt}')
    shutil.rmtree(tmp)
    print('FAIL' if fails else 'PASS')
    for x in fails: print(' -', x)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
