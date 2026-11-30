"""Multi-stage secure XML validator for Brazilian fiscal documents."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

from lxml import etree

from fiscalfixtures.exceptions import ValidationError
from fiscalfixtures.models.nfe import ValidationResult
from fiscalfixtures.validators.schema_validator import (
    SchemaValidator,
    create_secure_xml_parser,
)

NFE_NAMESPACE = "http://www.portalfiscal.inf.br/nfe"
DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB

# Reject DOCTYPE / ENTITY declarations to block XXE and entity expansion payloads.
_FORBIDDEN_XML_DECL_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)

_REQUIRED_INF_NFE_SECTIONS = ("ide", "emit", "dest", "det", "total", "transp")


def _elem_tag(elem: etree._Element) -> str:
    """Safely extract element tag as str across lxml stub variations."""
    return str(cast(Any, elem).tag)


def _elem_text(elem: etree._Element) -> str | None:
    """Safely extract element text across lxml stub variations."""
    return cast(str | None, cast(Any, elem).text)


def _local_name(tag: str) -> str:
    """Strip XML namespace from a Clark-notation tag."""
    if tag.startswith("{") and "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _extract_namespace(tag: str) -> str | None:
    """Extract XML namespace URI from a Clark-notation tag."""
    if tag.startswith("{") and "}" in tag:
        return tag[1:].split("}", 1)[0]
    return None


def _find_child(parent: etree._Element, name: str, namespace: str | None) -> etree._Element | None:
    """Find a direct child element matching tag name (and namespace if present)."""
    qname = f"{{{namespace}}}{name}" if namespace else name
    return parent.find(qname)


def _findall_children(
    parent: etree._Element, name: str, namespace: str | None
) -> list[etree._Element]:
    """Find all direct child elements matching tag name."""
    qname = f"{{{namespace}}}{name}" if namespace else name
    return parent.findall(qname)


def validate_xml_string(
    xml_content: str | bytes,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Validate an XML string or bytes payload across well-formedness, structural, and XSD."""
    if isinstance(xml_content, str):
        raw_bytes = xml_content.encode("utf-8")
    elif isinstance(xml_content, bytes):
        raw_bytes = xml_content
    else:
        raise ValidationError("xml_content must be str or bytes.")

    if not raw_bytes.strip():
        return ValidationResult(
            is_valid=False,
            errors=["XML input is empty."],
            validation_stage="well_formedness",
        )

    if len(raw_bytes) > max_bytes:
        return ValidationResult(
            is_valid=False,
            errors=[f"XML payload exceeds maximum allowed size of {max_bytes} bytes."],
            validation_stage="well_formedness",
        )

    if _FORBIDDEN_XML_DECL_RE.search(raw_bytes):
        return ValidationResult(
            is_valid=False,
            errors=[
                "Forbidden XML construct detected (<!DOCTYPE or <!ENTITY). "
                "External entities and DTD declarations are disabled for security."
            ],
            validation_stage="well_formedness",
        )

    parser = create_secure_xml_parser()
    try:
        root = etree.fromstring(raw_bytes, parser=parser)
    except etree.XMLSyntaxError as exc:
        return ValidationResult(
            is_valid=False,
            errors=[f"XML syntax error: {exc}"],
            validation_stage="well_formedness",
        )

    return _validate_tree(root, xsd_path=xsd_path, expected_xsd_sha256=expected_xsd_sha256)


