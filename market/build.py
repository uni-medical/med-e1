#!/usr/bin/env python3
"""Write the med-e1 site for one commit of this repository: the dsh plugin market index and the web page.

    python3 market/build.py <commit> <out dir> [--repo https://github.com/<owner>/med-e1] [--results <results.json>]

Everything is read from the commit (git show), not from the working tree, so the site is a function of the commit:

    index.json   the dsh plugin market index (format 1): every plugin of catalog.json with its category and one
                 version, installed from git at <commit> with its directory (plugins/<plugin>) as `path`
    index.html   the web page (market/index.html): the market and a page for each plugin, rendered in the browser from
                 site.json and the plugins' own files
    site.json    what the page shows: each plugin's manifest, its tools' definitions, its skills' and formulas'
                 files, source metadata and the README citations; with --results, the evaluation against the bare harness
    plugins/     the files the page reads: each plugin's README.md, its skills, the calculator's formula pages
    README.md, .nojekyll

Publish <out dir> as the gh-pages branch. Use the published URL of index.json as the index source in dsh.
"""
import argparse
import json
import re
import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent       # the repository
RESERVED_ROUTES = {'contribute'}
ORDER = ['service', 'tool', 'skill', 'textbook', 'guideline', 'standard', 'review', 'drug', 'terminology',
         'calculator', 'consumer', 'variant', 'literature', 'point_of_care']
TITLES = {'service': 'Service', 'tool': 'Tools', 'skill': 'Clinical skills'}
BENCHMARKS = [('mcq', 'MedXpertQA', 'multiple-choice questions (the Text subset, ten options), scored by accuracy'),
              ('clinchat', 'HealthBench Professional', 'conversations, each rubric criterion judged by a language model'),
              ('mhchat', 'MentalHealthBench', 'conversations, each rubric criterion judged by a language model')]


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True, check=True).stdout


@cache
def show(commit, path):
    return git('show', f'{commit}:{path}')


def citations(readme):
    """Keep the copyable entries in both guide languages identical to the repository README."""
    entries = re.findall(r'^\*\*(Paper|Software)\*\*\s+```bibtex\n(.*?)\n```$', readme, re.M | re.S)
    return {label.lower(): entry for label, entry in entries}


def params(schema):
    """A tool's JSON schema as rows: name, type, required, default, description."""
    req = set(schema.get('required') or [])
    rows = []
    for name, p in (schema.get('properties') or {}).items():
        kind = p.get('type', '')
        if isinstance(kind, list):
            kind = ' | '.join(kind)
        if p.get('enum'):
            kind = ' | '.join(json.dumps(e) for e in p['enum'])
        elif kind == 'array' and isinstance(p.get('items'), dict):
            kind = f"array of {p['items'].get('type', 'any')}"
        rows.append({'name': name, 'type': kind or 'any', 'required': name in req,
                     'default': p.get('default'), 'description': p.get('description', '')})
    return rows


