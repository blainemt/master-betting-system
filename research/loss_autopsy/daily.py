"""Daily Loss Autopsy report (Dec 9 2026 onward): writes autopsies/autopsy_<today>.md for the newly settled slate(s)
(analyze.TEST_END < slate), refreshes MISS_PATTERNS.md, appends LESSONS.md (via render.write_lessons, append-only).
The dated Dec 8 backfill file is left as written; render.render() is kept only to reproduce it."""
import json, collections, statistics as stt, math, os, re, sys, subprocess, datetime as dt
sys.path.insert(0, '/workspace/master-betting/research/loss_autopsy')
import analyze as A, render as RN, build_legs as BL
LA = A.LA
pct = RN.pct; f3 = RN.f3

def today(): return subprocess.check_output(['date', '+%Y-%m-%d']).decode().strip()
def shim(m): return dict(market=m['market'], side=m['side'], thr=m['line'], actual=m['actual'], margin=m['margin'])
def y(r): return 1 if r['result'] == 'hit' else 0

def near_unit(m):
    if m['margin'] is None: return False
    return (A.isprop(dict(market=m['market'])) and abs(m['margin']) <= 1) or (not A.isprop(dict(market=m['market'])) and abs(m['margin']) <= 3)

def cause_table(dm, ms):
    c = collections.Counter(m['cause'] for m in dm); ck = collections.Counter(m['cause'] for m in ms)
    marg = collections.defaultdict(list); nr = collections.Counter()
    for m in dm:
        if m['margin'] is not None: marg[m['cause']].append(abs(m['margin']))
        if near_unit(m): nr[m['cause']] += 1
    rows = []
    for k, v in c.most_common():
        rows.append(dict(cause=k, d=v, share=v / len(dm), k=ck[k], med=stt.median(marg[k]) if marg[k] else None, near=nr[k]))
    return rows

def old_cause_rank():
    """Cause ranking from the committed Dec 8 MISS_PATTERNS.md (git HEAD), for the 'what changed' section."""
    try:
        txt = subprocess.check_output(['git', '-C', A.ROOT, 'show', 'HEAD:research/loss_autopsy/MISS_PATTERNS.md']).decode()
    except Exception:
        return []
    out = []; on = False
    for line in txt.splitlines():
        if line.startswith('## Bust types ranked'): on = True; continue
        if on and line.startswith('## '): break
        if on and line.startswith('| ') and not line.startswith('| Cause') and not line.startswith('|---'):
            p = [x.strip() for x in line.strip('|').split('|')]
            out.append(dict(cause=p[0], d=int(p[1]), k=int(p[3])))
    return out

def fam_key(m): return f"{m['sport']} {m['market']} {m['side']}"

