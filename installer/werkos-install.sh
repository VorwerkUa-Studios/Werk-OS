#!/usr/bin/env bash
# WerkOS Installer (LUKS2 Argon2id + Btrfs zstd + BIOS/UEFI + Labwc/Openbox)
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
	echo "ERROR: Please run werkos-install as root (sudo werkos-install)." >&2
	exit 1
fi

ANSWERS_FILE=""
if [ "${1:-}" = "--answers" ] && [ -n "${2:-}" ]; then
	ANSWERS_FILE="$2"
fi

MNT="/mnt"
INSTALL_CONFIG_FILE=""
REPO_UPSTREAM="${WERKOS_REPO_UPSTREAM:-https://repo-default.voidlinux.org/current}"
REPO_NONFREE="${WERKOS_REPO_NONFREE:-https://repo-default.voidlinux.org/current/nonfree}"
REPO_MULTILIB="${WERKOS_REPO_MULTILIB:-https://repo-default.voidlinux.org/current/multilib}"
REPO_OVERLAY="${WERKOS_REPO_OVERLAY:-}"

detect_firmware() {
	if [ -d /sys/firmware/efi ]; then
		echo "uefi"
	else
		echo "bios"
	fi
}

detect_cipher() {
	if grep -qw aes /proc/cpuinfo; then
		echo "aes-xts-plain64:512"
	else
		# Faster software crypto on older CPUs without AES-NI
		echo "xchacha12,aes-adiantum-plain64:256"
	fi
}

answer_value() {
	local key="$1"
	if [ -n "${ANSWERS_FILE}" ]; then
		python3 - "$ANSWERS_FILE" "${key}" <<'PY'
import json
import sys

with open(sys.argv[1], "r", encoding="utf-8") as source:
	answer = json.load(source)
value = answer.get(sys.argv[2], "")
print(value if value is not None else "")
PY
	fi
}

part_path() {
	local dev="$1"
	local num="$2"
	if [[ "${dev}" =~ [0-9]$ ]]; then
		echo "${dev}p${num}"
	else
		echo "${dev}${num}"
	fi
}

partition_number_by_name() {
	local name="$1"
	parted -m -s "${DISK}" unit MiB print |
		awk -F: -v wanted="${name}" '$6 == wanted { gsub(/;$/, "", $1); print $1; exit }'
}

partition_path_by_name() {
	local number
	number="$(partition_number_by_name "$1")"
	if [ -z "${number}" ]; then
		echo "ERROR: Could not find newly created partition '$1'." >&2
		exit 1
	fi
	part_path "${DISK}" "${number}"
}

cleanup() {
	set +e
	if [ -n "${ANSWERS_FILE}" ] && [ -f "${ANSWERS_FILE}" ]; then
		rm -f "${ANSWERS_FILE}"
	fi
	if [ -n "${INSTALL_CONFIG_FILE}" ]; then
		rm -f "${INSTALL_CONFIG_FILE}"
	fi
	umount -R "${MNT}" 2>/dev/null || true
	cryptsetup close werkos_crypt 2>/dev/null || true
}
trap cleanup EXIT

FIRMWARE="$(detect_firmware)"
CIPHER_SPEC="$(detect_cipher)"
CIPHER="${CIPHER_SPEC%%:*}"
KEYSIZE="${CIPHER_SPEC##*:}"
INSTALL_LAYOUT="full_disk"
EFI_PART=""

if [ -n "${ANSWERS_FILE}" ]; then
	INSTALL_LAYOUT="$(answer_value layout)"
	INSTALL_MODE="$(answer_value mode)"
	DISK="$(answer_value disk)"
	EFI_PART="$(answer_value esp)"
	DUALBOOT_FREE_START="$(answer_value range_start)"
	DUALBOOT_FREE_END="$(answer_value range_end)"
	CONFIRM="$(answer_value confirmed)"
	HOSTNAME="$(answer_value hostname)"
	USERNAME="$(answer_value username)"
	TIMEZONE="$(answer_value timezone)"
	LUKS_PASS="$(answer_value lukspass)"
	LUKS_PASS2="${LUKS_PASS}"
	USER_PASS="$(answer_value userpass)"

	case "${INSTALL_LAYOUT}" in
		full_disk|dualboot) ;;
		*) echo "ERROR: Invalid installer layout in answer file." >&2; exit 1 ;;
	esac
	case "${INSTALL_MODE}" in
		offline|online) ;;
		*) echo "ERROR: Invalid installer mode in answer file." >&2; exit 1 ;;
	esac
	if [ "${INSTALL_LAYOUT}" = "dualboot" ]; then
		if [ -z "${EFI_PART}" ] \
			|| ! [[ "${DUALBOOT_FREE_START}" =~ ^[0-9]+$ ]] \
			|| ! [[ "${DUALBOOT_FREE_END}" =~ ^[0-9]+$ ]]; then
			echo "ERROR: Dual boot answer file is missing ESP or free-range values." >&2
			exit 1
		fi
		DUALBOOT_BOOT_END="$((DUALBOOT_FREE_START + 1024))"
	fi
