"""Unit tests for the fixtures loader and path traversal protection."""

import pytest

from fiscalfixtures.exceptions import FixtureNotFoundError, InvalidFixtureIdError
from fiscalfixtures.fixtures import get_fixture_metadata, list_fixtures, load_fixture


def test_list_fixtures_returns_all() -> None:
    fixtures = list_fixtures()
    assert len(fixtures) >= 9
    ids = {item.id for item in fixtures}
    assert "nfe/basic" in ids
    assert "nfe/invalid-malformed" in ids


def test_list_fixtures_filters_by_type_and_scenario() -> None:
    nfe_only = list_fixtures(document_type="nfe")
    assert len(nfe_only) >= 9
    assert all(item.document_type == "NF-e" for item in nfe_only)

    basic_only = list_fixtures(scenario="basic")
    assert len(basic_only) == 1
    assert basic_only[0].id == "nfe/basic"


def test_load_fixture_basic() -> None:
    xml = load_fixture("nfe/basic")
    assert "TEST DATA ONLY" in xml
    assert '<NFe xmlns="http://www.portalfiscal.inf.br/nfe">' in xml
    assert "<tpAmb>2</tpAmb>" in xml


def test_get_fixture_metadata() -> None:
    meta = get_fixture_metadata("nfe/basic")
    assert meta.document_type == "NF-e"
    assert meta.layout_version == "4.00"
    assert meta.expected_valid is True


def test_load_nonexistent_fixture_raises() -> None:
    with pytest.raises(FixtureNotFoundError):
        load_fixture("nfe/does-not-exist")


@pytest.mark.parametrize(
    "bad_id",
    [
        "",
        "../etc/passwd",
        "nfe/../../secret",
        "nfe\\basic",
        "/etc/passwd",
        "nfe/basic\x00.xml",
        "NFE/BASIC",
        "nfe",
    ],
)
def test_path_traversal_and_invalid_ids_rejected(bad_id: str) -> None:
    with pytest.raises(InvalidFixtureIdError):
        load_fixture(bad_id)
