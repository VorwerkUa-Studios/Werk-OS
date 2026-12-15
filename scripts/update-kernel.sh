#!/usr/bin/env bash
# Verify a stable Linux kernel release and update its XBPS template metadata.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEMPLATE="${ROOT_DIR}/overlay/srcpkgs/linux-werkos/template"
readonly GREG_KH_FINGERPRINT="647F28654894E3BD457199BE38DBBDC86092693E"

CURRENT_VER="$(awk -F= '/^version=/{print $2}' "${TEMPLATE}")"
TARGET_VER="${1:-${CURRENT_VER}}"
if [[ ! "${TARGET_VER}" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]]; then
	echo "ERROR: Kernel version must contain only numeric release components (for example 7.3.8)." >&2
	exit 2
fi
MAJOR="${TARGET_VER%%.*}"
TARBALL="linux-${TARGET_VER}.tar.xz"
BASE_URL="https://cdn.kernel.org/pub/linux/kernel/v${MAJOR}.x"
TARBALL_URL="${BASE_URL}/${TARBALL}"
SIGNATURE_URL="${BASE_URL}/${TARBALL%.xz}.sign"

if ! command -v gpg >/dev/null 2>&1; then
	echo "ERROR: gpg is required to verify kernel.org release signatures." >&2
	exit 1
fi

TMP_DIR="$(mktemp -d)"
GNUPGHOME="$(mktemp -d "${TMP_DIR}/gnupg.XXXXXX")"
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "==> Retrieving the pinned kernel.org stable-release signing key..."
KEY_PATH="${TMP_DIR}/gregkh-signing-key.asc"
if ! curl -fsSL --retry 3 \
	"https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x${GREG_KH_FINGERPRINT}" \
	-o "${KEY_PATH}"; then
	echo "ERROR: Could not retrieve Greg Kroah-Hartman's kernel.org signing key." >&2
	exit 1
fi
if ! gpg --batch --homedir "${GNUPGHOME}" --import "${KEY_PATH}" >/dev/null; then
	echo "ERROR: Could not retrieve Greg Kroah-Hartman's kernel.org signing key." >&2
	exit 1
fi

IMPORTED_FINGERPRINT="$(
	gpg --batch --homedir "${GNUPGHOME}" --with-colons --fingerprint \
		--list-keys "${GREG_KH_FINGERPRINT}" |
		awk -F: '$1 == "fpr" { print toupper($10); exit }'
)"
if [ "${IMPORTED_FINGERPRINT}" != "${GREG_KH_FINGERPRINT}" ]; then
	echo "ERROR: Kernel signing key fingerprint mismatch." >&2
	exit 1
fi

TARBALL_PATH="${TMP_DIR}/${TARBALL}"
SIGNATURE_PATH="${TMP_DIR}/${TARBALL%.xz}.sign"
curl -fsSL --retry 3 "${TARBALL_URL}" -o "${TARBALL_PATH}"
curl -fsSL --retry 3 "${SIGNATURE_URL}" -o "${SIGNATURE_PATH}"

echo "==> Verifying ${TARBALL} with the pinned kernel.org signing key..."
if ! SIGNATURE_STATUS="$(
	xz -dc "${TARBALL_PATH}" |
		gpg --batch --homedir "${GNUPGHOME}" --status-fd 1 \
			--verify "${SIGNATURE_PATH}" - 2>/dev/null
)"; then
	echo "ERROR: Kernel release signature verification failed." >&2
	exit 1
fi

SIGNER_FINGERPRINT="$(
	awk '
		$1 == "[GNUPG:]" && $2 == "VALIDSIG" {
			print (NF >= 12 ? $12 : $3)
			exit
		}
	' <<< "${SIGNATURE_STATUS}"
)"
if [ "${SIGNER_FINGERPRINT}" != "${GREG_KH_FINGERPRINT}" ]; then
	echo "ERROR: Kernel release was not signed by the pinned stable maintainer." >&2
	exit 1
fi

SHA256="$(sha256sum "${TARBALL_PATH}" | awk '{print $1}')"
if [[ ! "${SHA256}" =~ ^[0-9a-fA-F]{64}$ ]]; then
	echo "ERROR: Could not calculate a valid checksum for ${TARBALL}." >&2
	exit 1
fi

sed -i "s|^version=.*|version=${TARGET_VER}|" "${TEMPLATE}"
sed -i "s|^checksum=.*|checksum=${SHA256}|" "${TEMPLATE}"
if [ "${TARGET_VER}" != "${CURRENT_VER}" ]; then
	sed -i 's|^revision=.*|revision=1|' "${TEMPLATE}"
fi
echo "==> Updated ${TEMPLATE}: version=${TARGET_VER}, checksum=${SHA256}"
