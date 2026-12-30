#!/usr/bin/env python3
"""Thin MCP server wrapper for Blaine Instruction Memory Service (127.0.0.1:8798)."""

import json
import os
import urllib.request
from mcp.server.mcpserver import MCPServer

SERVICE_URL = os.environ.get("BLAINE_MEMORY_URL", "http://127.0.0.1:8798")
mcp = MCPServer("blaine-memory")


@mcp.tool()
def query_blaine_memory(q: str, k: int = 5, include_superseded: bool = False) -> str:
    """Query Blaine's active standing rules and full verbatim message history BEFORE acting."""
    payload = json.dumps({"q": q, "k": k, "include_superseded": include_superseded}).encode("utf-8")
    req = urllib.request.Request(
        f"{SERVICE_URL}/query",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8")


@mcp.tool()
def memory_service_health() -> str:
    """Check health and index counts of the local Blaine Instruction Memory Service."""
    with urllib.request.urlopen(f"{SERVICE_URL}/health", timeout=5) as resp:
        return resp.read().decode("utf-8")


if __name__ == "__main__":
    mcp.run()
