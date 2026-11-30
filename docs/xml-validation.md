# XML Validation

`fiscalfixtures.validators.validate_xml` validates XML strings or files across multiple stages:

1. **Well-formedness (`well_formedness`)**: Checks payload size, rejects `<!DOCTYPE` / `<!ENTITY` (XXE protection), and parses XML with `lxml` (`resolve_entities=False`, `no_network=True`).
2. **Structural (`structural`)**: Verifies `<NFe>` / `<nfeProc>` root, Portal Fiscal namespace, `versao` attribute, required sections (`ide`, `emit`, `dest`, `det`, `total`, `transp`), and numeric fields.
3. **XSD (`xsd`, optional)**: Validates against a user-supplied local `.xsd` file via `SchemaValidator`, with optional SHA-256 integrity verification (`expected_xsd_sha256`) and versioned lookup (`SchemaValidator.from_version("nfe", "4.00")`).

```python
from fiscalfixtures.validators import validate_xml

result = validate_xml("examples/nfe/basic.xml")
print(result.is_valid, result.validation_stage, result.errors)
```

> Structural validity does **not** imply SEFAZ authorization or legal fiscal compliance.
