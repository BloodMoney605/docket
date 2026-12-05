[English](TROUBLESHOOTING.en.md) · [Español](TROUBLESHOOTING.md)

# Troubleshooting

## Python not found

- Windows: try `py -3 --version` or reinstall Python with "Add to PATH".
- Linux/macOS: try `python3 --version`.

Python 3.10 or newer is required.

## Configuration error on startup

Review `.env` and the environment variables. Numeric values have valid ranges
and are reported in the error. A `DOCKET_HOST` other than loopback requires
`DOCKET_ALLOW_REMOTE=1` and a `DOCKET_API_TOKEN` of 24+ characters.

## The database is not created

- Check permissions on the data directory.
- Set `DOCKET_DATA_DIR` to a writable path.
- On Windows, check that antivirus is not blocking `%LOCALAPPDATA%`.

## DNS does not respond

The module uses DNS-over-HTTPS (443), not port 53. If the network blocks
Cloudflare, Google is tried. If both fail, the result is `error` and the rest of
the investigation continues.

The HTTP/TLS client uses the system resolver and, if it fails, falls back to
Cloudflare DoH. This allows analyzing hosts on networks with restrictive local
DNS.

## The executable does not start

- Windows may show SmartScreen because the binary is not signed: "More info" →
  "Run anyway".
- The executable opens a console; if it closes, the server stops.
- If the port is busy, the application tries the next 10 ports and reports the
  real URL.
- `.env` is read from the same folder as the executable.
- On Linux, the binary is built against the glibc of the distribution where it
  is generated; for maximum compatibility, build it on the target system.
- Some antivirus products may flag unsigned PyInstaller binaries; verify the
  hash and add an exclusion only if you trust the origin.

## The dashboard does not load

- Check that the process is still alive and the port is correct.
- Open `http://127.0.0.1:8765/` or `http://localhost:8765/`. The server rejects
  other `Host` values in loopback mode.
- Check the browser console; the CSP does not allow external resources.
- If the port is busy, the application tries the next 10 ports and reports the
  real URL in the console.

## Live updates do not arrive

The dashboard uses SSE and, if it fails, polls every 1.5 s. Check that a proxy is
not cutting `text/event-stream`; locally it should not. History updates on
reload or when the investigation finishes.

## Remote access

`DOCKET_ALLOW_REMOTE=1` requires a `DOCKET_API_TOKEN` of 24+ characters. The
dashboard has no login: remote mode is intended for API clients with
`Authorization: Bearer`. Do not expose the port to the Internet.

## TLS certificates or corporate proxies

The client uses the system trust store. A TLS-intercepting proxy can cause
validation errors; run on a network without inspection or configure the system
store. Verification is not disabled by default.

## GitHub limit

Without a token, the API allows 60 requests per hour. Set `GITHUB_TOKEN` in the
environment (never in the repository). The module reports when the limit is
reached.

## Windows console with accents

The application forces UTF-8 output when possible. Use Windows Terminal or
PowerShell 7. If you still see strange characters, run:

```powershell
chcp 65001
```

## Tests fail because of the network

Unit tests do not use the Internet. If they fail, check the message: they use a
local HTTP server on `127.0.0.1`. A firewall that blocks loopback can affect
them.

## Cancellation

Cancellation is cooperative. A request already started can take up to the HTTP
timeout to finish, but its result is discarded and already completed modules are
preserved.
