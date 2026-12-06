from typing import Any

from pydantic import BaseModel, Field

from ..services.ticket_service import TicketService
from .registry import ToolContext, ToolDefinition


class GetMyTicketsArgs(BaseModel):
    limit: int = Field(
        default=10,
        ge=1,
        le=20,
        description="Listelenecek maksimum destek talebi sayısı (varsayılan 10).",
    )
    offset: int = Field(
        default=0,
        ge=0,
        description="Atlanacak kayıt sayısı; daha eski taleplere bakmak için kullanılır (varsayılan 0).",
    )


async def get_my_tickets(
    ctx: ToolContext,
    args: GetMyTicketsArgs,
) -> dict[str, Any]:
    ticket_service = TicketService(ctx.db)
    tickets = await ticket_service.list_user_tickets(
        user_id=ctx.user_id,
        limit=args.limit,
        offset=args.offset,
    )

    return {
        "count": len(tickets),
        "tickets": [
            {
                "id": ticket.id,
                "status": ticket.status.value,
                "priority": ticket.priority.value,
                "reason": ticket.reason,
                "summary": ticket.summary,
                "created_at": ticket.created_at.isoformat(),
            }
            for ticket in tickets
        ],
    }


GET_MY_TICKET_TOOL = ToolDefinition(
    name="get_my_tickets",
    description="Kullanıcının mevcut destek taleplerini (ticket) ve durumlarını listeler.",
    args_model=GetMyTicketsArgs,
    handler=get_my_tickets,
)