def validate_xml_file(
    file_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Read and validate an XML file from disk with size and security checks."""
    path = Path(file_path)
    if not path.is_file():
        return ValidationResult(
            is_valid=False,
            errors=[f"XML file not found: '{path}'."],
            validation_stage="well_formedness",
        )

    size = path.stat().st_size
    if size > max_bytes:
        return ValidationResult(
            is_valid=False,
            errors=[
                f"File '{path}' ({size} bytes) exceeds maximum allowed size ({max_bytes} bytes)."
            ],
            validation_stage="well_formedness",
        )

    return validate_xml_string(
        path.read_bytes(),
        max_bytes=max_bytes,
        xsd_path=xsd_path,
        expected_xsd_sha256=expected_xsd_sha256,
    )


def validate_xml(
    source: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Validate an XML file path or raw XML string.

    If ``source`` is a ``Path`` or a string that does not start with ``<``,
    it is treated as a file path. Otherwise it is validated as raw XML content.
    """
    if isinstance(source, Path):
        return validate_xml_file(
            source,
            max_bytes=max_bytes,
            xsd_path=xsd_path,
            expected_xsd_sha256=expected_xsd_sha256,
        )
    if isinstance(source, str) and source.lstrip().startswith("<"):
        return validate_xml_string(
            source,
            max_bytes=max_bytes,
            xsd_path=xsd_path,
            expected_xsd_sha256=expected_xsd_sha256,
        )
    return validate_xml_file(
        source,
        max_bytes=max_bytes,
        xsd_path=xsd_path,
        expected_xsd_sha256=expected_xsd_sha256,
    )


def _validate_tree(
    root: etree._Element,
    *,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Run structural, basic business-rule, and optional XSD validation on a parsed XML tree."""
    errors: list[str] = []
    warnings: list[str] = []

    root_tag = _elem_tag(root)
    root_name = _local_name(root_tag)
    namespace = _extract_namespace(root_tag)

    if root_name not in {"NFe", "nfeProc"}:
        errors.append(f"Unsupported root element '<{root_name}>'. Expected '<NFe>' or '<nfeProc>'.")
        return ValidationResult(
            is_valid=False,
            errors=errors,
            validation_stage="structural",
        )

    document_type = "NF-e"

    if namespace != NFE_NAMESPACE:
        errors.append(
            f"Invalid or missing NF-e namespace: got '{namespace}', expected '{NFE_NAMESPACE}'."
        )

    if root_name == "nfeProc":
        found_nfe = _find_child(root, "NFe", namespace)
        if found_nfe is None:
            errors.append("Missing <NFe> child inside <nfeProc>.")
            return ValidationResult(
                is_valid=False,
                errors=errors,
                document_type=document_type,
                validation_stage="structural",
            )
        nfe_node = found_nfe
    else:
        nfe_node = root

    inf_nfe = _find_child(nfe_node, "infNFe", namespace)
    if inf_nfe is None:
        errors.append("Missing required <infNFe> element.")
        return ValidationResult(
            is_valid=False,
            errors=errors,
            document_type=document_type,
            validation_stage="structural",
        )

    schema_version = inf_nfe.get("versao")
    if not schema_version:
        errors.append("Missing 'versao' attribute on <infNFe>.")

    for section in _REQUIRED_INF_NFE_SECTIONS:
        if _find_child(inf_nfe, section, namespace) is None:
            errors.append(f"Missing required <{section}> section inside <infNFe>.")

    # Validate numeric fields in <det>/<prod> and <total>/<ICMSTot>
    det_nodes = _findall_children(inf_nfe, "det", namespace)
    sum_v_prod = Decimal("0.00")
    for idx, det in enumerate(det_nodes, start=1):
        prod = _find_child(det, "prod", namespace)
        if prod is None:
            errors.append(f"Missing <prod> inside <det> item #{idx}.")
            continue
        for num_tag in ("qCom", "vUnCom", "vProd"):
            elem = _find_child(prod, num_tag, namespace)
            elem_text = _elem_text(elem) if elem is not None else None
            if elem is None or not (elem_text and elem_text.strip()):
                errors.append(f"Missing <{num_tag}> in <det> item #{idx}.")
                continue
            try:
                val = Decimal(elem_text.strip())
                if num_tag == "vProd":
                    sum_v_prod += val
            except InvalidOperation:
                errors.append(f"Invalid numeric value '{elem_text}' in <{num_tag}> (item #{idx}).")

    total_node = _find_child(inf_nfe, "total", namespace)
    if total_node is not None:
        icms_tot = _find_child(total_node, "ICMSTot", namespace)
        if icms_tot is None:
            errors.append("Missing <ICMSTot> inside <total>.")
        else:
            for tot_tag in ("vProd", "vNF"):
                elem = _find_child(icms_tot, tot_tag, namespace)
                elem_text = _elem_text(elem) if elem is not None else None
                if elem is None or not (elem_text and elem_text.strip()):
                    errors.append(f"Missing <{tot_tag}> inside <ICMSTot>.")
                else:
                    try:
                        Decimal(elem_text.strip())
                    except InvalidOperation:
                        errors.append(
                            f"Invalid numeric value '{elem_text}' in <ICMSTot>/<{tot_tag}>."
                        )

    ide_node = _find_child(inf_nfe, "ide", namespace)
    if ide_node is not None:
        tp_amb = _find_child(ide_node, "tpAmb", namespace)
        if tp_amb is not None and _elem_text(tp_amb) == "1":
            warnings.append(
                "Document has tpAmb=1 (production). FiscalFixtures BR is intended for "
                "test/homologation data (tpAmb=2) only."
            )

    if errors:
        return ValidationResult(
            is_valid=False,
            errors=errors,
            warnings=warnings,
            document_type=document_type,
            schema_version=schema_version,
            validation_stage="structural",
        )

    if xsd_path is not None:
        schema_validator = SchemaValidator(xsd_path, expected_sha256=expected_xsd_sha256)
        xsd_errors = schema_validator.validate(root)
        if xsd_errors:
            return ValidationResult(
                is_valid=False,
                errors=xsd_errors,
                warnings=warnings,
                document_type=document_type,
                schema_version=schema_version,
                validation_stage="xsd",
            )

    warnings.append(
        "Structural validation passed. Note: structural validity does not imply SEFAZ "
        "authorization or legal fiscal compliance."
    )

    return ValidationResult(
        is_valid=True,
        errors=[],
        warnings=warnings,
        document_type=document_type,
        schema_version=schema_version,
        validation_stage="completed",
    )
