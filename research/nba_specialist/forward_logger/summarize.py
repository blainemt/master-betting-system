"""Cumulative paper forward-test scorecard over every graded slate in logs/ (or dryrun/).

Writes forward_logger/summary.json + summary.md (dry-run: dryrun/summary.json + dryrun/summary.md).
Unit of evidence = game (game-clustered bootstrap, B=1000, seed 20261217). Pick snapshot = last pre-tip snapshot per (ticker, side).
DNP legs are excluded from hit-rate / Brier / log-loss and reported separately. Fee = 0.07*a*(1-a) (lowalt_yes convention).
Preregistered definitions: research/nba_specialist/forward_logger/PREREG.md.
"""
import collections, json, math, random
from pathlib import Path
import fl_common as C

GATE = 100
B = 1000


def _games(xs): return len({x['event_id'] for x in xs})


def clip(p): return min(max(p, 1e-4), 1 - 1e-4)


def roi(xs):
    cost = sum(x['ask'] + C.kalshi_fee(x['ask']) for x in xs)
    pnl = sum((1 if x['hit'] else 0) - x['ask'] - C.kalshi_fee(x['ask']) for x in xs)
    return None if not cost else round(pnl / cost, 4)


def boot(xs, stat, seed=20261217):
    by = collections.defaultdict(list)
    for x in xs: by[x['event_id']].append(x)
    gs = list(by.values())
    if len(gs) < 5: return None
    rng = random.Random(seed); vals = []
    for _ in range(B):
        s = [r for _ in gs for r in gs[rng.randrange(len(gs))]]
        v = stat(s)
        if v is not None: vals.append(v)
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals)) - 1], 4)] if vals else None


def seg(xs, ci=True):
    if not xs: return dict(n=0, games=0)
    n = len(xs); h = sum(x['hit'] for x in xs) / n; ask = sum(x['ask'] for x in xs) / n
    o = dict(n=n, games=_games(xs), hit=round(h, 4), ask=round(ask, 4), hit_minus_ask=round(h - ask, 4), roi=roi(xs))
    cp = [x['cal_p'] for x in xs if x.get('cal_p') is not None]
    if cp: o['cal_p'] = round(sum(cp) / len(cp), 4)
    if ci: o['hit_minus_ask_ci'] = boot(xs, lambda s: sum(x['hit'] - x['ask'] for x in s) / len(s))
    return o


def scores(xs, key):
    ys = [x for x in xs if x.get(key) is not None]
    if not ys: return dict(n=0)
    br = sum((x[key] - x['hit']) ** 2 for x in ys) / len(ys)
    ll = -sum(x['hit'] * math.log(clip(x[key])) + (1 - x['hit']) * math.log(1 - clip(x[key])) for x in ys) / len(ys)
    return dict(n=len(ys), games=_games(ys), mean_p=round(sum(x[key] for x in ys) / len(ys), 4), hit=round(sum(x['hit'] for x in ys) / len(ys), 4),
                brier=round(br, 5), logloss=round(ll, 5))


def diff_ci(xs, a, b, metric='brier'):
    ys = [x for x in xs if x.get(a) is not None and x.get(b) is not None]
    def f(s):
        if metric == 'brier': return sum((x[a] - x['hit']) ** 2 - (x[b] - x['hit']) ** 2 for x in s) / len(s)
        L = lambda p, y: -(y * math.log(clip(p)) + (1 - y) * math.log(1 - clip(p)))
        return sum(L(x[a], x['hit']) - L(x[b], x['hit']) for x in s) / len(s)
    if not ys: return dict(n=0)
    return dict(n=len(ys), games=_games(ys), diff=round(f(ys), 5), ci=boot(ys, f))


def kept_dropped(xs, drop):
    return dict(kept=seg([x for x in xs if not drop(x)]), dropped=seg([x for x in xs if drop(x)]))


