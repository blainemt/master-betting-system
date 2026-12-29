import json,shutil,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs';I=J/'afl20_inputs'
I.mkdir(exist_ok=True)
for p in (F/'outputs/afl20_staging/000/output').iterdir():
 if p.is_file():shutil.copy2(p,I/p.name)
