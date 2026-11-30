"""Unit tests for Pydantic domain model validation."""

from decimal import Decimal

import pytest
from pydantic import ValidationError as PydanticValidationError

from fiscalfixtures.models import NFeAddress, NFeParty, NFePayment, NFeProduct


def test_nfe_address_validates_official_uf() -> None:
    assert NFeAddress(UF="SP").UF == "SP"
    assert NFeAddress(UF="BA").UF == "BA"
    assert NFeAddress(UF="EX").UF == "EX"

    with pytest.raises(PydanticValidationError, match="Invalid Brazilian UF"):
        NFeAddress(UF="XX")


def test_nfe_party_validates_cnpj_and_cpf() -> None:
    with pytest.raises(PydanticValidationError, match="Either CNPJ or CPF"):
        NFeParty(CNPJ=None, CPF=None)

    with pytest.raises(PydanticValidationError, match="Invalid CNPJ"):
        NFeParty(CNPJ="11222333000199")

    with pytest.raises(PydanticValidationError, match="Invalid CPF"):
        NFeParty(CNPJ=None, CPF="52998224726")

    party_cpf = NFeParty(CNPJ=None, CPF="52998224725")
    assert party_cpf.CPF == "52998224725"

    with pytest.raises(PydanticValidationError, match="not both"):
        NFeParty(CNPJ="11222333000181", CPF="52998224725")

    with pytest.raises(PydanticValidationError, match="not both"):
        NFeParty(CNPJ="00.000.000/E08G-12", CPF="52998224725")

    party_alnum = NFeParty(CNPJ="00.000.000/E08G-12")
    with pytest.raises(PydanticValidationError, match="not both"):
        party_alnum.CPF = "52998224725"


@pytest.mark.parametrize("bad_dec", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_models_reject_non_finite_decimals(bad_dec: Decimal) -> None:
    with pytest.raises(PydanticValidationError):
        NFeProduct(qCom=bad_dec)

    with pytest.raises(PydanticValidationError):
        NFePayment(vPag=bad_dec)


def test_product_rejects_negative_and_out_of_range_values() -> None:
    with pytest.raises(PydanticValidationError):
        NFeProduct(qCom=Decimal("-1"))

    with pytest.raises(PydanticValidationError):
        NFeProduct(aliquota_icms=Decimal("101.00"))


def test_validate_assignment_prevents_post_creation_corruption() -> None:
    addr = NFeAddress(UF="SP")
    with pytest.raises(PydanticValidationError):
        addr.UF = "XX"

    party = NFeParty(CNPJ="11222333000181")
    with pytest.raises(PydanticValidationError):
        party.CNPJ = "11222333000199"
