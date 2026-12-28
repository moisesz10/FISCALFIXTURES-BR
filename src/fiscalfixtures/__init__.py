"""FiscalFixtures BR — Brazilian Fiscal Documents Testing Toolkit."""

from fiscalfixtures.exceptions import (
    FiscalFixturesError,
    FixtureNotFoundError,
    GeneratorError,
    InvalidFixtureIdError,
    ValidationError,
)
from fiscalfixtures.fixtures.loader import (
    get_fixture_metadata,
    list_fixtures,
    load_fixture,
)
from fiscalfixtures.generators.nfce import NFCeGenerator
from fiscalfixtures.generators.nfe import NFeGenerator
from fiscalfixtures.validators.xml_validator import validate_xml

__version__ = "0.1.1"

__all__ = [
    "FiscalFixturesError",
    "FixtureNotFoundError",
    "GeneratorError",
    "InvalidFixtureIdError",
    "NFCeGenerator",
    "NFeGenerator",
    "ValidationError",
    "__version__",
    "get_fixture_metadata",
    "list_fixtures",
    "load_fixture",
    "validate_xml",
]
