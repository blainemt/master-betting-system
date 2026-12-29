"""BUG-032/033/034: Dec 10 GB ladder (negative-edge padding, extra orders, model_floor None). Pure; no network."""
import os, sys, json, subprocess, collections
ROOT = '/workspace/master-betting'
GB = ROOT + '/research/live_snipe/dec10_gb_fun'
HP = ROOT + '/research/live_snipe/dec10_hp'
for p in (GB, HP):
    if p not in sys.path: sys.path.insert(0, p)
import ladder_rules as LR
import leg_log_fields as LLF


def leg(i, ask, p, game=None, player=None):
    return dict(t='KXNBAPTS-26DEC10G%02d-P%02dX-5' % (game if game is not None else i, player if player is not None else i),
                ev='E%d' % i, side='no', ask=ask, bid=ask - 0.01, pre=p, game='G%d' % (game if game is not None else i), lg='nba', src='model_x', sub='s')


def legacy_rung(C, tgt, used):
    """Verbatim selection logic of the Dec 10 build.py (snapshot): negative-edge legs sorted LAST but still taken."""
    pl = lambda c: c['t'].rsplit('-', 2)[1]
    for cap in range(6, 14):
        sel = []; prod = 1; pg = collections.Counter(); pls = set()
        for c in sorted(C, key=lambda c: (c['pre'] <= c['ask'], -c['ask'], -(c['pre'] - c['ask']))):
            if c['t'] in used or pg[c['game']] >= cap or pl(c) in pls: continue
            sel.append(c); pg[c['game']] += 1; pls.add(pl(c)); prod /= c['ask']
            if prod >= tgt * 1.08: break
        if prod >= tgt * 1.08: break
    return sel, prod


def pool():
    # 12 positive-edge legs (ask .88, p .93 -> edge .05 > fee .0074) then 80 negative-edge legs (ask .90, p .88)
    C = [leg(i, 0.88, 0.93) for i in range(12)] + [leg(100 + i, 0.90, 0.88) for i in range(80)]
    return C


def test_leg_with_edge_at_or_below_fee_is_not_ok():
    assert LR.fee_ok(leg(1, 0.88, 0.93))
    assert not LR.fee_ok(leg(1, 0.88, 0.88 + 0.07 * 0.88 * 0.12))      # edge == fee -> out
    assert not LR.fee_ok(leg(1, 0.88, 0.8801))                          # positive but inside fee
    assert not LR.fee_ok(leg(1, 0.90, 0.88))                            # negative edge
    assert not LR.fee_ok(dict(ask=0.9))                                 # no model p


def test_legacy_pads_rung_with_negative_edge_legs_new_skips():
    C = pool()
    sel, prod = legacy_rung(C, 1000, set())
    assert prod >= 1080 and any(not LR.fee_ok(c) for c in sel)          # old behaviour: padded with fee-failing legs
    R = LR.build_rung(C, 1000, set())
    assert R['status'] == 'skipped_pool_exhausted' and R['legs'] == []   # new: skip, never pad


def test_build_rung_uses_only_fee_passing_legs_and_pool_runs_out_across_rungs():
    C = [leg(i, 0.88, 0.93) for i in range(60)] + pool()[12:]
    used = set(); statuses = {}
    for name, tgt in (('GB50', 50), ('GB100', 100), ('GB250', 250), ('GB500', 500)):
        R = LR.build_rung(C, tgt, used)
        statuses[name] = R['status']
        assert all(LR.fee_ok(c) for c in R['legs'])
        used |= {c['t'] for c in R['legs']}
    assert statuses['GB50'] == 'ok'
    assert statuses['GB100'] == 'skipped_pool_exhausted' and statuses['GB500'] == 'skipped_pool_exhausted'                # positive-edge pool ran out before the big rung


def test_rung_legs_are_unique_across_rungs():
    C = [leg(i, 0.90, 0.95) for i in range(60)]
    used = set(); seen = set()
    for tgt in (10, 50):
        R = LR.build_rung(C, tgt, used)
        ts = {c['t'] for c in R['legs']}
        assert not (ts & seen); seen |= ts; used |= ts


def _fill(oid, n, px, fee=0.0):
    return dict(order_id=oid, count_fp=str(n), yes_price_dollars=str(px), fee_cost=str(fee))


def test_second_order_on_one_ticket_is_flagged():
    one = [_fill('a', 300, 0.0032, 0.067)]
    assert LR.order_budget_problems(one) == []
    two = one + [_fill('b', 285.71, 0.0032, 0.0638)]
    p = LR.order_budget_problems(two)
    assert any('2 orders' in x for x in p)
    four = two + [_fill('c', 263.15, 0.0035, 0.064), _fill('d', 162.16, 0.0034, 0.0386)]
    p = LR.order_budget_problems(four)
    assert any('4 orders' in x for x in p) and any('exceeds $1.10' in x for x in p)   # GB250: $3.58 all-in


def test_single_order_over_budget_is_flagged():
    p = LR.order_budget_problems([_fill('a', 1000, 0.0009, 0.30), _fill('a', 300, 0.0009, 0.1)])
    assert p == ['all-in $1.5700 across orders exceeds $1.10'] or any('exceeds' in x for x in p)


