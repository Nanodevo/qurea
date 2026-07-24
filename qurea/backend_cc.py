"""Claude Code backend: Claude Agent SDK, billed to a Claude subscription.

Runs each stage through the local Claude Code install (claude-agent-sdk),
so no API key is needed: usage draws on the user's Claude plan. The
shared tool implementations are exposed to the agent as an in-process
MCP server; built-in Claude Code tools are not allowed, so the agent can
only act through the pipeline's tools, exactly as in the API backend.
"""
from __future__ import annotations

import os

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


def _sanitize_env() -> None:
    """Give the spawned CLI a clean authentication environment.

    When this pipeline itself runs inside a Claude Code / desktop-app
    session, the parent injects ANTHROPIC_BASE_URL (a session-scoped
    proxy) and CLAUDE_CODE_* session variables that break the nested
    CLI's auth. Also drop ANTHROPIC_API_KEY when a subscription token
    is present, so a credit-less key cannot shadow it.
    """
    keep = {"CLAUDE_CODE_OAUTH_TOKEN"}
    for name in list(os.environ):
        if name in keep:
            continue
        if (name.startswith("CLAUDE_CODE_") or name.startswith("CLAUDE_")
                or name in ("CLAUDECODE", "ANTHROPIC_BASE_URL")):
            os.environ.pop(name, None)
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        os.environ.pop("ANTHROPIC_API_KEY", None)


async def _query_once(system: str, prompt: str,
                      tool_names: list[str] | None) -> str:
    _sanitize_env()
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
    try:
        async for message in query(prompt=prompt, options=opts):
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        chunks.append(block.text)
            elif isinstance(message, ResultMessage):
                result_text = message.result
    except Exception as exc:
        # Turn exhaustion is survivable: everything the stage recorded
        # via tools is already in the knowledge store. Anything else
        # (auth, transport) should still fail loudly.
        if "maximum number of turns" not in str(exc).lower():
            raise
        chunks.append(f"\n[stage ended: {exc}]")
    return result_text or "".join(chunks)


def run_stage(system: str, prompt: str, tool_names: list[str]) -> str:
    return anyio.run(_query_once, system, prompt, tool_names)


def run_report(system: str, prompt: str) -> str:
    return anyio.run(_query_once, system, prompt, None)
