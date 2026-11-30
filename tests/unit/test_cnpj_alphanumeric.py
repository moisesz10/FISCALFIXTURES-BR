"""Comprehensive tests for numeric and alphanumeric CNPJ (Receita Federal July 2026)."""

import pytest
from lxml import etree
from pydantic import ValidationError as PydanticValidationError

from fiscalfixtures.fiscal_rules import is_valid_cnpj, normalize_cnpj
from fiscalfixtures.generators import NFeGenerator
from fiscalfixtures.models import NFeParty
from fiscalfixtures.validators import validate_xml


@pytest.mark.parametrize(
    ("cnpj", "expected"),
    [
        # 1. Numeric valid
        ("11222333000181", True),
        ("99888777000100", True),
        # 2. Numeric invalid
        ("11222333000182", False),
        ("00000000000000", False),
        ("11111111111111", False),
        # 3. Alphanumeric valid (Receita Federal official example: 00.000.000/E08G-12)
        ("00000000E08G12", True),
        ("00.000.000/E08G-12", True),
        # 4. Alphanumeric invalid
        ("00000000E08G99", False),
        # 5. First DV incorrect
        ("00000000E08G22", False),
        # 6. Second DV incorrect
        ("00000000E08G13", False),
        # 7. Letters in final two DV positions
        ("00000000E08G1A", False),
        ("00000000E08GA2", False),
        # 8. Invalid special characters & internal spaces
        ("00000000E08G!2", False),
        ("00000000 E08G12", False),
        ("00.000.000-E08G/12", False),
        # 9. Length < 14
        ("00000000E08G1", False),
        # 10. Length > 14
        ("00000000E08G123", False),
        # 11. Lowercase normalization
        ("00000000e08g12", True),
        ("00.000.000/e08g-12", True),
        # 12. Unicode homoglyphs (Cyrillic IE U+0415, Fullwidth ZERO U+FF10)
        ("00000000\u041508G12", False),
        ("\uff100000000E08G12", False),
        # 13. Formatted numeric
        ("11.222.333/0001-81", True),
    ],
)
def test_cnpj_numeric_and_alphanumeric_cases(cnpj: str, expected: bool) -> None:
    assert is_valid_cnpj(cnpj) is expected


def test_normalize_cnpj_behavior() -> None:
    assert normalize_cnpj("00.000.000/e08g-12") == "00000000E08G12"
    assert normalize_cnpj("11.222.333/0001-81") == "11222333000181"

    with pytest.raises(ValueError):
        normalize_cnpj("00000000\u041508G12")

    with pytest.raises(ValueError):
        normalize_cnpj("00000000E08G1A")


def test_alphanumeric_cnpj_full_nfe_pipeline() -> None:
    issuer = NFeParty(
        CNPJ="00.000.000/E08G-12",
        xNome="EMPRESA ALFANUMERICA FICTICIA LTDA",
    )
    assert issuer.CNPJ == "00000000E08G12"

    xml = NFeGenerator(seed=42).generate(issuer=issuer, scenario="basic")
    assert "<CNPJ>00000000E08G12</CNPJ>" in xml

    result = validate_xml(xml)
    assert result.is_valid is True, result.errors
    assert result.validation_stage == "completed"

    root = etree.fromstring(xml.encode("utf-8"))
    ns = {"nfe": "http://www.portalfiscal.inf.br/nfe"}
    extracted_cnpj = root.findtext(".//nfe:emit/nfe:CNPJ", namespaces=ns)
    inf_nfe_id = root.find(".//nfe:infNFe", namespaces=ns).get("Id")  # type: ignore[union-attr]
    assert extracted_cnpj == "00000000E08G12"
    assert inf_nfe_id is not None
    assert "00000000E08G12" in inf_nfe_id

    with pytest.raises(PydanticValidationError):
        NFeParty(CNPJ="00000000E08G99")
