from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import TicketNotFoundError
from ..models.enums import Priority, TicketStatus
from ..repositories.ticket_repo import TicketRepository
from ..schemas.schemas import TicketOut


class TicketService:
    def __init__(
        self,
        db: AsyncSession,
    ):
        self.ticket_repo = TicketRepository(db)

    async def create_ticket(
        self,
        conversation_id: int,
        user_id: int,
        reason: str,
        summary: str,
        priority: Priority = Priority.low,
    ) -> TicketOut:

        ticket = await self.ticket_repo.create_ticket(
            conversation_id, user_id, reason, summary, priority
        )
        return TicketOut.model_validate(ticket)

    async def get_ticket(self, ticket_id: int) -> TicketOut:
        ticket = await self.ticket_repo.get_ticket(ticket_id)
        if ticket is None:
            raise TicketNotFoundError()
        return TicketOut.model_validate(ticket)

    async def list_tickets(
        self,
        status: TicketStatus | None = None,
        priority: Priority | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[TicketOut]:
        tickets = await self.ticket_repo.list_tickets(status, priority, limit, offset)
        return [TicketOut.model_validate(ticket) for ticket in tickets]

    async def list_user_tickets(
        self, user_id: int, limit: int = 50, offset: int = 0
    ) -> list[TicketOut]:
        tickets = await self.ticket_repo.list_user_tickets(user_id, limit, offset)
        return [TicketOut.model_validate(ticket) for ticket in tickets]

    async def update_ticket(
        self,
        ticket_id: int,
        status: TicketStatus | None = None,
        priority: Priority | None = None,
    ) -> TicketOut:
        ticket = await self.ticket_repo.update_ticket(ticket_id, status, priority)
        if ticket is None:
            raise TicketNotFoundError()
        return TicketOut.model_validate(ticket)
