# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-28

### Added
- Added `NFCeGenerator` (Modelo 65) supporting `basic`, `identified_consumer`, `simples_nacional`, `multiple_products`, `discount`, and `pix_payment` scenarios, validated against official SEFAZ `nfe_v4.00.xsd`.
- Added native `pytest11` plugin (`fiscalfixtures_pytest`) exposing `nfe_generator`, `nfce_generator`, `nfe_basic_xml`, `nfe_simples_xml`, `nfe_alphanumeric_cnpj_xml`, `nfce_basic_xml`, and `validate_fiscal_xml`.
- Added `nfce` support to `fiscalfixtures generate nfce`, `fiscalfixtures schemas`, and `validate_xml` (`mod=65`, optional `<dest>`).

## [0.1.1] - 2026-12-05

### Added
- Added `docs/api-reference.md` with public API reference and Semantic Versioning 2.0.0 policy, registered in `mkdocs.yml`.
- Added unit and integration tests for `OSError` handling in `validate_xml_file` and `generate --output`, `SchemaValidator` (`max_imports`, symlinked `schemaLocation`, missing referenced XSD), and CLI stdout/empty-schemas paths.
- Added strict MkDocs build verification to `.github/workflows/lint.yml` and clean-environment wheel installation smoke test to `.github/workflows/tests.yml`.

### Changed
- Updated `README.md`, `README.pt-BR.md`, and `docs/installation.md` to reflect live PyPI availability (`pip install fiscalfixtures-br`).

### Fixed
- Handled `OSError` cleanly in `validate_xml_file` (returning `ValidationResult(is_valid=False)`) and in CLI `generate --output` (exiting with code `1` and a descriptive error message).

## [0.1.0] - 2026-11-30

### Added
- Initial `src/fiscalfixtures` package layout with Python 3.11+ support and `py.typed`.
- Curated fictional NF-e 4.00 XML fixtures (`nfe/basic`, `nfe/multiple-products`, `nfe/freight-and-discount`, `nfe/additional-info`, `nfe/simples-nacional`, and invalid edge-case fixtures).
- Secure fixture loader (`load_fixture`, `get_fixture_metadata`, `list_fixtures`) with path-traversal protection.
- Deterministic NF-e 4.00 XML generator (`NFeGenerator`) supporting multiple scenarios and custom issuer/recipient/products.
- Full numeric and alphanumeric CNPJ support (Receita Federal ASCII-48 mod-11, effective July 2026, e.g. `00.000.000/E08G-12`) across `fiscal_rules`, `NFeParty`, `NFeGenerator`, access key (`chNFe`) check digits, and `xml_validator`.
- Strict Pydantic `validate_assignment=True`, exclusive `CNPJ` or `CPF` enforcement in `NFeParty` and XML `<emit>`/`<dest>`, official 27 Brazilian UFs (+ `EX`), IBGE `UF`/`cUF`/`cMun` consistency checks, finite `Decimal` enforcement (`NaN`/`Infinity` rejected), and explicit `difal_uf_dest_aliquota` + `difal_fcp_aliquota` handling.
- Multi-stage secure XML validator (`validate_xml`, `SchemaValidator`) with XXE/DTD protection, symlink/cycle/depth/size limits, optional local versioned XSD validation (`SchemaValidator.from_version`), and SHA-256 schema integrity verification (`verify_schema_integrity`).
- Modular `DocumentType` enum and `DocumentGenerator` protocol for future document types (`NFC-e`, `CT-e`, `MDF-e`).
- Reusable testing scenarios catalog (`list_scenarios`, `get_scenario`, `get_scenario_payload`).
- Typer CLI (`fiscalfixtures`) with `list`, `info`, `generate`, `validate`, `scenarios`, and `version` commands.
- Unit and integration test suite with pytest and coverage reporting.
- GitHub Actions CI workflows (`tests.yml`, `lint.yml`, `release.yml`), issue/PR templates, and MkDocs documentation.
