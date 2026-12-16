#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, NotRequired, TypedDict


CATALOG_PATH = Path("/usr/share/werkos-software/catalog.json")
FLATHUB_URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"
FLATPAK_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9][A-Za-z0-9_-]*)+\Z")
XBPS_PACKAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+._-]*\Z")
CRITICAL_XBPS_PACKAGES = frozenset(
    {
        "base-system",
        "werkos-base",
        "werkos-configs",
        "werkos-control",
        "werkos-desktop",
        "werkos-security",
        "werkos-software",
        "dracut",
        "flatpak",
        "gtk+3",
        "labwc",
        "openbox",
        "polkit",
        "python3-gobject",
        "seatd",
        "elogind",
        "NetworkManager",
    }
)
FLATSEAL_APP_ID = "com.github.tchx84.Flatseal"


class LocalizedText(TypedDict):
    en: str
    uk: str


class AppEntry(TypedDict):
    id: str
    source: str
    publisher: str
    name: LocalizedText
    summary: LocalizedText
    category: LocalizedText
    featured: NotRequired[bool]
    packages: NotRequired[list[str]]


CommandRunner = Callable[..., subprocess.CompletedProcess[str]]
ExecutableLookup = Callable[[str], str | None]


def _localized_text(value: object, field: str, index: int) -> LocalizedText:
    if not isinstance(value, dict):
        raise ValueError(f"App catalog entry {index}: '{field}' must be an object.")
    localized = {}
    for language in ("en", "uk"):
        text = value.get(language)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                f"App catalog entry {index}: '{field}.{language}' must be non-empty text."
            )
        localized[language] = text.strip()
    return localized


def _validated_xbps_packages(value: object, app_id: str, index: int) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"App catalog entry {index}: invalid XBPS package list.")
    packages: list[str] = []
    for package in value:
        if not isinstance(package, str) or not XBPS_PACKAGE.fullmatch(package):
            raise ValueError(f"App catalog entry {index}: invalid XBPS package list.")
        if package in packages:
            raise ValueError(f"App catalog entry {index}: invalid XBPS package list.")
        packages.append(package)
    if app_id not in packages:
        raise ValueError(f"App catalog entry {index}: invalid XBPS package list.")
    return packages


def validate_catalog(document: object) -> list[AppEntry]:
    if (
        not isinstance(document, dict)
        or type(document.get("version")) is not int
        or document["version"] != 1
    ):
        raise ValueError("App catalog must be a version 1 object.")
    entries = document.get("apps")
    if not isinstance(entries, list):
        raise ValueError("App catalog must contain an 'apps' list.")

    apps: list[AppEntry] = []
    seen_ids: set[str] = set()
    required_fields = {"id", "source", "publisher", "name", "summary", "category"}
    allowed_fields = required_fields | {"featured", "packages"}
    for index, entry in enumerate(entries, 1):
        if (
            not isinstance(entry, dict)
            or not required_fields.issubset(entry)
            or not set(entry).issubset(allowed_fields)
        ):
            raise ValueError(
                f"App catalog entry {index} must contain: "
                + ", ".join(sorted(required_fields))
                + ", with only optional 'featured' and 'packages' fields."
            )
        app_id = entry["id"]
        source = entry["source"]
        publisher = entry["publisher"]
        featured = entry.get("featured", False)
        if not isinstance(app_id, str) or app_id in seen_ids:
            raise ValueError(f"App catalog entry {index}: invalid or duplicate app ID.")
        if not isinstance(source, str):
            raise ValueError(f"App catalog entry {index}: unsupported source.")
        if type(featured) is not bool:
            raise ValueError(f"App catalog entry {index}: 'featured' must be boolean.")
        if (
            not isinstance(publisher, str)
            or not publisher.strip()
            or len(publisher) > 120
            or any(ord(character) < 32 or ord(character) == 127 for character in publisher)
        ):
            raise ValueError(f"App catalog entry {index}: invalid publisher.")
        if source == "flatpak":
            valid_id = FLATPAK_ID.fullmatch(app_id) is not None
        elif source == "xbps":
            valid_id = XBPS_PACKAGE.fullmatch(app_id) is not None
            packages = _validated_xbps_packages(
                entry.get("packages", [app_id]), app_id, index
            )
        else:
            raise ValueError(f"App catalog entry {index}: unsupported source.")
        if source == "flatpak" and "packages" in entry:
            raise ValueError(
                f"App catalog entry {index}: Flatpak apps cannot declare XBPS packages."
            )
        if not valid_id:
            raise ValueError(f"App catalog entry {index}: invalid app ID for {source}.")

        apps.append(
            {
                "id": app_id,
                "source": source,
                "publisher": publisher.strip(),
                "name": _localized_text(entry["name"], "name", index),
                "summary": _localized_text(entry["summary"], "summary", index),
                "category": _localized_text(entry["category"], "category", index),
                "featured": featured,
            }
        )
        if source == "xbps":
            apps[-1]["packages"] = packages
        seen_ids.add(app_id)
    return apps


