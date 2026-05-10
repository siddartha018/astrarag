"""
Agent Orchestrator — coordinates routing, execution of specialized agents (Hybrid, Graph, SQL),
caches conversational memory (Redis short-term), loads historical user preferences (Postgres long-term),
and compiles results into a single personalized, context-aware synthesized response using Google Gemini or Groq.
"""

import logging
import time
import uuid
import asyncio
from typing import Dict, Any, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm import llm_client

from app.core.config import get_settings
from app.agents.router_agent import RouterAgent, RoutingDecision
from app.agents.retrieval_agent import RetrievalAgent
from app.agents.graph_agent import GraphAgent
from app.agents.sql_agent import SQLAgent
from app.memory.short_term import RedisShortTermMemory
from app.memory.long_term import LongTermMemoryService
from app.models.message import Message
from app.schemas.chat import CitationSchema

logger = logging.getLogger(__name__)
settings = get_settings()

MASTER_SYNTHESIS_PROMPT = """You are AstraRAG, an advanced enterprise AI coordinator. Synthesize a comprehensive, professional, and clear answer for the user's query using the multi-agent context segments gathered below.

=========================
USER MEMORIES & PREFERENCES (CONTEXT):
{memory_context}

=========================
SPECIALIZED MULTI-AGENT SEGMENTS:
{agent_inputs}

=========================
Using the above inputs and history, craft a premium, high-integrity answer that directly and elegantly satisfies the user query. Reference document citations and analytical values where appropriate.

USER QUERY:
{query}
"""


