"""Shared Claude Agent SDK plumbing: locked-down options, deny-by-default permissions, error mapping."""
from __future__ import annotations

import tempfile
from typing import Any, Callable

from app.config import Settings
from app.models import ProviderError

BUILTIN_TOOLS = ["Bash", "BashOutput", "KillShell", "Read", "Write", "Edit", "MultiEdit", "Glob", "Grep", "WebFetch", "WebSearch", "Task",
                 "Agent", "NotebookEdit", "TodoWrite", "ExitPlanMode", "SlashCommand", "Skill", "AskUserQuestion", "ToolSearch"]
MCP_PREFIX = "mcp__sarthi__"


def make_can_use_tool(allowed_names: set[str]):
    """Deny-by-default: only mcp__sarthi__<known tool> is permitted."""
    from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

    async def can_use_tool(tool_name: str, tool_input: dict, context: Any):
        if tool_name.startswith(MCP_PREFIX) and tool_name[len(MCP_PREFIX):] in allowed_names:
            return PermissionResultAllow()
        return PermissionResultDeny(message=f"Tool '{tool_name}' is not permitted for Sarthi.", interrupt=False)

    return can_use_tool


def build_options(settings: Settings, system_prompt: str, *, mcp_servers: dict | None = None, tool_names: set[str] | None = None,
                  max_turns: int = 3, output_format: dict | None = None):
    from claude_agent_sdk import ClaudeAgentOptions

    tool_names = tool_names or set()
    return ClaudeAgentOptions(
        model=settings.model,
        system_prompt=system_prompt,
        tools=[],  # no built-in tools at all
        allowed_tools=[MCP_PREFIX + n for n in sorted(tool_names)],
        disallowed_tools=list(BUILTIN_TOOLS),
        mcp_servers=mcp_servers or {},
        strict_mcp_config=True,
        can_use_tool=make_can_use_tool(tool_names),
        max_turns=max_turns,
        max_budget_usd=settings.session_cost_cap_usd,
        setting_sources=[],
        cwd=tempfile.mkdtemp(prefix="sarthi-agent-"),
        env=settings.claude_env(),
        output_format=output_format,
    )


def default_client_factory(options):
    from claude_agent_sdk import ClaudeSDKClient

    return ClaudeSDKClient(options)


async def run_prompt(options, prompt: str, client_factory: Callable | None = None):
    """Run one prompt; return the final ResultMessage-like object. Any failure -> ProviderError (never silent)."""
    try:
        async with (client_factory or default_client_factory)(options) as client:
            await client.query(prompt)
            result = None
            async for msg in client.receive_response():
                if type(msg).__name__ == "ResultMessage":
                    result = msg
    except ProviderError:
        raise
    except Exception as e:  # SDK / CLI / auth / network
        raise ProviderError("claude", f"{type(e).__name__}: {str(e)[:300]}") from e
    if result is None:
        raise ProviderError("claude", "no result from Claude")
    if getattr(result, "is_error", False):
        raise ProviderError("claude", f"Claude returned an error ({getattr(result, 'subtype', '')}, "
                                      f"status {getattr(result, 'api_error_status', None)}): {(getattr(result, 'result', '') or '')[:200]}")
    return result
