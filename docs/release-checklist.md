# Release v0.1.0 Checklist

- [x] **Access Key (`chNFe`) Validation:** All 9 constituent fields (`cUF`, `AAMM`, `emit` CNPJ/CPF, `mod`, `serie`, `nNF`, `tpEmis`, `cNF`, `cDV`), IBGE `UF`/`cMun`, and `protNFe/chNFe` validated and mutation-tested.
- [x] **Numeric & Alphanumeric CNPJ:** Official Receita Federal ASCII-48 mod-11 algorithm validated with `00.000.000/E08G-12` and numeric compatibility preserved.
- [x] **Official SEFAZ XSD Conformance:** Tested against `PL_010h_v1.03/NFe/nfe_v4.00.xsd` with zero `<infNFe>` errors across all valid fixtures and generated scenarios.
- [x] **Security:** XXE, DTD, symlinks, cyclic/external XSD imports, `NaN`/`Infinity`, negative totals, oversized files, and path traversal tested.
- [x] **Code Quality & Coverage:** `ruff check .`, `ruff format --check .`, `mypy src`, and `pytest --cov` (>= 90%) passing.
- [x] **Clean Wheel Distribution:** Wheel & sdist built, `twine check` passed, and wheel tested in clean Python 3.11, 3.12, and 3.13 virtual environments.
- [ ] **Merge & CI:** Merge `audit/final-release` into `main` after all GitHub Actions checks pass.
- [ ] **PyPI Trusted Publishing:** Configure `moisesz10/FISCALFIXTURES-BR` (`release.yml`) on PyPI.
- [ ] **Tag & Release:** Create `v0.1.0` tag and GitHub Release after explicit maintainer approval.
