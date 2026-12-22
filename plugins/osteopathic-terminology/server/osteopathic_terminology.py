# osteopathic_terminology: the route of the glossary lookup.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations


def _route_omt(c, body):
    return omt_search(body.get('query', ''), body.get('limit', 6))


ROUTE_HANDLERS['/omt'] = _route_omt
