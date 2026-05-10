"""Pydantic validation schemas for administrative features."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator
from typing import Any


# --- Employee Schemas ---

class EmployeeCreate(BaseModel):
    email: str = Field(..., min_length=3)
    full_name: str = Field(..., min_length=1)
    password: str = Field(..., min_length=6)
    role: str = Field("viewer")  # admin, editor, viewer
    kb_ids: Optional[List[UUID]] = Field(default_factory=list)


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    kb_ids: Optional[List[UUID]] = None


class EmployeeResponse(BaseModel):
    id: UUID
    email: str
    full_name: Optional[str] = None
    role: str
    tenant_id: UUID
    created_at: datetime
    kb_ids: List[UUID] = []

    @model_validator(mode="before")
    @classmethod
    def populate_kb_ids(cls, data: Any) -> Any:
        # Check if we are converting from an ORM model
        if hasattr(data, "knowledge_bases"):
            data.kb_ids = [kb.id for kb in data.knowledge_bases]
        elif isinstance(data, dict) and "knowledge_bases" in data:
            data["kb_ids"] = [kb.id if hasattr(kb, "id") else kb for kb in data["knowledge_bases"]]
        return data

    class Config:
        from_attributes = True


# --- Knowledge Base Schemas ---

class KnowledgeBaseCreate(BaseModel):
    name: str = Field(..., min_length=1)
    description: Optional[str] = None


class KnowledgeBaseResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str] = None
    tenant_id: UUID
    created_at: datetime
    document_count: int = 0
    user_count: int = 0
    user_ids: List[UUID] = []

    class Config:
        from_attributes = True


class AssignUsersRequest(BaseModel):
    user_ids: List[UUID]
