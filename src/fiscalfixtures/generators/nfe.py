"""Fictional NF-e 4.00 XML generator for testing purposes."""

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, cast

from lxml import etree
from pydantic import ValidationError as PydanticValidationError

from fiscalfixtures.exceptions import GeneratorError
from fiscalfixtures.fiscal_rules import (
    UF_TO_CUF,
    compute_nfe_key_dv,
    resolve_interstate_icms_rate,
)
from fiscalfixtures.models.nfe import NFeAddress, NFeConfig, NFeParty, NFePayment, NFeProduct

NFE_NAMESPACE = "http://www.portalfiscal.inf.br/nfe"
_BRT = timezone(timedelta(hours=-3))
_SUPPORTED_SCENARIOS = frozenset(
    {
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
    }
)


def _compute_mod11_dv(key43: str) -> str:
    """Compute the NF-e access key modulo-11 check digit."""
    return compute_nfe_key_dv(key43)


def _sub(parent: etree._Element, tag: str, text: str | None = None) -> etree._Element:
    """Create a namespaced child element with optional text."""
    elem = etree.SubElement(parent, f"{{{NFE_NAMESPACE}}}{tag}")
    if text is not None:
        # Work around third-party lxml stub where _Element.text is inferred as EllipsisType.
        cast(Any, elem).text = text
    return elem


def _fmt_dec(value: Decimal, places: int = 2) -> str:
    """Format a Decimal to fixed decimal places."""
    quant = Decimal("10") ** -places
    return f"{value.quantize(quant)}"


