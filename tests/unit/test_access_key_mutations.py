"""Negative mutation and positive consistency tests for 44-char NF-e access keys."""

from fiscalfixtures.fiscal_rules import compute_nfe_key_dv
from fiscalfixtures.fixtures import load_fixture
from fiscalfixtures.generators import NFeGenerator
from fiscalfixtures.models import NFeAddress, NFeParty
from fiscalfixtures.validators import validate_xml


def _replace_key(xml: str, new_key43: str) -> str:
    """Replace infNFe@Id and <cDV> with a mathematically valid key for mutation testing."""
    dv = compute_nfe_key_dv(new_key43)
    full_key = f"{new_key43}{dv}"
    old_id = "NFe35261111222333000181550010000000011000000014"
    return xml.replace(old_id, f"NFe{full_key}").replace("<cDV>4</cDV>", f"<cDV>{dv}</cDV>")


def test_consistent_numeric_alphanumeric_and_cpf_keys_pass() -> None:
    # 1. Numeric fixture
    assert validate_xml(load_fixture("nfe/basic")).is_valid is True

    # 2. Alphanumeric issuer CNPJ
    alnum_issuer = NFeParty(CNPJ="00.000.000/E08G-12", xNome="EMPRESA ALFANUMERICA TESTE")
    alnum_xml = NFeGenerator(seed=11).generate(issuer=alnum_issuer)
    assert validate_xml(alnum_xml).is_valid is True

    # 3. CPF issuer
    cpf_issuer = NFeParty(CNPJ=None, CPF="52998224725", xNome="PRODUTOR RURAL FICTICIO")
    cpf_xml = NFeGenerator(seed=12).generate(issuer=cpf_issuer)
    assert validate_xml(cpf_xml).is_valid is True

    # 4. Out-of-SP issuer (RJ -> cUF 33 automatically derived)
    rj_issuer = NFeParty(
        CNPJ="11222333000181",
        ender=NFeAddress(UF="RJ", xMun="RIO DE JANEIRO", cMun="3304557", CEP="20010000"),
    )
    rj_xml = NFeGenerator(seed=13).generate(issuer=rj_issuer)
    assert "<cUF>33</cUF>" in rj_xml
    assert validate_xml(rj_xml).is_valid is True


def test_access_key_mutations_with_valid_math_are_rejected() -> None:
    base_xml = load_fixture("nfe/basic")
    base_key43 = "3526111122233300018155001000000001100000001"

    # 1. Different CNPJ in key (even though mathematically valid)
    mut_cnpj = _replace_key(base_xml, "3526119988877700010055001000000001100000001")
    res1 = validate_xml(mut_cnpj)
    assert res1.is_valid is False and res1.validation_stage == "business_rules"

    # 2. Different AAMM (2610 vs dhEmi 2026-11)
    mut_aamm = _replace_key(base_xml, "3526101122233300018155001000000001100000001")
    res2 = validate_xml(mut_aamm)
    assert res2.is_valid is False and res2.validation_stage == "business_rules"

    # 3. Different cUF in key (33 vs SP/35)
    mut_cuf = _replace_key(base_xml, "3326111122233300018155001000000001100000001")
    res3 = validate_xml(mut_cuf)
    assert res3.is_valid is False and res3.validation_stage == "business_rules"

    # 4. cUF=33 in both key and <ide>, but <emit>/<enderEmit>/<UF> is SP
    mut_uf_emit = mut_cuf.replace("<cUF>35</cUF>", "<cUF>33</cUF>")
    res4 = validate_xml(mut_uf_emit)
    assert res4.is_valid is False and res4.validation_stage == "business_rules"

    # 5. Different mod in key (65 vs 55)
    mut_mod = _replace_key(base_xml, "3526111122233300018165001000000001100000001")
    res5 = validate_xml(mut_mod)
    assert res5.is_valid is False and res5.validation_stage == "business_rules"

    # 6. Different serie in key (002 vs 1)
    mut_serie = _replace_key(base_xml, "3526111122233300018155002000000001100000001")
    res6 = validate_xml(mut_serie)
    assert res6.is_valid is False and res6.validation_stage == "business_rules"

    # 7. Different nNF in key (2 vs 1)
    mut_nnf = _replace_key(base_xml, "3526111122233300018155001000000002100000001")
    res7 = validate_xml(mut_nnf)
    assert res7.is_valid is False and res7.validation_stage == "business_rules"

    # 8. Different tpEmis in key (9 vs 1)
    mut_tpemis = _replace_key(base_xml, "3526111122233300018155001000000001900000001")
    res8 = validate_xml(mut_tpemis)
    assert res8.is_valid is False and res8.validation_stage == "business_rules"

    # 9. Different cNF in key (00000002 vs 00000001)
    mut_cnf = _replace_key(base_xml, "3526111122233300018155001000000001100000002")
    res9 = validate_xml(mut_cnf)
    assert res9.is_valid is False and res9.validation_stage == "business_rules"

    # 10. Wrong cDV check digit
    res10 = validate_xml(base_xml.replace(f"NFe{base_key43}4", f"NFe{base_key43}5"))
    assert res10.is_valid is False and res10.validation_stage == "business_rules"

    # 11. Wrong key length & invalid characters
    res11 = validate_xml(base_xml.replace(f"NFe{base_key43}4", "NFe12345"))
    assert res11.is_valid is False and res11.validation_stage == "business_rules"

    res12 = validate_xml(base_xml.replace(f"NFe{base_key43}4", f"NFe{base_key43}!"))
    assert res12.is_valid is False and res12.validation_stage == "business_rules"


