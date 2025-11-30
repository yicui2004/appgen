"""Generation tools: journeys, tests, and code."""

import json
from dataclasses import dataclass
from typing import Optional

from ...providers import get_llm
from ...config import get_config
from ..prompts import (
    CODE_GEN_SYSTEM_PROMPT,
    CODE_GEN_REFINEMENT_PROMPT,
    JOURNEY_GEN_PROMPT,
    TEST_GEN_PROMPT,
    MANDATORY_JOURNEYS,
    MANDATORY_CODE_QUALITY_TESTS,
)


@dataclass
class JourneyResult:
    """Result from journey generation."""
    app_name: str
    is_crud_app: bool
    journeys: list[dict]
    raw: dict


@dataclass
class TestResult:
    """Result from test generation."""
    tests: list[dict]
    test_runner: str
    raw: dict


@dataclass
class CodeResult:
    """Result from code generation."""
    code: str
    iteration: int


class JourneyGeneratorTool:
    """Generates user journeys from a prompt."""

    def __init__(self):
        config = get_config()
        self.llm = get_llm(config.models.journey_gen)

    async def run(self, prompt: str) -> JourneyResult:
        """Generate user journeys for an app."""
        full_prompt = JOURNEY_GEN_PROMPT.format(prompt=prompt)

        result = await self.llm.generate_json(full_prompt)

        # Inject mandatory journeys
        journeys = MANDATORY_JOURNEYS + result.get("journeys", [])

        return JourneyResult(
            app_name=result.get("app_name", "App"),
            is_crud_app=result.get("is_crud_app", False),
            journeys=journeys,
            raw=result,
        )


class TestGeneratorTool:
    """Generates runtime tests from journeys."""

    def __init__(self):
        config = get_config()
        self.llm = get_llm(config.models.journey_gen)

    async def run(self, prompt: str, journeys: list[dict]) -> TestResult:
        """Generate runtime tests for journeys."""
        journeys_text = json.dumps(journeys, indent=2)
        full_prompt = TEST_GEN_PROMPT.format(prompt=prompt, journeys=journeys_text)

        result = await self.llm.generate_json(full_prompt)

        # Inject mandatory code quality tests
        tests = MANDATORY_CODE_QUALITY_TESTS + result.get("tests", [])

        return TestResult(
            tests=tests,
            test_runner=result.get("test_runner", ""),
            raw=result,
        )


class CodeGeneratorTool:
    """Generates HTML/CSS/JS code from prompt, journeys, and tests."""

    def __init__(self):
        config = get_config()
        self.llm = get_llm(config.models.code_gen)

    async def run(
        self,
        prompt: str,
        journeys: list[dict] = None,
        tests: list[dict] = None,
        feedback: dict = None,
        preferences_context: str = "",
        patterns_context: str = "",
        iteration: int = 1,
    ) -> CodeResult:
        """Generate code for an app."""

        # Format journeys for prompt
        journeys_text = ""
        if journeys:
            journeys_text = self._format_journeys(journeys)

        # Format tests for prompt
        tests_text = ""
        if tests:
            tests_text = self._format_tests(tests)

        # Build user prompt
        if feedback:
            issues = "\n".join(f"- {issue}" for issue in feedback.get("issues", []))
            suggestions = "\n".join(f"- {s}" for s in feedback.get("suggestions", []))
            failed_tests = self._format_failed_tests(feedback.get("test_results", []))

            user_prompt = f"""Original requirement: {prompt}

{preferences_context}

{patterns_context}

{journeys_text}

{tests_text}

Previous code:
```html
{feedback.get("previous_code", "")[:10000]}
```

{CODE_GEN_REFINEMENT_PROMPT.format(
    issues=issues or "None specified",
    suggestions=suggestions or "None specified",
    failed_tests=failed_tests or "None"
)}"""
        else:
            user_prompt = f"""Create this app: {prompt}

{preferences_context}

{patterns_context}

{journeys_text}

{tests_text}

## IMPORTANT REQUIREMENTS:
1. The app must be fully functional. All buttons must work.
2. All game mechanics must be complete and playable.
3. If this is a CRUD app (notes, lists, wishes, etc.):
   - Every item MUST have a visible delete button
   - Every item MUST have an edit option
   - Create/Add functionality must always be accessible
4. All UI elements must fit within 375px width mobile screen.
5. Use the exact element IDs specified in the tests above.
"""

        response = await self.llm.generate(
            prompt=user_prompt,
            system_prompt=CODE_GEN_SYSTEM_PROMPT,
        )

        code = self._clean_code(response.content)

        return CodeResult(code=code, iteration=iteration)

    def _format_journeys(self, journeys: list[dict]) -> str:
        """Format journeys for inclusion in prompt."""
        lines = ["## User Journeys to Support\n"]

        for j in journeys:
            lines.append(f"### {j.get('name', 'Journey')}")
            lines.append(f"{j.get('description', '')}\n")
            lines.append("Steps:")
            for i, step in enumerate(j.get("steps", []), 1):
                lines.append(f"  {i}. Action: {step.get('action', '')}")
                lines.append(f"     Expected: {step.get('expected', '')}")
            lines.append(f"\nSuccess: {j.get('success_criteria', '')}\n")

        return "\n".join(lines)

    def _format_tests(self, tests: list[dict]) -> str:
        """Format tests for inclusion in prompt."""
        mandatory = [t for t in tests if t.get("name", "").startswith("Code Quality:")]
        feature = [t for t in tests if not t.get("name", "").startswith("Code Quality:")]

        parts = [
            "",
            "## Runtime Tests (CRITICAL - your code MUST pass these)",
            "",
            "### MANDATORY Code Quality Tests",
            "Your code WILL be tested for these patterns:",
            "1. **DOM Element Caching**: You MUST have a global `els` object",
            "2. **Error Handling**: Must have try-catch blocks and error display elements",
            "",
        ]

        for test in mandatory:
            parts.append(f"#### {test.get('name', 'Test')}")

        parts.append("")
        parts.append("### Feature Tests")
        parts.append("")

        for test in feature:
            parts.append(f"#### {test.get('name', 'Test')}")
            code = test.get("code", "")
            parts.append("")
            parts.append("```javascript")
            parts.append(code)
            parts.append("```")
            parts.append("")

        return "\n".join(parts)

    def _format_failed_tests(self, test_results: list[dict]) -> str:
        """Format failed tests for refinement prompt."""
        failed = [t for t in test_results if not t.get("passed")]
        if not failed:
            return "None"

        return "\n".join(
            f"- {t.get('name', 'Test')}: {t.get('error', t.get('details', 'Failed'))}"
            for t in failed[:5]
        )

    def _clean_code(self, code: str) -> str:
        """Remove markdown wrappers from generated code."""
        code = code.strip()
        if code.startswith("```html"):
            code = code[7:]
        elif code.startswith("```"):
            code = code[3:]
        if code.endswith("```"):
            code = code[:-3]
        return code.strip()
