"""Pytest plugin providing ready-to-use Brazilian fiscal XML fixtures."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from fiscalfixtures.generators.nfce import NFCeGenerator
    from fiscalfixtures.generators.nfe import NFeGenerator
    from fiscalfixtures.models.nfe import ValidationResult


@pytest.fixture
def nfe_generator() -> NFeGenerator:
    """Return a deterministic NF-e 4.00 generator (seed=42)."""
    from fiscalfixtures.generators.nfe import NFeGenerator

    return NFeGenerator(seed=42)


@pytest.fixture
def nfce_generator() -> NFCeGenerator:
    """Return a deterministic NFC-e 4.00 (Modelo 65) generator (seed=42)."""
    from fiscalfixtures.generators.nfce import NFCeGenerator

    return NFCeGenerator(seed=42)


@pytest.fixture
def nfe_basic_xml(nfe_generator: NFeGenerator) -> str:
    """Return a valid fictional NF-e 4.00 XML document (basic scenario)."""
    return nfe_generator.generate(scenario="basic")


@pytest.fixture
def nfe_simples_xml(nfe_generator: NFeGenerator) -> str:
    """Return a valid fictional NF-e 4.00 XML document (Simples Nacional)."""
    return nfe_generator.generate(scenario="simples_nacional")


@pytest.fixture
def nfe_alphanumeric_cnpj_xml() -> str:
    """Return a valid fictional NF-e 4.00 XML with an alphanumeric CNPJ (July 2026)."""
    from fiscalfixtures.generators.nfe import NFeGenerator
    from fiscalfixtures.models.nfe import NFeParty

    issuer = NFeParty(CNPJ="00000000E08G12")
    return NFeGenerator(seed=42).generate(issuer=issuer)


@pytest.fixture
def nfce_basic_xml(nfce_generator: NFCeGenerator) -> str:
    """Return a valid fictional NFC-e 4.00 (Modelo 65) XML document."""
    return nfce_generator.generate(scenario="basic")


@pytest.fixture
def validate_fiscal_xml() -> Callable[..., ValidationResult]:
    """Return the secure ``validate_xml`` helper for asserting fiscal XMLs in tests."""
    from fiscalfixtures.validators.xml_validator import validate_xml

    return validate_xml