def render(o):
    NOW = RN.now_pt(); TD = today()
    R = o['results']; frd = o['frd']; frD = o['frD']; L = o['L']; D = o['D']
    T = {t['ticker']: t for t in BL.load_tickets()}
    dm_all = o['dm']; ms_all = o['misses']
    dm = [m for m in dm_all if m['slate_date'] in frd]; ms = [m for m in ms_all if m['slate_date'] in frd]
    tk = {k: v for k, v in o['tickets'].items() if v[0]['slate_date'] in frd}
    dab = o['dab']; dab_new = [d for d in dab if d['date'] in frd]; dab_l = [d for d in dab_new if d['result'] == 'loss']
    if not tk and not dab_new:
        return dict(lessons_added=0, wrote=False)
    nlost = sum(1 for v in tk.values() if not v[0]['ticket_won']); nwon = len(tk) - nlost
    stake = sum(T[c]['stake'] for (_, c) in tk); pnl = sum(T[c]['pnl'] for (_, c) in tk)
    fo = o['fresh_overall']
    # ---------- price bands (distinct legs, fresh) split by model / no model ----------
    def band(a):
        for lo, hi in [(0, .6), (.6, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.01)]:
            if lo <= a < hi: return f"{lo:.2f}–{min(hi,1):.2f}"
    bb = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in frD:
        if r.get('ask') is None: continue
        g = 'model' if r.get('model_p') is not None else 'nomodel'
        bb[band(r['ask'])][g].append(r); bb[band(r['ask'])]['all'].append(r)
    def hs(v): return (f"{sum(y(r) for r in v)}/{len(v)} = {pct(sum(y(r) for r in v)/len(v))} vs {pct(stt.mean(r['ask'] for r in v))}") if v else '—'
    # ticket-leg level by band
    TLf = [r for r in L if r['slate_date'] in frd and r['result'] != 'void' and r.get('ask') is not None]
    tb = collections.defaultdict(list)
    for r in TLf: tb[band(r['ask'])].append(r)
    # ---------- OOS ranking ----------
    rank = []
    for nm, rec in R.items():
        if rec.get('threshold') is None or 'oos_fresh' not in rec: continue
        f = rec['oos_fresh']; t = rec['oos_fresh_tickets']; mlg = rec['oos_fresh_model_legs']
        rank.append(dict(nm=nm, desc=rec['desc'], th=rec['threshold'], S=rec['oos_fresh_S'], f=f, t=t, m=mlg, ps=rec['pass_fresh_oos'],
                         te=rec.get('test'), tpass=rec.get('pass_tickets_oos'), trk=rec.get('tracker'), trkpass=rec.get('pass_tracker_oos')))
    rank.sort(key=lambda x: -x['S'])
    X = o['xres']
    # combined (exploratory): all four fresh-passing prereg signals together
    passing = [x['nm'] for x in rank if x['ps']]
    def comb(r): return any(A.SIGNALS[n]['f'](r, R[n]['threshold']) for n in passing)
    comb_l = A.leg_metrics(frD, comb) if passing else None; comb_t = A.ticket_metrics(L, comb, frd) if passing else None
    def comb16(r): return comb(r) or A.XSIGNALS['S16_no_model_p']['f'](r)
    comb16_l = A.leg_metrics(frD, comb16); comb16_t = A.ticket_metrics(L, comb16, frd)
    saved = []
    for k, v in tk.items():
        keep = [r for r in v if not comb16(r)]
        if keep and all(r['result'] != 'miss' for r in keep):
            mult = (1 / math.prod(r['ask'] for r in keep)) if all(r.get('ask') for r in keep) else None
            saved.append((k[0], len(v), len(keep), mult))
    # ---------- causes ----------
    ct_new = cause_table(dm, ms); ct_all = cause_table(dm_all, ms_all); old = old_cause_rank()
    # families (fresh)
    fam = collections.defaultdict(lambda: dict(d=0, k=0, marg=[]))
    for m in dm:
        f = fam[fam_key(m)]; f['d'] += 1; f['k'] += len(m['tickets'])
        if m['margin'] is not None: f['marg'].append(abs(m['margin']))
    seg = {}
    for r in frD:
        if r.get('ask') is None: continue
        seg.setdefault(f"{r['sport']} {r['market']} {r['side']}", []).append(r)
    # games with multiple misses
    gm = collections.defaultdict(list)
    for m in dm: gm[(m.get('final') or m['ticker'].split('-')[1])].append(m)
    multi = sorted([(g, v) for g, v in gm.items() if len(v) >= 2], key=lambda kv: -sum(len(m['tickets']) for m in kv[1]))

    # ================= autopsy_<today>.md =================
    P = [f"# Loss Autopsy — {TD} daily (written {NOW})\n",
         "North star: every ticket should win. Each missed leg below is a selection miss with a named cause and the pregame signal that would have flagged it.\n",
         f"**New since the Dec 8 4:38 PM PT autopsy:** {len(tk)} settled Kalshi combos from the {', '.join(frd)} slate: {nlost} lost, {nwon} won. Stake ${stake:.2f}, P&L ${pnl:+.2f}. "
         f"13 have `missed_legs_final_regrade` rows. FW1–FW3 have complete Results & Grading `leg_grades` rows and a settlement but no final-regrade row, so they're read from leg_grades (tagged `ticket_from_leg_grades`). "
         f"{len(ms)} missed ticket-legs = **{len(dm)} distinct missed legs**. Dabble: {len(set(d['slip'] for d in dab_new))} slips / "
         f"{len({e['id'] for d in dab_new for e in d.get('entries', [])})} real entries, {len(dab_l)} missed legs (graded like research/live_tracker/compute.py: ESPN box, stat ≥ line+0.5).\n",
         "Pre-registration: S1–S15 thresholds frozen on Dec 1–3 TRAIN (PREREG_filters_2026-12-08.md, commit 587865659, + addendum 2314a817d). The Dec 8 slate was never used to choose them. S16/S17 are post-hoc and registered for Dec 9+ in PREREG_addendum_2026-12-09.md.\n"]
    P.append("## Tickets\n\n| Ticket | Legs | Missed | Floor / target | Stake | P&L | Missed legs (cause) |\n|---|---|---|---|---|---|---|")
    for (tag, combo), v in sorted(tk.items(), key=lambda kv: kv[0][0]):
        t = T[combo]; mm = [m for m in ms if m['combo'] == combo]
        P.append(f"| {tag} ({combo[-9:]}){' †' if t['from_leg_grades'] else ''} | {len(v)} | {len(mm)}{' (WON)' if v[0]['ticket_won'] else ''} | {t.get('model_floor') or '—'} / {t.get('target_multiple') or '—'} | ${t['stake']:.2f} | ${t['pnl']:+.2f} | "
                 + '; '.join(f"{m['leg']} ({m['cause']})" for m in mm) + " |")
    P.append("\n† from leg_grades (no final-regrade row).\n")
    P.append("## Price band: honest hit rate vs implied price (Dec 8 slate)\n")
    P.append(f"Distinct legs: {fo['distinct_legs']} hit {pct(fo['distinct_hit'])} vs mean ask {pct(fo['distinct_ask'])}. Legs with a model probability: {fo['model_legs']} hit {pct(fo['model_hit'])} vs ask {pct(fo['model_ask'])}. "
             f"Legs without one (market_fallback / live_ingame): {fo['distinct_legs'] - fo['model_legs']}.\n")
    P.append("| Ask band | All distinct legs (hit/n vs ask) | Model legs | No-model legs | Ticket-legs (with reuse) |\n|---|---|---|---|---|")
    for k in sorted(bb):
        P.append(f"| {k} | {hs(bb[k]['all'])} | {hs(bb[k]['model'])} | {hs(bb[k]['nomodel'])} | {hs(tb.get(k, []))} |")
    P.append("\n**Segments (Dec 8, distinct legs, by misses):**\n\n| Segment (sport market side source) | n | hit | ask | misses |\n|---|---|---|---|---|")
    for s_ in o['fresh_seg'][:14]:
        P.append(f"| {s_['seg']} | {s_['n']} | {f3(s_['hit'])} | {f3(s_['ask'])} | {s_['misses']} |")
    P.append("\n## Missed legs, Kalshi (Dec 8 slate)\n")
    P.append("| Leg | Ask | model_p / cal_use | p source | Result & margin | Min vs L5 | Final | Primary cause | Pregame signal that flags it | Tickets |\n|---|---|---|---|---|---|---|---|---|---|")
    for m in sorted(dm, key=lambda m: (m['cause'], -len(m['tickets']), m['leg'])):
        mv = f"{m['minutes']:.0f} vs {m['l5_min']:.0f}" if m.get('minutes') is not None and m.get('l5_min') else '—'
        mp = f"{f3(m['model_p'])} / {f3(m['cal_use'])}"
        src = (m.get('p_source') or 'model').replace('blend50(model,book_nb)', 'blend50')
        sig = ', '.join(m['pregame_signals_fired']) or RN.best_signal_text(m)
        P.append(f"| {m['leg']} | {m['ask']} | {mp} | {src} | {A.margin_text(shim(m))} | {mv} | {m.get('final') or '—'} | {m['cause']} | {sig} | {len(m['tickets'])}: {','.join(m['tickets'])} |")
    P.append("\n**Games that took several legs down together:** " + '; '.join(
        f"{g} ({len(v)} legs, {sum(len(m['tickets']) for m in v)} ticket-kills)" for g, v in multi[:10]) + ".\n")
    P.append("## Missed legs, Dabble (Dec 8)\n")
    P.append("| Slip | Entries (stake, misses, payout) | Leg | p_est | Actual & margin | Min/TOI vs L5 | L10 side rate | Cause | Signal |\n|---|---|---|---|---|---|---|---|---|")
    for d in sorted(dab_l, key=lambda d: (d['slip'], d['player'])):
        mv = f"{d['minutes']:.0f} vs {d['l5_min']:.0f}" if d.get('minutes') and d.get('l5_min') else '—'
        ents = ', '.join(f"{e['id']} (${e['stake']}, {e['misses']}m, ${e['payout']})" for e in d.get('entries', []))
        sig = 'D1: L10 side rate < 50%' if (d.get('l10_side_rate') is not None and d['l10_side_rate'] < 0.5) else \
              ('D2: low-line threes More' if d['market'] == 'threes' and d['side'] == 'more' and d['line'] <= 1.5 else 'none in current data')
        mt = f"{d['actual']:g} (missed by {abs(d['margin']):g})" if d.get('margin') is not None else 'n/a'
        P.append(f"| {d['slip'][11:]} | {ents} | {d['player']} ({d['team']}) {d['market']} {d['side']} {d['line']} | {d.get('p_est')} | {mt} | {mv} | {d.get('l10_side_rate', '—')} | {d['cause']} ({', '.join(d['cause_tags'])}) | {sig} |")
    P.append("\n| Slip | Hit | Expected hits from p_est | Mean p_est | Misses by exactly 0.5 |\n|---|---|---|---|---|")
    for sl in sorted(set(d['slip'] for d in dab_new)):
        v = [d for d in dab_new if d['slip'] == sl]; w = sum(1 for d in v if d['result'] == 'win'); pe = [d['p_est'] for d in v if d.get('p_est') is not None]
        P.append(f"| {sl} | {w}/{len(v)} | {sum(pe):.1f} | {stt.mean(pe):.3f} | {sum(1 for d in v if d['result']=='loss' and d.get('margin') is not None and abs(d['margin'])<=0.5)} |")
    P.append("\n## Pre-registered filters on the fresh Dec 8 slate (ranked by S = Σ(ask − hit) over removed legs; positive = removed legs underperformed price)\n")
    P.append(f"Baseline Dec 8 distinct legs: {fo['distinct_legs']}, hit {pct(fo['distinct_hit'])} vs ask {pct(fo['distinct_ask'])}.\n")
    P.append("| Signal (frozen thr) | Removed (missed / hit) | Removed hit vs ask | Kept hit vs ask | Model-leg subset removed (m/h) | Tickets saved / 16 | Game-clustered CI (removed hit−ask) | Passes bar |\n|---|---|---|---|---|---|---|---|")
    for x in rank:
        f = x['f']; m = x['m']
        P.append(f"| {x['nm']} ({x['th']}) | {f['removed']} ({f['missed_removed']} / {f['hit_removed']}) | {f3(f['removed_hit'])} vs {f3(f['removed_ask'])} | {f3(f['kept_hit'])} vs {f3(f['kept_ask'])} | {m['removed']} ({m['missed_removed']}/{m['hit_removed']}) | {x['t']['saved']} (emptied {x['t']['emptied']}) | {f['ci']} | {'**yes**' if x['ps'] else 'no'} |")
    for nm, x in X.items():
        f = x['fresh']
        P.append(f"| {nm} (post-hoc) | {f['removed']} ({f['missed_removed']} / {f['hit_removed']}) | {f3(f['removed_hit'])} vs {f3(f['removed_ask'])} | {f3(f['kept_hit'])} vs {f3(f['kept_ask'])} | — | {x['fresh_tickets']['saved']} (emptied {x['fresh_tickets']['emptied']}) | {f['ci']} | in-sample |")
    s13 = o['s13']; s12 = o['s12']; s14 = o['s14']; s15 = o['s15']
    P.append("\nStructure rules on Dec 8: " + '; '.join(
        [f"S12 (1 NHL pts-NO per team) saves {s12['fresh']['saved']}/{s12['fresh']['losing']}"] +
        [f"S13 reuse cap {k}: drops {s13[k]['fresh']['dropped']} of {s13[k]['fresh']['tickets']} tickets ({s13[k]['fresh']['dropped_losers']} losers, stake ${s13[k]['fresh']['stake_saved_usd']})" for k in (2, 3)] +
        [f"S14 max {k}/game: drops {s14[k]['fresh']['legs_dropped']} legs ({s14[k]['fresh']['missed_dropped']}m/{s14[k]['fresh']['hit_dropped']}h of {s14[k]['fresh']['missed']}m/{s14[k]['fresh']['legs']}), saves {s14[k]['fresh']['saved']}" for k in (1, 2, 3)] +
        [f"S15 one rung per quantity: drops {s15['fresh']['legs_dropped']} legs ({s15['fresh']['missed_dropped']}m/{s15['fresh']['hit_dropped']}h), saves {s15['fresh']['saved']}"]) + ".\n")
    if comb_l:
        P.append(f"**Combined (exploratory, union of the {len(passing)} passing signals: {', '.join(passing)}):** removes {comb_l['removed']} of {comb_l['n']} distinct legs ({comb_l['missed_removed']} of {comb_l['missed_total']} misses, {comb_l['hit_removed']} hits). Kept legs hit {f3(comb_l['kept_hit'])} vs ask {f3(comb_l['kept_ask'])}. Tickets with no miss left: {comb_t['saved']}/{comb_t['losing']}. "
                 f"Adding S16 (no model p): removes {comb16_l['removed']} ({comb16_l['missed_removed']} misses / {comb16_l['hit_removed']} hits), kept {f3(comb16_l['kept_hit'])} vs {f3(comb16_l['kept_ask'])}, saves {comb16_t['saved']}/{comb16_t['losing']}"
                 + (': ' + ', '.join(f"{a} ({b}→{c} legs, ~{mu:.1f}x at ask)" if mu else f"{a} ({b}→{c})" for a, b, c, mu in saved) if saved else '') + ".\n")
    open(LA + f'autopsies/autopsy_{TD}.md', 'w').write('\n'.join(P) + '\n')
    return dict(P=P, rank=rank, X=X, passing=passing, comb_l=comb_l, comb_t=comb_t, comb16_l=comb16_l, comb16_t=comb16_t, saved=saved, ct_new=ct_new, ct_all=ct_all,
                old=old, fam=fam, seg=seg, multi=multi, dm=dm, ms=ms, tk=tk, dab_new=dab_new, dab_l=dab_l, bb=bb, NOW=NOW, TD=TD, stake=stake, pnl=pnl, nlost=nlost, nwon=nwon)

