#!/usr/bin/env bash
# Build WerkOS custom XBPS overlay packages using Void's void-packages (xbps-src).
set -euo pipefail

if [ "$(id -u)" -eq 0 ]; then
	echo "ERROR: xbps-src must NOT run as root. Run ./iso/build-overlay.sh as a regular user." >&2
	exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK_DIR="${ROOT_DIR}/build"
VOID_PKGS_DIR="${WORK_DIR}/void-packages"
ARCH="${WERKOS_ARCH:-x86_64}"
source "${ROOT_DIR}/iso/upstream-pins.sh"

mkdir -p "${WORK_DIR}"

echo "==> Checking out pinned void-linux/void-packages ${VOID_PACKAGES_COMMIT}..."
checkout_pinned_repository \
	https://github.com/void-linux/void-packages.git \
	"${VOID_PKGS_DIR}" \
	"${VOID_PACKAGES_COMMIT}"

touch "${VOID_PKGS_DIR}/etc/conf"
if grep -q '^XBPS_ALLOW_RESTRICTED=' "${VOID_PKGS_DIR}/etc/conf"; then
	sed -i 's/^XBPS_ALLOW_RESTRICTED=.*/XBPS_ALLOW_RESTRICTED=yes/' "${VOID_PKGS_DIR}/etc/conf"
else
	printf '%s\n' 'XBPS_ALLOW_RESTRICTED=yes' >> "${VOID_PKGS_DIR}/etc/conf"
fi
if grep -q '^XBPS_CHROOT_CMD=' "${VOID_PKGS_DIR}/etc/conf"; then
	sed -i 's/^XBPS_CHROOT_CMD=.*/XBPS_CHROOT_CMD=uchroot/' "${VOID_PKGS_DIR}/etc/conf"
else
	printf '%s\n' 'XBPS_CHROOT_CMD=uchroot' >> "${VOID_PKGS_DIR}/etc/conf"
fi

if [ ! -e "${VOID_PKGS_DIR}/masterdir/.xbps-chroot-ready" ]; then
	echo "==> Bootstrapping xbps-src binary-bootstrap..."
	(cd "${VOID_PKGS_DIR}" && ./xbps-src -A "${ARCH}" binary-bootstrap)
fi

echo "==> Syncing WerkOS overlay templates into void-packages/srcpkgs..."
for pkgdir in "${ROOT_DIR}"/overlay/srcpkgs/*; do
	[ -d "${pkgdir}" ] || continue
	pkgname="$(basename "${pkgdir}")"
	rm -rf "${VOID_PKGS_DIR}/srcpkgs/${pkgname}"
	cp -a "${pkgdir}" "${VOID_PKGS_DIR}/srcpkgs/${pkgname}"
done

echo "==> Checking out pinned WerkOS NV Broadcast fork ${NVBROADCAST_FORK_COMMIT}..."
NVBROADCAST_DIR="${WORK_DIR}/nvidia-broadcast-linux"
checkout_pinned_repository \
	https://github.com/VorwerkUa-Studios/nvidia-broadcast-linux.git \
	"${NVBROADCAST_DIR}" \
	"${NVBROADCAST_FORK_COMMIT}"

NVBROADCAST_TEMPLATE="${VOID_PKGS_DIR}/srcpkgs/nvbroadcast"
mkdir -p "${NVBROADCAST_TEMPLATE}/files"
cp -a "${NVBROADCAST_DIR}/." "${NVBROADCAST_TEMPLATE}/files/"
rm -rf "${NVBROADCAST_TEMPLATE}/files/.git"

# Populate werkos-configs/files directly from configs/ and assets/branding/
mkdir -p "${VOID_PKGS_DIR}/srcpkgs/werkos-configs/files/branding"
cp -a "${ROOT_DIR}/configs/." "${VOID_PKGS_DIR}/srcpkgs/werkos-configs/files/"
cp -a "${ROOT_DIR}/assets/branding/." "${VOID_PKGS_DIR}/srcpkgs/werkos-configs/files/branding/"

CONTROL_FILES="${VOID_PKGS_DIR}/srcpkgs/werkos-control/files"
mkdir -p "${CONTROL_FILES}"
cp -a "${ROOT_DIR}/configs/bin/werkos-control" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos-control-session" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos-control-system" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos-install-gui" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos-panel-manager" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos-task-manager" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos-devices" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos-search" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/desktop/applications/werkos-control.desktop" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/desktop/applications/werkos-installer.desktop" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/desktop/applications/werkos-task-manager.desktop" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/desktop/applications/werkos-devices.desktop" "${CONTROL_FILES}/"
cp -a "${ROOT_DIR}/configs/desktop/applications/werkos-search.desktop" "${CONTROL_FILES}/"

SOFTWARE_FILES="${VOID_PKGS_DIR}/srcpkgs/werkos-software/files"
mkdir -p "${SOFTWARE_FILES}"
cp -a "${ROOT_DIR}/configs/bin/werkos-software" "${SOFTWARE_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos_software.py" "${SOFTWARE_FILES}/"
cp -a "${ROOT_DIR}/configs/bin/werkos_software_ui.py" "${SOFTWARE_FILES}/"
cp -a "${ROOT_DIR}/configs/software/apps.json" "${SOFTWARE_FILES}/"
cp -a "${ROOT_DIR}/configs/desktop/applications/werkos-software.desktop" "${SOFTWARE_FILES}/"

# Inherit Void's latest x86_64-dotconfig so all GPU, Wi-Fi, and storage drivers are enabled
VOID_DOTCFG="$(find "${VOID_PKGS_DIR}/srcpkgs" -maxdepth 3 -path '*/linux*/files/x86_64-dotconfig' | sort -V | tail -n1 || true)"
if [ -n "${VOID_DOTCFG}" ] && [ -f "${VOID_DOTCFG}" ]; then
	echo "==> Using Void kernel base config: ${VOID_DOTCFG}"
	cp -f "${VOID_DOTCFG}" "${VOID_PKGS_DIR}/srcpkgs/linux-werkos/files/base-x86_64.config"
fi

PACKAGES=(
	"werkos-configs"
	"werkos-base"
	"werkos-security"
	"werkos-control"
	"werkos-software"
	"werkos-desktop"
	"nvbroadcast"
	"photocraft"
	"werkos-photogimp"
	"werkos-libreoffice"
	"notepadnext"
	"scx-scheds"
	"werkos-gaming"
)

if [ "${BUILD_KERNEL:-1}" = "1" ]; then
	PACKAGES+=("linux-werkos")
else
	echo "==> BUILD_KERNEL=0: skipping linux-werkos compilation."
fi

for pkg in "${PACKAGES[@]}"; do
	echo "==> Building package: ${pkg}"
	(cd "${VOID_PKGS_DIR}" && ./xbps-src -A "${ARCH}" pkg "${pkg}")
done

echo "==> Overlay repository ready at: ${VOID_PKGS_DIR}/hostdir/binpkgs"
ls -la "${VOID_PKGS_DIR}/hostdir/binpkgs" || true
