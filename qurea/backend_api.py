"""API backend: Anthropic SDK tool runner (needs ANTHROPIC_API_KEY).

Builds raw JSON-schema tool definitions from TOOL_SPECS and drives each
stage with client.beta.messages.tool_runner, executing the shared impl
functions when the model calls them.
"""
from __future__ import annotations

import anthropic

from . import agents

_PY_TO_JSON = {str: "string", int: "integer", float: "number"}


def _tool_defs(names: list[str]) -> list[dict]:
    defs = []
    for name in names:
        spec = agents.TOOL_SPECS[name]
        props = {p: {"type": _PY_TO_JSON[t]}
                 for p, t in spec["schema"].items()}
        required = [p for p in spec["schema"] if p not in spec["defaults"]]
        defs.append({
            "name": name,
            "description": spec["description"],
            "input_schema": {"type": "object", "properties": props,
                             "required": required},
        })
    return defs


def _execute(name: str, tool_input: dict) -> str:
    spec = agents.TOOL_SPECS[name]
    kwargs = dict(spec["defaults"])
    kwargs.update(tool_input)
    return spec["impl"](**kwargs)


def run_stage(system: str, prompt: str, tool_names: list[str]) -> str:
    """One agentic stage: manual tool-use loop, returns final text."""
    client = anthropic.Anthropic()
    tools = _tool_defs(tool_names)
    messages = [{"role": "user", "content": prompt}]

    for _turn in range(50):
        response = client.messages.create(
            model=agents.MODEL,
            max_tokens=agents.MAX_TOKENS,
            thinking={"type": "adaptive"},
            system=system,
            tools=tools,
            messages=messages,
        )
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content
                           if b.type == "text")
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                try:
                    out = _execute(block.name, block.input)
                except Exception as exc:  # tool errors go back to the model
                    results.append({"type": "tool_result",
                                    "tool_use_id": block.id,
                                    "content": f"ERROR: {exc}",
                                    "is_error": True})
                else:
                    results.append({"type": "tool_result",
                                    "tool_use_id": block.id,
                                    "content": out})
        messages.append({"role": "user", "content": results})
    # Turn budget exhausted: recorded artifacts survive in the store.
    return "[stage ended: turn budget exhausted]"


def run_report(system: str, prompt: str) -> str:
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=agents.MODEL,
        max_tokens=agents.MAX_TOKENS,
        thinking={"type": "adaptive"},
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in response.content if b.type == "text")
