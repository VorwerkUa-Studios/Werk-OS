import importlib.machinery
import importlib.util
import shlex
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
HELPER_PATH = ROOT / "configs" / "bin" / "werkos-control-system"
LOADER = importlib.machinery.SourceFileLoader("werkos_control_system", str(HELPER_PATH))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
HELPER = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(HELPER)


class AppArmorBootSettingTests(unittest.TestCase):
    def test_disabling_and_reenabling_updates_grub_and_persists_state(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            grub_default = root / "grub"
            state_file = root / "control.conf"
            grub_default.write_text(
                'GRUB_CMDLINE_LINUX_DEFAULT="rd.auto=1 '
                "lsm=landlock,lockdown,yama,integrity,apparmor,bpf "
                'apparmor=1 security=apparmor quiet"\n',
                encoding="utf-8",
            )
            HELPER.GRUB_DEFAULT = grub_default
            HELPER.STATE_FILE = state_file
            successful_command = mock.Mock(return_value=SimpleNamespace(returncode=0))
            original_is_dir = Path.is_dir
            is_dir = lambda path: False if str(path) == "/sys/kernel/security/apparmor" else original_is_dir(path)

            with (
                mock.patch.object(HELPER, "run", successful_command),
                mock.patch.object(Path, "is_dir", autospec=True, side_effect=is_dir),
                mock.patch.object(HELPER.os, "fchmod", create=True),
            ):
                HELPER.set_apparmor(False)
                disabled_value = grub_default.read_text(encoding="utf-8").split("=", 1)[1]
                disabled_tokens = shlex.split(shlex.split(disabled_value)[0])
                self.assertIn("apparmor=0", disabled_tokens)
                self.assertNotIn("security=apparmor", disabled_tokens)
                self.assertIn("lsm=landlock,lockdown,yama,integrity,bpf", disabled_tokens)
                self.assertEqual(state_file.read_text(encoding="utf-8"), "APPARMOR_ENABLED=0\n")

                HELPER.set_apparmor(True)
                enabled_value = grub_default.read_text(encoding="utf-8").split("=", 1)[1]
                enabled_tokens = shlex.split(shlex.split(enabled_value)[0])
                self.assertIn("apparmor=1", enabled_tokens)
                self.assertIn("security=apparmor", enabled_tokens)
                self.assertIn("lsm=landlock,lockdown,yama,integrity,apparmor,bpf", enabled_tokens)
                self.assertEqual(state_file.read_text(encoding="utf-8"), "APPARMOR_ENABLED=1\n")

            self.assertEqual(successful_command.call_count, 2)

    def test_uefi_toggles_rebuild_uki_with_updated_embedded_command_line(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            dracut_hook = root / "dracut-uefi-hook"
            grub_default = root / "grub"
            state_file = root / "control.conf"
            dracut_hook.write_text(
                'KERNEL_CMDLINE="rd.luks.uuid=test '
                "lsm=landlock,lockdown,yama,integrity,apparmor,bpf "
                'apparmor=1 security=apparmor quiet"\n',
                encoding="utf-8",
            )
            grub_default.write_text("GRUB_CMDLINE_LINUX_DEFAULT=quiet\n", encoding="utf-8")
            HELPER.DRACUT_UEFI_HOOK = dracut_hook
            HELPER.GRUB_DEFAULT = grub_default
            HELPER.STATE_FILE = state_file
            successful_command = mock.Mock(return_value=SimpleNamespace(returncode=0))
            original_is_dir = Path.is_dir
            is_dir = lambda path: False if str(path) == "/sys/kernel/security/apparmor" else original_is_dir(path)

            with (
                mock.patch.object(HELPER, "run", successful_command),
                mock.patch.object(Path, "is_dir", autospec=True, side_effect=is_dir),
                mock.patch.object(HELPER.os, "fchmod", create=True),
            ):
                HELPER.set_apparmor(False)
                disabled_value = dracut_hook.read_text(encoding="utf-8").split("=", 1)[1]
                disabled_tokens = shlex.split(shlex.split(disabled_value)[0])
                self.assertIn("apparmor=0", disabled_tokens)
                self.assertNotIn("security=apparmor", disabled_tokens)
                self.assertIn("lsm=landlock,lockdown,yama,integrity,bpf", disabled_tokens)

                HELPER.set_apparmor(True)
                enabled_value = dracut_hook.read_text(encoding="utf-8").split("=", 1)[1]
                enabled_tokens = shlex.split(shlex.split(enabled_value)[0])
                self.assertIn("apparmor=1", enabled_tokens)
                self.assertIn("security=apparmor", enabled_tokens)
                self.assertIn("lsm=landlock,lockdown,yama,integrity,apparmor,bpf", enabled_tokens)

            self.assertEqual(
                successful_command.call_args_list,
                [
                    mock.call(["xbps-reconfigure", "-fa"], timeout=240),
                    mock.call(["xbps-reconfigure", "-fa"], timeout=240),
                ],
            )
            self.assertEqual(grub_default.read_text(encoding="utf-8"), "GRUB_CMDLINE_LINUX_DEFAULT=quiet\n")


class ControlConfigTests(unittest.TestCase):
    def test_dnscrypt_uses_signed_resolver_source_and_top_level_settings(self):
        config_path = ROOT / "configs" / "security" / "dnscrypt-proxy.toml"
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
        self.assertIn("quad9-doh-ip4-port443-nofilter-pri", config["server_names"])
        self.assertTrue(config["ignore_system_dns"])
        self.assertEqual(
            config["sources"]["public-resolvers"]["cache_file"],
            "/var/cache/dnscrypt-proxy/public-resolvers.md",
        )
        self.assertTrue(config["sources"]["public-resolvers"]["minisign_key"])


class MacRandomizationRollbackTests(unittest.TestCase):
    def test_networkmanager_restart_failure_restores_original_config(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            config = Path(temporary_directory) / "networkmanager.conf"
            original = "[connection]\nwifi.cloned-mac-address=stable\n"
            config.write_text(original, encoding="utf-8")
            HELPER.NETWORKMANAGER_CONFIG = config
            restart = mock.Mock(
                side_effect=[
                    RuntimeError("NetworkManager restart failed"),
                    SimpleNamespace(returncode=0),
                ]
            )

            with mock.patch.object(HELPER, "run", restart), mock.patch.object(
                HELPER.os, "fchmod", create=True
            ):
                with self.assertRaisesRegex(RuntimeError, "restart failed"):
                    HELPER.set_mac_randomization(True)

            self.assertEqual(config.read_text(encoding="utf-8"), original)
            self.assertEqual(restart.call_count, 2)


class CoreDumpLimitTests(unittest.TestCase):
    def test_toggle_sets_both_limits_for_new_sessions(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            override = Path(temporary_directory) / "limits.conf"
            original_path = HELPER.Path
            HELPER.Path = lambda value: override if value == "/etc/security/limits.d/zz-werkos-control.conf" else original_path(value)
            try:
                with mock.patch.object(HELPER.os, "fchmod", create=True):
                    HELPER.set_core_dumps(True)
                    self.assertEqual(
                        override.read_text(encoding="utf-8"),
                        "* soft core unlimited\n* hard core unlimited\n",
                    )
                    HELPER.set_core_dumps(False)
                    self.assertEqual(
                        override.read_text(encoding="utf-8"),
                        "* soft core 0\n* hard core 0\n",
                    )
            finally:
                HELPER.Path = original_path


if __name__ == "__main__":
    unittest.main()
