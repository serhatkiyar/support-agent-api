from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import DocumentNotFoundError
from ..repositories.knowledge_repo import KnowledgeRepository
from ..schemas.schemas import (
    DocumentChunkCreate,
    DocumentChunkOut,
    DocumentIngestOut,
    DocumentIngestRequest,
    KnowledgeDocumentCreate,
    KnowledgeDocumentOut,
)
from ..services.embedding_service import EmbeddingService
from .chunking import chunk_text


class KnowledgeService:
    def __init__(self, db: AsyncSession):
        self.knowledge_repo = KnowledgeRepository(db)
        self.embedding_service = EmbeddingService()

    async def add_document(
        self, document: KnowledgeDocumentCreate
    ) -> KnowledgeDocumentOut:
        db_document = await self.knowledge_repo.add_document(
            title=document.title, source_type=document.source_type
        )
        return db_document

    async def add_chunks(self, document_chunk: DocumentChunkCreate) -> DocumentChunkOut:
        chunk_embedded = await self.embedding_service.get_embedding(
            text=document_chunk.content
        )
        chunk = await self.knowledge_repo.add_chunks(
            document_id=document_chunk.document_id,
            content=document_chunk.content,
            chunk_index=document_chunk.chunk_index,
            embedding=chunk_embedded,
        )

        return DocumentChunkOut.model_validate(chunk)

    async def get_document(self, document_id: int) -> KnowledgeDocumentOut:
        document = await self.knowledge_repo.get_document(document_id)
        if document is None:
            raise DocumentNotFoundError()

        return KnowledgeDocumentOut.model_validate(document)

    async def list_documents(
        self, limit: int = 50, offset: int = 0
    ) -> list[KnowledgeDocumentOut]:
        documents = await self.knowledge_repo.list_documents(limit=limit, offset=offset)

        return [KnowledgeDocumentOut.model_validate(doc) for doc in documents]

    async def delete_document(self, document_id: int) -> None:
        is_deleted = await self.knowledge_repo.delete_document(document_id)
        if not is_deleted:
            raise DocumentNotFoundError()

    async def search(
        self,
        query_text: str,
        limit: int = 5,
        rrf_k: int = 60,
    ) -> list[DocumentChunkOut]:
        query_embedding = await self.embedding_service.get_embedding(
            text=query_text, task_type="RETRIEVAL_QUERY"
        )

        chunks = await self.knowledge_repo.search(
            query_text=query_text,
            query_embedding=query_embedding,
            limit=limit,
            rrf_k=rrf_k,
        )

        return [DocumentChunkOut.model_validate(chunk) for chunk in chunks]

    async def ingest_document(
        self, payload: DocumentIngestRequest
    ) -> DocumentIngestOut:
        pieces = chunk_text(payload.content)
        doc = await self.knowledge_repo.add_document(
            title=payload.title, source_type=payload.source_type
        )
        for index, piece in enumerate(pieces):
            embedding = await self.embedding_service.get_embedding(
                piece, task_type="RETRIEVAL_DOCUMENT"
            )
            await self.knowledge_repo.add_chunks(
                document_id=doc.id,
                content=piece,
                chunk_index=index,
                embedding=embedding,
            )
        return DocumentIngestOut(
            document=KnowledgeDocumentOut.model_validate(doc),
            chunk_count=len(pieces),
        )