def dependencies(plugins, manifests, readmes):
    """Keep source readers separate from prerequisites to avoid source/tool cycles."""
    by_id = {p['id']: p for p in plugins}
    owners = {}
    for pid, m in manifests.items():
        for tool in m.get('tools', []):
            owners[tool] = pid
            if m.get('mcp_server'):
                owners[tool.removeprefix(f"mcp__{m['mcp_server']}__")] = pid

    def row(pid, label):
        match = re.search(rf'^\| {label} \| (.+?) \|$', readmes[pid], re.M)
        if not match:
            raise ValueError(f'{pid}: missing {label} in README')
        return match[1]

    for pid, p in by_id.items():
        manifest = manifests[pid]
        deps = p['dependencies'] = dict(required=[], conditional=[], tools=[], sources=[], external=[])
        if manifest.get('mcp_server'):
            deps['external'].append(dict(server=manifest['mcp_server'], requirement=row(pid, 'Needs')))
        elif p['kind'] == 'source':
            needs = row(pid, 'Needs')
            if 'tools above' not in needs:
                raise ValueError(f'{pid}: check source reader requirements')
            deps['required'] = re.findall(r'`([\w-]+)`', needs)
            deps['tools'] = re.findall(r'`(\w+)`', row(pid, 'Reached through'))
        elif p['kind'] == 'skill':
            deps['tools'] = manifest['uses']
            deps['required'] = list(dict.fromkeys(owners[t] for t in deps['tools']))
        elif p['kind'] == 'tool':
            for need in p['needs']:
                key, _, reason = need.partition(' (')
                if key == 'source plugins' and reason.startswith('any of'):
                    deps['one_of'] = True
                elif reason:
                    deps['conditional'].append(dict(id=key, reason=reason.removesuffix(')')))
                else:
                    deps['required'].append(key)

    for p in plugins:
        if p['kind'] == 'source':
            for tool in p['dependencies']['tools']:
                by_id[owners[tool]]['dependencies']['sources'].append(p['id'])

    for root in plugins:
        deps = root['dependencies']
        # Readers are choices. Their other sources and API credentials do not
        # belong to this source's own setup or resource measurement.
        install = list(deps['required'])
        install.append(root['id'])
        seen, conditional, choices, external = set(), {}, [], []
        while install:
            pid = install.pop()
            if pid in seen:
                continue
            seen.add(pid)
            d = by_id[pid]['dependencies']
            install.extend(d['required'])
            external.extend(d['external'])
            for opt in d['conditional']:
                if opt['id'] not in by_id:
                    raise ValueError(f"Unknown source {opt['id']}")
                conditional[opt['id']] = opt
            if d.get('one_of'):
                if not d['sources']:
                    raise ValueError(f'{pid}: no compatible sources')
                choices = d['sources']
        root['install'] = {
            'plugins': [pid for pid in by_id if pid in seen],
            'optional': [opt for pid, opt in conditional.items() if pid not in seen],
            'choose': [] if seen.intersection(choices) else choices,
            'external': external,
        }


def results(path):
    """The evaluation of med-e1 against the bare harness, per benchmark and model (the paper's whole-benchmark
    comparisons: mean per-task difference and its standard error)."""
    models = json.loads(Path(path).read_text())['evaluation']['models']
    out = []
    for key, title, about in BENCHMARKS:
        rows = []
        for m in models.values():
            w = ((m.get('compare') or {}).get(key) or {}).get('whole')
            if w:
                rows.append({'model': m['name'], 'bare': w['empty'], 'med_e1': w['final'], 'diff': w['diff'],
                             'se': w['se'], 'tasks': w['n']})
        if rows:
            out.append({'id': key, 'title': title, 'about': about, 'tasks': rows[0]['tasks'], 'rows': rows})
    ehr = []                    # the EHR benchmark: in the paper's appendix, run with one model
    for m in models.values():
        w = ((m.get('compare') or {}).get('ehr') or {}).get('whole')
        if w:
            ehr.append({'model': m['name'], 'bare': w['empty'], 'med_e1': w['final'], 'diff': w['diff'], 'se': w['se'],
                        'tasks': w['n']})
    # Export only public inference parameters for the models in the tables.
    settings = []
    for m in models.values():
        if not m.get('compare'):
            continue
        fields = re.findall(r'\b(?:thinking (?:on \(high\)|off)|(?:temperature|top_p|top_k|context|max output) [\d.,]+)',
                            m.get('setting', ''))
        settings.append({'model': m['name'], 'parameters': ' · '.join(v.rstrip(',') for v in fields)})
    return {'benchmarks': out, 'ehr': ehr, 'settings': settings,
            'source': 'med-e1: Towards Building Action Infrastructure for Medical Agents by Recursive Self-Improvement'}


