from datetime import datetime, timezone
from unittest.mock import AsyncMock

from app.models.enums import ConvStatus, Priority, TicketStatus
from app.schemas.schemas import AgentDecision, ConversationOut, TicketOut
from app.services.agent_service import AgentService
from app.services.llm_service import LLMResult


def _make_conv(status: ConvStatus = ConvStatus.active) -> ConversationOut:
    return ConversationOut(
        id=1,
        user_id=10,
        status=status,
        context_metadata=None,
        created_at=datetime.now(timezone.utc),
    )


def _make_ticket() -> TicketOut:
    return TicketOut(
        id=99,
        conversation_id=1,
        user_id=10,
        reason="Düşük güven skoru nedeniyle aktarıldı.",
        summary="Test özeti",
        priority=Priority.medium,
        status=TicketStatus.open,
        created_at=datetime.now(timezone.utc),
    )


def _build_service(conv: ConversationOut, decision: AgentDecision) -> AgentService:
    service = AgentService(db=AsyncMock())
    service.conv_service = AsyncMock()
    service.conv_service.get_conversation.return_value = conv
    service.conv_service.list_messages.return_value = []
    service.knowledge_service = AsyncMock()
    service.knowledge_service.search.return_value = []
    service.ticket_service = AsyncMock()
    service.ticket_service.create_ticket.return_value = _make_ticket()
    service.llm_service = AsyncMock()
    service.llm_service.generate_decision.return_value = LLMResult(
        decision=decision, token_usage=250, latency_ms=120.5
    )
    return service


async def test_high_confidence_response_does_not_create_ticket():
    decision = AgentDecision(
        reply="Derse 12 saatten fazla kala ücretsiz iptal edebilirsiniz.",
        confidence_score=0.95,
        next_status=ConvStatus.active,
        requires_knowledge_base=True,
    )
    service = _build_service(_make_conv(ConvStatus.active), decision)

    res = await service.handle_message(1, "İptal şartları neler?")

    assert res.status == ConvStatus.active
    assert res.ticket is None
    assert res.reply == decision.reply
    service.ticket_service.create_ticket.assert_not_awaited()


async def test_greeting_with_low_confidence_does_not_escalate():
    decision = AgentDecision(
        reply="Merhaba! Size nasıl yardımcı olabilirim?",
        confidence_score=0.3,
        next_status=ConvStatus.active,
        requires_knowledge_base=False,
    )
    service = _build_service(_make_conv(ConvStatus.active), decision)

    res = await service.handle_message(1, "Merhaba")

    assert res.status == ConvStatus.active
    assert res.ticket is None
    service.ticket_service.create_ticket.assert_not_awaited()


async def test_low_confidence_kb_question_forces_escalation_and_safe_reply():
    decision = AgentDecision(
        reply="Emin değilim ama belki olur, temsilciye bağlanmak ister misiniz?",
        confidence_score=0.25,
        next_status=ConvStatus.active,
        requires_knowledge_base=True,
    )
    service = _build_service(_make_conv(ConvStatus.active), decision)

    res = await service.handle_message(1, "Fatura itirazı nasıl yapılır?")

    assert res.status == ConvStatus.escalated
    assert res.ticket is not None
    assert "destek ekibimize aktardım" in res.reply
    service.ticket_service.create_ticket.assert_awaited_once()
    service.conv_service.update_status.assert_awaited_once()


async def test_already_escalated_conversation_does_not_create_duplicate_ticket():
    decision = AgentDecision(
        reply="Tekrar aktarıyorum.",
        confidence_score=0.2,
        next_status=ConvStatus.escalated,
        requires_knowledge_base=True,
    )
    service = _build_service(_make_conv(ConvStatus.escalated), decision)

    res = await service.handle_message(1, "Hâlâ bekliyorum")

    assert res.status == ConvStatus.escalated
    assert res.ticket is None
    service.ticket_service.create_ticket.assert_not_awaited()
