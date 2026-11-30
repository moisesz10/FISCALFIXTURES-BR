"""Secure local XSD schema validator."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from lxml import etree

from fiscalfixtures.exceptions import ValidationError


def create_secure_xml_parser() -> etree.XMLParser:
    """Create an lxml XMLParser hardened against XXE, DTD, and huge-tree attacks."""
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        dtd_validation=False,
        load_dtd=False,
        huge_tree=False,
    )


class SchemaValidator:
    """Validates parsed XML elements against a user-supplied local XSD file."""

    def __init__(self, xsd_path: str | Path) -> None:
        """Load and compile a local XSD schema securely."""
        path = Path(xsd_path)
        if not path.is_file():
            raise ValidationError(f"XSD schema file not found: '{path}'.")

        parser = create_secure_xml_parser()
        try:
            schema_doc = etree.parse(str(path), parser)
            self._schema = etree.XMLSchema(schema_doc)
        except (etree.XMLSyntaxError, etree.XMLSchemaParseError) as exc:
            raise ValidationError(f"Failed to parse XSD schema '{path}': {exc}") from exc

    def validate(self, xml_root: etree._Element) -> list[str]:
        """Validate an XML element tree against the compiled XSD schema."""
        if self._schema.validate(xml_root):
            return []
        errors = cast(Iterable[Any], self._schema.error_log)
        return [f"Line {err.line}: {err.message}" for err in errors]
