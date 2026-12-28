"""Fictional NFC-e 4.00 (Modelo 65) XML generator for testing purposes."""

from __future__ import annotations

import random
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from pydantic import ValidationError as PydanticValidationError

from fiscalfixtures.exceptions import GeneratorError
from fiscalfixtures.fiscal_rules import UF_TO_CUF
from fiscalfixtures.generators.nfe import NFeGenerator
from fiscalfixtures.models.nfe import NFeAddress, NFeConfig, NFeParty, NFePayment, NFeProduct

_SUPPORTED_NFCE_SCENARIOS = frozenset(
    {
        "basic",
        "identified_consumer",
        "simples_nacional",
        "multiple_products",
        "discount",
        "pix_payment",
    }
)


def _default_consumer() -> NFeParty:
    """Return a fictional final consumer identified by CPF for NFC-e."""
    return NFeParty(
        CNPJ=None,
        CPF="11122233396",
        xNome="NF-E EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL",
        xFant=None,
        IE="",
        indIEDest="9",
        ender=NFeAddress(
            xLgr="RUA CONSUMIDOR FICTICIO",
            nro="10",
            xBairro="CENTRO",
            CEP="01001000",
        ),
    )


class NFCeGenerator:
    """Generates fictional NFC-e 4.00 (Modelo 65) XML documents for automated testing.

    All generated documents use ``tpAmb=2`` (homologation), ``mod=65``,
    ``tpImp=4`` (DANFE NFC-e), and fictional identifiers.
    """

    def __init__(self, seed: int | None = None) -> None:
        """Initialize the NFC-e generator, optionally with a deterministic seed."""
        self._seed = seed
        self._nfe = NFeGenerator(seed=seed)

    def generate(
        self,
        *,
        scenario: str = "basic",
        products: int | Sequence[NFeProduct | dict[str, Any]] = 1,
        issuer: NFeParty | dict[str, Any] | None = None,
        recipient: NFeParty | dict[str, Any] | None = None,
        discount: Decimal | float | str = "0.00",
        additional_info: str | None = None,
        nat_op: str = "VENDA A CONSUMIDOR FICTICIA",
        serie: int = 1,
        n_nf: int | None = None,
        ind_pres: str = "1",
        payments: Sequence[NFePayment | dict[str, Any]] | None = None,
    ) -> str:
        """Generate a fictional NFC-e 4.00 (Modelo 65) XML string."""
        if scenario not in _SUPPORTED_NFCE_SCENARIOS:
            supported = ", ".join(sorted(_SUPPORTED_NFCE_SCENARIOS))
            raise GeneratorError(
                f"Unknown NFC-e scenario '{scenario}'. Supported scenarios: {supported}."
            )
        if ind_pres not in {"1", "9"}:
            raise GeneratorError("NFC-e ind_pres must be '1' (presencial) or '9' (entrega).")

        rng = random.Random(self._seed)

        try:
            discount_dec = Decimal(str(discount))
        except Exception as exc:
            raise GeneratorError(f"Invalid numeric discount value: {exc}") from exc
        if discount_dec < Decimal("0"):
            raise GeneratorError("Discount value must be non-negative.")

        nfe_scenario = "basic"
        if scenario == "multiple_products":
            nfe_scenario = "multiple_products"
        elif scenario == "simples_nacional":
            nfe_scenario = "simples_nacional"

        product_list = self._nfe._resolve_products(products, nfe_scenario, rng)
        resolved_payments = self._nfe._resolve_payments(payments)
        if resolved_payments is None and scenario == "pix_payment":
            resolved_payments = [NFePayment(indPag="0", tPag="17")]

        if scenario == "discount" and discount_dec == Decimal("0"):
            discount_dec = Decimal("2.00")

        try:
            if issuer is None:
                issuer_model = NFeParty(CRT="1") if scenario == "simples_nacional" else NFeParty()
            elif isinstance(issuer, NFeParty):
                issuer_model = issuer
            else:
                issuer_model = NFeParty.model_validate(issuer)

            include_dest = recipient is not None or scenario == "identified_consumer"
            if recipient is None:
                recipient_model = _default_consumer()
            elif isinstance(recipient, NFeParty):
                recipient_model = recipient
            else:
                recipient_model = NFeParty.model_validate(recipient)
            cuf = UF_TO_CUF[issuer_model.ender.UF]
            config = NFeConfig(
                scenario=nfe_scenario,
                natOp=nat_op,
                serie=serie,
                nNF=n_nf if n_nf is not None else rng.randint(1, 99999),
                cUF=cuf,
                tpNF="1",
                idDest="1",
                finNFe="1",
                indFinal="1",
                modFrete="9",
                issuer=issuer_model,
                recipient=recipient_model,
                products=product_list,
                discount=discount_dec,
                additional_info=additional_info
                or ("DOCUMENTO EMITIDO EM HOMOLOGACAO - SEM VALOR FISCAL"),
                simples_nacional=(scenario == "simples_nacional" or issuer_model.CRT == "1"),
                payments=resolved_payments,
            )
        except PydanticValidationError as exc:
            raise GeneratorError(f"Invalid NFC-e configuration: {exc}") from exc

        return self._nfe._build_xml(
            config,
            rng,
            mod="65",
            tp_imp="4",
            ind_pres=ind_pres,
            include_dest=include_dest,
        )
