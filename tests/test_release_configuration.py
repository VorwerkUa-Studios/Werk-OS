import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReleaseConfigurationTests(unittest.TestCase):
    def test_live_iso_shows_login_details_and_persists_bounded_logs_to_ventoy(self):
        profile = (ROOT / "iso" / "profiles" / "werkos-universal.conf").read_text(
            encoding="utf-8"
        )
        self.assertIn("nvme_core.io_timeout=30", profile)
        build_iso = (ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
        self.assertIn('KERNEL_SELECTION="linux"', build_iso)
        self.assertIn('KERNEL_SELECTION="linux-werkos"', build_iso)
        self.assertIn('-v "${KERNEL_SELECTION}"', build_iso)
        live_log_run = (
            ROOT
            / "iso"
            / "overlay-include"
            / "etc"
            / "sv"
            / "werkos-live-logs"
            / "run"
        ).read_text(encoding="utf-8")
        greetd = (ROOT / "iso" / "live-config" / "greetd.toml").read_text(
            encoding="utf-8"
        )
        log_run = (
            ROOT
            / "iso"
            / "overlay-include"
            / "etc"
            / "sv"
            / "socklog-unix"
            / "log"
            / "run"
        ).read_text(encoding="utf-8")
        kernel_log_run = (
            ROOT / "iso" / "overlay-include" / "etc" / "sv" / "nanoklogd" / "run"
        ).read_text(encoding="utf-8")
        readme = (
            ROOT / "iso" / "overlay-include" / "etc" / "skel" / "README-WERKOS.txt"
        ).read_text(encoding="utf-8")

        self.assertIn("socklog-void", profile)
        self.assertIn("socklog-unix nanoklogd", build_iso)
        self.assertIn("werkos-live-logs", build_iso)
        self.assertIn("dmesg --follow --ctime --color never", live_log_run)
        self.assertIn("WerkOS-logs", live_log_run)
        self.assertIn("iso/live-config/greetd.toml", build_iso)
        self.assertNotIn("--issue", greetd)
        self.assertIn("[initial_session]", greetd)
        self.assertIn(
            'command = "/usr/bin/env dbus-run-session -- '
            '/usr/bin/werkos-labwc-session"',
            greetd,
        )
        self.assertIn('user = "anon"', greetd)
        self.assertIn("/dev/mapper/VentoyPart", log_run)
        self.assertIn("/dev/disk/by-label/Ventoy", log_run)
        self.assertIn("find_usb_ntfs_partition", log_run)
        self.assertIn('awk -v disk="${disk_name}"', log_run)
        self.assertIn("mount --bind", log_run)
        self.assertIn("svlogd -ttt -s 10485760 -n 12", log_run)
        self.assertIn("[ ! -S /dev/log ]", kernel_log_run)
        self.assertIn("about 1.8 GiB", readme)

    def test_notepadnext_uses_native_xbps_source_package(self):
        template = (
            ROOT / "overlay" / "srcpkgs" / "notepadnext" / "template"
        ).read_text(encoding="utf-8")
        catalog = json.loads(
            (ROOT / "configs" / "software" / "apps.json").read_text(encoding="utf-8")
        )
        entry = next(app for app in catalog["apps"] if app["id"] == "notepadnext")
        overlay = (ROOT / "iso" / "build-overlay.sh").read_text(encoding="utf-8")
        self.assertEqual(entry["source"], "xbps")
        self.assertEqual(entry["packages"], ["notepadnext"])
        self.assertIn("1ea6bf01862b545d58a6400369e0815d80bed07c11931d804985d1bd49f11249", template)
        self.assertIn("qt6-base-devel", template)
        self.assertIn("qt6-base-private-devel", template)
        self.assertIn("qt6-qt5compat-devel", template)
        self.assertIn("qt6-qt5compat", template)
        self.assertIn("git", template)
        self.assertIn(
            "sed -i '/^set(LINUXDEPLOY /,/^list(APPEND APPIMAGE_ENV_VARS QMAKE=/d' "
            "cmake/PackagingLinux.cmake",
            template,
        )
        self.assertIn(
            "sed -i '/^add_custom_target(download_linuxdeploy$/,/^)/d; "
            "/^add_custom_target(appimage$/,/^)/d' cmake/PackagingLinux.cmake",
            template,
        )
        self.assertIn('"notepadnext"', overlay)
    def test_devices_manager_has_windows_actions(self):
        devices = (ROOT / "configs" / "bin" / "werkos-devices").read_text(encoding="utf-8")
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-control" / "template").read_text(
            encoding="utf-8"
        )
        self.assertIn("Властивості", devices)
        self.assertIn("Оновити драйвери", devices)
        self.assertIn("Безпечне від’єднання", devices)
        self.assertIn("udevadm", devices)
        self.assertIn("udisksctl", devices)
        self.assertIn("Відеокарти та графічні контролери", devices)
        self.assertIn("Мережеві пристрої", devices)
        self.assertIn("Аудіопристрої", devices)
        self.assertIn("pciutils", template)
        self.assertIn("usbutils", template)
        self.assertIn("udisks2", template)
    def test_admin_utilities_are_integrated(self):
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-control" / "template").read_text(
            encoding="utf-8"
        )
        waybar = (ROOT / "configs" / "desktop" / "waybar" / "config.jsonc").read_text(
            encoding="utf-8"
        )
        panel = (ROOT / "configs" / "bin" / "werkos-panel-manager").read_text(
            encoding="utf-8"
        )
        self.assertNotIn('Gtk.Label(label="Навантаження")', control)
        for name in ("werkos-task-manager", "werkos-devices", "werkos-search"):
            self.assertIn(name, template)
        self.assertIn("custom/search", waybar)
        self.assertIn("custom/search", panel)
    def test_photogimp_is_packaged_and_applied_at_desktop_start(self):
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-photogimp" / "template").read_text(
            encoding="utf-8"
        )
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        self.assertIn("PhotoGIMP-linux.zip", template)
        self.assertIn("werkos-photogimp-apply", template)
        self.assertIn("PhotoGIMP-backup-", template)
        self.assertIn("werkos-photogimp-apply", labwc)
        self.assertIn("werkos-photogimp-apply", openbox)
        self.assertIn("find \"${wrksrc}\"", template)
    def test_waybar_panel_manager_supports_drag_and_hidden_modules(self):
        manager = (ROOT / "configs" / "bin" / "werkos-panel-manager").read_text(encoding="utf-8")
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-control" / "template").read_text(
            encoding="utf-8"
        )
        desktop = (ROOT / "configs" / "desktop" / "applications" / "werkos-panel.desktop").read_text(
            encoding="utf-8"
        )
        config = (ROOT / "configs" / "desktop" / "waybar" / "config.jsonc").read_text(
            encoding="utf-8"
        )
        self.assertIn("drag-data-received", manager)
        self.assertIn("Приховані", manager)
        self.assertIn("werkos-panel-manager", template)
        self.assertIn("Exec=werkos-panel-manager", desktop)
        self.assertIn("on-click-right", config)
    def test_system_accent_is_available_in_control_center(self):
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        helper = (ROOT / "configs" / "bin" / "werkos-control-system").read_text(encoding="utf-8")
        self.assertIn('"ACCENT": "#f5b027"', control)
        self.assertIn("apply_system_accent", control)
        self.assertIn("apply_live_accent", control)
        self.assertIn("Акцент усієї системи", control)
        self.assertIn("def set_accent", helper)
        self.assertIn('elif key == "accent"', helper)

    def test_graphical_installer_is_packaged_and_can_pass_answers(self):
        gui = (ROOT / "configs" / "bin" / "werkos-install-gui").read_text(encoding="utf-8")
        installer = (ROOT / "installer" / "werkos-install.sh").read_text(encoding="utf-8")
        desktop = (ROOT / "configs" / "desktop" / "applications" / "werkos-installer.desktop").read_text(
            encoding="utf-8"
        )
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-control" / "template").read_text(
            encoding="utf-8"
        )
        self.assertIn('--answers', installer)
        self.assertIn('ANSWERS_FILE', installer)
        self.assertIn('werkos-install-gui', template)
        self.assertIn('Exec=werkos-install-gui', desktop)
        self.assertIn('werkos-install', gui)

    def test_installation_guide_covers_ventoy_and_full_install_flow(self):
        guide = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        ukrainian_guide = (ROOT / "INSTALL.uk.md").read_text(encoding="utf-8")
        self.assertIn("Ventoy USB", guide)
        self.assertIn("sha256sum", guide)
        self.assertIn("sudo werkos-install", guide)
        self.assertIn("66 GiB", guide)
        self.assertIn("werkos-multimedia-setup", guide)
        self.assertIn("Enable Secure Boot", guide)
        self.assertIn("sbctl create-keys", guide)
        self.assertIn("werkos-secureboot configure-dkms", guide)
        self.assertIn("Посібник із встановлення WerkOS", ukrainian_guide)
        self.assertIn("Встановлення WerkOS", ukrainian_guide)
        self.assertIn("Увімкнення Secure Boot", ukrainian_guide)

    def test_build_workflow_uses_immutable_build_inputs(self):
        workflow = (ROOT / ".github" / "workflows" / "build-packages-and-iso.yml").read_text(
            encoding="utf-8"
        )
        pins = (ROOT / "iso" / "upstream-pins.sh").read_text(encoding="utf-8")
        overlay = (ROOT / "iso" / "build-overlay.sh").read_text(encoding="utf-8")
        build_iso = (ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
        self.assertIn("void-glibc-full@sha256:", workflow)
        self.assertNotIn("xbps-install -Syu", workflow)
        self.assertIn("actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", workflow)
        self.assertIn("actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02", workflow)
        self.assertIn("name: werkos-iso", workflow)
        self.assertIn("name: werkos-packages", workflow)
        self.assertNotIn("actions/cache", workflow)
        self.assertNotIn("kernel-artifact", workflow)
        self.assertIn("VOID_PACKAGES_COMMIT=", pins)
        self.assertIn("VOID_MKLIVE_COMMIT=", pins)
        self.assertIn("checkout_pinned_repository", overlay)
        self.assertIn("checkout_pinned_repository", build_iso)
        self.assertIn('description: "Build and upload a Live ISO"', workflow)
        self.assertIn('github.event.inputs.build_iso == \'true\'', workflow)

    def test_custom_kernel_is_selected_and_live_squashfs_is_direct(self):
        build_iso = (ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
        self.assertNotIn('KERNEL_ARG=', build_iso)
        self.assertIn('-p "${PKGS}"', build_iso)
        self.assertIn('-g "linux"', build_iso)
        self.assertIn('KERNEL_SELECTION="linux"', build_iso)
        self.assertIn('KERNEL_SELECTION="linux-werkos"', build_iso)
        self.assertIn('-v "${KERNEL_SELECTION}"', build_iso)
        self.assertIn("linux-werkos", build_iso)
        self.assertIn("mksquashfs \"$ROOTFS\"", build_iso)

    def test_iso_kernel_package_check_matches_xbps_filename(self):
        build_iso = (ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
        self.assertIn(
            'ls "${LOCAL_REPO}"/linux-werkos-*.${WERKOS_ARCH}.xbps',
            build_iso,
        )
        self.assertNotIn(
            'linux-werkos-*_${WERKOS_ARCH}.xbps',
            build_iso,
        )

    def test_default_wallpaper_prefers_minecraft_pixel_nebula(self):
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        wallpaper = (ROOT / "configs" / "bin" / "werkos-wallpaper").read_text(
            encoding="utf-8"
        )
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        nebula = ROOT / "assets" / "branding" / "werkos-minecraft-nebula.svg"
        self.assertTrue(nebula.exists())
        self.assertIn("werkos-wallpaper", labwc)
        self.assertIn("werkos-wallpaper", openbox)
        self.assertIn("werkos-minecraft-nebula.svg", wallpaper)
        self.assertIn("vinstall \"${FILESDIR}/bin/werkos-wallpaper\" 755 usr/bin", template)
        self.assertIn("werkos-minecraft-nebula.svg", template)
        self.assertIn(
            "werkos-minecraft-nebula.svg",
            wallpaper,
        )

    def test_default_wallpaper_prefers_generated_amber_nebula(self):
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        wallpaper = (ROOT / "configs" / "bin" / "werkos-wallpaper").read_text(
            encoding="utf-8"
        )
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        nebula = ROOT / "assets" / "branding" / "werkos-nebula.svg"
        self.assertTrue(nebula.exists())
        self.assertIn("werkos-wallpaper", labwc)
        self.assertIn("werkos-wallpaper", openbox)
        self.assertIn("werkos-nebula.svg", wallpaper)
        self.assertIn("werkos-nebula.svg", template)

    def test_default_wallpaper_prefers_supplied_svg(self):
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        wallpaper = (ROOT / "configs" / "bin" / "werkos-wallpaper").read_text(
            encoding="utf-8"
        )
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        default_wallpaper = ROOT / "assets" / "branding" / "werkos-wallpaper.svg"
        self.assertTrue(default_wallpaper.exists())
        self.assertIn("werkos-wallpaper", labwc)
        self.assertIn("werkos-wallpaper", openbox)
        self.assertIn("werkos-wallpaper.svg", wallpaper)
        self.assertIn("werkos-wallpaper.svg", template)
        self.assertLess(
            wallpaper.index("werkos-wallpaper.svg"),
            wallpaper.index("werkos-wallpaper.jpg"),
        )

    def test_waybar_uses_compact_icon_tray_and_two_line_clock(self):
        config = (ROOT / "configs" / "desktop" / "waybar" / "config.jsonc").read_text(
            encoding="utf-8"
        )
        for removed_module in ('"cpu"', '"memory"', '"temperature"'):
            self.assertNotIn(removed_module, config)
        self.assertIn('"pulseaudio"', config)
        self.assertIn('"network"', config)
        self.assertIn('"battery"', config)
        self.assertIn('"{:%H:%M}\\n{:%d.%m.%Y}"', config)

    def test_screenshot_and_clipboard_history_are_available_in_both_sessions(self):
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "rc.xml").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "rc.xml").read_text(
            encoding="utf-8"
        )
        desktop = (ROOT / "overlay" / "srcpkgs" / "werkos-desktop" / "template").read_text(
            encoding="utf-8"
        )
        configs = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        screenshot = (ROOT / "configs" / "bin" / "werkos-screenshot").read_text(
            encoding="utf-8"
        )
        clipboard = (ROOT / "configs" / "bin" / "werkos-clipboard").read_text(
            encoding="utf-8"
        )
        for session in (labwc, openbox):
            self.assertIn('key="W-S-s"', session)
            self.assertIn('key="W-v"', session)
            self.assertIn("werkos-screenshot", session)
            self.assertIn("werkos-clipboard show", session)
        for package in ("cliphist", "xclip", "maim"):
            self.assertIn(f" {package}\n", desktop)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-screenshot" 755 usr/bin', configs)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-clipboard" 755 usr/bin', configs)
        self.assertIn("wl-copy --type image/png", screenshot)
        self.assertIn("xclip -selection clipboard -t image/png", screenshot)
        self.assertIn("wl-paste --watch cliphist store", clipboard)
        self.assertIn('"${XDG_RUNTIME_DIR%/}/werkos-clipboard"', clipboard)
        self.assertIn('CLIPHIST_DB_PATH=', clipboard)
        self.assertIn('CLIPHIST_MAX_ITEMS=30', clipboard)
        self.assertIn("cliphist wipe", clipboard)

    def test_foot_uses_windows_friendly_copy_and_paste_keys(self):
        foot = (ROOT / "configs" / "desktop" / "foot" / "foot.ini").read_text(
            encoding="utf-8"
        )
        self.assertIn("[colors-dark]", foot)
        self.assertNotIn("[colors]\n", foot)
        self.assertIn("clipboard-copy=Control+c", foot)
        self.assertIn("clipboard-paste=Control+v", foot)
        self.assertIn(r"\x03=Control+Alt+c", foot)

    def test_windows_shortcuts_match_across_wayland_and_x11(self):
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "rc.xml").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "rc.xml").read_text(
            encoding="utf-8"
        )
        configs = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        desktop = (ROOT / "overlay" / "srcpkgs" / "werkos-desktop" / "template").read_text(
            encoding="utf-8"
        )
        for session in (labwc, openbox):
            for shortcut in ('key="W-Space"', 'key="W-d"', 'key="W-i"', 'key="W-a"', 'key="W-n"', 'key="W-p"', 'key="W-r"', 'key="W-x"', 'key="W-Tab"', 'key="W-S-Tab"', 'key="A-Tab"', 'key="A-S-Tab"'):
                self.assertIn(shortcut, session)
            for command in ("werkos-control", "werkos-run", "werkos-power", "werkos-lock"):
                self.assertIn(command, session)
            self.assertIn("ToggleShowDesktop", session)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-lock" 755 usr/bin', configs)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-power" 755 usr/bin', configs)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-run" 755 usr/bin', configs)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-notifications" 755 usr/bin', configs)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-display" 755 usr/bin', configs)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-startup" 755 usr/bin', configs)
        self.assertIn("\n i3lock\n", desktop)

    def test_keyboard_layout_toggle_is_configured_for_both_sessions(self):
        xorg = (ROOT / "configs" / "xorg.conf.d" / "00-werkos-keyboard.conf").read_text(
            encoding="utf-8"
        )
        labwc_session = (
            ROOT / "configs" / "desktop" / "sessions" / "werkos-labwc.desktop"
        ).read_text(encoding="utf-8")
        labwc_wrapper = (ROOT / "configs" / "bin" / "werkos-labwc-session").read_text(
            encoding="utf-8"
        )
        configs = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        base = (ROOT / "overlay" / "srcpkgs" / "werkos-base" / "template").read_text(
            encoding="utf-8"
        )
        self.assertIn('Option "XkbLayout" "us,ua"', xorg)
        self.assertIn('Option "XkbOptions" "grp:alt_shift_toggle"', xorg)
        self.assertIn("Exec=werkos-labwc-session", labwc_session)
        self.assertIn('XKB_DEFAULT_LAYOUT="$keyboard_layouts"', labwc_wrapper)
        self.assertIn('XKB_DEFAULT_OPTIONS="grp:alt_shift_toggle"', labwc_wrapper)
        self.assertIn("invalid KEYBOARD_LAYOUTS value", labwc_wrapper)
        self.assertIn("exit 1", labwc_wrapper)
        self.assertIn(
            'vinstall "${FILESDIR}/xorg.conf.d/00-werkos-keyboard.conf" 644 usr/share/X11/xorg.conf.d',
            configs,
        )
        self.assertIn("revision=6", base)
        self.assertIn("revision=12", configs)

    def test_kernel_headers_build_symlink_directory_exists(self):
        template = (ROOT / "overlay" / "srcpkgs" / "linux-werkos" / "template").read_text(
            encoding="utf-8"
        )
        module_directory = 'vmkdir "usr/lib/modules/${kernver_full}"'
        self.assertIn(module_directory, template)
        symlink_line = 'ln -s "/usr/src/kernel-headers-${kernver_full}" "${DESTDIR}/usr/lib/modules/${kernver_full}/build"'
        self.assertLess(template.index(module_directory), template.index(symlink_line))

    def test_live_iso_matches_kernel_image_to_modules_and_generates_depmod_metadata(self):
        build_script = (ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
        self.assertIn('kernel_modules_order="$(find "$ROOTFS/usr/lib/modules"', build_script)
        self.assertIn('kernel_modules_dir="${kernel_modules_order%/modules.order}"', build_script)
        self.assertIn('KERNELVERSION="${kernel_modules_dir##*/}"', build_script)
        self.assertIn('"$ROOTFS/boot/vmlinuz-${KERNELVERSION}"', build_script)
        self.assertIn('depmod -b "$ROOTFS" "$KERNELVERSION"', build_script)
        self.assertIn('"$kernel_modules_dir/modules.dep"', build_script)

    def test_desktop_notifies_about_xbps_updates_without_installing_them(self):
        notifier = (ROOT / "configs" / "bin" / "werkos-update-notify").read_text(
            encoding="utf-8"
        )
        configs = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        desktop = (ROOT / "overlay" / "srcpkgs" / "werkos-desktop" / "template").read_text(
            encoding="utf-8"
        )
        for autostart in ("labwc", "openbox"):
            contents = (
                ROOT / "configs" / "desktop" / autostart / "autostart"
            ).read_text(encoding="utf-8")
            self.assertIn("werkos-control-session", contents)
        session = (ROOT / "configs" / "bin" / "werkos-control-session").read_text(
            encoding="utf-8"
        )
        self.assertIn("werkos-update-notify >/dev/null 2>&1 &", session)
        self.assertIn("xbps-install -M -n -u", notifier)
        self.assertIn('notify-send --app-name=WerkOS', notifier)
        self.assertIn("CHECK_INTERVAL=21600", notifier)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-update-notify" 755 usr/bin', configs)
        self.assertIn("libnotify", desktop)

    def test_upstream_update_monitor_tracks_stable_kernel_and_scx_releases(self):
        checker = (ROOT / "scripts" / "check-upstream-updates.sh").read_text(
            encoding="utf-8"
        )
        workflow = (ROOT / ".github" / "workflows" / "check-upstream-updates.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn('select(.moniker == "stable")', checker)
        self.assertIn("sched-ext/scx/releases/latest", checker)
        self.assertIn("void-linux/void-packages/commits/master", checker)
        self.assertIn("void-linux/void-mklive/commits/master", checker)
        self.assertIn("issues: write", workflow)
        self.assertIn('cron: "17 7 * * *"', workflow)

    def test_signed_werkos_repository_is_independent_of_iso_builds(self):
        updater = (ROOT / "configs" / "bin" / "werkos-update").read_text(
            encoding="utf-8"
        )
        notifier = (
            ROOT / "configs" / "bin" / "werkos-update-notify"
        ).read_text(encoding="utf-8")
        publisher = (ROOT / "scripts" / "publish-xbps-repo.sh").read_text(
            encoding="utf-8"
        )
        workflow = (
            ROOT / ".github" / "workflows" / "build-packages-and-iso.yml"
        ).read_text(encoding="utf-8")
        repo_config = (
            ROOT / "configs" / "xbps.d" / "10-werkos.conf"
        ).read_text(encoding="utf-8")
        self.assertIn("vorwerkua-studios.github.io/WerkOS/current/x86_64", updater)
        self.assertIn("-R", updater)
        self.assertIn("-R", notifier)
        self.assertIn("--sign-pkg", publisher)
        self.assertIn("--add", publisher)
        self.assertIn("--sign", publisher)
        self.assertIn("PACKAGE_SIZE", publisher)
        self.assertIn("104857600", publisher)
        self.assertIn("WERKOS_REPO_RSA_PRIVATE_KEY", workflow)
        self.assertIn("Publish signed WerkOS XBPS repository", workflow)
        self.assertIn("repository=https://vorwerkua-studios.github.io/WerkOS/current/x86_64", repo_config)
        self.assertIn("werkos-repo.pub.sha256", updater)
        self.assertIn("failed checksum verification", updater)

    def test_kernel_metadata_update_requires_the_pinned_release_signature(self):
        updater = (ROOT / "scripts" / "update-kernel.sh").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "build-packages-and-iso.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("647F28654894E3BD457199BE38DBBDC86092693E", updater)
        self.assertIn("https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x", updater)
        self.assertIn("--import", updater)
        self.assertIn("--status-fd 1", updater)
        self.assertIn("Kernel release signature verification failed", updater)
        self.assertIn("gnupg", workflow)
        self.assertNotIn("NO_PUBKEY", updater)

    def test_weekly_upstream_community_review_uses_read_only_feeds(self):
        checker = (ROOT / "scripts" / "check-upstream-community.py").read_text(
            encoding="utf-8"
        )
        workflow = (ROOT / ".github" / "workflows" / "check-upstream-community.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("linux-cve-announce/new.atom", checker)
        self.assertIn("sched-ext/scx/discussions.atom", checker)
        self.assertIn("https://voidlinux.org/atom.xml", checker)
        self.assertIn('cron: "23 8 * * 1"', workflow)
        self.assertIn("issues: write", workflow)
        self.assertIn("persist-credentials: false", workflow)

    def test_github_actions_are_pinned_to_commit_shas(self):
        workflows = list((ROOT / ".github" / "workflows").glob("*.yml"))
        for workflow_path in workflows:
            for line in workflow_path.read_text(encoding="utf-8").splitlines():
                if "uses:" in line:
                    self.assertRegex(
                        line,
                        r"uses:\s+[\w.-]+(?:/[\w.-]+)+@[0-9a-f]{40}\b",
                        msg=f"Unpinned action in {workflow_path.name}: {line}",
                    )

    def test_werkos_software_catalog_is_packaged_with_desktop(self):
        catalog = json.loads(
            (ROOT / "configs" / "software" / "apps.json").read_text(encoding="utf-8")
        )
        desktop = (ROOT / "overlay" / "srcpkgs" / "werkos-desktop" / "template").read_text(
            encoding="utf-8"
        )
        package = (ROOT / "overlay" / "srcpkgs" / "werkos-software" / "template").read_text(
            encoding="utf-8"
        )
        build = (ROOT / "iso" / "build-overlay.sh").read_text(encoding="utf-8")
        entry = (
            ROOT / "configs" / "desktop" / "applications" / "werkos-software.desktop"
        ).read_text(encoding="utf-8")
        base = (ROOT / "overlay" / "srcpkgs" / "werkos-base" / "template").read_text(
            encoding="utf-8"
        )
        base_version = re.search(r"^version=(.+)$", base, re.MULTILINE).group(1)
        base_revision = re.search(r"^revision=(.+)$", base, re.MULTILINE).group(1)
        self.assertIn(f"werkos-base>={base_version}_{base_revision}", desktop)
        self.assertNotIn("werkos-base>=${version}_${revision}", desktop)
        self.assertIn("werkos-software>=0.1.0_1", desktop)
        self.assertIn("flatpak", package)
        self.assertIn("configs/software/apps.json", build)
        self.assertLess(build.index('"werkos-software"'), build.index('"werkos-desktop"'))
        self.assertIn("Exec=werkos-software", entry)
        self.assertTrue(
            {
                "vscode",
                "firefox",
                "steam",
                "discord",
                "telegram-desktop",
                "nvbroadcast",
            }.issubset({app["id"] for app in catalog["apps"]})
        )

    def test_nvbroadcast_native_package_is_pinned_and_out_of_box(self):
        build = (ROOT / "iso" / "build-overlay.sh").read_text(encoding="utf-8")
        pins = (ROOT / "iso" / "upstream-pins.sh").read_text(encoding="utf-8")
        template = (
            ROOT / "overlay" / "srcpkgs" / "nvbroadcast" / "template"
        ).read_text(encoding="utf-8")
        catalog = json.loads(
            (ROOT / "configs" / "software" / "apps.json").read_text(encoding="utf-8")
        )
        app = next(app for app in catalog["apps"] if app["id"] == "nvbroadcast")
        self.assertIn("NVBROADCAST_FORK_COMMIT=", pins)
        self.assertIn("nvidia-broadcast-linux.git", build)
        self.assertIn('"nvbroadcast"', build)
        self.assertIn("v4l2loopback", template)
        self.assertIn("etc/xdg/autostart", template)
        self.assertIn(".venv/bin/python", template)
        self.assertIn("setup_linux_native_runtime.py", template)
        self.assertNotIn("post_install()", template)
        self.assertEqual(app["source"], "xbps")

    def test_control_center_has_hardware_monitor_and_lighting(self):
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        task_manager = (ROOT / "configs" / "bin" / "werkos-task-manager").read_text(
            encoding="utf-8"
        )
        base = (ROOT / "overlay" / "srcpkgs" / "werkos-base" / "template").read_text(
            encoding="utf-8"
        )
        self.assertNotIn('Gtk.Label(label="Навантаження")', control)
        self.assertIn("WerkOS Task Manager", task_manager)
        self.assertIn("/proc/meminfo", task_manager)
        self.assertIn("nvidia-smi", task_manager)
        self.assertIn('Gtk.Label(label="Підсвітка")', control)
        self.assertIn("nvidia-smi", control)
        self.assertIn("/sys/class/hwmon", control)
        self.assertIn("brightnessctl", control)
        self.assertIn("openrgb", control)
        self.assertIn("apply_lighting_preset", control)
        self.assertIn("refresh_rgb_devices", control)
        self.assertIn("Gtk.ColorChooserWidget", control)
        self.assertIn("set_show_editor(True)", control)
        self.assertIn("set_use_alpha(False)", control)
        self.assertIn(" openrgb\n", base)

    def test_control_center_has_keyboard_device_and_power_settings(self):
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        labwc_wrapper = (ROOT / "configs" / "bin" / "werkos-labwc-session").read_text(
            encoding="utf-8"
        )
        session = (ROOT / "configs" / "desktop" / "sessions" / "werkos-labwc.desktop").read_text(
            encoding="utf-8"
        )
        labwc_autostart = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        labwc_config = (ROOT / "configs" / "desktop" / "labwc" / "rc.xml").read_text(
            encoding="utf-8"
        )
        openbox_autostart = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        configs = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        desktop = (ROOT / "overlay" / "srcpkgs" / "werkos-desktop" / "template").read_text(
            encoding="utf-8"
        )
        self.assertIn("make_keyboard_page", control)
        self.assertIn("KEYBOARD_LAYOUTS", control)
        self.assertIn("make_devices_page", control)
        self.assertIn("wdisplays", control)
        self.assertIn("arandr", control)
        self.assertIn("pavucontrol", control)
        self.assertIn("make_power_page", control)
        self.assertIn("SCREEN_LOCK_TIMEOUT", control)
        for shortcut in ("Win+Shift+S", "Win+V", "Ctrl+C / Ctrl+V"):
            self.assertIn(shortcut, control)
        self.assertIn("Exec=werkos-labwc-session", session)
        self.assertIn("/etc/skel/.config/labwc", labwc_wrapper)
        self.assertIn('exec labwc -C "$labwc_config"', labwc_wrapper)
        self.assertIn("werkos-idle", labwc_autostart)
        self.assertIn("waybar -l debug > /run/werkos-live-logs/waybar.log", labwc_autostart)
        self.assertIn('<mousebind button="Left" action="Press">', labwc_config)
        self.assertIn('<action name="None" />', labwc_config)
        self.assertIn('<mousebind button="Right" action="Press">', labwc_config)
        self.assertIn('<action name="ShowMenu" menu="root-menu" />', labwc_config)
        self.assertIn("werkos-idle", openbox_autostart)
        self.assertIn("werkos-keyboard apply", openbox_autostart)
        for script in ("werkos-idle", "werkos-keyboard", "werkos-labwc-session"):
            self.assertIn(f'vinstall "${{FILESDIR}}/bin/{script}" 755 usr/bin', configs)
        for package in ("wdisplays", "arandr", "setxkbmap", "xautolock"):
            self.assertIn(f" {package}\n", desktop)

    def test_bluetooth_is_available_from_tray_and_control_center(self):
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        waybar = (ROOT / "configs" / "desktop" / "waybar" / "config.jsonc").read_text(
            encoding="utf-8"
        )
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        base = (ROOT / "overlay" / "srcpkgs" / "werkos-base" / "template").read_text(
            encoding="utf-8"
        )
        desktop = (ROOT / "overlay" / "srcpkgs" / "werkos-desktop" / "template").read_text(
            encoding="utf-8"
        )
        self.assertIn('"bluetooth"', waybar)
        self.assertIn('"on-click": "blueman-manager"', waybar)
        self.assertIn("blueman-applet", labwc)
        self.assertIn("blueman-applet", openbox)
        self.assertIn("bluez", base)
        self.assertIn("blueman", desktop)
        self.assertIn("bluetoothctl", control)
        self.assertIn("blueman-manager", control)

    def test_desktop_wallpaper_conky_and_package_catalog(self):
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        wallpaper = (ROOT / "configs" / "bin" / "werkos-wallpaper").read_text(
            encoding="utf-8"
        )
        conky_script = (ROOT / "configs" / "bin" / "werkos-conky").read_text(
            encoding="utf-8"
        )
        conky_config = (ROOT / "configs" / "desktop" / "conky" / "werkos.conf").read_text(
            encoding="utf-8"
        )
        configs = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        for autostart in (
            ROOT / "configs" / "desktop" / "labwc" / "autostart",
            ROOT / "configs" / "desktop" / "openbox" / "autostart",
        ):
            content = autostart.read_text(encoding="utf-8")
            self.assertIn("werkos-wallpaper", content)
            self.assertIn("werkos-conky", content)
        for feature in (
            "make_desktop_page",
            "choose_wallpaper",
            "CONKY_ENABLED",
            "make_accessibility_page",
            "LARGE_TEXT",
            "make_apps_page",
            "startup-apps.conf",
            "xdg-mime",
            "edit_hotkeys",
            "hotkeys-{session}.conf",
            "make_package_page",
            "xbps-query",
            "xbps-install",
            "pkexec",
        ):
            self.assertIn(feature, control)
        self.assertIn("WALLPAPER", wallpaper)
        self.assertIn("swaybg", wallpaper)
        self.assertIn("feh --bg-fill", wallpaper)
        self.assertIn("exec conky --config=", conky_script)
        self.assertIn("cpu cpu0", conky_config)
        self.assertIn("window.notebook.set_current_page(6)", control)
        self.assertIn("self.notebook.set_current_page(8)", control)
        self.assertIn('vinstall "${FILESDIR}/bin/werkos-conky" 755 usr/bin', configs)
        self.assertIn(
            'vinstall "${FILESDIR}/desktop/conky/werkos.conf" 644 usr/share/werkos/conky',
            configs,
        )

    def test_build_workflow_defaults_to_custom_kernel(self):
        workflow = (ROOT / ".github" / "workflows" / "build-packages-and-iso.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn('default: "true"', workflow)
        self.assertIn("kmod", workflow)
        self.assertIn("modprobe loop", workflow)
        self.assertIn("timeout-minutes: 360", workflow)

    def test_iso_profile_includes_kernel_and_boot_packages(self):
        profile = (ROOT / "iso" / "profiles" / "werkos-universal.conf").read_text(
            encoding="utf-8"
        )
        self.assertIn("linux-werkos", profile)
        self.assertIn("grub-x86_64-efi", profile)

    def test_kernel_package_contains_headers_without_split_subpackage(self):
        template = (ROOT / "overlay" / "srcpkgs" / "linux-werkos" / "template").read_text(
            encoding="utf-8"
        )
        profile = (ROOT / "iso" / "profiles" / "werkos-universal.conf").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("linux-werkos-headers_package()", template)
        self.assertNotIn("linux-werkos-headers", profile)
        self.assertIn('vmkdir "usr/lib/modules/${kernver_full}"', template)
        self.assertIn('vmkdir "usr/src/kernel-headers-${kernver_full}"', template)

    def test_online_installer_keeps_root_repository_argument(self):
        installer = (ROOT / "installer" / "werkos-install.sh").read_text(encoding="utf-8")
        self.assertIn('xbps-install -Suy -r "${MNT}" "${REPO_ARGS[@]}"', installer)
        self.assertIn("if (end - start >= 67584)", installer)
        self.assertIn('ERROR: Required installer command is missing:', installer)
        self.assertLess(
            installer.index('ERROR: Required installer command is missing:'),
            installer.index('wipefs -af "${DISK}"'),
        )

    def test_multimedia_stack_is_opt_in(self):
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        profile = (ROOT / "iso" / "profiles" / "werkos-universal.conf").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            'vinstall "${FILESDIR}/bin/werkos-multimedia-setup" 755 usr/bin',
            template,
        )
        for package in ("gtk4", "libadwaita", "gst-plugins-good1", "v4l2loopback"):
            self.assertNotIn(f"  {package}\n", profile)

    def test_pipewire_low_latency_quantum_is_opt_in(self):
        baseline = (ROOT / "configs" / "pipewire" / "99-werkos-lowlatency.conf").read_text(
            encoding="utf-8"
        )
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        self.assertNotRegex(baseline, r"(?m)^\s*default\.clock\.quantum\s*=")
        self.assertIn('"    default.clock.quantum = 256\\n"', control)

    def test_custom_kernel_checksum_matches_upstream_metadata(self):
        template = (ROOT / "overlay" / "srcpkgs" / "linux-werkos" / "template").read_text(
            encoding="utf-8"
        )
        self.assertIn("version=7.3.9", template)
        self.assertIn(
            "0b4e36affa68dcfe85fee4575e1760060fbf5d47b1794d63f9509c1a5dcc34ae",
            template,
        )


if __name__ == "__main__":
    unittest.main()
