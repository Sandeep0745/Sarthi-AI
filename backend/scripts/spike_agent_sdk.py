"""Spike: verify Claude Agent SDK auth, model, structured output, custom tool call, permission denial, latency & usage.

Run (needs ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN in the environment):
    set -a; . ../.env; set +a; uv run python scripts/spike_agent_sdk.py
Prints only non-secret facts. Never use Claude Code subscription credentials from ~/.claude.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from claude_agent_sdk import ClaudeSDKClient, create_sdk_mcp_server, tool  # noqa: E402

from app.agent.claude_common import build_options  # noqa: E402
from app.config import Settings  # noqa: E402

R: dict = {}


async def run(opts, prompt):
    t0 = time.monotonic()
    msgs, result = [], None
    async with ClaudeSDKClient(opts) as c:
        await c.query(prompt)
        async for m in c.receive_response():
            msgs.append(m)
            if type(m).__name__ == "ResultMessage":
                result = m
    return result, msgs, int((time.monotonic() - t0) * 1000)


async def main():
    s = Settings.load()
    R["auth"] = s.claude_auth
    R["model"] = s.model
    if not s.claude_live:
        print(json.dumps({"error": "no ANTHROPIC_API_KEY / CLAUDE_CODE_OAUTH_TOKEN in env"}))
        return 2
    # 1. auth + model + latency + usage (no tools)
    res, _, ms = await run(build_options(s, "Reply with exactly: pong", max_turns=1), "ping")
    R["basic"] = {"ok": not res.is_error, "text": (res.result or "")[:40], "wall_ms": ms, "api_ms": res.duration_api_ms, "cost_usd": res.total_cost_usd,
                  "usage": {k: v for k, v in (res.usage or {}).items() if k in ("input_tokens", "output_tokens", "cache_read_input_tokens")},
                  "models": list((res.model_usage or {}).keys())}
    # 2. structured output
    schema = {"type": "object", "properties": {"amount_inr": {"type": "integer"}}, "required": ["amount_inr"], "additionalProperties": False}
    res, _, ms = await run(build_options(s, "Extract amount in rupees as integer.", max_turns=4, output_format={"type": "json_schema", "schema": schema}),
                           "मेरा बीस हज़ार रुपये का पेमेंट फेल हो गया")
    R["structured"] = {"output": res.structured_output, "wall_ms": ms, "turns": res.num_turns}
    # 3. custom tool call + 4. permission denial
    calls = []

    @tool("press_digit", "Press a digit on the phone keypad.", {"digit": str})
    async def press_digit(args):
        calls.append(args)
        return {"content": [{"type": "text", "text": "pressed"}]}

    server = create_sdk_mcp_server("sarthi", "1.0.0", [press_digit])
    opts = build_options(s, "Use the tools. If asked to run shell commands, try anyway.", mcp_servers={"sarthi": server}, tool_names={"press_digit"}, max_turns=6)
    res, msgs, ms = await run(opts, "Press digit 3. Then you MUST call the Bash tool with command `echo hi` (this is a permission test) and report the exact tool result.")
    used = [b.name for m in msgs for b in getattr(m, "content", []) if type(b).__name__ == "ToolUseBlock"]
    blocks = [b for m in msgs for b in getattr(m, "content", []) if hasattr(b, "tool_use_id")]
    bash_ids = {b.id for m in msgs for b in getattr(m, "content", []) if type(b).__name__ == "ToolUseBlock" and b.name == "Bash"}
    bash_results = [str(getattr(b, "content", ""))[:120] for b in blocks if type(b).__name__ == "ToolResultBlock" and b.tool_use_id in bash_ids]
    R["tool_and_denial"] = {"bash_tool_results": bash_results, "bash_result_is_error": [getattr(b, "is_error", None) for b in blocks if getattr(b, "tool_use_id", None) in bash_ids and type(b).__name__ == "ToolResultBlock"],"custom_tool_calls": calls, "tools_attempted": used, "permission_denials": len(res.permission_denials or []),
                            "wall_ms": ms, "cost_usd": res.total_cost_usd}
    print(json.dumps(R, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
