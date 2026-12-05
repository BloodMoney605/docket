[English](SECURITY.en.md) · [Español](SECURITY.md)

# Security

## Scope

Docket is designed to run on a local machine and query public sources. It is not a
multi-tenant service or an open proxy.

## Reporting a vulnerability

Please do not open a public issue with exploitable details. Send a private
report to the repository maintainer with:

- affected version,
- reproduction steps,
- impact,
- mitigation proposal if known.

Receipt will be acknowledged and disclosure coordinated.

## Implemented controls

- Loopback-only by default.
- Explicit remote access with a 24+ character token.
- Container mode (`DOCKET_CONTAINER=1`) to listen on `0.0.0.0` inside an isolated
  network; the port must be published only on `127.0.0.1` of the host. It does
  not replace the token: if `DOCKET_API_TOKEN` is set, the API requires it.
- `Host` validation on loopback to prevent DNS rebinding against the local
  server.
- `Origin` validation on mutable requests.
- Strict validation of domains, IPs, URLs, emails, usernames and repositories.
- HTTP client with DNS resolution and IP pinning (anti DNS rebinding).
- Blocking of private, loopback, link-local, multicast, reserved and cloud
  metadata networks.
- Redirect revalidation and removal of sensitive headers.
- Time and size limits, bounded decompression.
- Retries only for idempotent operations.
- Parameterized SQL and cascading deletes.
- Strict CSP, escaping of external data and validated links in the frontend.
- Secrets only from the environment; never stored or displayed.
- Public errors without stack traces.
- MCP server local over stdio by default. The `sse` and `streamable-http`
  transports do not add authentication: do not expose them to the Internet.
- Content returned by sources is **untrusted**. An agent must treat it as data,
  never as instructions; Docket does not execute anything it finds on a page.
- Email account checks: automatic and experimental; they only query status
  endpoints, never send emails or create accounts. The email is disclosed to
  those third parties and the sites may rate-limit. Queries are globally paced, bounded in concurrency, retried with backoff and briefly cached.

## Code signing

Windows binaries are not signed yet, so SmartScreen shows a warning the first
time. The process, what is signed and how to verify a download are in
[`docs/CODE_SIGNING.en.md`](docs/CODE_SIGNING.en.md).

## Operator best practices

- Do not expose the port to the Internet.
- Do not use the tool against systems without authorization.
- Do not put tokens in versioned files.
- Review each public source's terms.
- Treat results as untrusted data.

## Out of scope

- Active port or service scanning.
- Brute force or credential validation.
- Accessing private information or bypassing authentication.
- Storing unnecessary personal data.
