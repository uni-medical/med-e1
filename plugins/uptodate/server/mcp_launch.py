"""Uvicorn factory target for the UpToDate MCP server's worker processes.

The server's own `utd_clinical.server.main()` starts uvicorn with `workers=N`, and every worker
imports `utd_clinical.server` itself; a patch made by launch.py in the parent process never
reaches them. Uvicorn imports this module in each worker, so the instruction repair is applied
there before the server's ASGI app is built. The tools and the snapshot are untouched.
"""
import os
import sys

sys.path.insert(0, '/app')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import utd_clinical.server as server  # noqa: E402
from mcp.server.transport_security import TransportSecuritySettings  # noqa: E402

import mcp_instructions  # noqa: E402

mcp_instructions.apply(server.mcp)
# The same Host-header repair launch.py makes: a spawned worker imports the server module
# itself and would otherwise reject the container name with HTTP 421.
server.mcp.settings.transport_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=False,
)


def create_app():
    return server.create_app()
