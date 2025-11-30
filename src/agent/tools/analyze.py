"""Analysis tools: static analyzer and runtime executor."""

import json
import subprocess
import tempfile
import re
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class StaticAnalysisResult:
    """Result from static analysis."""
    passed: bool
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    api_usage: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "violations": self.violations,
            "warnings": self.warnings,
            "api_usage": self.api_usage,
        }


@dataclass
class RuntimeResult:
    """Result from runtime execution."""
    passed: bool
    errors: list[str] = field(default_factory=list)
    console_logs: list[str] = field(default_factory=list)
    api_calls: list[dict] = field(default_factory=list)
    test_results: list[dict] = field(default_factory=list)
    dom_snapshot: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "errors": self.errors,
            "console_logs": self.console_logs,
            "api_calls": self.api_calls,
            "test_results": self.test_results,
            "dom_snapshot": self.dom_snapshot,
        }


class StaticAnalyzerTool:
    """Performs static analysis on generated code."""

    # Forbidden API patterns
    FORBIDDEN_APIS = [
        (r'\bfetch\s*\(', 'fetch() is forbidden - use textGen/imageGen'),
        (r'\bXMLHttpRequest\b', 'XMLHttpRequest is forbidden'),
        (r'\blocalStorage\b', 'localStorage is forbidden - use getState/saveState'),
        (r'\bsessionStorage\b', 'sessionStorage is forbidden - use getState/saveState'),
        (r'\beval\s*\(', 'eval() is forbidden - security risk'),
        (r'\bnew\s+Function\s*\(', 'new Function() is forbidden - security risk'),
    ]

    # Required await patterns
    ASYNC_APIS = ['getState', 'saveState', 'textGen', 'imageGen']

    def run(self, code: str) -> StaticAnalysisResult:
        """Analyze code for violations and issues."""
        violations = []
        warnings = []
        api_usage = {api: 0 for api in self.ASYNC_APIS}

        # Extract JavaScript from HTML
        js_code = self._extract_js(code)

        # Check for forbidden APIs
        for pattern, message in self.FORBIDDEN_APIS:
            if re.search(pattern, js_code):
                violations.append(message)

        # Check API usage and await
        for api in self.ASYNC_APIS:
            # Count usage
            usage_pattern = rf'\b{api}\s*\('
            matches = re.findall(usage_pattern, js_code)
            api_usage[api] = len(matches)

            # Check if awaited
            if len(matches) > 0:
                await_pattern = rf'await\s+{api}\s*\('
                await_matches = re.findall(await_pattern, js_code)
                if len(await_matches) < len(matches):
                    violations.append(f'{api}() must be awaited')

        # Check for basic syntax issues using simple heuristics
        if js_code.count('{') != js_code.count('}'):
            warnings.append('Mismatched curly braces detected')
        if js_code.count('(') != js_code.count(')'):
            warnings.append('Mismatched parentheses detected')

        # Check for common issues
        if 'document.write' in js_code:
            violations.append('document.write is not recommended')

        passed = len(violations) == 0

        return StaticAnalysisResult(
            passed=passed,
            violations=violations,
            warnings=warnings,
            api_usage=api_usage,
        )

    def _extract_js(self, html: str) -> str:
        """Extract JavaScript from HTML."""
        js_parts = []

        # Extract from <script> tags
        script_pattern = r'<script[^>]*>(.*?)</script>'
        matches = re.findall(script_pattern, html, re.DOTALL | re.IGNORECASE)
        js_parts.extend(matches)

        # Extract inline handlers
        handler_pattern = r'on\w+="([^"]*)"'
        handlers = re.findall(handler_pattern, html)
        js_parts.extend(handlers)

        return '\n'.join(js_parts)


class RuntimeExecutorTool:
    """Executes code in jsdom environment."""

    def __init__(self):
        # Find jsdom_runner.js relative to this file
        self.runner_path = Path(__file__).parent.parent.parent / "runtime" / "jsdom_runner.js"

    def run(self, code: str, tests: list[dict] = None) -> RuntimeResult:
        """Execute code in jsdom and run tests."""

        # Write code to temp file
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.html',
            delete=False,
            encoding='utf-8'
        ) as f:
            f.write(code)
            html_path = f.name

        # Write tests to temp file if provided
        tests_path = None
        if tests:
            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix='.json',
                delete=False,
                encoding='utf-8'
            ) as f:
                json.dump({"tests": tests}, f)
                tests_path = f.name

        try:
            # Run jsdom_runner.js
            cmd = ['node', str(self.runner_path), html_path]
            if tests_path:
                cmd.append(tests_path)

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                cwd=str(self.runner_path.parent.parent.parent),
                encoding='utf-8',
                errors='replace',
            )

            if result.returncode != 0:
                return RuntimeResult(
                    passed=False,
                    errors=[f"Runtime error: {result.stderr}"],
                )

            # Parse output
            try:
                output = json.loads(result.stdout)
            except json.JSONDecodeError:
                return RuntimeResult(
                    passed=False,
                    errors=[f"Failed to parse runtime output: {result.stdout[:500]}"],
                )

            # Extract results
            errors = [e.get('message', str(e)) for e in output.get('execution', {}).get('errors', [])]
            console_logs = [l.get('message', str(l)) for l in output.get('execution', {}).get('consoleLogs', [])]
            api_calls = output.get('execution', {}).get('apiCalls', [])
            test_results = output.get('tests', [])
            dom_snapshot = output.get('dom', {}).get('initial', {})

            # Determine if passed
            # Filter out certain expected errors
            critical_errors = [e for e in errors if 'forbidden_api' not in e.lower()]
            tests_passed = all(t.get('passed', False) for t in test_results) if test_results else True
            passed = len(critical_errors) == 0 and tests_passed

            return RuntimeResult(
                passed=passed,
                errors=errors,
                console_logs=console_logs,
                api_calls=api_calls,
                test_results=test_results,
                dom_snapshot=dom_snapshot,
            )

        except subprocess.TimeoutExpired:
            return RuntimeResult(
                passed=False,
                errors=["Runtime execution timed out"],
            )
        except Exception as e:
            return RuntimeResult(
                passed=False,
                errors=[f"Runtime execution failed: {str(e)}"],
            )
        finally:
            # Cleanup temp files
            Path(html_path).unlink(missing_ok=True)
            if tests_path:
                Path(tests_path).unlink(missing_ok=True)
