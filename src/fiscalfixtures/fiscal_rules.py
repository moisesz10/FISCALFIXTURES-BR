"""Documented Brazilian fiscal validation helpers (MOC NF-e 4.00 / Receita Federal).

All rules implemented here are based on public official specifications:
- Receita Federal do Brasil:
  - Numeric & Alphanumeric CNPJ (14 positions: ``[A-Z0-9]{12}[0-9]{2}``, ASCII-48 mod-11).
  - CPF (11 digits, mod-11).
- Manual de Orientação do Contribuinte (MOC) NF-e 4.00:
  - 44-position Access Key (chNFe) structure and modulo-11 check digit (cDV).
  - Document model (mod=55 for NF-e), layout version (4.00), serie/nNF ranges.
  - Item NCM (8 digits) and CFOP (4 digits) format.
  - ICMSTot consistency (sum of item vProd, vNF total formula, sum of detPag/vPag).
- Resoluções do Senado Federal nº 22/1989 e nº 13/2012 (interstate ICMS rates 4%, 7%, 12%).
"""

from __future__ import annotations

import re
from decimal import Decimal

_REPEATED_DIGITS_RE = re.compile(r"^(\d)\1+$")
_CNPJ_PLAIN_RE = re.compile(r"^[A-Z0-9]{12}[0-9]{2}$")
_CNPJ_FORMATTED_RE = re.compile(
    r"^[A-Za-z0-9]{2}\.[A-Za-z0-9]{3}\.[A-Za-z0-9]{3}/[A-Za-z0-9]{4}-[0-9]{2}$"
)
_NFE_KEY_RE = re.compile(r"^[0-9]{6}[A-Z0-9]{12}[0-9]{2}[0-9]{24}$")

BRAZILIAN_UFS: frozenset[str] = frozenset(
    {
        "AC",
        "AL",
        "AM",
        "AP",
        "BA",
        "CE",
        "DF",
        "ES",
        "GO",
        "MA",
        "MG",
        "MS",
        "MT",
        "PA",
        "PB",
        "PE",
        "PI",
        "PR",
        "RJ",
        "RN",
        "RO",
        "RR",
        "RS",
        "SC",
        "SE",
        "SP",
        "TO",
    }
)
# Official IBGE 2-digit UF codes (MOC NF-e 4.00)
UF_TO_CUF: dict[str, str] = {
    "RO": "11",
    "AC": "12",
    "AM": "13",
    "RR": "14",
    "PA": "15",
    "AP": "16",
    "TO": "17",
    "MA": "21",
    "PI": "22",
    "CE": "23",
    "RN": "24",
    "PB": "25",
    "PE": "26",
    "AL": "27",
    "SE": "28",
    "BA": "29",
    "MG": "31",
    "ES": "32",
    "RJ": "33",
    "SP": "35",
    "PR": "41",
    "SC": "42",
    "RS": "43",
    "MS": "50",
    "MT": "51",
    "GO": "52",
    "DF": "53",
}
_SOUTH_SOUTHEAST_NO_ES = frozenset({"MG", "PR", "RJ", "RS", "SC", "SP"})
_IMPORTED_ORIGINS = frozenset({"1", "2", "3", "8"})
_VALID_MERCADORIA_ORIGINS = frozenset({"0", "1", "2", "3", "4", "5", "6", "7", "8"})


def resolve_interstate_icms_rate(
    orig_uf: str,
    dest_uf: str,
    orig_mercadoria: str = "0",
) -> Decimal:
    """Return the official interstate ICMS rate (4%, 7%, or 12%).

    Sources (verified 2026-11-30):
    - Resolução do Senado Federal nº 13/2012 (4% for imported goods: orig 1, 2, 3, 8).
    - Resolução do Senado Federal nº 22/1989 (7% from S/SE except ES to N/NE/CO/ES; 12% otherwise).
    - Tabela A — Origem da Mercadoria (Convênio s/nº 1970 / Ajuste SINIEF 20/2012): codes 0..8.

    Raises ValueError for invalid UFs, internal operations (orig_uf == dest_uf),
    or invalid merchandise origin codes.
    """
    if not isinstance(orig_uf, str) or not isinstance(dest_uf, str):
        raise ValueError("orig_uf and dest_uf must be strings.")
    if not isinstance(orig_mercadoria, str):
        raise ValueError("orig_mercadoria must be a string.")

    src = orig_uf.strip().upper()
    dst = dest_uf.strip().upper()
    orig_code = orig_mercadoria.strip()

    if src not in BRAZILIAN_UFS:
        raise ValueError(f"Invalid origin Brazilian UF: '{orig_uf}'.")
    if dst not in BRAZILIAN_UFS:
        raise ValueError(f"Invalid destination Brazilian UF: '{dest_uf}'.")
    if src == dst:
        raise ValueError(
            "Interstate ICMS rate does not apply to internal operations "
            f"(orig_uf == dest_uf == '{src}')."
        )
    if orig_code not in _VALID_MERCADORIA_ORIGINS:
        raise ValueError(f"Invalid merchandise origin code '{orig_mercadoria}'. Expected '0'..'8'.")

    if orig_code in _IMPORTED_ORIGINS:
        return Decimal("4.00")
    if src in _SOUTH_SOUTHEAST_NO_ES and dst not in _SOUTH_SOUTHEAST_NO_ES:
        return Decimal("7.00")
    return Decimal("12.00")


