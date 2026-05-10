"""
SQL Agent — translates analytical metadata questions (e.g. "how many documents did I upload?")
into secure, tenant-scoped PostgreSQL queries, executes them, and formats the output.
"""

import logging
from typing import Dict, Any, List
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm import llm_client

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Read-only schema blueprint for the Postgres Agent
DB_SCHEMA = """
TABLES:
1. tenants (id UUID PRIMARY KEY, name VARCHAR)
2. users (id UUID PRIMARY KEY, tenant_id UUID, email VARCHAR, role VARCHAR)
3. documents (id UUID PRIMARY KEY, tenant_id UUID, filename VARCHAR, file_type VARCHAR, status VARCHAR, chunk_count INTEGER, created_at TIMESTAMP)
4. chunks (id UUID PRIMARY KEY, tenant_id UUID, document_id UUID, content TEXT, chunk_index INTEGER, created_at TIMESTAMP)
5. conversations (id UUID PRIMARY KEY, tenant_id UUID, title VARCHAR, created_by UUID, created_at TIMESTAMP)
6. messages (id UUID PRIMARY KEY, tenant_id UUID, conversation_id UUID, role VARCHAR, content TEXT, created_at TIMESTAMP)

RULES:
- Every query MUST include a WHERE clause filtering by tenant_id = :tenant_id to guarantee multi-tenant security!
- ONLY write SELECT queries. NEVER write INSERT, UPDATE, DELETE, or DROP.
- Limit output results to a maximum of 50 rows.
"""


class GeneratedSQL(BaseModel):
    sql_query: str = Field(description="The complete executable SELECT SQL query.")
    explanation: str = Field(description="Short summary of what this query calculates.")


class SQLAgent:
    """Agent capable of running secure, localized metadata SQL queries against Postgres."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute_analysis(
        self,
        query: str,
        tenant_id: str,
        role: str = "admin",
        permitted_doc_ids: List[str] = None
    ) -> str:
        """Translate query to SQL, execute it within tenant scope and user permissions, and format the output."""
        import uuid
        logger.info(f"SQL Agent processing query: '{query}' for tenant: {tenant_id} (Role: {role})")

        prompt = (
            "You are an expert SQL Generator. Translate the user query into a highly optimized, "
            "read-only, tenant-isolated, and role-authorized PostgreSQL query.\n\n"
            f"DATABASE SCHEMA:\n{DB_SCHEMA}\n"
            f"TARGET TENANT_ID: '{tenant_id}'\n"
            f"USER ROLE: '{role}'\n"
        )

        # Enforce strict document limits if caller is not an admin
        if role != "admin":
            prompt += (
                f"MANDATORY PERMITTED DOCUMENT IDS: {permitted_doc_ids or []}\n"
                "SECURITY RULES FOR NON-ADMIN ROLES:\n"
                "- If the query accesses the 'documents' table, you MUST filter by: `documents.id IN :permitted_doc_ids` (or a subset)\n"
                "- If the query accesses the 'chunks' table, you MUST filter by: `chunks.document_id IN :permitted_doc_ids` (or a subset)\n"
                "- NEVER allow non-admins to count or select documents/chunks outside their MANDATORY PERMITTED DOCUMENT IDS list!\n\n"
            )

        prompt += f"USER QUERY: '{query}'"

        try:
            # 1. Generate SQL Query using Structured Outputs
            generated = await llm_client.generate_structured_output(
                prompt=prompt,
                response_schema=GeneratedSQL,
                temperature=0.0,
            )
            sql_str = generated.sql_query.strip()
            logger.info(f"Generated SQL Query: {sql_str}")

            # Safety check: enforce read-only SELECT query
            if not sql_str.lower().startswith("select"):
                return "Security Error: SQL Agent is restricted to read-only queries (SELECT only)."

            # Force tenant isolation string check as a second defense layer
            if "tenant_id" not in sql_str.lower():
                return "Security Error: SQL query missing mandatory tenant isolation filter."

            # Construct execution parameters with converted UUIDs
            params = {"tenant_id": tenant_id}
            if role != "admin":
                uuids = []
                for doc_id in (permitted_doc_ids or []):
                    try:
                        uuids.append(uuid.UUID(doc_id))
                    except ValueError:
                        continue
                params["permitted_doc_ids"] = uuids

            # 2. Execute SQL query on the database session
            result = await self.db.execute(text(sql_str), params)
            rows = result.all()

            if not rows:
                return "Database returned no records matching this query."

            # 3. Format result as a markdown table
            headers = list(result.keys())
            markdown_table = []
            
            # Header
            markdown_table.append("| " + " | ".join(headers) + " |")
            markdown_table.append("| " + " | ".join(["---"] * len(headers)) + " |")
            
            # Rows
            for row in rows[:50]:
                row_str = [str(val) if val is not None else "NULL" for val in row]
                markdown_table.append("| " + " | ".join(row_str) + " |")

            logger.info(f"SQL Agent executed query successfully, returning {len(rows)} records.")
            return f"Database Analysis Result ({generated.explanation}):\n\n" + "\n".join(markdown_table)

        except Exception as e:
            logger.error(f"SQL Agent failed: {e}")
            return f"Failed to execute database analysis: {str(e)}"
