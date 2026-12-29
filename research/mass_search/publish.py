#!/usr/bin/env python3
"""Fold every pass into the single registry, log honest test counts, write LEADERBOARD.md, and emit MS-R<n> SURVIVOR files.
Never bets; never edits promotion rules."""
import json, glob
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pandas as pd

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; PT = timezone(timedelta(hours=-8))
EDGE = ROOT / 'research/edge_lab'; NEXT = ROOT / 'research/codex_buckwild_2026-11-17/NEXT_FOCUS.md'
STATE = HERE / 'state.json'; TC = HERE / 'TEST_COUNTS.csv'; REG = HERE / 'registry.parquet'

def main():
    st = json.loads(STATE.read_text()) if STATE.exists() else dict(next_r=1, survivors={}, logged_passes=[])
    passes = sorted(p for p in (HERE / 'passes').iterdir() if (p / 'summary.json').exists())
    tc = pd.read_csv(TC) if TC.exists() else pd.DataFrame()
    reg = pd.read_parquet(REG) if REG.exists() else pd.DataFrame()
    new_surv = []
    for p in passes:
        if p.name in st['logged_passes']: continue
        S = json.loads((p / 'summary.json').read_text()); R = pd.read_csv(p / 'stage2.csv')
        row = dict(pass_id=S['pass_id'], ts_pt=S['ts_pt'], prereg_version=S['prereg_version'], fingerprint=S['fingerprint'],
                   k_rows=S['k_rows'], g_rows=S['g_rows'], k_enumerated=S['enumerated_cells']['K'], g_enumerated=S['enumerated_cells']['G'],
                   k_tested=int(S['tested'].get('K', 0)), g_tested=int(S['tested'].get('G', 0)), m_total=S['m_total'], bh_pass=S['bh_pass'],
                   by_pass=S['by_pass'], null_bh_runs=json.dumps(S['null_bh']), leads=S['leads'], survivors=S['survivors'], runtime_s=S['runtime_s'])
        tc = pd.concat([tc, pd.DataFrame([row])], ignore_index=True)
        reg = pd.concat([reg, R], ignore_index=True)
        for r in R[R.status == 'SURVIVOR'].itertuples():
            key = f"{r.family}|{r.cell}"
            if key not in st['survivors']:
                rid = f"MS-R{st['next_r']}"; st['next_r'] += 1; st['survivors'][key] = dict(rid=rid, first_pass=S['pass_id'], frozen_at=S['ts_pt'])
                new_surv.append((rid, r, S))
            else: st['survivors'][key].setdefault('reconfirmed', []).append(S['pass_id'])
        st['logged_passes'].append(p.name)
    tc['cum_m'] = tc.m_total.cumsum()
    tc.to_csv(TC, index=False); reg.to_parquet(REG, index=False); reg.to_csv(HERE / 'registry.csv', index=False)
    for rid, r, S in new_surv:
        txt = f"""# {rid} mass-search SURVIVOR — {r.family}: {r.cell}

Frozen {S['ts_pt']} (pass {S['pass_id']}, PREREG v{S['prereg_version']}, inputs {S['fingerprint']}). **Paper only. Not promoted.**
Only days settled AFTER this timestamp count toward the existing OOS promotion rule (>=200 settled legs / >=100 games, hit-rate CI above break-even).

| split | N | games | ROI net fee @ask |
|---|---:|---:|---:|
| discovery | {r.disc_n} | {r.disc_games} | {r.disc_roi:+.2%} (p={r.disc_p:.2g}, BH q={r.bh_q:.3f}) |
| validation | {r.val_n} | {r.val_games} | {r.val_roi:+.2%} |
| holdout | {r.hold_n} | {r.hold_games} | {r.hold_roi:+.2%} |
| val+holdout | {r.oos_n} | {r.oos_games} | {r.oos_roi:+.2%}, cluster-bootstrap 95% CI [{r.boot_lo:+.2%}, {r.boot_hi:+.2%}]; +1c slippage {r.oos_roi_slip1:+.2%} |

Tests in this pass: {S['m_total']} (cumulative across all passes: {int(tc.cum_m.iloc[-1])}). Null block-permutation BH passes: {S['null_bh']}.
Rule (machine form): family={r.family} sub={r.sub} key={r.key} in research/mass_search/search.py.
Simulations: research/mass_search/passes/{S['pass_id']}/summary.json -> sims.
Next: forward-track every qualifying leg from {S['ts_pt'][:10]} onward; no real money until the promotion rule passes.
"""
        (HERE / 'survivors' / f'{rid}_SURVIVOR.md').write_text(txt); (EDGE / f'{rid}_SURVIVOR.md').write_text(txt)
        with open(NEXT, 'a') as f:
            f.write(f"\n- ({datetime.now(PT):%b %d %I:%M %p} PT, mass_search) NEW {rid} SURVIVOR: {r.family} {r.cell} — forward-track only; see research/mass_search/survivors/{rid}_SURVIVOR.md\n")
    STATE.write_text(json.dumps(st, indent=1) + '\n')
    leaderboard(tc, reg, st)

