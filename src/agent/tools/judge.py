"""Judge tool for LLM-based code evaluation."""

import json
from dataclasses import dataclass, field

from ...providers import get_llm
from ...config import get_config
from ..prompts import JUDGE_PROMPT
from .analyze import StaticAnalysisResult, RuntimeResult


@dataclass
class JudgeResult:
    """Result from LLM judge evaluation."""
    score: float
    subscores: dict = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "subscores": self.subscores,
            "issues": self.issues,
            "suggestions": self.suggestions,
        }


class JudgeTool:
    """Evaluates generated code using LLM."""

    def __init__(self):
        config = get_config()
        self.llm = get_llm(config.models.judge)

    async def run(
        self,
        requirement: str,
        code: str,
        static_result: StaticAnalysisResult,
        runtime_result: RuntimeResult,
    ) -> JudgeResult:
        """Evaluate code quality and correctness."""

        prompt = JUDGE_PROMPT.format(
            requirement=requirement,
            code=code[:15000],  # Truncate if too long
            static_results=json.dumps(static_result.to_dict(), indent=2),
            runtime_results=json.dumps(runtime_result.to_dict(), indent=2),
        )

        try:
            result = await self.llm.generate_json(prompt)

            return JudgeResult(
                score=result.get("score", 5),
                subscores=result.get("subscores", {}),
                issues=result.get("issues", []),
                suggestions=result.get("suggestions", []),
            )
        except json.JSONDecodeError as e:
            return JudgeResult(
                score=5,
                subscores={},
                issues=[f"Failed to parse judge response: {str(e)}"],
                suggestions=["Manual review recommended"],
            )
