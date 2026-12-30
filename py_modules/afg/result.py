"""The one shape every operation answers with."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict


class AfgError(Exception):
    """An expected failure. `code` is for the UI, the message is for the person."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Result:
    ok: bool
    data: Dict[str, Any] = field(default_factory=dict)
    code: str = ""
    message: str = ""

    @classmethod
    def success(cls, **data: Any) -> "Result":
        return cls(True, data)

    @classmethod
    def failure(cls, code: str, message: str, **data: Any) -> "Result":
        return cls(False, data, code, message)

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "data": self.data, "code": self.code, "message": self.message}
