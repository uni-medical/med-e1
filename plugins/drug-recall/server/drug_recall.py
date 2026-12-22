# drug_recall: the route of the FDA enforcement lookup.
#
# A part of the medref service: medref/server/server.py runs this file in the service's namespace, after
# medref/server/core.py, when this plugin is installed.  Names from core.py and from the other installed plugins
# are visible here.
from __future__ import annotations


def _route_recall(c, body):
    out = openfda_enforcement(body.get('name', ''), body.get('limit', 6))
    out['note'] = ('FDA enforcement reports are recalls, market withdrawals and safety '
                   'alerts for FDA-regulated products in the United States (openFDA, '
                   'U.S. Government work). A matching record identifies the product and '
                   'what the FDA found; it is not a prescribing monograph. No record is '
                   'not evidence that a product is safe, and a product regulated outside '
                   'the U.S. is not covered.')
    return out


ROUTE_HANDLERS['/recall'] = _route_recall
