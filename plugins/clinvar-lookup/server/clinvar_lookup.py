# clinvar_lookup: the route of the variant lookup.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations


def _route_clinvar(c, body):
    return clinvar(body.get('gene', ''), body.get('variant', ''), body.get('condition', ''),
                   body.get('significance', ''), body.get('limit', 20))


ROUTE_HANDLERS['/clinvar'] = _route_clinvar
