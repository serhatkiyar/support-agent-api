from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.auth import require_admin
from ...core.database import get_db
from ...models.enums import Priority, TicketStatus
from ...schemas.schemas import TicketCreate, TicketOut, TicketUpdate
from ...services.ticket_service import TicketService

router = APIRouter(
    prefix="/tickets", tags=["Tickets"], dependencies=[Depends(require_admin)]
)


@router.get("/")
async def get_tickets(
    status: TicketStatus | None = None,
    priority: Priority | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[TicketOut]:
    ticket_service = TicketService(db)
    tickets = await ticket_service.list_tickets(status, priority, limit, offset)
    return tickets


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_ticket(
    ticket: TicketCreate,
    db: AsyncSession = Depends(get_db),
):
    ticket_service = TicketService(db)
    ticket = await ticket_service.create_ticket(
        ticket.conversation_id, ticket.user_id, ticket.reason, ticket.summary
    )
    return {"message": "Ticket Oluşturuldu", "Ticket": TicketOut.model_validate(ticket)}


@router.get("/users/{user_id}")
async def get_tickets_by_user(
    user_id: int, limit: int = 50, offset: int = 0, db: AsyncSession = Depends(get_db)
) -> list[TicketOut]:
    ticket_service = TicketService(db)
    tickets = await ticket_service.list_user_tickets(user_id, limit, offset)
    return tickets


@router.get("/{ticket_id}")
async def get_ticket(ticket_id: int, db: AsyncSession = Depends(get_db)) -> TicketOut:
    ticket_service = TicketService(db)
    return await ticket_service.get_ticket(ticket_id)


@router.put("/{ticket_id}")
async def update_ticket(
    ticket_id: int,
    ticket: TicketUpdate,
    db: AsyncSession = Depends(get_db),
):
    ticket_service = TicketService(db)
    ticket_updated = await ticket_service.update_ticket(
        ticket_id, ticket.status, ticket.priority
    )
    return {
        "message": "Ticket Güncellendi",
        "Ticket": TicketOut.model_validate(ticket_updated),
    }
