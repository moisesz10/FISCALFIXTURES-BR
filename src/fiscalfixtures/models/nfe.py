"""Domain models for NF-e fixtures, generation, and validation."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from fiscalfixtures.fiscal_rules import BRAZILIAN_UFS, is_valid_cnpj, is_valid_cpf, normalize_cnpj


class FixtureMetadata(BaseModel):
    """Metadata describing a curated test XML fixture."""

    id: str = Field(..., description="Unique fixture identifier (e.g. 'nfe/basic').")
    document_type: str = Field(..., description="Fiscal document type (e.g. 'NF-e').")
    description: str = Field(..., description="Human-readable description of the fixture.")
    scenario: str = Field(..., description="Scenario classification.")
    layout_version: str = Field(..., description="Applicable layout version (e.g. '4.00').")
    created_at: date = Field(..., description="Fixture creation date.")
    expected_valid: bool = Field(..., description="Whether the fixture is expected to be valid.")
    documentation: str = Field(..., description="Detailed explanation of what the fixture tests.")
    filename: str = Field(..., description="Relative XML filename inside the fixture data store.")
    technical_source: str | None = Field(
        default=None,
        description="Official SEFAZ/MOC technical reference for the scenario or rule.",
    )


class ValidationResult(BaseModel):
    """Structured result returned by XML validators."""

    is_valid: bool = Field(..., description="True when all executed validation stages passed.")
    errors: list[str] = Field(default_factory=list, description="Validation errors encountered.")
    warnings: list[str] = Field(
        default_factory=list, description="Non-fatal warnings or test-data notices."
    )
    document_type: str | None = Field(
        default=None, description="Detected document type (e.g. 'NF-e'), if identifiable."
    )
    schema_version: str | None = Field(
        default=None, description="Detected schema/layout version (e.g. '4.00'), if present."
    )
    validation_stage: Literal[
        "well_formedness",
        "structural",
        "xsd",
        "business_rules",
        "completed",
    ] = Field(..., description="Deepest validation stage reached or failed.")


class NFeAddress(BaseModel):
    """Fictional Brazilian address for NF-e issuer or recipient."""

    model_config = ConfigDict(validate_assignment=True)

    xLgr: str = Field(default="RUA FICTICIA DE TESTE", min_length=2, max_length=60)
    nro: str = Field(default="100", min_length=1, max_length=60)
    xBairro: str = Field(default="CENTRO", min_length=2, max_length=60)
    cMun: str = Field(default="3550308", pattern=r"^\d{7}$")
    xMun: str = Field(default="SAO PAULO", min_length=2, max_length=60)
    UF: str = Field(default="SP", pattern=r"^[A-Z]{2}$")
    CEP: str = Field(default="01001000", pattern=r"^\d{8}$")
    cPais: str = Field(default="1058", pattern=r"^\d{4}$")
    xPais: str = Field(default="BRASIL", min_length=2, max_length=60)

    @field_validator("UF")
    @classmethod
    def _validate_uf(cls, value: str) -> str:
        uf = value.strip().upper()
        if uf not in BRAZILIAN_UFS and uf != "EX":
            raise ValueError(f"Invalid Brazilian UF '{value}'.")
        return uf


class NFeParty(BaseModel):
    """Fictional issuer or recipient party for NF-e generation."""

    model_config = ConfigDict(validate_assignment=True)

    CNPJ: str | None = Field(default="11222333000181")
    CPF: str | None = Field(default=None, pattern=r"^\d{11}$")
    xNome: str = Field(
        default="EMPRESA FICTICIA DE TESTE LTDA",
        min_length=2,
        max_length=60,
    )
    xFant: str | None = Field(default="FICTICIA TESTE", max_length=60)
    IE: str = Field(default="110042490114", max_length=14)
    CRT: Literal["1", "2", "3"] = Field(default="3")
    indIEDest: Literal["1", "2", "9"] = Field(default="1")
    ender: NFeAddress = Field(default_factory=NFeAddress)

    @field_validator("CNPJ")
    @classmethod
    def _normalize_cnpj(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_cnpj(value)

    @field_validator("CPF")
    @classmethod
    def _strip_cpf(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @model_validator(mode="after")
    def _validate_document_id(self) -> NFeParty:
        if self.CNPJ is None and self.CPF is None:
            raise ValueError("Either CNPJ or CPF must be provided.")
        if self.CNPJ is not None and self.CPF is not None:
            raise ValueError("Provide either CNPJ or CPF, not both.")
        if self.CNPJ is not None and not is_valid_cnpj(self.CNPJ):
            raise ValueError(f"Invalid CNPJ check digits: '{self.CNPJ}'.")
        if self.CPF is not None and not is_valid_cpf(self.CPF):
            raise ValueError(f"Invalid CPF check digits: '{self.CPF}'.")
        return self


class NFeProduct(BaseModel):
    """Product item for NF-e generation."""

    model_config = ConfigDict(validate_assignment=True)

    cProd: str = Field(default="TEST-001", min_length=1, max_length=60)
    xProd: str = Field(default="PRODUTO FICTICIO DE TESTE", min_length=1, max_length=120)
    NCM: str = Field(default="84713012", pattern=r"^\d{8}$")
    CFOP: str = Field(default="5102", pattern=r"^\d{4}$")
    uCom: str = Field(default="UN", min_length=1, max_length=6)
    qCom: Decimal = Field(default=Decimal("1.0000"), gt=Decimal("0"))
    vUnCom: Decimal = Field(default=Decimal("100.00"), gt=Decimal("0"))
    vDesc: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    vFrete: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    vSeg: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    vOutro: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    orig: str = Field(default="0", pattern=r"^\d$")
    cst_icms: str = Field(default="00", pattern=r"^\d{2,3}$")
    aliquota_icms: Decimal = Field(default=Decimal("18.00"), ge=Decimal("0"), le=Decimal("100"))
    aliquota_ipi: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), le=Decimal("100"))
    difal_uf_dest_aliquota: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    difal_fcp_aliquota: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), le=Decimal("100"))

    @field_validator(
        "qCom",
        "vUnCom",
        "vDesc",
        "vFrete",
        "vSeg",
        "vOutro",
        "aliquota_icms",
        "aliquota_ipi",
        "difal_uf_dest_aliquota",
        "difal_fcp_aliquota",
    )
    @classmethod
    def _ensure_finite_decimal(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not value.is_finite():
            raise ValueError("Decimal value must be finite (NaN/Infinity are not allowed).")
        return value

    @property
    def vProd(self) -> Decimal:
        """Total gross product value (qCom * vUnCom) rounded to 2 decimal places."""
        return (self.qCom * self.vUnCom).quantize(Decimal("0.01"))


class NFePayment(BaseModel):
    """Payment entry (<detPag>) for NF-e 4.00 generation."""

    model_config = ConfigDict(validate_assignment=True)

    indPag: Literal["0", "1"] = Field(default="0", description="0=À vista, 1=A prazo.")
    tPag: str = Field(default="01", pattern=r"^\d{2}$", description="Payment method code.")
    vPag: Decimal | None = Field(default=None, ge=Decimal("0"))

    @field_validator("vPag")
    @classmethod
    def _ensure_finite_vpag(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not value.is_finite():
            raise ValueError("vPag must be finite.")
        return value


class NFeConfig(BaseModel):
    """Configuration for generating a fictional NF-e XML document."""

    model_config = ConfigDict(validate_assignment=True)

    scenario: str = Field(default="basic")
    natOp: str = Field(default="VENDA DE MERCADORIA FICTICIA", min_length=1, max_length=60)
    serie: int = Field(default=1, ge=1, le=999)
    nNF: int = Field(default=1, ge=1, le=999999999)
    cUF: str = Field(default="35", pattern=r"^\d{2}$")
    tpNF: Literal["0", "1"] = Field(default="1")
    idDest: Literal["1", "2", "3"] = Field(default="1")
    finNFe: Literal["1", "2", "3", "4"] = Field(default="1")
    indFinal: Literal["0", "1"] = Field(default="1")
    modFrete: Literal["0", "1", "2", "3", "4", "9"] = Field(default="9")
    issuer: NFeParty = Field(default_factory=NFeParty)
    recipient: NFeParty = Field(
        default_factory=lambda: NFeParty(
            CNPJ="99888777000100",
            xNome="CLIENTE FICTICIO DE TESTE S.A.",
            xFant="CLIENTE TESTE",
            IE="110042490115",
            indIEDest="1",
            ender=NFeAddress(
                xLgr="AV TESTE DESTINATARIO",
                nro="200",
                xBairro="JARDIM TESTE",
                CEP="01310100",
            ),
        )
    )
    products: list[NFeProduct] = Field(default_factory=list)
    freight: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    insurance: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    other_expenses: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    discount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    payments: list[NFePayment] = Field(default_factory=list)
    additional_info: str | None = Field(default=None, max_length=2000)
    simples_nacional: bool = Field(default=False)
