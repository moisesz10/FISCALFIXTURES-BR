# Getting Started

Welcome to **FiscalFixtures BR**, a Python toolkit for testing Brazilian electronic fiscal documents using fictional XML fixtures, deterministic generation, and secure multi-stage validation.

## Quick Example

```python
from fiscalfixtures.fixtures import load_fixture
from fiscalfixtures.generators import NFeGenerator
from fiscalfixtures.validators import validate_xml

# 1. Load a curated fixture
fixture_xml = load_fixture("nfe/basic")
assert validate_xml(fixture_xml).is_valid

# 2. Generate a deterministic fictional NF-e
generated_xml = NFeGenerator(seed=42).generate(scenario="multiple_products", products=2)
assert validate_xml(generated_xml).is_valid
```

> All fixtures and generated documents are **TEST DATA ONLY** (`tpAmb=2`).
