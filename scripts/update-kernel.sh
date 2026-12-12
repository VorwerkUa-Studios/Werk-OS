#!/usr/bin/env bash
# Fetch pure upstream Linux kernel SHA256 (and optional PGP verification) from kernel.org
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEMPLATE="${ROOT_DIR}/overlay/srcpkgs/linux-werkos/template"

CURRENT_VER="$(awk -F= '/^version=/{print $2}' "${TEMPLATE}")"
TARGET_VER="${1:-${CURRENT_VER}}"
if [[ ! "${TARGET_VER}" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]]; then
	echo "ERROR: Kernel version must contain only numeric release components (for example 7.3.8)." >&2
	exit 2
fi
MAJOR="${TARGET_VER%%.*}"
TARBALL="linux-${TARGET_VER}.tar.xz"
BASE_URL="https://cdn.kernel.org/pub/linux/kernel/v${MAJOR}.x"
SHA_URL="${BASE_URL}/sha256sums.asc"

echo "==> Fetching official sha256sums.asc from ${SHA_URL}..."
TMP_SHA="$(mktemp)"
trap 'rm -f "${TMP_SHA}"' EXIT

curl -fsSL "${SHA_URL}" -o "${TMP_SHA}"

# Verify the signature whenever the signing key is available. A bad signature
# is an error; only a missing public key permits the HTTPS-only fallback.
if command -v gpg >/dev/null 2>&1; then
	GPG_STATUS="$(gpg --status-fd 1 --verify "${TMP_SHA}" 2>/dev/null || true)"
	if grep -q '^\[GNUPG:\] VALIDSIG ' <<< "${GPG_STATUS}"; then
		echo "==> Verified kernel.org PGP signature on sha256sums.asc"
	elif grep -q '^\[GNUPG:\] NO_PUBKEY ' <<< "${GPG_STATUS}"; then
		echo "==> Note: kernel.org signing key is not in the local keyring; relying on HTTPS and SHA256." >&2
	else
		echo "ERROR: sha256sums.asc has an invalid or unverifiable PGP signature." >&2
		exit 1
	fi
fi

SHA256="$(awk -v f="${TARBALL}" '$2 == f {print $1; exit}' "${TMP_SHA}")"

if [ -z "${SHA256}" ]; then
	echo "ERROR: Could not find ${TARBALL} in ${SHA_URL}." >&2
	exit 1
fi
if [[ ! "${SHA256}" =~ ^[0-9a-fA-F]{64}$ ]]; then
	echo "ERROR: The checksum for ${TARBALL} is malformed." >&2
	exit 1
fi

sed -i "s|^version=.*|version=${TARGET_VER}|" "${TEMPLATE}"
sed -i "s|^checksum=.*|checksum=${SHA256}|" "${TEMPLATE}"
echo "==> Updated ${TEMPLATE}: version=${TARGET_VER}, checksum=${SHA256}"