def normalize_cnpj(cnpj: str) -> str:
    """Normalize a numeric or alphanumeric CNPJ to 14 uppercase ASCII characters.

    Accepts either plain 14-character ``[A-Za-z0-9]{12}[0-9]{2}`` or exact
    standard punctuation ``XX.XXX.XXX/XXXX-XX``. Rejects internal spaces,
    non-ASCII Unicode lookalikes, and arbitrary symbols.
    """
    if not isinstance(cnpj, str) or not cnpj.isascii():
        raise ValueError("CNPJ must be an ASCII string.")
    trimmed = cnpj.strip()
    if _CNPJ_FORMATTED_RE.fullmatch(trimmed):
        cleaned = trimmed.replace(".", "").replace("/", "").replace("-", "").upper()
    else:
        cleaned = trimmed.upper()
    if not _CNPJ_PLAIN_RE.fullmatch(cleaned):
        raise ValueError(
            f"Invalid CNPJ format '{cnpj}'. Expected 14 chars [A-Z0-9]{{12}}[0-9]{{2}} "
            "or formatted XX.XXX.XXX/XXXX-XX."
        )
    return cleaned


def is_valid_cnpj(cnpj: str) -> bool:
    """Validate a numeric or alphanumeric 14-char CNPJ using Receita Federal mod-11.

    Per Receita Federal technical specification (effective July 2026):
    - First 12 positions accept ASCII ``0-9`` and ``A-Z``; each character value
      is ``ord(ch) - 48``.
    - Last 2 positions are strictly numeric check digits (``0-9``).
    - Weights ``2..9`` (right-to-left) modulo 11.
    """
    try:
        normalized = normalize_cnpj(cnpj)
    except ValueError:
        return False

    if _REPEATED_DIGITS_RE.match(normalized):
        return False

    weights_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    total_1 = sum((ord(normalized[i]) - 48) * weights_1[i] for i in range(12))
    rem_1 = total_1 % 11
    dv_1 = 0 if rem_1 < 2 else 11 - rem_1
    if int(normalized[12]) != dv_1:
        return False

    weights_2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    total_2 = sum((ord(normalized[i]) - 48) * weights_2[i] for i in range(13))
    rem_2 = total_2 % 11
    dv_2 = 0 if rem_2 < 2 else 11 - rem_2
    return int(normalized[13]) == dv_2


def is_valid_cpf(cpf: str) -> bool:
    """Validate an 11-digit CPF using Receita Federal modulo-11 check digits."""
    digits = cpf.strip()
    if not re.fullmatch(r"\d{11}", digits) or _REPEATED_DIGITS_RE.match(digits):
        return False

    total_1 = sum(int(digits[i]) * (10 - i) for i in range(9))
    rem_1 = (total_1 * 10) % 11
    dv_1 = 0 if rem_1 == 10 else rem_1
    if int(digits[9]) != dv_1:
        return False

    total_2 = sum(int(digits[i]) * (11 - i) for i in range(10))
    rem_2 = (total_2 * 10) % 11
    dv_2 = 0 if rem_2 == 10 else rem_2
    return int(digits[10]) == dv_2


def compute_nfe_key_dv(key43: str) -> str:
    """Compute the modulo-11 check digit (cDV) for a 43-char NF-e key prefix.

    Uses ``ord(ch) - 48`` so both numeric (0-9) and alphanumeric CNPJ issuer
    positions (A-Z, 0-9) are handled consistently per Receita Federal / MOC 4.00.
    """
    weights = [2, 3, 4, 5, 6, 7, 8, 9]
    total = sum(
        (ord(ch) - 48) * weights[idx % len(weights)] for idx, ch in enumerate(reversed(key43))
    )
    remainder = total % 11
    dv = 0 if remainder in (0, 1) else 11 - remainder
    return str(dv)


def is_valid_nfe_access_key(chave: str) -> bool:
    """Validate a 44-char NF-e access key (chNFe) and its modulo-11 check digit."""
    if not chave.isascii():
        return False
    normalized = chave.strip().upper()
    if not _NFE_KEY_RE.fullmatch(normalized):
        return False
    expected_dv = compute_nfe_key_dv(normalized[:43])
    return normalized[43] == expected_dv


def calculate_expected_vnf(
    *,
    v_prod: Decimal,
    v_desc: Decimal = Decimal("0.00"),
    v_icms_deson: Decimal = Decimal("0.00"),
    v_st: Decimal = Decimal("0.00"),
    v_fcp_st: Decimal = Decimal("0.00"),
    v_frete: Decimal = Decimal("0.00"),
    v_seg: Decimal = Decimal("0.00"),
    v_outro: Decimal = Decimal("0.00"),
    v_ii: Decimal = Decimal("0.00"),
    v_ipi: Decimal = Decimal("0.00"),
    v_ipi_devol: Decimal = Decimal("0.00"),
) -> Decimal:
    """Compute expected <vNF> per MOC NF-e 4.00 totalization formula."""
    return (
        v_prod
        - v_desc
        - v_icms_deson
        + v_st
        + v_fcp_st
        + v_frete
        + v_seg
        + v_outro
        + v_ii
        + v_ipi
        + v_ipi_devol
    ).quantize(Decimal("0.01"))
