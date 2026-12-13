import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GAME_LAUNCHER = ROOT / "configs" / "bin" / "werkos-game"


class TemporaryGameProfileTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        self.profile_file = self.root / "power-profile"
        self.profile_file.write_text("balanced\n", encoding="utf-8")
        self.game_log = self.root / "game-profile"
        self.powerprofilesctl = self.bin_dir / "powerprofilesctl"
        self.powerprofilesctl.write_text(
            "#!/bin/sh\n"
            "case \"$1\" in\n"
            "  get) cat \"$WERKOS_TEST_PROFILE_FILE\" ;;\n"
            "  set)\n"
            "    if [ \"$2\" = performance ] && [ \"${WERKOS_FAIL_PERFORMANCE:-0}\" = 1 ]; then\n"
            "      exit 1\n"
            "    fi\n"
            "    printf '%s\\n' \"$2\" > \"$WERKOS_TEST_PROFILE_FILE\"\n"
            "    ;;\n"
            "  *) exit 2 ;;\n"
            "esac\n",
            encoding="utf-8",
        )
        self.game = self.bin_dir / "fake-game"
        self.game.write_text(
            "#!/bin/sh\n"
            "powerprofilesctl get > \"$WERKOS_TEST_GAME_LOG\"\n"
            "exit \"${WERKOS_TEST_GAME_EXIT:-0}\"\n",
            encoding="utf-8",
        )
        self.powerprofilesctl.chmod(0o755)
        self.game.chmod(0o755)
        self.environment = os.environ.copy()
        self.environment.update(
            {
                "PATH": f"{self.bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
                "WERKOS_TEST_PROFILE_FILE": str(self.profile_file),
                "WERKOS_TEST_GAME_LOG": str(self.game_log),
                "WERKOS_GAMEMODE": "0",
                "WERKOS_MANGOHUD": "0",
                "XDG_CONFIG_HOME": str(self.root / "config"),
            }
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_temporary_profile_restores_after_nonzero_game_exit(self):
        self.environment["WERKOS_TEST_GAME_EXIT"] = "7"
        result = subprocess.run(
            ["sh", str(GAME_LAUNCHER), "--temporary", "--", str(self.game)],
            capture_output=True,
            text=True,
            env=self.environment,
            check=False,
        )

        self.assertEqual(result.returncode, 7)
        self.assertEqual(self.game_log.read_text(encoding="utf-8"), "performance\n")
        self.assertEqual(self.profile_file.read_text(encoding="utf-8"), "balanced\n")

    def test_does_not_start_game_if_performance_profile_cannot_be_enabled(self):
        self.environment["WERKOS_FAIL_PERFORMANCE"] = "1"
        result = subprocess.run(
            ["sh", str(GAME_LAUNCHER), "--temporary", str(self.game)],
            capture_output=True,
            text=True,
            env=self.environment,
            check=False,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("game was not started", result.stderr)
        self.assertFalse(self.game_log.exists())
        self.assertEqual(self.profile_file.read_text(encoding="utf-8"), "balanced\n")

    def test_default_launch_does_not_change_power_profile(self):
        result = subprocess.run(
            ["sh", str(GAME_LAUNCHER), str(self.game)],
            capture_output=True,
            text=True,
            env=self.environment,
            check=False,
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.profile_file.read_text(encoding="utf-8"), "balanced\n")


if __name__ == "__main__":
    unittest.main()