class NFeGenerator:
    """Generates fictional NF-e 4.00 XML documents for automated testing.

    All generated documents use ``tpAmb=2`` (homologation) and fictional
    identifiers. They are strictly for software testing and are never valid
    for production SEFAZ transmission.
    """

    def __init__(self, seed: int | None = None) -> None:
        """Initialize the generator, optionally with a deterministic seed."""
        self._seed = seed

    def generate(
        self,
        *,
        scenario: str = "basic",
        products: int | Sequence[NFeProduct | dict[str, Any]] = 1,
        issuer: NFeParty | dict[str, Any] | None = None,
        recipient: NFeParty | dict[str, Any] | None = None,
        freight: Decimal | float | str = "0.00",
        insurance: Decimal | float | str = "0.00",
        other_expenses: Decimal | float | str = "0.00",
        discount: Decimal | float | str = "0.00",
        additional_info: str | None = None,
        nat_op: str | None = None,
        serie: int = 1,
        n_nf: int | None = None,
        tp_nf: str = "1",
        id_dest: str = "1",
        fin_nfe: str = "1",
        ind_final: str = "1",
        payments: Sequence[NFePayment | dict[str, Any]] | None = None,
        difal_uf_dest_aliquota: Decimal | float | str | None = None,
        difal_fcp_aliquota: Decimal | float | str = "0.00",
    ) -> str:
        """Generate a fictional NF-e 4.00 XML string."""
        if scenario not in _SUPPORTED_SCENARIOS:
            supported = ", ".join(sorted(_SUPPORTED_SCENARIOS))
            raise GeneratorError(
                f"Unknown NF-e scenario '{scenario}'. Supported scenarios: {supported}."
            )

        rng = random.Random(self._seed)

        try:
            freight_dec = Decimal(str(freight))
            insurance_dec = Decimal(str(insurance))
            other_dec = Decimal(str(other_expenses))
            discount_dec = Decimal(str(discount))
        except Exception as exc:
            raise GeneratorError(f"Invalid numeric value for totals: {exc}") from exc

        if min(freight_dec, insurance_dec, other_dec, discount_dec) < Decimal("0"):
            raise GeneratorError(
                "Freight, insurance, other_expenses, and discount values must be non-negative."
            )

        product_list = self._resolve_products(products, scenario, rng)
        resolved_payments = self._resolve_payments(payments)

        config_kwargs: dict[str, Any] = {
            "scenario": scenario,
            "serie": serie,
            "nNF": n_nf if n_nf is not None else rng.randint(1, 9999),
            "tpNF": tp_nf,
            "idDest": id_dest,
            "finNFe": fin_nfe,
            "indFinal": ind_final,
            "products": product_list,
            "freight": freight_dec,
            "insurance": insurance_dec,
            "other_expenses": other_dec,
            "discount": discount_dec,
            "payments": resolved_payments,
            "additional_info": additional_info,
            "simples_nacional": scenario == "simples_nacional",
        }

        if nat_op is not None:
            config_kwargs["natOp"] = nat_op
        if issuer is not None:
            resolved_issuer = (
                issuer if isinstance(issuer, NFeParty) else NFeParty.model_validate(issuer)
            )
            config_kwargs["issuer"] = resolved_issuer
            if resolved_issuer.ender.UF in UF_TO_CUF:
                config_kwargs["cUF"] = UF_TO_CUF[resolved_issuer.ender.UF]
        if recipient is not None:
            config_kwargs["recipient"] = (
                recipient if isinstance(recipient, NFeParty) else NFeParty.model_validate(recipient)
            )

        if scenario == "freight_and_discount":
            if freight_dec == Decimal("0"):
                config_kwargs["freight"] = Decimal("25.00")
            if discount_dec == Decimal("0"):
                config_kwargs["discount"] = Decimal("10.00")
            config_kwargs["modFrete"] = "0"
        elif scenario == "full_totals":
            if freight_dec == Decimal("0"):
                config_kwargs["freight"] = Decimal("30.00")
            if insurance_dec == Decimal("0"):
                config_kwargs["insurance"] = Decimal("15.00")
            if other_dec == Decimal("0"):
                config_kwargs["other_expenses"] = Decimal("5.00")
            if discount_dec == Decimal("0"):
                config_kwargs["discount"] = Decimal("10.00")
            config_kwargs["modFrete"] = "0"
        elif freight_dec > Decimal("0"):
            config_kwargs["modFrete"] = "0"

        if scenario == "interstate_difal":
            config_kwargs["idDest"] = "2"
            config_kwargs["indFinal"] = "1"
            if recipient is None:
                config_kwargs["recipient"] = NFeParty(
                    CNPJ="99888777000100",
                    xNome="CLIENTE FICTICIO DE TESTE S.A.",
                    xFant="CLIENTE TESTE",
                    IE="110042490115",
                    indIEDest="1",
                    ender=NFeAddress(
                        xLgr="AV TESTE DESTINATARIO",
                        nro="200",
                        xBairro="CENTRO",
                        cMun="3304557",
                        xMun="RIO DE JANEIRO",
                        UF="RJ",
                        CEP="20010000",
                    ),
                )
            explicit_dest_rate = (
                Decimal(str(difal_uf_dest_aliquota)) if difal_uf_dest_aliquota is not None else None
            )
            explicit_fcp_rate = Decimal(str(difal_fcp_aliquota))
            for item in product_list:
                if item.CFOP.startswith("5"):
                    item.CFOP = f"6{item.CFOP[1:]}"
                if item.difal_uf_dest_aliquota is None and explicit_dest_rate is not None:
                    item.difal_uf_dest_aliquota = explicit_dest_rate
                if item.difal_fcp_aliquota == Decimal("0") and explicit_fcp_rate > Decimal("0"):
                    item.difal_fcp_aliquota = explicit_fcp_rate
                if item.difal_uf_dest_aliquota is None:
                    raise GeneratorError(
                        "Scenario 'interstate_difal' requires an explicit destination UF "
                        "internal ICMS rate ('difal_uf_dest_aliquota'). FiscalFixtures BR "
                        "does not assume a universal state tax rate."
                    )
        elif scenario == "complementar":
            config_kwargs["finNFe"] = "2"
            config_kwargs["natOp"] = nat_op or "NF-E COMPLEMENTAR FICTICIA"
        elif scenario == "ajuste":
            config_kwargs["finNFe"] = "3"
            config_kwargs["natOp"] = nat_op or "NF-E DE AJUSTE FICTICIA"
        elif scenario == "entrada":
            config_kwargs["tpNF"] = "0"
            config_kwargs["natOp"] = nat_op or "ENTRADA DE MERCADORIA FICTICIA"
            for item in product_list:
                if item.CFOP.startswith("5"):
                    item.CFOP = f"1{item.CFOP[1:]}"

        if scenario == "additional_info" and additional_info is None:
            config_kwargs["additional_info"] = (
                "INFORMACAO ADICIONAL FICTICIA GERADA PARA TESTES AUTOMATIZADOS."
            )

        try:
            config = NFeConfig(**config_kwargs)
        except PydanticValidationError as exc:
            raise GeneratorError(f"Invalid NF-e configuration: {exc}") from exc

        if scenario == "interstate_difal" and config.issuer.ender.UF == config.recipient.ender.UF:
            raise GeneratorError(
                "Scenario 'interstate_difal' does not apply when issuer and recipient "
                f"share the same UF ('{config.issuer.ender.UF}')."
            )

        return self._build_xml(config, rng)

    def _resolve_payments(
        self,
        payments: Sequence[NFePayment | dict[str, Any]] | None,
    ) -> list[NFePayment]:
        """Validate custom payment entries if provided."""
        if not payments:
            return []
        resolved: list[NFePayment] = []
        for entry in payments:
            try:
                resolved.append(
                    entry if isinstance(entry, NFePayment) else NFePayment.model_validate(entry)
                )
            except PydanticValidationError as exc:
                raise GeneratorError(f"Invalid payment specification: {exc}") from exc
        return resolved

    def _resolve_products(
        self,
        products: int | Sequence[NFeProduct | dict[str, Any]],
        scenario: str,
        rng: random.Random,
    ) -> list[NFeProduct]:
        """Build or validate the product list."""
        if isinstance(products, int):
            if products < 1:
                raise GeneratorError("Product count must be at least 1.")
            count = 3 if (scenario == "multiple_products" and products == 1) else products
            items: list[NFeProduct] = []
            for idx in range(1, count + 1):
                price = Decimal(f"{rng.randint(25, 250)}.00")
                qty = Decimal(f"{rng.randint(1, 5)}.0000")
                items.append(
                    NFeProduct(
                        cProd=f"TEST-{idx:03d}",
                        xProd=f"PRODUTO FICTICIO DE TESTE {idx}",
                        qCom=qty,
                        vUnCom=price,
                    )
                )
            return items

        if not products:
            raise GeneratorError("Product list cannot be empty.")

        resolved: list[NFeProduct] = []
        for item in products:
            try:
                resolved.append(
                    item if isinstance(item, NFeProduct) else NFeProduct.model_validate(item)
                )
            except PydanticValidationError as exc:
                raise GeneratorError(f"Invalid product specification: {exc}") from exc
        return resolved

    def _build_xml(
        self,
        config: NFeConfig,
        rng: random.Random,
        *,
        mod: str = "55",
        tp_imp: str = "1",
        ind_pres: str = "1",
        include_dest: bool = True,
    ) -> str:
        """Serialize NFeConfig to an NF-e / NFC-e 4.00 XML string."""
        if self._seed is not None:
            dh_emi = datetime(2026, 11, 30, 10, 0, 0, tzinfo=_BRT)
        else:
            dh_emi = datetime.now(tz=_BRT).replace(microsecond=0)

        c_nf = f"{rng.randint(10000000, 99999999):08d}"
        emitter_doc = (config.issuer.CNPJ or config.issuer.CPF or "11222333000181").zfill(14)
        key43 = (
            f"{config.cUF}"
            f"{dh_emi.strftime('%y%m')}"
            f"{emitter_doc}"
            f"{mod}"
            f"{config.serie:03d}"
            f"{config.nNF:09d}"
            f"1"
            f"{c_nf}"
        )
        c_dv = _compute_mod11_dv(key43)
        access_key = f"{key43}{c_dv}"

        nsmap = cast(dict[str, str], {None: NFE_NAMESPACE})
        root = etree.Element(f"{{{NFE_NAMESPACE}}}NFe", nsmap=nsmap)
        inf_nfe = etree.SubElement(
            root,
            f"{{{NFE_NAMESPACE}}}infNFe",
            Id=f"NFe{access_key}",
            versao="4.00",
        )

        # <ide>
        ide = _sub(inf_nfe, "ide")
        _sub(ide, "cUF", config.cUF)
        _sub(ide, "cNF", c_nf)
        _sub(ide, "natOp", config.natOp)
        _sub(ide, "mod", mod)
        _sub(ide, "serie", str(config.serie))
        _sub(ide, "nNF", str(config.nNF))
        _sub(ide, "dhEmi", dh_emi.isoformat())
        _sub(ide, "tpNF", config.tpNF)
        _sub(ide, "idDest", config.idDest)
        _sub(ide, "cMunFG", config.issuer.ender.cMun)
        _sub(ide, "tpImp", tp_imp)
        _sub(ide, "tpEmis", "1")
        _sub(ide, "cDV", c_dv)
        _sub(ide, "tpAmb", "2")  # Always homologation / test environment
        _sub(ide, "finNFe", config.finNFe)
        _sub(ide, "indFinal", config.indFinal)
        _sub(ide, "indPres", ind_pres)
        _sub(ide, "procEmi", "0")
        _sub(ide, "verProc", "FiscalFixtures-0.1.0")

        # <emit>
        self._append_party(inf_nfe, "emit", config.issuer, is_issuer=True)
        # <dest>
        if include_dest:
            self._append_party(inf_nfe, "dest", config.recipient, is_issuer=False)

        # <det> items & totals accumulation
        total_v_prod = Decimal("0.00")
        total_v_bc = Decimal("0.00")
        total_v_icms = Decimal("0.00")
        total_v_ipi = Decimal("0.00")
        total_v_pis = Decimal("0.00")
        total_v_cofins = Decimal("0.00")
        total_v_frete = config.freight
        total_v_seg = config.insurance
        total_v_outro = config.other_expenses
        total_v_desc = config.discount

        for idx, item in enumerate(config.products, start=1):
            v_prod = item.vProd
            total_v_prod += v_prod
            item_frete = item.vFrete
            item_seg = item.vSeg
            item_outro = item.vOutro
            item_desc = item.vDesc
            if idx == 1:
                item_frete += config.freight
                item_seg += config.insurance
                item_outro += config.other_expenses
                item_desc += config.discount

            total_v_frete += item.vFrete
            total_v_seg += item.vSeg
            total_v_outro += item.vOutro
            total_v_desc += item.vDesc

            det = etree.SubElement(inf_nfe, f"{{{NFE_NAMESPACE}}}det", nItem=str(idx))
            prod = _sub(det, "prod")
            _sub(prod, "cProd", item.cProd)
            _sub(prod, "cEAN", "SEM GTIN")
            _sub(prod, "xProd", item.xProd)
            _sub(prod, "NCM", item.NCM)
            _sub(prod, "CFOP", item.CFOP)
            _sub(prod, "uCom", item.uCom)
            _sub(prod, "qCom", _fmt_dec(item.qCom, 4))
            _sub(prod, "vUnCom", _fmt_dec(item.vUnCom, 4))
            _sub(prod, "vProd", _fmt_dec(v_prod, 2))
            _sub(prod, "cEANTrib", "SEM GTIN")
            _sub(prod, "uTrib", item.uCom)
            _sub(prod, "qTrib", _fmt_dec(item.qCom, 4))
            _sub(prod, "vUnTrib", _fmt_dec(item.vUnCom, 4))
            if item_frete > Decimal("0"):
                _sub(prod, "vFrete", _fmt_dec(item_frete, 2))
            if item_seg > Decimal("0"):
                _sub(prod, "vSeg", _fmt_dec(item_seg, 2))
            if item_desc > Decimal("0"):
                _sub(prod, "vDesc", _fmt_dec(item_desc, 2))
            if item_outro > Decimal("0"):
                _sub(prod, "vOutro", _fmt_dec(item_outro, 2))
            _sub(prod, "indTot", "1")

            imposto = _sub(det, "imposto")
            icms = _sub(imposto, "ICMS")
            if config.simples_nacional:
                icmssn = _sub(icms, "ICMSSN102")
                _sub(icmssn, "orig", item.orig)
                _sub(icmssn, "CSOSN", "102")

                pis = _sub(imposto, "PIS")
                pis_outr = _sub(pis, "PISOutr")
                _sub(pis_outr, "CST", "99")
                _sub(pis_outr, "vBC", "0.00")
                _sub(pis_outr, "pPIS", "0.00")
                _sub(pis_outr, "vPIS", "0.00")

                cofins = _sub(imposto, "COFINS")
                cofins_outr = _sub(cofins, "COFINSOutr")
                _sub(cofins_outr, "CST", "99")
                _sub(cofins_outr, "vBC", "0.00")
                _sub(cofins_outr, "pCOFINS", "0.00")
                _sub(cofins_outr, "vCOFINS", "0.00")
            else:
                v_bc = max(
                    Decimal("0.00"),
                    v_prod - item_desc + item_frete + item_seg + item_outro,
                )
                v_icms = (v_bc * item.aliquota_icms / Decimal("100")).quantize(Decimal("0.01"))
                v_pis = (v_bc * Decimal("0.0165")).quantize(Decimal("0.01"))
                v_cofins = (v_bc * Decimal("0.0760")).quantize(Decimal("0.01"))

                total_v_bc += v_bc
                total_v_icms += v_icms
                total_v_pis += v_pis
                total_v_cofins += v_cofins

                icms00 = _sub(icms, "ICMS00")
                _sub(icms00, "orig", item.orig)
                _sub(icms00, "CST", "00")
                _sub(icms00, "modBC", "3")
                _sub(icms00, "vBC", _fmt_dec(v_bc, 2))
                _sub(icms00, "pICMS", _fmt_dec(item.aliquota_icms, 2))
                _sub(icms00, "vICMS", _fmt_dec(v_icms, 2))

                if item.aliquota_ipi > Decimal("0"):
                    v_ipi = (v_bc * item.aliquota_ipi / Decimal("100")).quantize(Decimal("0.01"))
                    total_v_ipi += v_ipi
                    ipi = _sub(imposto, "IPI")
                    _sub(ipi, "cEnq", "999")
                    ipi_trib = _sub(ipi, "IPITrib")
                    _sub(ipi_trib, "CST", "50")
                    _sub(ipi_trib, "vBC", _fmt_dec(v_bc, 2))
                    _sub(ipi_trib, "pIPI", _fmt_dec(item.aliquota_ipi, 2))
                    _sub(ipi_trib, "vIPI", _fmt_dec(v_ipi, 2))

                pis = _sub(imposto, "PIS")
                pis_aliq = _sub(pis, "PISAliq")
                _sub(pis_aliq, "CST", "01")
                _sub(pis_aliq, "vBC", _fmt_dec(v_bc, 2))
                _sub(pis_aliq, "pPIS", "1.65")
                _sub(pis_aliq, "vPIS", _fmt_dec(v_pis, 2))

                cofins = _sub(imposto, "COFINS")
                cofins_aliq = _sub(cofins, "COFINSAliq")
                _sub(cofins_aliq, "CST", "01")
                _sub(cofins_aliq, "vBC", _fmt_dec(v_bc, 2))
                _sub(cofins_aliq, "pCOFINS", "7.60")
                _sub(cofins_aliq, "vCOFINS", _fmt_dec(v_cofins, 2))

                if (
                    config.idDest == "2"
                    and config.indFinal == "1"
                    and config.issuer.ender.UF != config.recipient.ender.UF
                    and item.difal_uf_dest_aliquota is not None
                    and item.difal_uf_dest_aliquota > Decimal("0")
                ):
                    p_inter = resolve_interstate_icms_rate(
                        config.issuer.ender.UF,
                        config.recipient.ender.UF,
                        item.orig,
                    )
                    p_difal = max(Decimal("0.00"), item.difal_uf_dest_aliquota - p_inter)
                    v_difal = (v_bc * p_difal / Decimal("100")).quantize(Decimal("0.01"))
                    v_fcp_dest = (v_bc * item.difal_fcp_aliquota / Decimal("100")).quantize(
                        Decimal("0.01")
                    )
                    icms_uf_dest = _sub(imposto, "ICMSUFDest")
                    _sub(icms_uf_dest, "vBCUFDest", _fmt_dec(v_bc, 2))
                    _sub(icms_uf_dest, "pFCPUFDest", _fmt_dec(item.difal_fcp_aliquota, 2))
                    _sub(icms_uf_dest, "pICMSUFDest", _fmt_dec(item.difal_uf_dest_aliquota, 2))
                    _sub(icms_uf_dest, "pICMSInter", _fmt_dec(p_inter, 2))
                    _sub(icms_uf_dest, "pICMSInterPart", "100.00")
                    _sub(icms_uf_dest, "vFCPUFDest", _fmt_dec(v_fcp_dest, 2))
                    _sub(icms_uf_dest, "vICMSUFDest", _fmt_dec(v_difal, 2))
                    _sub(icms_uf_dest, "vICMSUFRemet", "0.00")

        total_v_nf = (
            total_v_prod - total_v_desc + total_v_frete + total_v_seg + total_v_outro + total_v_ipi
        )
        if total_v_nf < Decimal("0.00"):
            raise GeneratorError("Discount exceeds total product and freight value (vNF < 0).")

        # <total>
        total_elem = _sub(inf_nfe, "total")
        icms_tot = _sub(total_elem, "ICMSTot")
        _sub(icms_tot, "vBC", _fmt_dec(total_v_bc, 2))
        _sub(icms_tot, "vICMS", _fmt_dec(total_v_icms, 2))
        _sub(icms_tot, "vICMSDeson", "0.00")
        _sub(icms_tot, "vFCP", "0.00")
        _sub(icms_tot, "vBCST", "0.00")
        _sub(icms_tot, "vST", "0.00")
        _sub(icms_tot, "vFCPST", "0.00")
        _sub(icms_tot, "vFCPSTRet", "0.00")
        _sub(icms_tot, "vProd", _fmt_dec(total_v_prod, 2))
        _sub(icms_tot, "vFrete", _fmt_dec(total_v_frete, 2))
        _sub(icms_tot, "vSeg", _fmt_dec(total_v_seg, 2))
        _sub(icms_tot, "vDesc", _fmt_dec(total_v_desc, 2))
        _sub(icms_tot, "vII", "0.00")
        _sub(icms_tot, "vIPI", _fmt_dec(total_v_ipi, 2))
        _sub(icms_tot, "vIPIDevol", "0.00")
        _sub(icms_tot, "vPIS", _fmt_dec(total_v_pis, 2))
        _sub(icms_tot, "vCOFINS", _fmt_dec(total_v_cofins, 2))
        _sub(icms_tot, "vOutro", _fmt_dec(total_v_outro, 2))
        _sub(icms_tot, "vNF", _fmt_dec(total_v_nf, 2))

        # <transp>
        transp = _sub(inf_nfe, "transp")
        _sub(transp, "modFrete", config.modFrete)

        # <pag>
        pag = _sub(inf_nfe, "pag")
        if config.payments:
            for pay in config.payments:
                det_pag = _sub(pag, "detPag")
                _sub(det_pag, "indPag", pay.indPag)
                _sub(det_pag, "tPag", pay.tPag)
                val_pag = pay.vPag if pay.vPag is not None else total_v_nf
                _sub(det_pag, "vPag", _fmt_dec(val_pag, 2))
        elif config.scenario == "multiple_payments":
            half = (total_v_nf / Decimal("2")).quantize(Decimal("0.01"))
            rest = total_v_nf - half
            for ind_pag, t_pag, val_pag in [("0", "01", half), ("1", "15", rest)]:
                det_pag = _sub(pag, "detPag")
                _sub(det_pag, "indPag", ind_pag)
                _sub(det_pag, "tPag", t_pag)
                _sub(det_pag, "vPag", _fmt_dec(val_pag, 2))
        else:
            det_pag = _sub(pag, "detPag")
            _sub(det_pag, "indPag", "0")
            _sub(det_pag, "tPag", "01")
            _sub(det_pag, "vPag", _fmt_dec(total_v_nf, 2))

        # <infAdic>
        if config.additional_info:
            inf_adic = _sub(inf_nfe, "infAdic")
            _sub(inf_adic, "infCpl", config.additional_info)

        xml_body = etree.tostring(
            root,
            pretty_print=True,
            encoding="unicode",
        )
        header = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            "<!-- TEST DATA ONLY - GENERATED BY FISCALFIXTURES BR - "
            "NOT A VALID SEFAZ DOCUMENT -->\n"
        )
        return f"{header}{xml_body}"

    def _append_party(
        self,
        parent: etree._Element,
        tag: str,
        party: NFeParty,
        *,
        is_issuer: bool,
    ) -> None:
        """Append <emit> or <dest> element."""
        node = _sub(parent, tag)
        if party.CNPJ:
            _sub(node, "CNPJ", party.CNPJ)
        elif party.CPF:
            _sub(node, "CPF", party.CPF)

        _sub(node, "xNome", party.xNome)
        if is_issuer and party.xFant:
            _sub(node, "xFant", party.xFant)

        addr_tag = "enderEmit" if is_issuer else "enderDest"
        addr = _sub(node, addr_tag)
        _sub(addr, "xLgr", party.ender.xLgr)
        _sub(addr, "nro", party.ender.nro)
        _sub(addr, "xBairro", party.ender.xBairro)
        _sub(addr, "cMun", party.ender.cMun)
        _sub(addr, "xMun", party.ender.xMun)
        _sub(addr, "UF", party.ender.UF)
        _sub(addr, "CEP", party.ender.CEP)
        _sub(addr, "cPais", party.ender.cPais)
        _sub(addr, "xPais", party.ender.xPais)

        if is_issuer:
            _sub(node, "IE", party.IE)
            _sub(node, "CRT", party.CRT)
        else:
            _sub(node, "indIEDest", party.indIEDest)
            if party.indIEDest == "1":
                _sub(node, "IE", party.IE)
