"""Unit and regression tests for documented NF-e 4.00 fiscal business rules."""

from decimal import Decimal

import pytest

from fiscalfixtures.fixtures import load_fixture
from fiscalfixtures.validators import validate_xml
from fiscalfixtures.validators.fiscal_rules import (
    calculate_expected_vnf,
    compute_nfe_key_dv,
    is_valid_cnpj,
    is_valid_cpf,
    is_valid_nfe_access_key,
    resolve_interstate_icms_rate,
)


@pytest.mark.parametrize(
    ("cnpj", "expected"),
    [
        ("11222333000181", True),
        ("99888777000100", True),
        ("11222333000182", False),
        ("00000000000000", False),
        ("11111111111111", False),
        ("1234567890123", False),
        ("1122233300018A", False),
    ],
)
def test_cnpj_validation(cnpj: str, expected: bool) -> None:
    assert is_valid_cnpj(cnpj) is expected


@pytest.mark.parametrize(
    ("cpf", "expected"),
    [
        ("52998224725", True),
        ("52998224726", False),
        ("00000000000", False),
        ("11111111111", False),
        ("1234567890", False),
    ],
)
def test_cpf_validation(cpf: str, expected: bool) -> None:
    assert is_valid_cpf(cpf) is expected


def test_nfe_access_key_validation() -> None:
    prefix = "3526111122233300018155001000000001100000001"
    dv = compute_nfe_key_dv(prefix)
    valid_key = f"{prefix}{dv}"
    assert is_valid_nfe_access_key(valid_key) is True
    assert is_valid_nfe_access_key(f"{prefix}{(int(dv) + 1) % 10}") is False
    assert is_valid_nfe_access_key("12345") is False


def test_calculate_expected_vnf() -> None:
    vnf = calculate_expected_vnf(
        v_prod=Decimal("100.00"),
        v_desc=Decimal("10.00"),
        v_frete=Decimal("20.00"),
        v_seg=Decimal("5.00"),
        v_outro=Decimal("3.00"),
        v_ipi=Decimal("12.00"),
    )
    assert vnf == Decimal("130.00")


def test_business_rule_rejects_invalid_access_key_and_cnpj() -> None:
    xml = load_fixture("nfe/basic")
    bad_key_xml = xml.replace(
        "NFe35261111222333000181550010000000011000000014",
        "NFe35261111222333000181550010000000011000000019",
    )
    res_key = validate_xml(bad_key_xml)
    assert res_key.is_valid is False
    assert res_key.validation_stage == "business_rules"
    assert any("mod-11" in err for err in res_key.errors)

    bad_cnpj_xml = xml.replace("<CNPJ>11222333000181</CNPJ>", "<CNPJ>11222333000199</CNPJ>")
    res_cnpj = validate_xml(bad_cnpj_xml)
    assert res_cnpj.is_valid is False
    assert res_cnpj.validation_stage == "business_rules"
    assert any("Invalid CNPJ" in err for err in res_cnpj.errors)


def test_business_rule_rejects_divergent_totals_and_payments() -> None:
    xml = load_fixture("nfe/basic")

    bad_vprod_tot = xml.replace(
        "<vProd>100.00</vProd>\n        <vFrete>", "<vProd>999.00</vProd>\n        <vFrete>"
    )
    res_vprod = validate_xml(bad_vprod_tot)
    assert res_vprod.is_valid is False
    assert res_vprod.validation_stage == "business_rules"
    assert any("diverges from sum" in err for err in res_vprod.errors)

    bad_vnf = xml.replace("<vNF>100.00</vNF>", "<vNF>250.00</vNF>")
    res_vnf = validate_xml(bad_vnf)
    assert res_vnf.is_valid is False
    assert res_vnf.validation_stage == "business_rules"
    assert any("diverges from expected total" in err for err in res_vnf.errors)

    bad_pag = xml.replace("<vPag>100.00</vPag>", "<vPag>50.00</vPag>")
    res_pag = validate_xml(bad_pag)
    assert res_pag.is_valid is False
    assert res_pag.validation_stage == "business_rules"
    assert any("detPag" in err for err in res_pag.errors)


def test_structural_rejects_invalid_mod_ncm_cfop_and_layout_version() -> None:
    xml = load_fixture("nfe/basic")

    res_mod = validate_xml(xml.replace("<mod>55</mod>", "<mod>65</mod>"))
    assert res_mod.is_valid is False
    assert res_mod.validation_stage == "structural"

    res_ver = validate_xml(xml.replace('versao="4.00"', 'versao="3.10"'))
    assert res_ver.is_valid is False
    assert res_ver.validation_stage == "structural"

    res_ncm = validate_xml(xml.replace("<NCM>84713012</NCM>", "<NCM>123</NCM>"))
    assert res_ncm.is_valid is False
    assert res_ncm.validation_stage == "structural"

    res_cfop = validate_xml(xml.replace("<CFOP>5102</CFOP>", "<CFOP>ABC</CFOP>"))
    assert res_cfop.is_valid is False
    assert res_cfop.validation_stage == "structural"


@pytest.mark.parametrize(
    ("orig_uf", "dest_uf", "orig_merc", "expected"),
    [
        ("SP", "RJ", "0", Decimal("12.00")),
        ("SP", "BA", "0", Decimal("7.00")),
        ("SP", "ES", "0", Decimal("7.00")),
        ("BA", "SP", "0", Decimal("12.00")),
        ("SP", "BA", "1", Decimal("4.00")),
        ("SP", "RJ", "2", Decimal("4.00")),
    ],
)
def test_interstate_icms_rate_rules(
    orig_uf: str, dest_uf: str, orig_merc: str, expected: Decimal
) -> None:
    assert resolve_interstate_icms_rate(orig_uf, dest_uf, orig_merc) == expected


