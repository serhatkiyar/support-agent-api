from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.auth import require_admin
from ...core.database import get_db
from ...schemas.schemas import (
    DocumentChunkCreate,
    DocumentChunkOut,
    DocumentIngestOut,
    DocumentIngestRequest,
    KnowledgeDocumentCreate,
    KnowledgeDocumentOut,
)
from ...services.knowledge_service import KnowledgeService

router = APIRouter(
    prefix="/documents", tags=["Documents"], dependencies=[Depends(require_admin)]
)


@router.get("/")
async def list_documents(
    db: AsyncSession = Depends(get_db),
    limit: int = 50,
    offset: int = 0,
) -> list[KnowledgeDocumentOut]:
    knowledge_service = KnowledgeService(db)
    documents = await knowledge_service.list_documents(limit=limit, offset=offset)
    return documents


@router.get("/search")
async def search(
    query_text: str,
    limit: int = 5,
    rrf_k: int = 60,
    db: AsyncSession = Depends(get_db),
) -> list[DocumentChunkOut]:
    knowledge_service = KnowledgeService(db)
    results = await knowledge_service.search(
        query_text=query_text,
        limit=limit,
        rrf_k=rrf_k,
    )
    return results


@router.get("/{document_id}")
async def get_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
) -> KnowledgeDocumentOut:
    knowledge_service = KnowledgeService(db)
    return await knowledge_service.get_document(document_id)


@router.post("/document", status_code=status.HTTP_201_CREATED)
async def add_document(
    document: KnowledgeDocumentCreate, db: AsyncSession = Depends(get_db)
):
    knowledge_service = KnowledgeService(db)
    document_db = await knowledge_service.add_document(document)
    return {
        "message": "Döküman ekleme işlemi başarılı",
        "document": KnowledgeDocumentOut.model_validate(document_db),
    }


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: int, db: AsyncSession = Depends(get_db)):
    knowledge_service = KnowledgeService(db)
    await knowledge_service.delete_document(document_id)


@router.post("/chunk", status_code=status.HTTP_201_CREATED)
async def add_chunks(chunk: DocumentChunkCreate, db: AsyncSession = Depends(get_db)):
    knowledge_service = KnowledgeService(db)
    chunk_db = await knowledge_service.add_chunks(chunk)
    return {
        "message": "Chunk ekleme işlemi başarılı",
        "chunk": DocumentChunkOut.model_validate(chunk_db),
    }


@router.post("/ingest", status_code=status.HTTP_201_CREATED)
async def ingest_document(
    payload: DocumentIngestRequest,
    db: AsyncSession = Depends(get_db),
) -> DocumentIngestOut:
    knowledge_service = KnowledgeService(db)
    return await knowledge_service.ingest_document(payload=payload)
