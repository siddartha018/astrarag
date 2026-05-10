"""Pydantic schemas for chat endpoints."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Request body for chat query."""
    query: str = Field(..., min_length=1, max_length=5000, description="User query")
    conversation_id: Optional[str] = Field(None, description="Existing conversation ID")


class CitationSchema(BaseModel):
    """A single citation from a retrieved document chunk."""
    document_id: str
    document_name: str
    chunk_id: str
    content: str
    score: float


class ChatResponse(BaseModel):
    """Response from chat query."""
    answer: str
    conversation_id: str
    message_id: str
    citations: List[CitationSchema] = []
    trace: dict = {}


class MessageResponse(BaseModel):
    """A single message in conversation history."""
    id: str
    role: str
    content: str
    citations: list = []
    trace: dict = {}
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationResponse(BaseModel):
    """Conversation with messages."""
    id: str
    title: Optional[str]
    created_at: datetime
    messages: List[MessageResponse] = []

    model_config = {"from_attributes": True}


class ConversationListResponse(BaseModel):
    """List of conversations."""
    conversations: List[ConversationResponse]
    total: int
