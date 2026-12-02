from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.auth import require_admin
from ...core.database import get_db
from ...core.rate_limit import rate_limit
from ...schemas.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageCreate,
    MessageOut,
)
from ...services.agent_service import AgentService
from ...services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post(
    "/messages",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def add_message(
    message: MessageCreate,
    db: AsyncSession = Depends(get_db),
) -> MessageOut:
    conv_service = ConversationService(db)
    message = await conv_service.add_message(message)
    return message


@router.get("/users/{user_id}", dependencies=[Depends(require_admin)])
async def list_user_conversations(
    user_id: int, limit: int = 50, offset: int = 0, db: AsyncSession = Depends(get_db)
) -> list[ConversationOut]:
    conv_service = ConversationService(db)
    convs = await conv_service.list_user_conversations(user_id, limit, offset)
    return convs


@router.get("/{conv_id}/messages")
async def list_messages(
    conv_id: int, limit: int = 50, offset: int = 0, db: AsyncSession = Depends(get_db)
) -> list[MessageOut]:
    conv_service = ConversationService(db)
    messages = await conv_service.list_messages(conv_id, limit, offset)
    return messages


@router.get("/{conv_id}")
async def get_conv(
    conv_id: int,
    db: AsyncSession = Depends(get_db),
) -> ConversationOut:
    conv_service = ConversationService(db)
    conv = await conv_service.get_conversation(conv_id)
    return conv


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_conv(
    conv: ConversationCreate,
    db: AsyncSession = Depends(get_db),
):
    conv_service = ConversationService(db)
    conv_created = await conv_service.create_conversation(conv)
    return {
        "message": "Conversation oluşturuldu.",
        "conversation": conv_created,
    }


@router.put("/{conv_id}", dependencies=[Depends(require_admin)])
async def update_status(
    conv_id: int,
    conv: ConversationUpdate,
    db: AsyncSession = Depends(get_db),
) -> ConversationOut:
    conv_service = ConversationService(db)
    conv_updated = await conv_service.update_status(conv_id, conv)
    return conv_updated


@router.post(
    "/{conv_id}/chat",
    dependencies=[Depends(rate_limit(10, 60, scope="chat"))],
)
async def chat(
    conv_id: int,
    chat_request: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    agent_service = AgentService(db)
    return await agent_service.handle_message(
        conversation_id=conv_id, user_message=chat_request.message
    )
