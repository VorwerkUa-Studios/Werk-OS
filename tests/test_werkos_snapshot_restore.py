import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_COMMAND = ROOT / "configs" / "bin" / "werkos-snapshot"
SNAPSHOT_NAME = "20260517-120000-before-update"


class SnapshotRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        self.top_level = self.root / "btrfs-top"
        self.top_level.mkdir()

        (self.top_level / "@" / "current-marker").parent.mkdir()
        (self.top_level / "@" / "current-marker").write_text("current\n", encoding="utf-8")
        for subvolume in ("@home", "@games"):
            path = self.top_level / subvolume
            path.mkdir()
            (path / "preserved-marker").write_text(subvolume, encoding="utf-8")
        snapshot_root = self.top_level / "@snapshots" / SNAPSHOT_NAME / "root"
        snapshot_root.mkdir(parents=True)
        (snapshot_root / "snapshot-marker").write_text("snapshot\n", encoding="utf-8")
        (snapshot_root / "etc").mkdir()
        (snapshot_root / "etc" / "fstab").write_text(
            "UUID=root-uuid / btrfs defaults,subvol=@ 0 0\n"
            "UUID=boot-uuid /boot vfat defaults 0 0\n",
            encoding="utf-8",
        )
        self.boot_mount = self.root / "boot"
        self.boot_mount.mkdir()
        (self.boot_mount / "current-boot-marker").write_text("current\n", encoding="utf-8")
        (self.top_level / "@snapshots" / SNAPSHOT_NAME / "boot.tar").write_text(
            "snapshot boot archive\n", encoding="utf-8"
        )

        self.write_command(
            "id",
            "#!/bin/sh\n"
            "if [ \"$1\" = -u ]; then printf '0\\n'; else exit 2; fi\n",
        )
        self.write_command(
            "findmnt",
            "#!/bin/sh\n"
            "if [ \"$1\" = -rn ]; then\n"
            "  printf '%s /\\n' \"$WERKOS_TEST_UUID\"\n"
            "  if [ \"${WERKOS_TEST_ACTIVE_ROOT:-0}\" = 1 ]; then\n"
            "    printf '%s /@\\n' \"$WERKOS_TEST_UUID\"\n"
            "  fi\n"
            "  exit 0\n"
            "fi\n"
            "if [ \"$1\" = -n ] && [ \"$2\" = -o ]; then\n"
            "  case \"$3\" in\n"
            "    FSTYPE)\n"
            "      if [ \"${5:-}\" = \"$WERKOS_TEST_BOOT_MOUNT\" ]; then\n"
            "        printf 'vfat\\n'\n"
            "      else\n"
            "        printf 'btrfs\\n'\n"
            "      fi\n"
            "      ;;\n"
            "    FSROOT) printf '/\\n' ;;\n"
            "    UUID)\n"
            "      if [ \"${5:-}\" = \"$WERKOS_TEST_BOOT_MOUNT\" ]; then\n"
            "        printf '%s\\n' \"${WERKOS_TEST_BOOT_UUID:-boot-uuid}\"\n"
            "      else\n"
            "        printf '%s\\n' \"$WERKOS_TEST_UUID\"\n"
            "      fi\n"
            "      ;;\n"
            "    *) exit 2 ;;\n"
            "  esac\n"
            "  exit 0\n"
            "fi\n"
            "exit 2\n",
        )
        self.write_command(
            "btrfs",
            "#!/bin/sh\n"
            "set -eu\n"
            "case \"$1:$2\" in\n"
            "  subvolume:show) [ -d \"$3\" ] ;;\n"
            "  property:get) printf 'ro=true\\n' ;;\n"
            "  subvolume:snapshot)\n"
            "    mkdir -p \"$4\"\n"
            "    cp -a \"$3/.\" \"$4/\"\n"
            "    ;;\n"
            "  *) exit 2 ;;\n"
            "esac\n",
        )
        self.write_command(
            "tar",
            "#!/bin/sh\n"
            "set -eu\n"
            "case \"$1\" in\n"
            "  -tf) exit 0 ;;\n"
            "  --one-file-system)\n"
            "    while [ \"$#\" -gt 0 ]; do\n"
            "      if [ \"$1\" = -cpf ]; then shift; printf 'current boot archive\\n' > \"$1\"; exit 0; fi\n"
            "      shift\n"
            "    done\n"
            "    exit 2\n"
            "    ;;\n"
            "  -xpf)\n"
            "    archive=\"$2\"\n"
            "    shift 2\n"
            "    if [ \"$1\" = -C ]; then target=\"$2\"; else exit 2; fi\n"
            "    case \"$archive\" in\n"
            "      */boot-current.tar) printf 'current\\n' > \"$target/current-boot-marker\" ;;\n"
            "      *) printf 'snapshot\\n' > \"$target/snapshot-boot-marker\" ;;\n"
            "    esac\n"
            "    ;;\n"
            "  *) exit 2 ;;\n"
            "esac\n",
        )
        self.environment = os.environ.copy()
        self.environment.update(
            {
                "PATH": f"{self.bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
                "WERKOS_TEST_UUID": "test-btrfs-uuid",
                "WERKOS_TEST_BOOT_MOUNT": str(self.boot_mount),
            }
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def write_command(self, name, content):
        command = self.bin_dir / name
        command.write_text(content, encoding="utf-8")
        command.chmod(0o755)

    def restore(self, name=SNAPSHOT_NAME):
        return subprocess.run(
            [
                "sh",
                str(SNAPSHOT_COMMAND),
                "restore",
                name,
                str(self.top_level),
                str(self.boot_mount),
            ],
            capture_output=True,
            text=True,
            env=self.environment,
            check=False,
        )

    def test_restores_root_and_boot_preserving_home_games_and_previous_root(self):
        result = self.restore()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.top_level / "@" / "snapshot-marker").read_text(encoding="utf-8"),
            "snapshot\n",
        )
        self.assertEqual(
            (self.top_level / "@home" / "preserved-marker").read_text(encoding="utf-8"),
            "@home",
        )
        self.assertEqual(
            (self.top_level / "@games" / "preserved-marker").read_text(encoding="utf-8"),
            "@games",
        )
        self.assertEqual(
            (self.boot_mount / "snapshot-boot-marker").read_text(encoding="utf-8"),
            "snapshot\n",
        )
        backups = list(self.top_level.glob("@.werkos-pre-restore-*"))
        root_backups = [
            path for path in backups if path.is_dir() and not path.name.endswith("-boot")
        ]
        self.assertEqual(len(root_backups), 1)
        self.assertEqual(
            (root_backups[0] / "current-marker").read_text(encoding="utf-8"),
            "current\n",
        )
        boot_backups = list(self.top_level.glob("@.werkos-pre-restore-*-boot"))
        self.assertEqual(len(boot_backups), 1)
        self.assertTrue((boot_backups[0] / "boot-current.tar").exists())

    def test_refuses_to_restore_while_target_root_is_mounted(self):
        self.environment["WERKOS_TEST_ACTIVE_ROOT"] = "1"

        result = self.restore()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Boot from a live system first", result.stderr)
        self.assertTrue((self.top_level / "@" / "current-marker").exists())
        self.assertFalse(list(self.top_level.glob("@.werkos-pre-restore-*")))

    def test_refuses_to_write_to_a_different_boot_partition(self):
        self.environment["WERKOS_TEST_BOOT_UUID"] = "wrong-boot-uuid"

        result = self.restore()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("snapshot's /etc/fstab", result.stderr)
        self.assertTrue((self.top_level / "@" / "current-marker").exists())
        self.assertFalse((self.boot_mount / "snapshot-boot-marker").exists())

    def test_rejects_snapshot_path_traversal(self):
        result = self.restore("../outside")

        self.assertEqual(result.returncode, 2)
        self.assertIn("Invalid snapshot name", result.stderr)


if __name__ == "__main__":
    unittest.main()