def load_catalog(path: Path = CATALOG_PATH) -> list[AppEntry]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read app catalog '{path}': {error}") from error
    return validate_catalog(document)


def parse_installed_xbps(output: str) -> set[str]:
    installed = set()
    package_line = re.compile(r"^\s*\[([^\]]+)\]\s+(.+)-([0-9][^\s]*)(?:\s+.*)?$")
    for line in output.splitlines():
        match = package_line.match(line)
        if not match:
            continue
        status, package = match.group(1).lower(), match.group(2)
        if ("*" in status or "installed" in status) and XBPS_PACKAGE.fullmatch(package):
            installed.add(package)
    return installed


def application_is_installed(app: AppEntry, installed: dict[str, set[str]]) -> bool:
    if app["source"] == "flatpak":
        required = {app["id"]}
    else:
        required = set(app.get("packages", [app["id"]]))
    return required.issubset(installed.get(app["source"], set()))


def _run_checked(
    arguments: list[str], runner: CommandRunner, timeout: int
) -> subprocess.CompletedProcess[str]:
    result = runner(
        arguments,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        details = (result.stderr or result.stdout).strip()
        if not details:
            details = f"Command exited with status {result.returncode}."
        raise RuntimeError(details)
    return result


def installed_applications(
    apps: list[AppEntry],
    runner: CommandRunner = subprocess.run,
    executable_lookup: ExecutableLookup = shutil.which,
) -> dict[str, set[str]]:
    sources = {app["source"] for app in apps}
    installed: dict[str, set[str]] = {}

    if "flatpak" in sources:
        flatpak = executable_lookup("flatpak")
        if not flatpak:
            raise RuntimeError("Flatpak is unavailable. Reinstall the WerkOS Software package.")
        result = _run_checked(
            [flatpak, "list", "--user", "--app", "--columns=application"],
            runner,
            timeout=30,
        )
        installed["flatpak"] = {line.strip() for line in result.stdout.splitlines() if line.strip()}

    if "xbps" in sources:
        xbps_query = executable_lookup("xbps-query")
        if not xbps_query:
            raise RuntimeError("xbps-query is unavailable.")
        result = _run_checked([xbps_query, "-l"], runner, timeout=30)
        installed["xbps"] = parse_installed_xbps(result.stdout)

    return installed


def install_commands(
    app: AppEntry, executable_lookup: ExecutableLookup = shutil.which
) -> list[list[str]]:
    if app["source"] == "flatpak":
        flatpak = executable_lookup("flatpak")
        if not flatpak:
            raise RuntimeError("Flatpak is unavailable. Reinstall the WerkOS Software package.")
        return [
            [
                flatpak,
                "remote-add",
                "--user",
                "--if-not-exists",
                "flathub",
                FLATHUB_URL,
            ],
            [
                flatpak,
                "install",
                "--user",
                "--noninteractive",
                "--assumeyes",
                "flathub",
                app["id"],
            ],
        ]

    if app["source"] == "xbps":
        pkexec = executable_lookup("pkexec")
        xbps_install = executable_lookup("xbps-install")
        if not pkexec or not xbps_install:
            raise RuntimeError("pkexec or xbps-install is unavailable.")
        packages = app.get("packages", [app["id"]])
        return [[pkexec, xbps_install, "-y", *packages]]

    raise ValueError(f"Unsupported app source: {app['source']}")


def install_application(
    app: AppEntry,
    runner: CommandRunner = subprocess.run,
    executable_lookup: ExecutableLookup = shutil.which,
) -> None:
    commands = install_commands(app, executable_lookup)
    timeout = 3600 if app["source"] == "flatpak" else 1800
    for command in commands:
        _run_checked(command, runner, timeout)


def uninstall_commands(
    app: AppEntry, executable_lookup: ExecutableLookup = shutil.which
) -> list[list[str]]:
    if app["source"] == "flatpak":
        flatpak = executable_lookup("flatpak")
        if not flatpak:
            raise RuntimeError("Flatpak is unavailable.")
        return [
            [
                flatpak,
                "uninstall",
                "--user",
                "--noninteractive",
                "--assumeyes",
                app["id"],
            ]
        ]

    if app["source"] == "xbps":
        pkexec = executable_lookup("pkexec")
        xbps_remove = executable_lookup("xbps-remove")
        if not pkexec or not xbps_remove:
            raise RuntimeError("pkexec or xbps-remove is unavailable.")
        packages = [
            package
            for package in app.get("packages", [app["id"]])
            if package not in CRITICAL_XBPS_PACKAGES
        ]
        if not packages:
            raise ValueError("This critical system package cannot be removed.")
        return [[pkexec, xbps_remove, "-R", "-y", *packages]]

    raise ValueError(f"Unsupported app source: {app['source']}")


def uninstall_application(
    app: AppEntry,
    runner: CommandRunner = subprocess.run,
    executable_lookup: ExecutableLookup = shutil.which,
) -> None:
    for command in uninstall_commands(app, executable_lookup):
        _run_checked(command, runner, 1800)


def remove_optional_applications(
    apps: list[AppEntry],
    installed: dict[str, set[str]],
    runner: CommandRunner = subprocess.run,
    executable_lookup: ExecutableLookup = shutil.which,
) -> None:
    flatpak = executable_lookup("flatpak")
    if flatpak:
        result = _run_checked(
            [flatpak, "list", "--user", "--app", "--columns=application"],
            runner,
            30,
        )
        flatpak_ids = [
            line.strip()
            for line in result.stdout.splitlines()
            if line.strip()
        ]
        for app_id in flatpak_ids:
            _run_checked(
                [
                    flatpak,
                    "uninstall",
                    "--user",
                    "--noninteractive",
                    "--assumeyes",
                    app_id,
                ],
                runner,
                1800,
            )

    packages = {
        package
        for app in apps
        if app["source"] == "xbps"
        and application_is_installed(app, installed)
        for package in app.get("packages", [app["id"]])
        if package not in CRITICAL_XBPS_PACKAGES
    }
    if not packages:
        return
    pkexec = executable_lookup("pkexec")
    xbps_remove = executable_lookup("xbps-remove")
    if not pkexec or not xbps_remove:
        raise RuntimeError("pkexec or xbps-remove is unavailable.")
    _run_checked(
        [pkexec, xbps_remove, "-R", "-y", *sorted(packages)],
        runner,
        1800,
    )


def launch_flatseal(
    runner: CommandRunner = subprocess.run,
    executable_lookup: ExecutableLookup = shutil.which,
) -> None:
    flatpak = executable_lookup("flatpak")
    if not flatpak:
        raise RuntimeError("Flatpak is unavailable.")
    subprocess.Popen(
        [flatpak, "run", FLATSEAL_APP_ID],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
