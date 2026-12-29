"""Render MISS_PATTERNS.md, autopsies/backfill_<date>.md and append to LESSONS.md from analyze.run()."""
import json, collections, statistics as stt, datetime as dt, os, sys, subprocess, math
sys.path.insert(0, '/workspace/master-betting/research/loss_autopsy')
import analyze as A
LA = A.LA

def now_pt():
    return subprocess.check_output(['date', '+%a %b %-d %Y, %-I:%M %p PT']).decode().strip()

def pct(x): return '—' if x is None else f"{100*x:.1f}%"
def f3(x): return '—' if x is None else f"{x:.3f}"

def sig_line(nm, rec):
    th = rec.get('threshold'); tr = rec.get('train') or {}; te = rec.get('test') or {}
    tt = rec.get('test_tickets') or {}; trt = rec.get('train_tickets') or {}
    s = f"| {nm} | {rec['desc']} | {th} | "
    if tr:
        s += f"{tr['removed']} ({tr['missed_removed']}m/{tr['hit_removed']}h), hit {f3(tr['removed_hit'])} vs ask {f3(tr['removed_ask'])} | "
        s += f"{te['removed']} ({te['missed_removed']}m/{te['hit_removed']}h), hit {f3(te['removed_hit'])} vs ask {f3(te['removed_ask'])}, CI {te['ci']} | "
        s += f"{tt.get('saved',0)}/{tt.get('losing',0)} (train {trt.get('saved',0)}/{trt.get('losing',0)}; winner touched train {trt.get('winning_touched',0)}) | "
    else:
        s += "n<8 on train | — | — | "
    t = rec.get('tracker')
    if t:
        a, b = t['train'], t['test']
        s += f"thr {t['threshold']}: train {a['removed']} hit {f3(a['removed_hit'])} vs {f3(a['removed_ask'])}; test {b['removed']} ({b['missed_removed']}m/{b['hit_removed']}h) hit {f3(b['removed_hit'])} vs {f3(b['removed_ask'])}, CI {b['ci']} |"
    else:
        s += "not testable on tracker |"
    return s

def verdict(rec):
    out = []
    if rec.get('pass_tickets_oos'): out.append('passes real-ticket OOS bar')
    elif rec.get('test'): out.append('fails/untestable on real-ticket OOS')
    if rec.get('threshold') is None and not rec.get('tracker'): return 'not testable (fewer than 8 qualifying legs on TRAIN; only Q5COT2EIU legs qualify)'
    if 'pass_tracker_oos' in rec: out.append('passes tracker OOS bar' if rec['pass_tracker_oos'] else 'fails tracker OOS bar')
    return '; '.join(out)

LESSON_SIGNAL_TEXT = {
 'S3_nba_yes_min': 'S3: NBA YES prop with last-5 minutes < 30',
 'S8_cbb_total_over': 'S8: CBB total over (no proven edge; passed Dec 8 fresh OOS; drop)',
 'S10_nhl_star_no': 'S10: NHL points-NO on a player averaging 20+ TOI over last 5',
 'S7_nhl_pts_no_band': 'S7: NHL points-NO priced .74-.78',
 'S4_no_line_at_typical': 'S4: NO prop where player reached line in 40%+ of last 10',
 'S5_l10_rate_gap': 'S5: last-10 side rate 20+ pts below ask',
 'S1_cal_edge': 'S1: calibrated p 2+ pts below ask (passed Dec 8 fresh OOS)',
 'S2_nba_yes_prop': 'S2: NBA YES prop without 5-pt calibrated edge (passed Dec 8 fresh OOS, n 14)',
 'S6_model_gap': 'S6: raw model well above market (tracker: 5+ pts) — model overconfident',
 'S9_stale_price': 'S9: priced 24+ h before tip (stale)',
 'S11_calib_shrink': 'S11: calibrator cut model p by 4+ pts (passed tracker and Dec 8 fresh OOS)',
}
# only signals whose removed legs underperformed price on at least one TRAIN split (real tickets or tracker); S1/S2/S4/S5 failed on TRAIN
# Dec 9: signals that passed the fresh Dec 8 OOS bar go first (S8, S11, S1, S2); the rest keep their Dec 8 order
SIGNAL_PRIORITY = ['S8_cbb_total_over', 'S11_calib_shrink', 'S1_cal_edge', 'S2_nba_yes_prop', 'S9_stale_price', 'S3_nba_yes_min', 'S10_nhl_star_no', 'S7_nhl_pts_no_band', 'S6_model_gap']

