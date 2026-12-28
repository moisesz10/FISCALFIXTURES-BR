"""Multi-stage secure XML validator for Brazilian fiscal documents."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

from lxml import etree

from fiscalfixtures.exceptions import ValidationError
from fiscalfixtures.fiscal_rules import (
    BRAZILIAN_UFS,
    UF_TO_CUF,
    calculate_expected_vnf,
    is_valid_cnpj,
    is_valid_cpf,
    is_valid_nfe_access_key,
)
from fiscalfixtures.models.nfe import ValidationResult
from fiscalfixtures.validators.schema_validator import (
    SchemaValidator,
    create_secure_xml_parser,
)

NFE_NAMESPACE = "http://www.portalfiscal.inf.br/nfe"
DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB
DEFAULT_MAX_DEPTH = 64

# Reject DOCTYPE / ENTITY declarations to block XXE and entity expansion payloads.
_FORBIDDEN_XML_DECL_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)

_REQUIRED_INF_NFE_SECTIONS = ("ide", "emit", "det", "total", "transp")


def _max_tree_depth(root: etree._Element, limit: int = DEFAULT_MAX_DEPTH) -> int:
    """Compute XML tree depth iteratively up to ``limit + 1`` to prevent recursion DoS."""
    max_depth = 1
    stack: list[tuple[etree._Element, int]] = [(root, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > max_depth:
            max_depth = depth
        if max_depth > limit:
            return max_depth
        for child in node:
            stack.append((child, depth + 1))
    return max_depth


def _elem_tag(elem: etree._Element) -> str:
    """Safely extract element tag as str across lxml stub variations."""
    return str(cast(Any, elem).tag)


def _elem_text(elem: etree._Element) -> str | None:
    """Safely extract element text across lxml stub variations."""
    return cast(str | None, cast(Any, elem).text)


def _parse_finite_decimal(raw_text: str, *, allow_negative: bool = False) -> Decimal:
    """Parse a finite Decimal, rejecting NaN, Infinity, and negative values by default."""
    val = Decimal(raw_text.strip())
    if not val.is_finite():
        raise InvalidOperation("Non-finite decimal is not allowed.")
    if not allow_negative and val < Decimal("0"):
        raise InvalidOperation("Negative value is not allowed.")
    return val


def _local_name(tag: str) -> str:
    """Strip XML namespace from a Clark-notation tag."""
    if tag.startswith("{") and "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _extract_namespace(tag: str) -> str | None:
    """Extract XML namespace URI from a Clark-notation tag."""
    if tag.startswith("{") and "}" in tag:
        return tag[1:].split("}", 1)[0]
    return None


def _find_child(parent: etree._Element, name: str, namespace: str | None) -> etree._Element | None:
    """Find a direct child element matching tag name (and namespace if present)."""
    qname = f"{{{namespace}}}{name}" if namespace else name
    return parent.find(qname)


def _findall_children(
    parent: etree._Element, name: str, namespace: str | None
) -> list[etree._Element]:
    """Find all direct child elements matching tag name."""
    qname = f"{{{namespace}}}{name}" if namespace else name
    return parent.findall(qname)


def validate_xml_string(
    xml_content: str | bytes,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Validate an XML string or bytes payload across well-formedness, structural, and XSD."""
    if isinstance(xml_content, str):
        raw_bytes = xml_content.encode("utf-8")
    elif isinstance(xml_content, bytes):
        raw_bytes = xml_content
    else:
        raise ValidationError("xml_content must be str or bytes.")

    if not raw_bytes.strip():
        return ValidationResult(
            is_valid=False,
            errors=["XML input is empty."],
            validation_stage="well_formedness",
        )

    if len(raw_bytes) > max_bytes:
        return ValidationResult(
            is_valid=False,
            errors=[f"XML payload exceeds maximum allowed size of {max_bytes} bytes."],
            validation_stage="well_formedness",
        )

    if _FORBIDDEN_XML_DECL_RE.search(raw_bytes):
        return ValidationResult(
            is_valid=False,
            errors=[
                "Forbidden XML construct detected (<!DOCTYPE or <!ENTITY). "
                "External entities and DTD declarations are disabled for security."
            ],
            validation_stage="well_formedness",
        )

    parser = create_secure_xml_parser()
    try:
        root = etree.fromstring(raw_bytes, parser=parser)
    except (etree.XMLSyntaxError, ValueError) as exc:
        return ValidationResult(
            is_valid=False,
            errors=[f"XML syntax/encoding error: {exc}"],
            validation_stage="well_formedness",
        )

    if _max_tree_depth(root) > DEFAULT_MAX_DEPTH:
        return ValidationResult(
            is_valid=False,
            errors=[f"XML nesting depth exceeds maximum allowed limit ({DEFAULT_MAX_DEPTH})."],
            validation_stage="well_formedness",
        )

    return _validate_tree(root, xsd_path=xsd_path, expected_xsd_sha256=expected_xsd_sha256)