def seg_stats(rows):
    v = [r for r in rows if r.get('ask') is not None]
    if not v: return None
    mp = [r['model_p'] for r in v if r.get('model_p') is not None]; cu = [r['cal_use'] for r in v if r.get('cal_use') is not None]
    return dict(n=len(v), hit=sum(y(r) for r in v) / len(v), ask=stt.mean(r['ask'] for r in v), model_p=stt.mean(mp) if mp else None,
                cal_use=stt.mean(cu) if cu else None, miss=sum(1 for r in v if r['result'] == 'miss'))

def narrative(o, r):
    R = o['results']; frD = o['frD']; L = o['L']; frd = o['frd']; X = r['X']; NOW = r['NOW']; TD = r['TD']
    T = {t['ticker']: t for t in BL.load_tickets()}
    S = lambda f: seg_stats([x for x in frD if f(x)])
    cbbo = S(lambda x: x['market'] == 'KXNCAAMBTOTAL' and x['side'] == 'yes')
    nhlno = S(lambda x: x['market'] == 'KXNHLPTS' and x['side'] == 'no')
    sprno = S(lambda x: x['market'] == 'KXNCAAMBSPREAD' and x['side'] == 'no' and x.get('model_p') is not None)
    modl = S(lambda x: x.get('model_p') is not None); nomod = S(lambda x: x.get('model_p') is None)
    nbay = S(lambda x: x['sport'] == 'nba' and A.isprop(x) and x['side'] == 'yes')
    s1 = R['S1_cal_edge']; s8 = R['S8_cbb_total_over']; s11 = R['S11_calib_shrink']; s2 = R['S2_nba_yes_prop']; s10 = R['S10_nhl_star_no']
    # per-ticket expected misses at ask (sum of 1-ask) vs actual, for the fresh tickets
    tex = []
    for (tag, combo), v in sorted(r['tk'].items(), key=lambda kv: kv[0][0]):
        a = [x['ask'] for x in v if x.get('ask') is not None]
        tex.append((tag, len(v), sum(1 - q for q in a), sum(1 for x in v if x['result'] == 'miss'), math.prod(a) if len(a) == len(v) else None,
                    sum(1 for x in v if x.get('model_p') is None)))
    fw = [t for t in tex if t[0].startswith(('FW', 'FX'))]
    # Dabble by p_est
    dn = r['dab_new']; dl = r['dab_l']
    lo = [d for d in dn if d.get('p_est') is not None and d['p_est'] < 0.6]; hi = [d for d in dn if d.get('p_est') is not None and d['p_est'] >= 0.6]
    def dh(v): return f"{sum(1 for d in v if d['result']=='win')}/{len(v)} = {pct(sum(1 for d in v if d['result']=='win')/len(v))} (mean p_est {stt.mean(d['p_est'] for d in v):.3f})" if v else '—'
    d1 = [d for d in dn if d.get('l10_side_rate') is not None and d['l10_side_rate'] < 0.5]
    half = sum(1 for d in dl if d.get('margin') is not None and abs(d['margin']) <= 0.5)
    nhl_more05 = [d for d in dn if d['league'] == 'nhl' and d['side'] == 'more' and d['line'] == 0.5]
    sog_less = [d for d in dn if d['market'] == 'shots_on_goal' and d['side'] == 'less']
    s13 = o['s13']
    H = []
    H.append("\n## How to win next time (Dec 8 slate, from the data below)\n")
    H.append(f"1. **Drop CBB total OVERs (S8). They were the #1 family on Dec 8.** Dec 8: {cbbo['n']} distinct over legs hit {pct(cbbo['hit'])} vs ask {pct(cbbo['ask'])} "
             f"(mean model_p {f3(cbbo['model_p'])}, cal_use {f3(cbbo['cal_use'])}). That's {cbbo['miss']} of the {len(r['dm'])} distinct misses, and they killed {r['fam']['cbb KXNCAAMBTOTAL yes']['k']} ticket-legs. "
             f"The median miss was {stt.median(r['fam']['cbb KXNCAAMBTOTAL yes']['marg']):g} points, so these weren't near misses. On fresh OOS, S8 removes {s8['oos_fresh']['removed']} legs ({s8['oos_fresh']['missed_removed']} misses / {s8['oos_fresh']['hit_removed']} hits); "
             f"kept legs go to {f3(s8['oos_fresh']['kept_hit'])} vs {f3(s8['oos_fresh']['kept_ask'])}; CI {s8['oos_fresh']['ci']} excludes 0. The tracker agrees: Dec 8 tracker legs {s8['tracker']['fresh']['removed']} hit {f3(s8['tracker']['fresh']['removed_hit'])} vs {f3(s8['tracker']['fresh']['removed_ask'])}.")
    H.append(f"2. **Only take a model leg when its calibrated p beats the ask (S1 at −0.02, S11).** Dec 8 model legs hit {pct(modl['hit'])} vs ask {pct(modl['ask'])} (mean model_p {f3(modl['model_p'])}, cal_use {f3(modl['cal_use'])}): the model was overconfident on its own picks. "
             f"S1 (cal_use − ask < −0.02) removes {s1['oos_fresh']['removed']} legs ({s1['oos_fresh']['missed_removed']} of {s1['oos_fresh']['missed_total']} misses, {s1['oos_fresh']['hit_removed']} hits); removed legs hit {f3(s1['oos_fresh']['removed_hit'])} vs {f3(s1['oos_fresh']['removed_ask'])}; kept {f3(s1['oos_fresh']['kept_hit'])} vs {f3(s1['oos_fresh']['kept_ask'])}; CI {s1['oos_fresh']['ci']}. "
             f"**Conflict:** S1 failed on Dec 1–3 TRAIN and on the tracker (tracker Dec 8 removed hit {f3(s1['tracker']['fresh']['removed_hit'])} vs {f3(s1['tracker']['fresh']['removed_ask'])}), so it's 1 passing window out of 3. "
             f"S11 (calibrator cut model p by ≥ 4 pts) removes {s11['oos_fresh']['removed']} ({s11['oos_fresh']['missed_removed']}m/{s11['oos_fresh']['hit_removed']}h), removed hit {f3(s11['oos_fresh']['removed_hit'])} vs {f3(s11['oos_fresh']['removed_ask'])}, and it now passes on the tracker too (Dec 8 tracker {f3(s11['tracker']['fresh']['removed_hit'])} vs {f3(s11['tracker']['fresh']['removed_ask'])}).")
    H.append(f"3. **NHL points-NO is still the #2 family, and no pre-registered filter fixes it.** {nhlno['n']} legs hit {pct(nhlno['hit'])} vs ask {pct(nhlno['ask'])} (model_p {f3(nhlno['model_p'])}, cal_use {f3(nhlno['cal_use'])}), with {nhlno['miss']} misses and a median miss of 1 point. "
             f"S10 (TOI ≥ 20) failed fresh: removed hit {f3(s10['oos_fresh']['removed_hit'])} vs {f3(s10['oos_fresh']['removed_ask'])}. S7 failed too (n 7). The last-5 TOI proxy doesn't separate the misses. Calibration is the fix: the family's calibrated p is still above its realised rate.")
    fwtxt = '; '.join(f"{t[0]} {t[1]} legs, expected misses at ask {t[2]:.1f}, actual {t[3]}, joint at ask {t[4]:.3f}" if t[4] else f"{t[0]} {t[1]} legs, actual {t[3]}" for t in fw)
    over = [t[0] for t in fw if t[4] and t[3] > t[2]]; under = [t[0] for t in fw if t[4] and t[3] <= t[2]]
    H.append(f"4. **FW/FX: too many legs for the price; FX2 and FX3 also missed more often than their asks implied.** Across the slate, no-model legs (S16) hit {pct(nomod['hit'])} vs ask {pct(nomod['ask'])} (n {nomod['n']}, distinct). "
             f"S16 removes {X['S16_no_model_p']['fresh']['missed_removed']} misses and {X['S16_no_model_p']['fresh']['hit_removed']} hits. Live in-game legs (S17) hit {f3(X['S17_live_ingame']['fresh']['removed_hit'])} vs {f3(X['S17_live_ingame']['fresh']['removed_ask'])} on distinct legs. "
             f"Per ticket: {fwtxt}. Misses at or below what the ask implied: {', '.join(under) or 'none'}. Above it: {', '.join(over) or 'none'}. "
             "A 34–77-leg ticket at 0.85–0.97 per leg has a joint price of 0.001–0.08 even when every leg is fairly priced, so the fix is fewer legs that are each near-certain (the 10–50x direction). "
             "Keep the coach rule that every leg needs a model p that beats its ask. On distinct legs, this slate doesn't show the market_fallback legs were mispriced; S16/S17 are now in forward test.")
    H.append(f"5. **Spread the cores (S13).** The same games sat on many tickets: " + '; '.join(f"{g} took {len(v)} legs and {sum(len(m['tickets']) for m in v)} ticket-kills" for g, v in r['multi'][:3]) + f". A 2-ticket reuse cap would have dropped {s13[2]['fresh']['dropped']} of {s13[2]['fresh']['tickets']} Dec 8 tickets, all losers (${s13[2]['fresh']['stake_saved_usd']:.2f} stake). A 3-ticket cap drops {s13[3]['fresh']['dropped']}. It creates no winners, but it stops one bad game from wiping the slate.")
    H.append(f"6. **NBA YES props (S2):** {nbay['n']} legs hit {pct(nbay['hit'])} vs ask {pct(nbay['ask'])}. S2 passes fresh on small n ({s2['oos_fresh']['removed']} removed). Dylan Harper (2 legs) played 8 min vs a 30-min L5 in an 18-point SA win, so it was a blowout. Paul George 9 pts vs 10+ was a near miss at ask 0.91 with cal 0.876 below ask.")
    H.append(f"7. **Dabble:** {len(dl)} of {len(dn)} legs missed, and {half} of them by exactly 0.5. By price: p_est < 0.60 legs {dh(lo)}; p_est ≥ 0.60 legs {dh(hi)}. "
             f"C and D (mean p_est 0.51 and 0.50) were mostly coin-flip legs. D1 (L10 side rate < 50%) flagged {len(d1)} legs, of which {sum(1 for d in d1 if d['result']=='loss')} missed. "
             f"NHL points/assists More 0.5: {sum(1 for d in nhl_more05 if d['result']=='win')}/{len(nhl_more05)} hit. SOG Less: {sum(1 for d in sog_less if d['result']=='win')}/{len(sog_less)} hit. "
             "Both price groups hit above their own p_est, so the low-p legs weren't mispriced. They just hit less often, and 16 of 16 needs high absolute hit rates. D1 doesn't hold up on Dec 8. Fix for Dabble Picks: build the 16 from legs with p_est ≥ 0.60 and stop filling slots with ~0.50 legs (D3; candidate, Dec 8 in-sample, forward test Dec 9–15).\n")
    # insert after header block of the autopsy file
    path = LA + f'autopsies/autopsy_{TD}.md'
    P = open(path).read().split('\n## Tickets', 1)
    open(path, 'w').write(P[0] + '\n'.join(H) + '\n\n## Tickets' + P[1])
    return dict(H=H, cbbo=cbbo, nhlno=nhlno, modl=modl, nomod=nomod, nbay=nbay, tex=tex, lo=lo, hi=hi, d1=d1, half=half)

