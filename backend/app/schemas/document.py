"""Pydantic schemas for document endpoints."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class DocumentResponse(BaseModel):
    """Document metadata response."""
    id: str
    filename: str
    file_type: str
    file_size: Optional[int]
    chunk_count: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    """List of documents."""
    documents: List[DocumentResponse]
    total: int
