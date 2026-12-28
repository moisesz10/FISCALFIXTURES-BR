"""Unit tests verifying the auto-discovered pytest11 plugin fixtures."""

from __future__ import annotations

from collections.abc import Callable

from fiscalfixtures.generators import NFCeGenerator, NFeGenerator
from fiscalfixtures.models.nfe import ValidationResult


def test_pytest_plugin_fixtures_work_out_of_the_box(
    nfe_generator: NFeGenerator,
    nfce_generator: NFCeGenerator,
    nfe_basic_xml: str,
    nfe_simples_xml: str,
    nfe_alphanumeric_cnpj_xml: str,
    nfce_basic_xml: str,
    validate_fiscal_xml: Callable[..., ValidationResult],
) -> None:
    assert isinstance(nfe_generator, NFeGenerator)
    assert isinstance(nfce_generator, NFCeGenerator)

    for xml, expected_type in (
        (nfe_basic_xml, "NF-e"),
        (nfe_simples_xml, "NF-e"),
        (nfe_alphanumeric_cnpj_xml, "NF-e"),
        (nfce_basic_xml, "NFC-e"),
    ):
        res = validate_fiscal_xml(xml)
        assert res.is_valid, res.errors
        assert res.document_type == expected_type

    assert "00000000E08G12" in nfe_alphanumeric_cnpj_xml