else

echo "=========================================="
echo " WerkOS Universal Installer (Void Linux)  "
echo "=========================================="
echo "Firmware mode : ${FIRMWARE}"
echo "LUKS2 cipher  : ${CIPHER} (${KEYSIZE}-bit)"
if [ "${FIRMWARE}" = "uefi" ]; then
	echo ""
	echo "Installation layout:"
	echo "  1) Erase the entire selected disk"
	echo "  2) Dual boot using existing unallocated space (no Windows resizing)"
	read -r -p "Choose layout [1]: " LAYOUT_CHOICE
	case "${LAYOUT_CHOICE:-1}" in
		1) INSTALL_LAYOUT="full_disk" ;;
		2) INSTALL_LAYOUT="dualboot" ;;
		*)
			echo "ERROR: Choose 1 or 2." >&2
			exit 1
			;;
	esac
else
	echo ""
	echo "Legacy BIOS mode supports full-disk installation only."
fi
echo ""
echo "Installation source:"
echo "  1) Offline (from this Live ISO - recommended, fast, no internet needed)"
echo "  2) Online  (refresh copied ISO packages via XBPS)"
read -r -p "Choose mode [1]: " INSTALL_CHOICE
INSTALL_MODE="offline"
if [ "${INSTALL_CHOICE:-1}" = "2" ] || [ "${1:-}" = "--online" ]; then
	INSTALL_MODE="online"
fi
echo "Install mode  : ${INSTALL_MODE}"
echo ""
fi
lsblk -d -p -n -o NAME,SIZE,MODEL
echo ""

if [ -z "${ANSWERS_FILE}" ]; then
	read -r -p "Target disk (e.g. /dev/nvme0n1 or /dev/sda): " DISK
fi
if [ ! -b "${DISK}" ]; then
	echo "ERROR: '${DISK}' is not a valid block device." >&2
	exit 1
fi
if [ "$(lsblk -dnro TYPE "${DISK}")" != "disk" ]; then
	echo "ERROR: Select a whole disk, not a partition or mapped device." >&2
	exit 1
