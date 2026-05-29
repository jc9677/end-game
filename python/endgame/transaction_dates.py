from __future__ import annotations

from datetime import date
from typing import Iterable


class TransactionDatePattern:
    def __init__(self, pattern: str) -> None:
        self.pattern = pattern.strip()
        if ".." in self.pattern:
            start, end = [part.strip() for part in self.pattern.split("..", 1)]
            self.start = self._parse_date_or_wildcard(start)
            self.end = self._parse_date_or_wildcard(end)
        else:
            self.start = self._parse_date_or_wildcard(self.pattern)
            self.end = None

    def _parse_date_or_wildcard(self, token: str) -> str | date | None:
        if token == "":
            return None
        if token.startswith("*-"):
            return token
        if len(token) == 7 and token[4] == "-":
            return date.fromisoformat(token + "-01")
        if len(token) == 10 and token[4] == "-" and token[7] == "-":
            return date.fromisoformat(token)
        return token

    def matches(self, current: date) -> bool:
        if self.end is not None:
            return self._matches_start(current) and self._matches_end(current)
        return self._matches_start(current)

    def _matches_start(self, current: date) -> bool:
        if self.start is None:
            return True
        if isinstance(self.start, date):
            return current >= self.start
        if isinstance(self.start, str):
            return self._matches_wildcard(current, self.start)
        return False

    def _matches_end(self, current: date) -> bool:
        if self.end is None:
            return True
        if isinstance(self.end, date):
            return current <= self.end
        if isinstance(self.end, str):
            return self._matches_wildcard(current, self.end)
        return False

    def _matches_wildcard(self, current: date, wildcard: str) -> bool:
        if not wildcard.startswith("*-"):
            return False
        parts = wildcard[2:].split("-")
        if len(parts) == 1:
            return current.month == int(parts[0])
        if len(parts) == 2:
            return current.month == int(parts[0]) and current.day == int(parts[1])
        return False


class TransactionDates:
    def __init__(self, control: str | list[str]) -> None:
        if isinstance(control, list):
            raw_control = "|".join(str(part) for part in control)
        else:
            raw_control = control
        raw_parts = [part.strip() for part in raw_control.replace(",", "|").split("|") if part.strip()]
        self.patterns = [TransactionDatePattern(part) for part in raw_parts]

    def matches(self, current: date) -> bool:
        return any(pattern.matches(current) for pattern in self.patterns)
