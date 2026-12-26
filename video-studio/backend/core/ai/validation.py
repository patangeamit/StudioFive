from __future__ import annotations

import json
import re
from typing import TypeVar
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Base error for LLM provider failures."""


class LLMConfigError(LLMError):
    """Raised when a provider is missing required configuration (model, key, endpoint)."""


class LLMResponseValidationError(LLMError):
    """Raised when structured LLM output fails Pydantic validation after retries."""


# Matches HTML space entity &#x20; (case-insensitive) plus common copy-paste artifacts
_HTML_ENTITY_RE = re.compile(r"&#x0*20;", flags=re.IGNORECASE)
_INVISIBLE_CHARS_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
# Odd trailing backslash at end of line (markdown hard line break artifact)
_TRAILING_LINE_BACKSLASH_RE = re.compile(r"((?:\\\\)*)\\[ \t]*(?=\r?\n)")
_VALID_JSON_ESCAPES = {'"', "\\", "/", "b", "f", "n", "r", "t", "u"}
_ESCAPE_TOKEN_RE = re.compile(r"\\(.)")


def _strip_invalid_json_escapes(text: str) -> str:
    return _ESCAPE_TOKEN_RE.sub(
        lambda m: m.group(0) if m.group(1) in _VALID_JSON_ESCAPES else m.group(1),
        text,
    )


def sanitize_raw_json_text(raw_text: str) -> str:
    """Remove common rich-text / markdown copy-paste artifacts without harming valid JSON.

    Specifically:
    - Omits `&#x20;` HTML entity sequences (case-insensitive).
    - Removes zero-width characters and BOM.
    - Removes markdown hard line-break backslashes at the end of lines.
    - Unescapes non-JSON backslash escapes (e.g. \\_, \\{, \\}, \\[, \\], \\-, \\*).
    """
    text = _HTML_ENTITY_RE.sub("", raw_text)
    text = _INVISIBLE_CHARS_RE.sub("", text)
    text = _TRAILING_LINE_BACKSLASH_RE.sub(r"\1", text)
    # Remove a lone trailing backslash at the very end of input
    stripped_len = len(text) - len(text.rstrip("\\"))
    if stripped_len % 2 == 1:
        text = text[:-1]
    text = _strip_invalid_json_escapes(text)
    return text.strip()


def _format_json_decode_error(exc: json.JSONDecodeError, source: str) -> str:
    lines = source.splitlines()
    snippet = ""
    if 1 <= exc.lineno <= len(lines):
        bad_line = lines[exc.lineno - 1]
        # Keep snippet concise and readable
        start = max(0, exc.colno - 40)
        end = min(len(bad_line), exc.colno + 40)
        excerpt = bad_line[start:end]
        pointer_offset = max(0, exc.colno - 1 - start)
        snippet = f"\n  Line {exc.lineno}: {excerpt}\n  {' ' * (len(f'Line {exc.lineno}: ') + pointer_offset)}^"
    return f"Invalid JSON syntax at line {exc.lineno}, column {exc.colno}: {exc.msg}.{snippet}"


def _parse_json_candidate(candidate: str) -> dict:
    parsed = json.loads(candidate)
    if not isinstance(parsed, dict):
        actual_type = type(parsed).__name__
        raise ValueError(
            f"Expected a top-level JSON object ({{...}}), but received {actual_type}."
        )
    return parsed


def extract_json_object(raw_text: str) -> dict:
    """Sanitize and extract a JSON object from raw or markdown-fenced LLM output."""
    cleaned = sanitize_raw_json_text(raw_text)
    if not cleaned:
        raise ValueError("Response is empty after removing formatting artifacts.")

    # 1. Direct parse
    try:
        return _parse_json_candidate(cleaned)
    except json.JSONDecodeError as direct_err:
        first_decode_err = direct_err

    # 2. Markdown code fence ```json ... ```
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
    if fenced:
        fenced_body = sanitize_raw_json_text(fenced.group(1))
        try:
            return _parse_json_candidate(fenced_body)
        except json.JSONDecodeError as fenced_err:
            raise ValueError(_format_json_decode_error(fenced_err, fenced_body)) from fenced_err

    # 3. Outermost {...} block
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        sliced = cleaned[start : end + 1]
        try:
            return _parse_json_candidate(sliced)
        except json.JSONDecodeError as slice_err:
            raise ValueError(_format_json_decode_error(slice_err, sliced)) from slice_err

    raise ValueError(
        "No valid JSON object found in the pasted response. "
        + _format_json_decode_error(first_decode_err, cleaned)
    )


def validate_structured_json(raw_text: str, schema_cls: type[T]) -> T:
    data = extract_json_object(raw_text)
    return schema_cls.model_validate(data)


def format_validation_error(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        lines = []
        for err in exc.errors()[:10]:
            loc = ".".join(str(x) for x in err.get("loc", ())) or "root"
            lines.append(f"- {loc}: {err.get('msg')}")
        return "\n".join(lines)
    return str(exc)