def best_signal_text(m):
    fired = [x.split('(')[0] for x in m['pregame_signals_fired']]
    for s in SIGNAL_PRIORITY:
        if s in fired: return LESSON_SIGNAL_TEXT[s]
    if any(t.startswith('live_ingame_entry') for t in m['cause_tags']): return 'S17 (post-hoc, Dec 9 addendum): bought after start with no live-state model; leave live in-game legs out or log the live-state reason'
    if any(t.startswith('no_model_p') for t in m['cause_tags']): return 'S16 (post-hoc, Dec 9 addendum): no model probability (market_fallback, ask only); needs a model p that beats side_ask before use'
    for s2, txt in (('S1_cal_edge', 'S1: calibrated p 2+ pts below ask (passed Dec 8 fresh OOS)'), ('S2_nba_yes_prop', 'S2: NBA YES prop without 5-pt calibrated edge (passed Dec 8 fresh OOS)')):
        if s2 in fired: return txt
    if m['sport'] == 'nhl': return 'none in current data; needs projected TOI / PP-unit and team-total input (NHL Specialist)'
    if m['sport'] == 'cbb': return 'none in current data; needs CBB injury/lineup check and pace input (NCAAB Specialist)'
    if m['sport'] == 'nfl': return 'S9 stale price would have caught it only if lead > 24h was enforced (placed 6 days early)'
    if m['market'] == 'KXNBAGAME': return 'none in current data; price was not logged at placement (log side_ask on every leg)'
    return 'none in current data; needs pregame minutes projection + injury news at lock (NBA Specialist)'

def why_text(m):
    tags = [t for t in m['cause_tags'] if not t.startswith('yes_side_nba_prop')]
    base = A.margin_text(dict(m, thr=m['line'], stat=None) if False else _shim(m))
    return f"{m['cause']}: {base}" + (f"; {', '.join(tags[:3])}" if tags else '')

def _shim(m):
    # margin_text needs leg-like fields
    r = dict(market=m['market'], side=m['side'], thr=m['line'], actual=m['actual'], margin=m['margin'])
    return r

def write_lessons(dm, dab):
    path = LA + 'LESSONS.md'
    header = ("# LESSONS (Loss Autopsy) — APPEND-ONLY\n\n"
              "One line per missed leg: `date | leg | why it missed | pregame signal that would have caught it`.\n"
              "**Append-only: earlier lines are never rewritten or deleted.** Corrections are new lines that start with `CORRECTION:`.\n"
              "Bet Placer and Dabble Picks read this before every build. Signals are defined in MISS_PATTERNS.md (S-numbers); none is a live rule until it passes its pre-registered OOS test.\n\n")
    existing = set()
    if os.path.exists(path):
        for line in open(path):
            if line.startswith('20') and '|' in line:
                parts = [p.strip() for p in line.split('|')]
                existing.add((parts[0], parts[1]))
    else:
        open(path, 'w').write(header)
    new = []
    for m in sorted(dm, key=lambda m: (m['date'], m['sport'], m['leg'])):
        leg = f"{m['leg']} [{m['sport'].upper()} {m['ticker']}] ask {m['ask'] if m['ask'] is not None else 'n/a'}; killed {len(m['tickets'])} ticket(s): {','.join(m['tickets'])}"
        key = (m['date'], leg)
        if key in existing: continue
        why = f"{m['cause']}: {A.margin_text(_shim(m))}"
        tags = [t for t in m['cause_tags'] if not t.startswith('yes_side_nba_prop')]
        if tags: why += '; ' + '; '.join(tags[:3])
        new.append(f"{m['date']} | {leg} | {why} | {best_signal_text(m)}\n")
    for d in sorted([d for d in dab if d['result'] == 'loss'], key=lambda d: (d['date'], d['slip'], d['player'])):
        leg = f"Dabble {d['slip']}: {d['player']} ({d['team']}) {d['market']} {d['side']} {d['line']}; p_est {d.get('p_est')}"
        key = (d['date'], leg)
        if key in existing: continue
        mt = f"actual {d['actual']:g} vs {d['line']} (missed by {abs(d['margin']):g})" if d.get('margin') is not None else 'n/a'
        mins = f"; minutes {d['minutes']:.0f} vs L5 {d['l5_min']:.0f}" if d.get('minutes') and d.get('l5_min') else ''
        sig = 'D1: L10 side rate < 50%' if (d.get('l10_side_rate') is not None and d['l10_side_rate'] < 0.5) else \
              ('D2: low-line threes More (<=1.5) — volume-variance leg' if d['market'] == 'threes' and d['side'] == 'more' and d['line'] <= 1.5 else
               ('D3 (candidate, Dec 9 addendum): p_est < 0.60, a near coin-flip leg; build from p_est >= 0.60' if d['date'] >= '2026-12-08' and d.get('p_est') is not None and d['p_est'] < 0.60 else
                'none in current data (missed by one unit; p_est ~0.6 legs miss ~40% of the time)' if d.get('margin') is not None and abs(d['margin']) <= 0.5 else
                'none in current data'))
        new.append(f"{d['date']} | {leg} | {d['cause']}: {mt}{mins}; {', '.join(d['cause_tags'])} | {sig}\n")
    with open(path, 'a') as fh:
        for l in new: fh.write(l)
    return len(new)

