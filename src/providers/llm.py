"""LLM Provider using LiteLLM for multi-provider support."""

import litellm
from litellm import acompletion
from dataclasses import dataclass
from typing import Optional
import json
import re
import logging

logger = logging.getLogger(__name__)

# Suppress LiteLLM logging
litellm.suppress_debug_info = True


@dataclass
class LLMResponse:
    """Standardized LLM response."""
    content: str
    model: str
    usage: dict


def repair_json(text: str) -> str:
    """Attempt to repair common JSON issues from LLM responses."""
    # Remove any leading/trailing whitespace
    text = text.strip()

    # Remove markdown code blocks
    if text.startswith("```json"):
        text = text[7:]
    if text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()

    # Try to find JSON object or array bounds
    start_obj = text.find('{')
    start_arr = text.find('[')

    if start_obj == -1 and start_arr == -1:
        return text

    # Determine if it's an object or array
    if start_arr != -1 and (start_obj == -1 or start_arr < start_obj):
        # It's an array
        start = start_arr
        end_char = ']'
    else:
        # It's an object
        start = start_obj
        end_char = '}'

    # Find matching end
    depth = 0
    in_string = False
    escape = False
    end = -1

    for i, c in enumerate(text[start:], start):
        if escape:
            escape = False
            continue
        if c == '\\':
            escape = True
            continue
        if c == '"' and not escape:
            in_string = not in_string
            continue
        if in_string:
            continue
        if c == '{' or c == '[':
            depth += 1
        elif c == '}' or c == ']':
            depth -= 1
            if depth == 0:
                end = i + 1
                break

    if end != -1:
        text = text[start:end]
    else:
        # Try to close unclosed structures
        text = text[start:]
        # Count unclosed braces/brackets
        open_braces = text.count('{') - text.count('}')
        open_brackets = text.count('[') - text.count(']')

        # Check for unterminated strings
        in_string = False
        for i, c in enumerate(text):
            if c == '\\' and i + 1 < len(text):
                continue
            if c == '"' and (i == 0 or text[i-1] != '\\'):
                in_string = not in_string

        if in_string:
            text += '"'

        # Close arrays and objects
        text += ']' * open_brackets
        text += '}' * open_braces

    return text


class LLMProvider:
    """
    Unified LLM provider using LiteLLM.

    Supports any model string that LiteLLM supports:
    - "gemini/gemini-2.5-pro-preview-05-06"
    - "gpt-4o"
    - "claude-3-5-sonnet-20241022"
    - etc.
    """

    def __init__(self, model: str):
        self.model = model

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Generate a completion from the LLM."""
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        kwargs = {
            "model": self.model,
            "messages": messages,
        }

        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        logger.info(f"[LLM] Calling {self.model} with {len(prompt)} char prompt")

        response = await acompletion(**kwargs)

        content = response.choices[0].message.content
        logger.info(f"[LLM] Response received: {len(content)} chars")
        logger.debug(f"[LLM] Raw response:\n{content[:2000]}...")

        return LLMResponse(
            content=content,
            model=response.model,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        )

    async def generate_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        retries: int = 2,
    ) -> dict:
        """Generate and parse JSON response with repair and retry logic."""
        last_error = None

        for attempt in range(retries + 1):
            try:
                response = await self.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    json_mode=True,
                )

                content = response.content.strip()
                logger.info(f"[LLM] JSON attempt {attempt + 1}: parsing {len(content)} chars")

                # First try direct parse
                try:
                    return json.loads(content)
                except json.JSONDecodeError as e:
                    logger.warning(f"[LLM] Direct JSON parse failed: {e}")
                    logger.warning(f"[LLM] Raw content around error:\n{content[max(0, e.pos-100):e.pos+100]}")

                # Try repair
                repaired = repair_json(content)
                logger.info(f"[LLM] Attempting repaired JSON ({len(repaired)} chars)")

                try:
                    result = json.loads(repaired)
                    logger.info(f"[LLM] Repaired JSON parsed successfully")
                    return result
                except json.JSONDecodeError as e:
                    logger.error(f"[LLM] Repaired JSON also failed: {e}")
                    logger.error(f"[LLM] Repaired content:\n{repaired[:1000]}")
                    last_error = e

            except Exception as e:
                logger.error(f"[LLM] Attempt {attempt + 1} failed: {e}")
                last_error = e

            if attempt < retries:
                logger.info(f"[LLM] Retrying... ({attempt + 2}/{retries + 1})")

        # Final fallback: try to extract any JSON-like structure
        logger.warning("[LLM] All attempts failed, trying regex extraction")
        try:
            # Try to find any JSON object in the response
            match = re.search(r'\{[\s\S]*\}', response.content)
            if match:
                return json.loads(match.group())
            match = re.search(r'\[[\s\S]*\]', response.content)
            if match:
                return json.loads(match.group())
        except:
            pass

        raise last_error or ValueError("Failed to parse JSON from LLM response")


# Provider instances cache
_providers: dict[str, LLMProvider] = {}


def get_llm(model: str) -> LLMProvider:
    """Get or create an LLM provider instance."""
    if model not in _providers:
        _providers[model] = LLMProvider(model)

    return _providers[model]
