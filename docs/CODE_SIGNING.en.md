[English](CODE_SIGNING.en.md) · [Español](CODE_SIGNING.md)

# Code signing

Windows binaries are not signed yet, so SmartScreen shows "Windows protected
your PC" the first time. This document records how it will be resolved and what
will be signed when a certificate is available.

## What is signed

Only artifacts from a release published on GitHub:

- `Docket.exe` (Windows binary)
- `Docket-2.0.0-win64.zip` (Windows portable)
- `Docket` (Linux binary, signed separately with GPG or cosign)

Nothing outside a release. Local builds or files sent by a third party are not
signed.

## How it is built

Everything comes from this repository through the `build-binaries` workflow
(`.github/workflows/build.yml`), which runs on GitHub runners against the tag
code. The private key does not live in the repository or on any project machine:
when signing is available, the certificate provider manages it.

## Verifying a download

Each release publishes the SHA-256 of its files. On Windows:

```powershell
Get-FileHash .\Docket-2.0.0-win64.zip -Algorithm SHA256
```

The result must match the one in the release.

## Status

- Windows: unsigned. Pending approval at SignPath Foundation, which signs open
  source projects for free. The certificate is issued to the foundation.
- Linux: unsigned for now; the plan is to sign binaries with cosign.

## Team

Single-maintainer project. External changes arrive through pull requests and are
reviewed by the maintainer before merging.
