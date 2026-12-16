import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "configs" / "bin"))

from werkos_software import (  # noqa: E402
    application_is_installed,
    install_application,
    installed_applications,
    load_catalog,
    parse_installed_xbps,
    remove_optional_applications,
    uninstall_application,
    uninstall_commands,
    validate_catalog,
)


class SoftwareCatalogTests(unittest.TestCase):
    def test_default_catalog_contains_requested_apps_with_valid_sources(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        app_ids = {app["id"] for app in apps}
        self.assertTrue(
            {
                "firefox",
                "steam",
                "discord",
                "telegram-desktop",
                "notepadnext",
                "xarchiver",
            }.issubset(app_ids)
        )
        wine = next(app for app in apps if app["id"] == "wine")
        self.assertEqual(wine["source"], "xbps")
        self.assertTrue(wine["featured"])
        self.assertEqual(
            set(wine["packages"]),
            {"wine", "winetricks", "wine-gecko", "wine-mono"},
        )
        bottles = next(app for app in apps if app["id"] == "com.usebottles.bottles")
        self.assertTrue(bottles["featured"])
        vscode = next(app for app in apps if app["id"] == "vscode")
        self.assertEqual(vscode["source"], "xbps")
        self.assertEqual(vscode["packages"], ["vscode"])
        gimp = next(app for app in apps if app["id"] == "gimp")
        self.assertEqual(gimp["packages"], ["gimp", "werkos-photogimp"])
        notepadnext = next(
            app
            for app in apps
            if app["id"] == "notepadnext"
        )
        self.assertEqual(notepadnext["source"], "xbps")
        self.assertEqual(notepadnext["packages"], ["notepadnext"])
        xarchiver = next(app for app in apps if app["id"] == "xarchiver")
        self.assertEqual(xarchiver["source"], "xbps")
        self.assertEqual(xarchiver["packages"], ["xarchiver"])
        libreoffice = next(app for app in apps if app["id"] == "libreoffice")
        self.assertEqual(
            libreoffice["packages"],
            ["libreoffice", "werkos-libreoffice"],
        )

    def test_catalog_rejects_shell_metacharacters_and_unknown_sources(self):
        catalog = json.loads(
            (ROOT / "configs" / "software" / "apps.json").read_text(encoding="utf-8")
        )
        malicious = copy.deepcopy(catalog)
        next(app for app in malicious["apps"] if app["id"] == "com.github.tchx84.Flatseal")[
            "id"
        ] = "org.example.App;touch"
        with self.assertRaisesRegex(ValueError, "invalid app ID"):
            validate_catalog(malicious)

        unsupported = copy.deepcopy(catalog)
        next(app for app in unsupported["apps"] if app["id"] == "wine")[
            "source"
        ] = "https"
        with self.assertRaisesRegex(ValueError, "unsupported source"):
            validate_catalog(unsupported)

        invalid_package = copy.deepcopy(catalog)
        next(app for app in invalid_package["apps"] if app["id"] == "wine")[
            "packages"
        ][1] = "winetricks;touch"
        with self.assertRaisesRegex(ValueError, "invalid XBPS package list"):
            validate_catalog(invalid_package)

    def test_flatpak_install_is_user_scoped_and_uses_fixed_flathub_remote(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        flatseal = next(
            app for app in apps
            if app["id"] == "com.github.tchx84.Flatseal"
        )
        commands = []

        def fake_runner(arguments, **_kwargs):
            commands.append(arguments)
            return subprocess.CompletedProcess(arguments, 0, "", "")

        install_application(
            flatseal,
            runner=fake_runner,
            executable_lookup=lambda _name: "/usr/bin/flatpak",
        )
        self.assertEqual(
            commands[0][1:5],
            ["remote-add", "--user", "--if-not-exists", "flathub"],
        )
        self.assertIn("https://dl.flathub.org/repo/flathub.flatpakrepo", commands[0])
        self.assertEqual(
            commands[1][1:],
            [
                "install",
                "--user",
                "--noninteractive",
                "--assumeyes",
                "flathub",
                "com.github.tchx84.Flatseal",
            ],
        )
        self.assertEqual(len(commands), 2)

    def test_native_desktop_apps_use_xbps_packages(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        expected = {
            "firefox": ["firefox"],
            "steam": ["steam"],
            "discord": ["discord"],
            "telegram-desktop": ["telegram-desktop"],
            "vlc": ["vlc"],
            "xarchiver": ["xarchiver"],
            "notepadnext": ["notepadnext"],
            "gnome-disks": ["gnome-disks"],
            "baobab": ["baobab"],
            "gnome-calculator": ["gnome-calculator"],
            "gnome-logs": ["gnome-logs"],
            "system-config-printer": ["system-config-printer"],
            "gimp": ["gimp", "werkos-photogimp"],
            "photocraft": ["photocraft"],
            "libreoffice": ["libreoffice", "werkos-libreoffice"],
            "nvbroadcast": ["nvbroadcast", "v4l2loopback", "dkms"],
            "nvidia": ["nvidia"],
        }
        for app_id, packages in expected.items():
            app = next(app for app in apps if app["id"] == app_id)
            self.assertEqual(app["source"], "xbps")
            self.assertEqual(app["packages"], packages)

    def test_installed_application_detection_reports_flatpak_and_xbps(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        apps.append(
            {
                "id": "werkos-control",
                "source": "xbps",
                "publisher": "WerkOS",
                "name": {"en": "Control Center", "uk": "Центр керування"},
                "summary": {"en": "Settings", "uk": "Налаштування"},
                "category": {"en": "System", "uk": "Система"},
            }
        )

        def fake_runner(arguments, **_kwargs):
            if arguments[1] == "list":
                return subprocess.CompletedProcess(
                    arguments, 0, "org.mozilla.firefox\n", ""
                )
            return subprocess.CompletedProcess(
                arguments, 0, "[*] werkos-control-0.1.0_1\n[ ] unused-1.0_1\n", ""
            )

        installed = installed_applications(
            apps,
            runner=fake_runner,
            executable_lookup=lambda name: f"/usr/bin/{name}",
        )
        self.assertIn("org.mozilla.firefox", installed["flatpak"])
        self.assertEqual(installed["xbps"], {"werkos-control"})

    def test_wine_bundle_installs_all_packages_with_polkit_and_checks_them_all(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        app = next(app for app in apps if app["id"] == "wine")
        commands = []

        def fake_runner(arguments, **_kwargs):
            commands.append(arguments)
            return subprocess.CompletedProcess(arguments, 0, "", "")

        install_application(
            app,
            runner=fake_runner,
            executable_lookup=lambda name: f"/usr/bin/{name}",
        )
        self.assertEqual(
            commands,
            [
                [
                    "/usr/bin/pkexec",
                    "/usr/bin/xbps-install",
                    "-y",
                    "wine",
                    "winetricks",
                    "wine-gecko",
                    "wine-mono",
                ]
            ],
        )
        self.assertFalse(application_is_installed(app, {"xbps": {"wine"}}))
        self.assertTrue(
            application_is_installed(
                app,
                {"xbps": {"wine", "winetricks", "wine-gecko", "wine-mono"}},
            )
        )

    def test_xbps_parser_ignores_not_installed_packages(self):
        output = "[*] werkos-control-0.1.0_1 WerkOS Control Center\n[ ] firefox-1.0_1 Browser\n"
        self.assertEqual(parse_installed_xbps(output), {"werkos-control"})

    def test_vscode_uninstalls_through_native_xbps_with_polkit(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        vscode = next(app for app in apps if app["id"] == "vscode")
        commands = uninstall_commands(
            vscode,
            executable_lookup=lambda name: f"/usr/bin/{name}",
        )
        self.assertEqual(
            commands,
            [["/usr/bin/pkexec", "/usr/bin/xbps-remove", "-R", "-y", "vscode"]],
        )

    def test_flatseal_is_available_for_flatpak_permission_management(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        flatseal = next(
            app for app in apps
            if app["id"] == "com.github.tchx84.Flatseal"
        )
        self.assertEqual(flatseal["source"], "flatpak")

    def test_remove_optional_applications_preserves_critical_xbps_packages(self):
        apps = load_catalog(ROOT / "configs" / "software" / "apps.json")
        apps.append(
            {
                "id": "werkos-control",
                "source": "xbps",
                "publisher": "WerkOS",
                "packages": ["werkos-control"],
                "name": {"en": "Control Center", "uk": "Центр керування"},
                "summary": {"en": "Settings", "uk": "Налаштування"},
                "category": {"en": "System", "uk": "Система"},
            }
        )
        installed = {
            "flatpak": {"org.mozilla.firefox"},
            "xbps": {"vscode", "werkos-control", "werkos-desktop"},
        }
        commands = []

        def fake_runner(arguments, **_kwargs):
            commands.append(arguments)
            if arguments[1] == "list":
                return subprocess.CompletedProcess(
                    arguments,
                    0,
                    "org.mozilla.firefox\n",
                    "",
                )
            return subprocess.CompletedProcess(arguments, 0, "", "")

        remove_optional_applications(
            apps,
            installed,
            runner=fake_runner,
            executable_lookup=lambda name: f"/usr/bin/{name}",
        )
        xbps_command = next(
            command for command in commands
            if "/usr/bin/xbps-remove" in command
        )
        self.assertIn("vscode", xbps_command)
        self.assertNotIn("werkos-control", xbps_command)
        self.assertNotIn("werkos-desktop", xbps_command)


if __name__ == "__main__":
    unittest.main()
