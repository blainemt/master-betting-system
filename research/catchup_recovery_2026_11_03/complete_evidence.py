"""Materialize existing exact final evidence at audit references, append only."""
import gzip
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent


def main():
    rows=json.loads((HERE/'grading_v2/dabble_legs.json').read_text())
    for venue in ['dabble','kalshi']:
        raw=HERE/f'grading_v1/normal_line_{venue}_rows.json'
        compressed=raw.with_suffix('.json.gz')
        if raw.exists() and not compressed.exists():compressed.write_bytes(gzip.compress(raw.read_bytes(),mtime=0))
        rows+=json.loads(gzip.decompress(compressed.read_bytes()))
    sources=[]
    for target in sorted({ROOT/r['box_source'] for r in rows if r.get('box_source')}):
        if target.exists():continue
        prior=ROOT/'research/dabble_tracking/evidence'/target.name
        if not prior.exists():raise RuntimeError(f'Missing exact source: {target}')
        body=prior.read_bytes();obj=json.loads(body)
        if obj.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed') is not True:
            raise RuntimeError('Evidence is not final')
        with target.open('xb') as f:f.write(body)
        sources.append(dict(path=str(target.relative_to(ROOT)),source=str(prior.relative_to(ROOT)),sha256=hashlib.sha256(body).hexdigest()))
    with (HERE/'materialized_evidence.json').open('x') as f:json.dump(sources,f,indent=2);f.write('\n')
    print('Reconciled exact final evidence paths',len(sources))


if __name__=='__main__':main()
