"""Unit tests for SchemaValidator, versioned lookup, and SHA-256 integrity."""

from pathlib import Path

import pytest

from fiscalfixtures.exceptions import ValidationError
from fiscalfixtures.fixtures import load_fixture
from fiscalfixtures.validators import (
    SchemaValidator,
    compute_file_sha256,
    resolve_local_schema_path,
    validate_xml,
    verify_schema_integrity,
)


def test_schema_integrity_verification(minimal_nfe_xsd: Path) -> None:
    digest = compute_file_sha256(minimal_nfe_xsd)
    assert len(digest) == 64

    verify_schema_integrity(minimal_nfe_xsd, digest)

    xml = load_fixture("nfe/basic")
    result = validate_xml(xml, xsd_path=minimal_nfe_xsd, expected_xsd_sha256=digest)
    assert result.is_valid is True
    assert result.validation_stage == "completed"


def test_schema_integrity_mismatch_raises(minimal_nfe_xsd: Path) -> None:
    wrong_digest = "0" * 64
    with pytest.raises(ValidationError, match="integrity check failed"):
        verify_schema_integrity(minimal_nfe_xsd, wrong_digest)

    with pytest.raises(ValidationError, match="64-character hex"):
        verify_schema_integrity(minimal_nfe_xsd, "not-a-sha256")


def test_schema_validator_rejects_doctype_in_xsd(tmp_path: Path) -> None:
    malicious_xsd = tmp_path / "evil.xsd"
    malicious_xsd.write_text(
        '<?xml version="1.0"?>'
        '<!DOCTYPE xs:schema [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>',
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="forbidden"):
        SchemaValidator(malicious_xsd)


def test_versioned_schema_resolution(tmp_path: Path, minimal_nfe_xsd: Path) -> None:
    version_dir = tmp_path / "nfe" / "v4.00"
    version_dir.mkdir(parents=True)
    target = version_dir / "nfe_v4.00.xsd"
    target.write_text(minimal_nfe_xsd.read_text(encoding="utf-8"), encoding="utf-8")

    resolved = resolve_local_schema_path("nfe", "4.00", schemas_dir=tmp_path)
    assert resolved == target.resolve()

    validator = SchemaValidator.from_version("nfe", "4.00", schemas_dir=tmp_path)
    assert validator is not None


def test_versioned_schema_rejects_traversal_and_missing(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="Invalid document_type"):
        resolve_local_schema_path("../etc", "4.00", schemas_dir=tmp_path)

    with pytest.raises(ValidationError, match="not found"):
        resolve_local_schema_path("nfe", "9.99", schemas_dir=tmp_path)


def test_xsd_validation_failure_reports_xsd_stage(tmp_path: Path) -> None:
    strict_xsd = tmp_path / "strict.xsd"
    strict_xsd.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="http://www.portalfiscal.inf.br/nfe"
           xmlns="http://www.portalfiscal.inf.br/nfe"
           elementFormDefault="qualified">
  <xs:element name="NFe">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="unexpectedRequiredTag" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
""",
        encoding="utf-8",
    )
    xml = load_fixture("nfe/basic")
    result = validate_xml(xml, xsd_path=strict_xsd)
    assert result.is_valid is False
    assert result.validation_stage == "xsd"
    assert result.errors


def test_xsd_import_restriction_allows_local_and_blocks_external_or_traversal(
    tmp_path: Path,
) -> None:
    schemas = tmp_path / "schemas"
    schemas.mkdir()

    types_xsd = schemas / "types.xsd"
    types_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" '
        'targetNamespace="http://www.portalfiscal.inf.br/nfe" '
        'elementFormDefault="qualified">'
        '<xs:simpleType name="TVer"><xs:restriction base="xs:string"/></xs:simpleType>'
        "</xs:schema>",
        encoding="utf-8",
    )
    main_xsd = schemas / "main.xsd"
    main_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" '
        'targetNamespace="http://www.portalfiscal.inf.br/nfe" '
        'xmlns="http://www.portalfiscal.inf.br/nfe" '
        'elementFormDefault="qualified">'
        '<xs:include schemaLocation="types.xsd"/>'
        '<xs:element name="NFe" type="xs:anyType"/>'
        "</xs:schema>",
        encoding="utf-8",
    )
    validator = SchemaValidator(main_xsd)
    assert validator is not None

    ext_xsd = schemas / "external_import.xsd"
    ext_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:import schemaLocation="https://evil.example.com/remote.xsd"/>'
        "</xs:schema>",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="Disallowed schemaLocation"):
        SchemaValidator(ext_xsd)

    trav_xsd = schemas / "traversal_include.xsd"
    trav_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:include schemaLocation="../secret.xsd"/>'
        "</xs:schema>",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="escapes"):
        SchemaValidator(trav_xsd)


def test_xsd_blocks_symlinks_cycles_and_limits(tmp_path: Path, minimal_nfe_xsd: Path) -> None:
    schemas = tmp_path / "xsd_sec"
    schemas.mkdir()

    # Symlink rejection
    link_xsd = schemas / "link.xsd"
    link_xsd.symlink_to(minimal_nfe_xsd)
    with pytest.raises(ValidationError, match="Symlink"):
        SchemaValidator(link_xsd)

    # Cyclic include rejection
    a_xsd = schemas / "a.xsd"
    b_xsd = schemas / "b.xsd"
    a_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:include schemaLocation="b.xsd"/>'
        "</xs:schema>",
        encoding="utf-8",
    )
    b_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:include schemaLocation="a.xsd"/>'
        "</xs:schema>",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="Cyclic XSD"):
        SchemaValidator(a_xsd)

    # Max XSD bytes limit
    with pytest.raises(ValidationError, match="exceeds max size"):
        SchemaValidator(minimal_nfe_xsd, max_bytes=32)

    # Max depth limit
    with pytest.raises(ValidationError, match="depth exceeds"):
        SchemaValidator(a_xsd, max_depth=1)

    # Missing file for SHA-256
    with pytest.raises(ValidationError, match="not found"):
        compute_file_sha256(tmp_path / "missing.xsd")

    # Invalid XSD syntax
    bad_xsd = schemas / "bad.xsd"
    bad_xsd.write_text("<xs:schema><broken>", encoding="utf-8")
    with pytest.raises(ValidationError, match="Failed to parse XSD"):
        SchemaValidator(bad_xsd)

    # Max imports limit
    with pytest.raises(ValidationError, match="import count exceeds"):
        SchemaValidator(a_xsd, max_imports=1)

    # Symlinked schemaLocation target rejection
    sym_include_xsd = schemas / "sym_include.xsd"
    sym_include_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:include schemaLocation="link.xsd"/>'
        "</xs:schema>",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="Symlink schemaLocation"):
        SchemaValidator(sym_include_xsd)

    # Missing referenced XSD file
    missing_ref_xsd = schemas / "missing_ref.xsd"
    missing_ref_xsd.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:include schemaLocation="does_not_exist.xsd"/>'
        "</xs:schema>",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="Referenced XSD file not found"):
        SchemaValidator(missing_ref_xsd)
