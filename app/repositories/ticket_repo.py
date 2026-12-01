from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import models
from ..models.enums import Priority, TicketStatus


class TicketRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_ticket(
        self,
        conversation_id: int,
        user_id: int,
        reason: str,
        summary: str,
        priority: Priority = Priority.low,
    ) -> models.Ticket:

        db_ticket = models.Ticket(
            conversation_id=conversation_id,
            user_id=user_id,
            reason=reason,
            summary=summary,
            priority=priority.value,
        )
        self.db.add(db_ticket)
        await self.db.commit()
        await self.db.refresh(db_ticket)
        return db_ticket

    async def get_ticket(self, ticket_id: int) -> models.Ticket | None:
        stmt = select(models.Ticket).where(models.Ticket.id == ticket_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_tickets(
        self,
        status: TicketStatus | None = None,
        priority: Priority | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[models.Ticket]:
        stmt = select(models.Ticket)
        if status is not None:
            stmt = stmt.where(models.Ticket.status == status.value)
        if priority is not None:
            stmt = stmt.where(models.Ticket.priority == priority.value)

        stmt = (
            stmt.order_by(models.Ticket.created_at.desc()).limit(limit).offset(offset)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def list_user_tickets(
        self, user_id: int, limit: int = 50, offset: int = 0
    ) -> list[models.Ticket]:
        stmt = (
            select(models.Ticket)
            .where(models.Ticket.user_id == user_id)
            .order_by(models.Ticket.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def update_ticket(
        self,
        ticket_id: int,
        status: TicketStatus | None = None,
        priority: Priority | None = None,
    ) -> models.Ticket | None:
        ticket = await self.get_ticket(ticket_id)
        if ticket is None:
            return None

        if status is not None:
            ticket.status = status.value
        if priority is not None:
            ticket.priority = priority.value

        await self.db.commit()
        await self.db.refresh(ticket)
        return ticket
