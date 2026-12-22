#!/usr/bin/env python3
"""medref_api: the HTTP service behind the medref tools, assembled from the installed plugins.

    python3 server.py <plan.json>

The plan (written by the medref plugin from what the installed plugins register) lists the Python part of each
installed plugin:

    {"fragments": [{"plugin": "pubmed", "path": "/.../pubmed/server/pubmed.py"}, ...]}

core.py runs first; then every fragment, in the order of ORDER below, in the same namespace, so the service is
one module, the way it was written.  A fragment's own directory and its plugin's directory are put on sys.path
for the modules it imports (pubmed's bookshelf, the calculator's formula library).

Environment: MEDREF_DB (the merged index), MEDREF_PORT, MEDREF_RXNORM, MEDREF_CLINVAR, MEDREF_LOINC (the lookup
databases), NCBI_API_KEY and OPENFDA_API_KEY (optional keys of the live services), MEDREF_RAW (optional: a
directory with the AACOM glossary PDF).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# The order the parts of the service were written in.  A plugin not listed here comes after them, by name.
ORDER = ['pubmed', 'drug-profile', 'rxnorm', 'ods', 'aacom-glossary', 'openfda', 'europepmc', 'pubmed-search',
         'statpearls', 'medical-calculator', 'clinvar', 'loinc', 'search-medical-references', 'get-reference',
         'osteopathic-terminology', 'clinvar-lookup', 'loinc-lookup', 'drug-recall']


def assemble(plan: dict) -> dict:
    ns: dict = {'__name__': 'medref_api', '__builtins__': __builtins__}
    core = Path(__file__).resolve().with_name('core.py')
    ns['__file__'] = str(core)
    exec(compile(core.read_text(), str(core), 'exec'), ns)
    rank = {p: i for i, p in enumerate(ORDER)}
    fragments = sorted(plan.get('fragments', []), key=lambda f: (rank.get(f['plugin'], len(ORDER)), f['plugin']))
    ns['INSTALLED'] = []
    for frag in fragments:
        path = Path(frag['path']).resolve()
        for d in (path.parent, path.parent.parent):
            if str(d) not in sys.path:
                sys.path.insert(0, str(d))
        ns['__file__'] = str(path)
        exec(compile(path.read_text(), str(path), 'exec'), ns)
        ns['INSTALLED'].append(frag['plugin'])
    ns['__file__'] = str(core)
    return ns


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    assemble(json.loads(Path(sys.argv[1]).read_text()))['main']()
