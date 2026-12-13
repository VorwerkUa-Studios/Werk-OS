#!/usr/bin/env bash
# Assemble WerkOS bootable Live ISO via void-linux/void-mklive
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
	echo "ERROR: build-iso.sh must run as root (for chroot/xorriso/xbps)." >&2
	exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK_DIR="${ROOT_DIR}/build"
MKLIVE_DIR="${WORK_DIR}/void-mklive"
LOCAL_REPO="${WORK_DIR}/void-packages/hostdir/binpkgs"
OUT_DIR="${ROOT_DIR}/out"

# shellcheck source=iso/profiles/werkos-universal.conf
source "${ROOT_DIR}/iso/profiles/werkos-universal.conf"

if [ ! -d "${LOCAL_REPO}" ]; then
	echo "ERROR: Local overlay repo not found at ${LOCAL_REPO}." >&2
	echo "Run ./iso/build-overlay.sh first." >&2
	exit 1
fi

if [ "${BUILD_KERNEL:-1}" = "1" ]; then
	if ! ls "${LOCAL_REPO}"/linux-werkos-*_${WERKOS_ARCH}.xbps >/dev/null 2>&1; then
		echo "ERROR: BUILD_KERNEL=1 requires a built linux-werkos package." >&2
		exit 1
	fi
	if ! ls "${LOCAL_REPO}"/linux-werkos-headers-*_${WERKOS_ARCH}.xbps >/dev/null 2>&1; then
		echo "ERROR: BUILD_KERNEL=1 requires a built linux-werkos-headers package." >&2
		exit 1
	fi
fi

mkdir -p "${WORK_DIR}" "${OUT_DIR}"

if [ ! -d "${MKLIVE_DIR}/.git" ]; then
	echo "==> Cloning void-linux/void-mklive..."
	git clone --depth=1 https://github.com/void-linux/void-mklive.git "${MKLIVE_DIR}"
fi

# Stage live ISO overlay include tree (installer + README)
LIVE_INCLUDE="${WORK_DIR}/iso-include"
rm -rf "${LIVE_INCLUDE}"
mkdir -p "${LIVE_INCLUDE}/usr/local/sbin"
cp -a "${ROOT_DIR}/iso/overlay-include/." "${LIVE_INCLUDE}/"
mkdir -p "${LIVE_INCLUDE}/etc/greetd"
cp -a "${ROOT_DIR}/configs/greetd/config.toml" "${LIVE_INCLUDE}/etc/greetd/config.toml"
mkdir -p "${LIVE_INCLUDE}/etc/dnscrypt-proxy"
cp -a "${ROOT_DIR}/configs/security/dnscrypt-proxy.toml" \
	"${LIVE_INCLUDE}/etc/dnscrypt-proxy/dnscrypt-proxy.toml"
cp -a "${ROOT_DIR}/configs/desktop/gamemode/gamemode.ini" \
	"${LIVE_INCLUDE}/etc/gamemode.ini"
cp -a "${ROOT_DIR}/installer/werkos-install.sh" "${LIVE_INCLUDE}/usr/local/sbin/werkos-install"
chmod 755 "${LIVE_INCLUDE}/usr/local/sbin/werkos-install"

# Normalize whitespace in package list
if [ "${BUILD_KERNEL:-1}" = "0" ]; then
	PKGS="$(printf '%s\n' "${WERKOS_ISO_PACKAGES}" | sed -E \
		-e '/^[[:space:]]*linux-werkos(-headers)?[[:space:]]*$/d')"
	PKGS="${PKGS}
linux
linux-headers"
else
	PKGS="${WERKOS_ISO_PACKAGES}"
fi
PKGS="$(printf '%s' "${PKGS}" | tr '\n' ' ' | xargs)"

KERNEL_ARG=()
if [ "${BUILD_KERNEL:-1}" = "1" ]; then
	KERNEL_ARG=(-v "linux-werkos")
fi

ISO_NAME="werkos-universal-${WERKOS_ARCH}-$(date +%Y%m%d).iso"
LIVE_SERVICES="NetworkManager dbus elogind seatd greetd earlyoom bluetoothd nftables dnscrypt-proxy werkos-zram werkos-scx"

echo "==> Building WerkOS Live ISO via void-mklive/mklive.sh..."
(
	cd "${MKLIVE_DIR}"
	./mklive.sh \
		-a "${WERKOS_ARCH}" \
		-T "${WERKOS_TITLE}" \
		-o "${OUT_DIR}/${ISO_NAME}" \
		-r "${LOCAL_REPO}" \
		-r "${WERKOS_REPO_UPSTREAM}" \
		-r "${WERKOS_REPO_NONFREE}" \
		-r "${WERKOS_REPO_MULTILIB}" \
		-I "${LIVE_INCLUDE}" \
		-p "${PKGS}" \
		-S "${LIVE_SERVICES}" \
		"${KERNEL_ARG[@]}" \
		-C "${WERKOS_KCMDLINE}"
)

if [ ! -s "${OUT_DIR}/${ISO_NAME}" ]; then
	echo "ERROR: ISO build did not produce ${OUT_DIR}/${ISO_NAME}." >&2
	exit 1
fi
sha256sum "${OUT_DIR}/${ISO_NAME}" > "${OUT_DIR}/${ISO_NAME}.sha256"

if command -v xorriso >/dev/null 2>&1; then
	xorriso -indev "${OUT_DIR}/${ISO_NAME}" -pvd_info >/dev/null
fi
echo "==> Generated: ${OUT_DIR}/${ISO_NAME}"
