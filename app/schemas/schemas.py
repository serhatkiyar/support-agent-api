from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from ..models.enums import ConvStatus, Priority, Role, TicketStatus


class UserBase(BaseModel):
    name: str
    email: EmailStr


class UserCreate(UserBase):
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, password: str):
        if len(password) < 8:
            raise ValueError("Şifre en az 8 karakterli olmalıdır.")
        if not any(char.isupper() for char in password):
            raise ValueError("Şifre en az bir büyük harf içermelidir.")
        if not any(char.isdigit() for char in password):
            raise ValueError("Şifre en az bir rakam içermelidir.")
        return password


class UserOut(UserBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ConversationBase(BaseModel):
    context_metadata: dict | None = None


class ConversationCreate(ConversationBase):
    user_id: int


class ConversationUpdate(ConversationBase):
    status: ConvStatus


class ConversationOut(ConversationCreate):
    id: int
    status: ConvStatus
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class MessageCreate(BaseModel):
    conversation_id: int
    role: Role
    content: str
    token_usage: int | None = None
    latency_ms: float | None = None
    confidence_score: float | None = None


class MessageOut(MessageCreate):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class KnowledgeDocumentCreate(BaseModel):
    title: str
    source_type: str


class KnowledgeDocumentOut(KnowledgeDocumentCreate):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DocumentChunkBase(BaseModel):
    document_id: int
    content: str
    chunk_index: int


class DocumentChunkCreate(DocumentChunkBase):
    pass


class DocumentChunkOut(DocumentChunkBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class TicketCreate(BaseModel):
    conversation_id: int
    user_id: int
    reason: str
    summary: str


class TicketOut(TicketCreate):
    id: int
    priority: Priority
    status: TicketStatus
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TicketUpdate(BaseModel):
    status: TicketStatus | None = None
    priority: Priority | None = None


class AgentDecision(BaseModel):
    reply: str = Field(description="Müşteriye gönderilecek Türkçe yanıt.")
    confidence_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Yanıtın bilgi bankası bağlamına ne kadar dayandığına dair 0.0 ile 1.0 arası güven skoru.",
    )
    next_status: ConvStatus = Field(
        description=(
            "Konuşmanın yeni durumu: "
            "ACTIVE (sohbet devam ediyor), "
            "WAITING_CONFIRMATION (çözüm sunuldu, müşteri onayı bekleniyor), "
            "RESOLVED (müşteri sorunun çözüldüğünü onayladı), "
            "ESCALATED (destek ekibine aktarıldı)"
        )
    )
    requires_knowledge_base: bool = Field(
        description="Mesajı doğru yanıtlamak için kurum dokümanlarından/kurallarından bilgi gerekip gerekmediği (selamlama, teşekkür gibi sohbetlerde False)."
    )
    ticket_reason: str | None = Field(
        default=None,
        description="Yalnızca next_status ESCALATED ise doldurulur, aksi halde null: aktarma sebebi.",
    )
    ticket_summary: str | None = Field(
        default=None,
        description="Yalnızca next_status ESCALATED ise doldurulur, aksi halde null: destek ekibi için 1-2 cümlelik özet.",
    )
    ticket_priority: Priority | None = Field(
        default=None,
        description="Yalnızca next_status ESCALATED ise doldurulur, aksi halde null: talebin önceliği.",
    )


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    reply: str
    status: ConvStatus
    confidence_score: float = Field(ge=0.0, le=1.0)
    latency_ms: float
    token_usage: int | None = None
    ticket: TicketOut | None = None


class DocumentIngestRequest(KnowledgeDocumentCreate):
    content: str = Field(..., min_length=10)


class DocumentIngestOut(BaseModel):
    document: KnowledgeDocumentOut
    chunk_count: int
