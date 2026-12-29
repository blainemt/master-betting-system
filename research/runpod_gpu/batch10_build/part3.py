
# -----------------------------------------------------------------------------
# Joint game simulation on CUDA
# -----------------------------------------------------------------------------
SIM = {"pace_sd": 0.05, "margin_sd": 13.5, "blowout_thr": {"NBA": 15.0, "NHL": 3.0}, "blowout_min_cut": {"NBA": 0.18, "NHL": 0.08},
       "team_minutes": {"NBA": 240.0, "NHL": 300.0}, "comp_strength": 0.5, "min_noise_sd": 0.12}

def simulate_games(players, legs_by_player, sport, disp, trials, device, seed):
    """players: rows for one fold's target player-games with model predictions (one row per sport/game/pid).
    Returns dict (game_id, pid) -> dict(stat -> np.int16 array of simulated stat, length trials) plus played array.
    legs_by_player is unused placeholder."""
    import torch
    out = {}
    gen = torch.Generator(device=device); gen.manual_seed(int(seed) % (2**31 - 1))
    taus = torch.tensor(TAUS, device=device, dtype=torch.float32)
    qcols = [f"min_q{int(t*100):02d}" for t in TAUS]
    stats = [s for s in STATS[sport] if f"rate_pred_{s}" in players.columns and s != "pra"]
    for gid, g in players.groupby("game_id"):
        n = len(g)
        # shared factors
        pace = torch.exp(SIM["pace_sd"] * torch.randn(trials, 1, generator=gen, device=device))
        margin_mu = float(np.nanmean(g["spread_team"].values)) if np.isfinite(g["spread_team"].values.astype(float)).any() else 0.0
        margin = margin_mu + SIM["margin_sd"] * torch.randn(trials, 1, generator=gen, device=device)
        blow = (margin.abs() > SIM["blowout_thr"][sport]).float()
        Q = torch.tensor(np.nan_to_num(g[qcols].values.astype(np.float32), nan=0.0), device=device)  # n x q
        u = torch.rand(trials, n, generator=gen, device=device).clamp(TAUS[0], TAUS[-1])
        # inverse CDF by linear interpolation across quantile knots
        idx = torch.searchsorted(taus, u.contiguous()).clamp(1, len(TAUS) - 1)
        t0 = taus[idx - 1]; t1 = taus[idx]
        q0 = Q.T[idx - 1, torch.arange(n, device=device)[None, :]]
        q1 = Q.T[idx, torch.arange(n, device=device)[None, :]]
        mins = q0 + (q1 - q0) * (u - t0) / (t1 - t0)
        mins = mins * torch.exp(SIM["min_noise_sd"] * torch.randn(trials, n, generator=gen, device=device) - 0.5 * SIM["min_noise_sd"] ** 2)
        starter_like = torch.tensor((g["min_mean10"].fillna(0).values >= (24.0 if sport == "NBA" else 15.0)).astype(np.float32), device=device)[None, :]
        mins = mins * (1 - blow * starter_like * SIM["blowout_min_cut"][sport])
        mins = mins * pace
        # teammate competition: rescale each team's minutes toward its budget
        teams = g["team"].values
        for tm in pd.unique(teams):
            cols = np.where(teams == tm)[0]
            if len(cols) < 3:
                continue
            tot = mins[:, cols].sum(1, keepdim=True).clamp(min=1.0)
            budget = SIM["team_minutes"][sport] * pace
            mins[:, cols] = mins[:, cols] * (budget / tot) ** SIM["comp_strength"]
        p_play = torch.tensor(g["p_play"].values.astype(np.float32), device=device)[None, :]
        played = (torch.rand(trials, n, generator=gen, device=device) < p_play)
        mins = torch.where(played, mins.clamp(min=0.0), torch.zeros_like(mins))
        sim_stats = {}
        for st in stats:
            rate = torch.tensor(np.clip(g[f"rate_pred_{st}"].values.astype(np.float32), 1e-4, None), device=device)[None, :]
            lam = mins * rate * pace
            d = disp.get(st, 1.0)
            if d > 1.05:  # negative binomial via gamma-poisson mixture
                r = 1.0 / (d - 1.0)
                gam = torch.distributions.Gamma(torch.tensor(r, device=device), torch.tensor(r, device=device)).sample((trials, n)).to(device)
                lam = lam * gam
            sim_stats[st] = torch.poisson(lam.clamp(max=1e4), generator=gen)
        if sport == "NBA" and all(s in sim_stats for s in ["pts", "reb", "ast"]):
            sim_stats["pra"] = sim_stats["pts"] + sim_stats["reb"] + sim_stats["ast"]
        played_np = played.cpu().numpy()
        mins_np = mins.cpu().numpy().astype(np.float16)
        stats_np = {k: v.cpu().numpy().astype(np.int16) for k, v in sim_stats.items()}
        for j, r in enumerate(g.itertuples(index=False)):
            out[(gid, str(r.pid))] = {"played": played_np[:, j], "minutes": mins_np[:, j], **{k: v[:, j] for k, v in stats_np.items()}}
    return out

def leg_hit_sims(leg, sims, sport_game_lookup):
    key = sport_game_lookup.get(leg.leg_key)
    if key is None or key not in sims or leg.stat not in sims[key] or not np.isfinite(leg.thr):
        return None
    s = sims[key]
    yes = s[leg.stat] >= leg.thr
    # Protected / standard props settle on stats if played; DNP -> void (excluded). Use played trials only.
    return yes if leg.side == "yes" else ~yes, s["played"]

# -----------------------------------------------------------------------------
# Postgame cause labels from box scores
# -----------------------------------------------------------------------------
def box_labels(legs, panels):
    rows = []
    lut = {}
    for sport in ["NBA", "NHL"]:
        p = panels[sport]
        for r in p[p["src"].isin(["nba_box", "nhl_box"])].itertuples(index=False):
            lut[(sport, r.game_id, str(r.pid))] = r
    return lut