def build(root, dry=False):
    root = Path(root)
    dates = sorted(p.name for p in root.iterdir() if p.is_dir() and (p / 'graded_ladder.jsonl').exists()) if root.exists() else []
    if not dry: dates = [d for d in dates if d >= C.FORWARD_START]
    legs, games, inj = [], [], []
    for d in dates:
        legs += C.read_jsonl(root / d / 'graded_ladder.jsonl'); games += C.read_jsonl(root / d / 'graded_games.jsonl')
        inj += [r for r in C.read_jsonl(root / d / 'graded_injuries.jsonl') if r.get('is_consensus_latest')]
    G = [x for x in legs if x.get('hit') is not None and x.get('ask') is not None and 0 < x['ask'] < 1]
    dnp = sum(1 for x in legs if x.get('result') == 'DNP')
    S = dict(generated_pt=C.iso(C.now_pt()), dry_run=dry, dates=dates, legs_graded=len(G), legs_dnp=dnp, legs_ungraded=len(legs) - len(G) - dnp,
             kalshi_box_mismatch=sum(1 for x in legs if x.get('grade_mismatch')))
    fin = [g for g in games if g['final']]
    S['holdout_gate'] = dict(gate=GATE, final_games=len(fin), clean_blowout_games=sum(g['clean_blowout_game'] for g in fin),
                             clean_qdtd_games=sum(g['clean_qdtd_game'] for g in fin),
                             holdout_eligible_games=sum(1 for g in fin if g.get('holdout_eligible')))
    pr = collections.defaultdict(lambda: [0, 0])
    for r in inj:
        if r.get('played') is None: continue
        pr[r['status']][0] += int(r['played']); pr[r['status']][1] += 1
    S['play_rates'] = {s: dict(n=v[1], played=v[0], rate=round(v[0] / v[1], 3) if v[1] else None) for s, v in sorted(pr.items())}
    # (a) low alt YES miss-rate drop
    LAY = [x for x in G if x['side'] == 'yes' and x['ask'] >= 0.85]
    S['a_lowalt_yes_miss15'] = dict(all=seg(LAY), **kept_dropped(LAY, lambda x: x['flag_drop_lowalt_yes_miss15']),
                                    lowalt_thr_subset=kept_dropped([x for x in LAY if x.get('is_lowalt_yes_thr')], lambda x: x['flag_drop_lowalt_yes_miss15']))
    # (b) 40% empirical blend
    BL = [x for x in LAY if x.get('blend40_used_hist') and x.get('cal_p') is not None]
    S['b_blend40'] = dict(cal_p=scores(BL, 'cal_p'), blend40=scores(BL, 'cal_p_blend40'), raw=scores(BL, 'raw_model_p'), ask=scores(BL, 'ask'),
                          brier_blend_minus_cal=diff_ci(BL, 'cal_p_blend40', 'cal_p'), logloss_blend_minus_cal=diff_ci(BL, 'cal_p_blend40', 'cal_p', 'll'))
    # (c) model_below_ask
    S['c_model_below_ask'] = dict(lowalt_yes=kept_dropped([x for x in LAY if x.get('model_below_ask') is not None], lambda x: x['model_below_ask']),
                                  ask85_no=kept_dropped([x for x in G if x['side'] == 'no' and x['ask'] >= 0.85 and x.get('model_below_ask') is not None], lambda x: x['model_below_ask']))
    # (d) >15% trap filter, both sides
    S['d_trap_miss_gt15'] = {f'{side}_{lab}': kept_dropped([x for x in G if x['side'] == side and cond(x)], lambda x: x['flag_trap_miss_gt15'])
                             for side in ('yes', 'no') for lab, cond in (('ask85', lambda x: x['ask'] >= 0.85), ('ask70_85', lambda x: 0.70 <= x['ask'] < 0.85), ('all', lambda x: True))}
    # (e) mid/main 40-60c calibration + anchor -> alt ladder edge
    MID = [x for x in G if x.get('is_mid_40_60')]
    S['e_mid_40_60'] = {side: dict(seg=seg([x for x in MID if x['side'] == side]), raw=scores([x for x in MID if x['side'] == side], 'raw_model_p'),
                                   cal=scores([x for x in MID if x['side'] == side], 'cal_p'), ask=scores([x for x in MID if x['side'] == side], 'ask'))
                        for side in ('yes', 'no')}
    bins = collections.defaultdict(list)
    for x in MID:
        if x.get('raw_model_p') is not None: bins[min(9, int(x['raw_model_p'] * 10))].append(x)
    S['e_mid_raw_calibration_bins'] = {f'{b/10:.1f}-{(b+1)/10:.1f}': dict(n=len(v), mean_raw=round(sum(x['raw_model_p'] for x in v) / len(v), 4),
                                       hit=round(sum(x['hit'] for x in v) / len(v), 4), ask=round(sum(x['ask'] for x in v) / len(v), 4)) for b, v in sorted(bins.items())}
    idx = collections.defaultdict(list)
    for x in G: idx[x['ladder_key']].append(x)
    anchors = {}
    for x in MID:
        anchors.setdefault(x['ladder_key'], []).append(x)
    def steps(flag, lo, hi):
        out = []
        for k, ans in anchors.items():
            if any(flag(a) for a in ans): out += [s for s in idx[k] if lo <= s['ask'] < hi]
        return out
    S['e_anchor_to_alt'] = {}
    for lab, flag in (('raw_edge_ge10', lambda a: a.get('raw_model_p') is not None and a['raw_model_p'] - a['ask'] >= 0.10),
                      ('cal_edge_ge10', lambda a: a.get('cal_p') is not None and a['cal_p'] - a['ask'] >= 0.10),
                      ('all_anchors', lambda a: True)):
        S['e_anchor_to_alt'][lab] = dict(anchors=seg([a for ans in anchors.values() for a in ans if flag(a)], ci=False),
                                         alt_70_85=seg(steps(flag, 0.70, 0.85)), alt_85_95=seg(steps(flag, 0.85, 0.95)))
    S['e_baseline_alt'] = dict(alt_70_85=seg([x for x in G if 0.70 <= x['ask'] < 0.85], ci=False), alt_85_95=seg([x for x in G if 0.85 <= x['ask'] < 0.95], ci=False))
    # (f) report item 6 cohort: 85-95% NO legs with a Q/DTD teammate
    NO = [x for x in G if x['side'] == 'no' and x.get('cal_p') is not None and 0.85 <= x['cal_p'] < 0.95]
    S['f_no85_95_qdtd_cohort'] = dict(with_qdtd=dict(seg=seg([x for x in NO if x.get('has_qdtd_teammate')]), cal=scores([x for x in NO if x.get('has_qdtd_teammate')], 'cal_p'),
                                                     raw=scores([x for x in NO if x.get('has_qdtd_teammate')], 'raw_model_p'), mix=scores([x for x in NO if x.get('has_qdtd_teammate')], 'p_mix')),
                                      without=dict(seg=seg([x for x in NO if not x.get('has_qdtd_teammate')]), cal=scores([x for x in NO if not x.get('has_qdtd_teammate')], 'cal_p')),
                                      mix_minus_raw_logloss=diff_ci([x for x in NO if x.get('has_qdtd_teammate')], 'p_mix', 'raw_model_p', 'll'))
    out = root.parent / 'summary' if not dry else root / 'summary'
    C.write_json(Path(str(out) + '.json'), S)
    with open(str(out) + '.md', 'w') as fh: fh.write(render(S))
    return dict(dates=len(dates), legs_graded=len(G), clean_blowout_games=S['holdout_gate']['clean_blowout_games'],
                clean_qdtd_games=S['holdout_gate']['clean_qdtd_games'], summary_md=str(out) + '.md')


