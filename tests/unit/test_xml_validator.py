"""Unit and security tests for the XML and XSD validators."""

from pathlib import Path

import pytest

from fiscalfixtures.exceptions import ValidationError
from fiscalfixtures.fixtures import load_fixture
from fiscalfixtures.validators import validate_xml, validate_xml_file, validate_xml_string


def test_validate_valid_nfe_fixture() -> None:
    xml = load_fixture("nfe/basic")
    result = validate_xml(xml)
    assert result.is_valid is True
    assert result.validation_stage == "completed"
    assert result.document_type == "NF-e"
    assert result.schema_version == "4.00"
    assert any("does not imply SEFAZ authorization" in w for w in result.warnings)


def test_validate_malformed_xml() -> None:
    xml = load_fixture("nfe/invalid-malformed")
    result = validate_xml(xml)
    assert result.is_valid is False
    assert result.validation_stage == "well_formedness"
    assert result.errors


def test_validate_missing_emit() -> None:
    xml = load_fixture("nfe/invalid-missing-fields")
    result = validate_xml(xml)
    assert result.is_valid is False
    assert result.validation_stage == "structural"
    assert any("<emit>" in err for err in result.errors)


def test_validate_invalid_numeric_value() -> None:
    xml = load_fixture("nfe/invalid-values")
    result = validate_xml(xml)
    assert result.is_valid is False
    assert result.validation_stage == "structural"
    assert any("Invalid numeric value" in err for err in result.errors)


def test_validate_missing_namespace() -> None:
    xml = load_fixture("nfe/invalid-missing-namespace")
    result = validate_xml(xml)
    assert result.is_valid is False
    assert result.validation_stage == "structural"
    assert any("namespace" in err.lower() for err in result.errors)


def test_rejects_xxe_and_doctype_payloads() -> None:
    xxe_payload = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE NFe [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>\n'
        '<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe>&xxe;</infNFe></NFe>'
    )
    result = validate_xml_string(xxe_payload)
    assert result.is_valid is False
    assert result.validation_stage == "well_formedness"
    assert any("DOCTYPE" in err or "ENTITY" in err for err in result.errors)


def test_rejects_empty_and_oversized_payloads(tmp_path: Path) -> None:
    empty_res = validate_xml_string("   ")
    assert empty_res.is_valid is False
    assert empty_res.validation_stage == "well_formedness"

    oversized = "<NFe>" + ("A" * 2048) + "</NFe>"
    size_res = validate_xml_string(oversized, max_bytes=512)
    assert size_res.is_valid is False
    assert "exceeds maximum allowed size" in size_res.errors[0]

    missing_file = tmp_path / "missing.xml"
    file_res = validate_xml_file(missing_file)
    assert file_res.is_valid is False
    assert "not found" in file_res.errors[0]


def test_validate_with_local_xsd(minimal_nfe_xsd: Path) -> None:
    xml = load_fixture("nfe/basic")
    result = validate_xml(xml, xsd_path=minimal_nfe_xsd)
    assert result.is_valid is True
    assert result.validation_stage == "completed"


def test_validate_with_missing_xsd_raises(tmp_path: Path) -> None:
    xml = load_fixture("nfe/basic")
    with pytest.raises(ValidationError, match="XSD schema file not found"):
        validate_xml(xml, xsd_path=tmp_path / "nonexistent.xsd")


def test_validate_nfe_proc_wrapper_and_tpamb_warning() -> None:
    basic = load_fixture("nfe/basic")
    nfe_body = basic.split("-->", 1)[1].strip()
    nfe_proc = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">'
        f"{nfe_body.replace('<tpAmb>2</tpAmb>', '<tpAmb>1</tpAmb>')}"
        "</nfeProc>"
    )
    result = validate_xml(nfe_proc)
    assert result.is_valid is True
    assert any("tpAmb=1" in w for w in result.warnings)


def test_validate_structural_edge_cases() -> None:
    missing_inf = '<NFe xmlns="http://www.portalfiscal.inf.br/nfe"></NFe>'
    res1 = validate_xml(missing_inf)
    assert res1.is_valid is False
    assert any("<infNFe>" in err for err in res1.errors)

    missing_versao = (
        '<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe Id="NFe1"></infNFe></NFe>'
    )
    res2 = validate_xml(missing_versao)
    assert res2.is_valid is False
    assert any("versao" in err for err in res2.errors)


def test_security_rejects_deep_nesting_truncated_binary_and_bad_encoding(tmp_path: Path) -> None:
    # Deeply nested XML (> DEFAULT_MAX_DEPTH)
    depth = 80
    deep_xml = ("<a>" * depth) + "x" + ("</a>" * depth)
    res_deep = validate_xml_string(deep_xml)
    assert res_deep.is_valid is False
    assert res_deep.validation_stage == "well_formedness"
    assert any("nesting depth" in err for err in res_deep.errors)

    # Truncated XML
    res_trunc = validate_xml_string('<?xml version="1.0"?><NFe><infNFe')
    assert res_trunc.is_valid is False
    assert res_trunc.validation_stage == "well_formedness"

    # Non-XML binary file
    bin_file = tmp_path / "not_xml.bin"
    bin_file.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    res_bin = validate_xml_file(bin_file)
    assert res_bin.is_valid is False
    assert res_bin.validation_stage == "well_formedness"

    # Invalid UTF-8 bytes
    res_enc = validate_xml_string(b"<NFe>\xff\xfe</NFe>")
    assert res_enc.is_valid is False
    assert res_enc.validation_stage == "well_formedness"


def test_validate_xml_file_handles_os_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "unreadable.xml"
    target.write_text("<NFe/>", encoding="utf-8")

    def _raise_perm(_self: Path) -> bytes:
        raise PermissionError("Permission denied")

    monkeypatch.setattr(Path, "read_bytes", _raise_perm)
    res = validate_xml_file(target)
    assert res.is_valid is False
    assert res.validation_stage == "well_formedness"
    assert any("Unable to read XML file" in err for err in res.errors)
