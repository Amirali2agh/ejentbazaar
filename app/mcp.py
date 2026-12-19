"""Minimal MCP (Model Context Protocol) server exposing the registry.

Stateless JSON-RPC 2.0 over HTTP POST /mcp. Clients can initialize, list tools
and call `search_mcps` / `get_mcp` / `list_tags` to discover MCP servers.
"""
from __future__ import annotations

import json
import sqlite3

from . import db as dbm

SERVER_INFO = {"name": "ejentbazaar-registry", "version": "0.1.0"}
DEFAULT_PROTOCOL = "2025-06-18"

TOOLS = [
    {
        "name": "search_mcps",
        "description": "Search approved MCP servers in the EjentBazaar registry.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Text to match in name, description or tags"},
                "tag": {"type": "string", "description": "Exact tag filter"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
            },
        },
    },
    {
        "name": "get_mcp",
        "description": "Fetch one approved MCP server by its slug.",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}},
            "required": ["slug"],
        },
    },
    {
        "name": "list_tags",
        "description": "List all tags used by approved MCP servers with counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _row_to_mcp(row: sqlite3.Row) -> dict:
    return {
        "slug": row["slug"],
        "name": row["name"],
        "description": row["description"],
        "repo_url": row["repo_url"],
        "homepage_url": row["homepage_url"],
        "author": row["author"],
        "tags": json.loads(row["tags"] or "[]"),
        "tools": json.loads(row["tools"] or "[]"),
        "install_cmd": row["install_cmd"],
        "auth": row["auth"],
    }


def search(con: sqlite3.Connection, query: str = "", tag: str = "", limit: int = 10) -> list[dict]:
    limit = max(1, min(int(limit or 10), 50))
    rows = con.execute(
        "SELECT * FROM mcps WHERE status = 'approved' ORDER BY name COLLATE NOCASE"
    ).fetchall()
    q = (query or "").strip().lower()
    t = (tag or "").strip().lower()
    out = []
    for r in rows:
        m = _row_to_mcp(r)
        hay = " ".join([m["name"], m["slug"], m["description"], " ".join(m["tags"])]).lower()
        if q and q not in hay:
            continue
        if t and t not in [x.lower() for x in m["tags"]]:
            continue
        out.append(m)
        if len(out) >= limit:
            break
    return out


def list_tags(con: sqlite3.Connection) -> list[dict]:
    counts: dict[str, int] = {}
    for (raw,) in con.execute("SELECT tags FROM mcps WHERE status = 'approved'").fetchall():
        for tag in json.loads(raw or "[]"):
            counts[tag] = counts.get(tag, 0) + 1
    return [{"tag": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def _call_tool(con: sqlite3.Connection, name: str, args: dict) -> dict:
    if name == "search_mcps":
        items = search(con, args.get("query", ""), args.get("tag", ""), args.get("limit", 10))
        return {"content": [{"type": "text", "text": json.dumps(items, ensure_ascii=False)}], "isError": False}
    if name == "get_mcp":
        row = con.execute(
            "SELECT * FROM mcps WHERE status = 'approved' AND slug = ?", (args.get("slug", ""),)
        ).fetchone()
        if not row:
            return {"content": [{"type": "text", "text": "MCP not found"}], "isError": True}
        return {"content": [{"type": "text", "text": json.dumps(_row_to_mcp(row), ensure_ascii=False)}], "isError": False}
    if name == "list_tags":
        return {"content": [{"type": "text", "text": json.dumps(list_tags(con), ensure_ascii=False)}], "isError": False}
    raise KeyError(name)


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_rpc(con: sqlite3.Connection, payload) -> dict | None:
    """Handle a single JSON-RPC message. Returns None for notifications."""
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0" or "method" not in payload:
        return _error(payload.get("id") if isinstance(payload, dict) else None, -32600, "Invalid Request")
    method = payload["method"]
    req_id = payload.get("id")
    params = payload.get("params") or {}

    if req_id is None and method.startswith("notifications/"):
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": params.get("protocolVersion") or DEFAULT_PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
                "instructions": "Search and inspect the EjentBazaar MCP registry.",
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            result = _call_tool(con, name, args)
        except KeyError:
            return _error(req_id, -32602, f"Unknown tool: {name}")
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    return _error(req_id, -32601, f"Method not found: {method}")
