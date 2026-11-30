# Security

FiscalFixtures BR is designed with strict security defaults:

- **XXE & DTD Protection:** External entities, DTD loading, and network access are disabled in `lxml`. `<!DOCTYPE` and `<!ENTITY` declarations are explicitly rejected.
- **Path Traversal Prevention:** `load_fixture()` validates fixture IDs against a strict allowlist regex and verifies resolved paths remain inside the packaged fixtures directory.
- **No Arbitrary Network Requests:** Neither the validator nor the generator makes outbound network calls.

See `SECURITY.md` in the repository root for vulnerability reporting instructions and known limitations.