fi
if [ "${INSTALL_LAYOUT}" = "dualboot" ] && [ -z "${ANSWERS_FILE}" ]; then
	if ! parted -m -s "${DISK}" print | grep -qi ':gpt:'; then
		echo "ERROR: Dual boot requires a GPT-partitioned disk." >&2
		exit 1
	fi

	echo ""
	echo "Existing partitions on ${DISK}:"
	lsblk -prno NAME,SIZE,FSTYPE,PARTTYPE,PARTLABEL "${DISK}"
	EFI_PARTS=()
	while read -r partition filesystem parttype; do
		if [ "${filesystem,,}" = "vfat" ] \
			&& [ "${parttype,,}" = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b" ]; then
			EFI_PARTS+=("${partition}")
		fi
	done < <(lsblk -nrpo NAME,FSTYPE,PARTTYPE "${DISK}")
	if [ "${#EFI_PARTS[@]}" -eq 0 ]; then
		echo "ERROR: No existing FAT EFI System Partition was found on ${DISK}." >&2
		exit 1
	fi
	if [ "${#EFI_PARTS[@]}" -eq 1 ]; then
		EFI_PART="${EFI_PARTS[0]}"
	else
		echo "Select the EFI System Partition to reuse without formatting:"
		for i in "${!EFI_PARTS[@]}"; do
			printf "  %d) %s\n" "$((i + 1))" "${EFI_PARTS[$i]}"
		done
		read -r -p "EFI partition number: " EFI_SELECTION
		if ! [[ "${EFI_SELECTION}" =~ ^[0-9]+$ ]] \
			|| [ "${EFI_SELECTION}" -lt 1 ] \
			|| [ "${EFI_SELECTION}" -gt "${#EFI_PARTS[@]}" ]; then
			echo "ERROR: Invalid EFI partition selection." >&2
			exit 1
		fi
		EFI_PART="${EFI_PARTS[$((EFI_SELECTION - 1))]}"
	fi

	FREE_SPACE_OUTPUT="$(parted -m -s "${DISK}" unit MiB print free)"
	mapfile -t FREE_RANGES < <(
		printf '%s\n' "${FREE_SPACE_OUTPUT}" | awk -F: '
			function mib(value) {
				gsub(/[^0-9.]/, "", value)
				return value + 0
			}
			tolower($5) ~ /^free/ {
				start = int(mib($2) + 0.999999)
				end = int(mib($3))
				if (end - start >= 67584)
					printf "%d %d\n", start, end
			}'
	)
	if [ "${#FREE_RANGES[@]}" -eq 0 ]; then
		echo "ERROR: No unallocated range of at least 66 GiB was found." >&2
		echo "Create unallocated space without formatting it, then run the installer again." >&2
		exit 1
	fi
	echo ""
	echo "Available unallocated ranges (WerkOS needs at least 66 GiB):"
	for i in "${!FREE_RANGES[@]}"; do
		read -r range_start range_end <<< "${FREE_RANGES[$i]}"
		printf "  %d) %d-%d MiB (%d MiB)\n" \
			"$((i + 1))" "${range_start}" "${range_end}" "$((range_end - range_start))"
	done
	read -r -p "Choose unallocated range [1]: " FREE_SELECTION
	FREE_SELECTION="${FREE_SELECTION:-1}"
	if ! [[ "${FREE_SELECTION}" =~ ^[0-9]+$ ]] \
		|| [ "${FREE_SELECTION}" -lt 1 ] \
		|| [ "${FREE_SELECTION}" -gt "${#FREE_RANGES[@]}" ]; then
		echo "ERROR: Invalid unallocated range selection." >&2
		exit 1
	fi
	read -r DUALBOOT_FREE_START DUALBOOT_FREE_END <<< "${FREE_RANGES[$((FREE_SELECTION - 1))]}"
	DUALBOOT_BOOT_END="$((DUALBOOT_FREE_START + 1024))"
fi
if lsblk -nrpo MOUNTPOINT "${DISK}" | grep -q '[^[:space:]]'; then
	echo "ERROR: The selected disk or one of its partitions is mounted. Unmount it first." >&2
	exit 1
fi

REQUIRED_COMMANDS=(
	awk
	bash
	blkid
	btrfs
	chattr
	chpasswd
	chmod
	chroot
	cp
	cryptsetup
	getent
	groupadd
	grep
	id
	ln
	lsblk
	mkdir
	mkfs.btrfs
	mount
	passwd
	parted
	rm
	rmdir
	sed
	tar
	umount
	useradd
	userdel
	xbps-alternatives
	xbps-reconfigure
)
if [ "${INSTALL_MODE}" = "online" ]; then
	REQUIRED_COMMANDS+=(xbps-install)
fi
if [ "${FIRMWARE}" = "uefi" ]; then
	REQUIRED_COMMANDS+=(bootctl mkfs.fat)
else
	REQUIRED_COMMANDS+=(grub-install grub-mkconfig mkfs.ext4)
fi
if [ "${INSTALL_LAYOUT}" = "full_disk" ]; then
	REQUIRED_COMMANDS+=(wipefs)
fi
for required_command in "${REQUIRED_COMMANDS[@]}"; do
	if ! command -v "${required_command}" >/dev/null 2>&1; then
		echo "ERROR: Required installer command is missing: ${required_command}" >&2
		exit 1
	fi
done

if [ "${INSTALL_LAYOUT}" = "full_disk" ]; then
	echo "WARNING: ALL DATA ON ${DISK} WILL BE PERMANENTLY ERASED!"
else
	echo "WARNING: Existing partitions, including ${EFI_PART}, will not be formatted."
	echo "WerkOS will create a 1 GiB boot partition and a LUKS2 root partition"
	echo "only inside the selected unallocated range. Windows partitions will not be resized."
fi
if [ -z "${ANSWERS_FILE}" ]; then
	read -r -p "Type YES to continue: " CONFIRM
fi
if [ "${CONFIRM}" != "YES" ]; then
	echo "Aborted."
	exit 1
fi

if [ -z "${ANSWERS_FILE}" ]; then
	read -r -p "Hostname [werkos]: " HOSTNAME
fi
HOSTNAME="${HOSTNAME:-werkos}"
if [ "${#HOSTNAME}" -gt 253 ] || ! [[ "${HOSTNAME}" =~ ^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$ ]]; then
	echo "ERROR: Hostname must contain valid DNS labels (letters, digits, and internal hyphens)." >&2
	exit 1
fi

if [ -z "${ANSWERS_FILE}" ]; then
	read -r -p "Username [gamer]: " USERNAME
fi
USERNAME="${USERNAME:-gamer}"
if [ "${#USERNAME}" -gt 32 ] || ! [[ "${USERNAME}" =~ ^[a-z_][a-z0-9_-]*$ ]]; then
	echo "ERROR: Username must start with a lowercase letter or underscore and use only lowercase letters, digits, '_' or '-'."
	exit 1
fi

if [ -z "${ANSWERS_FILE}" ]; then
	read -r -p "Timezone [Europe/Kyiv]: " TIMEZONE
fi
TIMEZONE="${TIMEZONE:-Europe/Kyiv}"
if [[ "${TIMEZONE}" = /* || "${TIMEZONE}" = *..* ]] || [ ! -f "/usr/share/zoneinfo/${TIMEZONE}" ]; then
	echo "ERROR: Select a valid timezone from /usr/share/zoneinfo." >&2
	exit 1
fi

if [ -z "${ANSWERS_FILE}" ]; then
	read -r -s -p "LUKS2 disk encryption passphrase: " LUKS_PASS
	echo ""
	read -r -s -p "Confirm LUKS2 passphrase: " LUKS_PASS2
	echo ""
fi
if [ -z "${LUKS_PASS}" ] || [ "${LUKS_PASS}" != "${LUKS_PASS2}" ]; then
	echo "ERROR: Passphrases do not match or are empty." >&2
	exit 1
fi

if [ -z "${ANSWERS_FILE}" ]; then
	read -r -s -p "User password for '${USERNAME}': " USER_PASS
	echo ""
fi
if [ -z "${USER_PASS}" ]; then
	echo "ERROR: User password cannot be empty." >&2
	exit 1
fi

echo "==> Partitioning ${DISK} (${FIRMWARE})..."
if [ "${INSTALL_LAYOUT}" = "full_disk" ]; then
	wipefs -af "${DISK}"
	parted -s "${DISK}" mklabel gpt
	if [ "${FIRMWARE}" = "uefi" ]; then
		parted -s "${DISK}" mkpart WERKOS_ESP fat32 1MiB 513MiB
		parted -s "${DISK}" set 1 esp on
		parted -s "${DISK}" mkpart WERKOS_BOOT fat32 513MiB 1537MiB
		parted -s "${DISK}" set 2 bls_boot on
		parted -s "${DISK}" mkpart WERKOS_ROOT 1537MiB 100%
		EFI_PART="$(part_path "${DISK}" 1)"
		BOOT_PART="$(part_path "${DISK}" 2)"
		CRYPT_PART="$(part_path "${DISK}" 3)"
		mkfs.fat -F32 -n WERKOS_EFI "${EFI_PART}"
		mkfs.fat -F32 -n WERKOS_BOOT "${BOOT_PART}"
	else
		parted -s "${DISK}" mkpart BIOSBOOT 1MiB 3MiB
		parted -s "${DISK}" set 1 bios_grub on
		parted -s "${DISK}" mkpart BOOT ext4 3MiB 1027MiB
		parted -s "${DISK}" mkpart WERKOS 1027MiB 100%
		BOOT_PART="$(part_path "${DISK}" 2)"
		CRYPT_PART="$(part_path "${DISK}" 3)"
		mkfs.ext4 -F -L WERKOS_BOOT "${BOOT_PART}"
	fi
else
	parted -s "${DISK}" unit MiB mkpart WERKOS_BOOT fat32 \
		"${DUALBOOT_FREE_START}MiB" "${DUALBOOT_BOOT_END}MiB"
	BOOT_PART_NUMBER="$(partition_number_by_name WERKOS_BOOT)"
	if [ -z "${BOOT_PART_NUMBER}" ]; then
		echo "ERROR: Could not identify the new /boot partition." >&2
		exit 1
	fi
	parted -s "${DISK}" set "${BOOT_PART_NUMBER}" bls_boot on
	parted -s "${DISK}" unit MiB mkpart WERKOS_ROOT ext4 \
		"${DUALBOOT_BOOT_END}MiB" "${DUALBOOT_FREE_END}MiB"
	BOOT_PART="$(partition_path_by_name WERKOS_BOOT)"
	CRYPT_PART="$(partition_path_by_name WERKOS_ROOT)"
	mkfs.fat -F32 -n WERKOS_BOOT "${BOOT_PART}"
fi

echo "==> Formatting LUKS2 container on ${CRYPT_PART}..."
printf '%s' "${LUKS_PASS}" | cryptsetup luksFormat \
	--type luks2 \
	--pbkdf argon2id \
	--cipher "${CIPHER}" \
	--key-size "${KEYSIZE}" \
	--hash sha256 \
	--batch-mode \
	--key-file - \
	"${CRYPT_PART}"

printf '%s' "${LUKS_PASS}" | cryptsetup open --key-file - "${CRYPT_PART}" werkos_crypt

echo "==> Creating Btrfs filesystem and subvolumes..."
mkfs.btrfs -f -L WERKOS_ROOT /dev/mapper/werkos_crypt
mount /dev/mapper/werkos_crypt "${MNT}"

btrfs subvolume create "${MNT}/@"
btrfs subvolume create "${MNT}/@home"
btrfs subvolume create "${MNT}/@games"
btrfs subvolume create "${MNT}/@snapshots"
btrfs subvolume create "${MNT}/@var_log"
# Disable CoW on @games to prevent fragmentation of large game archives
chattr +C "${MNT}/@games"
umount "${MNT}"

BTRFS_OPTS="rw,noatime,compress=zstd:3,discard=async,space_cache=v2"
mount -o "${BTRFS_OPTS},subvol=@" /dev/mapper/werkos_crypt "${MNT}"
mkdir -p "${MNT}/home" "${MNT}/var/lib/games" "${MNT}/.snapshots" "${MNT}/var/log" "${MNT}/boot"
mount -o "${BTRFS_OPTS},subvol=@home" /dev/mapper/werkos_crypt "${MNT}/home"
mount -o "rw,noatime,nodatacow,discard=async,space_cache=v2,subvol=@games" /dev/mapper/werkos_crypt "${MNT}/var/lib/games"
mount -o "${BTRFS_OPTS},subvol=@snapshots" /dev/mapper/werkos_crypt "${MNT}/.snapshots"
mount -o "${BTRFS_OPTS},subvol=@var_log" /dev/mapper/werkos_crypt "${MNT}/var/log"

mount "${BOOT_PART}" "${MNT}/boot"
if [ "${FIRMWARE}" = "uefi" ]; then
	mkdir -p "${MNT}/boot/efi"
	mount "${EFI_PART}" "${MNT}/boot/efi"
fi

echo "==> Copying live WerkOS system into ${MNT}..."
tar --one-file-system --xattrs --acls -C / -cpf - \
	--exclude='./dev/*' \
	--exclude='./proc/*' \
	--exclude='./sys/*' \
	--exclude='./run/*' \
	--exclude='./tmp/*' \
	--exclude='./mnt/*' \
	--exclude='./media/*' \
	--exclude='./boot/efi/*' \
	--exclude='./var/tmp/*' \
	--exclude='./var/cache/xbps/*' \
	--exclude='./lost+found' \
	. | tar --xattrs --acls -C "${MNT}" -xpf -
mkdir -p "${MNT}/dev" "${MNT}/proc" "${MNT}/sys" "${MNT}/run" "${MNT}/tmp" "${MNT}/mnt"
chmod 1777 "${MNT}/tmp"

if [ "${INSTALL_MODE}" = "online" ]; then
	echo "==> Refreshing installed packages from the online repositories..."
	mkdir -p "${MNT}/var/db/xbps/keys"
	cp /var/db/xbps/keys/* "${MNT}/var/db/xbps/keys/" 2>/dev/null || true

	REPO_ARGS=(-R "${REPO_UPSTREAM}" -R "${REPO_NONFREE}" -R "${REPO_MULTILIB}")
	if [ -n "${REPO_OVERLAY}" ]; then
		REPO_ARGS=(-R "${REPO_OVERLAY}" "${REPO_ARGS[@]}")
	fi

	XBPS_ARCH=x86_64 xbps-install -Suy -r "${MNT}" "${REPO_ARGS[@]}" xbps
	XBPS_ARCH=x86_64 xbps-install -Suy -r "${MNT}" "${REPO_ARGS[@]}"
fi

CRYPT_UUID="$(blkid -s UUID -o value "${CRYPT_PART}")"
ROOT_UUID="$(blkid -s UUID -o value /dev/mapper/werkos_crypt)"

echo "==> Writing /etc/fstab and /etc/crypttab..."
cat > "${MNT}/etc/crypttab" <<EOF
werkos_crypt UUID=${CRYPT_UUID} none luks,discard
EOF

cat > "${MNT}/etc/fstab" <<EOF
UUID=${ROOT_UUID} /              btrfs ${BTRFS_OPTS},subvol=@         0 0
UUID=${ROOT_UUID} /home          btrfs ${BTRFS_OPTS},subvol=@home     0 0
UUID=${ROOT_UUID} /var/lib/games btrfs rw,noatime,nodatacow,discard=async,space_cache=v2,subvol=@games 0 0
UUID=${ROOT_UUID} /.snapshots    btrfs ${BTRFS_OPTS},subvol=@snapshots 0 0
UUID=${ROOT_UUID} /var/log       btrfs ${BTRFS_OPTS},subvol=@var_log  0 0
tmpfs             /tmp           tmpfs defaults,noatime,nodev,nosuid,mode=1777 0 0
EOF

BOOT_UUID="$(blkid -s UUID -o value "${BOOT_PART}")"
BOOT_FSTYPE="ext4"
BOOT_FSCK_PASS="2"
if [ "${FIRMWARE}" = "uefi" ]; then
	BOOT_FSTYPE="vfat"
	BOOT_FSCK_PASS="0"
fi
echo "UUID=${BOOT_UUID} /boot ${BOOT_FSTYPE} defaults,noatime 0 ${BOOT_FSCK_PASS}" >> "${MNT}/etc/fstab"
if [ "${FIRMWARE}" = "uefi" ]; then
	EFI_UUID="$(blkid -s UUID -o value "${EFI_PART}")"
	echo "UUID=${EFI_UUID} /boot/efi vfat defaults,noatime 0 2" >> "${MNT}/etc/fstab"
fi

echo "==> Configuring system inside chroot..."
mount --rbind /sys "${MNT}/sys" && mount --make-rslave "${MNT}/sys"
mount --rbind /dev "${MNT}/dev" && mount --make-rslave "${MNT}/dev"
mount --rbind /proc "${MNT}/proc" && mount --make-rslave "${MNT}/proc"

INSTALL_CONFIG_FILE="${MNT}/root/.werkos-install-config"
(umask 077; mkdir -p "${MNT}/root")
(umask 077; printf '%s\0' "${HOSTNAME}" "${TIMEZONE}" "${USERNAME}" "${USER_PASS}" "${CRYPT_UUID}" "${ROOT_UUID}" > "${INSTALL_CONFIG_FILE}")
chmod 600 "${INSTALL_CONFIG_FILE}"

chroot "${MNT}" /bin/bash -euo pipefail -s -- <<'CHROOT_EOF'
exec 3</root/.werkos-install-config
IFS= read -r -d '' HOSTNAME <&3
IFS= read -r -d '' TIMEZONE <&3
IFS= read -r -d '' USERNAME <&3
IFS= read -r -d '' USER_PASS <&3
IFS= read -r -d '' CRYPT_UUID <&3
IFS= read -r -d '' ROOT_UUID <&3
exec 3<&-
rm -f /root/.werkos-install-config

printf '%s\n' "${HOSTNAME}" > /etc/hostname
ln -sf "/usr/share/zoneinfo/${TIMEZONE}" /etc/localtime

# Remove live-session user and live-only overrides when installed offline
if id anon >/dev/null 2>&1; then
	userdel -r anon 2>/dev/null || true
fi
rm -f /etc/sudoers.d/99-void-live /etc/sudoers.d/void-live /etc/ssh/ssh_host_*
rm -f /etc/runit/runsvdir/default/agetty-autologin*
if command -v dbus-uuidgen >/dev/null 2>&1; then
	rm -f /etc/machine-id
	dbus-uuidgen --ensure=/etc/machine-id
fi

getent group network >/dev/null || groupadd -r network
useradd -m -G wheel,video,audio,input,storage,seatd,bluetooth,network -s /bin/bash "${USERNAME}"
printf '%s:%s\n' "${USERNAME}" "${USER_PASS}" | chpasswd
passwd -l root

# Allow wheel sudo access
sed -i 's/^# %wheel ALL=(ALL:ALL) ALL/%wheel ALL=(ALL:ALL) ALL/' /etc/sudoers

# Enable core WerkOS runit services
for svc in NetworkManager dbus elogind seatd greetd nftables dnscrypt-proxy earlyoom bluetoothd power-profiles-daemon werkos-zram werkos-scx chronyd; do
	if [ -d "/etc/sv/\${svc}" ]; then
		ln -sf "/etc/sv/\${svc}" "/etc/runit/runsvdir/default/\${svc}"
	fi
done

# Configure greetd with both Wayland (Labwc) and X11 fallback (Openbox) sessions
mkdir -p /etc/greetd
cat > /etc/greetd/config.toml <<GREETD
[terminal]
vt = 7

[default_session]
command = "tuigreet --time --remember --remember-session --sessions /usr/share/wayland-sessions:/usr/share/xsessions"
user = "_greeter"
GREETD

if [ "${FIRMWARE}" = "uefi" ]; then
	# UKIs carry the kernel command line, so the dracut hook must use the
	# selected LUKS root and keep bundles on the XBOOTLDR partition at /boot.
	cat > /etc/default/dracut-uefi-hook <<EOF
KERNEL_CMDLINE="rd.luks.uuid=${CRYPT_UUID} root=UUID=${ROOT_UUID} rootfstype=btrfs rootflags=subvol=@ rw lsm=landlock,lockdown,yama,integrity,apparmor,bpf apparmor=1 security=apparmor zswap.enabled=0 quiet"
UEFI_BUNDLE_DIR="boot/EFI/Linux"
EOF
	cat > /etc/default/systemd-boot <<'EOF'
SYSTEMD_BOOT_DISABLE=1
EOF
	mkdir -p /boot/EFI/Linux
	xbps-alternatives -s dracut-uefi
	xbps-reconfigure -fa
	bootctl --esp-path=/boot/efi --boot-path=/boot install
else
	# BIOS keeps using GRUB with an unencrypted /boot.
	sed -i "s|^GRUB_CMDLINE_LINUX_DEFAULT=.*|GRUB_CMDLINE_LINUX_DEFAULT=\"rd.luks.uuid=${CRYPT_UUID} rd.auto=1 lsm=landlock,lockdown,yama,integrity,apparmor,bpf apparmor=1 security=apparmor zswap.enabled=0 quiet\"|" /etc/default/grub
	grub-install --target=i386-pc --recheck "${DISK}"
	xbps-reconfigure -fa
	grub-mkconfig -o /boot/grub/grub.cfg
fi

CHROOT_EOF

echo ""
echo "=========================================="
echo " WerkOS installation complete!"
echo " Reboot and remove the live USB."
if [ "${FIRMWARE}" = "uefi" ]; then
	echo " UEFI boot: systemd-boot + UKI; Windows entries on the reused ESP are preserved."
	echo " Secure Boot stays disabled until you manually enroll keys."
	echo " Back up existing firmware keys before changing them. Then:"
	echo "   sudo sbctl create-keys"
	echo "   sudo sbctl sign -s /boot/efi/EFI/systemd/systemd-bootx64.efi"
	echo "   for uki in /boot/EFI/Linux/*.efi; do sudo sbctl sign -s \"\$uki\"; done"
	echo "   sudo sbctl enroll-keys --microsoft --firmware-builtin"
	echo " Custom OEM keys may not be included automatically; check your firmware vendor's recovery procedure."
fi
echo "=========================================="
