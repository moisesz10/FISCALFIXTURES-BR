"""Unit tests for NFCeGenerator (Modelo 65)."""

from __future__ import annotations

import pytest
from lxml import etree

from fiscalfixtures.exceptions import GeneratorError
from fiscalfixtures.generators import NFCeGenerator
from fiscalfixtures.models.documents import DocumentGenerator
from fiscalfixtures.validators.xml_validator import validate_xml

NFE_NS = "http://www.portalfiscal.inf.br/nfe"


def test_nfce_generator_implements_document_generator_protocol() -> None:
    assert isinstance(NFCeGenerator(), DocumentGenerator)


@pytest.mark.parametrize(
    "scenario",
    [
        "basic",
        "identified_consumer",
        "simples_nacional",
        "multiple_products",
        "discount",
        "pix_payment",
    ],
)
def test_nfce_generator_all_scenarios_validate(scenario: str) -> None:
    gen = NFCeGenerator(seed=42)
    xml = gen.generate(scenario=scenario)

    result = validate_xml(xml)
    assert result.is_valid, f"Scenario '{scenario}' failed: {result.errors}"
    assert result.document_type == "NFC-e"
    assert result.schema_version == "4.00"

    root = etree.fromstring(xml.encode("utf-8"))
    mod = root.findtext(f".//{{{NFE_NS}}}ide/{{{NFE_NS}}}mod")
    tp_imp = root.findtext(f".//{{{NFE_NS}}}ide/{{{NFE_NS}}}tpImp")
    mod_frete = root.findtext(f".//{{{NFE_NS}}}transp/{{{NFE_NS}}}modFrete")
    assert mod == "65"
    assert tp_imp == "4"
    assert mod_frete == "9"

    dest = root.find(f".//{{{NFE_NS}}}dest")
    if scenario == "identified_consumer":
        assert dest is not None
        assert dest.findtext(f"{{{NFE_NS}}}CPF") == "11122233396"
    else:
        assert dest is None


def test_nfce_generator_validation_errors() -> None:
    gen = NFCeGenerator(seed=1)
    with pytest.raises(GeneratorError, match="Unknown NFC-e scenario"):
        gen.generate(scenario="invalid_scenario")

    with pytest.raises(GeneratorError, match="ind_pres"):
        gen.generate(ind_pres="2")

    with pytest.raises(GeneratorError, match="non-negative"):
        gen.generate(discount="-1.00")

    with pytest.raises(GeneratorError, match="Invalid numeric discount"):
        gen.generate(discount="abc")
