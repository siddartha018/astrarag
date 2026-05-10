"""
Chat service — orchestrates the query → retrieve → generate flow.

Uses the latest Google Gen AI SDK (google-genai) with gemini-2.5-flash.
SDK: google-genai (the google-generativeai package is deprecated).
"""

import logging
import re
import time
from typing import Optional

from app.core.llm import llm_client
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.ingestion.embedder import generate_single_embedding
from app.models.chunk import Chunk
from app.models.conversation import Conversation
from app.models.document import Document
from app.models.message import Message
from app.retrieval.hybrid import HybridSearchService
from app.graph.graph_retrieval import GraphRetrievalService
from app.agents.orchestrator import AgentOrchestrator
from app.schemas.chat import ChatResponse, CitationSchema

logger = logging.getLogger(__name__)
settings = get_settings()

# llm_client is imported globally from app.core.llm

# System prompt for the AI assistant
SYSTEM_PROMPT = """You are AstraRAG, an enterprise AI assistant. You answer questions based on the provided context from the organization's documents.

Rules:
1. Only use information from the provided context to answer questions.
2. If the context doesn't contain enough information, say so clearly.
3. Always cite your sources by referencing the document names.
4. Be concise, accurate, and professional.
5. If asked about topics outside the provided context, politely redirect to available information.

Context from retrieved documents:
{context}
"""


