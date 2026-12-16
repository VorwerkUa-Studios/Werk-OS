# WerkOS installation guide

**Українська версія:** [INSTALL.uk.md](./INSTALL.uk.md)

This guide describes installing WerkOS from the official Live ISO on UEFI or BIOS hardware.

## 1. Prepare the Ventoy USB

1. On an existing Windows or Linux computer, install Ventoy 1.1 or newer on a USB flash drive.
2. Use an USB flash drive with at least 8 GiB of free space.
3. Leave the Ventoy partition as-is: Ventoy will present ISO files as bootable images.
4. Copy the downloaded ISO into the Ventoy partition, for example:

```text
V:\werkos-universal-x86_64-YYYYMMDD.iso
```

5. Copy the matching `.sha256` file beside the ISO.
6. Safely eject the USB drive.
7. Reboot the target computer and open firmware boot selection:
   - UEFI: choose the USB in UEFI mode.
   - BIOS/Legacy: choose the USB in BIOS/Legacy mode.
8. In Ventoy, select the WerkOS ISO and choose **Normal Boot**.

Do not extract the ISO to the USB. You only need to copy the ISO file onto Ventoy.

Before installation, download the matching ISO and SHA256 file from a successful GitHub Actions build:

```text
WerkOS GitHub repository -> Actions -> Build WerkOS Overlay & Live ISO
-> selected successful run -> Artifacts -> werkos-artifacts
```

## 2. Verify the ISO

On Linux:

```sh
sha256sum -c werkos-universal-x86_64-YYYYMMDD.iso.sha256
```

On Windows PowerShell:

```powershell
Get-FileHash .\werkos-universal-x86_64-YYYYMMDD.iso -Algorithm SHA256
```

Compare the reported SHA-256 value with the `.sha256` file.

Do not install or boot if the checksum does not match.

## 3. Before installation

Make sure the target computer has:

- minimum 66 GiB of storage for dual boot
- a supported 64-bit CPU
- a usable keyboard and display
- a backup of all important files
- at least one successful network connection if using online package refresh

For a laptop, keep AC power connected during installation.

Choose whether to run a full disk installation or dual boot:

- Full disk installation permanently erases the selected disk.
- Dual boot requires existing unallocated disk space of at least 66 GiB.
- WerkOS does not resize NTFS or remove Windows partitions.
- Back up personal files before either mode.
- For UEFI, identify the existing Windows EFI System Partition.
- For BIOS, the installer creates a BIOS Boot partition and GRUB boot files.

WerkOS requires:

- `x86_64` CPU
- UEFI or BIOS firmware
- enough RAM for the Live ISO and installer
- a wired or workable wireless connection for online package refresh

## 4. Start the installer

After the Live ISO boots:

Open **Встановлення WerkOS** from the application menu.

The graphical installer asks for:

- full disk or dual boot
- install source: offline or online
- target disk
- existing EFI partition for dual boot
- unallocated 66 GiB+ range for dual boot
- hostname
- username
- timezone
- LUKS2 passphrase and confirmation
- user password

The GUI validates fields before it starts. Full disk installation requires a separate final confirmation.

The command-line fallback remains available:

```sh
sudo werkos-install
```

Answer with care. Full disk installation and the final destructive confirmation permanently erase the selected disk.

UEFI installation creates:

- 512 MiB FAT32 EFI System Partition for reuse or creation
- 1 GiB FAT32 `/boot` XBOOTLDR partition
- LUKS2 Btrfs root

BIOS installation creates:

- 2 MiB BIOS Boot partition
- 1 GiB ext4 `/boot`
- LUKS2 Btrfs root

The root layout is:

```text
@           /
@home       /home
@games      /var/lib/games
@snapshots  /.snapshots
@var_log    /var/log
```

## 5. First boot

After installation:

1. Remove or eject the USB.
2. Reboot.
3. In firmware boot selection, choose WerkOS on UEFI or GRUB on BIOS.
4. Unlock the LUKS2 disk with your passphrase.
5. Sign in with the created username.

Open **WerkOS Control Center** for gaming, monitoring, privacy, protection, snapshots, and RGB controls. Open **WerkOS Software** from the applications menu to search for and install Firefox, Steam, Discord, Telegram, VLC, GIMP, and LibreOffice. Wine (with Winetricks, Gecko, and Mono) and Bottles are pinned as recommended Windows-compatibility options.