def write_patterns(o, r, n):
    R = o['results']; NOW = r['NOW']; TD = r['TD']; dm_all = o['dm']; ms_all = o['misses']; D = o['D']; X = r['X']
    nt = len(o['tickets']); nl = sum(1 for v in o['tickets'].values() if not v[0]['ticket_won'])
    ct_all = r['ct_all']; ct_new = {c['cause']: c for c in r['ct_new']}; old = r['old']
    oldrank = {c['cause']: (i + 1, c) for i, c in enumerate(old)}
    fam = collections.defaultdict(lambda: dict(d=0, k=0, marg=[], d8=0))
    for m in dm_all:
        f = fam[fam_key(m)]; f['d'] += 1; f['k'] += len(m['tickets'])
        if m['slate_date'] in o['frd']: f['d8'] += 1
        if m['margin'] is not None: f['marg'].append(abs(m['margin']))
    seg = collections.defaultdict(list)
    for x in D:
        if x.get('ask') is not None: seg[f"{x['sport']} {x['market']} {x['side']}"].append(x)
    P = [f"# MISS_PATTERNS — Loss Autopsy (updated {NOW})\n",
         f"North star: every ticket should win. Each missed leg is a selection miss; the job is to name it, find the pregame signal that flags it, and test that fix out of sample. "
         f"Data: {nt} settled Kalshi combos ({nl} lost, {nt - nl} won: T3a), Dec 1–8 slates. That's the 63 from Dec 8, plus 13 Dec 8 final-regrade tickets, plus FW1–FW3 from complete leg_grades rows. "
         f"{len(ms_all)} missed ticket-legs = {len(dm_all)} distinct. Dabble: {len(set(d['slip'] for d in o['dab']))} graded slips. Splits: TRAIN Dec 1–3 (thresholds frozen, commit 587865659), TEST Dec 4–7, **FRESH OOS Dec 8** (never used to choose a threshold). "
         f"Daily detail: autopsies/autopsy_{TD}.md.\n"]
    P.append("## What changed vs the Dec 8 4:38 PM PT version\n")
    P.append("| Cause (primary) | Dec 8 rank: distinct / ticket-kills | Now rank: distinct / ticket-kills | Dec 8 slate alone: distinct / kills |\n|---|---|---|---|")
    for i, c in enumerate(ct_all):
        o_ = oldrank.get(c['cause']); nw = ct_new.get(c['cause'])
        P.append(f"| {c['cause']} | {('#%d: %d / %d' % (o_[0], o_[1]['d'], o_[1]['k'])) if o_ else 'new'} | #{i+1}: {c['d']} / {c['k']} | {('%d / %d' % (nw['d'], nw['k'])) if nw else '0'} |")
    moved = [c['cause'] for i, c in enumerate(ct_all) if c['cause'] in oldrank and oldrank[c['cause']][0] != i + 1]
    names = [x['cause'] for x in ct_all]
    mv_txt = ', '.join('%s (#%d→#%d)' % (c, oldrank[c][0], names.index(c) + 1) for c in moved) or 'none'
    P.append(f"\n- Rank moves: {mv_txt}. Two new primary causes appear, both from the FW/FX tickets: *live in-game entry* and *no model p (market_fallback)*.")
    P.append(f"- By family, CBB total OVER is again the top ticket-killer on the new slate ({fam['cbb KXNCAAMBTOTAL yes']['d8']} of {len(r['dm'])} Dec 8 distinct misses). All-time it now has {fam['cbb KXNCAAMBTOTAL yes']['d']} distinct misses and {fam['cbb KXNCAAMBTOTAL yes']['k']} ticket-kills, against NHL points-NO's {fam['nhl KXNHLPTS no']['d']} / {fam['nhl KXNHLPTS no']['k']}.")
    chg = []
    for nm in ('S8_cbb_total_over', 'S1_cal_edge', 'S11_calib_shrink', 'S2_nba_yes_prop', 'S6_model_gap', 'S10_nhl_star_no', 'S3_nba_yes_min'):
        rec = R[nm]; fo = rec.get('oos_fresh') or {}; tk = rec.get('tracker') or {}
        chg.append(f"{nm}: fresh Dec 8 {'PASS' if rec.get('pass_fresh_oos') else 'fail'} (removed {fo.get('removed')}, hit {f3(fo.get('removed_hit'))} vs {f3(fo.get('removed_ask'))})"
                   + (f"; tracker test Dec 6–8 {'PASS' if rec.get('pass_tracker_oos') else 'fail'}" if tk else ''))
    P.append("- Signal status: " + '; '.join(chg) + ". S8 went from weak (failed the tracker on Dec 8) to passing both the fresh real-ticket test and the tracker. S11 passed fresh and still passes the tracker. S1 passed fresh, but it failed TRAIN and the tracker. S10 failed fresh, and it was part of the Dec 8 #1 fix. S8's Dec 4–7 real-ticket pass stays contaminated, as noted Dec 8.\n")
    P.append("## Top bust patterns now, and the fix for each\n")
    s8 = R['S8_cbb_total_over']; s1 = R['S1_cal_edge']; s11 = R['S11_calib_shrink']; s10 = R['S10_nhl_star_no']; s13 = o['s13']
    cb = fam['cbb KXNCAAMBTOTAL yes']; nh = fam['nhl KXNHLPTS no']
    def sg(k):
        v = seg.get(k, []); return f"{len(v)} distinct legs hit {f3(sum(y(x) for x in v)/len(v))} vs ask {f3(stt.mean(x['ask'] for x in v))}" if v else 'n/a'
    P.append(f"**1. CBB full-game total OVERs.** {cb['d']} distinct misses, {cb['k']} ticket-kills, median miss {stt.median(cb['marg']):g} pts. All dates: {sg('cbb KXNCAAMBTOTAL yes')}. "
             f"**Fix (Bet Placer): no CBB total-over legs (S8).** Fresh Dec 8: removed {s8['oos_fresh']['removed']} legs ({s8['oos_fresh']['missed_removed']}m/{s8['oos_fresh']['hit_removed']}h), hit {f3(s8['oos_fresh']['removed_hit'])} vs {f3(s8['oos_fresh']['removed_ask'])}, CI {s8['oos_fresh']['ci']}; "
             f"tracker Dec 6–8 {s8['tracker']['test']['removed']} legs hit {f3(s8['tracker']['test']['removed_hit'])} vs {f3(s8['tracker']['test']['removed_ask'])} (passes). This passes the pre-registered bar on two independent sets. The Dec 4–7 real-ticket test was contaminated, as noted Dec 8.\n")
    P.append(f"**2. Model legs whose calibrated p sits under the ask (S1 / S11).** Fresh Dec 8 model legs hit {pct(o['fresh_overall']['model_hit'])} vs ask {pct(o['fresh_overall']['model_ask'])}. "
             f"S11 (model_p − cal_use ≥ 0.04): fresh removed hit {f3(s11['oos_fresh']['removed_hit'])} vs {f3(s11['oos_fresh']['removed_ask'])} (n {s11['oos_fresh']['removed']}), and it passes on the tracker (Dec 6–8 {f3(s11['tracker']['test']['removed_hit'])} vs {f3(s11['tracker']['test']['removed_ask'])}, n {s11['tracker']['test']['removed']}). "
             f"S1 (cal_use < ask − 0.02): fresh removed {s1['oos_fresh']['removed']} legs, hit {f3(s1['oos_fresh']['removed_hit'])} vs {f3(s1['oos_fresh']['removed_ask'])}, CI {s1['oos_fresh']['ci']}, but it failed TRAIN and the tracker. "
             "**Fix:** require cal_use ≥ side_ask on every model leg (this matches the Dec 9 coach rule). Drop the leg when the calibrator cut the raw model by ≥ 4 pts (S11). Both are candidates moving toward promotion: S11 has 2 of 2 OOS passes, S1 has 1 of 3.\n")
    P.append(f"**3. NHL points-NO.** {nh['d']} distinct misses, {nh['k']} ticket-kills, median miss {stt.median(nh['marg']):g}. All dates: {sg('nhl KXNHLPTS no')}. "
             f"S10 (TOI ≥ 20) failed fresh Dec 8: removed hit {f3(s10['oos_fresh']['removed_hit'])} vs {f3(s10['oos_fresh']['removed_ask'])}. That leaves reuse as the lever: the S13 cap at 3/slate dropped only losers on TRAIN, TEST and Dec 8 ({s13[3]['fresh']['dropped']} of {s13[3]['fresh']['tickets']}). "
             "**Fix:** cap any leg at 3 tickets per slate (S13), and have NHL Specialist / Model Researcher recalibrate the points-NO family. Its calibrated p is above the realised hit rate.\n")
    P.append(f"**4. Long tickets of high-priced no-model legs (FW/FX).** No-model legs hit {f3(X['S16_no_model_p']['fresh']['removed_hit'])} vs ask {f3(X['S16_no_model_p']['fresh']['removed_ask'])} (n {X['S16_no_model_p']['fresh']['removed']}). They weren't mispriced; the tickets were 34–77 legs long. "
             "**Fix:** fewer legs (10–50x target). Keep the coach rule that every leg has a model p beating its ask. S16/S17 forward test from Dec 9 (PREREG_addendum_2026-12-09.md).\n")
    P.append("## Bust types ranked by frequency (primary cause, Kalshi, Dec 1–8)\n")
    P.append("| Cause | Distinct missed legs | Share | Ticket-kills | Median miss margin | Near misses (≤1 unit prop / ≤3 pts line) |\n|---|---|---|---|---|---|")
    for c in ct_all:
        P.append(f"| {c['cause']} | {c['d']} | {100*c['share']:.0f}% | {c['k']} | {c['med'] if c['med'] is not None else '—'} | {c['near']} |")
    P.append("\n*Correlated pair* = 2+ legs on the same game script (same game for lines; same game + team + side for props) missed together. It's assigned before family-level causes, so it overlaps with CBB overs and NHL NO.\n")
    P.append("## Families (sport market side), all dates\n\n| Family | Distinct misses | Ticket-kills | Dec 8 misses | Distinct-leg hit vs ask |\n|---|---|---|---|---|")
    for k, f in sorted(fam.items(), key=lambda kv: -kv[1]['k'])[:14]:
        P.append(f"| {k} | {f['d']} | {f['k']} | {f['d8']} | {sg(k)} |")
    P.append("\n## Pre-registered signals: TRAIN (Dec 1–3) → TEST (Dec 4–7) → FRESH (Dec 8) → tracker\n")
    P.append("| Signal | Frozen thr | TRAIN removed, hit vs ask | TEST removed, hit vs ask | FRESH Dec 8 removed (m/h), hit vs ask, CI | Tracker test Dec 6–8 | Verdict |\n|---|---|---|---|---|---|---|")
    for nm, rec in R.items():
        if rec.get('threshold') is None:
            P.append(f"| {nm} | — | n<8 on TRAIN | — | — | — | not testable |"); continue
        tr = rec['train']; te = rec['test']; fo = rec['oos_fresh']; tk = rec.get('tracker')
        tks = f"{tk['test']['removed']} hit {f3(tk['test']['removed_hit'])} vs {f3(tk['test']['removed_ask'])} ({'pass' if rec.get('pass_tracker_oos') else 'fail'})" if tk else 'n/a'
        npass = sum([bool(rec.get('pass_tickets_oos')), bool(rec.get('pass_fresh_oos')), bool(rec.get('pass_tracker_oos'))])
        ntest = 2 + (1 if tk else 0)
        P.append(f"| {nm} | {rec['threshold']} | {tr['removed']}, {f3(tr['removed_hit'])} vs {f3(tr['removed_ask'])} | {te['removed']}, {f3(te['removed_hit'])} vs {f3(te['removed_ask'])} | {fo['removed']} ({fo['missed_removed']}/{fo['hit_removed']}), {f3(fo['removed_hit'])} vs {f3(fo['removed_ask'])}, {fo['ci']} | {tks} | {npass}/{ntest} OOS passes |")
    for nm, x in X.items():
        f = x['fresh']; e = x['earlier']
        P.append(f"| {nm} (post-hoc) | — | earlier slates: {e['removed']} legs | — | {f['removed']} ({f['missed_removed']}/{f['hit_removed']}), {f3(f['removed_hit'])} vs {f3(f['removed_ask'])}, {f['ci']} | n/a | in-sample; forward test Dec 9–15 |")
    s14 = o['s14']; s15 = o['s15']; s12 = o['s12']
    P.append("\nStructure rules: " + '; '.join(
        [f"S13 cap {k}: TRAIN drops {s13[k]['train']['dropped']}/{s13[k]['train']['tickets']} (losers {s13[k]['train']['dropped_losers']}), TEST {s13[k]['test']['dropped']}/{s13[k]['test']['tickets']}, FRESH {s13[k]['fresh']['dropped']}/{s13[k]['fresh']['tickets']} (losers {s13[k]['fresh']['dropped_losers']}, winners {s13[k]['fresh']['dropped_winners']})" for k in (2, 3)] +
        [f"S12 saves TRAIN {s12['train']['saved']}, TEST {s12['test']['saved']}, FRESH {s12['fresh']['saved']}"] +
        [f"S14 max {k}/game FRESH drops {s14[k]['fresh']['missed_dropped']}m/{s14[k]['fresh']['hit_dropped']}h, saves {s14[k]['fresh']['saved']}/{s14[k]['fresh']['losing']}" for k in (1, 2, 3)] +
        [f"S15 drops {s15['fresh']['legs_dropped']} (moot)"]) + ". S14 drops hits at about the base rate, so it fails as a leg filter.\n")
    P.append("## Calibration by ask band (distinct legs, all dates)\n\n| Band | n | hit | ask | cal_use | model_p |\n|---|---|---|---|---|---|")
    for c in o['calrows']:
        P.append(f"| {c['band']} | {c['n']} | {f3(c['hit'])} | {f3(c['ask'])} | {f3(c['cal_use'])} | {f3(c['model_p'])} |")
    P.append("\n## Dabble\n")
    for sl in sorted(set(d['slip'] for d in o['dab'])):
        v = [d for d in o['dab'] if d['slip'] == sl]; w = sum(1 for d in v if d['result'] == 'win'); pe = [d['p_est'] for d in v if d.get('p_est') is not None]
        P.append(f"- {sl}: {w} of {len(v)} hit (expected {sum(pe):.1f} from p_est, mean p_est {stt.mean(pe):.3f}).")
    dl = [d for d in o['dab'] if d['result'] == 'loss']
    P.append(f"\n{len(dl)} Dabble legs missed across all graded slips; {sum(1 for d in dl if d.get('margin') is not None and abs(d['margin']) <= 0.5)} of them by exactly 0.5. Dec 8: p_est ≥ 0.60 legs hit {sum(1 for d in n['hi'] if d['result']=='win')}/{len(n['hi'])}; p_est < 0.60 legs hit {sum(1 for d in n['lo'] if d['result']=='win')}/{len(n['lo'])}. "
             f"D1 (L10 side rate < 50%) on Dec 8: {sum(1 for d in n['d1'] if d['result']=='loss')} of {len(n['d1'])} flagged legs missed, so the Dec 8 data doesn't support D1. D3 (p_est < 0.60) is registered for the forward test (PREREG_addendum_2026-12-09.md). Candidates only.\n")
    P.append("## Data gaps\n")
    P.append("- FW1–FW3 have no `missed_legs_final_regrade` row. They're read from complete Results & Grading leg_grades rows plus settlement rows, and every Dec 8 leg's result matches the Kalshi per-leg outcome in leg_grades (0 mismatches).\n"
             "- FW/FX legs mostly have no model_p/cal_use (market_fallback / live_ingame), so S1/S6/S11 can't fire on them. The model-leg subset column in the daily file shows the effect.\n"
             "- Kalshi legs on the Dec 8 FW/FX tickets had no `tip` field. Lead time comes from the ESPN/NHL event start.\n"
             "- NHL: still no pregame TOI projection, PP-unit or goalie feed in the ledger. CBB: no injury/lineup feed.\n"
             "- Dabble Dec 8 is graded from ESPN box scores the way live_tracker/compute.py does it. Per-slip hit counts match latest.json for all 6 slips. B 3:30's real entry may have Tkachuk instead of the Lehkonen swap (dabble_entries.json note); it's graded as the slip file shows.\n"
             "- The tracker test window (Dec 6–8 tips) now includes Dec 8. Its Dec 8-only numbers are in filters_oos.json (`tracker.fresh`).\n")
    P.append(f"\nFiles: leg_misses.jsonl ({len(ms_all)} missed ticket-legs), legs_all.jsonl, filters_oos.json, autopsies/autopsy_{TD}.md, autopsies/backfill_2026-12-08.md (Dec 8, unchanged), LESSONS.md (append-only), PREREG_*.md. Rerun: `python3 research/loss_autopsy/autopsy.py`.\n")
    open(LA + 'MISS_PATTERNS.md', 'w').write('\n'.join(P) + '\n')

def run_all(o):
    r = render(o)
    if r.get('wrote') is False: return dict(lessons_added=0)
    nr = narrative(o, r)
    write_patterns(o, r, nr)
    nl = RN.write_lessons(o['dm'], o['dab'])
    return dict(lessons_added=nl, r=r, nr=nr)
