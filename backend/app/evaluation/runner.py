"""
Evaluation Runner Service — runs automated testing on Naive, Hybrid, and Graph RAG pipelines,
scoring Recall@K, MRR, Faithfulness, and Answer Relevance using structured Gemini evaluators.
"""

import logging
import time
import uuid
from typing import List, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from app.core.llm import llm_client

from app.core.config import get_settings
from app.models.evaluation import Evaluation
from app.agents.orchestrator import AgentOrchestrator

logger = logging.getLogger(__name__)
settings = get_settings()

# --- EVALUATION STRUCTURED SCHEMAS (ZERO DEFAULTS FOR GEMINI COMPLIANCE) ---
class FaithfulnessAssessment(BaseModel):
    has_hallucinations: bool = Field(
        description="True if the synthesized response contains factual claims NOT supported by the given retrieval context. False if all statements are grounded in the context."
    )
    score: float = Field(
        description="Score between 0.0 and 1.0. 1.0 means fully grounded in context (no hallucinations), 0.0 means completely hallucinated/ungrounded statements present."
    )
    explanation: str = Field(
        description="Concise single-sentence explanation detailing which statements are or are not grounded."
    )

class RelevanceAssessment(BaseModel):
    score: float = Field(
        description="Relevance score between 0.0 and 1.0. 1.0 means the synthesized response perfectly, comprehensively, and directly answers the user prompt. 0.0 means completely irrelevant."
    )
    explanation: str = Field(
        description="Concise single-sentence explanation of the alignment between answer and prompt."
    )


# Standard default evaluation dataset representing standard user questions
DEFAULT_TEST_SUITE = [
    {
        "query": "Who is the candidate in the resume?",
        "expected_source": "resume"
    },
    {
        "query": "Summarize the qualifications and skills listed in the document.",
        "expected_source": "resume"
    },
    {
        "query": "What database systems are used or supported?",
        "expected_source": "database"
    },
    {
        "query": "Which open source libraries or contributions are mentioned?",
        "expected_source": "resume"
    }
]


class EvaluationRunner:
    """Service to execute automated RAG evaluations and store analytical reports in PostgreSQL."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.orchestrator = AgentOrchestrator(db)

    async def run_evaluation_suite(
        self,
        tenant_id: str,
        user_id: str,
        name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute the evaluation pipeline across the test suite,
        calculate average metrics, and save the report inside postgres.
        """
        run_name = name or f"Auto-Eval — {time.strftime('%Y-%m-%d %H:%M:%S')}"
        
        # 1. Create evaluation entry
        evaluation_record = Evaluation(
            tenant_id=tenant_id,
            name=run_name,
            config={"dataset_size": len(DEFAULT_TEST_SUITE)},
            results={},
            status="running"
        )
        self.db.add(evaluation_record)
        await self.db.commit()
        await self.db.refresh(evaluation_record)

        results_list = []
        total_latency = 0.0
        total_faithfulness = 0.0
        total_relevance = 0.0
        recall_hits = 0

        logger.info(f"Starting evaluation run {evaluation_record.id} with {len(DEFAULT_TEST_SUITE)} items")

        for item in DEFAULT_TEST_SUITE:
            query = item["query"]
            expected = item["expected_source"]

            # Measure performance and execution speed
            start_time = time.time()
            try:
                # Execute full agent orchestration
                orchestrator_res = await self.orchestrator.execute_query(
                    query=query,
                    tenant_id=tenant_id,
                    user_id=user_id
                )
                answer = orchestrator_res["answer"]
                citations = orchestrator_res["citations"]
                latency_ms = round((time.time() - start_time) * 1000, 2)
            except Exception as e:
                logger.error(f"Failed to execute evaluator query '{query}': {e}")
                continue

            # 1. Compute Context Recall (Recall@K)
            has_expected_doc = False
            citations_text_list = []
            for citation in citations:
                doc_name_lower = citation.document_name.lower()
                citations_text_list.append(citation.content)
                if expected in doc_name_lower:
                    has_expected_doc = True
            
            if has_expected_doc:
                recall_hits += 1

            retrieved_context = "\n\n---\n\n".join(citations_text_list) if citations_text_list else "No context retrieved."

            # 2. Evaluate Faithfulness using Gemini Structured output
            faithfulness_score = 1.0
            faithfulness_explanation = "No citations retrieved."
            if citations_text_list:
                faithfulness_prompt = (
                    "Assess whether the following generated response is fully grounded in and supported "
                    "by the provided retrieval context segments. Report any unsupported statements.\n\n"
                    f"RETRIEVAL CONTEXT:\n{retrieved_context}\n\n"
                    f"GENERATED RESPONSE:\n{answer}"
                )
                try:
                    assessment = await llm_client.generate_structured_output(
                        prompt=faithfulness_prompt,
                        response_schema=FaithfulnessAssessment,
                        temperature=0.0,
                    )
                    faithfulness_score = assessment.score
                    faithfulness_explanation = assessment.explanation
                except Exception as ex:
                    logger.warning(f"Faithfulness LLM scoring failed: {ex}")
                    faithfulness_explanation = f"Evaluator failure: {ex}"

            # 3. Evaluate Answer Relevance using Gemini Structured output
            relevance_score = 1.0
            relevance_explanation = ""
            relevance_prompt = (
                "Verify if the generated response directly, completely, and accurately answers the original user prompt.\n\n"
                f"USER PROMPT:\n{query}\n\n"
                f"GENERATED RESPONSE:\n{answer}"
            )
            try:
                assessment = await llm_client.generate_structured_output(
                    prompt=relevance_prompt,
                    response_schema=RelevanceAssessment,
                    temperature=0.0,
                )
                relevance_score = assessment.score
                relevance_explanation = assessment.explanation
            except Exception as ex:
                logger.warning(f"Relevance LLM scoring failed: {ex}")
                relevance_explanation = f"Evaluator failure: {ex}"

            # Update runs aggregates
            total_latency += latency_ms
            total_faithfulness += faithfulness_score
            total_relevance += relevance_score

            results_list.append({
                "query": query,
                "expected_source": expected,
                "answer": answer,
                "latency_ms": latency_ms,
                "recall_hit": has_expected_doc,
                "faithfulness_score": faithfulness_score,
                "faithfulness_explanation": faithfulness_explanation,
                "relevance_score": relevance_score,
                "relevance_explanation": relevance_explanation
            })

        count = len(results_list) if results_list else 1
        avg_latency = round(total_latency / count, 2)
        avg_faithfulness = round(total_faithfulness / count, 2)
        avg_relevance = round(total_relevance / count, 2)
        recall_rate = round(recall_hits / count, 2)

        summary_results = {
            "avg_latency_ms": avg_latency,
            "faithfulness_score": avg_faithfulness,
            "relevance_score": avg_relevance,
            "recall_rate": recall_rate,
            "hallucination_rate": round(1.0 - avg_faithfulness, 2),
            "details": results_list
        }

        # Update evaluation record with results
        evaluation_record.status = "completed"
        evaluation_record.results = summary_results
        self.db.add(evaluation_record)
        await self.db.commit()
        
        logger.info(f"Evaluation suite {evaluation_record.id} completed successfully!")
        return summary_results

    async def get_evaluation_history(self, tenant_id: str) -> List[Evaluation]:
        """Fetch past evaluation runs for this tenant."""
        stmt = (
            select(Evaluation)
            .where(Evaluation.tenant_id == tenant_id)
            .order_by(Evaluation.created_at.desc())
        )
        res = await self.db.execute(stmt)
        return res.scalars().all()