Flathub applications install for the current user without administrator access. Native XBPS packages are used for Firefox, Steam, Discord, Telegram, VLC, Xarchiver, GIMP, LibreOffice, and Visual Studio Code; they run outside the Flatpak sandbox. Notepad Next is available as a Flatpak application for lightweight text and code editing. Wine is installed system-wide from configured XBPS repositories and requires administrator authentication. Bottles, Flatseal, and Notepad Next install for the current user from Flathub. WerkOS Software includes tabs for installation, removal of optional applications, and Flatpak permission management through Flatseal. Review publishers before installation. Wine does not run every Windows application: kernel drivers, some DRM, and many anti-cheat systems may not work. The catalog is data-driven in `configs/software/apps.json`.

The **Lighting** tab includes a system accent color wheel. It updates GTK,
Waybar, Fuzzel, Mako, Foot, Tint2, Openbox/Labwc decorations, and window
selection highlights. The selected accent is saved in the user profile.

## 6. Enable Secure Boot

Keep Secure Boot disabled during the first boot and initial system updates. Before
enrollment, make a firmware recovery plan and confirm that Windows Boot Manager
and other OS entries can be restored if keys reject a boot image.

To configure WerkOS Secure Boot:

```sh
sudo sbctl create-keys
sudo sbctl sign -s /boot/efi/EFI/systemd/systemd-bootx64.efi

for uki in /boot/EFI/Linux/*.efi; do
    [ -f "$uki" ] || continue
    sudo sbctl sign -s "$uki"
done

sudo werkos-secureboot configure-dkms
sudo sbctl status
```

Verify that:

- systemd-boot is signed
- every existing UKI in `/boot/EFI/Linux/` is signed
- DKMS signing keys point to `/var/lib/sbctl/keys/db`
- the system still boots before changing firmware keys

Enroll the keys from firmware Setup Mode or from the signed environment:

```sh
sudo sbctl enroll-keys --microsoft --firmware-builtin
```

`--microsoft` preserves trust for signed Microsoft/Windows boot components.
`--firmware-builtin` includes keys already built into the firmware. OEM firmware
may reject a custom policy or require a documented restore procedure.

After key enrollment:

1. Rebuild or reinstall existing DKMS modules.
2. Reboot once with Secure Boot still disabled and check `/boot/EFI/Linux/`.
3. Run `sudo werkos-secureboot refresh` after kernel or UKI updates.
4. Enable Secure Boot in firmware Setup.
5. Select WerkOS/systemd-boot and verify that it starts.

If Secure Boot blocks boot, disable it temporarily in firmware, verify signatures
with `sbctl verify`, and sign the missing bootloader or UKI again.

Do not remove firmware keys or clear all firmware keys unless you have a tested
Windows/WerkOS recovery USB.

## 7. Optional NVIDIA setup

WerkOS does not install proprietary NVIDIA packages or NVIDIA Broadcast automatically.

For a standard proprietary NVIDIA driver:

```sh
xbps-install -S
xbps-install -Syu nvidia
sudo reboot
```

If the hardware or firmware requires DKMS or a matching proprietary branch, use the version supplied by Void repositories and verify Secure Boot signing before reboot.

For opt-in multimedia compatibility dependencies:

```sh
sudo werkos-multimedia-setup
```

This adds the multimedia stack but does not install NVIDIA Broadcast, OpenRGB profiles, or proprietary NVIDIA components.

## 8. Updating and rollback

WerkOS checks configured Void repositories every six hours while a desktop session is running. It only displays a notification; updates are not installed automatically. Use the Control Center update button or the command below to install them after administrator authentication.

Create or update with:

```sh
sudo werkos-update
```

The update command creates a Btrfs snapshot and `/boot` backup first, then synchronizes both Void repositories and the signed WerkOS XBPS repository. ISO builds remain bootstrap and release-test artifacts; they are not required for subsequent package updates. The WerkOS repository publishes only signed XBPS packages and is pinned in `/etc/xbps.d/10-werkos.conf`. A daily GitHub workflow tracks stable releases for `linux-werkos` and `scx-scheds` and changes to pinned Void build sources. A weekly digest collects kernel CVE announcements, `sched-ext/scx` discussions, and Void news for human review; these posts are signals, not automatically verified vulnerabilities, and no updates are installed.

Snapshots are available in:

```sh
sudo werkos-snapshot create
sudo werkos-snapshot list
sudo werkos-snapshot prune 10
```

Offline rollback restores only the system root and `/boot`, preserving `/home` and `/var/lib/games`.

