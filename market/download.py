"""Download the SQLite packs for a full checkout and verify their contents."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    from huggingface_hub import snapshot_download

    packs = {}
    for meta in sorted(ROOT.glob('plugins/*/source.json')):
        pack = json.loads(meta.read_text()).get('pack')
        if pack:
            packs['blobs/' + pack['sha256'] + '.sqlite'] = pack
    if not packs:
        raise SystemExit('No SQLite packs found in plugins/')
    snapshot_download('med-e/med-e1', repo_type='dataset', local_dir=ROOT, allow_patterns=list(packs))
    for name, pack in packs.items():
        path = ROOT / name
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        if path.stat().st_size != pack['size'] or digest.hexdigest() != pack['sha256']:
            raise SystemExit(f'Verification failed for {name}')
    print(f'Checked {len(packs)} SQLite packs in {ROOT / "blobs"}')


if __name__ == '__main__':
    main()
