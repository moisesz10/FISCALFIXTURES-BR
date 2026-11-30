"""Secure loader for curated fictional fiscal XML fixtures."""

from __future__ import annotations

import json
import re
from importlib import resources
from pathlib import Path

from fiscalfixtures.exceptions import FixtureNotFoundError, InvalidFixtureIdError
from fiscalfixtures.models.nfe import FixtureMetadata

# Strict allowlist to prevent path traversal (e.g. "../", absolute paths, null bytes).
_FIXTURE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*/[a-z0-9][a-z0-9_-]*$")


def _validate_fixture_id(fixture_id: str) -> str:
    """Validate fixture_id format and reject path traversal attempts."""
    if not isinstance(fixture_id, str) or not fixture_id:
        raise InvalidFixtureIdError("Fixture ID must be a non-empty string.")
    if "\x00" in fixture_id or "\\" in fixture_id or ".." in fixture_id:
        raise InvalidFixtureIdError(
            f"Invalid fixture ID '{fixture_id}': path traversal characters are not allowed."
        )
    if not _FIXTURE_ID_PATTERN.match(fixture_id):
        raise InvalidFixtureIdError(
            f"Invalid fixture ID '{fixture_id}'. Expected format '<doc_type>/<name>' "
            "(lowercase alphanumeric, hyphens, and underscores only)."
        )
    return fixture_id


def _get_data_root() -> Path:
    """Return the resolved path to the packaged fixtures data directory."""
    traversable = resources.files("fiscalfixtures.data.fixtures")
    return Path(str(traversable)).resolve()


def _load_manifest() -> dict[str, FixtureMetadata]:
    """Load and parse the fixtures manifest JSON."""
    data_root = _get_data_root()
    manifest_path = (data_root / "manifest.json").resolve()
    if not manifest_path.is_file():
        raise FixtureNotFoundError("Fixtures manifest.json not found in package data.")
    raw_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries: dict[str, FixtureMetadata] = {}
    for item in raw_data.get("fixtures", []):
        meta = FixtureMetadata.model_validate(item)
        entries[meta.id] = meta
    return entries


def list_fixtures(
    document_type: str | None = None,
    scenario: str | None = None,
) -> list[FixtureMetadata]:
    """List available fixtures, optionally filtered by document type or scenario."""
    manifest = _load_manifest()
    results = list(manifest.values())

    if document_type is not None:
        normalized_type = document_type.strip().lower()
        results = [
            item
            for item in results
            if item.document_type.lower() == normalized_type
            or item.id.split("/", 1)[0].lower() == normalized_type
        ]

    if scenario is not None:
        normalized_scenario = scenario.strip().lower()
        results = [item for item in results if item.scenario.lower() == normalized_scenario]

    return sorted(results, key=lambda item: item.id)


def get_fixture_metadata(fixture_id: str) -> FixtureMetadata:
    """Return metadata for a specific fixture ID."""
    validated_id = _validate_fixture_id(fixture_id)
    manifest = _load_manifest()
    if validated_id not in manifest:
        raise FixtureNotFoundError(f"Fixture '{validated_id}' not found.")
    return manifest[validated_id]


def load_fixture(fixture_id: str) -> str:
    """Load and return the XML content of a fixture by its ID (e.g. 'nfe/basic')."""
    meta = get_fixture_metadata(fixture_id)
    data_root = _get_data_root()
    target_path = (data_root / meta.filename).resolve()

    # Defense in depth: ensure resolved file path remains strictly inside data_root.
    if data_root not in target_path.parents:
        raise InvalidFixtureIdError(
            f"Resolved path for fixture '{fixture_id}' escapes the fixtures directory."
        )
    if not target_path.is_file():
        raise FixtureNotFoundError(
            f"XML file '{meta.filename}' for fixture '{fixture_id}' is missing."
        )

    return target_path.read_text(encoding="utf-8")
