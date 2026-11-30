# Security Policy

## Scope & Data Protection

FiscalFixtures BR is a **testing toolkit** that handles XML parsing and generation locally.

- **No Real Fiscal Data:** This repository must never contain real NF-e/NFC-e/CT-e documents, real customer PII, production access keys, or digital certificates (`.pfx`/`.p12`).
- **XML Parser Hardening:** `lxml` is configured with `resolve_entities=False`, `no_network=True`, `load_dtd=False`, `dtd_validation=False`, and `huge_tree=False`. Explicit checks reject `<!DOCTYPE` and `<!ENTITY` declarations to prevent XXE and entity-expansion attacks.
- **Path Traversal Protection:** `load_fixture()` validates fixture IDs against a strict allowlist regex and verifies resolved paths remain inside the packaged fixtures directory.
- **No Arbitrary Network Requests:** Neither the validator nor the generator makes outbound network calls.

## Known Limitations

- Structural validation checks well-formedness, Portal Fiscal namespace, required NF-e 4.00 sections, and numeric fields. It does **not** verify XML digital signatures (`xmldsig`) or SEFAZ authorization protocols (`protNFe`).
- Official SEFAZ XSD schemas are not bundled by default; users must supply locally verified XSD files when running XSD validation.

## Reporting a Vulnerability

If you discover a security vulnerability (for example, an XXE bypass, path traversal, or unsafe deserialization):

1. **Do not** open a public GitHub issue with exploit details.
2. Report the issue privately via GitHub Security Advisories ("Report a vulnerability" in the Security tab) or contact the maintainers directly.
3. Include a minimal reproduction, affected version, and potential impact.

We aim to acknowledge reports within 72 hours and provide a fix or mitigation plan promptly.
