from .knowledge_tools import SEARCH_KNOWLEDGE_TOOL
from .registry import ToolContext, ToolDefinition, ToolRegistry
from .tickets_tools import GET_MY_TICKET_TOOL


def build_default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(SEARCH_KNOWLEDGE_TOOL)
    registry.register(GET_MY_TICKET_TOOL)
    return registry


__all__ = [
    "ToolContext",
    "ToolDefinition",
    "ToolRegistry",
    "build_default_registry",
]
