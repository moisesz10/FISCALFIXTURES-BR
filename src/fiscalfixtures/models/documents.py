"""Base types and protocols for modular fiscal document support."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable


class DocumentType(StrEnum):
    """Supported and planned Brazilian electronic fiscal document types."""

    NFE = "nfe"
    NFCE = "nfce"
    CTE = "cte"
    MDFE = "mdfe"


@runtime_checkable
class DocumentGenerator(Protocol):
    """Protocol implemented by fiscal XML document generators."""

    def generate(self, *, scenario: str = "basic") -> str:
        """Generate a fictional XML document for testing."""
        ...
