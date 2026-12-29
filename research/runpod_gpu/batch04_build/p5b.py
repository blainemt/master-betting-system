
def stage_b(out, device, trials, smoke):
    ckdir = os.path.join(out, 'ckpt_stage_b'); os.makedirs(ckdir, exist_ok=True)
    configs = []; infeasible = []
    for regime in REGIMES:
        for floor in FLOORS:
            for het_name, het_sd in HET.items():
                for T in TARGETS:
                    asks, gross = build_ticket(floor, T, het_sd, np.random.default_rng(int(T * 100 + floor * 1000 + het_sd * 1e4)))
                    if asks is None:
                        infeasible.append({'regime': regime, 'floor': floor, 'het': het_name, 'target': T,
                                           'reason': 'no integer leg count puts combined gross multiple inside [T, 1.25T) with every leg ask >= floor',
                                           'nearest_gross': None if gross is None else round(float(gross), 3)})
                        continue
                    configs.append({'regime': regime, 'floor': floor, 'het': het_name, 'target': T, 'asks': asks, 'gross': gross})
    per = max(200, trials // max(1, len(configs) * len(DFS) * len(STRESS)))
    if smoke: per = min(per, 3000)
    nsim = len(configs) * len(DFS) * len(STRESS)
    log(f'stage B configs {len(configs)} feasible tickets, infeasible {len(infeasible)}, trials/sim {per}, sims {nsim}, planned trials {per*nsim}')
    rows = []; total = 0; k = 0
    t_start = time.time()
    for ci, c in enumerate(configs):
        asks = c['asks']; n = len(asks)
        meta = assign_games(c['regime'], n, np.random.default_rng(1000 + ci))
        C = corr_matrix(meta)
        games = len(set(g for _, g, _ in meta))
        for df in DFS:
            for st in STRESS:
                k += 1
                key = f"{c['regime']}|{c['floor']}|{c['het']}|{c['target']}|{df}|{st}"
                fp = os.path.join(ckdir, f'sim_{ci}_{df}_{st}.json')
                if os.path.exists(fp):
                    with open(fp) as f: rr = json.load(f)
                    rows.extend(rr); total += per; continue
                p_true = np.clip(asks + st, 0.01, 0.995)
                wins = simulate_ticket_wins(C, df, p_true, per, device, seed=k)
                total += per
                pw = float(wins.mean())
                se = math.sqrt(max(pw * (1 - pw), 1e-12) / per)
                p_ind_true = float(np.prod(p_true)); p_ind_ask = float(np.prod(asks))
                rr = []
                for hc in HAIRCUTS:
                    P, fee, cost, M = ticket_economics(asks, c['gross'], hc)
                    ev = pw * M - 1.0
                    kf = kelly_fraction(pw, M)
                    rr.append({
                        'regime': c['regime'], 'regime_desc': REGIMES[c['regime']]['desc'], 'shadow_sport': c['regime'].startswith('ncaab'),
                        'floor': c['floor'], 'het': c['het'], 'target': c['target'], 'copula_df': df, 'stress': st, 'haircut': hc,
                        'n_legs': int(n), 'n_games': int(games), 'max_legs_per_game': REGIMES[c['regime']]['max_per_game'],
                        'mean_leg_ask': round(float(asks.mean()), 4), 'min_leg_ask': round(float(asks.min()), 4),
                        'combined_price': round(P, 6), 'gross_multiple': round(float(c['gross']), 3),
                        'fee_per_contract': round(fee, 6), 'allin_cost': round(cost, 6),
                        'net_payout_multiple': round(M, 3),
                        'p_win': round(pw, 6), 'p_win_se': round(se, 6),
                        'indep_product_true': round(p_ind_true, 6), 'indep_product_ask': round(p_ind_ask, 6),
                        'corr_uplift_vs_indep': round(pw / p_ind_true, 4) if p_ind_true > 0 else None,
                        'ev_per_dollar': round(ev, 4), 'kelly_f': round(kf, 5),
                        'trials': int(per),
                    })
                tmp = fp + '.tmp'
                with open(tmp, 'w') as f: json.dump(rr, f, default=_jd)
                os.replace(tmp, fp)
                rows.extend(rr)
                if k % 50 == 0 or k == nsim:
                    log(f'  [{k}/{nsim}] {key}: legs {n} gross {c["gross"]:.1f} p_win {pw:.5f} cum_trials {total} ({time.time()-t_start:.0f}s)')
    grid = pd.DataFrame(rows)
    grid.to_csv(os.path.join(out, 'batch04_stage_b_floor_grid.csv'), index=False)
    log(f'stage B grid done: rows {len(grid)}, trials simulated {total}')
    port = portfolio_sims(grid, device, smoke)
    return grid, infeasible, port, total

def portfolio_sims(grid, device, smoke):
    'Bankroll paths for the grid (one ticket per cell per slate), sizing rules, 30- and 180-slate horizons.'
    import torch
    res = {'horizons': {}, 'notes': ['haircut 0.90 pricing; tickets priced from their own combined leg price incl. Kalshi fee']}
    if len(grid) == 0: return res
    g = grid[(grid.haircut == 0.90)]
    n_paths = 4000 if smoke else 20000
    bankroll0 = 100.0
    sizing = {'flat_1usd': None, 'pct_0.5': 0.005, 'pct_1': 0.01, 'pct_2': 0.02, 'quarter_kelly_cap2pct': 'qk'}
    for horizon in [30, 180]:
        hres = []
        for (regime, df, st), sub in g.groupby(['regime', 'copula_df', 'stress']):
            cells = sub.sort_values(['target', 'floor'])
            pw = torch.tensor(cells.p_win.values.astype(np.float32), device=device)
            M = torch.tensor(cells.net_payout_multiple.values.astype(np.float32), device=device)
            kf = torch.tensor(cells.kelly_f.values.astype(np.float32), device=device)
            nc = len(cells)
            for sname, sval in sizing.items():
                gen = torch.Generator(device=device); gen.manual_seed(horizon + nc)
                bank = torch.full((n_paths,), bankroll0, device=device)
                peak = bank.clone(); maxdd = torch.zeros(n_paths, device=device)
                first_hit = torch.full((n_paths,), -1.0, device=device)
                hits = torch.zeros(n_paths, device=device)
                ruined = torch.zeros(n_paths, dtype=torch.bool, device=device)
                for day in range(horizon):
                    u = torch.rand((n_paths, nc), generator=gen, device=device)
                    w = u < pw[None, :]
                    if sval is None:
                        stake = torch.ones((n_paths, nc), device=device)
                    elif sval == 'qk':
                        stake = bank[:, None] * torch.clamp(0.25 * kf, max=0.02)[None, :]
                    else:
                        stake = bank[:, None] * sval
                    stake = torch.minimum(stake, bank[:, None] / nc)
                    pnl = torch.where(w, stake * (M[None, :] - 1.0), -stake).sum(1)
                    bank = torch.clamp(bank + pnl, min=0.0)
                    hits += w.sum(1)
                    newly = (first_hit < 0) & (w.any(1))
                    first_hit = torch.where(newly, torch.full_like(first_hit, float(day + 1)), first_hit)
                    peak = torch.maximum(peak, bank)
                    maxdd = torch.maximum(maxdd, (peak - bank) / peak.clamp(min=1e-9))
                    ruined |= bank < 1.0
                fh = first_hit[first_hit > 0]
                hres.append({
                    'horizon_slates': horizon, 'regime': regime, 'copula_df': float(df), 'stress': float(st), 'sizing': sname,
                    'cells': int(nc), 'paths': n_paths,
                    'median_final_bankroll': round(float(bank.median()), 2),
                    'mean_final_bankroll': round(float(bank.mean()), 2),
                    'p05_final_bankroll': round(float(torch.quantile(bank, 0.05)), 2),
                    'p_loss': round(float((bank < bankroll0).float().mean()), 4),
                    'p_ruin_below_1': round(float(ruined.float().mean()), 4),
                    'median_max_drawdown': round(float(maxdd.median()), 4),
                    'p95_max_drawdown': round(float(torch.quantile(maxdd, 0.95)), 4),
                    'mean_grid_hits': round(float(hits.mean()), 3),
                    'p_any_hit': round(float((first_hit > 0).float().mean()), 4),
                    'median_slates_to_first_hit': (round(float(fh.median()), 1) if len(fh) else None),
                })
        res['horizons'][str(horizon)] = hres
        log(f'portfolio sims horizon {horizon}: {len(hres)} rows')
    best = []
    gg = grid[(grid.haircut == 0.90) & (~grid.shadow_sport)]
    cols = ['target', 'floor', 'stress', 'regime', 'copula_df', 'het', 'n_legs', 'gross_multiple', 'net_payout_multiple', 'p_win', 'ev_per_dollar', 'kelly_f']
    for (T, fl, st), sub in gg.groupby(['target', 'floor', 'stress']):
        b = sub.sort_values('ev_per_dollar', ascending=False).iloc[0]
        best.append({k: (float(b[k]) if isinstance(b[k], (float, np.floating)) else (int(b[k]) if isinstance(b[k], (int, np.integer)) else b[k])) for k in cols})
    res['best_by_cell_haircut90'] = best
    return res
