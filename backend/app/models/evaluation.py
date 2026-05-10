"""Evaluation model — stores evaluation run configurations and results."""

import uuid

from sqlalchemy import Column, String
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.database import Base
from app.models.base import TenantMixin, TimestampMixin


class Evaluation(Base, TenantMixin, TimestampMixin):
    __tablename__ = "evaluations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    config = Column(JSONB, default={})  # Evaluation parameters
    results = Column(JSONB, default={})  # Metric results
    status = Column(String(50), default="pending")  # pending / running / completed / failed

    def __repr__(self):
        return f"<Evaluation(id={self.id}, name={self.name}, status={self.status})>"
