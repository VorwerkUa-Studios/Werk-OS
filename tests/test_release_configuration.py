import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReleaseConfigurationTests(unittest.TestCase):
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
        self.assertIn("linux-werkos-headers", profile)
        self.assertIn("grub-x86_64-efi", profile)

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
