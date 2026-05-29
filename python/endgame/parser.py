import re
from pathlib import Path
from typing import Any

KEY_VALUE_RE = re.compile(r"^([A-Za-z0-9_\-]+)\s*=\s*(.+)$")
MAPPING_RE = re.compile(r"^(.+?)\s*:\s*(.+)$")
TRANSACTION_RE = re.compile(r"^([A-Za-z0-9_\-]+)\s+(.+?)\s*(?:on|:)\s*(.+)$")
KEY_VALUE_NO_EQ_RE = re.compile(r"^([A-Za-z0-9_\-]+)\s+(.+)$")
UNKEYED_TOKEN_RE = re.compile(r'("[^"]*"|[^"\s]+)')


def parse_scenario_file(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        lines = handle.readlines()
    root: dict[str, Any] = {}
    stack = [root]

    for raw_line in lines:
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

        if line.endswith("{"):
            section_name = line[:-1].strip()
            if section_name.startswith('"') and section_name.endswith('"'):
                section_name = section_name[1:-1]
            section: dict[str, Any] = {"__section__": section_name}
            current = stack[-1]
            if section_name in current:
                existing = current[section_name]
                if isinstance(existing, list):
                    existing.append(section)
                else:
                    current[section_name] = [existing, section]
            else:
                current[section_name] = section
            stack.append(section)
            continue

        if line == "}":
            if len(stack) == 1:
                raise ValueError("Unexpected closing brace in scenario file")
            stack.pop()
            continue

        current = stack[-1]
        if match := KEY_VALUE_RE.match(line):
            key = match.group(1).strip()
            value = _parse_value(match.group(2).strip())
            current[key] = value
            continue

        if match := TRANSACTION_RE.match(line):
            transaction = {
                "type": match.group(1),
                "amount_or_label": _parse_value(match.group(2).strip()),
                "when": match.group(3).strip(),
            }
            current.setdefault("transactions", []).append(transaction)
            continue

        if match := MAPPING_RE.match(line):
            key = match.group(1).strip()
            value = _parse_value(match.group(2).strip())
            current[key] = value
            continue

        if match := KEY_VALUE_NO_EQ_RE.match(line):
            key_candidate = match.group(1).strip()
            if key_candidate.startswith('"') or _is_number(token=key_candidate):
                current.setdefault("_items", []).append(_parse_unkeyed_line(line))
                continue
            key = key_candidate
            value = _parse_value(match.group(2).strip())
            current[key] = value
            continue

        current.setdefault("_items", []).append(_parse_unkeyed_line(line))

    if len(stack) != 1:
        raise ValueError("Unclosed section in scenario file")

    return root


def _is_number(token: str) -> bool:
    try:
        float(token)
        return True
    except ValueError:
        return False


def _parse_unkeyed_line(line: str) -> list[Any]:
    tokens = UNKEYED_TOKEN_RE.findall(line)
    return [_parse_value(token) for token in tokens]


def _parse_value(value: str) -> Any:
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]

    if value.lower() in {"true", "false"}:
        return value.lower() == "true"

    if value.endswith("%"):
        try:
            return float(value[:-1]) / 100.0
        except ValueError:
            return value

    if "," in value and not (value.startswith('"') and value.endswith('"')):
        return [_parse_value(part.strip()) for part in value.split(",") if part.strip()]

    if "_" in value and all(part.replace(".", "", 1).isdigit() for part in value.split("_")):
        return value

    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value
