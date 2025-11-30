"""AppGen Agent Core - orchestrates the code generation pipeline."""

import logging
from dataclasses import dataclass, field
from typing import Optional

from ..config import get_config
from ..memory import VectorStore, get_vector_store, PreferenceManager
from ..db import create_generation, update_generation
from .tools import (
    JourneyGeneratorTool,
    TestGeneratorTool,
    CodeGeneratorTool,
    StaticAnalyzerTool,
    RuntimeExecutorTool,
    JudgeTool,
)
from .tools.analyze import StaticAnalysisResult, RuntimeResult
from .tools.judge import JudgeResult

logger = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    """Complete result of a code generation."""
    id: str
    prompt: str
    code: str
    passed: bool
    score: float = 0.0
    iterations: int = 1

    # Intermediate results
    journeys: list[dict] = field(default_factory=list)
    tests: list[dict] = field(default_factory=list)
    static_analysis: Optional[StaticAnalysisResult] = None
    runtime_result: Optional[RuntimeResult] = None
    judge_result: Optional[JudgeResult] = None

    # Errors
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "prompt": self.prompt,
            "code": self.code,
            "passed": self.passed,
            "score": self.score,
            "iterations": self.iterations,
            "journeys": self.journeys,
            "tests": self.tests,
            "static_analysis": self.static_analysis.to_dict() if self.static_analysis else None,
            "runtime_result": self.runtime_result.to_dict() if self.runtime_result else None,
            "judge_result": self.judge_result.to_dict() if self.judge_result else None,
            "error": self.error,
        }