class AgentOrchestrator:
    """
    Coordinates Multi-Agent RAG execution paths (Hybrid search, Neo4j Graph queries, Postgres SQL).
    Optimized for high-speed concurrent processing and streaming delivery.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.router = RouterAgent()
        self.retrieval_agent = RetrievalAgent(db)
        self.graph_agent = GraphAgent()
        self.sql_agent = SQLAgent(db)
        self.short_term_memory = RedisShortTermMemory()
        self.long_term_memory = LongTermMemoryService(db)
        # llm_client is imported globally from app.core.llm

    async def execute_query(
        self,
        query: str,
        tenant_id: str,
        user_id: str,
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Orchestrate routing, memory contexts (Redis + Postgres), multi-agent context accumulation,
        synthesis, and tracking latency metrics in parallel for speed.
        """
        start_time = time.time()
        trace = {"steps": []}
        citations: List[CitationSchema] = []
        collected_contexts: List[str] = []

        # Helper to load memory context asynchronously
        async def load_memory_context():
            memory_facts = []
            long_term_facts = await self.long_term_memory.get_user_memories_context(user_id, tenant_id)
            if long_term_facts:
                memory_facts.append(long_term_facts)

            chat_history = None
            if conversation_id:
                chat_history = await self.short_term_memory.get_history(conversation_id, limit=6)
                if chat_history is None:
                    try:
                        stmt = (
                            select(Message)
                            .where(Message.conversation_id == uuid.UUID(conversation_id))
                            .order_by(Message.created_at.asc())
                            .limit(20)
                        )
                        res = await self.db.execute(stmt)
                        db_messages = res.scalars().all()
                        chat_history = [
                            {"role": m.role, "content": m.content, "created_at": str(m.created_at)}
                            for m in db_messages
                        ]
                        await self.short_term_memory.set_history(conversation_id, chat_history)
                    except Exception as ex:
                        logger.warning(f"Failed to fetch history for cache: {ex}")

            if chat_history:
                history_lines = [f"- {msg['role'].upper()}: {msg['content']}" for msg in chat_history]
                memory_facts.append("### Recent Conversation Exchanges (Short-term Memory):\n" + "\n".join(history_lines))

            return "\n\n".join(memory_facts) if memory_facts else "No active user memories or prior context exchange."

        # --- STEP 1 & STEP 2: LOAD MEMORY & ROUTE QUERY IN PARALLEL ---
        step1_2_start = time.time()
        memory_task = asyncio.create_task(load_memory_context())
        router_task = asyncio.create_task(self.router.route(query))
        
        memory_context, routing = await asyncio.gather(memory_task, router_task)
        step1_2_time = time.time() - step1_2_start
        
        trace["steps"].append({
            "step": "memory_context_loading",
            "latency_ms": round(step1_2_time * 1000, 2),
        })
        trace["steps"].append({
            "step": "agent_routing",
            "decision": routing.model_dump(),
            "latency_ms": round(step1_2_time * 1000, 2),
        })

        agents_to_run = [routing.primary_agent] + [
            a for a in routing.secondary_agents if a != routing.primary_agent
        ]
        logger.info(f"Orchestrator running agents in parallel: {agents_to_run}")

        # Resolve calling user's role and permitted document IDs for segmented query filters
        from app.models.user import User
        from app.services.document_service import DocumentService

        try:
            user_stmt = select(User).where(User.id == uuid.UUID(user_id))
            user_res = await self.db.execute(user_stmt)
            user_obj = user_res.scalar_one_or_none()
            user_role = user_obj.role if user_obj else "viewer"
        except Exception as err:
            logger.warning(f"Failed to resolve user role: {err}")
            user_role = "viewer"

        doc_service = DocumentService(self.db)
        permitted_doc_ids = await doc_service.get_user_permitted_document_ids(
            user_id=user_id,
            tenant_id=tenant_id,
            role=user_role
        )

        # --- STEP 3: SPECIALIZED AGENT EXECUTION IN PARALLEL ---
        async def run_agent(agent_name):
            agent_start = time.time()
            content = None
            citations_list = []
            summary = ""
            details = ""
            
            if agent_name == "retrieval":
                search_results = await self.retrieval_agent.retrieve(
                    query=query,
                    tenant_id=tenant_id,
                    permitted_doc_ids=permitted_doc_ids,
                )
                if search_results:
                    context_parts = []
                    for res in search_results:
                        context_parts.append(f"[Doc: {res.document_name}]\n{res.content}")
                        citations_list.append(
                            CitationSchema(
                                document_id=res.document_id,
                                document_name=res.document_name,
                                chunk_id=res.chunk_id,
                                content=res.content[:200] + "...",
                                score=round(res.score, 4),
                            )
                        )
                    content = "### Hybrid Document Retrieval Chunks:\n" + "\n\n---\n\n".join(context_parts)
                    doc_names = list(set([res.document_name for res in search_results]))
                    summary = f"Retrieved {len(search_results)} relevant document fragments."
                    details = f"Retrieved chunks from document files: {', '.join(doc_names)}\n\nFirst Chunk Content Preview:\n{search_results[0].content}"
                else:
                    summary = "No relevant document chunks found."
                    details = "Semantic hybrid search returned 0 matching records."
            elif agent_name == "graph":
                graph_facts = await self.graph_agent.retrieve(
                    query=query,
                    tenant_id=tenant_id,
                    permitted_doc_ids=permitted_doc_ids,
                )
                if graph_facts:
                    content = f"### Neo4j Knowledge Graph facts:\n{graph_facts}"
                    summary = "Identified semantic relation facts in Knowledge Graph."
                    details = str(graph_facts)
                else:
                    summary = "No matching entities found in Knowledge Graph."
                    details = "Graph search returned 0 facts."
            elif agent_name == "sql":
                sql_results = await self.sql_agent.execute_analysis(
                    query=query,
                    tenant_id=tenant_id,
                    role=user_role,
                    permitted_doc_ids=permitted_doc_ids,
                )
                if sql_results:
                    content = f"### PostgreSQL Meta Analysis:\n{sql_results}"
                    summary = "Executed secure analysis on relational database."
                    details = str(sql_results)
                else:
                    summary = "Database query returned empty set."
                    details = "Relational database returned no records or execution encountered a silent failure."
            
            latency = round((time.time() - agent_start) * 1000, 2)
            return agent_name, content, citations_list, latency, summary, details

        agent_tasks = [asyncio.create_task(run_agent(name)) for name in agents_to_run]
        agent_results = await asyncio.gather(*agent_tasks)
        
        for name, content, agent_citations, latency, summary, details in agent_results:
            if content:
                collected_contexts.append(content)
            if agent_citations:
                citations.extend(agent_citations)
            trace["steps"].append({
                "step": f"agent_{name}_execution",
                "latency_ms": latency,
                "summary": summary,
                "details": details,
            })

        # --- STEP 4: MASTER SYNTHESIS ---
        synthesis_start = time.time()
        combined_inputs = "\n\n=========================\n\n".join(collected_contexts) if collected_contexts else "No relevant records or facts found."
        
        prompt = MASTER_SYNTHESIS_PROMPT.format(
            memory_context=memory_context,
            agent_inputs=combined_inputs,
            query=query,
        )

        try:
            answer = await llm_client.generate_content(
                prompt=prompt,
                temperature=0.2,
            )
        except Exception as e:
            logger.error(f"Synthesis failed: {e}")
            answer = "Sorry, I had an error compiling the multi-agent responses."

        synthesis_time = time.time() - synthesis_start
        trace["steps"].append({
            "step": "agent_synthesis",
            "latency_ms": round(synthesis_time * 1000, 2),
        })

        # --- STEP 5: ASYNC MEMORY EXTRACTION ---
        try:
            asyncio.create_task(
                self.long_term_memory.extract_and_save_memory(query, user_id, tenant_id)
            )
        except Exception as e:
            logger.warning(f"Failed to schedule long-term memory extraction task: {e}")

        if conversation_id:
            try:
                await self.short_term_memory.clear_history(conversation_id)
            except Exception:
                pass

        total_time = time.time() - start_time
        trace["total_latency_ms"] = round(total_time * 1000, 2)

        return {
            "answer": answer,
            "citations": citations,
            "trace": trace,
        }

    async def execute_query_stream(
        self,
        query: str,
        tenant_id: str,
        user_id: str,
        conversation_id: Optional[str] = None,
    ):
        """
        Orchestrate multi-agent lookup and stream response tokens as fast as possible.
        Traces and citations are yielded at the very end.
        """
        start_time = time.time()
        trace = {"steps": []}
        citations: List[CitationSchema] = []
        collected_contexts: List[str] = []

        # Helper to load memory context asynchronously
        async def load_memory_context():
            memory_facts = []
            long_term_facts = await self.long_term_memory.get_user_memories_context(user_id, tenant_id)
            if long_term_facts:
                memory_facts.append(long_term_facts)

            chat_history = None
            if conversation_id:
                chat_history = await self.short_term_memory.get_history(conversation_id, limit=6)
                if chat_history is None:
                    try:
                        stmt = (
                            select(Message)
                            .where(Message.conversation_id == uuid.UUID(conversation_id))
                            .order_by(Message.created_at.asc())
                            .limit(20)
                        )
                        res = await self.db.execute(stmt)
                        db_messages = res.scalars().all()
                        chat_history = [
                            {"role": m.role, "content": m.content, "created_at": str(m.created_at)}
                            for m in db_messages
                        ]
                        await self.short_term_memory.set_history(conversation_id, chat_history)
                    except Exception as ex:
                        logger.warning(f"Failed to fetch history for cache: {ex}")

            if chat_history:
                history_lines = [f"- {msg['role'].upper()}: {msg['content']}" for msg in chat_history]
                memory_facts.append("### Recent Conversation Exchanges (Short-term Memory):\n" + "\n".join(history_lines))

            return "\n\n".join(memory_facts) if memory_facts else "No active user memories or prior context exchange."

        # --- STEP 1 & STEP 2: LOAD MEMORY & ROUTE QUERY IN PARALLEL ---
        step1_2_start = time.time()
        memory_task = asyncio.create_task(load_memory_context())
        router_task = asyncio.create_task(self.router.route(query))
        
        memory_context, routing = await asyncio.gather(memory_task, router_task)
        step1_2_time = time.time() - step1_2_start
        
        trace["steps"].append({
            "step": "memory_context_loading",
            "latency_ms": round(step1_2_time * 1000, 2),
        })
        trace["steps"].append({
            "step": "agent_routing",
            "decision": routing.model_dump(),
            "latency_ms": round(step1_2_time * 1000, 2),
        })

        agents_to_run = [routing.primary_agent] + [
            a for a in routing.secondary_agents if a != routing.primary_agent
        ]

        # --- STEP 3: SPECIALIZED AGENT EXECUTION IN PARALLEL ---
        async def run_agent(agent_name):
            agent_start = time.time()
            content = None
            citations_list = []
            summary = ""
            details = ""
            
            if agent_name == "retrieval":
                search_results = await self.retrieval_agent.retrieve(query, tenant_id)
                if search_results:
                    context_parts = []
                    for res in search_results:
                        context_parts.append(f"[Doc: {res.document_name}]\n{res.content}")
                        citations_list.append(
                            CitationSchema(
                                document_id=res.document_id,
                                document_name=res.document_name,
                                chunk_id=res.chunk_id,
                                content=res.content[:200] + "...",
                                score=round(res.score, 4),
                            )
                        )
                    content = "### Hybrid Document Retrieval Chunks:\n" + "\n\n---\n\n".join(context_parts)
                    doc_names = list(set([res.document_name for res in search_results]))
                    summary = f"Retrieved {len(search_results)} relevant document fragments."
                    details = f"Retrieved chunks from document files: {', '.join(doc_names)}\n\nFirst Chunk Content Preview:\n{search_results[0].content}"
                else:
                    summary = "No relevant document chunks found."
                    details = "Semantic hybrid search returned 0 matching records."
            elif agent_name == "graph":
                graph_facts = await self.graph_agent.retrieve(query, tenant_id)
                if graph_facts:
                    content = f"### Neo4j Knowledge Graph facts:\n{graph_facts}"
                    summary = "Identified semantic relation facts in Knowledge Graph."
                    details = str(graph_facts)
                else:
                    summary = "No matching entities found in Knowledge Graph."
                    details = "Graph search returned 0 facts."
            elif agent_name == "sql":
                sql_results = await self.sql_agent.execute_analysis(query, tenant_id)
                if sql_results:
                    content = f"### PostgreSQL Meta Analysis:\n{sql_results}"
                    summary = "Executed secure analysis on relational database."
                    details = str(sql_results)
                else:
                    summary = "Database query returned empty set."
                    details = "Relational database returned no records or execution encountered a silent failure."
            
            latency = round((time.time() - agent_start) * 1000, 2)
            return agent_name, content, citations_list, latency, summary, details

        agent_tasks = [asyncio.create_task(run_agent(name)) for name in agents_to_run]
        agent_results = await asyncio.gather(*agent_tasks)
        
        for name, content, agent_citations, latency, summary, details in agent_results:
            if content:
                collected_contexts.append(content)
            if agent_citations:
                citations.extend(agent_citations)
            trace["steps"].append({
                "step": f"agent_{name}_execution",
                "latency_ms": latency,
                "summary": summary,
                "details": details,
            })

        # Yield tracing metadata early so the UI renders agent executions before synthesis text starts streaming
        yield {"type": "trace", "data": trace}

        # --- STEP 4: MASTER SYNTHESIS STREAMING ---
        synthesis_start = time.time()
        combined_inputs = "\n\n=========================\n\n".join(collected_contexts) if collected_contexts else "No relevant records or facts found."
        prompt = MASTER_SYNTHESIS_PROMPT.format(
            memory_context=memory_context,
            agent_inputs=combined_inputs,
            query=query,
        )

        full_answer = []
        try:
            async for token in llm_client.generate_content_stream(
                prompt=prompt,
                temperature=0.2,
            ):
                full_answer.append(token)
                yield {"type": "token", "data": token}
        except Exception as e:
            logger.error(f"Synthesis streaming failed: {e}")
            yield {"type": "token", "data": "Error: Failed to stream response."}

        synthesis_time = time.time() - synthesis_start
        trace["steps"].append({
            "step": "agent_synthesis",
            "latency_ms": round(synthesis_time * 1000, 2),
        })

        # --- STEP 5: SUBMIT CITATIONS & DONE EVENTS WITH FINAL TRACE ---
        yield {"type": "citations", "data": [c.model_dump() for c in citations]}
        
        total_time = time.time() - start_time
        trace["total_latency_ms"] = round(total_time * 1000, 2)
        
        yield {"type": "done", "data": "".join(full_answer), "trace": trace}

        # --- STEP 6: ASYNC MEMORY EXTRACTION ---
        try:
            asyncio.create_task(
                self.long_term_memory.extract_and_save_memory(query, user_id, tenant_id)
            )
        except Exception as e:
            logger.warning(f"Memory extraction schedule failed: {e}")

        if conversation_id:
            try:
                await self.short_term_memory.clear_history(conversation_id)
            except Exception:
                pass
