import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReleaseConfigurationTests(unittest.TestCase):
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
