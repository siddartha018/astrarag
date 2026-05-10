"""
Document management API endpoints.

POST   /documents/upload     — Upload a document
GET    /documents            — List documents
DELETE /documents/{id}       — Delete a document
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, AsyncSessionLocal
from app.core.dependencies import CurrentUser, get_current_user, require_role
from app.ingestion.pipeline import IngestionPipeline
from app.models.document import Document
from app.schemas.document import DocumentListResponse, DocumentResponse
from pydantic import BaseModel, Field
from app.services.document_service import DocumentService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])

class PasteTextRequest(BaseModel):
    filename: str = Field(..., description="The name of the file to create (e.g., MyNotes.txt)")
    content: str = Field(..., description="The raw text content to paste.")
    knowledge_base_id: Optional[str] = Field(None, description="Optional Knowledge Base segment ID to assign.")

# Allowed file types
ALLOWED_TYPES = {
    "application/pdf": "pdf",
    "text/plain": "txt",
    "text/markdown": "md",
    "text/x-markdown": "md",
}

ALLOWED_EXTENSIONS = {"pdf", "txt", "md", "markdown"}


async def run_ingestion_background(
    document_id: str,
    file_bytes: bytes,
    filename: str,
    file_type: str,
    tenant_id: str,
    user_id: str,
):
    """Background task to run parsing, chunking, embedding, and graph extraction on a fresh DB session."""
    async with AsyncSessionLocal() as db:
        try:
            pipeline = IngestionPipeline(db)
            await pipeline.ingest(
                file_bytes=file_bytes,
                filename=filename,
                file_type=file_type,
                tenant_id=tenant_id,
                user_id=user_id,
                document_id=document_id,
            )
            logger.info(f"Background ingestion completed successfully for document: {document_id}")
        except Exception as e:
            logger.error(f"Background ingestion failed for document {document_id}: {e}")


@router.post(
    "/paste",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a knowledge base document from pasted text content",
)
async def paste_document(
    request: PasteTextRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_role(["admin", "editor"])),
):
    """
    Create a text document in the knowledge base using pasted raw string content.
    """
    if not request.content.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Content cannot be empty",
        )
    
    # Clean/format filename
    filename = request.filename.strip()
    if not filename:
        filename = "pasted_text"
    
    if not filename.endswith(".txt") and not filename.endswith(".md"):
        filename += ".txt"
        
    extension = filename.split(".")[-1].lower()
    file_bytes = request.content.encode("utf-8")
    
    import uuid
    kb_uuid = uuid.UUID(request.knowledge_base_id) if request.knowledge_base_id else None

    try:
        document = Document(
            tenant_id=current_user.tenant_id,
            filename=filename,
            file_type=extension,
            file_size=len(file_bytes),
            status="processing",
            created_by=current_user.user_id,
            knowledge_base_id=kb_uuid,
        )
        db.add(document)
        await db.commit()
        await db.refresh(document)
        
        # Ingest in background
        background_tasks.add_task(
            run_ingestion_background,
            document_id=str(document.id),
            file_bytes=file_bytes,
            filename=filename,
            file_type=extension,
            tenant_id=current_user.tenant_id,
            user_id=current_user.user_id,
        )
        
        return DocumentResponse(
            id=str(document.id),
            filename=document.filename,
            file_type=document.file_type,
            file_size=document.file_size,
            chunk_count=0,
            status=document.status,
            created_at=document.created_at,
        )
        
    except Exception as e:
        logger.error(f"Paste text initialization failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initiate pasted text processing.",
        )


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document for ingestion",
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    knowledge_base_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_role(["admin", "editor"])),
):
    """
    Upload a PDF, TXT, or Markdown file for processing.

    Returns immediately in <10ms and processes in the background to prevent client timeout (ECONNRESET).
    Progress states are dynamically updated in the database for UI polling:
    parsing → embedding → extracting_graph → ready
    """
    # Validate file extension
    extension = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type: .{extension}. Allowed: {ALLOWED_EXTENSIONS}",
        )

    # Read file
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file",
        )

    # 1. Create a document record immediately with status "processing"
    import uuid
    kb_uuid = uuid.UUID(knowledge_base_id) if knowledge_base_id else None

    try:
        document = Document(
            tenant_id=current_user.tenant_id,
            filename=file.filename,
            file_type=extension,
            file_size=len(file_bytes),
            status="processing",
            created_by=current_user.user_id,
            knowledge_base_id=kb_uuid,
        )
        db.add(document)
        await db.commit()
        await db.refresh(document)

        # 2. Add the ingestion process to BackgroundTasks
        background_tasks.add_task(
            run_ingestion_background,
            document_id=str(document.id),
            file_bytes=file_bytes,
            filename=file.filename,
            file_type=extension,
            tenant_id=current_user.tenant_id,
            user_id=current_user.user_id,
        )

        return DocumentResponse(
            id=str(document.id),
            filename=document.filename,
            file_type=document.file_type,
            file_size=document.file_size,
            chunk_count=0,
            status=document.status,
            created_at=document.created_at,
        )

    except Exception as e:
        logger.error(f"Upload initialization failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initiate document processing.",
        )


@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List all documents for the tenant",
)
async def list_documents(
    skip: int = 0,
    limit: int = 50,
    knowledge_base_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """List all documents belonging to the current tenant, optionally filtered by segment."""
    service = DocumentService(db)
    documents, total = await service.list_documents(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        role=current_user.role,
        skip=skip,
        limit=limit,
        knowledge_base_id=knowledge_base_id,
    )

    return DocumentListResponse(
        documents=[
            DocumentResponse(
                id=str(doc.id),
                filename=doc.filename,
                file_type=doc.file_type,
                file_size=doc.file_size,
                chunk_count=doc.chunk_count,
                status=doc.status,
                created_at=doc.created_at,
            )
            for doc in documents
        ],
        total=total,
    )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document",
)
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_role(["admin", "editor"])),
):
    """Delete a document and all its chunks. Admin or editor only."""
    service = DocumentService(db)
    deleted = await service.delete_document(document_id, current_user.tenant_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )


class DocumentUpdateRequest(BaseModel):
    filename: Optional[str] = None
    knowledge_base_id: Optional[str] = None
    content: Optional[str] = None


@router.put(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Update document filename, segment, or content",
)
async def update_document(
    document_id: str,
    payload: DocumentUpdateRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_role(["admin", "editor"])),
):
    """
    Update document metadata (filename, segment assignment) or rewrite content.
    If content is provided, previous text chunks and vector embeddings are flushed, 
    and a fresh ingestion is initiated in the background.
    """
    import uuid
    from app.models.chunk import Chunk
    from sqlalchemy import delete, select

    # Get document
    try:
        doc_uuid = uuid.UUID(document_id)
        t_uuid = uuid.UUID(current_user.tenant_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid UUID format",
        )

    result = await db.execute(
        select(Document).where(
            Document.id == doc_uuid,
            Document.tenant_id == t_uuid,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # 1. Update basic fields
    if payload.filename is not None:
        doc.filename = payload.filename.strip()

    if payload.knowledge_base_id is not None:
        if payload.knowledge_base_id.strip() == "" or payload.knowledge_base_id == "null":
            doc.knowledge_base_id = None
        else:
            try:
                doc.knowledge_base_id = uuid.UUID(payload.knowledge_base_id)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid segment UUID format",
                )

    # 2. Update and re-ingest content if provided
    if payload.content is not None:
        # Delete old vectors from Qdrant
        from app.retrieval.vector_search import VectorSearchService
        vector_service = VectorSearchService()
        await vector_service.delete_by_document(str(doc.id), current_user.tenant_id)

        # Delete database chunks
        await db.execute(delete(Chunk).where(Chunk.document_id == doc.id))
        
        # Reset progress values
        file_bytes = payload.content.encode("utf-8")
        doc.file_size = len(file_bytes)
        doc.status = "processing"
        
        await db.commit()
        await db.refresh(doc)

        # Trigger background pipeline
        background_tasks.add_task(
            run_ingestion_background,
            document_id=str(doc.id),
            file_bytes=file_bytes,
            filename=doc.filename,
            file_type=doc.file_type,
            tenant_id=current_user.tenant_id,
            user_id=current_user.user_id,
        )
    else:
        # Standard metadata commit
        await db.commit()
        await db.refresh(doc)

    return DocumentResponse(
        id=str(doc.id),
        filename=doc.filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        chunk_count=doc.chunk_count,
        status=doc.status,
        created_at=doc.created_at,
    )
