"""Custom exceptions for FiscalFixtures BR."""


class FiscalFixturesError(Exception):
    """Base exception for all FiscalFixtures BR errors."""


class InvalidFixtureIdError(FiscalFixturesError):
    """Raised when a fixture identifier is malformed or attempts path traversal."""


class FixtureNotFoundError(FiscalFixturesError):
    """Raised when a requested fixture cannot be found."""


class GeneratorError(FiscalFixturesError):
    """Raised when XML document generation fails due to invalid parameters."""


class ValidationError(FiscalFixturesError):
    """Raised when validation configuration or input source is invalid."""
