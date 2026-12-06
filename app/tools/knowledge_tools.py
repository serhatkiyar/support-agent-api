from typing import Any

from pydantic import BaseModel, Field

from ..services.knowledge_service import KnowledgeService
from .registry import ToolContext, ToolDefinition


class SearchKnowledgeArgs(BaseModel):
    query: str = Field(
        min_length=2,
        description="Bilgi bankasında aranacak net Türkçe soru veya anahtar kelimeler.",
    )
    limit: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Döndürülecek maksimum sonuç sayısı (varsayılan 5).",
    )


async def search_knowledge_base(
    ctx: ToolContext,
    args: SearchKnowledgeArgs,
) -> dict[str, Any]:
    knowledge_service = KnowledgeService(ctx.db)
    chunks = await knowledge_service.search(
        query_text=args.query,
        limit=args.limit,
    )
    return {
        "found": len(chunks),
        "chunks": [chunk.content for chunk in chunks],
    }


SEARCH_KNOWLEDGE_TOOL = ToolDefinition(
    name="search_knowledge_base",
    description=(
        "Etudya kuralları, paketler, iptal/iade şartları ve sık sorulan sorular için "
        "bilgi bankasında arama yapar. Selamlama veya teşekkür gibi basit sohbetlerde çağırma."
    ),
    args_model=SearchKnowledgeArgs,
    handler=search_knowledge_base,
)
