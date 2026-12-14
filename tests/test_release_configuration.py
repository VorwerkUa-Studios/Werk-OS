import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReleaseConfigurationTests(unittest.TestCase):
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

    def test_build_workflow_caches_linux_kernel_package(self):
        workflow = (ROOT / ".github" / "workflows" / "build-packages-and-iso.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("actions/cache/restore@v4", workflow)
        self.assertIn("actions/cache/save@v4", workflow)
        self.assertIn("Compute kernel cache key", workflow)
        self.assertIn("Reuse cached kernel package", workflow)
        self.assertIn("Preserve newly built kernel package", workflow)
        self.assertIn("force_kernel_rebuild", workflow)

    def test_custom_kernel_uses_package_list_not_mklive_v_option(self):
        build_iso = (ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
        self.assertNotIn('KERNEL_ARG=', build_iso)
        self.assertNotIn('(-v "linux-werkos")', build_iso)
        self.assertIn('-p "${PKGS}"', build_iso)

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
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        nebula = ROOT / "assets" / "branding" / "werkos-minecraft-nebula.svg"
        self.assertTrue(nebula.exists())
        self.assertIn("werkos-minecraft-nebula.svg", labwc)
        self.assertIn("werkos-minecraft-nebula.svg", openbox)
        self.assertIn("werkos-minecraft-nebula.svg", template)
        self.assertIn(
            "feh --bg-fill /usr/share/backgrounds/werkos/werkos-minecraft-nebula.svg",
            openbox,
        )

    def test_default_wallpaper_prefers_generated_amber_nebula(self):
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        nebula = ROOT / "assets" / "branding" / "werkos-nebula.svg"
        self.assertTrue(nebula.exists())
        self.assertIn("werkos-nebula.svg", labwc)
        self.assertIn("werkos-nebula.svg", openbox)
        self.assertIn("werkos-nebula.svg", template)

    def test_default_wallpaper_prefers_supplied_svg(self):
        labwc = (ROOT / "configs" / "desktop" / "labwc" / "autostart").read_text(
            encoding="utf-8"
        )
        openbox = (ROOT / "configs" / "desktop" / "openbox" / "autostart").read_text(
            encoding="utf-8"
        )
        template = (ROOT / "overlay" / "srcpkgs" / "werkos-configs" / "template").read_text(
            encoding="utf-8"
        )
        wallpaper = ROOT / "assets" / "branding" / "werkos-wallpaper.svg"
        self.assertTrue(wallpaper.exists())
        self.assertIn("werkos-wallpaper.svg", labwc)
        self.assertIn("werkos-wallpaper.svg", openbox)
        self.assertIn("werkos-wallpaper.svg", template)
        self.assertLess(labwc.index("werkos-wallpaper.svg"), labwc.index("werkos-wallpaper.jpg"))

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

    def test_kernel_headers_build_symlink_directory_exists(self):
        template = (ROOT / "overlay" / "srcpkgs" / "linux-werkos" / "template").read_text(
            encoding="utf-8"
        )
        module_directory = 'vmkdir "usr/lib/modules/${kernver_full}"'
        self.assertIn(module_directory, template)
        symlink_line = 'ln -s "/usr/src/kernel-headers-${kernver_full}" "${DESTDIR}/usr/lib/modules/${kernver_full}/build"'
        self.assertLess(template.index(module_directory), template.index(symlink_line))

    def test_control_center_has_hardware_monitor_and_lighting(self):
        control = (ROOT / "configs" / "bin" / "werkos-control").read_text(encoding="utf-8")
        base = (ROOT / "overlay" / "srcpkgs" / "werkos-base" / "template").read_text(
            encoding="utf-8"
        )
        self.assertIn('Gtk.Label(label="Навантаження")', control)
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
        self.assertIn("version=7.3.8", template)
        self.assertIn(
            "92e118f37ec9971bb20f91144cc5907fac4af7899f60109681ce2462e0e22eec",
            template,
        )


if __name__ == "__main__":
    unittest.main()
