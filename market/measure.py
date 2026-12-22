"""Measure local medref initialization, independently of the browser and the model.

Run from the checkout root with all packs present:
    python3 market/measure.py PATH_TO_BUILT_SITE/site.json > market/resources.json
"""
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def measure(names):
    sys.path.insert(0, str(ROOT / 'plugins/medref/server'))
    import merge
    import server
    fragments, packs = [], []
    size = 0
    for name in names:
        directory = ROOT / 'plugins' / name
        size += sum(f.stat().st_size for f in directory.rglob('*') if f.is_file()
                    and not f.is_symlink() and '__pycache__' not in f.parts and 'node_modules' not in f.parts)
        files = []
        if (directory / 'source.json').exists():
            src = json.loads((directory / 'source.json').read_text())
            if src.get('code'):
                files.append(directory / src['code'])
            pack = src.get('pack')
            if pack:
                file = directory / pack['file']
                if file.stat().st_size != pack['size']:
                    raise ValueError(name)
                size += pack['size']
                if pack.get('env'):
                    os.environ[pack['env']] = str(file.resolve())
                else:
                    packs.append(file)
        elif name not in ('medref', 'uptodate'):
            files = sorted((directory / 'server').glob('*.py'))
        fragments.extend(dict(plugin=name, path=str(file)) for file in files)
    with tempfile.TemporaryDirectory() as work:
        index = Path(work) / 'index.sqlite'
        merge.merge(index, packs)
        os.environ['MEDREF_DB'] = str(index)
        service = server.assemble({'fragments': fragments})
        assert 'dispatch' in service
        ru = resource.getrusage(resource.RUSAGE_SELF)
        return [round((ru.ru_utime + ru.ru_stime) * 1000, 1),
                round(ru.ru_maxrss / 1024, 2), size + index.stat().st_size]


def snapshot(site):
    cache = {(): [0, 0, 0]}
    def sample(names):
        ids = tuple(sorted(names))
        if ids not in cache:
            runs = [json.loads(subprocess.check_output(
                [sys.executable, '-B', __file__, '--sample', *ids])) for _ in range(3)]
            cache[ids] = list(map(statistics.median, zip(*runs)))
        return cache[ids]

    data = {}
    for plugin in site['plugins']:
        name = plugin['id']
        # The local benchmark excludes model execution, skill orchestration and the external MCP.
        if name == 'uptodate':
            continue
        ids = set(plugin['install']['plugins']) - {'uptodate'}
        if plugin['install']['choose']:
            ids.add('medlineplus')
        baseline = sample(ids - {name})
        total = sample(ids)
        data[name] = dict(total=total, base=baseline)
        print(name, total, file=sys.stderr, flush=True)
    return dict(python=platform.python_version(), system=platform.system(), machine=platform.machine(),
                processor=next((x.split(':', 1)[-1].strip() for x in Path('/proc/cpuinfo').read_text().splitlines()
                                if x.startswith('model name')), platform.processor()), samples=data)


if __name__ == '__main__':
    if sys.argv[1] == '--sample':
        print(json.dumps(measure(sys.argv[2:])))
    else:
        print(json.dumps(snapshot(json.loads(Path(sys.argv[1]).read_text())), indent=1))
