"""End-to-end integration tests across fixtures, generator, and validator."""

from pathlib import Path

from fiscalfixtures.fixtures import list_fixtures, load_fixture
from fiscalfixtures.generators import NFeGenerator
from fiscalfixtures.validators import validate_xml


def test_all_packaged_fixtures_validate_as_expected() -> None:
    for meta in list_fixtures():
        xml = load_fixture(meta.id)
        result = validate_xml(xml)
        assert result.is_valid is meta.expected_valid, (
            f"Fixture '{meta.id}' expected_valid={meta.expected_valid}, "
            f"got {result.is_valid}: {result.errors}"
        )


def test_generated_file_roundtrip(tmp_path: Path) -> None:
    xml = NFeGenerator(seed=99).generate(scenario="multiple_products", products=3)
    target = tmp_path / "roundtrip.xml"
    target.write_text(xml, encoding="utf-8")

    result = validate_xml(target)
    assert result.is_valid is True
    assert result.document_type == "NF-e"
