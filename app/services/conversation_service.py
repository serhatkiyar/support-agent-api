from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import ConversationNotFoundError
from ..repositories.conversation_repo import ConversationRepository
from ..schemas.schemas import (
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageCreate,
    MessageOut,
)


class ConversationService:
    def __init__(self, db: AsyncSession):
        self.conversation_repo = ConversationRepository(db)

    async def create_conversation(self, conv: ConversationCreate) -> ConversationOut:
        conv_db = await self.conversation_repo.create_conversation(
            conv.user_id, conv.context_metadata
        )
        return ConversationOut.model_validate(conv_db)

    async def get_conversation(self, conversation_id: int) -> ConversationOut:
        conv = await self.conversation_repo.get_conversation(conversation_id)
        if conv is None:
            raise ConversationNotFoundError()

        return ConversationOut.model_validate(conv)

    async def list_user_conversations(
        self, user_id: int, limit: int = 50, offset: int = 0
    ) -> list[ConversationOut]:
        user_convs = await self.conversation_repo.list_user_conversations(
            user_id, limit, offset
        )
        return [ConversationOut.model_validate(conv) for conv in user_convs]

    async def update_status(
        self, conversation_id: int, conv: ConversationUpdate
    ) -> ConversationOut:

        conv_updated = await self.conversation_repo.update_status(
            conversation_id, conv.status, conv.context_metadata
        )
        if conv_updated is None:
            raise ConversationNotFoundError()
        return ConversationOut.model_validate(conv_updated)

    async def add_message(self, message: MessageCreate) -> MessageOut:
        message_added = await self.conversation_repo.add_message(**message.model_dump())
        return MessageOut.model_validate(message_added)

    async def list_messages(
        self, conversation_id: int, limit: int = 50, offset: int = 0
    ) -> list[MessageOut]:
        messages = await self.conversation_repo.list_messages(
            conversation_id, limit, offset
        )
        return [MessageOut.model_validate(message) for message in messages]

    async def list_recent_messages(
        self, conversation_id: int, limit: int = 20
    ) -> list[MessageOut]:
        messages = await self.conversation_repo.list_recent_messages(
            conversation_id, limit
        )
        return [MessageOut.model_validate(message) for message in messages]
