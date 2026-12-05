"""Unit tests for packaging metadata, version, and modular document protocols."""

from importlib import metadata, resources

from fiscalfixtures import __version__
from fiscalfixtures.generators import NFeGenerator
from fiscalfixtures.models.documents import DocumentGenerator, DocumentType


def test_package_metadata_and_version() -> None:
    dist_version = metadata.version("fiscalfixtures-br")
    assert dist_version == __version__
    assert __version__ == "0.1.1"


def test_py_typed_marker_is_packaged() -> None:
    pkg_root = resources.files("fiscalfixtures")
    assert (pkg_root / "py.typed").is_file()


def test_document_type_enum_and_protocol() -> None:
    assert DocumentType.NFE.value == "nfe"
    assert DocumentType.NFCE.value == "nfce"
    assert DocumentType.CTE.value == "cte"
    assert DocumentType.MDFE.value == "mdfe"
    assert isinstance(NFeGenerator(), DocumentGenerator)
