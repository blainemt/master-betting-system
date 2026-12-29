"""Dry-run test for pp_quote_floor.patch (Issues Bot, Dec 9 2026).

Offline only: copies the three patched files' originals into a temp dir, applies the patch there,
imports the patched preplacement_check from the temp dir, and replays the saved RFQ quote logs
for the Dec 8 evening wave (FW1-FW3, FX1-FX3) from research/live_snipe/dec08_hp/rfq_quotes.jsonl
plus the receipts placed_<TAG>.json. It also evaluates the exact candidate-filter expressions
taken from the patched pp3.py/pp4.py source (before vs after) with hostile env values.
No network, no Kalshi calls, nothing in the repo is modified.
usage: python3 research/issues_bot/pp_quote_floor/test_quote_floor.py
"""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PATCH = os.path.join(HERE, 'pp_quote_floor.patch')
HP = os.path.join(REPO, 'research', 'live_snipe', 'dec08_hp')
FILES = ['research/live_snipe/preplacement_check.py', 'research/live_snipe/dec08_hp/pp3.py', 'research/live_snipe/dec08_hp/pp4.py']
TAGS = ['FW1', 'FW2', 'FW3', 'FX1', 'FX2', 'FX3']
EXPECT_REJECT = {'FW1', 'FW2', 'FW3', 'FX1', 'FX2'}   # all-in pct of posted 0.28/0.36/0.57/0.43/0.41
EXPECT_PASS = {'FX3'}                                 # 0.80


def staged():
    tmp = tempfile.mkdtemp(prefix='ppqf_')
    for f in FILES:
        os.makedirs(os.path.dirname(os.path.join(tmp, f)), exist_ok=True)
        shutil.copy(os.path.join(REPO, f), os.path.join(tmp, f))
    subprocess.run(['git', 'apply', PATCH], cwd=tmp, check=True)
    return tmp


def ok_expr(path):
    """the source text of the `ok=[c for c in Q if ...]` candidate filter."""
    for line in open(path):
        if line.lstrip().startswith('ok=[c for c in Q if'):
            expr = line.split('=', 1)[1].strip()
            return expr[:expr.rindex(']') + 1]
    raise AssertionError('candidate filter not found in ' + path)


def stake_neutral(expr):
    expr = expr.replace("1.0<=c['allin']<=1.10", "True")
    expr = expr.replace("float(os.environ.get('ALLIN_LO','1.0'))<=c['allin']<=float(os.environ.get('ALLIN_HI','1.10'))", "True")
    return expr


def accepted_quote_logs():
    out = {}
    for line in open(os.path.join(HP, 'rfq_quotes.jsonl')):
        r = json.loads(line)
        if r.get('tag') in TAGS and r.get('accepted'):
            out[r['tag']] = r
    return out


def main():
    tmp = staged()
    sys.path.insert(0, tmp)
    import research.live_snipe.preplacement_check as pc
    assert pc.__file__.startswith(tmp), pc.__file__
    logs = accepted_quote_logs()
    fails = []
    rows = []
    for tag in TAGS:
        rec = json.load(open(os.path.join(HP, f'placed_{tag}.json')))
        posted = rec['posted_mult']; filled = rec['filled_allin_mult']
        pct = pc.quote_floor_pct(posted, filled)
        try:
            pc.assert_quote_ok(posted, filled); verdict = 'ACCEPT'
        except pc.QuoteFloorRefusal:
            verdict = 'REJECT'
        log = logs[tag]
        # every quote the RFQ received (all-in mult), to see whether any other quote would have passed
        any_pass = any(pc.quote_meets_floor(posted, q['allin_mult']) for q in log['all_quotes'])
        quotes = [dict(allin=q['allin'], mult=q['allin_mult']) for q in log['all_quotes']]
        # quote filter: old rule vs patched rule, evaluated on the logged quotes.
        # The $1.00-1.10 stake window (pp3 hard-coded; pp4 env ALLIN_LO/HI) is neutralised because it is not the
        # pct-of-posted floor: FX1-FX3 were ~$2.3 stakes and pp3's fixed window would exclude them regardless.
        env = dict(os.environ, MINALLIN='0', ALLIN_LO='0', ALLIN_HI='100', QUOTE_FLOOR_PCT='0', MINPCT='0')
        res = {}
        for placer in ('pp3', 'pp4'):
            b_expr = stake_neutral(ok_expr(os.path.join(REPO, 'research/live_snipe/dec08_hp', placer + '.py')))
            a_expr = stake_neutral(ok_expr(os.path.join(tmp, 'research/live_snipe/dec08_hp', placer + '.py')))
            g = dict(Q=quotes, posted=posted, MINALLIN=0.0, os=type('O', (), {'environ': env})(), float=float,
                     quote_meets_floor=pc.quote_meets_floor)
            res[placer] = (len(eval(b_expr, g)), len(eval(a_expr, g)))
        rows.append((tag, posted, filled, pct, verdict, log.get('min_allin_mult'), any_pass, res))
        want = 'REJECT' if tag in EXPECT_REJECT else 'ACCEPT'
        if verdict != want: fails.append(f'{tag}: got {verdict}, want {want}')
        for placer, (b, a) in res.items():
            if want == 'REJECT' and a != 0: fails.append(f'{tag}/{placer}: patched filter kept {a} quotes')
            if want == 'ACCEPT' and a == 0: fails.append(f'{tag}/{placer}: patched filter dropped a passing quote')
    # env cannot lower the floor
    os.environ['QUOTE_FLOOR_PCT'] = '0.0'; os.environ['MINPCT'] = '0.0'
    import importlib; importlib.reload(pc)
    if pc.QUOTE_FLOOR_PCT != 0.60 or pc.quote_meets_floor(100, 59.9): fails.append('env override lowered the floor')
    if not pc.quote_meets_floor(100, 60.0): fails.append('boundary 60% should pass')

    print(f"{'tag':4} {'posted':>7} {'allin_x':>8} {'pct':>6} {'floor':6} {'MINALLIN_used':>13} any_quote_passes  pp3 old->new  pp4 old->new")
    for tag, posted, filled, pct, verdict, m, anyp, res in rows:
        print(f"{tag:4} {posted:7.2f} {filled:8.2f} {pct:6.4f} {verdict:6} {str(m):>13} {str(anyp):>16}  {res['pp3'][0]}->{res['pp3'][1]:<10} {res['pp4'][0]}->{res['pp4'][1]}")
    shutil.rmtree(tmp)
    if fails:
        print('FAIL'); [print(' -', f) for f in fails]; return 1
    print('PASS: floor rejects FW1, FW2, FW3, FX1, FX2 and keeps FX3; env cannot lower it')
    return 0


if __name__ == '__main__':
    sys.exit(main())
