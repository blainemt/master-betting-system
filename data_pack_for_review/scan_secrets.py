#!/usr/bin/env python3
"""Scan this folder for credentials, UUID-style order/account ids, emails and balance/bank fields."""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
PATS = {
    'private_key': r'-----BEGIN [A-Z ]*PRIVATE KEY', 'github_token': r'gh[pousr]_[A-Za-z0-9]{30,}|github_pat_',
    'api_key': r'(sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[bap]-|AIza[0-9A-Za-z_-]{30,})',
    'assigned_secret': r'(?i)(api[_-]?key|secret|password|bearer|token)["\']?\s*[:=]\s*["\']?[A-Za-z0-9_\-/+]{16,}',
    'uuid_id': r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b',
    'email': r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.(com|net|org|io)\b',
    'account_field': r'(?i)balance_(after|before)|cash_(after|before)|routing_number|\biban\b|order_id|user_id|account_id',
    'jwt': r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.',
}
hits = 0
for fn in sorted(os.listdir(H)):
    if not fn.endswith(('.csv', '.json', '.md')): continue
    with open(os.path.join(H, fn), errors='replace') as f:
        for i, l in enumerate(f, 1):
            for k, p in PATS.items():
                if re.search(p, l):
                    hits += 1
                    if hits < 20: print(fn, i, k)
print('findings:', hits); sys.exit(1 if hits else 0)
