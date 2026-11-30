"""Unit tests for the testing scenarios catalog."""

import pytest

from fiscalfixtures.scenarios import (
    get_scenario,
    get_scenario_payload,
    list_scenarios,
)
from fiscalfixtures.scenarios.catalog import ScenarioNotFoundError
from fiscalfixtures.validators import validate_xml


def test_all_scenarios_match_expected_validation_outcome() -> None:
    scenarios = list_scenarios()
    assert len(scenarios) >= 7

    for scenario in scenarios:
        payload = get_scenario_payload(scenario.id)
        result = validate_xml(payload)
        assert result.is_valid is scenario.expected_is_valid, (
            f"Scenario '{scenario.id}' expected is_valid={scenario.expected_is_valid}, "
            f"got {result.is_valid} (errors={result.errors})"
        )
        assert result.validation_stage == scenario.expected_stage


def test_get_unknown_scenario_raises() -> None:
    with pytest.raises(ScenarioNotFoundError):
        get_scenario("does_not_exist")
