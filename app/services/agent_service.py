from sqlalchemy.ext.asyncio import AsyncSession

from ..models.enums import ConvStatus, Priority, Role
from ..schemas.schemas import ChatResponse, ConversationUpdate, MessageCreate
from ..services.conversation_service import ConversationService
from ..services.ticket_service import TicketService
from ..tools import ToolContext
from .llm_service import LLMService


class AgentService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.llm_service = LLMService()
        self.conv_service = ConversationService(db)
        self.ticket_service = TicketService(db)

    async def handle_message(
        self, conversation_id: int, user_message: str
    ) -> ChatResponse:
        conv = await self.conv_service.get_conversation(conversation_id)
        history = await self.conv_service.list_recent_messages(
            conversation_id, limit=20
        )
        await self.conv_service.add_message(
            MessageCreate(
                conversation_id=conversation_id, role=Role.user, content=user_message
            )
        )

        tool_ctx = ToolContext(
            self.db,
            conv.user_id,
            conversation_id=conv.id,
        )
        llm_result = await self.llm_service.generate_decision(
            user_message=user_message,
            history=history,
            current_status=conv.status,
            tool_ctx=tool_ctx,
        )

        decision = llm_result.decision
        final_status = decision.next_status
        ticket = None
        reply = decision.reply

        should_escalate = decision.next_status == ConvStatus.escalated or (
            decision.requires_knowledge_base and decision.confidence_score < 0.5
        )

        if should_escalate:
            final_status = ConvStatus.escalated
            if conv.status != ConvStatus.escalated:
                ticket = await self.ticket_service.create_ticket(
                    conv.id,
                    conv.user_id,
                    decision.ticket_reason or "Düşük güven skoru nedeniyle aktarıldı.",
                    decision.ticket_summary or user_message,
                    decision.ticket_priority or Priority.medium,
                )
            reply = "Bu konuda size en doğru şekilde yardımcı olabilmemiz için talebinizi destek ekibimize aktardım."

        if conv.status != final_status:
            await self.conv_service.update_status(
                conv.id, ConversationUpdate(status=final_status)
            )
        await self.conv_service.add_message(
            MessageCreate(
                conversation_id=conv.id,
                role=Role.assistant,
                content=reply,
                token_usage=llm_result.token_usage,
                latency_ms=llm_result.latency_ms,
                confidence_score=decision.confidence_score,
            ),
        )

        return ChatResponse(
            reply=reply,
            status=final_status,
            confidence_score=decision.confidence_score,
            latency_ms=llm_result.latency_ms,
            token_usage=llm_result.token_usage,
            ticket=ticket,
        )
