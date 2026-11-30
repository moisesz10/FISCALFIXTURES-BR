"""Catalog of reusable testing scenarios for Brazilian fiscal XMLs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from fiscalfixtures.exceptions import FiscalFixturesError
from fiscalfixtures.fixtures.loader import load_fixture


class ScenarioNotFoundError(FiscalFixturesError):
    """Raised when a requested testing scenario does not exist."""


class TestScenario(BaseModel):
    """Definition of a reusable XML testing scenario."""

    id: str = Field(..., description="Unique scenario identifier.")
    name: str = Field(..., description="Short human-readable scenario title.")
    description: str = Field(..., description="What is being tested.")
    why_it_matters: str = Field(..., description="Why this scenario matters in production systems.")
    expected_is_valid: bool = Field(..., description="Expected ValidationResult.is_valid outcome.")
    expected_stage: str = Field(..., description="Expected ValidationResult.validation_stage.")
    usage_example: str = Field(..., description="Python snippet showing how to use the scenario.")
    fixture_id: str | None = Field(
        default=None, description="Backed fixture ID in the fixtures library, if applicable."
    )
    inline_xml: str | None = Field(
        default=None, description="Inline XML payload when no fixture file is used."
    )


_SCENARIOS: dict[str, TestScenario] = {
    "valid_xml": TestScenario(
        id="valid_xml",
        name="Valid NF-e 4.00 XML",
        description="A well-formed, structurally valid NF-e 4.00 XML document with fictional data.",
        why_it_matters=(
            "Establishes the baseline happy path for XML parsers, ERP importers, "
            "and integration pipelines."
        ),
        expected_is_valid=True,
        expected_stage="completed",
        usage_example=(
            "from fiscalfixtures.scenarios import get_scenario_payload\n"
            "from fiscalfixtures.validators import validate_xml\n\n"
            'xml = get_scenario_payload("valid_xml")\n'
            "assert validate_xml(xml).is_valid is True"
        ),
        fixture_id="nfe/basic",
    ),
    "malformed_xml": TestScenario(
        id="malformed_xml",
        name="Malformed XML Syntax",
        description="An XML document with unclosed tags and broken syntax.",
        why_it_matters=(
            "Ensures applications catch XMLSyntaxError gracefully instead of crashing "
            "on corrupted uploads or truncated network payloads."
        ),
        expected_is_valid=False,
        expected_stage="well_formedness",
        usage_example=(
            "from fiscalfixtures.scenarios import get_scenario_payload\n"
            "from fiscalfixtures.validators import validate_xml\n\n"
            'result = validate_xml(get_scenario_payload("malformed_xml"))\n'
            'assert result.validation_stage == "well_formedness"'
        ),
        fixture_id="nfe/invalid-malformed",
    ),
    "missing_required_field": TestScenario(
        id="missing_required_field",
        name="Missing Required NF-e Section",
        description="Well-formed NF-e XML missing the mandatory <emit> (issuer) block.",
        why_it_matters=(
            "Verifies that structural validators detect missing fiscal blocks rather than "
            "failing later with KeyError or AttributeError."
        ),
        expected_is_valid=False,
        expected_stage="structural",
        usage_example=(
            "from fiscalfixtures.scenarios import get_scenario_payload\n"
            "from fiscalfixtures.validators import validate_xml\n\n"
            'result = validate_xml(get_scenario_payload("missing_required_field"))\n'
            "assert not result.is_valid"
        ),
        fixture_id="nfe/invalid-missing-fields",
    ),
    "invalid_numeric_value": TestScenario(
        id="invalid_numeric_value",
        name="Invalid Numeric Value",
        description="NF-e XML containing non-numeric text ('ABC') in <vProd>.",
        why_it_matters=(
            "Prevents Decimal/float conversion crashes during tax and total calculations."
        ),
        expected_is_valid=False,
        expected_stage="structural",
        usage_example=(
            "from fiscalfixtures.scenarios import get_scenario_payload\n"
            "from fiscalfixtures.validators import validate_xml\n\n"
            'result = validate_xml(get_scenario_payload("invalid_numeric_value"))\n'
            "assert not result.is_valid"
        ),
        fixture_id="nfe/invalid-values",
    ),
    "missing_namespace": TestScenario(
        id="missing_namespace",
        name="Missing Portal Fiscal Namespace",
        description="NF-e XML missing xmlns='http://www.portalfiscal.inf.br/nfe'.",
        why_it_matters=(
            "Catches integrations that strip or omit XML namespaces, which causes XSD and "
            "XPath lookups to fail silently."
        ),
        expected_is_valid=False,
        expected_stage="structural",
        usage_example=(
            "from fiscalfixtures.scenarios import get_scenario_payload\n"
            "from fiscalfixtures.validators import validate_xml\n\n"
            'result = validate_xml(get_scenario_payload("missing_namespace"))\n'
            "assert not result.is_valid"
        ),
        fixture_id="nfe/invalid-missing-namespace",
    ),
    "invalid_document_structure": TestScenario(
        id="invalid_document_structure",
        name="Unsupported Root Element",
        description="Well-formed XML with an unexpected root element (<InvalidDoc>).",
        why_it_matters=(
            "Ensures document routers reject non-NF-e XML files before attempting fiscal parsing."
        ),
        expected_is_valid=False,
        expected_stage="structural",
        usage_example=(
            "from fiscalfixtures.scenarios import get_scenario_payload\n"
            "from fiscalfixtures.validators import validate_xml\n\n"
            'result = validate_xml(get_scenario_payload("invalid_document_structure"))\n'
            "assert not result.is_valid"
        ),
        inline_xml='<?xml version="1.0" encoding="UTF-8"?><InvalidDoc><test>1</test></InvalidDoc>',
    ),
    "xxe_payload": TestScenario(
        id="xxe_payload",
        name="XXE / DTD Injection Payload",
        description=(
            "XML containing a <!DOCTYPE> / <!ENTITY> declaration attempting local file read."
        ),
        why_it_matters=(
            "Verifies that the XML parser blocks XML External Entity (XXE) and DTD expansion "
            "attacks on untrusted XML uploads."
        ),
        expected_is_valid=False,
        expected_stage="well_formedness",
        usage_example=(
            "from fiscalfixtures.scenarios import get_scenario_payload\n"
            "from fiscalfixtures.validators import validate_xml\n\n"
            'result = validate_xml(get_scenario_payload("xxe_payload"))\n'
            "assert not result.is_valid"
        ),
        inline_xml=(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE NFe [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>\n'
            '<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe>&xxe;</infNFe></NFe>'
        ),
    ),
}


def list_scenarios() -> list[TestScenario]:
    """Return all available testing scenarios."""
    return list(_SCENARIOS.values())


def get_scenario(scenario_id: str) -> TestScenario:
    """Return a testing scenario by ID."""
    if scenario_id not in _SCENARIOS:
        available = ", ".join(sorted(_SCENARIOS))
        raise ScenarioNotFoundError(
            f"Scenario '{scenario_id}' not found. Available scenarios: {available}."
        )
    return _SCENARIOS[scenario_id]


def get_scenario_payload(scenario_id: str) -> str:
    """Return the XML payload associated with a testing scenario."""
    scenario = get_scenario(scenario_id)
    if scenario.fixture_id is not None:
        return load_fixture(scenario.fixture_id)
    if scenario.inline_xml is not None:
        return scenario.inline_xml
    raise ScenarioNotFoundError(f"Scenario '{scenario_id}' has no XML payload.")
