# Generators

`NFeGenerator` builds fictional NF-e 4.00 XML documents for automated testing.

## Deterministic Generation

Pass a `seed` to produce identical XML output across test runs:

```python
from fiscalfixtures.generators import NFeGenerator

gen = NFeGenerator(seed=42)
xml = gen.generate(scenario="basic", products=2)
```

## Supported Scenarios

- `basic`
- `multiple_products`
- `freight_and_discount`
- `additional_info`
- `simples_nacional`

## Customizing Parties and Products

```python
from decimal import Decimal
from fiscalfixtures.generators import NFeGenerator
from fiscalfixtures.models import NFeParty, NFeProduct

gen = NFeGenerator(seed=7)
xml = gen.generate(
    issuer=NFeParty(CNPJ="22333444000155", xNome="EMISSOR FICTICIO LTDA"),
    products=[
        NFeProduct(cProd="P1", xProd="ITEM TESTE", qCom=Decimal("2"), vUnCom=Decimal("50.00"))
    ],
    freight="15.00",
    discount="5.00",
    additional_info="OBSERVACAO DE TESTE",
)
```

## Limitations

- `NFeGenerator` produces **simplified test data** (`tpAmb=2`) for software testing.
- DIFAL (`ICMSUFDest`) requires an explicit destination UF internal rate (`difal_uf_dest_aliquota`) and optionally `difal_fcp_aliquota`. It does **not** assume a universal state rate, and applies official interstate ICMS rates (`4%`, `7%`, `12%` per Resoluções SF nº 22/1989 and nº 13/2012) only when `emit.UF != dest.UF`.
- IPI uses `CST 50` on `vBC` when `aliquota_ipi > 0`.
