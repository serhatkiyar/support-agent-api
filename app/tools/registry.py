import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from google.genai import types
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


@dataclass
class ToolContext:
    db: AsyncSession
    user_id: int
    conversation_id: int


ToolHandler = Callable[[ToolContext, Any], Awaitable[dict[str, Any]]]


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: ToolHandler


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool zaten kayıtlı: {tool.name}")
        self._tools[tool.name] = tool

    def to_gemini_tool(
        self, extra_declarations: list[types.FunctionDeclaration] | None = None
    ) -> types.Tool:
        declarations = [
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description,
                parameters_json_schema=tool.args_model.model_json_schema(),
            )
            for tool in self._tools.values()
        ]
        if extra_declarations:
            declarations.extend(extra_declarations)
        return types.Tool(function_declarations=declarations)

    async def execute(
        self,
        name: str,
        raw_args: dict[str, Any] | None,
        ctx: ToolContext,
    ) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return {"error": f"Bilinmeyen araç: {name}"}

        try:
            validated_args = tool.args_model.model_validate(raw_args or {})
        except ValidationError as exc:
            return {"error": f"Geçersiz parametreler: {exc.errors()}"}

        try:
            return await tool.handler(ctx, validated_args)
        except Exception:
            logger.exception("Tool çalışırken beklenmeyen hata: %s", name)
            return {"error": "Araç çalıştırılırken geçici bir hata oluştu."}
