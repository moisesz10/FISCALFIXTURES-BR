# Official XSD Schemas

FiscalFixtures BR **does not bundle official SEFAZ XSD schema files** in this repository by default.

## Why?

Official NF-e / NFC-e / CT-e XSD schemas are published by the Brazilian tax authorities (Portal da Nota Fiscal Eletrônica / ENCAT / SEFAZ). Before redistributing third-party schema packages, their exact version, source integrity, and redistribution/licensing terms must be verified.

## Official Sources

- **NF-e / NFC-e Schemas**: [Portal da NF-e — Esquemas XML](https://www.nfe.fazenda.gov.br/portal/listaConteudo.aspx?tipoConteudo=BMPFMBoln3w=)
- **CT-e Schemas**: [Portal do CT-e](https://www.cte.fazenda.gov.br/portal/)

## How to Use Local XSD Validation

Once you download and verify an official XSD package (for example `nfe_v4.00.xsd` and its included sub-schemas) into a local directory, you can pass the main `.xsd` file to `validate_xml` or the CLI:

```python
from fiscalfixtures.validators import validate_xml

result = validate_xml("sample.xml", xsd_path="schemas/nfe_v4.00.xsd")
print(result.is_valid, result.validation_stage, result.errors)
```

Or via CLI:

```bash
fiscalfixtures validate sample.xml --xsd schemas/nfe_v4.00.xsd
```

> **Security Note:** FiscalFixtures BR configures `lxml` with `no_network=True` and `resolve_entities=False`. All XSD imports/includes must exist locally on disk.
