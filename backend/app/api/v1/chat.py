"""
Chat API endpoints.

POST /chat/query                   — Send a query, get RAG response
GET  /chat/history                 — List conversations
GET  /chat/{conversation_id}       — Get conversation messages
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.core.database import get_db
from app.core.dependencies import CurrentUser, get_current_user
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationListResponse,
    ConversationResponse,
    MessageResponse,
)
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "/query",
    response_model=ChatResponse,
    summary="Send a query to the AI assistant",
)
async def chat_query(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Process a user query through the RAG pipeline.

    Returns an answer with citations from retrieved documents
    and execution trace data for observability.
    """
    try:
        chat_service = ChatService(db)
        return await chat_service.query(
            query=request.query,
            tenant_id=current_user.tenant_id,
            user_id=current_user.user_id,
            conversation_id=request.conversation_id,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query processing failed: {str(e)}",
        )


@router.post(
    "/stream",
    summary="Send a query and stream the response via SSE",
)
async def chat_stream(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Process a user query through the Multi-Agent RAG pipeline and
    stream tokens, citations, and execution traces in real-time.
    """
    try:
        chat_service = ChatService(db)
        generator = chat_service.query_stream(
            query=request.query,
            tenant_id=current_user.tenant_id,
            user_id=current_user.user_id,
            conversation_id=request.conversation_id,
        )
        return EventSourceResponse(generator)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Streaming query failed: {str(e)}",
        )


@router.get(
    "/history",
    response_model=ConversationListResponse,
    summary="List conversation history",
)
async def chat_history(
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """List all conversations for the current user."""
    chat_service = ChatService(db)
    conversations = await chat_service.get_conversations(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
    )

    return ConversationListResponse(
        conversations=[
            ConversationResponse(
                id=str(conv.id),
                title=conv.title,
                created_at=conv.created_at,
            )
            for conv in conversations
        ],
        total=len(conversations),
    )


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
    summary="Get conversation messages",
)
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Get all messages in a conversation."""
    chat_service = ChatService(db)
    messages = await chat_service.get_conversation_messages(
        conversation_id=conversation_id,
        tenant_id=current_user.tenant_id,
    )

    if not messages:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    return ConversationResponse(
        id=conversation_id,
        title=None,
        created_at=messages[0].created_at if messages else None,
        messages=[
            MessageResponse(
                id=str(msg.id),
                role=msg.role,
                content=msg.content,
                citations=msg.citations or [],
                trace=msg.trace or {},
                created_at=msg.created_at,
            )
            for msg in messages
        ],
    )
