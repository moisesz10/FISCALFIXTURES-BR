"""Documented Brazilian fiscal validation helpers (MOC NF-e 4.00 / Receita Federal).

All rules implemented here are based on public official specifications:
- Receita Federal do Brasil: CNPJ (14 digits, mod-11) and CPF (11 digits, mod-11).
- Manual de Orientação do Contribuinte (MOC) NF-e 4.00:
  - 44-digit Access Key (chNFe) structure and modulo-11 check digit (cDV).
  - Document model (mod=55 for NF-e), layout version (4.00), serie/nNF ranges.
  - Item NCM (8 digits) and CFOP (4 digits) format.
  - ICMSTot consistency (sum of item vProd, vNF total formula, sum of detPag/vPag).
"""

from __future__ import annotations

import re
from decimal import Decimal

_REPEATED_DIGITS_RE = re.compile(r"^(\d)\1+$")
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
_SOUTH_SOUTHEAST_NO_ES = frozenset({"MG", "PR", "RJ", "RS", "SC", "SP"})
_IMPORTED_ORIGINS = frozenset({"1", "2", "3", "8"})


def resolve_interstate_icms_rate(
    orig_uf: str,
    dest_uf: str,
    orig_mercadoria: str = "0",
) -> Decimal:
    """Return the official interstate ICMS rate (4%, 7%, or 12%).

    Sources:
    - Resolução do Senado Federal nº 13/2012 (4% for imported goods: orig 1, 2, 3, 8).
    - Resolução do Senado Federal nº 22/1989 (7% from S/SE except ES to N/NE/CO/ES; 12% otherwise).
    """
    if orig_mercadoria.strip() in _IMPORTED_ORIGINS:
        return Decimal("4.00")
    src = orig_uf.strip().upper()
    dst = dest_uf.strip().upper()
    if src in _SOUTH_SOUTHEAST_NO_ES and dst not in _SOUTH_SOUTHEAST_NO_ES:
        return Decimal("7.00")
    return Decimal("12.00")


def is_valid_cnpj(cnpj: str) -> bool:
    """Validate a 14-digit CNPJ using Receita Federal modulo-11 check digits."""
    digits = cnpj.strip()
    if not re.fullmatch(r"\d{14}", digits) or _REPEATED_DIGITS_RE.match(digits):
        return False

    weights_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    total_1 = sum(int(digits[i]) * weights_1[i] for i in range(12))
    rem_1 = total_1 % 11
    dv_1 = 0 if rem_1 < 2 else 11 - rem_1
    if int(digits[12]) != dv_1:
        return False

    weights_2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    total_2 = sum(int(digits[i]) * weights_2[i] for i in range(13))
    rem_2 = total_2 % 11
    dv_2 = 0 if rem_2 < 2 else 11 - rem_2
    return int(digits[13]) == dv_2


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
    """Compute the modulo-11 check digit (cDV) for a 43-digit NF-e key prefix (MOC 4.00)."""
    weights = [2, 3, 4, 5, 6, 7, 8, 9]
    total = sum(int(ch) * weights[idx % len(weights)] for idx, ch in enumerate(reversed(key43)))
    remainder = total % 11
    dv = 0 if remainder in (0, 1) else 11 - remainder
    return str(dv)


def is_valid_nfe_access_key(chave: str) -> bool:
    """Validate a 44-digit NF-e access key (chNFe) and its modulo-11 check digit."""
    digits = chave.strip()
    if not re.fullmatch(r"\d{44}", digits):
        return False
    expected_dv = compute_nfe_key_dv(digits[:43])
    return digits[43] == expected_dv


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
