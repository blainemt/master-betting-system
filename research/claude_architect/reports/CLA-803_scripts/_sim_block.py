def simulate_wave(tickets: Sequence[Sequence[Dict]], n_sims: int = 2000, seed: int = 803, table=None) -> Dict:
    """Monte Carlo of a wave. A leg ticker shared by several tickets is ONE event (same draw).
    Returns E[wins], sd(wins), P(>= 1 win), mean worst-unit wipe share and per-ticket hit rates.
    Worst-unit wipe share = max over missed units of (tickets carrying that unit / wave tickets)."""
    rng = random.Random(seed)
    legmap: Dict[str, Dict] = {}
    for t in tickets:
        for l in t:
            legmap.setdefault(l["leg"], l)
    keys = list(legmap)
    kidx = {k: i for i, k in enumerate(keys)}
    units = [leg_unit(legmap[k]) for k in keys]
    games = sorted({u[0] for u in units if u})
    gidx = {g: i for i, g in enumerate(games)}
    teams_in = defaultdict(set)
    for u in units:
        if u:
            teams_in[u[0]].add(u[1])
    tix = {(g, t): min(i, 1) for g, ts in teams_in.items() for i, t in enumerate(sorted(ts))}
    gpar = []
    for g in games:
        sp = next(legmap[k]["sp"] for k, u in zip(keys, units) if u and u[0] == g)
        lam, rho = _params(sp, table)
        gpar.append((lam, rho, math.sqrt(max(0.0, 1 - rho * rho)), math.sqrt(max(1e-12, 1 - lam * lam))))
    # per leg: (p, game index or -1, team index, sign, threshold c)
    spec = []
    for k, u in zip(keys, units):
        p = legmap[k]["p"]
        if u is None or gpar[gidx[u[0]]][0] <= 0:
            spec.append((p, -1, 0, 0, 0.0))
        else:
            spec.append((p, gidx[u[0]], tix[(u[0], u[1])], u[2], phi_inv(1 - p)))
    tk = [sorted({kidx[l["leg"]] for l in t}) for t in tickets]
    n = len(tickets)
    unit_tickets = defaultdict(set)
    for ti, t in enumerate(tickets):
        for l in t:
            u = units[kidx[l["leg"]]]
            if u:
                unit_tickets[u].add(ti)
    unit_share = {u: len(v) / n for u, v in unit_tickets.items()} if n else {}
    wins_hist = []
    wipe_sum = 0.0
    tk_hits = [0] * n
    gauss, rnd = rng.gauss, rng.random
    for _ in range(n_sims):
        tf = []
        for lam, rho, q, _ in gpar:
            x = gauss(0, 1)
            tf.append((x, rho * x + q * gauss(0, 1)))
        hit = [True] * len(keys)
        worst = 0.0
        for i, (p, gi, ti_, s, c) in enumerate(spec):
            if gi < 0:
                h = rnd() < p
            else:
                lam, _, _, b = gpar[gi]
                h = rnd() < phi_cdf((lam * s * tf[gi][ti_] - c) / b)
                if not h:
                    sh = unit_share[units[i]]
                    if sh > worst:
                        worst = sh
            hit[i] = h
        w = 0
        for ti, tl in enumerate(tk):
            ok = True
            for k in tl:
                if not hit[k]:
                    ok = False
                    break
            if ok:
                w += 1
                tk_hits[ti] += 1
        wins_hist.append(w)
        wipe_sum += worst
    mu = sum(wins_hist) / n_sims
    sd = math.sqrt(sum((w - mu) ** 2 for w in wins_hist) / max(1, n_sims - 1))
    return {"n_tickets": n, "e_wins": round(mu, 4), "sd_wins": round(sd, 4),
            "p_any_win": round(sum(1 for w in wins_hist if w > 0) / n_sims, 4),
            "worst_unit_wipe_share": round(wipe_sum / n_sims, 4),
            "ticket_hit": [round(h / n_sims, 4) for h in tk_hits]}
