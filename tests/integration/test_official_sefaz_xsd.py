"""Integration tests against locally fetched official SEFAZ NF-e 4.00 XSD schemas.

Run ``uv run python scripts/fetch_sefaz_schemas.py`` to populate ``schemas/nfe/v4.00/``
with hash-verified official SEFAZ schemas before running these tests.
"""

from pathlib import Path

import pytest

from fiscalfixtures.fixtures import list_fixtures, load_fixture
from fiscalfixtures.generators import NFCeGenerator, NFeGenerator
from fiscalfixtures.models import NFeParty
from fiscalfixtures.validators import SchemaValidator, validate_xml, verify_schema_integrity

OFFICIAL_NFE_XSD = Path("schemas/nfe/v4.00/nfe_v4.00.xsd")
EXPECTED_NFE_XSD_SHA256 = "adce3646c13ceb54922ec3142fc1dc45bd4fb839ac35ad583e86c733c07d27df"

pytestmark = pytest.mark.skipif(
    not OFFICIAL_NFE_XSD.is_file(),
    reason=(
        "Official SEFAZ XSDs are not bundled. Run "
        "'uv run python scripts/fetch_sefaz_schemas.py' to test locally."
    ),
)


def test_official_nfe_xsd_integrity_and_valid_xmls() -> None:
    verify_schema_integrity(OFFICIAL_NFE_XSD, EXPECTED_NFE_XSD_SHA256)
    SchemaValidator(OFFICIAL_NFE_XSD, expected_sha256=EXPECTED_NFE_XSD_SHA256)

    for meta in list_fixtures():
        if not meta.expected_valid:
            continue
        result = validate_xml(
            load_fixture(meta.id),
            xsd_path=OFFICIAL_NFE_XSD,
            expected_xsd_sha256=EXPECTED_NFE_XSD_SHA256,
        )
        # Unsigned test XMLs are expected to report only the missing XMLDSig <Signature>.
        non_sig_errors = [err for err in result.errors if "Signature" not in err]
        assert non_sig_errors == [], f"Fixture {meta.id} failed official XSD: {non_sig_errors}"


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
def test_official_nfe_xsd_accepts_all_generated_infnfe_scenarios(scenario: str) -> None:
    rate = "18.00" if scenario == "interstate_difal" else None
    xml = NFeGenerator(seed=42).generate(scenario=scenario, difal_uf_dest_aliquota=rate)
    result = validate_xml(xml, xsd_path=OFFICIAL_NFE_XSD)
    non_sig_errors = [err for err in result.errors if "Signature" not in err]
    assert non_sig_errors == [], f"Scenario {scenario} failed official XSD: {non_sig_errors}"


def test_official_nfe_xsd_accepts_alphanumeric_cnpj_and_rejects_invalid() -> None:
    alnum_xml = NFeGenerator(seed=42).generate(issuer=NFeParty(CNPJ="00.000.000/E08G-12"))
    res_alnum = validate_xml(alnum_xml, xsd_path=OFFICIAL_NFE_XSD)
    assert [err for err in res_alnum.errors if "Signature" not in err] == []

    for bad_id in (
        "nfe/invalid-missing-fields",
        "nfe/invalid-values",
        "nfe/invalid-missing-namespace",
    ):
        res_bad = validate_xml(load_fixture(bad_id), xsd_path=OFFICIAL_NFE_XSD)
        assert res_bad.is_valid is False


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
def test_official_nfe_xsd_accepts_all_generated_nfce_scenarios(scenario: str) -> None:
    xml = NFCeGenerator(seed=42).generate(scenario=scenario)
    result = validate_xml(xml, xsd_path=OFFICIAL_NFE_XSD)
    non_sig_errors = [
        err for err in result.errors if "Signature" not in err and "infNFeSupl" not in err
    ]
    assert non_sig_errors == [], f"NFC-e scenario {scenario} failed official XSD: {non_sig_errors}"
