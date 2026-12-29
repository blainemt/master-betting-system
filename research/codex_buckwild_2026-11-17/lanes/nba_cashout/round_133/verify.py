#!/usr/bin/env python3
"""Independent fixed-vector and output reconciliation, no network."""
import hashlib
import json
import subprocess
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

p=Path(__file__).resolve().parent
results=json.loads((p/'results.json').read_text())
# RFC 8032 section 7.1 test vector 1, empty message.
pub=bytes.fromhex('d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a')
sig=bytes.fromhex('e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155'
                  '5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b')
Ed25519PublicKey.from_public_bytes(pub).verify(sig,b'')
committed=subprocess.check_output(['git','show','38d8c5356:'+str((p/'PREREG.md').relative_to(Path.cwd()))])
checks={'rfc8032_vector':True,'prereg_equals_committed':committed==(p/'PREREG.md').read_bytes(),
        '21_cases_unique_and_pass':len(results['cases'])==21 and len({x['case'] for x in results['cases']})==21 and all(x['pass'] for x in results['cases']),
        'four_old_attacks':len(results['old_attacks'])==4,
        'result_sha256':hashlib.sha256((p/'results.json').read_bytes()).hexdigest()}
(p/'verification.json').write_text(json.dumps(checks,indent=2)+'\n')
print(json.dumps(checks))
if not all(v for k,v in checks.items() if k!='result_sha256'): raise SystemExit(1)