def validate_xml_file(
    file_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Read and validate an XML file from disk with size and security checks."""
    path = Path(file_path)
    if not path.is_file():
        return ValidationResult(
            is_valid=False,
            errors=[f"XML file not found: '{path}'."],
            validation_stage="well_formedness",
        )

    try:
        size = path.stat().st_size
        if size > max_bytes:
            return ValidationResult(
                is_valid=False,
                errors=[
                    f"File '{path}' ({size} bytes) exceeds max allowed size ({max_bytes} bytes)."
                ],
                validation_stage="well_formedness",
            )
        raw_bytes = path.read_bytes()
    except OSError as exc:
        return ValidationResult(
            is_valid=False,
            errors=[f"Unable to read XML file '{path}': {exc}"],
            validation_stage="well_formedness",
        )

    return validate_xml_string(
        raw_bytes,
        max_bytes=max_bytes,
        xsd_path=xsd_path,
        expected_xsd_sha256=expected_xsd_sha256,
    )


def validate_xml(
    source: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Validate an XML file path or raw XML string.

    If ``source`` is a ``Path`` or a string that does not start with ``<``,
    it is treated as a file path. Otherwise it is validated as raw XML content.
    """
    if isinstance(source, Path):
        return validate_xml_file(
            source,
            max_bytes=max_bytes,
            xsd_path=xsd_path,
            expected_xsd_sha256=expected_xsd_sha256,
        )
    if isinstance(source, str) and source.lstrip().startswith("<"):
        return validate_xml_string(
            source,
            max_bytes=max_bytes,
            xsd_path=xsd_path,
            expected_xsd_sha256=expected_xsd_sha256,
        )
    return validate_xml_file(
        source,
        max_bytes=max_bytes,
        xsd_path=xsd_path,
        expected_xsd_sha256=expected_xsd_sha256,
    )


def _validate_tree(
    root: etree._Element,
    *,
    xsd_path: str | Path | None = None,
    expected_xsd_sha256: str | None = None,
) -> ValidationResult:
    """Run structural, basic business-rule, and optional XSD validation on a parsed XML tree."""
    errors: list[str] = []
    warnings: list[str] = []

    root_tag = _elem_tag(root)
    root_name = _local_name(root_tag)
    namespace = _extract_namespace(root_tag)

    if root_name not in {"NFe", "nfeProc"}:
        errors.append(f"Unsupported root element '<{root_name}>'. Expected '<NFe>' or '<nfeProc>'.")
        return ValidationResult(
            is_valid=False,
            errors=errors,
            validation_stage="structural",
        )

    document_type = "NF-e"

    if namespace != NFE_NAMESPACE:
        errors.append(
            f"Invalid or missing NF-e namespace: got '{namespace}', expected '{NFE_NAMESPACE}'."
        )

    prot_chnfe: str | None = None
    if root_name == "nfeProc":
        found_nfe = _find_child(root, "NFe", namespace)
        if found_nfe is None:
            errors.append("Missing <NFe> child inside <nfeProc>.")
            return ValidationResult(
                is_valid=False,
                errors=errors,
                document_type=document_type,
                validation_stage="structural",
            )
        nfe_node = found_nfe
        prot_nfe = _find_child(root, "protNFe", namespace)
        if prot_nfe is not None:
            inf_prot = _find_child(prot_nfe, "infProt", namespace)
            if inf_prot is not None:
                chnfe_node = _find_child(inf_prot, "chNFe", namespace)
                if chnfe_node is not None and _elem_text(chnfe_node):
                    prot_chnfe = (_elem_text(chnfe_node) or "").strip()
    else:
        nfe_node = root

    inf_nfe = _find_child(nfe_node, "infNFe", namespace)
    if inf_nfe is None:
        errors.append("Missing required <infNFe> element.")
        return ValidationResult(
            is_valid=False,
            errors=errors,
            document_type=document_type,
            validation_stage="structural",
        )

    schema_version = inf_nfe.get("versao")
    if not schema_version:
        errors.append("Missing 'versao' attribute on <infNFe>.")
    elif schema_version != "4.00":
        errors.append(f"Unsupported <infNFe> layout version '{schema_version}'. Expected '4.00'.")

    ide_node = _find_child(inf_nfe, "ide", namespace)
    mod_val = ""
    if ide_node is not None:
        mod_node_preview = _find_child(ide_node, "mod", namespace)
        mod_preview_text = _elem_text(mod_node_preview) if mod_node_preview is not None else None
        mod_val = mod_preview_text.strip() if mod_preview_text else ""
    if mod_val == "65":
        document_type = "NFC-e"

    for section in _REQUIRED_INF_NFE_SECTIONS:
        if _find_child(inf_nfe, section, namespace) is None:
            errors.append(f"Missing required <{section}> section inside <infNFe>.")
    if mod_val != "65" and _find_child(inf_nfe, "dest", namespace) is None:
        errors.append("Missing required <dest> section inside <infNFe>.")

    if ide_node is not None:
        mod_node = _find_child(ide_node, "mod", namespace)
        mod_text = _elem_text(mod_node) if mod_node is not None else None
        if mod_node is None or not (mod_text and mod_text.strip()):
            errors.append("Missing required <mod> inside <ide>.")
        elif mod_text.strip() not in {"55", "65"}:
            errors.append(
                f"Invalid <mod> '{mod_text.strip()}'. Expected '55' (NF-e) or '65' (NFC-e)."
            )

        nnf_node = _find_child(ide_node, "nNF", namespace)
        nnf_text = _elem_text(nnf_node) if nnf_node is not None else None
        if nnf_node is None or not (nnf_text and nnf_text.strip()):
            errors.append("Missing required <nNF> inside <ide>.")
        elif not re.fullmatch(r"[1-9]\d{0,8}", nnf_text.strip()):
            errors.append(f"Invalid <nNF> '{nnf_text.strip()}'. Expected integer 1..999999999.")

        serie_node = _find_child(ide_node, "serie", namespace)
        serie_text = _elem_text(serie_node) if serie_node is not None else None
        if serie_node is None or not (serie_text and serie_text.strip()):
            errors.append("Missing required <serie> inside <ide>.")
        elif not re.fullmatch(r"\d{1,3}", serie_text.strip()):
            errors.append(f"Invalid <serie> '{serie_text.strip()}'. Expected 0..999.")

        dhemi_node = _find_child(ide_node, "dhEmi", namespace)
        dhemi_text = _elem_text(dhemi_node) if dhemi_node is not None else None
        if dhemi_node is None or not (dhemi_text and dhemi_text.strip()):
            errors.append("Missing required <dhEmi> inside <ide>.")
        else:
            try:
                datetime.fromisoformat(dhemi_text.strip())
            except ValueError:
                errors.append(
                    f"Invalid <dhEmi> '{dhemi_text.strip()}'. Expected ISO-8601 datetime."
                )

        for enum_tag, allowed_vals in (
            ("tpAmb", {"1", "2"}),
            ("tpNF", {"0", "1"}),
            ("idDest", {"1", "2", "3"}),
            ("finNFe", {"1", "2", "3", "4"}),
        ):
            enum_node = _find_child(ide_node, enum_tag, namespace)
            enum_text = _elem_text(enum_node) if enum_node is not None else None
            if enum_node is None or not (enum_text and enum_text.strip()):
                errors.append(f"Missing required <{enum_tag}> inside <ide>.")
            elif enum_text.strip() not in allowed_vals:
                errors.append(
                    f"Invalid <{enum_tag}> '{enum_text.strip()}'. "
                    f"Expected one of {sorted(allowed_vals)}."
                )

        ind_final_node = _find_child(ide_node, "indFinal", namespace)
        ind_final_text = _elem_text(ind_final_node) if ind_final_node is not None else None
        if ind_final_text is not None and ind_final_text.strip() not in {"0", "1"}:
            errors.append(f"Invalid <indFinal> '{ind_final_text.strip()}'. Expected '0' or '1'.")

        for req_tag, pattern, desc in (
            ("cUF", r"\d{2}", "2-digit IBGE UF code"),
            ("tpEmis", r"[1-9]", "1-digit emission type (1..9)"),
            ("cNF", r"\d{8}", "8-digit numeric code"),
            ("cDV", r"\d", "1-digit check digit"),
        ):
            req_node = _find_child(ide_node, req_tag, namespace)
            req_text = _elem_text(req_node) if req_node is not None else None
            if req_node is None or not (req_text and req_text.strip()):
                errors.append(f"Missing required <{req_tag}> inside <ide>.")
            elif not re.fullmatch(pattern, req_text.strip()):
                errors.append(f"Invalid <{req_tag}> '{req_text.strip()}'. Expected {desc}.")

    for party_tag, addr_tag in (("emit", "enderEmit"), ("dest", "enderDest")):
        party_node = _find_child(inf_nfe, party_tag, namespace)
        if party_node is None:
            continue
        xnome_node = _find_child(party_node, "xNome", namespace)
        xnome_val = _elem_text(xnome_node) if xnome_node is not None else None
        if xnome_node is None or not (xnome_val and xnome_val.strip()):
            errors.append(f"Missing required <xNome> inside <{party_tag}>.")
        cnpj_node = _find_child(party_node, "CNPJ", namespace)
        cpf_node = _find_child(party_node, "CPF", namespace)
        if cnpj_node is not None and cpf_node is not None:
            errors.append(f"<{party_tag}> cannot contain both <CNPJ> and <CPF>.")
        elif party_tag == "emit" and cnpj_node is None and cpf_node is None:
            errors.append("Missing <CNPJ> or <CPF> inside <emit>.")
        addr_node = _find_child(party_node, addr_tag, namespace)
        if addr_node is not None:
            uf_node = _find_child(addr_node, "UF", namespace)
            uf_val = (_elem_text(uf_node) or "").strip().upper() if uf_node is not None else ""
            if uf_node is not None and uf_val not in BRAZILIAN_UFS and uf_val != "EX":
                errors.append(f"Invalid <UF> '{uf_val}' inside <{addr_tag}>.")
            cmun_node = _find_child(addr_node, "cMun", namespace)
            cmun_val = (_elem_text(cmun_node) or "").strip() if cmun_node is not None else ""
            expected_addr_cuf = UF_TO_CUF.get(uf_val)
            if (
                expected_addr_cuf is not None
                and re.fullmatch(r"\d{7}", cmun_val)
                and cmun_val[:2] != expected_addr_cuf
            ):
                errors.append(
                    f"<{addr_tag}>/<cMun> '{cmun_val}' does not match <UF> '{uf_val}' "
                    f"(expected prefix '{expected_addr_cuf}')."
                )

    # Validate numeric & required fields in <det>/<prod> and <total>/<ICMSTot>
    det_nodes = _findall_children(inf_nfe, "det", namespace)
    sum_v_prod = Decimal("0.00")
    item_amounts: list[tuple[int, Decimal, Decimal, Decimal]] = []
    for idx, det in enumerate(det_nodes, start=1):
        n_item = det.get("nItem")
        if n_item is not None and not re.fullmatch(r"[1-9]\d{0,2}", n_item.strip()):
            errors.append(f"Invalid nItem='{n_item}' on <det> item #{idx}.")
        prod = _find_child(det, "prod", namespace)
        if prod is None:
            errors.append(f"Missing <prod> inside <det> item #{idx}.")
            continue
        for req_text_tag in ("xProd", "uCom"):
            req_elem = _find_child(prod, req_text_tag, namespace)
            req_val = _elem_text(req_elem) if req_elem is not None else None
            if req_elem is None or not (req_val and req_val.strip()):
                errors.append(f"Missing <{req_text_tag}> in <det> item #{idx}.")

        ncm_elem = _find_child(prod, "NCM", namespace)
        ncm_val = _elem_text(ncm_elem) if ncm_elem is not None else None
        if ncm_val is not None and not re.fullmatch(r"(?:\d{8}|00)", ncm_val.strip()):
            errors.append(f"Invalid <NCM> '{ncm_val.strip()}' in <det> item #{idx}.")

        cfop_elem = _find_child(prod, "CFOP", namespace)
        cfop_val = _elem_text(cfop_elem) if cfop_elem is not None else None
        if cfop_val is not None and not re.fullmatch(r"\d{4}", cfop_val.strip()):
            errors.append(f"Invalid <CFOP> '{cfop_val.strip()}' in <det> item #{idx}.")

        parsed_nums: dict[str, Decimal] = {}
        for num_tag in ("qCom", "vUnCom", "vProd"):
            elem = _find_child(prod, num_tag, namespace)
            elem_text = _elem_text(elem) if elem is not None else None
            if elem is None or not (elem_text and elem_text.strip()):
                errors.append(f"Missing <{num_tag}> in <det> item #{idx}.")
                continue
            try:
                val = _parse_finite_decimal(elem_text)
                if num_tag == "qCom" and val <= Decimal("0"):
                    errors.append(f"<qCom> must be greater than zero in <det> item #{idx}.")
                parsed_nums[num_tag] = val
                if num_tag == "vProd":
                    sum_v_prod += val
            except InvalidOperation:
                errors.append(f"Invalid numeric value '{elem_text}' in <{num_tag}> (item #{idx}).")
        if {"qCom", "vUnCom", "vProd"}.issubset(parsed_nums):
            item_amounts.append(
                (idx, parsed_nums["qCom"], parsed_nums["vUnCom"], parsed_nums["vProd"])
            )

    icms_tot_values: dict[str, Decimal] = {}
    total_node = _find_child(inf_nfe, "total", namespace)
    if total_node is not None:
        icms_tot = _find_child(total_node, "ICMSTot", namespace)
        if icms_tot is None:
            errors.append("Missing <ICMSTot> inside <total>.")
        else:
            for tot_tag in ("vProd", "vNF"):
                elem = _find_child(icms_tot, tot_tag, namespace)
                elem_text = _elem_text(elem) if elem is not None else None
                if elem is None or not (elem_text and elem_text.strip()):
                    errors.append(f"Missing <{tot_tag}> inside <ICMSTot>.")
                else:
                    try:
                        icms_tot_values[tot_tag] = _parse_finite_decimal(elem_text)
                    except InvalidOperation:
                        errors.append(
                            f"Invalid numeric value '{elem_text}' in <ICMSTot>/<{tot_tag}>."
                        )
            for opt_tag in (
                "vDesc",
                "vICMSDeson",
                "vST",
                "vFCPST",
                "vFrete",
                "vSeg",
                "vOutro",
                "vII",
                "vIPI",
                "vIPIDevol",
            ):
                opt_elem = _find_child(icms_tot, opt_tag, namespace)
                opt_text = _elem_text(opt_elem) if opt_elem is not None else None
                if opt_text and opt_text.strip():
                    try:
                        icms_tot_values[opt_tag] = _parse_finite_decimal(opt_text)
                    except InvalidOperation:
                        errors.append(
                            f"Invalid numeric value '{opt_text}' in <ICMSTot>/<{opt_tag}>."
                        )

    if ide_node is not None:
        tp_amb = _find_child(ide_node, "tpAmb", namespace)
        if tp_amb is not None and _elem_text(tp_amb) == "1":
            warnings.append(
                "Document has tpAmb=1 (production). FiscalFixtures BR is intended for "
                "test/homologation data (tpAmb=2) only."
            )

    if errors:
        return ValidationResult(
            is_valid=False,
            errors=errors,
            warnings=warnings,
            document_type=document_type,
            schema_version=schema_version,
            validation_stage="structural",
        )

    business_errors = _validate_business_rules(
        inf_nfe=inf_nfe,
        namespace=namespace,
        sum_v_prod=sum_v_prod,
        icms_tot_values=icms_tot_values,
        item_amounts=item_amounts,
        prot_chnfe=prot_chnfe,
    )
    if business_errors:
        return ValidationResult(
            is_valid=False,
            errors=business_errors,
            warnings=warnings,
            document_type=document_type,
            schema_version=schema_version,
            validation_stage="business_rules",
        )

    if xsd_path is not None:
        schema_validator = SchemaValidator(xsd_path, expected_sha256=expected_xsd_sha256)
        xsd_errors = schema_validator.validate(root)
        if xsd_errors:
            return ValidationResult(
                is_valid=False,
                errors=xsd_errors,
                warnings=warnings,
                document_type=document_type,
                schema_version=schema_version,
                validation_stage="xsd",
            )

    warnings.append(
        "Structural validation passed. Note: structural validity does not imply SEFAZ "
        "authorization or legal fiscal compliance."
    )

    return ValidationResult(
        is_valid=True,
        errors=[],
        warnings=warnings,
        document_type=document_type,
        schema_version=schema_version,
        validation_stage="completed",
    )


def _validate_business_rules(
    *,
    inf_nfe: etree._Element,
    namespace: str | None,
    sum_v_prod: Decimal,
    icms_tot_values: dict[str, Decimal],
    item_amounts: list[tuple[int, Decimal, Decimal, Decimal]],
    prot_chnfe: str | None = None,
) -> list[str]:
    """Validate documented NF-e 4.00 business rules (MOC NF-e 4.00 / Receita Federal)."""
    errors: list[str] = []

    inf_id = inf_nfe.get("Id") or ""
    chave = inf_id[3:] if inf_id.startswith("NFe") else ""
    if not inf_id.startswith("NFe") or not is_valid_nfe_access_key(chave):
        errors.append(
            f"Invalid <infNFe> Id '{inf_id}': expected 'NFe' + 44-char key with valid mod-11 cDV."
        )
    else:
        if prot_chnfe is not None and prot_chnfe.upper() != chave.upper():
            errors.append(
                f"<protNFe>/<infProt>/<chNFe> ({prot_chnfe}) diverges from <infNFe> Id ({chave})."
            )
        ide_node = _find_child(inf_nfe, "ide", namespace)
        if ide_node is not None:
            for tag, expected_slice in (
                ("cUF", chave[0:2]),
                ("mod", chave[20:22]),
                ("tpEmis", chave[34:35]),
                ("cNF", chave[35:43]),
                ("cDV", chave[43:44]),
            ):
                node = _find_child(ide_node, tag, namespace)
                val_txt = (_elem_text(node) or "").strip() if node is not None else ""
                if val_txt and val_txt != expected_slice:
                    errors.append(
                        f"Access key <{tag}> mismatch: key has '{expected_slice}', "
                        f"XML has '{val_txt}'."
                    )
            for tag, key_int_slice in (
                ("serie", int(chave[22:25])),
                ("nNF", int(chave[25:34])),
            ):
                node = _find_child(ide_node, tag, namespace)
                val_txt = (_elem_text(node) or "").strip() if node is not None else ""
                if val_txt and val_txt.isdigit() and int(val_txt) != key_int_slice:
                    errors.append(
                        f"Access key <{tag}> mismatch: key has {key_int_slice}, "
                        f"XML has {int(val_txt)}."
                    )
            dhemi_node = _find_child(ide_node, "dhEmi", namespace)
            dhemi_txt = (_elem_text(dhemi_node) or "").strip() if dhemi_node is not None else ""
            if dhemi_txt:
                try:
                    expected_aamm = datetime.fromisoformat(dhemi_txt).strftime("%y%m")
                    if chave[2:6] != expected_aamm:
                        errors.append(
                            f"Access key <AAMM> mismatch: key has '{chave[2:6]}', "
                            f"dhEmi has '{expected_aamm}'."
                        )
                except ValueError:
                    pass

        emit_node = _find_child(inf_nfe, "emit", namespace)
        if emit_node is not None:
            emit_cnpj_node = _find_child(emit_node, "CNPJ", namespace)
            emit_cpf_node = _find_child(emit_node, "CPF", namespace)
            emit_doc = ""
            if emit_cnpj_node is not None:
                emit_doc = (_elem_text(emit_cnpj_node) or "").strip().upper()
            elif emit_cpf_node is not None:
                emit_doc = (_elem_text(emit_cpf_node) or "").strip().zfill(14)
            if emit_doc and chave[6:20].upper() != emit_doc:
                errors.append(
                    f"Access key issuer document mismatch: key has '{chave[6:20]}', "
                    f"<emit> has '{emit_doc}'."
                )
            ender_emit = _find_child(emit_node, "enderEmit", namespace)
            if ender_emit is not None:
                uf_node = _find_child(ender_emit, "UF", namespace)
                uf_txt = (_elem_text(uf_node) or "").strip().upper() if uf_node is not None else ""
                expected_cuf = UF_TO_CUF.get(uf_txt)
                if expected_cuf is not None and chave[0:2] != expected_cuf:
                    errors.append(
                        f"Access key <cUF> ({chave[0:2]}) diverges from <emit>/<enderEmit>/<UF> "
                        f"'{uf_txt}' (expected {expected_cuf})."
                    )
            cmun_fg_node = (
                _find_child(ide_node, "cMunFG", namespace) if ide_node is not None else None
            )
            cmun_fg_val = (
                (_elem_text(cmun_fg_node) or "").strip() if cmun_fg_node is not None else ""
            )
            if re.fullmatch(r"\d{7}", cmun_fg_val) and cmun_fg_val[:2] != chave[0:2]:
                errors.append(
                    f"<ide>/<cMunFG> '{cmun_fg_val}' does not match access key <cUF> "
                    f"('{chave[0:2]}')."
                )

    ide_for_fin = _find_child(inf_nfe, "ide", namespace)
    fin_node = _find_child(ide_for_fin, "finNFe", namespace) if ide_for_fin is not None else None
    fin_nfe = (_elem_text(fin_node) or "").strip() if fin_node is not None else "1"
    if fin_nfe == "1":
        for idx, q_com, v_un_com, v_prod in item_amounts:
            expected_item_prod = (q_com * v_un_com).quantize(Decimal("0.01"))
            if abs(expected_item_prod - v_prod) > Decimal("0.01"):
                errors.append(
                    f"Item #{idx} <vProd> ({v_prod}) diverges from qCom*vUnCom "
                    f"({expected_item_prod})."
                )

    for party_tag in ("emit", "dest"):
        party = _find_child(inf_nfe, party_tag, namespace)
        if party is None:
            continue
        cnpj_node = _find_child(party, "CNPJ", namespace)
        cpf_node = _find_child(party, "CPF", namespace)
        if cnpj_node is not None:
            cnpj_val = (_elem_text(cnpj_node) or "").strip()
            if not re.fullmatch(r"[A-Z0-9]{12}[0-9]{2}", cnpj_val) or not is_valid_cnpj(cnpj_val):
                errors.append(f"Invalid CNPJ '{cnpj_val}' in <{party_tag}>.")
        elif cpf_node is not None:
            cpf_val = (_elem_text(cpf_node) or "").strip()
            if not is_valid_cpf(cpf_val):
                errors.append(f"Invalid CPF '{cpf_val}' in <{party_tag}>.")

    if "vProd" in icms_tot_values and abs(icms_tot_values["vProd"] - sum_v_prod) > Decimal("0.01"):
        errors.append(
            f"<ICMSTot>/<vProd> ({icms_tot_values['vProd']}) diverges from sum of item <vProd> "
            f"({sum_v_prod.quantize(Decimal('0.01'))})."
        )

    if "vProd" in icms_tot_values and "vNF" in icms_tot_values:
        expected_vnf = calculate_expected_vnf(
            v_prod=icms_tot_values["vProd"],
            v_desc=icms_tot_values.get("vDesc", Decimal("0.00")),
            v_icms_deson=icms_tot_values.get("vICMSDeson", Decimal("0.00")),
            v_st=icms_tot_values.get("vST", Decimal("0.00")),
            v_fcp_st=icms_tot_values.get("vFCPST", Decimal("0.00")),
            v_frete=icms_tot_values.get("vFrete", Decimal("0.00")),
            v_seg=icms_tot_values.get("vSeg", Decimal("0.00")),
            v_outro=icms_tot_values.get("vOutro", Decimal("0.00")),
            v_ii=icms_tot_values.get("vII", Decimal("0.00")),
            v_ipi=icms_tot_values.get("vIPI", Decimal("0.00")),
            v_ipi_devol=icms_tot_values.get("vIPIDevol", Decimal("0.00")),
        )
        if abs(icms_tot_values["vNF"] - expected_vnf) > Decimal("0.01"):
            errors.append(
                f"<ICMSTot>/<vNF> ({icms_tot_values['vNF']}) diverges from expected total "
                f"({expected_vnf})."
            )

    pag_node = _find_child(inf_nfe, "pag", namespace)
    if pag_node is not None and "vNF" in icms_tot_values:
        sum_v_pag = Decimal("0.00")
        has_det_pag = False
        for det_pag in _findall_children(pag_node, "detPag", namespace):
            has_det_pag = True
            vpag_node = _find_child(det_pag, "vPag", namespace)
            vpag_text = (_elem_text(vpag_node) or "").strip() if vpag_node is not None else ""
            if vpag_text:
                try:
                    sum_v_pag += _parse_finite_decimal(vpag_text)
                except InvalidOperation:
                    errors.append(f"Invalid numeric value '{vpag_text}' in <detPag>/<vPag>.")
        if has_det_pag and abs(sum_v_pag - icms_tot_values["vNF"]) > Decimal("0.01"):
            errors.append(
                f"Sum of <detPag>/<vPag> ({sum_v_pag.quantize(Decimal('0.01'))}) diverges from "
                f"<ICMSTot>/<vNF> ({icms_tot_values['vNF']})."
            )

    return errors
