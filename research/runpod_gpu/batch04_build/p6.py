
# ----------------------------------------------------------------------------- stage C report
def fmt(x, nd=4):
    if x is None: return '-'
    try:
        if isinstance(x, (float, np.floating)) and not np.isfinite(x): return '-'
        if isinstance(x, (int, np.integer)): return str(int(x))
        return f'{float(x):.{nd}f}'
    except Exception:
        return str(x)

def write_md(rep, path):
    A = [].append
    lines: list = []
    A = lines.append
    A('# Runpod GPU Batch 04 - Blowout-Minutes / Vacated-Usage Regime Models + 10M-Trial CUDA Kalshi Floor-Test Grid Optimizer')
    A('')
    A(f"Generated {rep['generated']} PT. Research only; safe exported files only; core 6 sports (NCAAB shadow-only).")
    A('')
    A(f"Device: {rep['env'].get('gpu_name')} | torch {rep['env'].get('torch')} | Stage B trials simulated: {rep['stage_b'].get('trials_simulated')}")
    A('')
    A('## Stage A - regime model scores (Brier delta vs market ask; positive = model better)')
    A('')
    A('| split | sport | dim | segment | n | hit | ask | ask Brier | resid-MLP dBrier | XGB dBrier | CatB dBrier | LGB(cpu) dBrier | Ens dBrier | EnsShrink dBrier |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in rep['stage_a']['segments']:
        if r['dim'] not in ('all', 'blowout', 'blowout_x_side', 'prot', 'vacated', 'usage', 'realized_margin_expost_diagnostic', 'favdog'): continue
        if r['sport'] not in ('ALL', 'NBA', 'NHL', 'NFL'): continue
        A(f"| {r['split']} | {r['sport']} | {r['dim']} | {r['segment']} | {r['n']} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('ask_brier'),5)} | " +
          ' | '.join(fmt(r.get(m + '_brier_delta_vs_ask'), 5) for m in ['torch_resid', 'xgboost_cuda', 'catboost_gpu', 'lightgbm_cpu', 'ensemble', 'ens_shrink']) + ' |')
    A('')
    A('## Promotion gate (hardened)')
    A('')
    A('PROMOTE only if ALL: forward_n >= 50 AND forward_wins >= 3 AND forward_losses >= 3; walk-forward OOS min(game,date)-clustered t >= 2.0 AND forward min(game,date)-clustered t >= 3.0; forward Bonferroni p < 0.05; forward BH q < 0.05; forward Brier delta vs ask > 0; positive EV after fee in both; sport not NCAAB; real market asks only (synthetic/p0 baselines capped at SHADOW).')
    A('')
    cs = rep['stage_a']['candidates']
    cnt = {}
    for c in cs: cnt[c['status']] = cnt.get(c['status'], 0) + 1
    A(f"Candidates evaluated: {len(cs)}; status counts: {json.dumps(cnt)}")
    A('')
    A('| status | segment | sport | rule | WF n | WF EV | WF min t | Fwd n | Fwd W/L | Fwd EV | Fwd min t | Bonf p | BH q | Fwd Brier delta | reasons |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    order = {'PROMOTE': 0, 'SHADOW': 1, 'REJECT': 2}
    srt = sorted(cs, key=lambda c: (order.get(c['status'], 3), -((c['forward'] or {}).get('t_min_clustered') or -99)))
    for c in srt[:60]:
        w = c['wf']; f = c['forward'] or {}
        A(f"| {c['status']} | {c['segment']} | {c['sport']} | {c['rule']} | {w.get('n')} | {fmt(w.get('ev_per_contract_after_fee'))} | {fmt(w.get('t_min_clustered'),2)} | " +
          f"{f.get('n', 0)} | {f.get('wins', 0)}/{f.get('losses', 0)} | {fmt(f.get('ev_per_contract_after_fee'))} | {fmt(f.get('t_min_clustered'),2)} | {fmt(c.get('forward_bonf_p'))} | {fmt(c.get('forward_bh_q'))} | {fmt(f.get('brier_delta_vs_ask_segment'),5)} | {'; '.join(c['reasons'])[:220]} |")
    A('')
    A('## Stage B - Floor-Test Grid (payout derived from each ticket combined leg price; Kalshi fee included)')
    A('')
    sb = rep['stage_b']
    A(f"Feasible ticket configs: {sb.get('n_configs')}; infeasible target/floor combos: {len(sb.get('infeasible', []))}.")
    A('')
    A('| target | floor | regime | df | stress | legs | gross mult | net mult (hc .90) | p_win | indep true | corr uplift | EV/$ | Kelly f |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in sb.get('grid_view', []):
        A(f"| {r['target']} | {r['floor']} | {r['regime']} | {r['copula_df']} | {r['stress']} | {r['n_legs']} | {fmt(r['gross_multiple'],2)} | {fmt(r['net_payout_multiple'],2)} | {fmt(r['p_win'],5)} | {fmt(r['indep_product_true'],5)} | {fmt(r['corr_uplift_vs_indep'],3)} | {fmt(r['ev_per_dollar'])} | {fmt(r['kelly_f'],4)} |")
    A('')
    A('## Portfolio (best sizing per horizon by median final bankroll, haircut 0.90)')
    A('')
    A('| horizon | regime | df | stress | sizing | median final | p05 final | p(loss) | p(ruin) | median maxDD | p(any hit) | median slates to first hit |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in sb.get('portfolio_view', []):
        A(f"| {r['horizon_slates']} | {r['regime']} | {r['copula_df']} | {r['stress']} | {r['sizing']} | {fmt(r['median_final_bankroll'],2)} | {fmt(r['p05_final_bankroll'],2)} | {fmt(r['p_loss'])} | {fmt(r['p_ruin_below_1'])} | {fmt(r['median_max_drawdown'])} | {fmt(r['p_any_hit'])} | {fmt(r['median_slates_to_first_hit'],1)} |")
    A('')
    A('## Notes')
    A('')
    for n in rep.get('notes', []): A(f'- {n}')
    with open(path, 'w') as f: f.write('\n'.join(lines) + '\n')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', default='/root/batch04/data')
    ap.add_argument('--out-dir', default='/root/batch04/out')
    ap.add_argument('--trials', type=int, default=10000000)
    ap.add_argument('--smoke', action='store_true')
    ap.add_argument('--cpu', action='store_true')
    ap.add_argument('--skip-a', action='store_true')
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = 'cuda' if gpu else 'cpu'
    env = {'torch': torch.__version__, 'cuda_available': torch.cuda.is_available(), 'device_used': device,
           'gpu_name': torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    for mod in ['xgboost', 'lightgbm', 'catboost', 'numpy', 'pandas', 'scipy', 'sklearn', 'pyarrow']:
        try: env[mod] = __import__(mod).__version__
        except Exception as e: env[mod] = f'missing: {e}'
    log('env', json.dumps(env))
    notes = [
        'LightGBM runs on CPU only (device_type=cpu); no LightGBM CUDA probing. XGBoost (device=cuda), CatBoost (task_type=GPU) and PyTorch use the GPU.',
        'All Stage A models learn residuals from the market logit (base margin / init score / residual head), so predictions start at the market ask.',
        'Blowout regime uses pregame expected margin only: NBA f_blowout, NFL f_abs_spread, NHL |close_ml-0.5|*12 (scaled), NCAAB spread line or moneyline-prob scaled. Realized margins from legs_all are used only as an ex-post diagnostic bucket.',
        'Vacated-usage proxy: regulars (listed in >=3 of the previous 5 games of the same game-listing group) absent from the current listing, weighted by prior usage. NBA/NFL listings pool both teams (team labels unavailable) so this is a game-level proxy; NHL uses full dressed rosters with team labels from fs_nhl_dataset.',
        'Favorite/underdog is identifiable pregame only for NCAAB team markets; player props lack team labels, so fav_dog=unknown elsewhere.',
        'Forward fs_parlay_forward_legs lacks f_* features: NBA player state (f_mean, minutes, pace) carried from each player final historical state; blowout regime mostly unknown on forward fs rows.',
        'legs_all.jsonl real graded Kalshi legs (Dec 2026) are an additional forward set with true PROT tickers and real Kalshi asks.',
        'MLB (mlb_wf_legs p0) and NCAAF (ncaaf_oof p0) prices are treated as synthetic/p0 baselines: any candidate touching them is capped at SHADOW.',
        'PROT-style proxy on historical legs = player-prop YES, ask >= 0.80, line <= prior player mean (Batch 01/02 definition).',
        'Stage B pricing fix vs Batch 03: payout multiple = haircut / (P + 0.07*P*(1-P)) where P = prod(leg asks); a ticket maps to target T only when 1/P is in [T, 1.25T). No fixed target multiple is paired with unrelated legs.',
        'Stress: true leg hit probability = leg ask + stress (0, -2, -4, -6 pp); -6 pp matches the real PROT pattern of ~82% realized vs ~88% priced.',
        'Kalshi fee approximated as 0.07*P*(1-P) per $1-payout contract on the combined price.',
    ]
    src = load_sources(args.data_dir)
    src['dd'] = args.data_dir
    seg_rows, cands, ntests = [], [], 0
    meta = {}
    if not args.skip_a:
        df = prepare_stage_a(src, args.out_dir)
        oos, meta = stage_a(df, args.out_dir, device, gpu, args.smoke)
        seg_rows, cands, ntests = stage_a_eval(oos)
        log(f'stage A eval: segments {len(seg_rows)}, candidates {len(cands)}, PROMOTE {sum(c["status"]=="PROMOTE" for c in cands)}')
    trials = args.trials
    grid, infeasible, port, total = stage_b(args.out_dir, device, trials, args.smoke)
    grid_view = []
    if len(grid):
        gv = grid[(grid.haircut == 0.90) & (grid.het == 'homogeneous') & (grid.stress.isin([0.0, -0.06])) & (grid.copula_df.isin([3.0, float('inf')]))]
        grid_view = gv.sort_values(['target', 'floor', 'regime', 'stress']).to_dict('records')[:400]
    pview = []
    for hz, rows in port.get('horizons', {}).items():
        pr = pd.DataFrame(rows)
        if len(pr) == 0: continue
        pr = pr[pr.stress.isin([0.0, -0.06]) & pr.copula_df.isin([3.0, float('inf')])]
        for (rg, dfv, st), sub in pr.groupby(['regime', 'copula_df', 'stress']):
            pview.append(sub.sort_values('median_final_bankroll', ascending=False).iloc[0].to_dict())
    rep = {
        'generated': time.strftime('%Y-%m-%d %H:%M:%S'), 'env': env, 'args': vars(args),
        'stage_a': {'meta': meta, 'segments': seg_rows, 'candidates': cands, 'n_tests': ntests,
                    'status_counts': {s: sum(c['status'] == s for c in cands) for s in ['PROMOTE', 'SHADOW', 'REJECT']}},
        'stage_b': {'trials_simulated': total, 'n_configs': int(grid[['regime', 'floor', 'het', 'target']].drop_duplicates().shape[0]) if len(grid) else 0,
                    'infeasible': infeasible, 'grid_view': grid_view, 'portfolio': port, 'portfolio_view': pview,
                    'rho_empirical_batch03': RHO_EMP},
        'notes': notes,
    }
    jdump(rep, os.path.join(args.out_dir, 'batch04_blowout_usage_parlay_opt_report.json'))
    write_md(rep, os.path.join(args.out_dir, 'batch04_blowout_usage_parlay_opt_report.md'))
    with open(os.path.join(args.out_dir, 'batch04.done'), 'w') as f: f.write('ok\n')
    log('DONE', 'status', rep['stage_a']['status_counts'])

if __name__ == '__main__':
    main()
