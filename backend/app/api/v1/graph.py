"""
Graph API endpoints — retrieve entities and relationships for visualization
and run tenant-scoped graph operations.
"""

import logging
from typing import List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import CurrentUser, get_current_user
from app.graph.neo4j_client import get_neo4j_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/graph", tags=["Graph"])


@router.get(
    "/data",
    summary="Get all graph nodes and edges for frontend visualization",
)
async def get_graph_data(
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Retrieve all nodes and edges belonging to the tenant.
    Filters visualization nodes based on the employee's assigned segments.
    Formats the output specifically for force-directed graph visualizers.
    """
    neo4j = get_neo4j_client()
    if not neo4j.available:
        return {"nodes": [], "links": []}

    try:
        from app.services.document_service import DocumentService
        doc_service = DocumentService(db)
        permitted_doc_ids = await doc_service.get_user_permitted_document_ids(
            user_id=current_user.user_id,
            tenant_id=current_user.tenant_id,
            role=current_user.role,
        )

        # 1. Fetch nodes (filtered by user's permitted documents if non-admin)
        if current_user.role != "admin":
            nodes_query = (
                "MATCH (n:Entity {tenant_id: $tenant_id}) "
                "WHERE any(doc_id IN n.document_ids WHERE doc_id IN $permitted_doc_ids) "
                "RETURN id(n) AS id, n.name AS name, n.type AS label, n.description AS description"
            )
            nodes_records = await neo4j.run_query(
                nodes_query,
                {
                    "tenant_id": current_user.tenant_id,
                    "permitted_doc_ids": permitted_doc_ids,
                }
            )
        else:
            nodes_query = (
                "MATCH (n:Entity {tenant_id: $tenant_id}) "
                "RETURN id(n) AS id, n.name AS name, n.type AS label, n.description AS description"
            )
            nodes_records = await neo4j.run_query(
                nodes_query,
                {"tenant_id": current_user.tenant_id}
            )

        nodes = [
            {
                "id": str(record["id"]),
                "name": record["name"],
                "val": 10 if record["label"] == "ORGANIZATION" else 5,
                "label": record["label"],
                "description": record["description"],
            }
            for record in nodes_records
        ]

        # 2. Fetch relations (filtered by user's permitted documents if non-admin)
        if current_user.role != "admin":
            edges_query = (
                "MATCH (source:Entity {tenant_id: $tenant_id})-[r]->(target:Entity {tenant_id: $tenant_id}) "
                "WHERE any(doc_id IN r.document_ids WHERE doc_id IN $permitted_doc_ids) "
                "RETURN id(source) AS source, id(target) AS target, type(r) AS type, r.description AS description"
            )
            edges_records = await neo4j.run_query(
                edges_query,
                {
                    "tenant_id": current_user.tenant_id,
                    "permitted_doc_ids": permitted_doc_ids,
                }
            )
        else:
            edges_query = (
                "MATCH (source:Entity {tenant_id: $tenant_id})-[r]->(target:Entity {tenant_id: $tenant_id}) "
                "RETURN id(source) AS source, id(target) AS target, type(r) AS type, r.description AS description"
            )
            edges_records = await neo4j.run_query(
                edges_query,
                {"tenant_id": current_user.tenant_id}
            )

        links = [
            {
                "source": str(record["source"]),
                "target": str(record["target"]),
                "type": record["type"],
                "description": record["description"],
            }
            for record in edges_records
        ]

        return {"nodes": nodes, "links": links}

    except Exception as e:
        logger.error(f"Failed to fetch graph data: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve graph data: {str(e)}",
        )
