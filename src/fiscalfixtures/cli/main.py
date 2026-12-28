"""Command-line interface for FiscalFixtures BR."""

from __future__ import annotations

from pathlib import Path

import typer

from fiscalfixtures import __version__
from fiscalfixtures.exceptions import FiscalFixturesError
from fiscalfixtures.fixtures.loader import get_fixture_metadata, list_fixtures
from fiscalfixtures.generators.nfce import NFCeGenerator
from fiscalfixtures.generators.nfe import NFeGenerator
from fiscalfixtures.scenarios.catalog import list_scenarios
from fiscalfixtures.validators.schema_validator import resolve_local_schema_path
from fiscalfixtures.validators.xml_validator import validate_xml_file

app = typer.Typer(
    name="fiscalfixtures",
    help="FiscalFixtures BR — Brazilian Fiscal Documents Testing Toolkit.",
    no_args_is_help=True,
)


@app.command("list")
def list_cmd(
    doc_type: str | None = typer.Option(
        None, "--type", "-t", help="Filter by document type (e.g. nfe)."
    ),
    scenario: str | None = typer.Option(None, "--scenario", "-s", help="Filter by scenario name."),
) -> None:
    """List available curated XML fixtures."""
    fixtures = list_fixtures(document_type=doc_type, scenario=scenario)
    if not fixtures:
        typer.echo("No fixtures found matching the given filters.")
        raise typer.Exit(code=0)

    for item in fixtures:
        status = "VALID" if item.expected_valid else "INVALID"
        typer.echo(
            f"{item.id:<30} | {item.document_type:<5} | {item.layout_version:<5} | "
            f"{status:<7} | {item.description}"
        )


@app.command("info")
def info_cmd(
    fixture_id: str = typer.Argument(..., help="Fixture ID (e.g. nfe/basic)."),
) -> None:
    """Show detailed metadata for a specific fixture."""
    try:
        meta = get_fixture_metadata(fixture_id)
    except FiscalFixturesError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"ID:             {meta.id}")
    typer.echo(f"Document Type:  {meta.document_type}")
    typer.echo(f"Layout Version: {meta.layout_version}")
    typer.echo(f"Scenario:       {meta.scenario}")
    typer.echo(f"Expected Valid: {meta.expected_valid}")
    typer.echo(f"Created At:     {meta.created_at.isoformat()}")
    typer.echo(f"Description:    {meta.description}")
    typer.echo(f"Documentation:  {meta.documentation}")
    if meta.technical_source:
        typer.echo(f"Source:         {meta.technical_source}")


@app.command("generate")
def generate_cmd(
    doc_type: str = typer.Argument(..., help="Document type to generate (nfe or nfce)."),
    scenario: str = typer.Option("basic", "--scenario", "-s", help="Generation scenario."),
    products: int = typer.Option(1, "--products", "-p", min=1, help="Number of product items."),
    seed: int | None = typer.Option(None, "--seed", help="Random seed for deterministic output."),
    freight: str = typer.Option("0.00", "--freight", help="Total freight value."),
    discount: str = typer.Option("0.00", "--discount", help="Total discount value."),
    additional_info: str | None = typer.Option(
        None, "--additional-info", help="Additional info text (<infCpl>)."
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Output XML file path (prints to stdout if omitted)."
    ),
) -> None:
    """Generate a fictional Brazilian fiscal XML document for testing."""
    normalized_type = doc_type.lower()
    if normalized_type not in {"nfe", "nfce"}:
        typer.secho(
            f"Error: Unsupported document type '{doc_type}'. Currently supported: nfe, nfce.",
            fg=typer.colors.RED,
            err=True,
        )
        raise typer.Exit(code=1)

    try:
        if normalized_type == "nfe":
            xml_content = NFeGenerator(seed=seed).generate(
                scenario=scenario,
                products=products,
                freight=freight,
                discount=discount,
                additional_info=additional_info,
            )
        else:
            xml_content = NFCeGenerator(seed=seed).generate(
                scenario=scenario,
                products=products,
                discount=discount,
                additional_info=additional_info,
            )
    except FiscalFixturesError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc

    if output is not None:
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(xml_content, encoding="utf-8")
        except OSError as exc:
            typer.secho(
                f"Error writing output file '{output}': {exc}", fg=typer.colors.RED, err=True
            )
            raise typer.Exit(code=1) from exc
        typer.secho(f"Generated fictional NF-e XML at: {output}", fg=typer.colors.GREEN)
    else:
        typer.echo(xml_content, nl=False)