def test_order_summary_lists_every_order_and_fill():
    s = LR.order_summary([_fill('a', 300, 0.0032, 0.067), _fill('b', 285.71, 0.0032, 0.0638), _fill('b', 10, 0.0032, 0.001)])
    assert s['n_orders'] == 2 and s['order_ids'] == ['a', 'b'] and len(s['orders'][1]['fills']) == 2


def test_quote_ceiling_matches_one_dollar_ticket():
    assert LR.MAX_ALLIN == 1.10 and LR.MAX_ORDERS == 1


# ---------------------------------------------------------------- model_floor None (BUG-034)
def _rec(floor=None):
    return dict(model_floor=floor, target_multiple=12, slate_date='2026-12-10', order_id='o',
                legs=[dict(model_p=0.91, model_source='model_x'), dict(model_p=0.8407, model_source='model_x'), dict(model_p=None, model_source='market_fallback')])


def test_receipt_with_model_floor_none_is_a_problem_then_fixed(monkeypatch):
    monkeypatch.delenv('MODEL_FLOOR', raising=False)
    r = _rec()
    assert 'model_floor is None' in LR.receipt_problems(r)
    LR.finalize_floor(r, env={})
    assert r['model_floor'] == 0.8407 and r['model_floor_source'] == 'realized_min'
    LR.assert_receipt_complete(r)


def test_assert_receipt_complete_raises_on_none_floor():
    try:
        LR.assert_receipt_complete(_rec())
    except AssertionError as e:
        assert 'model_floor is None' in str(e)
    else:
        raise AssertionError('expected AssertionError')


def test_env_floor_wins_and_existing_floor_not_overwritten():
    assert LR.realized_model_floor(_rec()['legs'], env={'MODEL_FLOOR': '0.8'}) == (0.8, 'env')
    r = _rec(0.85); LR.finalize_floor(r, env={}); assert r['model_floor'] == 0.85


def test_pp3_pp4_helper_finalize_ticket_floor(monkeypatch):
    monkeypatch.delenv('MODEL_FLOOR', raising=False)
    rec = dict(model_floor=None, legs=[dict(model_p=0.93, model_floor=None, model_floor_source='none'),
                                       dict(model_p=0.8407, model_floor=None, model_floor_source='none'),
                                       dict(model_p=None, model_floor=None, model_floor_source='unpriced_leg')])
    LLF.finalize_ticket_floor(rec)
    assert rec['model_floor'] == 0.8407 and rec['model_floor_source'] == 'realized_min'
    assert rec['legs'][0]['model_floor'] == 0.8407 and rec['legs'][2]['model_floor'] is None
    monkeypatch.setenv('MODEL_FLOOR', '0.8')
    rec2 = dict(model_floor=None, legs=[dict(model_p=0.93)])
    LLF.finalize_ticket_floor(rec2)
    assert rec2['model_floor'] == 0.8 and rec2['model_floor_source'] == 'env'


def test_finalize_ticket_floor_never_raises():
    LLF.finalize_ticket_floor(dict(legs=[dict(model_p='x')]))
    LLF.finalize_ticket_floor({})


# ---------------------------------------------------------------- facts from the real GB receipts (skipped if data absent)
def _rcpt(g):
    p = '%s/data/real_bets/dec10_GB%d_receipt.json' % (ROOT, g)
    return json.load(open(p)) if os.path.exists(p) else None


def test_real_gb_receipts_fee_screen_counts():
    exp = {50: 36, 100: 30, 250: 16, 500: 2, 1000: 0}
    for g, n in exp.items():
        r = _rcpt(g)
        if r is None: return
        assert sum(LR.fee_ok(l) for l in r['legs']) == n, g


def test_real_gb250_fills_exceed_budget_via_sidecar():
    p = '%s/data/real_bets/dec10_GB250_receipt_orders.json' % ROOT
    if not os.path.exists(p): return
    s = json.load(open(p))
    assert s['n_orders'] == 4 and abs(s['total_allin'] - 3.5803) < 0.001 and len(s['unlisted_order_ids']) == 3


# ---------------------------------------------------------------- patches stay applicable
def _applies(patch):
    f = ROOT + '/research/bugs/' + patch
    fwd = subprocess.run(['git', 'apply', '--check', f], cwd=ROOT, capture_output=True).returncode == 0
    rev = subprocess.run(['git', 'apply', '--check', '-R', f], cwd=ROOT, capture_output=True).returncode == 0
    return fwd or rev       # not yet applied, or already applied


def test_patches_apply_or_are_applied():
    for p in ('gb_ladder_fee_screen_no_padding.patch', 'gb_ladder_one_order_receipts.patch', 'pp3_pp4_realized_model_floor.patch'):
        assert _applies(p), p


def test_pad_negative_is_explicit_and_labelled():
    C = pool()
    R = LR.build_rung(C, 1000, set(), pad_negative=True)
    assert R['status'] == 'padded_negative_edge' and R['n_fee_fail'] > 0
    assert LR.build_rung(C, 1000, set())['status'] == 'skipped_pool_exhausted'     # default never pads
