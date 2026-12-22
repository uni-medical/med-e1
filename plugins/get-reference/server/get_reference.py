# get_reference: the route of the document reader.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations


def _route_get(c, body):
    return get_doc(c, body.get('id', ''), body.get('section', ''), body.get('max_chars', 60000))


ROUTE_HANDLERS['/get'] = _route_get