class AppGenAgent:
    """
    LLM-driven agent for generating front-end code.

    Pipeline:
    1. Retrieve user preferences and similar patterns
    2. Generate user journeys
    3. Generate runtime tests
    4. Generate code (with iteration on failures)
    5. Static analysis
    6. Runtime execution
    7. LLM judge evaluation
    8. Store successful patterns
    """

    def __init__(self):
        config = get_config()
        self.max_iterations = config.generation.max_iterations

        # Initialize tools
        self.journey_gen = JourneyGeneratorTool()
        self.test_gen = TestGeneratorTool()
        self.code_gen = CodeGeneratorTool()
        self.static_analyzer = StaticAnalyzerTool()
        self.runtime_executor = RuntimeExecutorTool()
        self.judge = JudgeTool()

        # Memory
        self.vector_store = get_vector_store()
        self.preference_manager = PreferenceManager()

    async def generate(
        self,
        prompt: str,
        user_id: str,
        generation_id: str = None,
        on_progress: callable = None,
    ) -> GenerationResult:
        """
        Generate code for an app from a natural language prompt.

        Args:
            prompt: One-sentence app description
            user_id: User ID for preference retrieval
            generation_id: Optional ID for the generation record
            on_progress: Optional callback(phase, data) for progress updates

        Returns:
            GenerationResult with code and all intermediate results
        """
        import uuid
        generation_id = generation_id or str(uuid.uuid4())[:8]

        def report(phase: str, data: dict = None):
            """Report progress to callback if provided."""
            logger.info(f"[{generation_id}] Phase: {phase}")
            if on_progress:
                on_progress(phase, data)

        logger.info(f"[{generation_id}] Starting generation for: {prompt[:50]}...")

        result = GenerationResult(
            id=generation_id,
            prompt=prompt,
            code="",
            passed=False,
        )

        try:
            # Step 1: Retrieve context
            report("preferences")
            logger.info(f"[{generation_id}] Retrieving user preferences and patterns...")
            preferences = self.preference_manager.get_user_preferences(user_id)
            preferences_context = preferences.to_prompt_context()

            patterns = self.preference_manager.get_relevant_patterns(user_id, prompt)
            patterns_context = ""
            if patterns:
                patterns_context = "Similar patterns from your history:\n"
                for p in patterns[:3]:
                    patterns_context += f"- {p.document}\n"

            # Step 2: Generate journeys
            report("journeys")
            logger.info(f"[{generation_id}] Generating user journeys...")
            journey_result = await self.journey_gen.run(prompt)
            result.journeys = journey_result.journeys
            logger.info(f"[{generation_id}] Generated {len(result.journeys)} journeys")
            report("journeys", {"journeys": result.journeys})

            # Step 3: Generate tests
            report("tests")
            logger.info(f"[{generation_id}] Generating runtime tests...")
            test_result = await self.test_gen.run(prompt, result.journeys)
            result.tests = test_result.tests
            logger.info(f"[{generation_id}] Generated {len(result.tests)} tests")
            report("tests", {"tests": result.tests})

            # Step 4-7: Code generation with iteration
            best_code = ""
            best_score = 0.0
            best_passed = False

            feedback = None
            for iteration in range(1, self.max_iterations + 1):
                logger.info(f"[{generation_id}] Iteration {iteration}/{self.max_iterations}")
                report("coding", {"current_iteration": iteration})

                # Step 4: Generate code
                code_result = await self.code_gen.run(
                    prompt=prompt,
                    journeys=result.journeys,
                    tests=result.tests,
                    feedback=feedback,
                    preferences_context=preferences_context,
                    patterns_context=patterns_context,
                    iteration=iteration,
                )
                result.code = code_result.code
                result.iterations = iteration
                logger.info(f"[{generation_id}] Generated {len(result.code)} chars of code")

                # Step 5: Static analysis
                report("analyzing")
                logger.info(f"[{generation_id}] Running static analysis...")
                result.static_analysis = self.static_analyzer.run(result.code)
                logger.info(f"[{generation_id}] Static: passed={result.static_analysis.passed}")

                # Step 6: Runtime execution
                report("testing")
                logger.info(f"[{generation_id}] Running runtime executor...")
                result.runtime_result = self.runtime_executor.run(result.code, result.tests)
                logger.info(f"[{generation_id}] Runtime: passed={result.runtime_result.passed}")

                # Calculate iteration metrics
                tests_passed = sum(1 for t in result.runtime_result.test_results if t.get('passed', False))
                total_tests = len(result.runtime_result.test_results)
                current_score = tests_passed / total_tests if total_tests > 0 else 0

                # Report iteration result
                iteration_data = {
                    "iteration": iteration,
                    "code": result.code,
                    "static_passed": result.static_analysis.passed,
                    "static_errors": result.static_analysis.violations,
                    "runtime_passed": result.runtime_result.passed,
                    "runtime_errors": result.runtime_result.errors,
                    "tests_passed": tests_passed,
                    "tests_total": total_tests,
                    "score": current_score,
                }
                report("iteration_complete", {"iteration": iteration_data, "code": result.code})

                # Check if we should stop
                if result.static_analysis.passed and result.runtime_result.passed:
                    result.passed = True
                    logger.info(f"[{generation_id}] All checks passed!")
                    break

                # Track best result
                if current_score > best_score:
                    best_score = current_score
                    best_code = result.code
                    best_passed = result.static_analysis.passed and result.runtime_result.passed

                # Prepare feedback for next iteration
                if iteration < self.max_iterations:
                    feedback = {
                        "issues": result.static_analysis.violations + result.runtime_result.errors,
                        "suggestions": result.static_analysis.warnings,
                        "test_results": result.runtime_result.test_results,
                        "previous_code": result.code,
                    }
                    logger.info(f"[{generation_id}] Iteration {iteration} had issues, retrying...")

            # Use best result if final iteration didn't pass
            if not result.passed and best_code:
                result.code = best_code
                result.passed = best_passed

            # Step 7: Judge evaluation (optional, for scoring)
            if result.code:
                report("judging")
                logger.info(f"[{generation_id}] Running LLM judge...")
                result.judge_result = await self.judge.run(
                    requirement=prompt,
                    code=result.code,
                    static_result=result.static_analysis,
                    runtime_result=result.runtime_result,
                )
                result.score = result.judge_result.score
                logger.info(f"[{generation_id}] Judge score: {result.score}")

            # Step 8: Store successful patterns
            if result.passed and result.score >= 7.0:
                report("storing")
                logger.info(f"[{generation_id}] Storing successful pattern...")
                self.vector_store.add_pattern(
                    pattern_id=generation_id,
                    description=f"{prompt} - {journey_result.app_name}",
                    code=result.code,
                    user_id=user_id,
                    app_type="game" if "game" in prompt.lower() else "app",
                    score=result.score,
                )
                self.preference_manager.learn_from_generation(
                    user_id=user_id,
                    prompt=prompt,
                    code=result.code,
                    score=result.score,
                )

            report("complete")
            logger.info(f"[{generation_id}] Generation complete: passed={result.passed}, score={result.score}")
            return result

        except Exception as e:
            logger.error(f"[{generation_id}] Generation failed: {e}", exc_info=True)
            result.error = str(e)
            report("error", {"error": str(e)})
            return result