class ChatService:
    """
    Handles the full chat flow: query → embed → retrieve → generate.

    All operations are tenant-scoped.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.orchestrator = AgentOrchestrator(db)

    async def query(
        self,
        query: str,
        tenant_id: str,
        user_id: str,
        conversation_id: Optional[str] = None,
    ) -> ChatResponse:
        """
        Process a user query through the Multi-Agent Orchestration RAG pipeline.

        Steps:
        1. Get or create conversation.
        2. Save user message.
        3. Execute AgentOrchestrator (routes, executes, and synthesizes).
        4. Save assistant response with tracing and citations.
        5. Return response.
        """
        # Step 1: Get or create conversation
        conversation = await self._get_or_create_conversation(
            conversation_id, tenant_id, user_id, query
        )

        # Step 2: Save user message
        user_message = Message(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            role="user",
            content=query,
        )
        self.db.add(user_message)
        await self.db.flush()

        # Step 3: Run Multi-Agent Execution (Routing, Execution, Synthesis)
        result = await self.orchestrator.execute_query(
            query=query,
            tenant_id=tenant_id,
            user_id=user_id,
            conversation_id=str(conversation.id)
        )
        
        answer = result["answer"]
        citations = result["citations"]
        trace = result["trace"]

        # Inject conversation state into trace
        trace["steps"].insert(0, {
            "step": "conversation",
            "conversation_id": str(conversation.id),
        })

        # Step 4: Save assistant message
        assistant_message = Message(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            role="assistant",
            content=answer,
            citations=[c.model_dump() for c in citations],
            trace=trace,
        )
        self.db.add(assistant_message)
        await self.db.flush()

        return ChatResponse(
            answer=answer,
            conversation_id=str(conversation.id),
            message_id=str(assistant_message.id),
            citations=citations,
            trace=trace,
        )

    async def query_stream(
        self,
        query: str,
        tenant_id: str,
        user_id: str,
        conversation_id: Optional[str] = None,
    ):
        """
        Process a user query and stream the generated response token-by-token
        using Server-Sent Events (SSE). Saves state and tracing stats on completion.
        """
        import json

        # Step 1: Get or create conversation
        conversation = await self._get_or_create_conversation(
            conversation_id, tenant_id, user_id, query
        )

        # Step 2: Save user message
        user_message = Message(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            role="user",
            content=query,
        )
        self.db.add(user_message)
        await self.db.flush()

        # Yield conversation metadata first
        yield json.dumps({"type": "conversation", "data": {"conversation_id": str(conversation.id)}})

        # Step 3: Stream agent execution and token synthesis
        async for event in self.orchestrator.execute_query_stream(
            query=query,
            tenant_id=tenant_id,
            user_id=user_id,
            conversation_id=str(conversation.id),
        ):
            if event["type"] == "done":
                # Save assistant message on completion
                full_answer = event["data"]
                trace = event["trace"]
                
                # Inject conversation state into trace
                trace["steps"].insert(0, {
                    "step": "conversation",
                    "conversation_id": str(conversation.id),
                })

                assistant_message = Message(
                    tenant_id=tenant_id,
                    conversation_id=conversation.id,
                    role="assistant",
                    content=full_answer,
                    citations=[],  # Filled if citation items were computed
                    trace=trace,
                )
                self.db.add(assistant_message)
                await self.db.commit()
                
                # Yield done event to frontend
                yield json.dumps(event)
            else:
                yield json.dumps(event)

    async def _generate_answer(self, query: str, context: str) -> str:
        """Generate an answer using the unified LLM client."""
        if context == "No relevant documents found.":
            return (
                "I couldn't find relevant content in the uploaded documents for that query. "
                "Try uploading a document first or asking about something contained in your documents."
            )

        if not settings.GEMINI_API_KEY and not settings.GROQ_API_KEY:
            return self._fallback_answer(query, context)

        try:
            return await llm_client.generate_content(
                prompt=query,
                system_instruction=SYSTEM_PROMPT.format(context=context),
                temperature=0.1,
            )
        except Exception as e:
            logger.warning(f"LLM generation failed; using local fallback answer: {e}")
            return self._fallback_answer(query, context)

    async def _keyword_search(
        self,
        query: str,
        tenant_id: str,
        top_k: int = 5,
    ) -> list:
        """Fallback retrieval from PostgreSQL when Qdrant is unavailable."""
        terms = {
            term
            for term in re.findall(r"[a-zA-Z0-9]+", query.lower())
            if len(term) > 2
        }

        result = await self.db.execute(
            select(Chunk, Document)
            .join(Document, Chunk.document_id == Document.id)
            .where(
                Chunk.tenant_id == tenant_id,
                Document.tenant_id == tenant_id,
                Document.status == "ready",
            )
            .order_by(Chunk.created_at.desc())
            .limit(200)
        )

        scored = []
        for chunk, document in result.all():
            content_lower = chunk.content.lower()
            score = sum(content_lower.count(term) for term in terms)
            if score > 0:
                scored.append((score, chunk, document))

        if not scored and not terms:
            return []

        if not scored:
            fallback_result = await self.db.execute(
                select(Chunk, Document)
                .join(Document, Chunk.document_id == Document.id)
                .where(
                    Chunk.tenant_id == tenant_id,
                    Document.tenant_id == tenant_id,
                    Document.status == "ready",
                )
                .order_by(Chunk.created_at.desc())
                .limit(top_k)
            )
            scored = [(0.1, chunk, document) for chunk, document in fallback_result.all()]

        scored.sort(key=lambda item: item[0], reverse=True)

        from app.retrieval.vector_search import SearchResult

        return [
            SearchResult(
                chunk_id=str(chunk.id),
                document_id=str(document.id),
                document_name=document.filename,
                content=chunk.content,
                score=float(score),
                metadata=chunk.chunk_metadata or {},
            )
            for score, chunk, document in scored[:top_k]
        ]

    def _fallback_answer(self, query: str, context: str) -> str:
        """Build a simple answer from retrieved context when the LLM is unavailable."""
        snippets = []
        for block in context.split("\n\n---\n\n"):
            lines = block.strip().splitlines()
            if not lines:
                continue

            source = lines[0].strip("[]")
            content = " ".join(line.strip() for line in lines[1:] if line.strip())
            if content:
                snippets.append(f"{source}: {content[:500]}")

        if not snippets:
            return (
                "I found matching document records, but there was no readable text to answer from."
            )

        return (
            "Gemini is unavailable right now, so I used local document search. "
            "Here are the most relevant passages I found:\n\n"
            + "\n\n".join(snippets[:3])
        )

    async def _get_or_create_conversation(
        self,
        conversation_id: Optional[str],
        tenant_id: str,
        user_id: str,
        query: str,
    ) -> Conversation:
        """Get existing or create new conversation — tenant-scoped."""
        if conversation_id:
            result = await self.db.execute(
                select(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.tenant_id == tenant_id,
                )
            )
            conversation = result.scalar_one_or_none()
            if conversation:
                return conversation

        # Create new conversation
        conversation = Conversation(
            tenant_id=tenant_id,
            user_id=user_id,
            title=query[:100] if query else "New Conversation",
        )
        self.db.add(conversation)
        await self.db.flush()
        return conversation

    async def get_conversations(
        self, tenant_id: str, user_id: str
    ) -> list:
        """List all conversations for a user — tenant-scoped."""
        result = await self.db.execute(
            select(Conversation)
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.user_id == user_id,
            )
            .order_by(Conversation.created_at.desc())
        )
        return result.scalars().all()

    async def get_conversation_messages(
        self,
        conversation_id: str,
        tenant_id: str,
    ) -> list:
        """Get all messages in a conversation — tenant-scoped."""
        result = await self.db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.tenant_id == tenant_id,
            )
            .order_by(Message.created_at.asc())
        )
        return result.scalars().all()
