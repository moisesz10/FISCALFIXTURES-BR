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


def test_cli_schemas_and_validate_with_version(tmp_path: Path, minimal_nfe_xsd: Path) -> None:
    schemas_res = runner.invoke(app, ["schemas"])
    assert schemas_res.exit_code == 0
    assert "NF-e" in schemas_res.stdout
    assert "4.00" in schemas_res.stdout

    version_dir = tmp_path / "nfe" / "v4.00"
    version_dir.mkdir(parents=True)
    xsd_target = version_dir / "nfe_v4.00.xsd"
    xsd_target.write_text(minimal_nfe_xsd.read_text(encoding="utf-8"), encoding="utf-8")

    sample = tmp_path / "sample.xml"
    gen_res = runner.invoke(app, ["generate", "nfe", "--seed", "42", "--output", str(sample)])
    assert gen_res.exit_code == 0

    val_res = runner.invoke(
        app,
        [
            "validate",
            str(sample),
            "--schema-version",
            "4.00",
            "--schemas-dir",
            str(tmp_path),
        ],
    )
    assert val_res.exit_code == 0
    assert "VALID" in val_res.stdout


def test_cli_edge_cases_and_error_handling(tmp_path: Path, minimal_nfe_xsd: Path) -> None:
    empty_list = runner.invoke(app, ["list", "--type", "nonexistent"])
    assert empty_list.exit_code == 0
    assert "No fixtures found" in empty_list.stdout

    missing_schema_ver = runner.invoke(
        app,
        [
            "validate",
            "examples/nfe/basic.xml",
            "--schema-version",
            "9.99",
            "--schemas-dir",
            str(tmp_path),
        ],
    )
    assert missing_schema_ver.exit_code == 1

    bad_sha = runner.invoke(
        app,
        [
            "validate",
            "examples/nfe/basic.xml",
            "--xsd",
            str(minimal_nfe_xsd),
            "--xsd-sha256",
            "0" * 64,
        ],
    )
    assert bad_sha.exit_code == 1

    bad_gen = runner.invoke(app, ["generate", "nfe", "--scenario", "unknown"])
    assert bad_gen.exit_code == 1

    # Unwritable output path (e.g. pointing --output at an existing directory)
    bad_out = runner.invoke(app, ["generate", "nfe", "--output", str(tmp_path)])
    assert bad_out.exit_code == 1
    assert "Error writing output file" in bad_out.stderr

    # Generate to stdout when --output is omitted
    stdout_gen = runner.invoke(app, ["generate", "nfe", "--seed", "42"])
    assert stdout_gen.exit_code == 0
    assert "<NFe" in stdout_gen.stdout

    # Schemas command against empty directory reports NOT_BUNDLED
    empty_schemas = tmp_path / "empty_schemas"
    empty_schemas.mkdir()
    not_bundled = runner.invoke(app, ["schemas", "--schemas-dir", str(empty_schemas)])
    assert not_bundled.exit_code == 0
    assert "NOT_BUNDLED" in not_bundled.stdout
    assert "NFC-e" in not_bundled.stdout

    # Generate NFC-e to stdout
    nfce_gen = runner.invoke(app, ["generate", "nfce", "--seed", "42"])
    assert nfce_gen.exit_code == 0
    assert "<mod>65</mod>" in nfce_gen.stdout
