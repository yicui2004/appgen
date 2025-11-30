"""Generation routes."""

import asyncio
import logging
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, Any

from .auth import require_user, get_current_user
from ..agent import AppGenAgent
from ..db import create_generation, update_generation, get_generation, get_user_generations, delete_generation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["generate"])

# In-memory store for generation status (for polling)
# Stores: status, phase, journeys, tests, iteration_history, current_iteration, error
_generation_status: dict[str, dict] = {}


class GenerateRequest(BaseModel):
    prompt: str


class IterationResult(BaseModel):
    iteration: int
    code: str
    static_errors: Optional[list] = None
    runtime_passed: Optional[bool] = None
    runtime_errors: Optional[list] = None
    score: Optional[float] = None
    feedback: Optional[str] = None


class GenerationResponse(BaseModel):
    id: str
    prompt: str
    status: str  # "pending", "generating", "completed", "failed"
    phase: Optional[str] = None  # "journeys", "tests", "coding", "analyzing", "judging"
    code: Optional[str] = None
    passed: Optional[bool] = None
    score: Optional[float] = None
    iterations: Optional[int] = None
    error: Optional[str] = None
    created_at: Optional[str] = None


class GenerationDetailResponse(GenerationResponse):
    journeys: Optional[list] = None
    tests: Optional[list] = None
    iteration_history: Optional[list[dict]] = None  # List of iteration results
    static_analysis: Optional[dict] = None
    runtime_result: Optional[dict] = None
    judge_result: Optional[dict] = None


def update_status(generation_id: str, **kwargs):
    """Helper to update generation status with partial updates."""
    if generation_id not in _generation_status:
        _generation_status[generation_id] = {}
    _generation_status[generation_id].update(kwargs)
    logger.info(f"[{generation_id}] Status updated: {list(kwargs.keys())}")


async def run_generation(
    generation_id: str,
    prompt: str,
    user_id: str,
):
    """Background task to run generation."""
    try:
        update_status(generation_id, status="generating", phase="initializing", iteration_history=[])

        agent = AppGenAgent()

        # Progress callback to update status during generation
        def on_progress(phase: str, data: dict = None):
            update = {"phase": phase}
            if data:
                if "journeys" in data:
                    update["journeys"] = data["journeys"]
                if "tests" in data:
                    update["tests"] = data["tests"]
                if "iteration" in data:
                    # Add to iteration history
                    history = _generation_status.get(generation_id, {}).get("iteration_history", [])
                    history.append(data["iteration"])
                    update["iteration_history"] = history
                    update["current_iteration"] = data["iteration"].get("iteration", 1)
                if "code" in data:
                    update["current_code"] = data["code"]
            update_status(generation_id, **update)

        result = await agent.generate(
            prompt=prompt,
            user_id=user_id,
            generation_id=generation_id,
            on_progress=on_progress,
        )

        # Update database
        update_generation(
            generation_id=generation_id,
            code=result.code,
            score=result.score,
            passed=result.passed,
            iterations=result.iterations,
            journeys=result.journeys,
            tests=result.tests,
            static_analysis=result.static_analysis.to_dict() if result.static_analysis else None,
            runtime_result=result.runtime_result.to_dict() if result.runtime_result else None,
            judge_result=result.judge_result.to_dict() if result.judge_result else None,
        )

        # Final status with iteration history preserved
        final_status = _generation_status.get(generation_id, {})
        update_status(
            generation_id,
            status="completed",
            phase="done",
            passed=result.passed,
            score=result.score,
            final_code=result.code,
        )

    except Exception as e:
        import traceback
        update_status(
            generation_id,
            status="failed",
            phase="error",
            error=str(e),
            traceback=traceback.format_exc(),
        )


@router.post("/generate")
async def generate(
    request: GenerateRequest,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(require_user),
):
    """Start a new code generation."""
    # Create generation record
    gen = create_generation(
        user_id=user_id,
        prompt=request.prompt,
    )

    # Start background task
    _generation_status[gen.id] = {"status": "pending"}
    background_tasks.add_task(run_generation, gen.id, request.prompt, user_id)

    # Return both id and generation_id for compatibility
    return {
        "id": gen.id,
        "generation_id": gen.id,
        "prompt": request.prompt,
        "status": "pending",
    }


@router.get("/generate/{generation_id}")
async def get_generation_status(
    generation_id: str,
    user_id: str = Depends(require_user),
):
    """Get generation status and result with all intermediate data."""
    gen = get_generation(generation_id)

    if not gen:
        raise HTTPException(status_code=404, detail="Generation not found")

    if gen.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Check in-memory status for active generations
    status_info = _generation_status.get(generation_id, {})
    status = status_info.get("status", "completed" if gen.code else "unknown")

    # Build response with both DB data and live status
    response = {
        "id": gen.id,
        "prompt": gen.prompt,
        "status": status,
        "phase": status_info.get("phase"),
        "code": status_info.get("final_code") or status_info.get("current_code") or gen.code,
        "passed": status_info.get("passed") if status == "completed" else gen.passed,
        "score": status_info.get("score") if status == "completed" else gen.score,
        "iterations": status_info.get("current_iteration") or gen.iterations,
        "error": status_info.get("error"),
        "created_at": gen.created_at.isoformat() if gen.created_at else None,
        # Intermediate data - prefer live status, fallback to DB
        "journeys": status_info.get("journeys") or gen.journeys,
        "tests": status_info.get("tests") or gen.tests,
        "iteration_history": status_info.get("iteration_history", []),
        # Final analysis results from DB
        "static_analysis": gen.static_analysis,
        "runtime_result": gen.runtime_result,
        "judge_result": gen.judge_result,
    }

    # Log key status info (not every poll, just when there's interesting data)
    if status_info.get("phase") or status_info.get("journeys") or status_info.get("iteration_history"):
        logger.debug(f"[{generation_id}] Returning status={status}, phase={response['phase']}, "
                    f"journeys={len(response.get('journeys') or [])}, "
                    f"tests={len(response.get('tests') or [])}, "
                    f"iterations={len(response.get('iteration_history') or [])}")

    return response


@router.get("/apps", response_model=list[GenerationResponse])
async def list_apps(
    user_id: str = Depends(require_user),
    limit: int = 50,
):
    """List user's generated apps."""
    generations = get_user_generations(user_id, limit=limit)

    return [
        GenerationResponse(
            id=gen.id,
            prompt=gen.prompt,
            status="completed" if gen.code else "unknown",
            code=gen.code[:200] + "..." if gen.code and len(gen.code) > 200 else gen.code,
            passed=gen.passed,
            score=gen.score,
            iterations=gen.iterations,
        )
        for gen in generations
    ]


@router.get("/apps/{generation_id}", response_model=GenerationDetailResponse)
async def get_app(
    generation_id: str,
    user_id: str = Depends(require_user),
):
    """Get a specific generated app."""
    return await get_generation_status(generation_id, user_id)


@router.delete("/apps/{generation_id}")
async def delete_app(
    generation_id: str,
    user_id: str = Depends(require_user),
):
    """Delete a generated app."""
    gen = get_generation(generation_id)

    if not gen:
        raise HTTPException(status_code=404, detail="Generation not found")

    if gen.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Delete from database
    delete_generation(generation_id)

    # Also remove from in-memory status if present
    _generation_status.pop(generation_id, None)

    logger.info(f"[{generation_id}] Deleted by user {user_id}")
    return {"message": "Deleted"}
