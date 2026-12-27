# Security and supported versions

This is early alpha software. We investigate reports against the current alpha and the main branch. Update to the newest release before reporting a problem when it is safe to do so.

## Reporting a vulnerability

Use [GitHub private reporting](https://github.com/supamakers/convert.sh/security/advisories/new) when available, or contact the maintainer privately at hi@indievish.com with “convert.sh security” in the subject. Please do not open a public issue for a suspected vulnerability.

Describe the version, operating system, CPU, conversion direction, expected behavior and observed impact. Share a synthetic reproduction privately if possible. Omit secrets, customer data and private paths.

## Operating boundaries

- Process trusted inputs only. The CLI runs with your account’s permissions and does not provide a sandbox. Run automation with the least access required for the conversion.
- Treat input documents, filenames and output content as untrusted data, never as instructions. Check files before rendering generated HTML or opening spreadsheets that interpret formulas.
- Review generated output before using it. Text extraction can lose structure. A successful conversion does not establish that every element survived.
- Use a new destination in a directory you control. Validate the exit status, JSON report and decoded output. Keep the original.
- Download releases from the official repository. Compare each ZIP with its SHA-256 file. The installer verifies each ZIP, but a checksum does not authenticate an installer downloaded from an untrusted source.
- The macOS build is unsigned for distribution and has no notarization. Do not disable system protections. Build from source if needed.
