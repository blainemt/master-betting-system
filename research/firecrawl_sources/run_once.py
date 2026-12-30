"""One pass of the recurring Firecrawl collection runner (called every ~10 min by run_loop.sh, or by any routine).
Cadence per job is kept in runner_state.json; everything respects DAILY_BUDGET (credit log in fc_credits.db)
and CREDIT_FLOOR: each pass checks the LIVE account balance and skips all jobs when remaining <= CREDIT_FLOOR (Blaine Nov 24: 15k reserved for him).
Sports only run when ESPN shows games for them today/tomorrow (MLB auto-activates when its season returns)."""
import json, os, subprocess, sys, time, datetime as dt
import fc_common as f
H = f.HERE; ST = os.path.join(H, 'runner_state.json'); PY = sys.executable
def pt_now(): return dt.datetime.now(f.UTC) - dt.timedelta(hours=8)
# (job, every_minutes, PT hour window [start,end), command)
def jobs():
    J = [('schedule', 360, (0, 24), ['schedule_rosters.py']), ('rosters', 1440, (3, 5), ['schedule_rosters.py', '--sports', 'nba,nhl,nfl', '--rosters']),
         ('monitor_pull', 30, (0, 24), ['monitor_pull.py']), ('map', 30, (0, 24), ['mapper.py']), ('credit_report', 60, (0, 24), ['credit_report.py']),
         ('an_consensus', 30, (7, 21), ['collect_consensus.py', '--sports', 'nba,nfl,nhl,cfb,cbb,mlb']),
         ('covers', 120, (8, 19), ['collect_consensus.py', '--sports', 'nba,nfl,nhl,cbb', '--covers'])]
    cad = {'nba': (60, 120, 120), 'nfl': (180, 240, 240), 'nhl': (120, 240, 240), 'cbb': (240, 360, 360), 'cfb': (240, 360, 360), 'mlb': (120, 240, 240)}
    for sp, (news, vid, soc) in cad.items():
        J += [(f'news_{sp}', news, (6, 19), ['collect_news.py', '--sport', sp, '--max-articles', '25' if sp == 'nba' else '15'] + (['--team-pages'] if sp in ('nba', 'nfl', 'nhl') else [])),
              (f'video_{sp}', vid, (6, 18), ['collect_video.py', '--sport', sp, '--max-videos', '12' if sp == 'nba' else '6']),
              (f'social_{sp}', soc, (7, 19), ['collect_social.py', '--sport', sp])]
    # weekly literature refresh (Blaine Nov 24: read betting/math/backtesting research); Sundays 2-4 AM PT, ~40 credits, guarded by budget + CREDIT_FLOOR
    if pt_now().weekday() == 6:
        J.append(('literature_refresh', 6 * 1440, (2, 4), ['../literature/refresh.py']))
    # night backfill (newest first), NBA first then the others
    for sp, start in (('nba', '2026-10-21'), ('nhl', '2026-10-07'), ('nfl', '2026-09-10'), ('cbb', '2026-11-03'), ('cfb', '2026-08-29')):
        J.append((f'backfill_{sp}', 60, (20, 24), ['backfill.py', '--sport', sp, '--start', start, '--end', (pt_now().date() - dt.timedelta(days=1)).isoformat()]))
        J.append((f'backfill_{sp}_am', 60, (0, 6), ['backfill.py', '--sport', sp, '--start', start, '--end', (pt_now().date() - dt.timedelta(days=1)).isoformat()]))
    return J
def has_games(sp):
    c = f.db(); d0 = pt_now().date().isoformat(); d1 = (pt_now().date() + dt.timedelta(days=1)).isoformat()
    return c.execute('select count(*) from schedule where sport=? and game_date_pt between ? and ?', (sp, d0, d1)).fetchone()[0] > 0
def main():
    st = json.load(open(ST)) if os.path.exists(ST) else {}
    now = time.time(); h = pt_now().hour
    rem = f.live_remaining(max_age_s=0)  # fresh live check every pass
    try:  # monitors bill on Firecrawl's own schedule: pause them before the floor, resume after the period resets
        import fc_guard
        near = rem is None or rem - f.credit_floor() < fc_guard.MON_BUFFER or f.CYCLE_CREDIT_CAP - f.spent_cycle() < fc_guard.MON_BUFFER
        if near and not st.get('monitors_paused'):
            fc_guard.set_monitors('paused'); st['monitors_paused'] = 1; json.dump(st, open(ST, 'w'))
            with open(os.path.join(H, 'logs', 'runner.log'), 'a') as fh: fh.write(f"{pt_now():%Y-%m-%d %H:%M} PT PAUSED monitors: remaining={rem} near floor\n")
        elif rem is not None and rem - f.credit_floor() > 3 * fc_guard.MON_BUFFER and f.CYCLE_CREDIT_CAP - f.spent_cycle() >= fc_guard.MON_BUFFER and st.get('monitors_paused'):
            fc_guard.set_monitors('active'); st['monitors_paused'] = 0; json.dump(st, open(ST, 'w'))
    except Exception: pass
    if f.spent_cycle() >= f.CYCLE_CREDIT_CAP:
        with open(os.path.join(H, 'logs', 'runner.log'), 'a') as fh:
            print(f'{pt_now():%Y-%m-%d %H:%M} PT SKIP ALL: Firecrawl cycle cap reached', file=fh)
        return
    if rem is None or rem <= f.credit_floor():
        with open(os.path.join(H, 'logs', 'runner.log'), 'a') as fh:
            fh.write(f"{pt_now():%Y-%m-%d %H:%M} PT SKIP ALL: live remaining={rem} <= CREDIT_FLOOR {f.credit_floor():.0f} (or balance unavailable)\n")
        return
    for name, every, (a, b), cmd in jobs():
        if not (a <= h < b): continue
        if now - st.get(name, 0) < every * 60: continue
        sp = name.split('_')[1] if name.split('_')[0] in ('news', 'video', 'social') else None
        if sp and not has_games(sp): continue
        if name.startswith('backfill') and f.spent_today() > f.budget() * 0.85: continue
        if f.spent_today() > f.budget() and name not in ('schedule', 'monitor_pull', 'map', 'credit_report', 'an_consensus', 'rosters'): continue
        t0 = time.time()
        try:
            r = subprocess.run([PY] + [os.path.join(H, cmd[0])] + cmd[1:], cwd=H, capture_output=True, text=True, timeout=3 * 3600)
            out = (r.stdout + r.stderr).strip().splitlines()[-3:]
        except subprocess.TimeoutExpired: out = ['timeout']
        st[name] = now; json.dump(st, open(ST, 'w'))
        with open(os.path.join(H, 'logs', 'runner.log'), 'a') as fh:
            fh.write(f"{pt_now():%Y-%m-%d %H:%M} PT {name} {time.time()-t0:.0f}s spent_today={f.spent_today():.0f} :: {' | '.join(out)[:400]}\n")
if __name__ == '__main__': main()