def _f(s):
    if not s or not s.get('n'): return 'n=0'
    ci = s.get('hit_minus_ask_ci')
    return (f"n={s['n']} g={s['games']} hit={s['hit']:.3f} ask={s['ask']:.3f} hit-ask={s['hit_minus_ask']:+.3f}"
            + ((f" CI[{ci[0]:+.3f},{ci[1]:+.3f}]" if ci else ' CI n/a(<5 games)') if 'hit_minus_ask_ci' in s else '') + f" roi={s['roi']:+.3f}")


def _sc(s):
    return 'n=0' if not s or not s.get('n') else f"n={s['n']} g={s['games']} mean_p={s['mean_p']:.3f} hit={s['hit']:.3f} Brier={s['brier']:.4f} LL={s['logloss']:.4f}"


def render(S):
    L = [f"# NBA paper forward-test scorecard ({'DRY RUN — not holdout' if S['dry_run'] else 'forward holdout from ' + C.FORWARD_START})", '',
         f"Generated {S['generated_pt']} PT. Dates: {', '.join(S['dates']) or 'none yet'}. Paper only; nothing here is a betting signal until the preregistered gate passes.", '',
         '## Holdout gate (target 100 clean games)', '',
         f"- Final games logged: {S['holdout_gate']['final_games']} (holdout-eligible {S['holdout_gate']['holdout_eligible_games']})",
         f"- Clean blowout-minutes games (T-5 close spread + confirmed starters both teams): **{S['holdout_gate']['clean_blowout_games']} / 100**",
         f"- Clean Q/DTD-mixture games (injury snapshots at <=T-30 and <=T-5 + graded legs): **{S['holdout_gate']['clean_qdtd_games']} / 100**",
         f"- Legs graded {S['legs_graded']}, DNP {S['legs_dnp']}, ungraded {S['legs_ungraded']}, Kalshi-vs-box mismatches {S['kalshi_box_mismatch']}", '',
         '## Q/DTD empirical play rates (consensus status at last pre-tip capture)', '', '| Status | n | played | rate |', '|---|---|---|---|']
    for s, v in S['play_rates'].items(): L.append(f"| {s} | {v['n']} | {v['played']} | {v['rate']} |")
    a = S['a_lowalt_yes_miss15']
    L += ['', '## (a) Low alt YES (ask >= .85): drop if hist_miss_rate >= 15% (n_prior >= 5)', '', f"- all: {_f(a['all'])}", f"- kept: {_f(a['kept'])}", f"- dropped: {_f(a['dropped'])}",
          f"- lowalt-threshold subset kept: {_f(a['lowalt_thr_subset']['kept'])}", f"- lowalt-threshold subset dropped: {_f(a['lowalt_thr_subset']['dropped'])}"]
    b = S['b_blend40']
    L += ['', '## (b) 0.6*cal_p + 0.4*(1 - hist_miss_rate) on low alt YES', '', f"- cal_p: {_sc(b['cal_p'])}", f"- blend40: {_sc(b['blend40'])}", f"- raw: {_sc(b['raw'])}", f"- ask: {_sc(b['ask'])}",
          f"- Brier blend-cal: {b['brier_blend_minus_cal']}", f"- LogLoss blend-cal: {b['logloss_blend_minus_cal']}"]
    c = S['c_model_below_ask']
    L += ['', '## (c) model_below_ask filter (drop when cal_p < ask)', '', f"- low alt YES kept: {_f(c['lowalt_yes']['kept'])}", f"- low alt YES dropped: {_f(c['lowalt_yes']['dropped'])}",
          f"- NO ask>=.85 kept: {_f(c['ask85_no']['kept'])}", f"- NO ask>=.85 dropped: {_f(c['ask85_no']['dropped'])}"]
    L += ['', '## (d) >15% prior-miss trap filter (YES and NO)', '']
    for k, v in S['d_trap_miss_gt15'].items(): L += [f"- {k} kept: {_f(v['kept'])}", f"- {k} dropped: {_f(v['dropped'])}"]
    L += ['', '## (e) 40-60c mid/main line calibration and anchor -> alt ladder', '']
    for side, v in S['e_mid_40_60'].items():
        L += [f"- {side.upper()} mid: {_f(v['seg'])}", f"  - raw {_sc(v['raw'])}", f"  - cal {_sc(v['cal'])}", f"  - ask {_sc(v['ask'])}"]
    L += ['', '| raw p bin (mid legs) | n | mean raw | hit | ask |', '|---|---|---|---|---|']
    for k, v in S['e_mid_raw_calibration_bins'].items(): L.append(f"| {k} | {v['n']} | {v['mean_raw']} | {v['hit']} | {v['ask']} |")
    L += ['']
    for k, v in S['e_anchor_to_alt'].items():
        L += [f"- anchors {k}: {_f(v['anchors'])}", f"  - same-ladder alt 70-85c: {_f(v['alt_70_85'])}", f"  - same-ladder alt 85-95c: {_f(v['alt_85_95'])}"]
    L += [f"- baseline all alt 70-85c: {_f(S['e_baseline_alt']['alt_70_85'])}", f"- baseline all alt 85-95c: {_f(S['e_baseline_alt']['alt_85_95'])}"]
    f = S['f_no85_95_qdtd_cohort']
    L += ['', '## (f) 85-95% NO legs with a Q/DTD teammate (report item 6 watch cohort)', '', f"- with Q/DTD mate: {_f(f['with_qdtd']['seg'])}",
          f"  - cal {_sc(f['with_qdtd']['cal'])}", f"  - raw {_sc(f['with_qdtd']['raw'])}", f"  - p_mix {_sc(f['with_qdtd']['mix'])}",
          f"- without: {_f(f['without']['seg'])}", f"- LL p_mix - raw: {f['mix_minus_raw_logloss']}", '']
    return '\n'.join(L) + '\n'