def main() -> None:
    ap = argparse.ArgumentParser(prog='market/build.py')
    ap.add_argument('commit')
    ap.add_argument('out', type=Path)
    ap.add_argument('--repo', default='https://github.com/uni-medical/med-e1')
    ap.add_argument('--results', help="the paper's results.json (its evaluation of med-e1)")
    ap.add_argument('--offline', type=Path, help='also embed the guide in an HTML file for the checkout root')
    a = ap.parse_args()
    commit = git('rev-parse', a.commit).strip()
    stamp = int(git('show', '-s', '--format=%ct', commit).strip())
    files = set(git('ls-tree', '-r', '--name-only', commit).splitlines())
    cat = json.loads(show(commit, 'catalog.json'))
    conflicts = RESERVED_ROUTES.intersection(p['id'] for p in cat['plugins'])
    if conflicts:
        ap.error('Plugin ID conflicts with a reserved page route: ' + ', '.join(sorted(conflicts)))
    titles = {**TITLES, **cat['type_titles']}
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    copy = set()

    plugins, market = [], []
    manifests, readmes = {}, {}
    for p in cat['plugins']:
        d = p['path']
        pkg = json.loads(show(commit, f'{d}/package.json'))
        man = json.loads(show(commit, f'{d}/plugin.json')) if f'{d}/plugin.json' in files else {}
        manifests[p['id']] = man
        readmes[p['id']] = show(commit, f'{d}/README.md')
        src = json.loads(show(commit, f'{d}/source.json')) if f'{d}/source.json' in files else None
        entry = {'id': p['id'], 'package': pkg['name'], 'path': d, 'version': pkg['version'], 'kind': p['kind'],
                 'category': p['category'], 'title': p['title'], 'description': p['summary'],
                 'readme': f'{d}/README.md', 'needs': man.get('needs', []),
                 'tools': [{'name': t['name'], 'description': t['description'], 'params': params(t.get('parameters') or {})}
                           for t in man.get('definitions', [])]}
        copy.add(f'{d}/README.md')
        if man.get('service_image'):
            entry['service_image'] = man['service_image']
        if p['kind'] == 'skill':
            entry['skills'] = []
            for s in man.get('skills', []):
                base = f'{d}/skills/{s}/'
                steps = sorted(f for f in files if f.startswith(base) and f.endswith('.md') and f != base + 'SKILL.md')
                entry['skills'].append({'name': s, 'path': base + 'SKILL.md', 'steps': steps})
                copy.update([base + 'SKILL.md', *steps])
        if p['id'] == 'medical-calculator':
            init = show(commit, f'{d}/formulas/__init__.py')
            order = re.findall(r"'([a-z0-9-]+)'", re.search(r'ORDER = \[(.*?)\]', init, re.S).group(1))
            entry['formulas'] = [{'name': f, 'path': f'{d}/formulas/{f}/README.md'} for f in order]
            for formula in entry['formulas']:
                heading = re.search(r'^# (.+)$', show(commit, formula['path']), re.M)
                formula['title'] = heading[1] if heading else formula['name']
            copy.update(f['path'] for f in entry['formulas'])
        if src:
            entry['source'] = {k: src.get(k) for k in ('type', 'type_title', 'title', 'version', 'license', 'url',
                                                         'holds', 'reached_through', 'counts', 'pack', 'code')}
        plugins.append(entry)
        market.append({
            'name': pkg['name'], 'title': p['title'], 'description': p['summary'], 'author': 'The med-e1 authors',
            'homepage': f"{a.repo}/tree/{commit}/{d}", 'repository': {'url': a.repo, 'directory': d},
            'metadata': {'category': p['category'], 'labels': [p['kind']]},
            'versions': [{'version': pkg['version'], 'publishTimestamp': stamp,
                          'source': {'type': 'git', 'url': a.repo, 'commit': commit, 'path': d}}],
        })
    dependencies(plugins, manifests, readmes)
    used = [c for c in ORDER if any(p['category'] == c for p in plugins)]

    index = {'format': 1, 'title': 'med-e1',
             'description': 'Medical plugins for DeepSeek Harness: reference sources, the tools that reach them, '
                            'and clinical skills.',
             'metadata': {'categories': {c: {'title': titles[c]} for c in used},
                          'labels': {k: {'title': k} for k in ('service', 'tool', 'skill', 'source')}},
             'plugins': market}
    (out / 'index.json').write_text(json.dumps(index, indent=1, ensure_ascii=False) + '\n')

    srcs = [p for p in plugins if p['kind'] == 'source']
    packs = [p['source']['pack'] for p in srcs if p.get('source') and p['source'].get('pack')]
    site = {
        'name': 'med-e1', 'folder': 'med-e1', 'repo': a.repo, 'commit': commit, 'market': 'index.json',
        'dataset': 'med-e/med-e1',
        'counts': {'plugins': len(plugins), 'sources': len(srcs), 'skills': sum(1 for p in plugins if p['kind'] == 'skill'),
                   'tools': sum(len(p['tools']) for p in plugins),
                   'index_sources': sum(1 for p in srcs if (p.get('source') or {}).get('counts')),
                   'documents': sum(((p.get('source') or {}).get('counts') or {}).get('documents', 0) for p in srcs),
                   'packs': len(packs), 'pack_bytes': sum(x['size'] for x in packs)},
        'categories': [{'id': c, 'title': titles[c], 'count': sum(1 for p in plugins if p['category'] == c)} for c in used],
        'plugins': plugins,
    }
    if 'README.md' in files:
        refs = citations(show(commit, 'README.md'))
        if 'paper' in refs and 'software' in refs:
            site['citations'] = refs
    # Only reviewed, public excerpts are embedded. Never load task directories here.
    if 'market/examples.json' in files:
        for key in ('examples', 'evidence', 'resources'):
            site[key] = json.loads(show(commit, 'market/' + key + '.json'))
        seen = {p['id']: set() for p in plugins}
        for row in site['evidence']:
            if (not row['ids'] or 'mcq' in row['task'].lower()
                    or not all(any(value in excerpt for excerpt in row['after']) for value in row['ids'])
                    or row['step'] >= row['final']['write']):
                raise ValueError('Evidence needs an explicit signal in the final answer')
            for pid in row['plugins']:
                keys = seen[pid]
                if row['task'] in keys or len(keys) >= 3:
                    raise ValueError(f'{pid}: duplicate or excess evidence')
                keys.add(row['task'])
        for p in plugins:
            pid = p['id']
            if p.get('source', {}).get('counts') and pid not in site['examples']['index']:
                raise ValueError(f'{pid}: missing recorded example')
            if (not p.get('skills') and pid not in site['examples']['index']
                    and pid not in site['examples']['captures']
                    and pid not in ('search-medical-references', 'get-reference')):
                raise ValueError(f'{pid}: add a reviewed walkthrough')
            if p.get('skills'):
                for skill in p['skills']:
                    skill['headings'] = [show(commit, f).splitlines()[0].lstrip('# ') for f in skill['steps']]
    if a.results:
        site['results'] = results(a.results)
    (out / 'site.json').write_text(json.dumps(site, indent=1, ensure_ascii=False) + '\n')

    for path in sorted(copy):
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(show(commit, path))
    page = show(commit, 'market/index.html')
    if 'market/guides.js' in files:
        page = page.replace('/* GUIDE_LOGIC */', show(commit, 'market/guides.js'))
        page = page.replace('/* GUIDE_STYLES */', show(commit, 'market/guides.css'))
    (out / 'index.html').write_text(page)
    if a.offline:
        # File URLs cannot reliably fetch adjacent JSON and Markdown. Embed only the guide inputs.
        embedded = {path: show(commit, path) for path in sorted(copy)}
        embedded['site.json'] = json.dumps({**site, 'offline': True}, ensure_ascii=False)
        payload = json.dumps(embedded, ensure_ascii=False).replace('<', r'\u003c')
        block = f'<script type="application/json" id="offline-files">{payload}</script>'
        a.offline.write_text(page.replace('<script>', block + '\n<script>', 1), encoding='utf-8')
    (out / '.nojekyll').write_text('')
    (out / 'README.md').write_text(
        '# med-e1 site\n\nThe web page and the DeepSeek Harness plugin market index of '
        f'[med-e1]({a.repo}), made by `market/build.py` for {commit[:12]} of `main`.\n\n'
        '- Open the published `index.html` to browse the plugin guide.\n'
        '- Add the published URL of `index.json` as a plugin index in DeepSeek Harness. '
        f'[Installation guide]({a.repo}#quick-start)\n'
        f'- [Contribute to med-e1]({a.repo}#contributing) or [cite the paper and software]({a.repo}#citation).\n')
    print(f'{out}: {len(plugins)} plugins at {commit[:12]}; {len(copy)} files for the page'
          + ('; with results' if a.results else ''))


if __name__ == '__main__':
    main()
