"""Secure local XSD schema validator with versioned lookup and integrity verification."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from lxml import etree

from fiscalfixtures.exceptions import ValidationError

_FORBIDDEN_XSD_DECL_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_SAFE_TOKEN_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def create_secure_xml_parser() -> etree.XMLParser:
    """Create an lxml XMLParser hardened against XXE, DTD, and huge-tree attacks."""
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        dtd_validation=False,
        load_dtd=False,
        huge_tree=False,
    )


def compute_file_sha256(file_path: str | Path) -> str:
    """Compute the lowercase hexadecimal SHA-256 digest of a file."""
    path = Path(file_path)
    if not path.is_file():
        raise ValidationError(f"File not found for SHA-256 calculation: '{path}'.")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_schema_integrity(xsd_path: str | Path, expected_sha256: str) -> None:
    """Verify that a local XSD file matches an expected SHA-256 checksum."""
    normalized_expected = expected_sha256.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", normalized_expected):
        raise ValidationError("expected_sha256 must be a valid 64-character hex SHA-256 digest.")

    actual = compute_file_sha256(xsd_path)
    if actual != normalized_expected:
        raise ValidationError(
            f"XSD integrity check failed for '{xsd_path}': "
            f"expected SHA-256 {normalized_expected}, got {actual}."
        )


def resolve_local_schema_path(
    document_type: str,
    version: str = "4.00",
    *,
    schemas_dir: str | Path = "schemas",
) -> Path:
    """Resolve a versioned local XSD schema path safely inside ``schemas_dir``."""
    doc_token = document_type.strip().lower()
    ver_token = version.strip().lower().lstrip("v")
    if not _SAFE_TOKEN_RE.match(doc_token) or not _SAFE_TOKEN_RE.match(ver_token):
        raise ValidationError(
            f"Invalid document_type ('{document_type}') or version ('{version}')."
        )
    if ".." in doc_token or ".." in ver_token:
        raise ValidationError("Path traversal tokens are not allowed in schema identifiers.")

    root = Path(schemas_dir).resolve()
    candidates = [
        root / doc_token / f"v{ver_token}" / f"{doc_token}_v{ver_token}.xsd",
        root / f"{doc_token}_v{ver_token}.xsd",
    ]
    for candidate in candidates:
        resolved = candidate.resolve()
        if root in resolved.parents and resolved.is_file():
            return resolved

    raise ValidationError(
        f"Local XSD schema for '{doc_token}' version '{ver_token}' not found under '{root}'. "
        "Official SEFAZ XSD files are not bundled; see schemas/README.md to download and "
        "verify them locally."
    )


class SchemaValidator:
    """Validates parsed XML elements against a user-supplied local XSD file."""

    def __init__(
        self,
        xsd_path: str | Path,
        *,
        expected_sha256: str | None = None,
    ) -> None:
        """Load and compile a local XSD schema securely."""
        path = Path(xsd_path)
        if not path.is_file():
            raise ValidationError(f"XSD schema file not found: '{path}'.")

        raw_bytes = path.read_bytes()
        if _FORBIDDEN_XSD_DECL_RE.search(raw_bytes):
            raise ValidationError(
                f"XSD file '{path}' contains forbidden <!DOCTYPE or <!ENTITY declarations."
            )

        if expected_sha256 is not None:
            verify_schema_integrity(path, expected_sha256)

        parser = create_secure_xml_parser()
        try:
            schema_doc = etree.parse(str(path), parser)
            self._schema = etree.XMLSchema(schema_doc)
        except (etree.XMLSyntaxError, etree.XMLSchemaParseError) as exc:
            raise ValidationError(f"Failed to parse XSD schema '{path}': {exc}") from exc

    @classmethod
    def from_version(
        cls,
        document_type: str,
        version: str = "4.00",
        *,
        schemas_dir: str | Path = "schemas",
        expected_sha256: str | None = None,
    ) -> SchemaValidator:
        """Load a SchemaValidator from a versioned local schema directory."""
        xsd_path = resolve_local_schema_path(
            document_type,
            version,
            schemas_dir=schemas_dir,
        )
        return cls(xsd_path, expected_sha256=expected_sha256)

    def validate(self, xml_root: etree._Element) -> list[str]:
        """Validate an XML element tree against the compiled XSD schema."""
        if self._schema.validate(xml_root):
            return []
        errors = cast(Iterable[Any], self._schema.error_log)
        return [f"Line {err.line}: {err.message}" for err in errors]
