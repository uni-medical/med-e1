#!/bin/sh
# Start the UpToDate MCP server (all its code and its database are in the image) in the
# background and exit 0 once the MCP endpoint answers.  MCP is stateless with more than one
# worker, so an initialize request needs no session id.
set -eu
cd /app
python3 "$(dirname "$0")/launch.py" >>/var/log/uptodate-mcp.log 2>&1 &
i=0
while [ "$i" -lt 300 ]; do
  if python3 - <<'PY' >/dev/null 2>&1
import json, urllib.request
req = urllib.request.Request(
    'http://127.0.0.1:8000/mcp',
    data=json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                     'params': {'protocolVersion': '2025-03-26', 'capabilities': {},
                                'clientInfo': {'name': 'ready', 'version': '0'}}}).encode(),
    headers={'Content-Type': 'application/json',
             'Accept': 'application/json, text/event-stream'})
body = urllib.request.urlopen(req, timeout=3).read().decode('utf-8', 'replace')
assert 'serverInfo' in body
PY
  then
    exit 0
  fi
  i=$((i + 1))
  sleep 1
done
echo "uptodate_api did not become ready" >&2
tail -n 50 /var/log/uptodate-mcp.log >&2 || true
exit 1