def test_nfe_proc_prot_nfe_chnfe_consistency() -> None:
    basic = load_fixture("nfe/basic")
    nfe_body = basic.split("-->", 1)[1].strip()
    chave = "35261111222333000181550010000000011000000014"

    matching_proc = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">'
        f"{nfe_body}"
        f'<protNFe versao="4.00"><infProt><chNFe>{chave}</chNFe></infProt></protNFe>'
        "</nfeProc>"
    )
    assert validate_xml(matching_proc).is_valid is True

    mismatched_proc = matching_proc.replace(
        f"<chNFe>{chave}</chNFe>",
        "<chNFe>35261111222333000181550010000000021000000020</chNFe>",
    )
    res = validate_xml(mismatched_proc)
    assert res.is_valid is False
    assert res.validation_stage == "business_rules"
    assert any("protNFe" in err for err in res.errors)


def test_missing_or_empty_access_key_fields_are_rejected() -> None:
    base_xml = load_fixture("nfe/basic")
    required_snippets = [
        ("<cUF>35</cUF>", "<cUF></cUF>", "cUF"),
        ("<dhEmi>2026-11-30T10:00:00-03:00</dhEmi>", "<dhEmi></dhEmi>", "dhEmi"),
        ("<CNPJ>11222333000181</CNPJ>", "<CNPJ></CNPJ>", "emit"),
        ("<mod>55</mod>", "<mod></mod>", "mod"),
        ("<serie>1</serie>", "<serie></serie>", "serie"),
        ("<nNF>1</nNF>", "<nNF></nNF>", "nNF"),
        ("<tpEmis>1</tpEmis>", "<tpEmis></tpEmis>", "tpEmis"),
        ("<cNF>00000001</cNF>", "<cNF></cNF>", "cNF"),
        ("<cDV>4</cDV>", "<cDV></cDV>", "cDV"),
    ]

    for original, empty_ver, field_name in required_snippets:
        # Missing tag
        res_missing = validate_xml(base_xml.replace(original, "", 1))
        assert res_missing.is_valid is False
        assert any(field_name in err for err in res_missing.errors), (
            f"Missing <{field_name}> not reported in {res_missing.errors}"
        )

        # Empty tag
        res_empty = validate_xml(base_xml.replace(original, empty_ver, 1))
        assert res_empty.is_valid is False
        assert any(field_name in err for err in res_empty.errors), (
            f"Empty <{field_name}> not reported in {res_empty.errors}"
        )


def test_rejects_simultaneous_cnpj_and_cpf_and_cmun_uf_mismatch() -> None:
    base_xml = load_fixture("nfe/basic")

    # Simultaneous <CNPJ> and <CPF> in <emit>
    both_emit = base_xml.replace(
        "<CNPJ>11222333000181</CNPJ>",
        "<CNPJ>11222333000181</CNPJ>\n      <CPF>52998224725</CPF>",
    )
    res_emit = validate_xml(both_emit)
    assert res_emit.is_valid is False
    assert res_emit.validation_stage == "structural"
    assert any("cannot contain both" in err for err in res_emit.errors)

    # Simultaneous <CNPJ> and <CPF> in <dest>
    both_dest = base_xml.replace(
        "<CNPJ>99888777000100</CNPJ>",
        "<CNPJ>99888777000100</CNPJ>\n      <CPF>52998224725</CPF>",
    )
    res_dest = validate_xml(both_dest)
    assert res_dest.is_valid is False
    assert res_dest.validation_stage == "structural"
    assert any("cannot contain both" in err for err in res_dest.errors)

    # <enderEmit>/<cMun> (RJ 3304557) mismatch with <UF> SP (35)
    bad_cmun = base_xml.replace(
        "<cMun>3550308</cMun>\n        <xMun>", "<cMun>3304557</cMun>\n        <xMun>"
    )
    res_cmun = validate_xml(bad_cmun)
    assert res_cmun.is_valid is False
    assert res_cmun.validation_stage == "structural"
    assert any("cMun" in err for err in res_cmun.errors)

    # <ide>/<cMunFG> (3304557) mismatch with access key <cUF> (35)
    bad_cmun_fg = base_xml.replace("<cMunFG>3550308</cMunFG>", "<cMunFG>3304557</cMunFG>")
    res_cmun_fg = validate_xml(bad_cmun_fg)
    assert res_cmun_fg.is_valid is False
    assert res_cmun_fg.validation_stage == "business_rules"
    assert any("cMunFG" in err for err in res_cmun_fg.errors)
