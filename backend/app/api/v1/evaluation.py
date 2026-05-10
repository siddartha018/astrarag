"""
Evaluation API router — endpoints to trigger automated pipeline tests, calculate scores,
and read historical quality audit reports.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any

from app.core.database import get_db
from app.core.dependencies import CurrentUser, get_current_user
from app.evaluation.runner import EvaluationRunner

router = APIRouter(prefix="/evaluation", tags=["Evaluation"])


@router.post(
    "/run",
    summary="Trigger an automated RAG evaluation run",
)
async def trigger_evaluation(
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Run an automated testing suite across multiple mock prompts.
    Evaluates:
    1. Context Recall (Recall@K / hit rate)
    2. Faithfulness (Grounding of facts)
    3. Answer Relevance (Prompt alignment)
    4. Execution Speed (Latency)
    """
    try:
        runner = EvaluationRunner(db)
        results = await runner.run_evaluation_suite(
            tenant_id=current_user.tenant_id,
            user_id=current_user.user_id,
        )
        return {
            "status": "completed",
            "results": results
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation execution failed: {str(e)}",
        )


@router.get(
    "/history",
    summary="Get historical evaluation reports",
)
async def get_evaluations(
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Retrieve all completed and pending evaluation run reports."""
    try:
        runner = EvaluationRunner(db)
        history = await runner.get_evaluation_history(tenant_id=current_user.tenant_id)
        return [
            {
                "id": str(run.id),
                "name": run.name,
                "status": run.status,
                "config": run.config,
                "results": run.results,
                "created_at": run.created_at,
            }
            for run in history
        ]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch evaluation history: {str(e)}",
        )
