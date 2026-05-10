"""
Administrative endpoints for managing employees and Knowledge Base permissions.
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import CurrentUser, get_current_user, require_role
from app.core.security import hash_password
from app.models.user import User
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase, user_kb_permissions
from app.schemas.admin import (
    AssignUsersRequest,
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["Administration"])


# =====================================================================
# 👥 EMPLOYEE DIRECTORY OPERATIONS (Admin Only)
# =====================================================================

@router.get(
    "/employees",
    response_model=List[EmployeeResponse],
    dependencies=[Depends(require_role(["admin"]))],
)
async def list_employees(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all employees belonging to the current organization/tenant."""
    result = await db.execute(
        select(User)
        .where(User.tenant_id == current_user.tenant_id)
        .options(selectinload(User.knowledge_bases))
        .order_by(User.created_at.desc())
    )
    users = result.scalars().all()
    return users


@router.post(
    "/employees",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(["admin"]))],
)
async def invite_employee(
    payload: EmployeeCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Register/Invite a new employee into the organization."""
    # Check if user already exists
    existing_result = await db.execute(select(User).where(User.email == payload.email))
    if existing_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists."
        )

    # Fetch requested Knowledge Bases inside the same organization
    kb_instances = []
    if payload.kb_ids:
        kbs_result = await db.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id.in_(payload.kb_ids),
                KnowledgeBase.tenant_id == current_user.tenant_id
            )
        )
        kb_instances = kbs_result.scalars().all()

    # Securely hash password and create user scoped to tenant_id
    new_employee = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
        tenant_id=UUID(current_user.tenant_id),
        knowledge_bases=kb_instances,
    )

    db.add(new_employee)
    await db.commit()
    await db.refresh(new_employee)

    return new_employee


@router.put(
    "/employees/{employee_id}",
    response_model=EmployeeResponse,
    dependencies=[Depends(require_role(["admin"]))],
)
async def update_employee(
    employee_id: UUID,
    payload: EmployeeUpdate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update employee details (role, full name, or assigned KB segments) inside the tenant boundary."""
    result = await db.execute(
        select(User)
        .where(User.id == employee_id, User.tenant_id == current_user.tenant_id)
        .options(selectinload(User.knowledge_bases))
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found in this organization."
        )

    if payload.full_name is not None:
        employee.full_name = payload.full_name
    if payload.role is not None:
        employee.role = payload.role
    if payload.kb_ids is not None:
        kb_instances = []
        if payload.kb_ids:
            kbs_result = await db.execute(
                select(KnowledgeBase).where(
                    KnowledgeBase.id.in_(payload.kb_ids),
                    KnowledgeBase.tenant_id == current_user.tenant_id
                )
            )
            kb_instances = kbs_result.scalars().all()
        employee.knowledge_bases = kb_instances

    await db.commit()
    await db.refresh(employee)
    return employee


@router.delete(
    "/employees/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(["admin"]))],
)
async def delete_employee(
    employee_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke employee access and delete their record from the organization."""
    # Prevent self-deletion
    if str(employee_id) == current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot delete their own profile."
        )

    result = await db.execute(
        select(User).where(User.id == employee_id, User.tenant_id == current_user.tenant_id)
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found in this organization."
        )

    await db.delete(employee)
    await db.commit()
    return


# =====================================================================
# 📂 KNOWLEDGE BASE OPERATIONS (Admin / Reader / Editor)
# =====================================================================

@router.get("/knowledge-bases", response_model=List[KnowledgeBaseResponse])
async def list_knowledge_bases(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all knowledge bases visible to the user (Admins see all; employees see only assigned ones)."""
    if current_user.role == "admin":
        # Admins can list and govern all KBs inside their tenant
        result = await db.execute(
            select(KnowledgeBase)
            .where(KnowledgeBase.tenant_id == current_user.tenant_id)
            .options(selectinload(KnowledgeBase.users), selectinload(KnowledgeBase.documents))
            .order_by(KnowledgeBase.created_at.desc())
        )
    else:
        # Non-admins can only see KB segments they have explicitly been assigned to
        result = await db.execute(
            select(KnowledgeBase)
            .join(KnowledgeBase.users)
            .where(
                KnowledgeBase.tenant_id == current_user.tenant_id,
                User.id == current_user.user_id
            )
            .options(selectinload(KnowledgeBase.users), selectinload(KnowledgeBase.documents))
            .order_by(KnowledgeBase.created_at.desc())
        )

    kbs = result.scalars().all()

    # Format the metrics counts (user_count, document_count)
    response_list = []
    for kb in kbs:
        response_list.append(
            KnowledgeBaseResponse(
                id=kb.id,
                name=kb.name,
                description=kb.description,
                tenant_id=kb.tenant_id,
                created_at=kb.created_at,
                document_count=len(kb.documents),
                user_count=len(kb.users),
                user_ids=[u.id for u in kb.users],
            )
        )

    return response_list


@router.post(
    "/knowledge-bases",
    response_model=KnowledgeBaseResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(["admin", "editor"]))],
)
async def create_knowledge_base(
    payload: KnowledgeBaseCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new logical Knowledge Base folder/segment within the tenant."""
    new_kb = KnowledgeBase(
        name=payload.name,
        description=payload.description,
        tenant_id=UUID(current_user.tenant_id),
    )

    db.add(new_kb)
    await db.commit()
    await db.refresh(new_kb)

    return KnowledgeBaseResponse(
        id=new_kb.id,
        name=new_kb.name,
        description=new_kb.description,
        tenant_id=new_kb.tenant_id,
        created_at=new_kb.created_at,
        document_count=0,
        user_count=0,
    )


@router.post(
    "/knowledge-bases/{kb_id}/assign-users",
    dependencies=[Depends(require_role(["admin"]))],
)
async def assign_users_to_kb(
    kb_id: UUID,
    payload: AssignUsersRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Grant specific employees access permission to a Knowledge Base segment (Admin Only)."""
    # Fetch target Knowledge Base inside tenant
    kb_result = await db.execute(
        select(KnowledgeBase)
        .where(KnowledgeBase.id == kb_id, KnowledgeBase.tenant_id == current_user.tenant_id)
        .options(selectinload(KnowledgeBase.users))
    )
    kb = kb_result.scalar_one_or_none()
    if not kb:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge Base not found in this organization."
        )

    # Fetch users that belong to this tenant and are present in user_ids list
    users_result = await db.execute(
        select(User).where(User.id.in_(payload.user_ids), User.tenant_id == current_user.tenant_id)
    )
    permitted_users = users_result.scalars().all()

    # Re-bind association lists
    kb.users = permitted_users
    await db.commit()

    return {"status": "success", "message": f"Successfully mapped {len(permitted_users)} employees to knowledge base segment."}


@router.delete(
    "/knowledge-bases/{kb_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(["admin"]))],
)
async def delete_knowledge_base(
    kb_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a Knowledge Base segment and break its document associations (Admin Only)."""
    result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.tenant_id == current_user.tenant_id)
    )
    kb = result.scalar_one_or_none()
    if not kb:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge Base not found in this organization."
        )

    await db.delete(kb)
    await db.commit()
    return
