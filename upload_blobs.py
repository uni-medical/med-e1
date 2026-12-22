"""Check the local med-e1 blobs and upload them to Hugging Face with --upload."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BLOBS = ROOT / 'blobs'
DATASET = 'med-e/med-e1'


def inventory():
    files = {}
    for path in sorted(BLOBS.iterdir()):
        if not re.fullmatch(r'[0-9a-f]{64}\.(sqlite|tar\.zst)', path.name):
            raise SystemExit(f'Unexpected file in blobs/: {path.name}')
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f'Expected a regular file: {path}')
        files[path.name] = path.stat().st_size

    required = set()
    for meta in ROOT.glob('plugins/*/source.json'):
        pack = json.loads(meta.read_text()).get('pack')
        if pack:
            name = pack['sha256'] + '.sqlite'
            if files.get(name) != pack['size']:
                raise SystemExit(f'{meta.parent.name}: missing or wrong size for {name}')
            required.add(name)
    if not required:
        raise SystemExit('No source packs found')
    print(f'{len(files)} blobs ({sum(files.values()):,} bytes), {len(required)} SQLite packs')
    for meta in ROOT.glob('plugins/*/plugin.json'):
        image = json.loads(meta.read_text()).get('service_image')
        if image:
            name = image['sha256'] + '.tar.zst'
            if files.get(name) != image['size']:
                raise SystemExit(f'{meta.parent.name}: missing or wrong size for {name}')
            print(f'{meta.parent.name} service image: {name}')
            required.add(name)
    for name in sorted(files.keys() - required):
        print(f'Also included (no plugin reference): {name}')
    for name in files:
        digest = hashlib.sha256()
        with (BLOBS / name).open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        if digest.hexdigest() != name.split('.')[0]:
            raise SystemExit(f'Wrong SHA-256 for {name}')
    print('All local hashes verified.')
    return files


def upload(api, files, allow_public):
    api.create_repo(DATASET, repo_type='dataset', private=True, exist_ok=True)
    if not api.dataset_info(DATASET).private and not allow_public:
        raise SystemExit('Dataset is public. Review redistribution permissions before using --allow-public.')
    api.upload_folder(repo_id=DATASET, repo_type='dataset', revision='main',
                      folder_path=BLOBS, path_in_repo='blobs', allow_patterns=list(files),
                      commit_message='Upload verified med-e1 blobs')
    info = api.dataset_info(DATASET, revision='main', files_metadata=True)
    remote = {f.rfilename: f for f in info.siblings}
    for name, size in files.items():
        f = remote.get('blobs/' + name)
        if not f or f.size != size or (f.lfs and f.lfs.sha256 != name.split('.')[0]):
            raise SystemExit(f'Remote verification failed for {name}')
    print(f'Checked {len(files)} remote files at {DATASET}@{info.sha}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upload', action='store_true', help='upload after checking all files')
    parser.add_argument('--allow-public', action='store_true', help='allow uploads to an existing public dataset')
    args = parser.parse_args()
    if not BLOBS.is_dir():
        parser.error('This checkout needs a populated blobs/ directory.')
    if args.upload:
        try:
            from huggingface_hub import HfApi, get_token
        except ImportError:
            parser.error('Install huggingface_hub to upload blobs.')
        if not get_token():
            parser.error('Run hf auth login or set HF_TOKEN with write access.')
    files = inventory()
    if args.upload:
        upload(HfApi(token=True), files, args.allow_public)


if __name__ == '__main__':
    main()
