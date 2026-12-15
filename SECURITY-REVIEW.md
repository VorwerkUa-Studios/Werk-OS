# WerkOS Security Review

## Summary

The review confirmed two security issues in the ISO build and kernel update
paths. Both have been fixed in the current working tree. This review is not a
proof that WerkOS is free of vulnerabilities; the remaining items below are
hardening recommendations, not confirmed exploitable vulnerabilities.

| # | Severity | Area | Finding | Confidence | Status |
|---|----------|------|---------|------------|--------|
| 1 | 🟠 HIGH | Privileged ISO build | Mutable build inputs and a reusable kernel package cache were not fully bound to reviewed source revisions. | 9/10 | Fixed locally |
| 2 | 🟡 MEDIUM | Kernel template updater | If signature verification was unavailable, kernel metadata could previously be updated using HTTPS and a checksum without an authenticated signature. | 9/10 | Fixed locally |

## Confirmed findings and remediation

### 1. Mutable inputs in the privileged ISO build — HIGH

The build ran in a privileged container referenced by a moving tag, fetched
current upstream source branches, and could reuse a cached kernel package. A
changed upstream source or stale/untrusted cached package could therefore enter
an ISO build without being tied to the exact reviewed build inputs.

Remediation in the working tree:

- Pin the Void builder image by digest and GitHub Actions by commit SHA.
- Pin `void-packages` and `void-mklive` to explicit commits and verify the
  checked-out commit.
- Remove the reusable kernel package cache and do not persist checkout
  credentials.
- Keep workflow permissions read-only except where a workflow needs to create
  review issues.
- Avoid upgrading the entire pinned container before the build. Required
  prerequisites are still installed from Void's signed rolling repositories,
  so builds are not guaranteed to be bit-for-bit reproducible.

Relevant files: [build-packages-and-iso.yml](.github/workflows/build-packages-and-iso.yml),
[upstream-pins.sh](iso/upstream-pins.sh), [build-overlay.sh](iso/build-overlay.sh),
and [build-iso.sh](iso/build-iso.sh).

### 2. Kernel release signature was optional — MEDIUM

Previously, if GPG or the signing key was unavailable, the updater could rely
on HTTPS and a published checksum alone. That did not authenticate the checksum
against the kernel release maintainer.

Remediation in the working tree:

- Require GPG and fail closed if the signing key cannot be retrieved.
- Check the imported key and release signer against the pinned Greg
  Kroah-Hartman fingerprint.
- Verify the detached signature over the decompressed kernel tarball before
  calculating or writing the template checksum.

Relevant file: [update-kernel.sh](scripts/update-kernel.sh).

## Additional hardening recommendations

These are follow-up recommendations, not confirmed vulnerabilities from this
review:

- Define and test a narrowly scoped Polkit policy for privileged WerkOS
  helpers.
- Sign ISO/package artifacts and publish build provenance or attestations so
  users can verify where artifacts came from.
- Continue monitoring DNSCrypt resolver metadata and its bootstrap/update
  trust path.
- Secure Boot can validate parts of the boot chain when firmware keys are
  protected, but does not encrypt data or by itself guarantee protection
  against physical access or firmware-key replacement. The related
  documentation claim was corrected in [ARCHITECTURE.md](ARCHITECTURE.md).

The weekly upstream review workflow also collects kernel CVE announcements,
`sched-ext/scx` discussions, and Void news for human review. These feeds are
signals only; they do not automatically classify vulnerabilities or install
updates.

## Verification and limitations

- 33 release/workflow configuration tests passed.
- 3 upstream-feed parser tests passed.
- Pinned-source checkout and kernel-signature behavior tests passed. The
  signature test uses a mock GPG executable.
- Changed shell scripts passed `bash -n`; `git diff --check` passed.
- A live kernel.org signature verification was not performed on this Windows
  host because GPG is unavailable. The build workflow installs GnuPG, but its
  real verification must be confirmed by running the workflow.
- The new scheduled GitHub workflow will only run after the code changes that
  add it are pushed.
