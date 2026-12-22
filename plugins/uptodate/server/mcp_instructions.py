"""The UpToDate MCP server's `initialize` instructions, with the tool names a session sees.

The UpToDate server (utd_clinical.server) builds its FastMCP with instructions that name the
tools `utd_search`, `utd_read`, ... The harness exposes an MCP tool as
`mcp__<serverName>__<rawName>`, so a session sees `mcp__utd__utd_search`; a call to the bare name
is an unknown tool, and a session that follows the server's sentence loses a turn to
`unknown tool "utd_search"`.

This is the server's own prompt text, not the snapshot's medical text, so the plugin corrects the
names. It is kept in one module because both the single-process launcher (launch.py) and the
multi-worker factory (mcp_launch.py) need the same string.

FastMCP exposes `instructions` as a read-only property over the low-level server's field, so the
setter has to reach `mcp._mcp_server`.  `apply()` tries the available routes and reports whether
one worked, so a changed mcp package degrades to the server's original text instead of stopping
the service.
"""

INSTRUCTIONS = (
    'Read-only UpToDate (offline snapshot, English). The tools a session calls are named '
    'mcp__utd__utd_search, mcp__utd__utd_read, mcp__utd__utd_drug, mcp__utd__utd_renal_dose, '
    'mcp__utd__utd_check_interactions and mcp__utd__utd_calculator (the bare utd_* names are '
    'not tools). For a clinical question: call mcp__utd__utd_search, then '
    'mcp__utd__utd_read(topic_id=..., section=<anchor>) and cite topic_id/anchor; prefer the '
    "topic's 'SUMMARY AND RECOMMENDATIONS' section (summary_anchor) first. Drug dosing, renal "
    'bands, interactions and calculators have dedicated tools. Dosing text is verbatim; never '
    'calculate a dose. An empty interaction result is not evidence of safety. Calculator '
    'results are reference values only.'
)


def apply(mcp) -> bool:
    """Put INSTRUCTIONS into a FastMCP instance; True when one route took it."""
    for target, attr in ((getattr(mcp, '_mcp_server', None), 'instructions'),
                         (mcp, '_instructions'),
                         (mcp, 'instructions')):
        if target is None:
            continue
        try:
            setattr(target, attr, INSTRUCTIONS)
            if getattr(target, attr) == INSTRUCTIONS:
                return True
        except Exception:  # noqa: BLE001 - try the next route
            continue
    return False
