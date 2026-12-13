# Security Policy

## Reporting a vulnerability

Do not publish exploitable vulnerability details in a public issue. Report security concerns privately to the repository maintainers using GitHub's private vulnerability reporting feature if enabled. If that feature is unavailable, contact the maintainers through a verified organization channel.

Include affected component, impact, reproduction steps, and any suggested mitigation. Do not include real user data, credentials, or secrets.

## Security principles

- Never commit credentials, API keys, private keys, or access tokens.
- Treat user submissions, imported files, and retrieved documents as untrusted.
- Validate input at API and persistence boundaries.
- Keep notebook execution isolated from application infrastructure.
- Apply least privilege to service accounts and CI.
- Keep dependencies updated and review security advisories.
- Avoid logging secrets or unnecessary personal data.
- Provide a documented correction and disclosure process.

## Scope

This policy applies to the PPK repository and software maintained within it. Third-party services have their own reporting processes.
