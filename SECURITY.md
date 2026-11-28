# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |

## Reporting a vulnerability

Please do not open a public issue for security problems.

Report vulnerabilities privately to **rafaabou@gmail.com** with:

- the affected version or commit,
- a description of the issue and its impact,
- a minimal reproduction or proof of concept, if available.

You can expect an acknowledgement within 3 business days. Confirmed issues
will be fixed on the supported branch and disclosed after a patch is
available.

## Scope

This repository generates Dockerfiles and does not run untrusted workloads
itself. Relevant reports include:

- generated Dockerfiles that weaken isolation without warning,
- command injection or path traversal in the generator,
- leaked credentials in generated output or test fixtures,
- build or packaging issues that ship unintended files.

Please do not include real credentials in a report.
