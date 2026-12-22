# loinc_lookup: the route of the lab-code lookup.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations


def _route_loinc(c, body):
    return loinc_lookup(body.get('query', ''), body.get('limit', 8))


ROUTE_HANDLERS['/loinc'] = _route_loinc
