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
from fiscalfixtures.models.nfe import NFeConfig, NFeParty, NFeProduct

NFE_NAMESPACE = "http://www.portalfiscal.inf.br/nfe"
_BRT = timezone(timedelta(hours=-3))
_SUPPORTED_SCENARIOS = frozenset(
    {
        "basic",
        "multiple_products",
        "freight_and_discount",
        "additional_info",
        "simples_nacional",
    }
)


def _compute_mod11_dv(key43: str) -> str:
    """Compute the NF-e access key modulo-11 check digit."""
    weights = [2, 3, 4, 5, 6, 7, 8, 9]
    total = 0
    for idx, ch in enumerate(reversed(key43)):
        total += int(ch) * weights[idx % len(weights)]
    remainder = total % 11
    dv = 0 if remainder in (0, 1) else 11 - remainder
    return str(dv)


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
        discount: Decimal | float | str = "0.00",
        additional_info: str | None = None,
        nat_op: str | None = None,
        serie: int = 1,
        n_nf: int | None = None,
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
            discount_dec = Decimal(str(discount))
        except Exception as exc:
            raise GeneratorError(f"Invalid numeric value for freight or discount: {exc}") from exc

        if freight_dec < Decimal("0") or discount_dec < Decimal("0"):
            raise GeneratorError("Freight and discount values must be non-negative.")

        product_list = self._resolve_products(products, scenario, rng)
        config_kwargs: dict[str, Any] = {
            "scenario": scenario,
            "serie": serie,
            "nNF": n_nf if n_nf is not None else rng.randint(1, 9999),
            "products": product_list,
            "freight": freight_dec,
            "discount": discount_dec,
            "additional_info": additional_info,
            "simples_nacional": scenario == "simples_nacional",
        }

        if nat_op is not None:
            config_kwargs["natOp"] = nat_op
        if issuer is not None:
            config_kwargs["issuer"] = (
                issuer if isinstance(issuer, NFeParty) else NFeParty.model_validate(issuer)
            )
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
        elif freight_dec > Decimal("0"):
            config_kwargs["modFrete"] = "0"

        if scenario == "additional_info" and additional_info is None:
            config_kwargs["additional_info"] = (
                "INFORMACAO ADICIONAL FICTICIA GERADA PARA TESTES AUTOMATIZADOS."
            )

        try:
            config = NFeConfig(**config_kwargs)
        except PydanticValidationError as exc:
            raise GeneratorError(f"Invalid NF-e configuration: {exc}") from exc

        return self._build_xml(config, rng)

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

    def _build_xml(self, config: NFeConfig, rng: random.Random) -> str:
        """Serialize NFeConfig to an NF-e 4.00 XML string."""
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
            f"55"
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
        _sub(ide, "mod", "55")
        _sub(ide, "serie", str(config.serie))
        _sub(ide, "nNF", str(config.nNF))
        _sub(ide, "dhEmi", dh_emi.isoformat())
        _sub(ide, "tpNF", config.tpNF)
        _sub(ide, "idDest", config.idDest)
        _sub(ide, "cMunFG", config.issuer.ender.cMun)
        _sub(ide, "tpImp", "1")
        _sub(ide, "tpEmis", "1")
        _sub(ide, "cDV", c_dv)
        _sub(ide, "tpAmb", "2")  # Always homologation / test environment
        _sub(ide, "finNFe", config.finNFe)
        _sub(ide, "indFinal", "1")
        _sub(ide, "indPres", "1")
        _sub(ide, "procEmi", "0")
        _sub(ide, "verProc", "FiscalFixturesBR-0.1.0")

        # <emit>
        self._append_party(inf_nfe, "emit", config.issuer, is_issuer=True)
        # <dest>
        self._append_party(inf_nfe, "dest", config.recipient, is_issuer=False)

        # <det> items & totals accumulation
        total_v_prod = Decimal("0.00")
        total_v_bc = Decimal("0.00")
        total_v_icms = Decimal("0.00")
        total_v_pis = Decimal("0.00")
        total_v_cofins = Decimal("0.00")
        total_v_frete = config.freight
        total_v_desc = config.discount

        for idx, item in enumerate(config.products, start=1):
            v_prod = item.vProd
            total_v_prod += v_prod
            item_frete = item.vFrete
            item_desc = item.vDesc
            if idx == 1:
                item_frete += config.freight
                item_desc += config.discount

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
            if item_frete > Decimal("0"):
                _sub(prod, "vFrete", _fmt_dec(item_frete, 2))
            if item_desc > Decimal("0"):
                _sub(prod, "vDesc", _fmt_dec(item_desc, 2))
            _sub(prod, "cEANTrib", "SEM GTIN")
            _sub(prod, "uTrib", item.uCom)
            _sub(prod, "qTrib", _fmt_dec(item.qCom, 4))
            _sub(prod, "vUnTrib", _fmt_dec(item.vUnCom, 4))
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
                v_bc = max(Decimal("0.00"), v_prod - item_desc + item_frete)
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

        total_v_nf = total_v_prod - total_v_desc + total_v_frete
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
        _sub(icms_tot, "vSeg", "0.00")
        _sub(icms_tot, "vDesc", _fmt_dec(total_v_desc, 2))
        _sub(icms_tot, "vII", "0.00")
        _sub(icms_tot, "vIPI", "0.00")
        _sub(icms_tot, "vIPIDevol", "0.00")
        _sub(icms_tot, "vPIS", _fmt_dec(total_v_pis, 2))
        _sub(icms_tot, "vCOFINS", _fmt_dec(total_v_cofins, 2))
        _sub(icms_tot, "vOutro", "0.00")
        _sub(icms_tot, "vNF", _fmt_dec(total_v_nf, 2))

        # <transp>
        transp = _sub(inf_nfe, "transp")
        _sub(transp, "modFrete", config.modFrete)

        # <pag>
        pag = _sub(inf_nfe, "pag")
        det_pag = _sub(pag, "detPag")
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
