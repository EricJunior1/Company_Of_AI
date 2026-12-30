"""Which tools an agent gets: the ones shared/tools.json gives its role, and for apps only those the founder left on.

This decides what the model is shown. server/policy checks again on every call, and that check is the one that counts.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping
from pathlib import Path

from langchain_core.tools import BaseTool

from .gmail import gmail_tools
from .notion import notion_tools
from .policy import Caller, Policy
from .search import web_tools

LIST = Path(__file__).resolve().parents[3] / "shared" / "tools.json"

__all__ = ["Caller", "Policy", "names_for", "tools_for"]


def names_for(role: str, apps: Mapping[str, Collection[str]]) -> set[str]:
    """Names from shared/tools.json. apps: app -> the tools that are on (agent_versions.apps). An app that is missing
    was never changed: then the Manager has everything but delete, and everyone else nothing."""
    names = set()
    for tool in json.loads(LIST.read_text(encoding="utf-8"))["tools"]:
        for_role = tool["roles"] == "all" or role.lower() in [r.lower() for r in tool["roles"]]
        for_app = "app" not in tool or (
            tool["name"] in apps[tool["app"]]
            if tool["app"] in apps
            else role.lower() == "manager" and tool["kind"] != "delete"
        )
        if for_role and for_app and tool["kind"] == "read":  # nothing else is built yet
            names.add(tool["name"])
    return names


def tools_for(policy: Policy, caller: Caller, role: str, apps: Mapping[str, Collection[str]]) -> list[BaseTool]:
    names = names_for(role, apps)
    return [
        *web_tools(policy, caller, names),
        *(t for t in [*gmail_tools(policy, caller), *notion_tools(policy, caller)] if t.name in names),
    ]
