from pathlib import Path
J=Path('/workspace/master-betting/research/agent37_fleet/jobs')
p=J/'afl15_common.py';s=p.read_text()
a="cols=keys+['line','fair','t','u','book1','n_books']"
assert a in s
s=s.replace(a,"cols=list(dict.fromkeys(keys+['line','fair','t','u','book1','n_books']))")
p.write_text(s)
p=J/'afl15_tickets.py';s=p.read_text()
a="sp=['NBA','NFL','NHL','NCAAF','NCAAB'][s]"
assert a in s
p.write_text(s.replace(a,"sp=['NBA','NFL','NHL','NCAAF','NCAAB'][s-20]"))
w=''.join((J/n).read_text() for n in ['afl15_common.py','afl15_sports.py','afl15_kalshi.py','afl15_tickets.py','afl15_main.py'])
(J/'afl15_worker.py').write_text(w)
(J/'afl15_versions/afl15_worker_v3.py').write_text(w)
import json
m=json.load(open(J/'afl15_manifest.json'))
(J/'afl15_retry2_manifest.json').write_text(json.dumps({'jobs':m['jobs'][20:]},indent=2))
