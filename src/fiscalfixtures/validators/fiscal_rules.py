"""Re-export documented fiscal rules for backward compatibility."""

from fiscalfixtures.fiscal_rules import (
    BRAZILIAN_UFS,
    UF_TO_CUF,
    calculate_expected_vnf,
    compute_nfe_key_dv,
    is_valid_cnpj,
    is_valid_cpf,
    is_valid_nfe_access_key,
    normalize_cnpj,
    resolve_interstate_icms_rate,
)

__all__ = [
    "BRAZILIAN_UFS",
    "UF_TO_CUF",
    "calculate_expected_vnf",
    "compute_nfe_key_dv",
    "is_valid_cnpj",
    "is_valid_cpf",
    "is_valid_nfe_access_key",
    "normalize_cnpj",
    "resolve_interstate_icms_rate",
]