def render(o):
    R = o['results']; ov = o['overall']; NOW = now_pt()
    dm = o['dm']; ms = o['misses']; dab = o['dab']
    # --- families ---
    fam = collections.defaultdict(lambda: dict(d=0, k=0, marg=[], near=0))
    for m in dm:
        k = f"{m['sport']} {m['market']} {m['side']}"
        f = fam[k]; f['d'] += 1; f['k'] += len(m['tickets'])
        if m['margin'] is not None:
            f['marg'].append(abs(m['margin']))
            if (A.isprop(dict(market=m['market'])) and abs(m['margin']) <= 1) or (not A.isprop(dict(market=m['market'])) and abs(m['margin']) <= 3): f['near'] += 1
    seg = {s['seg']: s for s in o['segrows']}
    causes = collections.Counter(m['cause'] for m in dm); causes_k = collections.Counter(m['cause'] for m in ms)
    cmarg = collections.defaultdict(list); cnear = collections.Counter()
    for m in dm:
        if m['margin'] is not None:
            cmarg[m['cause']].append(abs(m['margin']))
            if (A.isprop(dict(market=m['market'])) and abs(m['margin']) <= 1) or (not A.isprop(dict(market=m['market'])) and abs(m['margin']) <= 3): cnear[m['cause']] += 1
    near = o['near']
    nloss = sum(1 for v in o['tickets'].values() if not v[0]['ticket_won']); nt = len(o['tickets'])
    s13 = o['s13']; s12 = o['s12']
    L = o['L']; dates = sorted(set(r['slate_date'] for r in L)); trd = [d for d in dates if d <= A.TRAIN_END]; ted = [d for d in dates if d > A.TRAIN_END]
    s14 = {k: (A.structure_eval(L, 'game', k, trd), A.structure_eval(L, 'game', k, ted)) for k in (1, 2, 3)}
    s15 = (A.structure_eval(L, 'qty', None, trd), A.structure_eval(L, 'qty', None, ted))
    comb = lambda r: A.SIGNALS['S6_model_gap']['f'](r, 0.05) or A.SIGNALS['S8_cbb_total_over']['f'](r, -9) or A.SIGNALS['S10_nhl_star_no']['f'](r, 20)
    D = o['D']
    ctr = A.leg_metrics([r for r in D if r['slate_date'] <= A.TRAIN_END], comb); cte = A.leg_metrics([r for r in D if r['slate_date'] > A.TRAIN_END], comb)
    ctt = A.ticket_metrics(L, comb, trd); cttest = A.ticket_metrics(L, comb, ted)
    saved_list = []
    for k, v in o['tickets'].items():
        keep = [r for r in v if not comb(r)]
        if keep and not v[0]['ticket_won'] and all(r['result'] != 'miss' for r in keep):
            mult = (1 / math.prod(r['ask'] for r in keep)) if all(r.get('ask') for r in keep) else None
            saved_list.append((k[0], v[0]['slate_date'], len(v), len(keep), mult))
    need = A.needed_rates()
    dab_l = [d for d in dab if d['result'] == 'loss']
    dab_near = sum(1 for d in dab_l if d.get('margin') is not None and abs(d['margin']) <= 0.5)

    # ---------------- MISS_PATTERNS.md ----------------
    P = []
    P.append(f"# MISS_PATTERNS — Loss Autopsy (updated {NOW})\n")
    P.append("North star: every ticket should win. Each missed leg below is a selection miss; the job is to name it, find the pregame signal that flags it, and test that fix out of sample. Data: 63 settled Kalshi combos with final-regrade rows (62 lost, 1 won: T3a), Dec 1–7 slates; 3 graded Dabble slips. Pre-registration: PREREG_filters_2026-12-08.md (commit 587865659) + addendum (2314a817d), both committed before any test-split score.\n")
    P.append("## Top 3 bust patterns and the fix for each\n")
    s10 = R['S10_nhl_star_no']; s3 = R['S3_nba_yes_min']; s8 = R['S8_cbb_total_over']
    f_nhl = fam['nhl KXNHLPTS no']; f_cbb = fam['cbb KXNCAAMBTOTAL yes']
    nba_yes = [fam[k] for k in ('nba KXNBAREB yes', 'nba KXNBAAST yes', 'nba KXNBAPTS yes', 'nba KXNBA3PT yes')]
    P.append(f"**1. NHL points-NO legs on high-TOI players, stacked across many tickets.** {f_nhl['d']} distinct missed legs, {f_nhl['k']} ticket-kills (most of any family); median miss = {stt.median(f_nhl['marg']) if f_nhl['marg'] else '—'} point, {f_nhl['near']} of {f_nhl['d']} missed by exactly 1. On distinct legs the family hits {seg['nhl KXNHLPTS no']['hit']:.3f} vs ask {seg['nhl KXNHLPTS no']['ask']:.3f}, so it isn't mispriced on its own. The damage came from reusing the same few legs (McDavid 3+ NO missed on 13 tickets, O'Reilly 2+ NO on 12, Bourque 2+ NO and Dunn 2+ NO on 6 each, Hutson 2+ NO on 4) and from star players with big TOI.\n"
             f"- **Filter (Bet Placer, mechanical):** drop any NHL points-NO leg whose player averaged ≥ 20:00 TOI over his last 5 games (S10), **and** cap every leg at 3 tickets per slate (S13).\n"
             f"- **OOS:** S10 on Dec 4–7 real tickets removed {s10['test']['removed']} distinct legs ({s10['test']['missed_removed']} missed / {s10['test']['hit_removed']} hit), hit {f3(s10['test']['removed_hit'])} vs ask {f3(s10['test']['removed_ask'])}. On TRAIN it removed {s10['train']['removed']} legs, hit {f3(s10['train']['removed_hit'])} vs {f3(s10['train']['removed_ask'])}. It saves 0 test tickets by itself. The tracker has no TOI field, so it can't be checked there. S13 cap 3: train would have dropped {s13[3]['train']['dropped']} of {s13[3]['train']['tickets']} tickets (all losers, ${s13[3]['train']['stake_saved_usd']:.0f} stake), test {s13[3]['test']['dropped']} of {s13[3]['test']['tickets']}. The cap doesn't create a winner. What it does is stop one miss from killing 13 tickets. **Verdict: small n (16 test legs, 4 games); candidate only.**\n")
    s6 = R['S6_model_gap']
    g05 = lambda r: A.SIGNALS['S6_model_gap']['f'](r, 0.05)
    s6tr = A.leg_metrics([r for r in D if r['slate_date'] <= A.TRAIN_END], g05); s6te = A.leg_metrics([r for r in D if r['slate_date'] > A.TRAIN_END], g05)
    P.append(f"**2. Model-overconfident legs: our raw model well above the market.** These are legs the model \"liked\" because it priced them 5+ pts over the ask: many NBA YES role-player props, CBB overs and NHL stars. In the tracker those legs underperform their price, and they are exactly the legs a model-floor builder prefers.\n"
             f"- **Filter:** drop any leg where raw model_p − side_ask ≥ 0.05 (S6), unless that sport×market segment is certified on Model Researcher's scoreboard.\n"
             f"- **OOS (pre-registered tracker test, the only S6 test that passed the bar):** TRAIN Dec 3–5 {s6['tracker']['train']['removed']} legs, hit {f3(s6['tracker']['train']['removed_hit'])} vs ask {f3(s6['tracker']['train']['removed_ask'])}; TEST Dec 6–7 {s6['tracker']['test']['removed']} legs ({s6['tracker']['test']['missed_removed']} missed / {s6['tracker']['test']['hit_removed']} hit), hit {f3(s6['tracker']['test']['removed_hit'])} vs {f3(s6['tracker']['test']['removed_ask'])} (−3.8 pts vs the pool's −1.4), CI {s6['tracker']['test']['ci']}. **Conflict:** on real tickets the legs at ≥ 0.05 hit {f3(s6tr['removed_hit'])} vs {f3(s6tr['removed_ask'])} on Dec 1–3 TRAIN (above price, n {s6tr['removed']}) but {f3(s6te['removed_hit'])} vs {f3(s6te['removed_ask'])} on Dec 4–7 TEST (n {s6te['removed']}, {s6te['missed_removed']} of {s6te['missed_total']} misses; exploratory, because the prereg picked 0.12 on real TRAIN, which removed only {s6['test']['removed']} TEST legs). Saves 0 test tickets alone. **Verdict: best clean OOS signal so far, CI still crosses 0; candidate.**\n")
    P.append(f"**3. CBB full-game total OVERs.** {f_cbb['d']} distinct misses, {f_cbb['k']} ticket-kills; median miss {stt.median(f_cbb['marg']) if f_cbb['marg'] else '—'} points (these weren't close). Distinct legs hit {seg['cbb KXNCAAMBTOTAL yes']['hit']:.3f} vs ask {seg['cbb KXNCAAMBTOTAL yes']['ask']:.3f}. On Dec 4, six overs each killed 4 tickets: Harvard/Duke 124 vs o129.5, Grambling/TNST 120 vs o144.5, KSU/Seton Hall 129 vs o133.5, Wagner/High Point 125 vs o126.5, Sacred Heart/Marist 117 vs o130.5, Hawaii/LMU 117 vs o122.5.\n"
             f"- **Filter:** don't use CBB total-over legs until a CBB total model beats the ask OOS (S8). CBB spreads/ML stay in.\n"
             f"- **OOS:** real-ticket TEST removed {s8['test']['removed']} legs ({s8['test']['missed_removed']} missed / {s8['test']['hit_removed']} hit), hit {f3(s8['test']['removed_hit'])} vs ask {f3(s8['test']['removed_ask'])}; it passes the real-ticket bar and alone saves {s8['test_tickets']['saved']} of 9 test tickets. **But that test is contaminated:** my brief already said the Dec 4 overs killed those tickets. The clean tracker test: TRAIN {s8['tracker']['train']['removed']} legs hit {f3(s8['tracker']['train']['removed_hit'])} vs {f3(s8['tracker']['train']['removed_ask'])}; TEST {s8['tracker']['test']['removed']} hit {f3(s8['tracker']['test']['removed_hit'])} vs {f3(s8['tracker']['test']['removed_ask'])}, CI {s8['tracker']['test']['ci']}. That is below price but only as far below as the whole pool, so it **fails** the tracker bar. On real-ticket TRAIN it was neutral ({f3(s8['train']['removed_hit'])} vs {f3(s8['train']['removed_ask'])}). **Verdict: weak; keep as a veto until NCAAB Specialist has a total model.**\n")
    P.append(f"**Runner-up: NBA YES props on sub-30-minute players (S3).** NBA YES families: {sum(f['d'] for f in nba_yes)} distinct misses, {sum(f['k'] for f in nba_yes)} ticket-kills. Distinct-leg hit vs ask: PTS YES {seg['nba KXNBAPTS yes']['hit']:.3f} vs {seg['nba KXNBAPTS yes']['ask']:.3f}, REB YES {seg['nba KXNBAREB yes']['hit']:.3f} vs {seg['nba KXNBAREB yes']['ask']:.3f}, AST YES {seg['nba KXNBAAST yes']['hit']:.3f} vs {seg['nba KXNBAAST yes']['ask']:.3f}. AST YES beat its price on distinct legs; it killed tickets because its misses were reused (K. George 4+ on 12 tickets). The worst misses were minutes: Okoro 18 min vs 30 avg, P. Williams 14 vs 18, Josh Green 3 vs 25. Rule: drop NBA prop YES when last-5 avg minutes < 30. Real TRAIN: {s3['train']['removed']} legs hit {f3(s3['train']['removed_hit'])} vs {f3(s3['train']['removed_ask'])}; real TEST has 0 NBA YES legs. Tracker TRAIN {f3(s3['tracker']['train']['removed_hit'])} vs {f3(s3['tracker']['train']['removed_ask'])} (n {s3['tracker']['train']['removed']}); TEST {f3(s3['tracker']['test']['removed_hit'])} vs {f3(s3['tracker']['test']['removed_ask'])} (n {s3['tracker']['test']['removed']}, CI {s3['tracker']['test']['ci']}). **Fails** the tracker bar: the edge shrank to −1.3 pts, the same as the pool. Keep testing with a real minutes *projection* rather than a last-5 average.\n")
    P.append(f"**Top three combined (S10 + S6 at 0.05 + S8), leg-level, real tickets (exploratory: S6 threshold taken from the tracker).** TEST: removes {cte['removed']} of {cte['n']} distinct legs ({cte['missed_removed']} of {cte['missed_total']} misses, {cte['hit_removed']} of {cte['hit_total']} hits); kept legs hit {f3(cte['kept_hit'])} vs ask {f3(cte['kept_ask'])} (baseline {f3(cte['base_hit'])} vs {f3(cte['base_ask'])}). Tickets that would have cashed with only their kept legs: TEST {cttest['saved']} of {cttest['losing']}, TRAIN {ctt['saved']} of {ctt['losing']}; it touches the one winner (T3a) on TRAIN. Saved tickets, with the kept legs' at-ask multiplier: " + ', '.join(f"{t} ({d}, {n}→{k} legs, ~{m:.1f}x)" for t, d, n, k, m in sorted(saved_list, key=lambda x: x[1]) if m) + ". Those are shorter, lower-payout tickets. The Dec 4 TEST saves lean on S8, which is contaminated (see above), so treat this as an upper bound.\n")
    P.append("**Key finding about the existing gate:** Results & Grading's proposed `cal_use > side_ask` gate (S1) does **not** pick better legs OOS. In the tracker, legs with calibrated p ≥ ask + 2 pts hit "
             f"{f3(R['S1_cal_edge']['tracker']['train']['kept_hit'])} vs ask {f3(R['S1_cal_edge']['tracker']['train']['kept_ask'])} (TRAIN) and {f3(R['S1_cal_edge']['tracker']['test']['kept_hit'])} vs {f3(R['S1_cal_edge']['tracker']['test']['kept_ask'])} (TEST). On real tickets, legs with cal_use < ask hit *above* their price on TRAIN. Where our model disagrees with the market, the market has been right, and S6 (raw model ≥ 5 pts above ask) confirms it in the tracker: TRAIN {f3(R['S6_model_gap']['tracker']['train']['removed_hit'])} vs {f3(R['S6_model_gap']['tracker']['train']['removed_ask'])}, TEST {f3(R['S6_model_gap']['tracker']['test']['removed_hit'])} vs {f3(R['S6_model_gap']['tracker']['test']['removed_ask'])}. **To win next time, the model's \"edge\" legs have to be fixed, not trusted.** Until a segment is certified, pick legs where model and market agree, and use the model to *veto* legs (minutes, TOI, totals). It shouldn't be used to chase legs it thinks are underpriced.\n")
    P.append("## Bust types ranked by frequency (primary cause, Kalshi)\n")
    P.append("| Cause | Distinct missed legs | Share | Ticket-kills | Median miss margin | Near misses (≤1 unit prop / ≤3 pts line) |\n|---|---|---|---|---|---|")
    for c, n in causes.most_common():
        P.append(f"| {c} | {n} | {100*n/len(dm):.0f}% | {causes_k[c]} | {stt.median(cmarg[c]) if cmarg[c] else '—'} | {cnear[c]} |")
    P.append("\nCause rules (applied in this order): stale price (placed > 24 h before tip) → injury/role change (DNP, or minutes < 60% of last-5 average without a blowout) → blowout (minutes < 80% of average with a final margin ≥ 15 NBA / ≥ 3 NHL goals, or a CBB/NFL favorite covering a NO spread) → low minutes/TOI (< 80% of average) → correlated pair (≥ 2 same-team, same-side legs, or ≥ 2 lines from one CBB/NFL game, missed in the same game) → YES-side NBA prop → model overconfidence in band (line at typical output, no calibrated edge, model ≥ 8 pts above ask, or last-10 form below price; CBB total-over misses default here) → other. Every leg also keeps all its tags in leg_misses.jsonl.\n")
    P.append("**Reading it:** \"correlated pair\" is the biggest bucket. Most misses came in clusters inside one game script: NYR beat SJS 10–3 and 7 distinct legs from that game missed; WSH@MIA had 13 distinct missed legs; CBB games where both a total rung and a spread missed. Because those legs were also reused across tickets, one bad game killed many tickets.\n")
    P.append("## Leg families ranked by ticket-kills\n")
    P.append("| Family | Distinct missed | Ticket-kills | Median miss | Missed by ≤1 unit / ≤3 pts | Distinct hit vs ask (all legs) | Ticket-leg hit |\n|---|---|---|---|---|---|---|")
    for k, f in sorted(fam.items(), key=lambda x: -x[1]['k']):
        sg = seg.get(k)
        P.append(f"| {k} | {f['d']} | {f['k']} | {stt.median(f['marg']) if f['marg'] else '—'} | {f['near']} | {(f'{sg['hit']:.3f} vs {sg['ask']:.3f} (n {sg['n']})') if sg else '—'} | {(f'{sg['ticket_leg_hit']:.3f}') if sg else '—'} |")
    P.append("\n## Hit rate vs implied price, by ask band (honest calibration)\n")
    P.append(f"Real ticket legs, distinct (n {ov['distinct_legs']}): hit {ov['distinct_hit']:.3f} vs mean ask {ov['distinct_ask']:.3f}. Counted per ticket-leg (reuse-weighted, n {ov['ticket_legs']}): {ov['ticket_leg_hit']:.3f}. Paper tracker pool (cal_p ≥ .70, n {ov['tracker_n']}): hit {ov['tracker_hit']:.3f} vs ask {ov['tracker_ask']:.3f}.\n")
    P.append("| Ask band | Real legs n | Hit | Mean ask | Mean cal_use | Mean model_p | Tracker n | Tracker hit | Tracker ask |\n|---|---|---|---|---|---|---|---|---|")
    tc = {r['band']: r for r in o['tcalrows']}
    for r in o['calrows']:
        t = tc.get(r['band'], {})
        P.append(f"| {r['band']} | {r['n']} | {r['hit']:.3f} | {r['ask']:.3f} | {f3(r['cal_use'])} | {f3(r['model_p'])} | {t.get('n','—')} | {f3(t.get('hit'))} | {f3(t.get('ask'))} |")
    P.append("\nRight now our legs hit at about their price. The only real-ticket bands above price are the cheap ones (< .70: n 143, about +5 pts), and in the larger tracker pool those same bands run 5–9 pts *below* price, so it isn't a stable edge. Overall the tracker pool runs about 1 pt below ask, and the .95+ band 2.6 pts below. That is the gap to close.\n")
    P.append("## What a 40–60-leg ticket needs per leg\n")
    P.append("| Legs | Per-leg hit for 10% to cash | 25% | 50% | At today's 0.815 per-leg rate |\n|---|---|---|---|---|")
    for n in need:
        P.append(f"| {n['n']} | {n['p10']:.3f} | {n['p25']:.3f} | {n['p50']:.3f} | {100*0.8154**n['n']:.4f}% |")
    P.append("\nBreak-even vs price is simpler: the ticket is +EV only when the legs' average hit rate beats their average ask (plus fee). For 40–60 legs to cash *often*, we need legs at ~0.95–0.98 that really hit at that rate. That means more legs in the .90+ bands that hit above price, which our .90–.95 band currently doesn't do. Today's 0.815 average with 40 legs cashes about 0.03% of the time.\n")
    P.append("## \"Super close\" check: tickets that lost by 1 or 2 legs\n")
    P.append(f"Of {nloss} losing tickets: **{len(near[1])} lost by exactly 1 leg**, **{len(near[2])} lost by exactly 2 legs**, {nloss-len(near[1])-len(near[2])} by 3 or more.\n")
    P.append("| Ticket | Slate | Legs | Missed leg(s) — ask — margin |\n|---|---|---|---|")
    for n in (1, 2):
        for tag, d, nl, legs in sorted(near[n], key=lambda x: (x[1], x[0])):
            P.append(f"| {tag} ({n}-leg loss) | {d} | {nl} | " + '; '.join(f"{A.describe_leg(r)} — {r.get('ask') if r.get('ask') is not None else 'ask n/a'} — {A.margin_text(r)}" for r in legs) + " |")
    P.append("\nNote: five of the 2-leg losses (SAa, MAa, MGa, MFa, JAa) share the same two legs, Bourque 2+ NO and Dunn 2+ NO, both priced .88 and both missed by exactly 1 point. That is the reuse problem in miniature: two legs, five tickets.\n")
    P.append("## Full ranked signal list (pre-registered; thresholds frozen on TRAIN = Dec 1–3)\n")
    P.append("Columns: removed distinct legs (m = missed, h = hit) with their hit rate vs ask; tickets saved = every remaining leg hit. Real-ticket TEST = Dec 4–7 (113 distinct legs, 27 missed, 9 tickets). Tracker = paper pool, TRAIN Dec 3–5 / TEST Dec 6–7.\n")
    P.append("| Signal | Rule | Thr | TRAIN removed | TEST removed | TEST tickets saved | Tracker |\n|---|---|---|---|---|---|---|")
    def rank_key(item):
        nm, rec = item
        t = (rec.get('tracker') or {}).get('test') or {}
        te = rec.get('test') or {}
        ex = []
        if t.get('removed'): ex.append((t['removed_ask'] - t['removed_hit']))
        if te.get('removed', 0) >= 10: ex.append((te['removed_ask'] - te['removed_hit']))
        return -(sum(ex) / len(ex)) if ex else 9
    for nm, rec in sorted(R.items(), key=rank_key):
        P.append(sig_line(nm, rec))
    P.append("\nRanking = average OOS (ask − hit) of the legs each rule removes, across the real-ticket TEST (when ≥ 10 legs) and the tracker TEST. Higher means the removed legs underperformed their price by more.\n")
    P.append("Verdicts: " + '; '.join(f"**{nm}** {verdict(rec)}" for nm, rec in sorted(R.items(), key=rank_key)) + ".\n")
    P.append("**Ticket-structure rules:**\n")
    for k in (2, 3):
        P.append(f"- S13 reuse cap {k}/slate: TRAIN drops {s13[k]['train']['dropped']} of {s13[k]['train']['tickets']} tickets ({s13[k]['train']['dropped_losers']} losers, {s13[k]['train']['dropped_winners']} winners); TEST drops {s13[k]['test']['dropped']} of {s13[k]['test']['tickets']} ({s13[k]['test']['dropped_losers']} losers). It saves stake and spreads risk; it creates no winners by itself.")
    P.append(f"- S12 one NHL points-NO per team per ticket: drops {s12['legs_dropped']} ticket-legs ({s12['missed_dropped']} missed); tickets saved TRAIN {s12['train']['saved']}, TEST {s12['test']['saved']}. **Fails:** no ticket saved.")
    for k in (1, 2, 3):
        a, b = s14[k]
        P.append(f"- S14 max {k} legs per game per ticket: TRAIN drops {a['legs_dropped']} legs ({a['missed_dropped']} missed / {a['hit_dropped']} hit; base miss share {a['missed']}/{a['legs']}), saves {a['saved']}/{a['losing']}; TEST drops {b['legs_dropped']} ({b['missed_dropped']}m/{b['hit_dropped']}h), saves {b['saved']}/{b['losing']}. **Fails:** the dropped legs miss at about the base rate.")
    P.append(f"- S15 one rung per quantity per ticket: drops {s15[0]['legs_dropped']} legs. The builder already enforces it, so it's moot.\n")
    P.append("## Dabble (Dec 4, Dec 7 A, Dec 7 B)\n")
    for sl in A.DABBLE_SLIPS:
        v = [d for d in dab if d['slip'] == sl]; w = sum(1 for d in v if d['result'] == 'win')
        pe = [float(d['p_est'] or d['model_p']) for d in v]
        P.append(f"- {sl}: {w} of {len(v)} hit (expected {sum(pe):.1f} from p_est, mean p_est {stt.mean(pe):.3f}).")
    P.append(f"\n{len(dab_l)} Dabble legs missed; {dab_near} of them by exactly 0.5 (one unit). Per-leg p_est sits around 0.60–0.65, so 16/16 needs about 0.63^16 ≈ 0.06%. Two small, unproven patterns: (D1) legs whose last-10 side rate was < 50% (Schaefer pts More 0.5 at 30%, Sharpe ast Less 4.5 at 40%); (D2) NBA threes More ≤ 1.5 (Simons, Mitchell, Nembhard and Green missed; the cumulative leg-type check shows threes More 0.5 at 2–5). n is far too small to test OOS yet. Logging them as candidates for Dabble Picks to track.\n")
    P.append("## Data gaps\n")
    P.append("- **58 vs 63:** the brief and Correlation Analyst say 58 settled tickets. The ledger has 63 combos with final-regrade rows: 62 lost, 1 won (T3a), Dec 1–7 slates, including the three Cb tickets that share one tag, Q5COT2EIU and J7A2Q2TVG. All 63 are used here. 265 older Nov tickets have settlement rows but no leg-level final regrade, so they're excluded.\n- J7A2Q2TVG and Q5COT2EIU have no per-leg ask, model_p or cal_use logged; J7's four non-missed leg tickers are reconstructed from LEDGER.md. CHI's price is only known as \"prior-day 0.55\" (Results & Grading).\n- NHL: no pregame TOI projection, PP-unit or goalie feed in the ledger. S10 uses last-5 actual TOI from the NHL game log as a proxy.\n- CBB: no injury/lineup feed (\"NCAAB: no injury feed in model\").\n- Real-ticket TEST is small (9 tickets, 113 distinct legs, 27 misses), and it has no NBA YES legs. The tracker supplies the larger paper test.\n- S8's real-ticket TEST is contaminated (the Dec 4 CBB-over finding was known before the prereg). The tracker test is the clean one.\n- Dabble: Jack Hughes Dec 7 TOI didn't resolve. Dabble prices are feed-inferred, with no exchange ask.\n")
    P.append(f"\nFiles: leg_misses.jsonl ({len(ms)} missed ticket-legs, {len(dm)} distinct), legs_all.jsonl (every ticket-leg with features), filters_oos.json, autopsies/backfill_2026-12-08.md, LESSONS.md. Rerun: `python3 research/loss_autopsy/autopsy.py`.\n")
    open(LA + 'MISS_PATTERNS.md', 'w').write('\n'.join(P) + '\n')

    # ---------------- backfill autopsy ----------------
    B = [f"# Backfill autopsy — all settled Kalshi combos + 3 Dabble slips (written {NOW})\n",
         f"{nt} tickets ({nloss} lost, {nt-nloss} won). {len(ms)} missed ticket-legs = {len(dm)} distinct missed legs. Each line: leg, ask / model_p / cal_use, result, margin, minutes vs last-5, cause, the pregame signals that fired (frozen TRAIN thresholds), and tickets killed.\n"]
    by_date = collections.defaultdict(list)
    for m in dm: by_date[m['date']].append(m)
    for d in sorted(by_date):
        B.append(f"\n## {d} — {len(by_date[d])} distinct missed legs\n")
        B.append("| Leg | Ticker | Ask | model_p | cal_use | Result & margin | Min vs L5 | Final | Cause | Signals fired | Tickets killed |\n|---|---|---|---|---|---|---|---|---|---|---|")
        for m in sorted(by_date[d], key=lambda m: (-len(m['tickets']), m['sport'], m['leg'])):
            mv = f"{m['minutes']:.0f} vs {m['l5_min']:.0f}" if m.get('minutes') is not None and m.get('l5_min') else '—'
            B.append(f"| {m['leg']} | {m['ticker']} | {m['ask'] if m['ask'] is not None else 'n/a'} | {f3(m['model_p'])} | {f3(m['cal_use'])} | {A.margin_text(_shim(m))} | {mv} | {m.get('final') or '—'} | {m['cause']} ({'; '.join(t for t in m['cause_tags'] if not t.startswith('yes_side'))[:160]}) | {', '.join(m['pregame_signals_fired']) or 'none'} | {len(m['tickets'])}: {','.join(m['tickets'])} |")
    B.append("\n## Per-ticket summary\n\n| Ticket | Slate | Legs | Missed | Missed legs |\n|---|---|---|---|---|")
    for (tag, combo), v in sorted(o['tickets'].items(), key=lambda kv: (kv[1][0]['slate_date'], kv[0][0])):
        mm = [A.describe_leg(r) for r in v if r['result'] == 'miss']
        B.append(f"| {tag} ({combo[-9:]}) | {v[0]['slate_date']} | {len(v)} | {len(mm)}{' (WON)' if v[0]['ticket_won'] else ''} | {'; '.join(mm)} |")
    B.append("\n## Dabble misses\n\n| Slip | Leg | p_est | Actual & margin | Min vs L5 | L10 side rate | Cause |\n|---|---|---|---|---|---|---|")
    for d in dab_l:
        mv = f"{d['minutes']:.0f} vs {d['l5_min']:.0f}" if d.get('minutes') and d.get('l5_min') else '—'
        B.append(f"| {d['slip']} | {d['player']} ({d['team']}) {d['market']} {d['side']} {d['line']} | {d.get('p_est')} | {d['actual']:g} (missed by {abs(d['margin']):g}) | {mv} | {d.get('l10_side_rate','—')} | {d['cause']} ({', '.join(d['cause_tags'])}) |")
    os.makedirs(LA + 'autopsies', exist_ok=True)
    open(LA + 'autopsies/backfill_2026-12-08.md', 'w').write('\n'.join(B) + '\n')
    nl = write_lessons(dm, dab)
    return dict(lessons_added=nl, near=near, saved_list=saved_list, cte=cte, cttest=cttest, ctt=ctt, s14=s14)

if __name__ == '__main__':
    o = A.run()
    print(render(o)['lessons_added'])
