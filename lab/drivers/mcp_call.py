#!/usr/bin/env python3
"""Minimal MCP stdio client for testing terminal/agent MCP servers by hand.

usage:
  mcp_call.py --server "<command line>" list
  mcp_call.py --server "<command line>" call <tool> '<json args>' [call <tool> '<json args>' ...]
"""
import asyncio
import json
import os
import shlex
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> int:
    argv = sys.argv[1:]
    if len(argv) < 3 or argv[0] != "--server":
        print(__doc__)
        return 2
    cmd = shlex.split(argv[1])
    actions = argv[2:]
    params = StdioServerParameters(command=cmd[0], args=cmd[1:], env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            i = 0
            while i < len(actions):
                if actions[i] == "list":
                    tools = (await session.list_tools()).tools
                    for t in tools:
                        props = ", ".join((t.input_schema or {}).get("properties", {}).keys())
                        print(f"- {t.name}({props})")
                    i += 1
                elif actions[i] == "schema":
                    for t in (await session.list_tools()).tools:
                        if t.name == actions[i + 1]:
                            print(json.dumps(t.input_schema, ensure_ascii=False)[:1500])
                    i += 2
                elif actions[i] == "call":
                    name, args = actions[i + 1], json.loads(actions[i + 2])
                    start = time.time()
                    try:
                        res = await asyncio.wait_for(session.call_tool(name, args), timeout=120)
                        text = " ".join(getattr(c, "text", "") for c in res.content)
                        flag = "ERROR" if res.is_error else "ok"
                    except asyncio.TimeoutError:
                        text, flag = "<client-side timeout after 120s>", "TIMEOUT"
                    print(f"[{name}] {flag} {time.time() - start:.1f}s :: {text[:600]!r}")
                    i += 3
                else:
                    print("unknown action", actions[i])
                    return 2
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
