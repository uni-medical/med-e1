#!/usr/bin/env python3
"""Run the medref service without dsh, from a med-e1 checkout.

    python3 standalone.py <checkout> [--data <dir>] [--port 8000]

It does what the medref plugin does in dsh: every source plugin's pack that is present (`plugins/<id>/<id>.sqlite`, a
link into the checkout's blobs/) goes into the full-text index, or, for a lookup database, into its environment
variable; every source's and tool's Python part goes into the plan; the index is merged once into <data>/index/
and the service starts on the port.  Fetch the packs into <checkout>/blobs/ first (the med-e1 dataset keeps them
under blobs/<sha256>.sqlite).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import merge  # noqa: E402
import server  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(prog='standalone.py')
    ap.add_argument('checkout', type=Path)
    ap.add_argument('--data', type=Path, default=Path.home() / '.dsh' / 'med-e1')
    ap.add_argument('--port', type=int, default=8000)
    ap.add_argument('--request', nargs=2, metavar=('ROUTE', 'JSON'),
                    help='run one tool route directly, print JSON and exit without starting an HTTP server')
    a = ap.parse_args()
    root = a.checkout.resolve()
    packs, hashes, env, fragments, missing = [], [], {}, [], []
    for meta in sorted(root.glob('plugins/*/source.json')):
        src = json.loads(meta.read_text())
        d = meta.parent
        if src.get('code'):
            fragments.append({'plugin': src['id'], 'path': str(d / src['code'])})
        pack = src.get('pack')
        if not pack:
            continue
        f = d / pack['file']
        if not f.exists() or f.stat().st_size != pack['size']:
            missing.append(src['id'])
            continue
        if pack.get('env'):
            env[pack['env']] = str(f.resolve())
        else:
            packs.append(f.resolve())
            hashes.append(pack['sha256'])
    for meta in sorted(root.glob('plugins/*/plugin.json')):
        p = json.loads(meta.read_text())
        if p.get('kind') == 'tool':
            for f in sorted((meta.parent / 'server').glob('*.py')):
                fragments.append({'plugin': p['id'], 'path': str(f)})
    if missing:
        print(f'packs not present (left out): {", ".join(missing)}', file=sys.stderr)
    index_dir = a.data / 'index'
    index_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256('\n'.join(sorted(hashes)).encode()).hexdigest()[:24]
    index = index_dir / f'{key}.sqlite'
    if not index.exists():
        print(f'merging {len(packs)} pack(s) into {index}', file=sys.stderr)
        merge.merge(index, packs)
    os.environ.update({'MEDREF_DB': str(index), 'MEDREF_PORT': str(a.port), **env})
    service = server.assemble({'fragments': fragments})
    if a.request:
        route, raw = a.request
        try:
            body = json.loads(raw)
            if not isinstance(body, dict):
                ap.error('expected a JSON object')
            print(json.dumps(service['dispatch'](route, body), ensure_ascii=False, indent=2))
        except (ValueError, KeyError, TypeError) as error:
            ap.error(str(error))
        return
    service['main']()


if __name__ == '__main__':
    main()
