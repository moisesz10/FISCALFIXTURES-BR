# XSD Validation

FiscalFixtures BR supports local validation against the **official SEFAZ NF-e 4.00 XSD schemas** without bundling third-party schema files in the repository.

## Official Source & Integrity

- **Portal:** [Portal da NF-e — Esquemas XML](https://www.nfe.fazenda.gov.br/portal/listaConteudo.aspx?AspxAutoDetectCookieSupport=1&tipoConteudo=BMPFMBoln3w%3D)
- **Tested Package:** `PL_010h_v1.03.zip` (published 2026-11-12)
  - `PL_010h_v1.03.zip` SHA-256: `bcbf6b277f79a6983d69016dfe0430f09b8a191997a4706a24938acddc18dc81`
  - `NFe/nfe_v4.00.xsd` SHA-256: `adce3646c13ceb54922ec3142fc1dc45bd4fb839ac35ad583e86c733c07d27df`

## Fetch Official Schemas Locally

```bash
uv run python scripts/fetch_sefaz_schemas.py
```

This downloads `PL_010h_v1.03.zip`, verifies its SHA-256 checksum, and extracts `NFe/*.xsd` into `schemas/nfe/v4.00/` (which is gitignored).

## Running Official XSD Integration Tests

```bash
uv run pytest tests/integration/test_official_sefaz_xsd.py
```

## Digital Signature (`<Signature>`) & Limitations

- FiscalFixtures BR generates **unsigned** fictional test XMLs (`tpAmb=2`) without digital certificates.
- When validated against the full official `nfe_v4.00.xsd`, unsigned test XMLs pass 100% of `<infNFe>` structural, ordering, type, and pattern checks, and report only the expected missing XMLDSig `<Signature>` element.
- **Structural or XSD validity never implies SEFAZ authorization or legal compliance.**
- Older official XSD packages prior to alphanumeric CNPJ updates may reject non-digit `<CNPJ>` values; `PL_010h_v1.03` accepts alphanumeric CNPJs.
