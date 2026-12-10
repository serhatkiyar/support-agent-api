from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from google.genai import types
from pydantic import BaseModel, Field

from app.models.enums import ConvStatus, Role
from app.schemas.schemas import MessageOut
from app.services import llm_service
from app.services.llm_service import (
    MAX_TOOL_ROUNDS,
    SUBMIT_DECISION_NAME,
    LLMService,
    _build_contents,
)
from app.tools import ToolContext, ToolDefinition, ToolRegistry, build_default_registry


class _EchoArgs(BaseModel):
    text: str = Field(min_length=2)


def _make_ctx() -> ToolContext:
    return ToolContext(db=AsyncMock(), user_id=42, conversation_id=7)


def _make_gemini_response(
    calls: list[tuple[str, dict]],
    total_tokens: int = 100,
) -> MagicMock:
    fn_calls = []
    parts = []
    for name, args in calls:
        fc = MagicMock()
        fc.name = name
        fc.args = args
        fn_calls.append(fc)
        parts.append(types.Part(function_call=types.FunctionCall(name=name, args=args)))

    candidate = MagicMock()
    candidate.content = types.Content(role="model", parts=parts)

    usage = MagicMock()
    usage.total_token_count = total_tokens

    resp = MagicMock()
    resp.function_calls = fn_calls
    resp.candidates = [candidate]
    resp.usage_metadata = usage
    return resp


async def test_registry_executes_valid_tool_and_injects_context():
    registry = ToolRegistry()

    async def echo_handler(ctx: ToolContext, args: _EchoArgs) -> dict:
        return {"user_id": ctx.user_id, "echo": args.text}

    registry.register(
        ToolDefinition(
            name="echo",
            description="Echo test tool",
            args_model=_EchoArgs,
            handler=echo_handler,
        )
    )

    result = await registry.execute("echo", {"text": "merhaba"}, _make_ctx())
    assert result == {"user_id": 42, "echo": "merhaba"}


async def test_registry_rejects_duplicate_tool_name():
    registry = ToolRegistry()

    async def noop(ctx: ToolContext, args: _EchoArgs) -> dict:
        return {}

    tool = ToolDefinition(
        name="echo",
        description="Echo",
        args_model=_EchoArgs,
        handler=noop,
    )
    registry.register(tool)

    with pytest.raises(ValueError, match="zaten kayıtlı"):
        registry.register(tool)


async def test_registry_returns_error_for_unknown_tool():
    registry = ToolRegistry()
    result = await registry.execute("nonexistent", {}, _make_ctx())
    assert "error" in result
    assert "Bilinmeyen araç" in result["error"]


async def test_registry_returns_error_on_invalid_args():
    registry = ToolRegistry()

    async def noop(ctx: ToolContext, args: _EchoArgs) -> dict:
        return {}

    registry.register(
        ToolDefinition(
            name="echo",
            description="Echo",
            args_model=_EchoArgs,
            handler=noop,
        )
    )

    result = await registry.execute("echo", {"text": "a"}, _make_ctx())
    assert "error" in result
    assert "Geçersiz parametreler" in result["error"]


async def test_registry_catches_handler_exception():
    registry = ToolRegistry()

    async def broken_handler(ctx: ToolContext, args: _EchoArgs) -> dict:
        raise RuntimeError("DB down")

    registry.register(
        ToolDefinition(
            name="broken",
            description="Broken",
            args_model=_EchoArgs,
            handler=broken_handler,
        )
    )

    result = await registry.execute("broken", {"text": "test"}, _make_ctx())
    assert result == {"error": "Araç çalıştırılırken geçici bir hata oluştu."}


def test_default_registry_registers_builtin_tools():
    registry = build_default_registry()
    gemini_tool = registry.to_gemini_tool()
    names = [decl.name for decl in gemini_tool.function_declarations]
    assert "search_knowledge_base" in names
    assert "get_my_tickets" in names


def test_build_contents_maps_roles_and_merges_consecutive_turns():
    now = datetime.now(timezone.utc)
    history = [
        MessageOut(
            id=1, conversation_id=7, role=Role.user, content="Merhaba", created_at=now
        ),
        MessageOut(
            id=2,
            conversation_id=7,
            role=Role.assistant,
            content="Selam! Nasıl yardımcı olabilirim?",
            created_at=now,
        ),
        MessageOut(
            id=3,
            conversation_id=7,
            role=Role.user,
            content="İlk soru",
            created_at=now,
        ),
    ]

    contents = _build_contents(history, "İkinci mesaj")

    assert [c.role for c in contents] == ["user", "model", "user"]
    assert [p.text for p in contents[-1].parts] == ["İlk soru", "İkinci mesaj"]


async def test_llm_service_single_turn_submit_decision():
    decision_args = {
        "reply": "Merhaba! Size nasıl yardımcı olabilirim?",
        "confidence_score": 0.98,
        "next_status": "ACTIVE",
        "requires_knowledge_base": False,
    }
    mock_generate = AsyncMock(
        return_value=_make_gemini_response(
            [(SUBMIT_DECISION_NAME, decision_args)], total_tokens=150
        )
    )

    service = LLMService(registry=ToolRegistry())
    with patch.object(
        llm_service.client.aio.models, "generate_content", mock_generate
    ):
        result = await service.generate_decision(
            user_message="Merhaba",
            history=[],
            current_status=ConvStatus.active,
            tool_ctx=_make_ctx(),
        )

    assert mock_generate.await_count == 1
    assert result.decision.reply == decision_args["reply"]
    assert result.decision.next_status == ConvStatus.active
    assert result.token_usage == 150


