"""Small dependency-free YAML subset used for entity frontmatter.

The canonical files use simple YAML: scalars, nested mappings and lists.  The
codec deliberately preserves values as strings for dates and timestamps so
that a write cannot silently change the data model.
"""

from __future__ import annotations

import ast
import json
import re
from typing import Any


def _scalar(value: str) -> Any:
    value = value.strip()
    if not value:
        return None
    if value in {"null", "Null", "NULL", "~"}:
        return None
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value.startswith(("\"", "'")) and value[-1:] == value[0]:
        try:
            return ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            inner = value[1:-1].strip()
            return [] if not inner else [_scalar(part) for part in inner.split(",")]
    if value.startswith("{") and value.endswith("}"):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    if re.fullmatch(r"[-+]?\d+", value):
        return int(value)
    if re.fullmatch(r"[-+]?(?:\d+\.\d*|\d*\.\d+)", value):
        return float(value)
    return value


def loads(text: str) -> dict[str, Any]:
    """Parse the supported frontmatter YAML subset."""
    lines = [(len(raw) - len(raw.lstrip(" ")), raw.strip()) for raw in text.splitlines() if raw.strip() and not raw.lstrip().startswith("#")]

    def block(position: int, indent: int) -> tuple[Any, int]:
        if position >= len(lines) or lines[position][0] < indent:
            return {}, position
        is_list = lines[position][0] == indent and lines[position][1].startswith("-")
        result: Any = [] if is_list else {}
        while position < len(lines):
            current_indent, content = lines[position]
            if current_indent < indent or current_indent != indent or content.startswith("-") != is_list:
                break
            if is_list:
                if content == "-":
                    value, position = block(position + 1, lines[position + 1][0] if position + 1 < len(lines) else indent + 2)
                else:
                    value, position = _scalar(content[1:].strip()), position + 1
                result.append(value)
                continue
            if ":" not in content:
                raise ValueError(f"Invalid YAML line: {content}")
            key, raw_value = content.split(":", 1)
            key = key.strip().strip("\"'")
            raw_value = raw_value.strip()
            position += 1
            if raw_value:
                result[key] = _scalar(raw_value)
            elif position < len(lines) and lines[position][0] > indent:
                value, position = block(position, lines[position][0])
                result[key] = value
            else:
                result[key] = None
        return result, position

    parsed, _ = block(0, lines[0][0] if lines else 0)
    if not isinstance(parsed, dict):
        raise ValueError("YAML frontmatter must be a mapping")
    return parsed


def _quote(value: str) -> str:
    if value == "":
        return '""'
    if re.fullmatch(r"[A-Za-z0-9_./+@:-]+", value) and value.lower() not in {"true", "false", "null", "none"}:
        return value
    return json.dumps(value, ensure_ascii=False)


def dumps(data: dict[str, Any]) -> str:
    lines: list[str] = []

    def emit(mapping: dict[str, Any], indent: int) -> None:
        for key, value in mapping.items():
            prefix = " " * indent + str(key) + ":"
            if isinstance(value, dict):
                if not value:
                    lines.append(prefix)
                else:
                    lines.append(prefix)
                    emit(value, indent + 2)
            elif isinstance(value, list):
                if not value:
                    lines.append(prefix + " []")
                else:
                    lines.append(prefix)
                    for item in value:
                        if isinstance(item, dict):
                            lines.append(" " * (indent + 2) + "-")
                            emit(item, indent + 4)
                        else:
                            lines.append(" " * (indent + 2) + "- " + format_value(item))
            else:
                lines.append(prefix + " " + format_value(value))

    def format_value(value: Any) -> str:
        if value is None:
            return ""
        if value is True:
            return "true"
        if value is False:
            return "false"
        if isinstance(value, (int, float)):
            return str(value)
        return _quote(str(value))

    emit(data, 0)
    return "\n".join(lines) + "\n"
