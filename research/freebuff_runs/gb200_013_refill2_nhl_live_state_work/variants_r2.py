#!/usr/bin/env python3
"""GB200-013 refill pass 2 — NEW NHL live-state variant grid (>=134 variants).

Every variant differs from the prior 121-cell grid (pass 0) and the 138
refill-1 variants. New dimensions: next-snapshot confirmation, observation
count, clock-boundary safety, any-goal quiet time, lead history, capture
coverage, new time cells, new sustain thresholds, new momentum combos.
"""


def build_variants():
    variants = []

    def add(family, label, spec):
        spec = dict(spec)
        spec['id'] = len(variants) + 1
        spec['family'] = family
        spec['name'] = label
        variants.append(spec)

    def base_spec(p, mop, mval, tlo, thi, **extra):
        s = {'pmin': p, 'pmax': p, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi}
        s.update(extra)
        return s

    # ---------- Family F: new state cells (time bins not in prior grids) ----------
    # P3 margin>=1 finer/extra windows
    for tlo, thi in [(60, 180), (180, 300), (30, 120), (120, 600), (0, 240), (0, 360)]:
        add('F_new_cells', f"P3|margin>=1|t[{tlo},{thi}]",
            base_spec(3, '>=', 1, tlo, thi))
    # P3 margin>=2 extra windows
    for tlo, thi in [(0, 240), (0, 360), (0, 480), (0, 720), (0, 1080), (300, 420), (600, 1200)]:
        add('F_new_cells', f"P3|margin>=2|t[{tlo},{thi}]",
            base_spec(3, '>=', 2, tlo, thi))
    # P3 exact 2 extra windows
    for tlo, thi in [(0, 240), (0, 360), (0, 480), (0, 720)]:
        add('F_new_cells', f"P3|margin==2|t[{tlo},{thi}]",
            base_spec(3, '==', 2, tlo, thi))
    # P3 margin>=3 extra windows
    for tlo, thi in [(0, 240), (0, 360)]:
        add('F_new_cells', f"P3|margin>=3|t[{tlo},{thi}]",
            base_spec(3, '>=', 3, tlo, thi))

    # ---------- Family G: next-snapshot confirmation ----------
    g_bases = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180),
        ('P3|margin>=2|t[0,600]', 3, '>=', 2, 0, 600),
        ('P3|margin>=2|t[0,120]', 3, '>=', 2, 0, 120),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180),
        ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120),
        ('P3|margin>=1|t[0,60]', 3, '>=', 1, 0, 60),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200),
        ('P3|margin>=3|t[0,300]', 3, '>=', 3, 0, 300),
        ('P3|margin==4|t[0,1200]', 3, '==', 4, 0, 1200),
        ('P2|margin>=3|t[1200,1320]', 2, '>=', 3, 1200, 1320),
        ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400),
        ('P1|margin>=2|t[2400,3600]', 1, '>=', 2, 2400, 3600),
    ]
    for label, p, mop, mval, tlo, thi in g_bases:
        add('G_next_snapshot', f"{label}|next_confirm",
            base_spec(p, mop, mval, tlo, thi, next_confirm=True))

    # ---------- Family H: observation count (same exact state seen >=2 times) ----------
    h_bases = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180),
        ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200),
        ('P3|margin>=3|t[0,300]', 3, '>=', 3, 0, 300),
        ('P2|margin>=3|t[1200,1320]', 2, '>=', 3, 1200, 1320),
    ]
    for label, p, mop, mval, tlo, thi in h_bases:
        add('H_obs_count', f"{label}|obs>=2",
            base_spec(p, mop, mval, tlo, thi, obs_ge2=True))

    # ---------- Family I: clock-boundary safety (exclude buzzer-lag / 0s states) ----------
    i_specs = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 10),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 30),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, 10),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, 10),
        ('P3|margin>=2|t[0,600]', 3, '>=', 2, 0, 600, 10),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, 10),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 10),
        ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120, 10),
        ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120, 30),
        ('P3|margin>=1|t[0,60]', 3, '>=', 1, 0, 60, 10),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, 10),
        ('P2|margin>=3|t[1200,1320]', 2, '>=', 3, 1200, 1320, 10),
    ]
    for label, p, mop, mval, tlo, thi, floor in i_specs:
        add('I_clock_safety', f"{label}|sec>={floor}",
            base_spec(p, mop, mval, tlo, thi, min_sec_remaining=floor))

    # ---------- Family J: any-goal quiet time ----------
    j_specs = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 120),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 300),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, 120),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, 300),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, 180),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, 180),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 180),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 300),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180, 180),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, 300),
        ('P3|margin>=3|t[0,300]', 3, '>=', 3, 0, 300, 300),
        ('P3|margin==4|t[0,1200]', 3, '==', 4, 0, 1200, 300),
        ('P2|margin>=3|t[1200,1320]', 2, '>=', 3, 1200, 1320, 180),
        ('P1|margin>=2|t[2400,3600]', 1, '>=', 2, 2400, 3600, 300),
    ]
    for label, p, mop, mval, tlo, thi, q in j_specs:
        add('J_goal_quiet', f"{label}|quiet>={q}",
            base_spec(p, mop, mval, tlo, thi, min_quiet=q))

    # ---------- Family K: lead history (led since P2 end / never trailed / no lead change) ----------
    k_specs = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, {'led_since_p2': True}),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, {'was_behind': False}),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, {'lead_changes_max': 0}),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'led_since_p2': True}),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'lead_changes_max': 0}),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, {'led_since_p2': True}),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, {'lead_changes_max': 0}),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, {'led_since_p2': True}),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, {'was_behind': False}),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, {'lead_changes_max': 0}),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180, {'led_since_p2': True}),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180, {'lead_changes_max': 0}),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, {'was_behind': False}),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, {'lead_changes_max': 0}),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, {'led_since_p2': True}),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, {'lead_changes_max': 0}),
        ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400, {'lead_changes_max': 0}),
    ]
    for label, p, mop, mval, tlo, thi, extra in k_specs:
        k, v = next(iter(extra.items()))
        suffix = (f"{k}=0" if k == 'lead_changes_max' else
                  (f"{k}=False" if v is False else k))
        add('K_lead_history', f"{label}|{suffix}",
            base_spec(p, mop, mval, tlo, thi, **extra))

    # ---------- Family L: game capture coverage ----------
    l_bases = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300),
        ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200),
        ('P2|margin>=3|t[1200,1320]', 2, '>=', 3, 1200, 1320),
        ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400),
    ]
    for label, p, mop, mval, tlo, thi in l_bases:
        add('L_coverage', f"{label}|cov30_600",
            base_spec(p, mop, mval, tlo, thi, min_game_states=30, min_clock_span=600))

    # ---------- Family M: momentum/shrink filters on NEW bases ----------
    m_specs = [
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, 'lead_shrank'),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, 'trailing_recent'),
        ('P3|margin>=2|t[0,600]', 3, '>=', 2, 0, 600, 'lead_shrank'),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, 'lead_shrank'),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, 'trailing_recent'),
        ('P3|margin==2|t[0,1200]', 3, '==', 2, 0, 1200, 'lead_shrank'),
        ('P3|margin==2|t[0,1200]', 3, '==', 2, 0, 1200, 'trailing_recent'),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 'lead_shrank'),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 'trailing_recent'),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180, 'lead_shrank'),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180, 'trailing_recent'),
        ('P3|margin==4|t[0,1200]', 3, '==', 4, 0, 1200, 'lead_shrank'),
        ('P3|margin>=3|t[0,300]', 3, '>=', 3, 0, 300, 'lead_shrank'),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, 'trailing_recent'),
    ]
    for label, p, mop, mval, tlo, thi, feat in m_specs:
        add('M_momentum_newbase', f"{label}|{feat}=False",
            base_spec(p, mop, mval, tlo, thi, **{feat: False}))

    # ---------- Family N: composite filters ----------
    n_specs = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300,
         {'lead_shrank': False, 'trailing_recent': False}, 'noshrank_norecent'),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300,
         {'lead_shrank': False, 'next_confirm': True}, 'noshrank_next_confirm'),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300,
         {'trailing_recent': False, 'next_confirm': True}, 'norecent_next_confirm'),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300,
         {'lead_shrank': False, 'trailing_recent': False, 'min_quiet': 180}, 'noshrank_norecent_quiet180'),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300,
         {'lead_shrank': False, 'min_quiet': 180}, 'noshrank_quiet180'),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300,
         {'trailing_recent': False, 'min_quiet': 180}, 'norecent_quiet180'),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200,
         {'lead_shrank': False, 'trailing_recent': False}, 'noshrank_norecent'),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200,
         {'lead_shrank': False, 'next_confirm': True}, 'noshrank_next_confirm'),
        ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200,
         {'trailing_recent': False, 'min_quiet': 300}, 'norecent_quiet300'),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300,
         {'lead_shrank': False, 'trailing_recent': False}, 'noshrank_norecent'),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300,
         {'trailing_recent': False, 'next_confirm': True}, 'norecent_next_confirm'),
        ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200,
         {'next_confirm': True, 'min_quiet': 300}, 'next_confirm_quiet300'),
    ]
    for label, p, mop, mval, tlo, thi, extra, tag in n_specs:
        add('N_combo', f"{label}|{tag}",
            base_spec(p, mop, mval, tlo, thi, **extra))

    # ---------- Family O: total-goals context on new bases ----------
    o_specs = [
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 'total_ge6', 6, None),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 'total_le5', None, 5),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, 'total_ge6', 6, None),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, 'total_ge6', 6, None),
        ('P3|margin>=2|t[0,600]', 3, '>=', 2, 0, 600, 'total_ge6', 6, None),
        ('P3|margin>=1|t[0,180]', 3, '>=', 1, 0, 180, 'total_ge6', 6, None),
    ]
    for label, p, mop, mval, tlo, thi, tag, tmin, tmax in o_specs:
        add('O_total_new', f"{label}|{tag}",
            base_spec(p, mop, mval, tlo, thi, total_min=tmin, total_max=tmax))

    # ---------- Family P: new sustain thresholds on new bases ----------
    p_specs = [
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 60),
        ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 180),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, 120),
        ('P3|margin==2|t[0,300]', 3, '==', 2, 0, 300, 300),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, 60),
        ('P3|margin>=2|t[0,180]', 3, '>=', 2, 0, 180, 120),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 120),
        ('P3|margin>=1|t[0,300]', 3, '>=', 1, 0, 300, 300),
        ('P3|margin>=3|t[0,300]', 3, '>=', 3, 0, 300, 60),
        ('P3|margin>=3|t[0,300]', 3, '>=', 3, 0, 300, 120),
        ('P3|margin>=2|t[0,600]', 3, '>=', 2, 0, 600, 300),
    ]
    for label, p, mop, mval, tlo, thi, s in p_specs:
        add('P_sustain_new', f"{label}|min_sustain>={s}",
            base_spec(p, mop, mval, tlo, thi, min_sustain=s))

    # ---------- Family Q: explicit negative controls ----------
    add('Q_neg_control', "P2|margin>=3|t[1200,2400]|obs>=2",
        base_spec(2, '>=', 3, 1200, 2400, obs_ge2=True))
    add('Q_neg_control', "P1|margin>=2|t[2400,3600]|sec>=10",
        base_spec(1, '>=', 2, 2400, 3600, min_sec_remaining=10))

    return variants


# fields carried from spec into ledger (core + new)
SPEC_FIELDS = ['id', 'name', 'family', 'pmin', 'pmax', 'mop', 'mval', 'tlo', 'thi',
               'total_min', 'total_max', 'side', 'min_lead_age', 'min_sustain',
               'trailing_recent', 'lead_shrank', 'was_behind',
               'min_sec_remaining', 'min_quiet', 'next_confirm', 'obs_ge2',
               'lead_changes_max', 'led_since_p2', 'min_game_states', 'min_clock_span']
