"""Integration tests for the Typer CLI."""

from pathlib import Path

from typer.testing import CliRunner

from fiscalfixtures import __version__
from fiscalfixtures.cli.main import app

runner = CliRunner()


def test_cli_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_cli_list_and_info() -> None:
    list_res = runner.invoke(app, ["list"])
    assert list_res.exit_code == 0
    assert "nfe/basic" in list_res.stdout

    info_res = runner.invoke(app, ["info", "nfe/basic"])
    assert info_res.exit_code == 0
    assert "NF-e" in info_res.stdout
    assert "4.00" in info_res.stdout

    bad_info = runner.invoke(app, ["info", "nfe/nonexistent"])
    assert bad_info.exit_code == 1


def test_cli_scenarios() -> None:
    result = runner.invoke(app, ["scenarios"])
    assert result.exit_code == 0
    assert "valid_xml" in result.stdout
    assert "xxe_payload" in result.stdout


def test_cli_generate_and_validate(tmp_path: Path) -> None:
    out_file = tmp_path / "sample.xml"
    gen_res = runner.invoke(
        app,
        [
            "generate",
            "nfe",
            "--scenario",
            "freight_and_discount",
            "--seed",
            "123",
            "--output",
            str(out_file),
        ],
    )
    assert gen_res.exit_code == 0
    assert out_file.is_file()

    val_res = runner.invoke(app, ["validate", str(out_file)])
    assert val_res.exit_code == 0
    assert "VALID" in val_res.stdout


def test_cli_validate_invalid_file_returns_nonzero(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.xml"
    bad_file.write_text("<NFe><broken>", encoding="utf-8")

    val_res = runner.invoke(app, ["validate", str(bad_file)])
    assert val_res.exit_code == 1
    assert "INVALID" in val_res.stdout


def test_cli_generate_unsupported_doc_type() -> None:
    res = runner.invoke(app, ["generate", "unknown"])
    assert res.exit_code == 1
