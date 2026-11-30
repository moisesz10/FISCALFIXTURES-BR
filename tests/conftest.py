"""Shared pytest fixtures for FiscalFixtures BR."""

from pathlib import Path

import pytest


@pytest.fixture
def minimal_nfe_xsd(tmp_path: Path) -> Path:
    """Create a minimal local XSD file for testing SchemaValidator offline."""
    xsd_content = """<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="http://www.portalfiscal.inf.br/nfe"
           xmlns="http://www.portalfiscal.inf.br/nfe"
           elementFormDefault="qualified">
  <xs:element name="NFe">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="infNFe" type="xs:anyType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
"""
    xsd_file = tmp_path / "minimal_nfe.xsd"
    xsd_file.write_text(xsd_content, encoding="utf-8")
    return xsd_file