@app.command("validate")
def validate_cmd(
    file_path: Path = typer.Argument(..., help="Path to the XML file to validate."),
    xsd: Path | None = typer.Option(
        None, "--xsd", help="Optional path to a local XSD schema file."
    ),
    schema_version: str | None = typer.Option(
        None,
        "--schema-version",
        help="Resolve a versioned local XSD schema (e.g. 4.00) from --schemas-dir.",
    ),
    schemas_dir: Path = typer.Option(
        Path("schemas"),
        "--schemas-dir",
        help="Directory containing local versioned XSD schemas.",
    ),
    xsd_sha256: str | None = typer.Option(
        None,
        "--xsd-sha256",
        help="Optional expected SHA-256 hex digest to verify XSD integrity.",
    ),
) -> None:
    """Validate an XML file (well-formedness, structure, business rules, and optional XSD)."""
    resolved_xsd = xsd
    if resolved_xsd is None and schema_version is not None:
        try:
            resolved_xsd = resolve_local_schema_path("nfe", schema_version, schemas_dir=schemas_dir)
        except FiscalFixturesError as exc:
            typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
            raise typer.Exit(code=1) from exc

    try:
        result = validate_xml_file(
            file_path,
            xsd_path=resolved_xsd,
            expected_xsd_sha256=xsd_sha256,
        )
    except FiscalFixturesError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from exc

    status_color = typer.colors.GREEN if result.is_valid else typer.colors.RED
    status_label = "VALID" if result.is_valid else "INVALID"
    typer.secho(f"Result: {status_label} (stage: {result.validation_stage})", fg=status_color)

    if result.document_type:
        typer.echo(f"Document Type: {result.document_type}")
    if result.schema_version:
        typer.echo(f"Schema Version: {result.schema_version}")

    for warning in result.warnings:
        typer.secho(f"Warning: {warning}", fg=typer.colors.YELLOW)

    for error in result.errors:
        typer.secho(f"Error: {error}", fg=typer.colors.RED, err=True)

    if not result.is_valid:
        raise typer.Exit(code=1)


@app.command("scenarios")
def scenarios_cmd() -> None:
    """List reusable testing scenarios."""
    for item in list_scenarios():
        outcome = "VALID" if item.expected_is_valid else "INVALID"
        typer.echo(
            f"{item.id:<26} | {outcome:<7} | stage={item.expected_stage:<15} | {item.description}"
        )


@app.command("schemas")
def schemas_cmd(
    schemas_dir: Path = typer.Option(
        Path("schemas"),
        "--schemas-dir",
        help="Local directory to check for user-supplied XSD files.",
    ),
) -> None:
    """List supported schema versions, official SEFAZ sources, and local availability."""
    supported = [
        ("NF-e (Modelo 55)", "nfe", "4.00", "Portal da NF-e (MOC 4.00)"),
        ("NFC-e (Modelo 65)", "nfe", "4.00", "Portal da NF-e (MOC 4.00)"),
    ]
    for label, doc_key, version, source in supported:
        try:
            local_path = resolve_local_schema_path(doc_key, version, schemas_dir=schemas_dir)
            status = f"LOCAL_FOUND ({local_path})"
        except FiscalFixturesError:
            status = "NOT_BUNDLED (supply locally; see schemas/README.md)"
        typer.echo(f"{label:<18} | v{version:<5} | {source:<26} | {status}")


@app.command("version")
def version_cmd() -> None:
    """Display installed FiscalFixtures BR version."""
    typer.echo(f"fiscalfixtures-br {__version__}")


if __name__ == "__main__":
    app()
