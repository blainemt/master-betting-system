"""Write CREDIT_LOG.md: daily Firecrawl credits by collector (PT days) + live account balance from the CLI."""
import subprocess, os, fc_common as f
c = f.cdb(); rows = c.execute("select day_pt, collector, count(*), sum(coalesce(actual_credits, est_credits)), sum(ok=0) from credit_log group by 1,2 order by 1 desc, 4 desc").fetchall()
days = c.execute("select day_pt, sum(coalesce(actual_credits, est_credits)), count(*) from credit_log group by 1 order by 1 desc").fetchall()
try: bal = subprocess.run(['firecrawl', 'credit-usage'], capture_output=True, text=True, timeout=60).stdout.strip()
except Exception: bal = 'n/a'
L = ['# Firecrawl credit log (auto-written by credit_report.py; PT days)', f'Daily budget for collectors: {f.budget():.0f} credits (edit DAILY_BUDGET). Monitors bill separately and are pulled in as monitor:* rows.', '', '## Account (live)', '```', bal, '```', '', '## By day', '| day (PT) | credits | calls |', '|---|---|---|']
L += [f'| {d} | {s:.0f} | {n} |' for d, s, n in days]
L += ['', '## By day and collector', '| day | collector | calls | credits | failed |', '|---|---|---|---|---|'] + [f'| {d} | {k} | {n} | {s:.0f} | {e} |' for d, k, n, s, e in rows]
open(os.path.join(f.HERE, 'CREDIT_LOG.md'), 'w').write('\n'.join(L) + '\n')
