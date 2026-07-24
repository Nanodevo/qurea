"""Claude Code backend: Claude Agent SDK, billed to a Claude subscription.

Runs each stage through the local Claude Code install (claude-agent-sdk),
so no API key is needed: usage draws on the user's Claude plan. The
shared tool implementations are exposed to the agent as an in-process
MCP server; built-in Claude Code tools are not allowed, so the agent can
only act through the pipeline's tools, exactly as in the API backend.
"""
from __future__ import annotations

import anyio

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    create_sdk_mcp_server,
    query,
    tool,
)

from . import agents


def _make_sdk_tool(name: str, spec: dict):
    @tool(name, spec["description"], dict(spec["schema"]))
    async def handler(args):
        kwargs = dict(spec["defaults"])
        kwargs.update(args)
        try:
            out = spec["impl"](**kwargs)
        except Exception as exc:
            out = f"ERROR: {exc}"
        return {"content": [{"type": "text", "text": str(out)}]}

    return handler


def _server():
    return create_sdk_mcp_server(
        name="qurea", version="1.0.0",
        tools=[_make_sdk_tool(n, s) for n, s in agents.TOOL_SPECS.items()])


async def _query_once(system: str, prompt: str,
                      tool_names: list[str] | None) -> str:
    opts = ClaudeAgentOptions(
        system_prompt=system,
        max_turns=50,
    )
    if tool_names is not None:
        opts.mcp_servers = {"qurea": _server()}
        opts.allowed_tools = [f"mcp__qurea__{n}" for n in tool_names]
        # Everything not allowed (Bash, Write, WebSearch, ...) is denied
        # by the permission system in non-interactive mode.

    chunks: list[str] = []
    result_text = None
    async for message in query(prompt=prompt, options=opts):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    chunks.append(block.text)
        elif isinstance(message, ResultMessage):
            result_text = message.result
    return result_text or "".join(chunks)


def run_stage(system: str, prompt: str, tool_names: list[str]) -> str:
    return anyio.run(_query_once, system, prompt, tool_names)


def run_report(system: str, prompt: str) -> str:
    return anyio.run(_query_once, system, prompt, None)
