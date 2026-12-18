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
source "${ROOT_DIR}/iso/upstream-pins.sh"

# shellcheck source=iso/profiles/werkos-universal.conf
source "${ROOT_DIR}/iso/profiles/werkos-universal.conf"

if [ ! -d "${LOCAL_REPO}" ]; then
	echo "ERROR: Local overlay repo not found at ${LOCAL_REPO}." >&2
	echo "Run ./iso/build-overlay.sh first." >&2
	exit 1
fi

if [ "${BUILD_KERNEL:-1}" = "1" ]; then
	if ! ls "${LOCAL_REPO}"/linux-werkos-*.${WERKOS_ARCH}.xbps >/dev/null 2>&1; then
		echo "ERROR: BUILD_KERNEL=1 requires a built linux-werkos package." >&2
		exit 1
	fi
fi

mkdir -p "${WORK_DIR}" "${OUT_DIR}"

echo "==> Checking out pinned void-linux/void-mklive ${VOID_MKLIVE_COMMIT}..."
checkout_pinned_repository \
	https://github.com/void-linux/void-mklive.git \
	"${MKLIVE_DIR}" \
	"${VOID_MKLIVE_COMMIT}"
# build-iso.sh patches this file; restore the pinned upstream version first so
# repeated builds always apply the patch to the same source.
git -C "${MKLIVE_DIR}" show "${VOID_MKLIVE_COMMIT}:mklive.sh" > "${MKLIVE_DIR}/mklive.sh"

# void-mklive supports upstream kernel package names in -v, but WerkOS uses
# linux-werkos. Patch the cloned builder to select and boot that package.
python3 - "${MKLIVE_DIR}/mklive.sh" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
contents = path.read_text(encoding="utf-8")

old = """    linux)
        PACKAGE_LIST+=(linux)
        LINUX_VERSION="$(XBPS_ARCH=$TARGET_ARCH $XBPS_QUERY_CMD -r "$ROOTFS" ${XBPS_REPOSITORY:=-R} -x linux | grep 'linux[0-9._]\\+')"
        ;;
    *)
        die "-v option must be in format linux<version> or linux-<series>"
        ;;
"""
new = """    linux)
        PACKAGE_LIST+=(linux)
        LINUX_VERSION="$(XBPS_ARCH=$TARGET_ARCH $XBPS_QUERY_CMD -r "$ROOTFS" ${XBPS_REPOSITORY:=-R} -x linux | grep 'linux[0-9._]\\+')"
        ;;
    linux-werkos)
        IGNORE_PKGS+=(linux)
        PACKAGE_LIST+=(linux-werkos)
        ;;
    *)
        die "-v option must be in format linux<version>, linux-<series>, or linux-werkos"
        ;;
"""
if old not in contents:
    raise SystemExit("WerkOS: unsupported void-mklive kernel selection block")
contents = contents.replace(old, new, 1)

old = 'install_packages\n'
new = """install_packages

if [ "$LINUX_VERSION" = linux-werkos ]; then
    kernel_modules_order="$(find "$ROOTFS/usr/lib/modules" -mindepth 2 -maxdepth 2 -type f -name modules.order -print -quit)"
    [ -n "$kernel_modules_order" ] || die "Failed to find installed linux-werkos modules"
    kernel_modules_dir="${kernel_modules_order%/modules.order}"
    KERNELVERSION="${kernel_modules_dir##*/}"

    kernel_file="$(find "$ROOTFS"/boot -maxdepth 1 -type f -name 'vmlinuz-*-werkos' -print -quit)"
    [ -n "$kernel_file" ] || die "Failed to find installed linux-werkos kernel"
    if [ "$kernel_file" != "$ROOTFS/boot/vmlinuz-${KERNELVERSION}" ]; then
        mv "$kernel_file" "$ROOTFS/boot/vmlinuz-${KERNELVERSION}"
    fi

    command -v depmod >/dev/null 2>&1 || die "depmod is required for linux-werkos"
    depmod -b "$ROOTFS" "$KERNELVERSION" || die "Failed to generate linux-werkos module dependencies"
    [ -s "$kernel_modules_dir/modules.dep" ] || die "linux-werkos modules.dep was not generated"
fi
"""
if 'install_packages\n' not in contents:
    raise SystemExit("WerkOS: unsupported void-mklive install_packages block")
contents = contents.replace('install_packages\n', new, 1)

import re

pattern = r"generate_squashfs\(\) \{.*?\n\}\n\n(?=generate_iso_image\(\) \{)"
new = """generate_squashfs() {
    umount_pseudofs || exit 1
    mkdir -p "$IMAGEDIR/LiveOS"

    "$VOIDHOSTDIR"/usr/bin/mksquashfs "$ROOTFS" "$IMAGEDIR/LiveOS/squashfs.img" \
        -noappend -comp "${SQUASHFS_COMPRESSION}" || die "Failed to generate squashfs image"
    chmod 444 "$IMAGEDIR/LiveOS/squashfs.img"

    rm -rf "$ROOTFS" "$BUILDDIR/tmp-rootfs" "$BUILDDIR/tmp"
}

"""
contents, replacements = re.subn(pattern, new, contents, count=1, flags=re.DOTALL)
if replacements != 1:
    raise SystemExit("WerkOS: unsupported void-mklive squashfs block")
path.write_text(contents, encoding="utf-8")
PY

# Stage live ISO overlay include tree (installer + README)
LIVE_INCLUDE="${WORK_DIR}/iso-include"
rm -rf "${LIVE_INCLUDE}"
mkdir -p "${LIVE_INCLUDE}/usr/local/sbin"
cp -a "${ROOT_DIR}/iso/overlay-include/." "${LIVE_INCLUDE}/"
mkdir -p "${LIVE_INCLUDE}/etc/greetd"
cp -a "${ROOT_DIR}/iso/live-config/greetd.toml" "${LIVE_INCLUDE}/etc/greetd/config.toml"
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
	KERNEL_SELECTION="linux"
else
	PKGS="${WERKOS_ISO_PACKAGES}"
	KERNEL_SELECTION="linux-werkos"
fi
PKGS="$(printf '%s' "${PKGS}" | tr '\n' ' ' | xargs)"

ISO_NAME="werkos-universal-${WERKOS_ARCH}-$(date +%Y%m%d).iso"
LIVE_SERVICES="NetworkManager dbus elogind seatd greetd earlyoom bluetoothd nftables dnscrypt-proxy werkos-zram werkos-scx socklog-unix nanoklogd werkos-live-logs"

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
		-g "linux" \
		-v "${KERNEL_SELECTION}" \
		-S "${LIVE_SERVICES}" \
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
