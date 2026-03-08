# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability, please report it responsibly:

1. **Do not** open a public issue.
2. **Email** the maintainer: [contact via thecivicstack.com](https://thecivicstack.com/contact) or create a **private security advisory** on GitHub: [Report vulnerability](https://github.com/cloudbadal007/legacy-to-logic/security/advisories/new).
3. Include a clear description and steps to reproduce.

We aim to acknowledge within 48 hours and provide an initial assessment within 7 days.

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Security Considerations

- L2L processes DDL files locally; schema data is sent to the LLM provider (Anthropic) for semantic inference.
- API keys are read from environment variables; do not commit them.
- OntoGuard validates agent actions but does not replace application-level security.