async def test_llm_service_executes_tool_then_submits_decision():
    registry = ToolRegistry()
    handler = AsyncMock(return_value={"echo": "selam"})
    registry.register(
        ToolDefinition(
            name="echo",
            description="Echo",
            args_model=_EchoArgs,
            handler=handler,
        )
    )

    turn_1 = _make_gemini_response([("echo", {"text": "selam"})], total_tokens=120)
    turn_2 = _make_gemini_response(
        [
            (
                SUBMIT_DECISION_NAME,
                {
                    "reply": "Echo sonucu: selam",
                    "confidence_score": 0.95,
                    "next_status": "ACTIVE",
                    "requires_knowledge_base": False,
                },
            )
        ],
        total_tokens=180,
    )
    mock_generate = AsyncMock(side_effect=[turn_1, turn_2])

    service = LLMService(registry=registry)
    with patch.object(
        llm_service.client.aio.models, "generate_content", mock_generate
    ):
        result = await service.generate_decision(
            user_message="Echo yap",
            history=[],
            current_status=ConvStatus.active,
            tool_ctx=_make_ctx(),
        )

    assert mock_generate.await_count == 2
    handler.assert_awaited_once()
    assert result.decision.reply == "Echo sonucu: selam"
    assert result.token_usage == 300


async def test_llm_service_forces_submit_decision_after_max_rounds():
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name="echo",
            description="Echo",
            args_model=_EchoArgs,
            handler=AsyncMock(return_value={"echo": "loop"}),
        )
    )

    loop_turn = _make_gemini_response([("echo", {"text": "loop"})], total_tokens=50)
    final_turn = _make_gemini_response(
        [
            (
                SUBMIT_DECISION_NAME,
                {
                    "reply": "İşlemi tamamlayamadım, destek ekibimize aktardım.",
                    "confidence_score": 0.2,
                    "next_status": "ESCALATED",
                    "requires_knowledge_base": True,
                    "ticket_reason": "Maksimum araç turu",
                    "ticket_summary": "Özet",
                },
            )
        ],
        total_tokens=80,
    )
    mock_generate = AsyncMock(side_effect=[loop_turn] * MAX_TOOL_ROUNDS + [final_turn])

    service = LLMService(registry=registry)
    with patch.object(
        llm_service.client.aio.models, "generate_content", mock_generate
    ):
        result = await service.generate_decision(
            user_message="Döngü testi",
            history=[],
            current_status=ConvStatus.active,
            tool_ctx=_make_ctx(),
        )

    assert mock_generate.await_count == MAX_TOOL_ROUNDS + 1
    final_call_config = mock_generate.await_args_list[-1].kwargs["config"]
    assert final_call_config.tool_config.function_calling_config.allowed_function_names == [
        SUBMIT_DECISION_NAME
    ]
    assert result.decision.next_status == ConvStatus.escalated
    assert result.token_usage == 50 * MAX_TOOL_ROUNDS + 80


async def test_llm_service_falls_back_when_forced_submit_is_invalid():
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name="echo",
            description="Echo",
            args_model=_EchoArgs,
            handler=AsyncMock(return_value={"echo": "loop"}),
        )
    )

    loop_turn = _make_gemini_response([("echo", {"text": "loop"})], total_tokens=40)
    invalid_final_turn = _make_gemini_response(
        [(SUBMIT_DECISION_NAME, {"reply": "eksik alanlı karar"})],
        total_tokens=60,
    )
    mock_generate = AsyncMock(
        side_effect=[loop_turn] * MAX_TOOL_ROUNDS + [invalid_final_turn]
    )

    service = LLMService(registry=registry)
    with patch.object(
        llm_service.client.aio.models, "generate_content", mock_generate
    ):
        result = await service.generate_decision(
            user_message="Geçersiz final karar testi",
            history=[],
            current_status=ConvStatus.active,
            tool_ctx=_make_ctx(),
        )

    assert result.decision.next_status == ConvStatus.escalated
    assert result.decision.confidence_score == 0.0
    assert result.decision.ticket_summary == "Geçersiz final karar testi"
    assert result.token_usage == 40 * MAX_TOOL_ROUNDS + 60


async def test_llm_service_returns_none_token_usage_when_metadata_missing():
    response = _make_gemini_response(
        [
            (
                SUBMIT_DECISION_NAME,
                {
                    "reply": "Merhaba!",
                    "confidence_score": 1.0,
                    "next_status": "ACTIVE",
                    "requires_knowledge_base": False,
                },
            )
        ],
        total_tokens=None,
    )
    mock_generate = AsyncMock(return_value=response)

    service = LLMService(registry=ToolRegistry())
    with patch.object(
        llm_service.client.aio.models, "generate_content", mock_generate
    ):
        result = await service.generate_decision(
            user_message="Selam",
            history=[],
            current_status=ConvStatus.active,
            tool_ctx=_make_ctx(),
        )

    assert result.decision.reply == "Merhaba!"
    assert result.token_usage is None