def fmt(x, pct=True):
    try: return f"{x:+.1%}" if pct else f"{x}"
    except Exception: return '–'

def leaderboard(tc, reg, st):
    last = tc.iloc[-1]; S = json.loads((HERE / 'passes' / last.pass_id / 'summary.json').read_text())
    R = reg[reg.pass_id == last.pass_id]
    L = [f"# Mass edge search — LEADERBOARD", "",
         f"Updated {datetime.now(PT):%b %d %Y %I:%M %p} PT · latest pass {last.pass_id} · PREREG v{last.prereg_version} · paper only, never bets.", "",
         f"**Latest pass:** {last.k_rows:,} Kalshi legs ({S['k_games']} games) + {last.g_rows:,} NFL book-line sides ({S['g_games']:,} games). "
         f"Cells enumerated {last.k_enumerated + last.g_enumerated:,}; tested (min-N) **{last.m_total:,}**; BH q≤0.10 passes **{last.bh_pass}** "
         f"(BY {last.by_pass}); null-permutation BH passes {last.null_bh_runs}; LEADs {last.leads}; **SURVIVORs {last.survivors}**.",
         f"**Cumulative tests across {len(tc)} passes: {int(last.cum_m):,}** (never reset; re-runs on unchanged data count again, so this overstates distinct hypotheses). Total survivors ever: {len(st['survivors'])}.", "",
         "Coverage caveat: Kalshi NFL legs exist only from Nov 15, so this pass's K discovery set has no NFL; NFL K cells become testable as days roll forward. G (NFL book closing lines 2006–2026) is sportsbook context, not Kalshi-executable.", "",
         f"Splits — K days: discovery {', '.join(S['splits']['K']['disc'])}; validation {', '.join(S['splits']['K']['val'])}; sealed holdout {', '.join(S['splits']['K']['hold'])}. G seasons: {S['splits']['G']}.", ""]
    L += ["## Survivors (all passes)", ""]
    if st['survivors']:
        for k, v in st['survivors'].items(): L.append(f"- {v['rid']} {k} (frozen {v['frozen_at']}; reconfirmed {len(v.get('reconfirmed', []))}x)")
    else: L.append("None. Nothing has passed BH + validation + holdout + bootstrap.")
    L += ["", "## Latest pass: closest calls (top 15 by discovery p; NOT edges unless status says SURVIVOR)", "",
          "| fam | cell | disc N/games | disc ROI | p | BH q | val N / ROI | holdout N / ROI | val+hold ROI [95% CI] | status |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in R.sort_values('disc_p').head(15).itertuples():
        L.append(f"| {r.family} | {r.cell} | {r.disc_n}/{r.disc_games} | {fmt(r.disc_roi)} | {r.disc_p:.4f} | {r.bh_q:.2f} | {r.val_n} / {fmt(r.val_roi)} | {r.hold_n} / {fmt(r.hold_roi)} | {fmt(r.oos_roi)} [{fmt(r.boot_lo)}, {fmt(r.boot_hi)}] | {r.status} |")
    L += ["", "## Baseline simulations (descriptive, val+holdout days; leg P&L net of fee at frozen ask; parlays use actual joint outcomes, haircut U[0.91,0.96])", ""]
    for nm, b in S.get('baseline_sims', {}).items():
        L.append(f"- **{nm}**: {b['legs']:,} legs, hit {b['hit']:.1%} vs avg ask {b['avg_ask']:.1%} (model {b['avg_model']:.1%}); single-leg ROI {fmt(b['single_roi'])} [{fmt(b['single_boot'][0])}, {fmt(b['single_boot'][1])}]")
        for k, v in b['parlays'].items(): L.append(f"  - {k}: {v['draws']} draws, hit {v['hit']:.1%}, ROI {fmt(v['roi'])} [{fmt(v['ci'][0])}, {fmt(v['ci'][1])}]")
    L += ["", "## Test-count log (every pass)", "", "| pass | tested | cum | BH | null BH | leads | survivors |", "|---|---|---|---|---|---|---|"]
    for r in tc.tail(20).itertuples(): L.append(f"| {r.pass_id} | {r.m_total:,} | {int(r.cum_m):,} | {r.bh_pass} | {r.null_bh_runs} | {r.leads} | {r.survivors} |")
    L += ["", "Files: PREREG.md · search.py · registry.parquet/csv · TEST_COUNTS.csv · passes/<id>/ · survivors/ · daemon.sh (logs/daemon.log).", ""]
    (HERE / 'LEADERBOARD.md').write_text('\n'.join(L))

if __name__ == '__main__': main()
