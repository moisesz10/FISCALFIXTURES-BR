"""Download and verify official SEFAZ NF-e 4.00 XSD schemas for local testing.

Official Source:
- Portal da NF-e (https://www.nfe.fazenda.gov.br/portal/)
- Package: PL_010h_v1.03.zip (NF-e 4.00, published 2026-11-12)

Official SEFAZ XSD files are NOT redistributed in the FiscalFixtures BR repository.
This script fetches them locally into ``schemas/nfe/v4.00/`` and verifies SHA-256
integrity before use.
"""

from __future__ import annotations

import hashlib
import http.cookiejar
import io
import urllib.request
import zipfile
from pathlib import Path

OFFICIAL_URL = "https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?conteudo=YhWikFoTxUo="
EXPECTED_ZIP_SHA256 = "bcbf6b277f79a6983d69016dfe0430f09b8a191997a4706a24938acddc18dc81"
EXPECTED_NFE_XSD_SHA256 = "adce3646c13ceb54922ec3142fc1dc45bd4fb839ac35ad583e86c733c07d27df"


def fetch_nfe_v4_schemas(target_dir: Path = Path("schemas/nfe/v4.00")) -> Path:
    """Download, verify SHA-256, and extract official NF-e 4.00 XSDs locally."""
    cookie_jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookie_jar))
    with opener.open(OFFICIAL_URL, timeout=30) as response:
        zip_bytes = response.read()

    actual_zip_hash = hashlib.sha256(zip_bytes).hexdigest()
    if actual_zip_hash != EXPECTED_ZIP_SHA256:
        raise RuntimeError(
            f"SHA-256 mismatch for downloaded PL_010h_v1.03.zip: "
            f"expected {EXPECTED_ZIP_SHA256}, got {actual_zip_hash}."
        )

    target_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            member_path = Path(member.filename)
            if "NFe" in member_path.parts and member_path.suffix.lower() == ".xsd":
                out_path = target_dir / member_path.name
                out_path.write_bytes(archive.read(member.filename))

    nfe_xsd = target_dir / "nfe_v4.00.xsd"
    actual_xsd_hash = hashlib.sha256(nfe_xsd.read_bytes()).hexdigest()
    if actual_xsd_hash != EXPECTED_NFE_XSD_SHA256:
        raise RuntimeError(
            f"SHA-256 mismatch for nfe_v4.00.xsd: "
            f"expected {EXPECTED_NFE_XSD_SHA256}, got {actual_xsd_hash}."
        )
    return nfe_xsd


if __name__ == "__main__":
    xsd_path = fetch_nfe_v4_schemas()
    print(f"Verified official SEFAZ NF-e 4.00 schemas extracted to: {xsd_path}")
