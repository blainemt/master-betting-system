"""Credit-floor guard for ANY Firecrawl use outside fc_common (CLI one-offs, MCP calls, research/historical_trends,
research/literature). Blaine Nov 24 2026: keep 15,000 credits reserved for his work.
  python3 fc_guard.py [est_credits]   -> exit 0 and prints headroom if live remaining - est > CREDIT_FLOOR, else exit 3.
  python3 fc_guard.py --pause-monitors / --resume-monitors   (monitors bill on their own schedule, so they are paused near the floor)
Python: `import sys; sys.path.insert(0, '<this dir>'); import fc_common as f; f.floor_ok(est)` or call f.search/f.scrape (already guarded)."""
import sys, re, os, subprocess, fc_common as f
MON_BUFFER = 1500  # pause monitors when headroom above the floor falls below this (they can't be gated per call)
def monitor_ids():
    return re.findall(r'^\| (01[0-9a-f-]{34}) \|', open(os.path.join(f.HERE, 'MONITORS.md')).read(), re.M)
def set_monitors(state):
    out = []
    for m in monitor_ids():
        r = subprocess.run(['firecrawl', 'monitor', 'update', m, '--state', state], capture_output=True, text=True, timeout=120)
        out.append((m, r.returncode))
    return out
if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--pause-monitors': print(set_monitors('paused')); sys.exit(0)
    if a and a[0] == '--resume-monitors': print(set_monitors('active')); sys.exit(0)
    est = float(a[0]) if a else 0
    rem = f.live_remaining(max_age_s=0)
    cycle = f.spent_cycle()
    if cycle + est > f.CYCLE_CREDIT_CAP or cycle >= f.CYCLE_CREDIT_CAP:
        print(f'BLOCKED: Firecrawl cycle used={cycle:.0f} est={est} cap={f.CYCLE_CREDIT_CAP:.0f} since {f.cycle_start()}'); sys.exit(3)
    if rem is None or rem - est <= f.credit_floor():
        print(f'BLOCKED: live remaining={rem} est={est} floor={f.credit_floor():.0f}'); sys.exit(3)
    print(f'OK headroom={rem - f.credit_floor() - est:.0f} (remaining {rem:.0f}, floor {f.credit_floor():.0f})')
