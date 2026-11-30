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
DEFAULT_MAX_XSD_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_XSD_IMPORTS = 64
DEFAULT_MAX_XSD_DEPTH = 16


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


def _validate_local_xsd_graph(
    entry_xsd: Path,
    allowed_root: Path,
    *,
    max_bytes: int = DEFAULT_MAX_XSD_BYTES,
    max_imports: int = DEFAULT_MAX_XSD_IMPORTS,
    max_depth: int = DEFAULT_MAX_XSD_DEPTH,
) -> None:
    """Recursively verify XSD imports/includes stay inside ``allowed_root``."""
    visited: set[Path] = set()
    stack: list[tuple[Path, int, frozenset[Path]]] = [(entry_xsd, 1, frozenset())]
    parser = create_secure_xml_parser()

    while stack:
        current_raw, depth, ancestors = stack.pop()
        if depth > max_depth:
            raise ValidationError(f"XSD import depth exceeds maximum allowed limit ({max_depth}).")
        if current_raw.is_symlink():
            raise ValidationError(
                f"Symlink XSD file is not permitted for security: '{current_raw}'."
            )
        current = current_raw.resolve()
        if current in ancestors:
            raise ValidationError(f"Cyclic XSD import/include detected involving '{current}'.")
        if current in visited:
            continue
        visited.add(current)
        if len(visited) > max_imports:
            raise ValidationError(
                f"XSD import count exceeds maximum allowed limit ({max_imports})."
            )

        if current != allowed_root and allowed_root not in current.parents:
            raise ValidationError(
                f"XSD reference '{current}' escapes allowed directory '{allowed_root}'."
            )
        if not current.is_file():
            raise ValidationError(f"Referenced XSD file not found: '{current}'.")

        size = current.stat().st_size
        if size > max_bytes:
            raise ValidationError(
                f"XSD file '{current}' ({size} bytes) exceeds max size ({max_bytes} bytes)."
            )

        raw_bytes = current.read_bytes()
        if _FORBIDDEN_XSD_DECL_RE.search(raw_bytes):
            raise ValidationError(
                f"XSD file '{current}' contains forbidden <!DOCTYPE or <!ENTITY declarations."
            )

        try:
            doc = etree.fromstring(raw_bytes, parser=parser)
        except etree.XMLSyntaxError as exc:
            raise ValidationError(f"Failed to parse XSD schema '{current}': {exc}") from exc

        next_ancestors = ancestors | {current}
        for elem in doc.iter():
            tag = str(cast(Any, elem).tag)
            local = tag.split("}", 1)[1] if "}" in tag else tag
            if local not in {"import", "include", "redefine"}:
                continue
            loc = elem.get("schemaLocation")
            if not loc:
                continue
            if "://" in loc or loc.startswith("/") or "\\" in loc or "\x00" in loc:
                raise ValidationError(
                    f"Disallowed schemaLocation '{loc}' in '{current}': "
                    "only relative local paths are permitted."
                )
            raw_target = current.parent / loc
            if raw_target.is_symlink():
                raise ValidationError(
                    f"Symlink schemaLocation '{loc}' in '{current}' is not permitted."
                )
            target = raw_target.resolve()
            if allowed_root not in target.parents:
                raise ValidationError(
                    f"schemaLocation '{loc}' in '{current}' escapes '{allowed_root}'."
                )
            stack.append((raw_target, depth + 1, next_ancestors))


class SchemaValidator:
    """Validates parsed XML elements against a user-supplied local XSD file."""

    def __init__(
        self,
        xsd_path: str | Path,
        *,
        expected_sha256: str | None = None,
        max_bytes: int = DEFAULT_MAX_XSD_BYTES,
        max_imports: int = DEFAULT_MAX_XSD_IMPORTS,
        max_depth: int = DEFAULT_MAX_XSD_DEPTH,
    ) -> None:
        """Load and compile a local XSD schema securely."""
        raw_path = Path(xsd_path)
        if raw_path.is_symlink():
            raise ValidationError(f"Symlink XSD file is not permitted: '{raw_path}'.")
        path = raw_path.resolve()
        if not path.is_file():
            raise ValidationError(f"XSD schema file not found: '{path}'.")

        _validate_local_xsd_graph(
            raw_path,
            path.parent,
            max_bytes=max_bytes,
            max_imports=max_imports,
            max_depth=max_depth,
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
