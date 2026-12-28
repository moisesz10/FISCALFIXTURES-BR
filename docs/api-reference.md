# API Reference & Versioning Policy

## Public Python API

### Fixtures (`fiscalfixtures.fixtures`)

- `list_fixtures(document_type: str | None = None, scenario: str | None = None) -> list[FixtureMetadata]`
- `get_fixture_metadata(fixture_id: str) -> FixtureMetadata`
- `load_fixture(fixture_id: str) -> str`

### Generators (`fiscalfixtures.generators`)

- `NFeGenerator(seed: int | None = None)`
  - `.generate(scenario="basic", products=1, issuer=None, recipient=None, freight="0.00", insurance="0.00", other_expenses="0.00", discount="0.00", additional_info=None, nat_op=None, serie=1, n_nf=None, tp_nf="1", id_dest="1", fin_nfe="1", ind_final="1", payments=None, difal_uf_dest_aliquota=None, difal_fcp_aliquota="0.00") -> str`
- `NFCeGenerator(seed: int | None = None)` (Modelo 65)
  - `.generate(scenario="basic", products=1, issuer=None, recipient=None, discount="0.00", additional_info=None, nat_op="VENDA A CONSUMIDOR FICTICIA", serie=1, n_nf=None, ind_pres="1", payments=None) -> str`

### Pytest Plugin (`pytest11` entry point)

Installing `fiscalfixtures-br` automatically registers the following fixtures in `pytest`:

- `nfe_generator`, `nfce_generator`
- `nfe_basic_xml`, `nfe_simples_xml`, `nfe_alphanumeric_cnpj_xml`, `nfce_basic_xml`
- `validate_fiscal_xml`

### Validators (`fiscalfixtures.validators`)

- `validate_xml(source: str | Path, *, max_bytes: int = 5_242_880, xsd_path: str | Path | None = None, expected_xsd_sha256: str | None = None) -> ValidationResult`
- `validate_xml_string(xml_content: str | bytes, ...) -> ValidationResult`
- `validate_xml_file(file_path: str | Path, ...) -> ValidationResult`
- `SchemaValidator(xsd_path: str | Path, *, expected_sha256: str | None = None, max_bytes: int = 5_242_880, max_imports: int = 64, max_depth: int = 16)`
  - `SchemaValidator.from_version(document_type: str, version: str = "4.00", *, schemas_dir: str | Path = "schemas", expected_sha256: str | None = None) -> SchemaValidator`
  - `.validate(xml_root: etree._Element) -> list[str]`
- `compute_file_sha256(file_path: str | Path) -> str`
- `verify_schema_integrity(xsd_path: str | Path, expected_sha256: str) -> None`
- `resolve_local_schema_path(document_type: str, version: str = "4.00", *, schemas_dir: str | Path = "schemas") -> Path`

### Fiscal Rules (`fiscalfixtures.fiscal_rules`)

- `normalize_cnpj(cnpj: str) -> str`
- `is_valid_cnpj(cnpj: str) -> bool` (numeric & July 2026 alphanumeric ASCII-48 mod-11)
- `is_valid_cpf(cpf: str) -> bool`
- `compute_nfe_key_dv(key43: str) -> str`
- `is_valid_nfe_access_key(chave: str) -> bool`
- `resolve_interstate_icms_rate(orig_uf: str, dest_uf: str, orig_mercadoria: str = "0") -> Decimal`
- `calculate_expected_vnf(...) -> Decimal`

### Validation Stages (`ValidationResult.validation_stage`)

1. `well_formedness`: file readability, size limit, UTF-8/XML syntax, nesting depth (`64`), `<!DOCTYPE`/`<!ENTITY` rejection.
2. `structural`: `<NFe>`/`<nfeProc>` root, Portal Fiscal namespace, `versao="4.00"`, `mod="55"` (NF-e) or `"65"` (NFC-e), required `<ide>`/`<emit>`/`<det>`/`<total>`/`<transp>` fields (`<dest>` required for NF-e, optional for NFC-e), IBGE UF/`cMun`, finite non-negative decimals.
3. `business_rules`: 44-char `chNFe` mod-11 & constituent match, `protNFe/chNFe`, `CNPJ`/`CPF` check digits, item `qCom * vUnCom == vProd`, `ICMSTot` & `detPag` consistency.
4. `xsd`: local `SchemaValidator` check (when `xsd_path` is provided).
5. `completed`: all executed stages passed.

## Versioning Policy

FiscalFixtures BR follows [Semantic Versioning 2.0.0](https://semver.org/):
- `0.x.y` (current `0.1.0`): public alpha/beta releases where NF-e 4.00 core is stable and additional document types (NFC-e, CT-e, MDF-e) are planned.
- `1.0.0+`: backwards-compatible public API stability guarantee.
