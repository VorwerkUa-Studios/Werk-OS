# WerkOS installation guide

## 1. Prepare the Ventoy USB

1. On an existing Windows or Linux computer, install Ventoy on a USB flash drive.
2. Leave enough free space on the USB for the WerkOS ISO.
3. Copy the `werkos-universal-x86_64-YYYYMMDD.iso` file to the Ventoy partition.
4. Copy the matching `.sha256` file beside the ISO if you plan to verify it.
5. Reboot the target computer and open firmware boot selection:
   - UEFI: choose the USB in UEFI mode.
   - BIOS/Legacy: choose the USB in BIOS/Legacy mode.
6. In Ventoy, select the WerkOS ISO and choose normal boot.

Do not extract the ISO to the USB. You only need to copy the ISO file onto Ventoy.

Before installation, download the matching ISO and SHA256 file from the GitHub Actions artifact for the successful build:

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

## 3. Before installation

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

Open **Встановлення WerkOS** from the application menu. You can also open the CLI installer:

```sh
sudo werkos-install
```

The installer asks for:

- firmware mode
- full disk or dual boot
- disk and optional existing ESP
- hostname
- username
- timezone
- LUKS2 passphrase
- user password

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

Open **WerkOS Control Center** for gaming, monitoring, privacy, protection, snapshots, and RGB controls.

## 6. Optional NVIDIA setup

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

## 7. Updating and rollback

Create or update with:

```sh
sudo werkos-update
```

Snapshots are available in:

```sh
sudo werkos-snapshot create
sudo werkos-snapshot list
sudo werkos-snapshot prune 10
```

Offline rollback restores only the system root and `/boot`, preserving `/home` and `/var/lib/games`.

