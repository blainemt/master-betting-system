from pathlib import Path
import json
J=Path('/workspace/master-betting/research/agent37_fleet/jobs')
p=J/'afl15_kalshi.py';s=p.read_text()
a="D.history_date.astype(str).to_numpy()"
assert a in s
s=s.replace(a,"D.history_date.fillna('9999-12-31').astype(str).to_numpy(dtype=str)")
s=s.replace("D.history_date.fillna('9999-12-31').astype(str).to_numpy(dtype=str)<D.game_date.to_numpy()",
            "D.history_date.fillna('9999-12-31').astype(str).to_numpy(dtype=str)<D.game_date.astype(str).to_numpy(dtype=str)")
p.write_text(s)
w=''.join((J/n).read_text() for n in ['afl15_common.py','afl15_sports.py','afl15_kalshi.py','afl15_tickets.py','afl15_main.py'])
(J/'afl15_worker.py').write_text(w)
(J/'afl15_versions/afl15_worker_v4.py').write_text(w)
m=json.load(open(J/'afl15_manifest.json'))
(J/'afl15_retry3_manifest.json').write_text(json.dumps({'jobs':[m['jobs'][i] for i in range(20,36) if i not in [30,32]]},indent=2))
