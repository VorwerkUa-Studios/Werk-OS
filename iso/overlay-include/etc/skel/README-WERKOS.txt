Welcome to WerkOS (Void Linux Gaming & Security Edition)!

Live session:
  - The desktop starts automatically as the anonymous live user.
  - A login screen is shown only after explicitly logging out.
  - If booted from Ventoy, system logs are saved to WerkOS-logs on the Ventoy
    data partition. The rotating logs are capped at about 1.8 GiB total.
  - If the Ventoy partition is not available or writable, logs stay temporary
    for this session and a notice is shown on the console.

Quick Start in Live Session:
  1. Open a terminal: Super + Enter
  2. Launch apps:     Super + D
  3. Install WerkOS:  open "Встановлення WerkOS" or run sudo werkos-install

Features enabled:
  - Labwc (Wayland default) + Openbox (X11 fallback for legacy GPUs)
  - LUKS2 (Argon2id) + Btrfs (zstd:3 + @games nodatacow) + ZRAM
  - AppArmor + Landlock + nftables + dnscrypt-proxy + optional sbctl Secure Boot
