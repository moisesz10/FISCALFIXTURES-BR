# Testing Scenarios

The `fiscalfixtures.scenarios` module provides standardized, documented test scenarios:

- `valid_xml`
- `malformed_xml`
- `missing_required_field`
- `invalid_numeric_value`
- `missing_namespace`
- `invalid_document_structure`
- `xxe_payload`

```python
from fiscalfixtures.scenarios import get_scenario, get_scenario_payload

scenario = get_scenario("xxe_payload")
print(scenario.why_it_matters)
payload = get_scenario_payload("xxe_payload")
```
