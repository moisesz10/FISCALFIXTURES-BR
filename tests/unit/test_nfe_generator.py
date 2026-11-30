"""Unit tests for the NF-e XML generator."""

from decimal import Decimal

import pytest

from fiscalfixtures.exceptions import GeneratorError
from fiscalfixtures.generators import NFeGenerator
from fiscalfixtures.models import NFeParty, NFeProduct
from fiscalfixtures.validators import validate_xml


def test_deterministic_generation_with_seed() -> None:
    gen_a = NFeGenerator(seed=42)
    gen_b = NFeGenerator(seed=42)

    xml_a = gen_a.generate(scenario="basic", products=2)
    xml_b = gen_b.generate(scenario="basic", products=2)

    assert xml_a == xml_b
    assert "TEST DATA ONLY" in xml_a
    assert "<tpAmb>2</tpAmb>" in xml_a

    result = validate_xml(xml_a)
    assert result.is_valid is True
    assert result.document_type == "NF-e"
    assert result.schema_version == "4.00"


@pytest.mark.parametrize(
    "scenario",
    [
        "basic",
        "multiple_products",
        "freight_and_discount",
        "additional_info",
        "simples_nacional",
        "interstate_difal",
        "complementar",
        "ajuste",
        "entrada",
        "multiple_payments",
        "full_totals",
    ],
)
def test_all_supported_scenarios_generate_valid_xml(scenario: str) -> None:
    generator = NFeGenerator(seed=100)
    dest_rate = "18.00" if scenario == "interstate_difal" else None
    xml = generator.generate(scenario=scenario, difal_uf_dest_aliquota=dest_rate)
    result = validate_xml(xml)
    assert result.is_valid is True, f"Scenario {scenario} failed: {result.errors}"
    assert result.errors == []


def test_difal_requires_explicit_dest_rate_and_rejects_same_uf() -> None:
    generator = NFeGenerator(seed=10)
    with pytest.raises(GeneratorError, match="difal_uf_dest_aliquota"):
        generator.generate(scenario="interstate_difal")

    same_uf_dest = NFeParty(CNPJ="99888777000100")  # default UF is SP, same as issuer
    with pytest.raises(GeneratorError, match="same UF"):
        generator.generate(
            scenario="interstate_difal",
            recipient=same_uf_dest,
            difal_uf_dest_aliquota="18.00",
        )


def test_generator_ipi_difal_and_custom_payments() -> None:
    generator = NFeGenerator(seed=55)
    xml = generator.generate(
        scenario="interstate_difal",
        products=[
            NFeProduct(
                cProd="DIFAL-1",
                xProd="PRODUTO INTERESTADUAL",
                CFOP="6108",
                qCom=Decimal("1.0000"),
                vUnCom=Decimal("200.00"),
                aliquota_ipi=Decimal("10.00"),
                difal_uf_dest_aliquota=Decimal("18.00"),
            )
        ],
        payments=[
            {"indPag": "0", "tPag": "01", "vPag": "120.00"},
            {"indPag": "1", "tPag": "15", "vPag": "100.00"},
        ],
    )
    assert "<ICMSUFDest>" in xml
    assert "<pICMSInter>12.00</pICMSInter>" in xml
    assert "<vIPI>20.00</vIPI>" in xml
    assert "<vNF>220.00</vNF>" in xml
    result = validate_xml(xml)
    assert result.is_valid is True, result.errors


def test_generator_difal_uses_7_percent_for_sp_to_ba_and_4_for_imported() -> None:
    from fiscalfixtures.models import NFeAddress

    dest_ba = NFeParty(
        CNPJ="99888777000100",
        xNome="CLIENTE BAHIA FICTICIO LTDA",
        ender=NFeAddress(UF="BA", xMun="SALVADOR", cMun="2927408", CEP="40010000"),
    )
    xml_7 = NFeGenerator(seed=10).generate(
        scenario="interstate_difal",
        recipient=dest_ba,
        difal_uf_dest_aliquota="20.00",
        difal_fcp_aliquota="2.00",
    )
    assert "<pICMSInter>7.00</pICMSInter>" in xml_7
    assert "<pFCPUFDest>2.00</pFCPUFDest>" in xml_7

    xml_4 = NFeGenerator(seed=10).generate(
        scenario="interstate_difal",
        recipient=dest_ba,
        products=[
            NFeProduct(
                orig="1",
                CFOP="6102",
                qCom=Decimal("1"),
                vUnCom=Decimal("100.00"),
                difal_uf_dest_aliquota=Decimal("18.00"),
            )
        ],
    )
    assert "<pICMSInter>4.00</pICMSInter>" in xml_4


def test_generated_xml_matches_sefaz_verproc_and_prod_element_order() -> None:
    xml = NFeGenerator(seed=42).generate(scenario="full_totals")
    assert "<verProc>FiscalFixtures-0.1.0</verProc>" in xml
    assert xml.index("<vUnTrib>") < xml.index("<vFrete>") < xml.index("<indTot>")
    assert (
        xml.index("<vFrete>") < xml.index("<vSeg>") < xml.index("<vDesc>") < xml.index("<vOutro>")
    )


def test_custom_issuer_recipient_and_products() -> None:
    issuer = NFeParty(CNPJ="22333444000181", xNome="EMISSOR CUSTOM FICTICIO LTDA")
    recipient = NFeParty(CNPJ="55666777000181", xNome="DESTINATARIO CUSTOM FICTICIO")
    products = [
        NFeProduct(
            cProd="SKU-10",
            xProd="NOTEBOOK FICTICIO",
            qCom=Decimal("2.0000"),
            vUnCom=Decimal("1500.00"),
        )
    ]

    generator = NFeGenerator(seed=7)
    xml = generator.generate(
        issuer=issuer,
        recipient=recipient,
        products=products,
        freight="50.00",
        discount="100.00",
        additional_info="OBS DE TESTE CUSTOMIZADA",
    )

    assert "EMISSOR CUSTOM FICTICIO LTDA" in xml
    assert "DESTINATARIO CUSTOM FICTICIO" in xml
    assert "NOTEBOOK FICTICIO" in xml
    assert "<vProd>3000.00</vProd>" in xml
    assert "<vFrete>50.00</vFrete>" in xml
    assert "<vDesc>100.00</vDesc>" in xml
    assert "<vNF>2950.00</vNF>" in xml
    assert "OBS DE TESTE CUSTOMIZADA" in xml
    assert validate_xml(xml).is_valid is True


def test_generator_error_handling() -> None:
    generator = NFeGenerator(seed=1)

    with pytest.raises(GeneratorError, match="Unknown NF-e scenario"):
        generator.generate(scenario="nonexistent")

    with pytest.raises(GeneratorError, match="at least 1"):
        generator.generate(products=0)

    with pytest.raises(GeneratorError, match="cannot be empty"):
        generator.generate(products=[])

    with pytest.raises(GeneratorError, match="non-negative"):
        generator.generate(freight="-10.00")

    with pytest.raises(GeneratorError, match="exceeds total"):
        generator.generate(
            products=[NFeProduct(qCom=Decimal("1"), vUnCom=Decimal("50.00"))],
            discount="100.00",
        )
