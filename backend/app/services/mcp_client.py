from __future__ import annotations

import json
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ..config import settings


async def list_mcp_tools(url: str | None = None) -> list[dict[str, Any]]:
    target = url or settings.mcp_server_url
    async with streamable_http_client(target) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.list_tools()
            return [
                {
                    "name": t.name,
                    "description": t.description or "",
                    "input_schema": t.input_schema if hasattr(t, "input_schema") else getattr(t, "inputSchema", {}),
                }
                for t in result.tools
            ]


async def call_mcp_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    url: str | None = None,
) -> dict[str, Any]:
    target = url or settings.mcp_server_url
    clean_args = {k: v for k, v in arguments.items() if v is not None}
    async with streamable_http_client(target) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            res = await session.call_tool(name, clean_args)
            if getattr(res, "structured_content", None) is not None:
                return dict(res.structured_content)
            if getattr(res, "structuredContent", None) is not None:
                return dict(res.structuredContent)
            for block in res.content:
                text = getattr(block, "text", None)
                if text:
                    try:
                        parsed = json.loads(text)
                        return parsed if isinstance(parsed, dict) else {"result": parsed}
                    except json.JSONDecodeError:
                        return {"result": text}
            return {"result": None}
