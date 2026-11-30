# XML Validation

`fiscalfixtures.validators.validate_xml` validates XML strings or files across multiple stages:

1. **Well-formedness (`well_formedness`)**: Checks payload size, UTF-8/XML syntax, maximum nesting depth (`64`), rejects `<!DOCTYPE` / `<!ENTITY` (XXE protection), and parses XML with `lxml` (`resolve_entities=False`, `no_network=True`).
2. **Structural (`structural`)**: Verifies `<NFe>` / `<nfeProc>` root, Portal Fiscal namespace, `versao="4.00"`, `mod="55"`, required sections (`ide`, `emit`, `dest`, `det`, `total`, `transp`), `NCM`/`CFOP` formats, and numeric fields.
3. **Business Rules (`business_rules`)**: Verifies 44-char access key `cDV` (mod-11, supporting both numeric and July 2026 alphanumeric issuer CNPJs via `ord(ch) - 48`), constituent consistency (`cUF`, `mod`, `serie`, `nNF`, `cDV`), `CNPJ`/`CPF` check digits (Receita Federal mod-11 for numeric and alphanumeric `[A-Z0-9]{12}[0-9]{2}`), item `qCom * vUnCom` vs `vProd` (`finNFe=1`), `<ICMSTot>/<vProd>` vs sum of item `<vProd>`, `<ICMSTot>/<vNF>` totalization formula (MOC NF-e 4.00), and `<detPag>/<vPag>` sum.
4. **XSD (`xsd`, optional)**: Validates against a user-supplied local `.xsd` file via `SchemaValidator`, with optional SHA-256 integrity verification (`expected_xsd_sha256`) and versioned lookup (`SchemaValidator.from_version("nfe", "4.00")`). Note: older official SEFAZ XSDs prior to alphanumeric CNPJ schema updates may reject non-digit `<CNPJ>` values.

```python
from fiscalfixtures.validators import validate_xml

result = validate_xml("examples/nfe/basic.xml")
print(result.is_valid, result.validation_stage, result.errors)
```

> Structural validity does **not** imply SEFAZ authorization or legal fiscal compliance. Unsigned test XMLs generated without a digital certificate will also report a missing `<Signature>` element when validated against the full official `nfe_v4.00.xsd`.
