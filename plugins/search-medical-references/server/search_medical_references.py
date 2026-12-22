# search_medical_references: the routes of the search tool and the source list.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations


def _route_search(c, body):
    return search(c, body.get('query', ''), body.get('source', ''), body.get('kind', ''),
                  body.get('limit', 8))


def _route_sources(c, body):
    return source_catalogue(c)


ROUTE_HANDLERS['/search'] = _route_search
ROUTE_HANDLERS['/sources'] = _route_sources
