# NF-e Fixtures (Layout 4.00)

FiscalFixtures BR includes curated fictional NF-e (Nota Fiscal Eletrônica, modelo 55) fixtures covering both valid and intentionally invalid scenarios.

## Available NF-e Fixtures

- `nfe/basic` — Minimal valid NF-e 4.00 with 1 product (`ICMS00`, `PISAliq`, `COFINSAliq`).
- `nfe/multiple-products` — NF-e with 3 distinct items and aggregated `ICMSTot`.
- `nfe/freight-and-discount` — NF-e demonstrating `vFrete` and `vDesc` impact on `vNF`.
- `nfe/additional-info` — NF-e with `<infAdic>` (`infAdFisco` and `infCpl`).
- `nfe/simples-nacional` — Simples Nacional (`CRT=1`, `ICMSSN102` / `CSOSN 102`).
- `nfe/invalid-malformed` — Unclosed XML tag.
- `nfe/invalid-missing-fields` — Missing mandatory `<emit>` block.
- `nfe/invalid-values` — Non-numeric literal in `<vProd>`.
- `nfe/invalid-missing-namespace` — Missing `xmlns="http://www.portalfiscal.inf.br/nfe"`.

## Loading Fixtures in Python

```python
from fiscalfixtures.fixtures import list_fixtures, load_fixture

for meta in list_fixtures(document_type="nfe"):
    print(meta.id, meta.expected_valid)

xml = load_fixture("nfe/basic")
```