@pytest.mark.parametrize(
    ("orig_uf", "dest_uf", "orig_merc"),
    [
        ("SP", "SP", "0"),
        ("RJ", "RJ", "1"),
        ("XX", "RJ", "0"),
        ("SP", "YY", "0"),
        ("", "RJ", "0"),
        ("SP", "", "0"),
        ("SP", "RJ", "9"),
        ("SP", "RJ", "99"),
        ("SP", "RJ", ""),
    ],
)
def test_interstate_icms_rate_rejects_invalid_and_internal_inputs(
    orig_uf: str, dest_uf: str, orig_merc: str
) -> None:
    with pytest.raises(ValueError):
        resolve_interstate_icms_rate(orig_uf, dest_uf, orig_merc)


def test_interstate_icms_rate_rejects_non_string_types() -> None:
    with pytest.raises(ValueError):
        resolve_interstate_icms_rate(None, "RJ")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        resolve_interstate_icms_rate("SP", "RJ", None)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_num", ["NaN", "Infinity", "-Infinity", "-10.00"])
def test_rejects_nan_infinity_and_negative_values(bad_num: str) -> None:
    xml = load_fixture("nfe/basic")
    res_prod = validate_xml(
        xml.replace(
            "<vProd>100.00</vProd>\n        <cEANTrib>",
            f"<vProd>{bad_num}</vProd>\n        <cEANTrib>",
        )
    )
    assert res_prod.is_valid is False
    assert res_prod.validation_stage == "structural"

    res_vnf = validate_xml(xml.replace("<vNF>100.00</vNF>", f"<vNF>{bad_num}</vNF>"))
    assert res_vnf.is_valid is False
    assert res_vnf.validation_stage == "structural"


def test_rejects_invalid_tpamb_missing_xnome_and_bad_nitem() -> None:
    xml = load_fixture("nfe/basic")

    res_amb = validate_xml(xml.replace("<tpAmb>2</tpAmb>", "<tpAmb>9</tpAmb>"))
    assert res_amb.is_valid is False
    assert res_amb.validation_stage == "structural"

    res_xnome = validate_xml(
        xml.replace("<xNome>EMPRESA FICTICIA DE TESTE LTDA</xNome>", "<xNome>   </xNome>")
    )
    assert res_xnome.is_valid is False
    assert res_xnome.validation_stage == "structural"

    res_nitem = validate_xml(xml.replace('nItem="1"', 'nItem="0"'))
    assert res_nitem.is_valid is False
    assert res_nitem.validation_stage == "structural"


def test_rejects_missing_ide_required_fields_invalid_dhemi_and_invalid_uf() -> None:
    xml = load_fixture("nfe/basic")

    for tag_line in (
        "<mod>55</mod>",
        "<serie>1</serie>",
        "<tpAmb>2</tpAmb>",
        "<tpNF>1</tpNF>",
        "<idDest>1</idDest>",
        "<finNFe>1</finNFe>",
        "<dhEmi>2026-11-30T10:00:00-03:00</dhEmi>",
    ):
        res = validate_xml(xml.replace(tag_line, ""))
        assert res.is_valid is False
        assert res.validation_stage == "structural"

    res_dhemi = validate_xml(
        xml.replace("<dhEmi>2026-11-30T10:00:00-03:00</dhEmi>", "<dhEmi>not-a-date</dhEmi>")
    )
    assert res_dhemi.is_valid is False
    assert res_dhemi.validation_stage == "structural"

    res_uf = validate_xml(xml.replace("<UF>SP</UF>", "<UF>XX</UF>"))
    assert res_uf.is_valid is False
    assert res_uf.validation_stage == "structural"


def test_rejects_missing_det_empty_det_and_item_math_mismatch() -> None:
    xml = load_fixture("nfe/basic")

    # Empty <det nItem="1"></det>
    start = xml.index('<det nItem="1">')
    end = xml.index("</det>") + len("</det>")
    empty_det_xml = xml[:start] + '<det nItem="1"></det>' + xml[end:]
    res_empty_det = validate_xml(empty_det_xml)
    assert res_empty_det.is_valid is False
    assert res_empty_det.validation_stage == "structural"

    # Zero <det> elements
    no_det_xml = xml[:start] + xml[end:]
    res_no_det = validate_xml(no_det_xml)
    assert res_no_det.is_valid is False
    assert res_no_det.validation_stage == "structural"
    assert any("<det>" in err for err in res_no_det.errors)

    # Item qCom*vUnCom != vProd (1 * 100 != 150)
    bad_item_math = xml.replace("<vUnCom>100.0000</vUnCom>", "<vUnCom>150.0000</vUnCom>")
    res_math = validate_xml(bad_item_math)
    assert res_math.is_valid is False
    assert res_math.validation_stage == "business_rules"
    assert any("qCom*vUnCom" in err for err in res_math.errors)

    # Access key <nNF> mismatch
    bad_nnf_match = xml.replace("<nNF>1</nNF>", "<nNF>9</nNF>")
    res_nnf = validate_xml(bad_nnf_match)
    assert res_nnf.is_valid is False
    assert res_nnf.validation_stage == "business_rules"
    assert any("Access key <nNF> mismatch" in err for err in res_nnf.errors)
